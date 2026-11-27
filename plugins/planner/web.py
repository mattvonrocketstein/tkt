"""The planner plugin's pages: symbolist, which takes one touch point posted from a ticket's Touch Points card, and
runs its xref search as the symbolist-xref action's job."""

import json
import os
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response

from libtkt import ui
from libtkt.planner.xref import src_at, symbol

app = Microdot()
HTML = {"Content-Type": "text/html; charset=utf-8"}
SHOWN = ("site", "at", "line", "kind", "confidence", "note")


def page(title, body, kind=""):
    return "<div class='fossil-doc' data-title='%s'>\n%s</div>\n" % (esc(title), ui.card(esc(title), body, kind=kind))


def assets() -> str:
    """The touch-points script and style, whose chip and json toggle the page's own script draws with."""
    base = esc(os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/planner")
    return (
        '<link rel="stylesheet" href="%s/touch-points.css">\n<script src="%s/touch-points.js"></script>\n'
        '<script src="%s/symbolist.js"></script>\n' % (base, base, base)
    )


def point_body(point: dict) -> str:
    """The point's chip, its fields as a table, and the whole of it as json, hidden until its toggle shows it; then
    the job's log and the results, which the page's script fills."""
    rows = "".join(
        "<tr><th>%s</th><td><code>%s</code></td></tr>" % (k, esc(str(point[k]))) for k in SHOWN if point.get(k)
    )
    data = json.dumps(point).replace("</", "<\\/")
    return (
        '<div class="tkt-symbolist-view" data-searchable="%s"><div class="tkt-symbolist-chip"></div><table>%s</table></div>\n'
        '<div class="tkt-symbolist-json" hidden><pre>%s</pre></div>\n'
        '<div class="tkt-symbolist-log"><div class="tkt-symbolist-log-head"></div><pre hidden></pre></div>\n'
        '<div class="tkt-symbolist-results"></div>\n'
        '<script type="application/json" class="tkt-symbolist-point">%s</script>\n'
        % ("1" if src_at(point) else "", rows, esc(json.dumps(point, indent=2)), data)
    )


@app.post("/symbolist")
def symbolist(request):
    """One touch point, posted as json in the form's point field; the page's script runs the xref search for ?xref."""
    try:
        point = json.loads((request.form or {}).get("point") or "")
    except ValueError:
        point = None
    if not isinstance(point, dict):
        return Response("no touch point posted", 400, {"Content-Type": "text/plain; charset=utf-8"})
    name = symbol(point)
    title = "Symbolist: @%s" % name if name else "Symbolist: %s" % (src_at(point) or ("", point.get("at") or ""))[1]
    return Response(page(title, point_body(point), kind="tkt-card-symbolist") + assets(), 200, HTML)


@app.get("/symbolist")
def symbolist_get(request):
    return Response(page("Symbolist", "<p>Open a site from a ticket's Touch Points to post it here.</p>"), 200, HTML)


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
