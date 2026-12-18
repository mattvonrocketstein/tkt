"""static's pages: the sites, each opened in a card through the hub; a site's own page, where it is the spa; and the
fallback fossil serves under site/ when the service worker missed a request, which boots the worker and tries once more."""

import json
import os
import subprocess
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt.ui import card
from libtkt.urn import Urn
from libtkt.views import BaseView, as_json, files, serve, skinned

app = Microdot()


def config(key):
    me = os.environ.get("TKT_SELF") or "tkt"
    out = subprocess.run(["bash", "-c", '"$@"', "_", me, "config", key], capture_output=True, text=True)
    return json.loads(out.stdout or "null") or {}


class Sites(BaseView):
    at, title = "urn:tkt:plugin:static", "Static"

    def page_html(self, request):
        rows = "".join(
            '<tr><td><a href="%s/%s"><code>%s</code></a></td><td><code>%s</code></td><td>%s</td><td><button type="button" data-static-open="%s" '
            'data-label="%s">Open</button></td></tr>'
            % (esc(files()), esc(n), esc(n), esc(s.get("path", "")), esc(s.get("description", "")), esc(n), esc(n))
            for n, s in config("plugins.static.websocket.sites").items()
        )
        body = card(
            "Static",
            '<table class="tkt-static-sites"><tr><th>Site</th><th>Folder</th><th>About</th><th></th></tr>%s</table>'
            "<p>Each opens in a card below, served by the hub's static socket through a service worker; fossil serves none of its files. "
            "A folder is the static plugin's own for the plugin placeholder, a path inside the tkt binary when it starts with /zip, "
            "else one in the project. The hub has to be running: <code>tkt services start hub</code>.</p>" % rows,
        )
        return body + '<script src="%s/static.js"></script>\n' % esc(files())


class Site(BaseView):
    """A site's own page, whose script marks it."""

    marked = False

    def __init__(self, name, rest):
        self.name, self.rest, self.title = name, rest, name

    def page_urn(self, request):
        return Urn("static", self.name)

    def page_html(self, request):
        if self.name not in config("plugins.static.websocket.sites"):
            return skinned("Static", "<p>static: no site named <code>%s</code>.</p>" % esc(self.name), 404)
        back = request.args.get("back") or ""
        if not back.startswith("/") or back.startswith("//"):
            back = ""
        return (
            '<script src="%s/static.js" data-static-preload="%s" data-static-path="%s" data-static-back="%s" data-static-back-title="%s"'
            ' data-tkt-subtitle-urn="%s"></script>\n'
            % (
                esc(files()),
                esc(self.name),
                esc(self.rest),
                esc(back),
                esc(request.args.get("back_title") or ""),
                esc(str(self.page_urn(request))),
            )
        )


@app.get("/plugins.json")
def plugins(request):
    """Each active plugin's live page: its main, else its own page when a menu entry has no url, else its first menu url."""
    pages = {}
    for name, conf in config("plugins").items():
        urls = [m.get("url") for m in (conf or {}).get("menu") or [] if isinstance(m, dict) and "label" in m]
        if (conf or {}).get("main"):
            pages[name] = conf["main"]
        elif urls:
            pages[name] = "/ext/tkt/plugin/" + name if None in urls else urls[0]
    return as_json(pages)


@app.get("/site/<path:rest>")
def fallback(request, rest):
    """Registered ahead of the site routes, which would otherwise take a path under site/ as a site of that name."""
    html = (
        '<!doctype html><meta charset="utf-8"><title>static</title><body>static: starting the service worker'
        '<script src="%s/static.js" data-boot></script></body>' % esc(files())
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"})


@app.get("/<name>")
@app.get("/<name>/")
@app.get("/<name>/<path:rest>")
def one(request, name, rest=""):
    return Site(name, rest).respond(request)


Sites.route(app)
serve(app)
