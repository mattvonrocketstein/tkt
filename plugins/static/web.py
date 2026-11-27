"""static's pages: the sites, each opened in a card through the hub; and the fallback fossil serves under site/ when the
service worker missed a request, which boots the worker and tries once more."""

import json
import os
import subprocess
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response

from libtkt.ui import card

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""


def sites():
    me = os.environ.get("TKT_SELF") or "tkt"
    out = subprocess.run(
        ["bash", "-c", '"$@"', "_", me, "config", "plugins.static.websocket.sites"], capture_output=True, text=True
    )
    return json.loads(out.stdout or "null") or {}


@app.get("/")
def index(request):
    rows = "".join(
        '<tr><td><a href="%s/%s"><code>%s</code></a></td><td><code>%s</code></td><td>%s</td><td><button type="button" data-static-open="%s" '
        'data-label="%s">Open</button></td></tr>'
        % (esc(BASE), esc(n), esc(n), esc(s.get("path", "")), esc(s.get("description", "")), esc(n), esc(n))
        for n, s in sites().items()
    )
    body = card(
        "Static",
        '<table class="tkt-static-sites"><tr><th>Site</th><th>Folder</th><th>About</th><th></th></tr>%s</table>'
        "<p>Each opens in a card below, served by the hub's static socket through a service worker; fossil serves none of its files. "
        "A folder is the static plugin's own for the plugin placeholder, a path inside the tkt binary when it starts with /zip, "
        "else one in the project. The hub has to be running: <code>tkt services start hub</code>.</p>" % rows,
    )
    html = "<div class='fossil-doc' data-title='Static'>\n%s<script src=\"%s/static.js\"></script>\n</div>\n" % (
        body,
        esc(BASE),
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


@app.get("/plugins.json")
def plugins(request):
    """Each active plugin's live page: its main, else its own page when a menu entry has no url, else its first menu url."""
    me = os.environ.get("TKT_SELF") or "tkt"
    out = subprocess.run(["bash", "-c", '"$@"', "_", me, "config", "plugins"], capture_output=True, text=True)
    pages = {}
    for name, conf in (json.loads(out.stdout or "null") or {}).items():
        urls = [m.get("url") for m in (conf or {}).get("menu") or [] if isinstance(m, dict) and "label" in m]
        if (conf or {}).get("main"):
            pages[name] = conf["main"]
        elif urls:
            pages[name] = "/ext/tkt/plugin/" + name if None in urls else urls[0]
    return Response(json.dumps(pages), 200, {"Content-Type": "application/json"})


@app.get("/<name>")
@app.get("/<name>/")
def one(request, name):
    return one_at(request, name, "")


@app.get("/<name>/<path:rest>")
def one_at(request, name, rest):
    site = sites().get(name)
    if site is None:
        html = (
            "<div class='fossil-doc' data-title='Static'>\n<p>static: no site named <code>%s</code>.</p>\n</div>\n"
            % esc(name)
        )
        return Response(html, 404, {"Content-Type": "text/html; charset=utf-8"})
    back = request.args.get("back") or ""
    if not back.startswith("/") or back.startswith("//"):
        back = ""
    title = request.args.get("back_title") or ""
    html = (
        '<div class=\'fossil-doc\' data-title=\'%s\'>\n<script src="%s/static.js" data-static-preload="%s" data-static-path="%s"'
        ' data-static-back="%s" data-static-back-title="%s"></script>\n</div>\n'
        % (esc(name), esc(BASE), esc(name), esc(rest), esc(back), esc(title))
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


@app.get("/site/<path:rest>")
def fallback(request, rest):
    html = (
        '<!doctype html><meta charset="utf-8"><title>static</title><body>static: starting the service worker'
        '<script src="%s/static.js" data-boot></script></body>' % esc(BASE)
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"})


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
