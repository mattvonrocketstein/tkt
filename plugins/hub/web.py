"""The hub's pages: its sockets and websocketd's config at the root, and a demo of every socket at /demo."""

import http.client
import json
import os
import re
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response

import libtkt
from libtkt import hub as hublib, ui

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""


def card(label, body, kind="", attrs=None):
    return ui.card(label, body, kind=kind, attrs=attrs)


def page(title, body, scripts=()):
    tags = "".join('<script src="%s/%s"></script>\n' % (esc(BASE), s) for s in scripts)
    html = "<div class='fossil-doc' data-title='%s'>\n<link rel=\"stylesheet\" href=\"%s/hub.css\">\n%s%s</div>\n" % (
        esc(title),
        esc(BASE),
        body,
        tags,
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


def sockets():
    """Each contributed socket, with what its plugin's config says of it under websocket: a description and example args."""
    every = libtkt.config("plugins") or {}
    out = []
    for c in hublib.contributions():
        meta = (every.get(c["name"]) or {}).get("websocket") or {}
        out.append(dict(c, description=meta.get("description", ""), args=meta.get("args") or [""]))
    return out


def answers(port):
    """Whether websocketd itself answers behind the ingress: any reply but the ingress's own bad-gateway ones."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        conn.request("GET", "/")
        return conn.getresponse().status not in (502, 503, 504)
    except OSError:
        return False
    finally:
        conn.close()


def websocketd(port):
    """websocketd's command, flags, image and published port from the hub's compose file, and whether it answers."""
    svc = hublib.plugin.compose.yml
    entry = re.search(r"^    entrypoint: (\[.*\])$", svc, re.M)
    argv = json.loads(entry.group(1)) if entry else []
    flags = [a for a in argv[1:] if a.startswith("--")]
    image = re.search(r"^    image: (\S+)$", svc, re.M)
    published = re.search(r'^      - "(127\.0\.0\.1:[^"]+)"$', svc, re.M)
    up = answers(port)
    return {
        "up": up,
        "port": port,
        "image": image.group(1) if image else "",
        "published": published.group(1) if published else "",
        "server": argv[:1],
        "flags": flags,
        "program": argv[1 + len(flags) :],
    }


@app.get("/")
def index(request):
    """websocketd's config and the sockets the plugins contribute; format=json gives the same as json."""
    port = hublib.port()
    facts, rows = websocketd(port), sockets()
    if request.args.get("format") == "json":
        return Response(json.dumps({"websocketd": facts, "sockets": rows}), 200, {"Content-Type": "application/json"})
    kv = [
        ("State", "up" if facts["up"] else "down: nothing answers on 127.0.0.1:%d; tkt services start hub" % port),
        ("Websocket", "ws://<host>:%d/" % port),
        ("Published", facts["published"]),
        ("Image", facts["image"]),
        ("Server", " ".join(facts["server"])),
        ("Flags", " ".join(facts["flags"])),
        ("Per connection", " ".join(facts["program"])),
        ("Framing", "one websocket message per line on stdin and stdout; each line a json frame"),
    ]
    table = "".join("<tr><th>%s</th><td><code>%s</code></td></tr>" % (esc(k), esc(v)) for k, v in kv)
    socks = "".join(
        "<tr><td><code>%s</code></td><td><code>%s</code></td><td>%s</td><td>%s</td></tr>"
        % (esc(r["name"]), esc(r["dir"]), esc(", ".join(a or "(none)" for a in r["args"])), esc(r["description"]))
        for r in rows
    )
    body = (
        '<div id="tkt-hub">\n'
        + card("websocketd", '<table class="tkt-hub-kv">%s</table>' % table)
        + card(
            "Sockets",
            '<table class="tkt-hub-socks"><tr><th>Socket</th><th>Plugin folder</th><th>Example args</th>'
            "<th>About</th></tr>%s</table><p>Each is a plugin's <code>websocket.js</code>. Try them on the "
            '<a href="%s/demo">demo</a>; <a href="%s/?format=json">as json</a>.</p>' % (socks, esc(BASE), esc(BASE)),
        )
        + "</div>\n"
    )
    return page("Sockets", body)


@app.get("/state")
def state(request):
    """Whether websocketd answers, and on which port: all a page needs before it opens the hub's websocket."""
    port = hublib.port()
    found = {"websocketd": {"up": answers(port), "port": port}}
    return Response(json.dumps(found), 200, {"Content-Type": "application/json"})


@app.get("/demo")
def demo(request):
    """A card for each socket and example arg, all of them over the page's one websocket."""
    host = (request.headers.get("Host") or "127.0.0.1").rsplit(":", 1)[0]
    ws = "ws://%s:%d/" % (host, hublib.port())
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
            cards.append(card(head, body, "tkt-hub-sock", {"data-socket": s["name"], "data-arg": arg}))
    top = card(
        'Hub <span id="tkt-hub-state">connecting</span>',
        "<p>One websocket to <code>%s</code>; each card below "
        'is a socket on it. Sockets: <span id="tkt-hub-names">-</span></p>' % esc(ws),
    )
    body = '<div id="tkt-hub" data-ws="%s">\n%s%s</div>\n' % (esc(ws), top, "".join(cards))
    return page("Hub demo", body, ("mux.js", "demo.js"))


def serve(app):
    """Run the app for the one request fossil handed tkt, mounted at this plugin's address."""
    env = os.environ
    root = Microdot()
    root.mount(app, url_prefix=env.get("SCRIPT_NAME") or "")
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


serve(app)
