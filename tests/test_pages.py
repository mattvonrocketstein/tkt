"""Every plugin page, asked for as fossil asks: what each route answers, pinned so that a page can change how it is
written, or how it is served, and still be seen to answer the same. One tracker with every plugin serves them all,
since no request here changes it."""

import difflib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_tkt import BASH, OMNI, PLUGINS, SCRIPT, Tracker, cgi, install_plugins, page_python, run

pytestmark = [pytest.mark.integration, pytest.mark.skipif(shutil.which("jq") is None, reason="the config needs jq")]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """A tracker with every plugin of this repository beside it, initialized once."""
    with_microdot = page_python()
    if with_microdot is None:
        pytest.skip("no Microdot for the pages: neither installed nor fetched for the omnibus")
    root = tmp_path_factory.mktemp("pages")
    # the service runs this checkout's script, so it needs this checkout's plugins whatever the platform
    install_plugins(root, *sorted(p.name for p in PLUGINS.iterdir() if (p / "tkt.json").is_file()), always=True)
    db = root / "tracker.fossil"
    assert run("init", db=db).returncode == 0
    # the python the tests run on comes first, as a distribution's own would
    return Tracker(db, root), {"TKT_PATH": os.path.dirname(sys.executable), **with_microdot}


def asker(tkt, env, program=None):
    """What asks for a path under the plugins' address as fossil would, answered as its status, headers and body.
    With no program named, fossil's program is the tkt script itself."""

    def fetched(path, body="", referer="http://localhost:1/ticket", caps="", base="/ext/tkt", kind="", have=""):
        extra = {**env, "SCRIPT_NAME": base, "FOSSIL_CAPABILITIES": caps, "FOSSIL_USER": "tester", "CONTENT_TYPE": kind}
        extra["HTTP_IF_NONE_MATCH"] = have
        if program is None:
            headers, page = cgi(tkt, "/plugin/" + path, body=body, referer=referer, extra=extra)
        else:
            headers, page = through(program, tkt, "/plugin/" + path, body, referer, extra)
        return (headers.get("Status") or "200").split()[0], headers, page

    return fetched


def through(program, tkt, path, body, referer, extra):
    """One request given to the program fossil would run, with what fossil puts in its environment and little else."""
    env = {
        "GATEWAY_INTERFACE": "CGI/1.1",
        "DOCUMENT_ROOT": str(tkt.db.parent / ".tkt" / "ext"),
        "FOSSIL_REPOSITORY": tkt.db.name,
        "SCRIPT_NAME": "/ext/tkt",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "REQUEST_METHOD": "POST" if body else "GET",
        "REQUEST_SCHEME": "http",
        "HTTP_HOST": "localhost:1",
        "HTTP_REFERER": referer,
        "CONTENT_LENGTH": str(len(body)),
        **extra,
    }
    r = subprocess.run([str(program)], input=body, capture_output=True, text=True, env=env, cwd=tkt.db.parent)
    head, _, page = r.stdout.replace("\r\n", "\n").partition("\n\n")
    headers = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
    if "Status" in headers:
        headers["Status"] = headers["Status"].split()[0]
    return headers, page


