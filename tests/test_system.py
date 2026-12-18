# the system tier: one tracker served with the hub on this host, used as a browser and its user use it
import base64
import html
import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from conftest import PLATFORM_KEY, take_down
from test_tkt import free_port, run

pytestmark = [pytest.mark.system, pytest.mark.timeout(900)]

PAGES = ["/", "/ticket", "/report", "/timeline", "/search", "/w", "/wikinew", "/forum", "/chat", "/jobs", "/kanban",
         "/harness", "/inference", "/mcp", "/openwiki", "/g", "/project", "/services", "/plugman", "/session",
         "/symbolist/", "/ui/console/urn", "/tktnew", "/sitemap"]


def has_docker():
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class Served:
    """The served tracker: its cli, and requests as a page on its hub sends them."""

    def __init__(self, root, port):
        self.root, self.db, self.hub = root, root / ".tkt.fossil", "http://127.0.0.1:%d" % port
        self.host, self.port = "127.0.0.1", port

    def tkt(self, *args, input=""):
        r = run(*args, db=self.db, input=input, cwd=self.root)
        assert r.returncode == 0, "tkt %s: %s" % (" ".join(args), r.stderr[-400:])
        return r.stdout

    def sql(self, query):
        rows = json.loads(self.tkt("sql", "--json", query) or "[]")
        return rows[0][next(iter(rows[0]))] if rows else None

    def new(self, title, body="x"):
        out = self.tkt("new", "title=" + title, input=body)
        return re.search(r"([0-9a-f]{40})", out).group(1)[:10]

    def send(self, path, data=None, json_body=None, accept=None, timeout=120):
        headers = {"Referer": self.hub + "/ticket"}
        if json_body is not None:
            data, headers["Content-Type"] = json.dumps(json_body).encode(), "application/json"
        elif isinstance(data, dict):
            data = urllib.parse.urlencode(data).encode()
        if accept:
            headers["Accept"] = accept
        req = urllib.request.Request(self.hub + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def submit(self, path, to=None, **fields):
        """A fossil form posted with its own hidden fields and the given ones, to the page it is on unless to names its action."""
        status, page = self.send(path)
        assert status == 200, "%s answered %d" % (path, status)
        hidden = re.findall(r'<input type="hidden" name="([^"]*)" value="([^"]*)"', page)
        return self.send(to or path, {**{k: html.unescape(v) for k, v in hidden}, **fields, "submit": "Submit"})

    def rpc(self, method, **params):
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        return json.loads(self.send("/ext/tkt/plugin/jsonrpc", json_body=body)[1])


class Mux:
    """The hub's /_/mux websocket, as plugins/hub/web/mux.js speaks it."""

    def __init__(self, served):
        self.s = socket.create_connection((served.host, served.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(
            (
                "GET /_/mux HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nOrigin: %s\r\n\r\n"
                % (served.host, served.port, key, served.hub)
            ).encode()
        )
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.s.recv(1)
            assert chunk, "the hub closed the websocket handshake"
            head += chunk
        assert b" 101 " in head.split(b"\r\n")[0], head.split(b"\r\n")[0].decode()
        self.buf, self.inbox = b"", []

    def send(self, obj):
        data, mask = json.dumps(obj).encode(), os.urandom(4)
        n = len(data)
        size = bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big")
        self.s.sendall(bytes([0x81]) + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def frame(self, timeout):
        self.s.settimeout(timeout)
        while True:
            if len(self.buf) >= 2:
                n, at = self.buf[1] & 0x7F, 2
                if n == 126:
                    n, at = (int.from_bytes(self.buf[2:4], "big"), 4) if len(self.buf) >= 4 else (None, 4)
                elif n == 127:
                    n, at = (int.from_bytes(self.buf[2:10], "big"), 10) if len(self.buf) >= 10 else (None, 10)
                if n is not None and len(self.buf) >= at + n:
                    op, data, self.buf = self.buf[0] & 0x0F, self.buf[at : at + n], self.buf[at + n :]
                    if op == 1:
                        return json.loads(data.decode())
                    continue
            chunk = self.s.recv(65536)
            if not chunk:
                raise EOFError("the hub closed the websocket")
            self.buf += chunk

    def open(self, id, ch, arg=None):
        self.send({"op": "open", "id": id, "ch": ch, **({} if arg is None else {"arg": arg})})

    def say(self, id, text):
        self.send({"op": "data", "id": id, "data": text})

    def wait(self, id, until, seconds=30):
        """The first data line of a socket that until accepts; fails on its close or on silence."""
        end, seen = time.time() + seconds, []
        while time.time() < end:
            for m in list(self.inbox):
                if m.get("id") != id:
                    continue
                self.inbox.remove(m)
                if m.get("op") == "close":
                    raise AssertionError("%s closed; it said %r" % (id, seen[-3:]))
                if m.get("op") == "data":
                    seen.append(m["data"])
                    if until(m["data"]):
                        return m["data"]
            try:
                self.inbox.append(self.frame(max(0.1, end - time.time())))
            except socket.timeout:
                break
        raise AssertionError("%s: nothing in %ds; it said %r" % (id, seconds, [s[:160] for s in seen[-3:]]))

    def close(self):
        self.s.close()


@pytest.fixture(scope="session")
def served(request, tmp_path_factory):
    """A demo tracker in a fresh git repo, started with the hub, stopped and taken down after the session."""
    if request.config.stash[PLATFORM_KEY] == "slim":
        pytest.skip("slim has no hub on any platform")
    if not has_docker():
        pytest.skip("the system tier serves the hub, which needs docker")
    root = tmp_path_factory.mktemp("system")
    for args in (["init", "-q", "."], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=root, check=True)
    (root / "README").write_text("the system tier's project\n")
    subprocess.run(["git", "add", "README"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "readme"], cwd=root, check=True)
    s = Served(root, free_port())
    s.tkt("init", "--demo")
    r = run("start", "port=%d" % s.port, db=s.db, cwd=root, extra={"TKT_OPEN": "0"})
    assert r.returncode == 0, r.stderr[-800:]
    try:
        yield s
    finally:
        run("stop", "--down", db=s.db, cwd=root)
        take_down(root)


@pytest.fixture
def mux(served):
    m = Mux(served)
    yield m
    m.close()


def irc_client(served, nick):
    m = Mux(served)
    m.open("irc", "ircd", "")
    time.sleep(0.3)
    m.say("irc", "NICK " + nick)
    m.say("irc", "USER %s 0 * :%s" % (nick, nick))
    m.wait("irc", lambda d: " 001 " in d)
    return m


class TestStart:
    def test_every_enabled_service_is_up(self, served):
        status, body = served.send("/ext/tkt/plugin/services/state")
        assert status == 200, body[:300]
        managed = [s for s in json.loads(body)["services"] if s.get("type") == "managed" and s.get("enabled")]
        assert managed
        down = [s for s in managed if s.get("state") != "up"]
        logs = {s["name"]: (served.root / s["log"]).read_text()[-2000:] for s in down if (served.root / (s.get("log") or "-")).is_file()}
        assert down == [], logs


class TestPages:
    @pytest.mark.parametrize("path", PAGES)
    def test_menu_page_answers(self, served, path):
        status, _ = served.send(path)
        assert status < 400

    def test_every_asset_on_the_ticket_page(self, served):
        _, page = served.send("/ticket")
        urls = sorted(set(re.findall(r'(?:src|href)="(/(?:uv|ext)/[^"?#]+\.(?:js|css|svg))"', page)))
        assert urls
        assert [u for u in urls if served.send(u)[0] != 200] == []

    def test_a_json_answer_holding_a_head_tag_comes_through_unchanged(self, served):
        id = served.new("a head tag in json", body="a page closes its head with `</head>`")
        status, text = served.send("/ext/tkt/plugin/ticket/%s?format=json" % id)
        assert status == 200
        assert "</head>" in json.loads(text)["body"]
        assert "ui.proxy.js" not in text
        assert "ui.proxy.js" in served.send("/t/" + id)[1]


class TestBrowserWrites:
    def test_a_new_ticket(self, served):
        served.submit("/tktnew", title="made-in-a-browser", description="from the form")
        assert served.sql("select count(*) from ticket where title='made-in-a-browser'") == 1

    def test_a_comment(self, served):
        id = served.new("to comment on")
        served.submit("/tktedit/" + id, icomment="said in a browser")
        assert served.sql("select count(*) from ticketchng where icomment='said in a browser'") == 1

    def test_a_close_and_a_reopen_keep_the_title(self, served):
        id = served.new("to close")
        served.submit("/tktedit/" + id, status="Closed", resolution="Fixed")
        assert served.sql("select status||'|'||title from ticket where tkt_uuid like '%s%%'" % id) == "Closed|to close"
        served.submit("/tktedit/" + id, status="Open", resolution="Open")
        assert served.sql("select status from ticket where tkt_uuid like '%s%%'" % id) == "Open"

    def test_a_description_in_the_editor(self, served):
        id = served.new("to rewrite", "before")
        body = {"urn": "urn:tkt:ticket:" + id, "text": "after"}
        assert served.send("/ext/tkt/plugin/easymde/body", json_body=body)[0] == 200
        assert served.sql("select description from ticket where tkt_uuid like '%s%%'" % id) == "after"

    def test_tags_and_a_field(self, served):
        id = served.new("to tag")
        assert "result" in served.rpc("tkt.tag", id=id, tags=["picked"])
        assert "result" in served.rpc("tkt.set", id=id, foundin="v1")
        row = "select trim(tags)||'|'||foundin from ticket where tkt_uuid like '%s%%'" % id
        assert served.sql(row) == "picked|v1"

    def test_a_comment_deleted(self, served):
        id = served.new("with a comment to delete")
        served.tkt("comment", id, input="to be shunned")
        rid = served.sql("select tkt_rid from ticketchng where icomment='to be shunned'")
        assert "result" in served.rpc("ui.run", urn="urn:tkt:ticket:%s;comment=%s;tool=self:delete" % (id, rid))
        assert served.sql("select count(*) from ticketchng where icomment='to be shunned'") == 0

    def test_a_ticket_deleted(self, served):
        id = served.new("to delete")
        assert "result" in served.rpc("ui.run", urn="urn:tkt:ticket:%s;tool=self:delete" % id)
        assert served.sql("select count(*) from ticket where tkt_uuid like '%s%%'" % id) == 0

    def test_a_plugin_turned_off_and_on(self, served):
        config = served.root / ".tkt" / "tkt.json"
        assert served.send("/ext/tkt/plugin/plugman/disable", {"json": "1", "name": "forum"})[0] == 200
        assert json.loads(config.read_text())["plugins"]["forum"]["enabled"] is False
        assert served.send("/ext/tkt/plugin/plugman/enable", {"json": "1", "name": "forum"})[0] == 200
        assert json.loads(config.read_text())["plugins"]["forum"]["enabled"] is True

    def test_a_service_stopped_and_started(self, served):
        for verb in ("stop", "start"):
            status, body = served.send("/ext/tkt/plugin/services/" + verb, {"json": "1", "name": "openwiki"})
            state = served.send("/ext/tkt/plugin/services/state")[1]
            assert status == 200, "%s: %s; %s" % (verb, body[:300], re.findall(r'\{"name": "openwiki"[^}]*\}', state))
        _, body = served.send("/ext/tkt/plugin/services/state")
        state = {s["name"]: s for s in json.loads(body)["services"]}
        assert state["openwiki"].get("up") or state["openwiki"].get("state") in ("up", "running")

    def test_a_job_started(self, served):
        status, body = served.send(
            "/ext/tkt/plugin/jobs/run/test-action", {"ticket": "", "format": "json"}, accept="application/json"
        )
        assert status == 200 and json.loads(body)["job"]

    def test_a_card_moved_on_the_board(self, served):
        id = served.new("to move across the board")
        lanes = json.loads(served.tkt("config"))["plugins"]["kanban"]["boards"]["default"]["lanes"]
        wip = next(lane for lane in lanes if lane["name"] == "wip")
        assert "result" in served.rpc("tkt.set", id=id, **wip["set"])
        status, body = served.send("/kanban/default?format=json")
        assert status == 200, body[:300]
        lane = re.search(r"^wip \(\d+\)\n((?:  .*\n?)*)", json.loads(body)["body"], re.M)
        assert lane and id in lane.group(1), json.loads(body)["body"][:600]

    def test_a_new_wiki_page(self, served):
        page = {"page": "MadeInABrowser", "mimetype": "text/x-markdown", "content": "made in a browser", "isnew": "1"}
        status, body = served.send("/wikiajax/save", page)
        assert status == 200, body[:300]
        assert "made in a browser" in served.tkt("wiki", "show", "MadeInABrowser")

    def test_a_wiki_page_in_the_editor(self, served):
        served.tkt("wiki", "put", "ToRewrite", input="before")
        body = {"urn": "urn:tkt:wiki:ToRewrite", "text": "after"}
        assert served.send("/ext/tkt/plugin/easymde/body", json_body=body)[0] == 200
        assert served.tkt("wiki", "show", "ToRewrite").strip() == "after"

    def test_a_wiki_page_from_a_template(self, served):
        name = served.rpc("wiki.templates")["result"][0]["name"]
        reply = served.rpc("wiki.template_clone", name=name, page="FromATemplate")
        assert "result" in reply, reply
        assert "FromATemplate" in served.tkt("wiki", "list")

    def test_a_forum_post_and_a_reply(self, served):
        post = {"title": "posted in a browser", "content": "from the form", "mimetype": "text/x-markdown"}
        status, body = served.submit("/forume1", **post)
        assert status == 200, body[:300]
        threads = json.loads(served.tkt("forum", "list", "-f", "json"))
        thread = next((t for t in threads if t["title"] == post["title"]), None)
        assert thread, threads
        reply = {"fpid": thread["id"], "reply": "1", "content": "answered in a browser", "mimetype": "text/x-markdown"}
        status, body = served.submit("/forume2?fpid=%s&reply=1" % thread["id"], to="/forume2", **reply)
        assert status == 200, body[:300]
        assert "answered in a browser" in served.tkt("forum", "show", thread["id"])
        # the browser is the tracker's own user, as fossil's local login makes it, not a guest
        assert served.sql("select count(*) from event where type='f' and user in ('anonymous', 'nobody')") == 0

    def test_a_chat_message_arrives(self, served):
        status, body = served.send("/chat-send", {"msg": "said in fossil's chat"})
        assert status == 200, body[:300]
        status, body = served.send("/chat-poll?name=0")
        said = [m.get("xmsg") or "" for m in json.loads(body)["msgs"]] if status == 200 else []
        assert any("said in fossil's chat" in text for text in said), body[-300:]


class TestChannels:
    def test_hub(self, mux):
        mux.open("hub", "hub")
        assert "ready" in mux.wait("hub", lambda d: "ready" in d)

    def test_mchat_says_hello(self, mux):
        mux.open("m", "harness/mchat", "")
        assert '"hello"' in mux.wait("m", lambda d: "hello" in d)

    def test_urn_runs_a_step(self, served, mux):
        id = served.new("deleted over the hub")
        mux.open("u", "hub/urn")
        time.sleep(0.5)
        mux.say("u", json.dumps({"urn": "urn:tkt:ticket:%s;tool=self:delete" % id, "id": 7}))
        reply = json.loads(mux.wait("u", lambda d: '"id"' in d and "7" in d and "exit" in d or "error" in d, 60))
        assert "error" not in reply, reply
        assert served.sql("select count(*) from ticket where tkt_uuid like '%s%%'" % id) == 0

    def test_rpc_streams_a_result(self, mux):
        mux.open("r", "hub/rpc")
        time.sleep(0.5)
        mux.say("r", json.dumps({"id": 8, "method": "wiki.list", "params": {}}))
        reply = json.loads(mux.wait("r", lambda d: '"result"' in d or '"error"' in d, 60))
        assert "result" in reply, reply

    def test_static_serves_a_site(self, mux):
        mux.open("s", "static", "demo")
        assert '"ready"' in mux.wait("s", lambda d: "ready" in d or "error" in d)
        mux.say("s", json.dumps({"id": 1, "path": "/"}))
        assert '"id": 1' in mux.wait("s", lambda d: '"id": 1' in d or '"id":1' in d).replace('"id":1', '"id": 1')

    def test_ui_streams_a_job_log(self, served, mux):
        status, body = served.send(
            "/ext/tkt/plugin/jobs/run/test-action", {"ticket": "", "format": "json"}, accept="application/json"
        )
        job = json.loads(body)["job"]
        log = served.root / ".tkt" / "jobs" / job / "log"
        end = time.time() + 30
        while not (log.exists() and log.read_text().strip()) and time.time() < end:
            time.sleep(0.5)
        assert log.exists() and log.read_text().strip(), "no lines in a log at %s" % log
        mux.open("l", "ui", "jobs/%s/log;all" % job)
        mux.wait("l", lambda d: bool(d.strip()) and not d.startswith("ui: only"))


class TestIrc:
    def test_a_message_reaches_another_client(self, served):
        a, b = irc_client(served, "probea"), irc_client(served, "probeb")
        try:
            for m in (a, b):
                m.say("irc", "JOIN #all")
                m.wait("irc", lambda d: "JOIN" in d and "#all" in d)
            a.say("irc", "PRIVMSG #all :hello from a")
            b.wait("irc", lambda d: "PRIVMSG #all :hello from a" in d)
        finally:
            a.close()
            b.close()

    def test_the_bot_replies(self, served):
        a = irc_client(served, "probec")
        try:
            a.say("irc", "JOIN #all")
            a.wait("irc", lambda d: "JOIN" in d and "#all" in d)
            a.say("irc", "PRIVMSG #all :tkt: urn:tkt:ticket:%s" % served.new("asked of the bot"))
            a.wait("irc", lambda d: d.startswith(":tkt!") and "PRIVMSG" in d, 60)
        finally:
            a.close()

    def test_a_bots_reply_is_saved_as_its_signed_comment(self, served):
        id = served.new("noted by the bot")
        channel = served.rpc("session.channel", ticket=id)["result"]["channel"]
        reply = served.rpc("session.note", channel=channel, text="said by the bot", bot="tkt")
        assert reply.get("result", {}).get("anchor"), reply
        assert served.sql("select login from ticketchng where icomment='said by the bot'") == "bot:tkt"
        status, page = served.send("/tktview/" + id)
        assert status == 200 and "said by the bot" in page and "bot:tkt" in page, page[-600:]

    def test_tracker_events_reach_irc(self, served, mux):
        mux.open("e", "ircd", "#events-all")
        time.sleep(3)
        served.tkt("wiki", "templates")
        mux.wait("e", lambda d: "wiki templates finished" in d, 60)


class TestContainerPlugins:
    def test_mcp_lists_and_calls_a_tkt_tool(self, mux):
        mux.open("mcp", "mcp")
        time.sleep(0.5)
        init = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "system-tier", "version": "1"}}
        mux.say("mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": init}))
        assert '"result"' in mux.wait("mcp", lambda d: '"id":1' in d.replace(" ", ""), 60)
        mux.say("mcp", json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        mux.say("mcp", json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        tools = json.loads(mux.wait("mcp", lambda d: '"id":2' in d.replace(" ", ""), 60))["result"]["tools"]
        assert any(t["name"] == "tkt/wiki/templates" for t in tools)
        call = {"name": "tkt/wiki/templates", "arguments": {}}
        mux.say("mcp", json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": call}))
        reply = json.loads(mux.wait("mcp", lambda d: '"id":3' in d.replace(" ", ""), 120))
        assert "result" in reply and not reply["result"].get("isError"), reply

    def test_cgit_shows_the_project(self, served):
        assert served.send("/g")[0] == 200
        status, body = served.send("/_/git/%s/tree/" % served.root.name)
        assert status == 200 and "README" in body

    def test_inference_names_its_servers(self, served):
        status, body = served.send("/inference")
        assert status == 200 and "ollama" in body.lower()
