"""The hub's pages: its sockets and websocketd's config at the root, and a demo of every socket at /demo."""

import http.client
import json
import os
import re
from html import escape as esc
from urllib.parse import unquote, urlencode

from microdot.wsgi import Microdot, Response

from libtkt import config, hub as hublib, ui
from libtkt.views import BaseView, answers_json, serve, skinned

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""


def help_link(anchor, topic):
    """A labelled help link for a tab, to its section of the hub's page in the docs site the ui plugin names; none when it names none."""
    base = config("plugins.ui.docs.base_url") or ""
    if not base:
        return ""
    tip = esc("%s, in the docs" % topic)
    docs = "%s/plugins/hub/" % base.rstrip("/")
    href = esc("%s?%s#%s" % (docs, urlencode({"back": BASE or "/", "back_title": "Hub"}), anchor))
    return (
        '<a class="tkt-hub-help" href="%s" title="%s"><span class="tkt-ui-icon" aria-hidden="true" '
        'style="--tkt-icon: url(&quot;/uv/plugin/ui/icons/info-circle.svg&quot;)"></span>'
        "<span>%s Docs</span></a>" % (href, tip, esc(topic))
    )


def sockets():
    """Each contributed socket, with what its plugin's config says of it under websocket: a description and example args."""
    out = []
    for c in hublib.contributions():
        meta = c["config"]
        out.append(dict(c, description=meta.get("description", ""), args=meta.get("args") or [""]))
    return out


def websocketd(port):
    """websocketd's command, flags, image and published port from the hub's compose file, and whether it answers."""
    svc = hublib.plugin.compose.yml
    entry = re.search(r"^    entrypoint: (\[.*\])$", svc, re.M)
    argv = json.loads(entry.group(1)) if entry else []
    flags = [a for a in argv[1:] if a.startswith("--")]
    image = re.search(r"^    image: (\S+)$", svc, re.M)
    published = re.search(r'^      - "(127\.0\.0\.1:[^"]+)"$', svc, re.M)
    up = hublib.answers(port)
    return {
        "up": up,
        "port": port,
        "image": image.group(1) if image else "",
        "published": published.group(1) if published else "",
        "server": argv[:1],
        "flags": flags,
        "program": argv[1 + len(flags) :],
    }


LOCATION = re.compile(r"^\s*location (= )?(\S+) \{(.*?)\}\s*$", re.M | re.S)
UPSTREAM = re.compile(r"set \$\$up (\S+);|proxy_pass (\S+);|(js_content) ")


def routes():
    """The ingress's public paths from its nginx config in the compose file, each with where it goes."""
    out = []
    for exact, path, rule in LOCATION.findall(hublib.plugin.compose.yml):
        hit = UPSTREAM.search(rule)
        if "internal;" in rule or path in ("/_/mux", "/_/wait.html", "/_/ui.proxy.js") or not hit:
            continue
        where = hit.group(1) or hit.group(2) or "the mcp gateway, through njs"
        if "$$fossil" in where:
            where = "the host's fossil"
        out.append({"path": path + ("" if exact else "*"), "probe": path, "to": where.replace("http://", "")})
    return out


def probe(port, path):
    """What the ingress says of a path now: up, waiting (its upstream is down), or down when nothing answers."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        conn.request("HEAD", path)
        got = conn.getresponse()
        if got.getheader("X-Tkt-Wait") or got.status in (502, 503, 504):
            return "waiting"
        return "up"
    except OSError:
        return "down"
    finally:
        conn.close()


TABS = [("websocketd", "websocketd"), ("proxy", "Proxy"), ("sockets", "Sockets")]


class Hub(BaseView):
    """websocketd's config and the sockets the plugins contribute; its json is the same facts."""

    at, title, tabs, styles, scripts = "urn:tkt:plugin:hub", "Hub", TABS, ("hub.css",), ("hub.js",)

    def page_json(self, request):
        port = hublib.port()
        paths = routes()
        for r in paths:
            r["state"] = probe(port, r["probe"])
        return {"websocketd": websocketd(port), "proxy": paths, "sockets": sockets()}

    def page_html(self, request):
        return index(hublib.port(), **self.page_json(request))


Hub.route(app)