@pytest.fixture(scope="module")
def served(site, tmp_path_factory):
    """The pages service running for the site, and the omnibus's launcher made out as fossil's program for it, with
    this checkout's script as the tkt it runs. The launcher hands a page to the service and runs the rest itself."""
    tkt, env = site
    folder = tmp_path_factory.mktemp("launcher")
    script = folder / "tkt-script"
    script.write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (BASH, SCRIPT))
    launcher = folder / "launcher"
    template = (OMNI / "src" / "launcher.sh").read_text()
    launcher.write_text(template.replace("@SELF@", str(script)).replace("@LAUNCHER@", str(launcher)))
    script.chmod(0o755)
    launcher.chmod(0o755)
    address = tkt.db.parent / ".tkt" / "pages.addr"
    (tkt.db.parent / ".tkt" / "ext").mkdir(exist_ok=True)
    path = os.pathsep.join([os.path.dirname(sys.executable), os.environ.get("PATH", "")])
    process = subprocess.Popen(
        [BASH, str(SCRIPT), "hub", "pages"],
        env={**os.environ, **env, "PATH": path, "TKT_DB": str(tkt.db), "TKT_SERVICE_PORT": "0"},
        cwd=tkt.db.parent,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        for _ in range(300):
            if address.exists() or process.poll() is not None:
                break
            time.sleep(0.1)
        assert address.exists(), "the pages service never said where it listens: %s" % (
            process.communicate()[0] if process.poll() is not None else "still starting"
        )
        yield tkt, env, launcher, address
    finally:
        process.terminate()
        process.wait(timeout=20)


@pytest.fixture(scope="module", params=["cgi", "service"])
def fetch(request, site):
    """One request for a path under the plugins' address, asked of the script as fossil's program, then asked again
    of the launcher with the pages service running."""
    if request.param == "cgi":
        return asker(*site)
    tkt, env, launcher, _ = request.getfixturevalue("served")
    return asker(tkt, env, launcher)


def assets(page):
    """The stylesheets, then the scripts, that a page links."""
    styles = re.findall(r'<link rel="stylesheet" href="([^"]*)"', page)
    return styles + re.findall(r'<script[^>]* src="([^"]*)"', page)


def own(*paths):
    return ["/ext/tkt/plugin/" + p for p in paths]


MCP = ("mcp/ui.js", "mcp/mcp-browser.js")
PROMPTS = (*MCP, "harness/prompts/prompts.js")
DETAIL = ("plugman/detail.css", "plugman/vendor/jedison/jedison.umd.js", "plugman/detail.js")

# each page that fossil skins: its path, its status, its title, and what it links from the plugins' address
SKINNED = [
    ("git", "200", "Tree", own("git/ui.js")),
    (
        "harness",
        "200",
        "Harness",
        own(
            "dboard/dboard.css",
            "harness/agents.js",
            "harness/mchat/mchat.js",
            "harness/board.js",
            "dboard/ui.js",
            *PROMPTS,
        ),
    ),
    ("harness/agents", "200", "Agents", own("harness/anchor.js", "harness/agents.js", "harness/mchat/mchat.js")),
    (
        "harness/classifiers",
        "200",
        "Classifiers",
        own("harness/anchor.js", "harness/agents.js", "harness/mchat/mchat.js"),
    ),
    ("harness/engines", "200", "Engines", own("harness/agents.css", "harness/anchor.js")),
    ("harness/mchat", "200", "mchat", own("harness/mchat/mchat.js")),
    ("harness/models", "200", "Models", own("harness/agents.css", "harness/anchor.js")),
    ("harness/prompts", "200", "Prompts", own(*PROMPTS)),
    ("harness/roles", "200", "Roles", own(*PROMPTS)),
    ("hub", "200", "Hub", own("hub/hub.css", "hub/hub.js")),
    ("hub/demo", "200", "Hub demo", own("hub/hub.css", "hub/mux.js", "hub/demo.js")),
    ("inference", "200", "Inference", own("inference/inference.css", "inference/inference.js")),
    ("jobs", "200", "Actions", own("jobs/actions.css", *DETAIL)),
    ("jobs/no-such-route", "404", "404", []),
    ("jsonrpc", "200", "RPC console", own("jsonrpc/rpc-console.js")),
    ("kanban/boards", "200", "Kanban", []),
    ("mcp", "200", "MCP", own("mcp/mcp.css", *MCP)),
    ("mcp/selector", "200", "MCP selector", own("mcp/mcp.css", *MCP)),
    (
        "planner/symbolist",
        "200",
        "Symbolist",
        own("planner/microscope.css", "planner/microscope.js", "planner/symbolist/symbolist.js"),
    ),
    ("plugman", "200", "Plugins", own("plugman/detail.css", "plugman/plugins.js")),
    ("plugman/jobs", "200", "Plugin jobs", own(*DETAIL)),
    ("plugman/no-such-route", "404", "404", []),
    ("services", "200", "Services", own("services/services.css", "services/services.js")),
    ("session", "200", "Session", own("ui/frame.js")),
    ("session/no-such-route", "200", "Session", own("ui/frame.js")),
    ("static", "200", "Static", own("static/static.js")),
    ("static/no-such-route", "404", "Static", []),
    ("ui", "200", "UI Components", own("ui/showcase.css", "ui/showcase.js")),
    ("ui/chips", "200", "UI Chips", own("ui/showcase.css", "ui/showcase.js")),
    ("ui/console", "200", "UI Console", own("ui/showcase.css", "ui/showcase.js")),
    ("ui/console/urn", "200", "URN Browser", []),
    ("ui/pipeliner", "200", "UI Pipeliner", own(*MCP, "ui/pipeliner/pipeliner.js", "ui/pipeliner/demo.js")),
    ("ui/spa", "200", "UI SPA", own("ui/spa.js")),
    ("ui/tufte", "200", "UI Tufte", own("ui/tufte/demo.js")),
    ("ui/views", "200", "UI Views", own("ui/showcase.css", "ui/showcase.js")),
    ("wiki", "200", "Wiki Pages", own("wiki/tree.js")),
    ("wiki/no-such-route", "404", "Not found", []),
]

# the pages at a plugin's own address, each asked for again under another site address
ROOTS = [row[0] for row in SKINNED if row[1] == "200" and "no-such-route" not in row[0]]

# a path none of the page's routes takes, where the page leaves the answer to Microdot
UNROUTED = [
    "harness",
    "harness/agents",
    "harness/classifiers",
    "harness/engines",
    "harness/models",
    "harness/prompts",
    "harness/roles",
    "hub",
    "inference",
    "jsonrpc",
    "services",
    "ui",
    "ui/pipeliner",
    "ui/tufte",
]

# the routes that answer in json: the path, the statuses it may give, and the kind of value it holds
JSON = [
    ("hub/state", {"200"}, dict),
    ("inference/models", {"200"}, (dict, list)),
    ("mcp/ready", {"200"}, dict),
    ("services/state", {"200"}, (dict, list)),
    ("session/config.json", {"200"}, dict),
    ("static/plugins.json", {"200"}, (dict, list)),
    ("ui/rich", {"200"}, dict),
]


class TestSkinnedPages:
    """A page for fossil to skin opens with the div fossil looks for, titled, and links its own files."""

    @pytest.mark.parametrize("path, status, title, linked", SKINNED, ids=[row[0] for row in SKINNED])
    def test_the_page_answers_with_its_title_and_its_files(self, fetch, path, status, title, linked):
        got, headers, page = fetch(path)
        assert got == status
        assert headers["Content-Type"].startswith("text/html")
        assert page.startswith("<div class='fossil-doc' data-title='%s'" % title)
        assert assets(page) == linked

    @pytest.mark.parametrize("path", ROOTS)
    def test_under_another_site_address_every_file_it_links_moves_with_it(self, fetch, path):
        _, _, page = fetch(path, base="/sub/ext/tkt")
        _, _, usual = fetch(path)
        assert assets(page) == ["/sub" + a for a in assets(usual)]


class TestOtherAnswers:
    """What a page answers that is no skinned page: json, a redirect, and a path it has no route for."""

    @pytest.mark.parametrize("path, statuses, kind", JSON, ids=[row[0] for row in JSON])
    def test_a_json_route_answers_json(self, fetch, path, statuses, kind):
        status, headers, page = fetch(path)
        assert status in statuses
        assert headers["Content-Type"].startswith("application/json")
        assert isinstance(json.loads(page), kind)

    def test_ui_rich_says_the_page_runs_here(self, fetch):
        assert json.loads(fetch("ui/rich")[2]) == {"rich": True}

    @pytest.mark.parametrize("path", UNROUTED)
    def test_a_path_with_no_route_is_microdots_own_404(self, fetch, path):
        status, headers, page = fetch(path + "/no-such-route")
        assert (status, page) == ("404", "Not found") and headers["Content-Type"].startswith("text/plain")

    @pytest.mark.parametrize("path", ["harness", "services"])
    def test_a_page_with_no_topology_answers_none_for_the_menus_chip(self, fetch, path):
        status, headers, page = fetch(path + "/topo.json")
        assert (status, json.loads(page)) == ("200", None) and headers["Content-Type"].startswith("application/json")

    def test_git_lists_no_paths_in_a_project_with_no_repository(self, fetch):
        status, _, page = fetch("git/paths.json")
        assert (status, json.loads(page)) == ("200", None)

    def test_kanban_sends_its_root_on_to_its_default_board(self, fetch):
        status, headers, _ = fetch("kanban")
        assert status == "302" and headers["Location"] == "/ext/tkt/plugin/kanban/default"

    def test_mcp_answers_a_branch_path_with_its_console(self, fetch):
        status, _, page = fetch("mcp/no-such-route")
        assert status == "200" and "tkt-mcp-browser" in page

    def test_git_answers_its_tree_whatever_the_path(self, fetch):
        assert fetch("git/no-such-route")[2] == fetch("git")[2]


# files the plugins serve as they are: the path, and the type its name gives it
FILES = [
    ("jobs/actions.css", "text/css; charset=utf-8"),
    ("ui/console.css", "text/css; charset=utf-8"),
    ("hub/hub.js", "text/javascript; charset=utf-8"),
    ("harness/mchat/mchat.js", "text/javascript; charset=utf-8"),
    ("plugman/vendor/jedison/jedison.umd.js", "text/javascript; charset=utf-8"),
    ("plugman/tkt.schema.json", "application/json"),
]


class TestFiles:
    """A file a plugin serves comes as it is on disk, tagged so that a browser need not fetch it twice."""

    @pytest.mark.parametrize("path, kind", FILES, ids=[row[0] for row in FILES])
    def test_the_file_is_sent_with_its_type_and_a_tag_and_no_status_of_its_own(self, fetch, path, kind):
        status, headers, page = fetch(path)
        plugin, _, rest = path.partition("/")
        concern, _, inner = rest.partition("/")
        places = [PLUGINS / plugin / "web" / rest, PLUGINS / plugin / concern / "web" / inner, PLUGINS / plugin / rest]
        kept = next(p for p in places if p.is_file())
        assert status == "200" and "Status" not in headers and headers["Content-Type"] == kind
        assert re.fullmatch(r'"\d+-\d+-\d+"', headers["ETag"])
        assert page == kept.read_text().replace("\r\n", "\n")

    @pytest.mark.parametrize("path", ["jobs/actions.css", "ui/console.css", "harness/mchat/mchat.js"])
    def test_a_browser_that_has_the_file_is_told_it_has_not_changed(self, fetch, path):
        tag = fetch(path)[1]["ETag"]
        status, headers, page = fetch(path, have=tag)
        assert (status, headers.get("ETag"), page) == ("304", tag, "") and "Content-Type" not in headers

    def test_a_file_that_is_not_there_falls_to_the_page_or_to_a_404(self, fetch):
        assert fetch("jobs/no-such-file.css")[0] == "404"
        assert fetch("harness/no-such-file.css")[2] == "Not found"


class TestPosts:
    """A posted body, the referer and the user's capabilities all reach the page."""

    FORM = "application/x-www-form-urlencoded"

    @pytest.mark.parametrize(
        "path, body", [("plugman/enable", "name=jobs&json=1"), ("services/start", "name=hub&json=1")]
    )
    def test_a_post_from_another_site_is_refused(self, fetch, path, body):
        status, headers, page = fetch(path, body=body, referer="http://elsewhere/x", caps="s", kind=self.FORM)
        assert status == "403" and headers["Content-Type"].startswith("application/json")
        assert json.loads(page) == {"error": "refused a request from another site (referer: http://elsewhere/x)"}

    @pytest.mark.parametrize(
        "path, body, why",
        [
            ("plugman/enable", "name=jobs&json=1", "turning a plugin on takes admin"),
            ("plugman/disable", "name=jobs&json=1", "turning a plugin off takes admin"),
            ("services/start", "name=hub&json=1", "a start takes admin"),
        ],
    )
    def test_a_post_without_admin_is_refused(self, fetch, path, body, why):
        status, _, page = fetch(path, body=body, kind=self.FORM)
        assert status == "403" and json.loads(page) == {"error": why}

    def test_an_admin_post_reads_the_form_it_was_sent(self, fetch):
        status, _, page = fetch("plugman/disable", body="name=nope&json=1", caps="s", kind=self.FORM)
        assert status == "404" and json.loads(page) == {"error": "no plugin named nope that can be switched"}

    def test_posted_markdown_comes_back_as_html(self, fetch):
        status, headers, page = fetch("ui/md", body="# Title\n\nsome *text*\n", kind="text/plain")
        assert status == "200" and headers["Content-Type"].startswith("text/html")
        # fossil gives headings an id from 2.28 on, and slim runs whichever fossil the host has
        assert re.search(r"<h1( id=\"title\")?>Title</h1>", page) and "<p>some <em>text</em></p>" in page

    @pytest.mark.parametrize(
        "body, referer, code, message",
        [
            ("{}", "http://elsewhere/x", -32001, "refused a request from another site"),
            ("{ nope", "http://localhost:1/ticket", -32700, "parse error"),
            ('{"jsonrpc":"2.0","id":7,"method":"no.such"}', "http://localhost:1/ticket", -32601, "no method no.such"),
        ],
        ids=["another site", "not json", "no such method"],
    )
    def test_a_posted_rpc_call_is_answered_in_json(self, fetch, body, referer, code, message):
        status, _, page = fetch("jsonrpc", body=body, referer=referer, kind="application/json")
        assert status == "200" and json.loads(page)["error"] == {"code": code, "message": message}


# pages whose reply holds something of the moment: what answers on this host just now, or a nick made up for the visit
UNSTEADY = ("inference", "services", "harness/engines", "harness/models", "session", "session/no-such-route")
# the rest give the same reply each time, so the two ways of asking can be held to the same reply
STEADY = [row[0] for row in SKINNED if row[0] not in UNSTEADY]


class TestBothWays:
    """The script as fossil's program and the launcher with the pages service give the same reply to one request."""

    @pytest.mark.parametrize("path", STEADY + [p + "/no-such-route" for p in UNROUTED] + [row[0] for row in FILES])
    def test_a_page_is_the_same_reply_either_way(self, site, served, path):
        tkt, env, launcher, _ = served
        forwarded, direct = asker(tkt, env, launcher)(path), asker(*site)(path)
        differing = difflib.unified_diff(direct[2].splitlines(), forwarded[2].splitlines(), "script", "service", n=0)
        assert forwarded[2] == direct[2], "\n".join(line[:300] for line in differing)
        assert forwarded == direct

    def test_a_posted_body_is_the_same_reply_either_way(self, site, served):
        tkt, env, launcher, _ = served
        sent = dict(body="# Title\n\n" + "a line of text\n" * 700, kind="text/plain")
        direct = asker(*site)("ui/md", **sent)
        assert asker(tkt, env, launcher)("ui/md", **sent) == direct
        assert direct[0] == "200" and len(direct[2]) > 10000

    def test_a_body_longer_than_microdot_takes_is_refused_the_same_either_way(self, site, served):
        tkt, env, launcher, _ = served
        sent = dict(body="a line of text\n" * 4000, kind="text/plain")
        direct = asker(*site)("ui/md", **sent)
        assert asker(tkt, env, launcher)("ui/md", **sent) == direct
        assert (direct[0], direct[2]) == ("413", "Payload too large")


class TestTheService:
    """What the pages service says to whoever connects, and what it leaves beside the tracker."""

    def said(self, served, word=None, path="/plugin/harness"):
        """Everything the service sends back to one forwarder, which says the word given or the right one."""
        port, right = served[3].read_text().split()
        with socket.create_connection(("127.0.0.1", int(port)), timeout=20) as conn:
            head = "%s\nPATH_INFO=%s\0SCRIPT_NAME=/ext/tkt\0REQUEST_METHOD=GET\0\0" % (word or right, path)
            conn.sendall(head.encode())
            got = b""
            while chunk := conn.recv(65536):
                got += chunk
        return got

    def test_where_it_listens_is_kept_for_this_user_alone(self, served):
        address = served[3]
        port, word = address.read_text().split()
        assert int(port) > 0 and len(word) == 32 and address.stat().st_mode & 0o777 == 0o600

    def test_the_right_word_and_a_python_page_get_the_page(self, served):
        got = self.said(served)
        assert got.startswith(b"ok\nStatus: 200 OK\r\n") and b"data-title='Harness'" in got

    def test_the_wrong_word_gets_nothing_at_all(self, served):
        assert self.said(served, word="0" * 32) == b""

    def test_the_right_word_and_a_file_get_the_file(self, served):
        got = self.said(served, path="/plugin/jobs/actions.css")
        assert got.startswith(b'ok\nETag: "') and got.endswith((PLUGINS / "jobs/web/actions.css").read_bytes())

    @pytest.mark.parametrize("path", ["/plugin/gone", "/parents", ""])
    def test_what_is_neither_a_python_page_nor_a_file_is_told_no(self, served, path):
        assert self.said(served, path=path) == b"no\n"