def index(port, websocketd, proxy, sockets):
    facts, paths, rows = websocketd, proxy, sockets
    proxy = "".join(
        '<tr><td><code>%s</code></td><td><code>%s</code></td><td class="tkt-hub-%s">%s</td></tr>'
        % (esc(r["path"]), esc(r["to"]), esc(r["state"]), esc(r["state"]))
        for r in paths
    )
    code = "<code>%s</code>"
    if facts["up"]:
        now = '<span class="tkt-hub-up">up</span>'
    else:
        now = '<span class="tkt-hub-down">down</span>: nothing answers on <code>127.0.0.1:%d</code>; ' % port
        now += code % "tkt services start hub"
    kv = [
        ("State", now),
        ("Websocket", code % esc("ws://<host>:%d%s" % (port, hublib.MUX))),
        ("Published", code % esc(facts["published"])),
        ("Image", code % esc(facts["image"])),
        ("Server", code % esc(" ".join(facts["server"]))),
        ("Flags", " ".join(code % esc(f) for f in facts["flags"])),
        ("Per connection", code % esc(" ".join(facts["program"]))),
        ("Framing", "One websocket message per line on stdin and stdout; each line a json frame."),
    ]
    row = '<tr><td class="tktDspLabel">%s:</td><td class="tktDspValue">%s</td></tr>'
    table = "".join(row % (esc(k), v) for k, v in kv)
    socks = "".join(
        '<tr><td><span class="tkt-plugin-chip" data-plugin="%s">%s</span></td><td>%s</td><td>%s</td></tr>'
        % (
            esc(json.dumps(dict(zip(("name", "concern"), r["name"].split("/", 1))))),
            esc(r["name"]),
            esc(", ".join(a or "(none)" for a in r["args"])),
            esc(r["description"]),
        )
        for r in rows
    )
    bodies = {
        "websocketd": help_link("websocketd", "Websocketd") + '<table class="label-value">%s</table>' % table,
        "proxy": help_link("proxy", "Proxy")
        + '<table class="tkt-hub-socks"><tr><th>Path</th><th>Goes to</th><th>Now</th></tr>%s</table>'
        "<p>The ingress on <code>127.0.0.1:%d</code>, nginx, is the one published port for every docker service; "
        "a page whose service is waiting gets a page that retries.</p>" % (proxy, port),
        "sockets": help_link("web-sockets", "Web Sockets")
        + '<table class="tkt-hub-socks"><tr><th>Socket</th><th>Example args</th>'
        "<th>About</th></tr>%s</table><p>Each is a plugin's <code>websocket.js</code>.</p>" % socks,
    }
    panels = "".join(
        '<div class="tkt-tab-panel" data-tab="%s"%s>%s</div>' % (key, "" if i == 0 else " hidden", bodies[key])
        for i, (key, _) in enumerate(TABS)
    )
    links = [(BASE + "/demo", "Demo", " shy"), (os.path.dirname(BASE) + "/harness", "Harness", "")]
    tail = '<span class="tkt-tabs">%s</span>' % "".join(
        '<a href="%s" class="tkt-tab%s">%s</a>' % (esc(h), shy, esc(n)) for h, n, shy in links
    )
    opts = {"kind": "tkt-card-hub", "attrs": {"data-base": BASE}, "spa": {"auto": True}}
    return '<div id="tkt-hub">\n%s</div>\n' % ui.card("", panels, tabs=TABS, tail=tail, **opts)


@app.get("/state")
@answers_json
def state(request):
    """Whether websocketd answers, and on which port: all a page needs before it opens the hub's websocket."""
    port = hublib.port()
    found = {"websocketd": {"up": hublib.answers(port), "port": port}}
    return Response(json.dumps(found), 200, {"Content-Type": "application/json"})


class Demo(BaseView):
    """A card for each socket and example arg, all of them over the page's one websocket."""

    at, title, styles, scripts = "urn:tkt:plugin:hub/demo", "Hub demo", ("hub.css",), ("mux.js",)

    def page_html(self, request):
        host = (request.headers.get("Host") or "127.0.0.1").rsplit(":", 1)[0]
        ws = "ws://%s:%d%s" % (host, hublib.port(), hublib.MUX)
        cards = []
        for s in sockets():
            for arg in s["args"]:
                head = '%s%s <span class="tkt-hub-sock-state">closed</span>' % (
                    esc(s["name"]),
                    " " + esc(arg) if arg else "",
                )
                body = (
                    '<p class="tkt-hub-about">%s</p><div class="tkt-hub-row"><button type="button" data-do="open">Open</button>'
                    '<button type="button" data-do="close">Close</button><input type="text" placeholder="a line to send">'
                    '<button type="button" data-do="send">Send</button></div><pre class="tkt-hub-log"></pre>'
                    % esc(s["description"])
                )
                cards.append(
                    ui.card(head, body, kind="tkt-hub-sock", attrs={"data-socket": s["name"], "data-arg": arg})
                )
        about = '<p>One websocket to <code>%s</code>; each card below is a socket on it. Sockets: <span id="tkt-hub-names">-</span></p>'
        top = ui.card('Hub <span id="tkt-hub-state">connecting</span>', about % esc(ws))
        body = '<div id="tkt-hub" data-ws="%s">\n%s%s</div>\n' % (esc(ws), top, "".join(cards))
        return body + '<script src="%s/demo.js"></script>\n' % esc(BASE)


Demo.route(app, "/demo")


def dereference(raw):
    """A urn read, as an api request reads it: a field or a section as plain text, anything else as its json view;
    an action is refused, since a get runs nothing."""
    from libtkt.urn import Urn

    try:
        urn = Urn.parse(raw)
    except ValueError as e:
        return Response(json.dumps({"error": str(e)}), 400, {"Content-Type": "application/json"})
    if urn.helper is not None:
        return Response(
            json.dumps({"error": "%s names an action, which is run, not read" % urn}),
            405,
            {"Content-Type": "application/json"},
        )
    try:
        there = urn.exists()
    except NotImplementedError as e:
        return Response(json.dumps({"error": str(e)}), 404, {"Content-Type": "application/json"})
    if not there:
        return Response(
            json.dumps({"error": "no %s %s" % (urn.noun, urn.id)}), 404, {"Content-Type": "application/json"}
        )
    read = ~urn
    # markdown's registered type, since fossil skins a text/plain reply as a page
    if urn.params.get("field") or urn.at:
        return Response(str(read), 200, {"Content-Type": "text/markdown; charset=utf-8"})
    return Response(json.dumps(read(format="json")), 200, {"Content-Type": "application/json"})


@app.get("/find")
def find(request):
    """What a bare name or a urn at the site's root names, by its short route; a page saying so when it names nothing."""
    # a section mark arrives escaped, since a browser would otherwise keep it as the fragment
    raw = (request.query_string or "").partition("text=")[2].lstrip("/").partition("?")[0].replace("%23", "#")
    text = unquote(raw)
    if text.startswith("!urn:"):
        return dereference(raw[1:])
    to = hublib.found_page(text, raw)
    if to:
        return Response.redirect(BASE.split("/ext/tkt/plugin/")[0] + to)
    return skinned("Not found", ui.card("Not found", "<p>Nothing here is named <code>%s</code>.</p>" % esc(text)), 404)


serve(app)
