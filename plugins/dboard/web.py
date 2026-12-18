"""dboard's pages: the dashboard index, and one page per dashboard, a grid of containers, as kanban's boards are."""

from html import escape as esc

from microdot.wsgi import Microdot

from libtkt import session, ui
from libtkt.dboard import Dboard, plugin
from libtkt.views import BaseView, ViewPane, answers_json, as_json, files, home, serve, skinned, wanted_json

app = Microdot()


def card(label, body, spa=None, attrs=None):
    return ui.card(label, body, kind="tkt-card-rsrc tkt-card-report", controls=True, spa=spa, attrs=attrs)


class Boards(BaseView):
    """Every dashboard as a link; its json is each one's brief."""

    at, title = "urn:tkt:dboard", "Dashboards"

    def page_json(self, request):
        return [Dboard("dboard", name).brief() for name in plugin.panes()]

    def page_html(self, request):
        found = plugin.panes()
        if not found:
            return card(
                "Dashboards", "<p>No dashboards. Add one under <code>plugins.dboard.boards</code> in tkt.json.</p>\n"
            )
        rows = "".join(
            '<li><a href="%s/%s">%s</a></li>\n' % (esc(files()), esc(n), esc(Dboard("dboard", n).label)) for n in found
        )
        return card("Dashboards", '<ul class="tkt-kanban-boards">\n%s</ul>\n' % rows)


class BoardView(BaseView):
    """One dashboard: its card marks its urn, and ui.js fills it with the dashboard's grid."""

    title, marked = "Dashboard", False

    def __init__(self, board):
        self.board = board

    def page_urn(self, request):
        return self.board

    def page_json(self, request):
        return dict(self.board.spec, label=self.board.label)

    def page_html(self, request):
        name, urn = self.board.id, str(self.board)
        head = '<link rel="stylesheet" href="%s/dboard.css">\n' % esc(files())
        head += '<script defer src="%s/ui.js"></script>\n' % esc(files())
        body = '<div data-tkt-dboard data-api="%s/api/%s"></div>\n' % (esc(files()), esc(name))
        attrs = {"data-tkt-subtitle-urn": urn, "data-urn": urn}
        # the tabs link by the hub's short route
        return (
            plugin.chip(name, home() + "/dboard")
            + head
            + card(esc(self.board.label), body, spa={"auto": True}, attrs=attrs)
        )


@app.get("/")
@answers_json
def root(request):
    """The default dashboard: the one named default, else the first; the index when there are none, or as json."""
    if wanted_json(request):
        return Boards().respond(request)
    return ViewPane(plugin.panes()).home() or Boards().respond(request)


Boards.route(app, "/boards")


@app.get("/api")
@answers_json
def api_all(request):
    """Every dashboard showing now, its config by name, as plugins.dboard.boards in the schema."""
    return plugin.panes()


@app.get("/api/<name>")
@answers_json
def api(request, name):
    """One dashboard's config, its label filled in from its name."""
    board = Dboard("dboard", name)
    if not board.exists():
        return {"error": "no dboard named %s" % name}, 404
    host, spec = request.headers.get("Host") or "", dict(board.spec, label=board.label)
    spec["containers"] = [
        dict(c, src=session.client(host, [c["channel"]])) if c.get("type") == "session" else c
        for c in spec.get("containers") or []
    ]
    return spec


@app.get("/<name>")
@answers_json
def view(request, name):
    board = Dboard("dboard", name)
    if not board.exists():
        if wanted_json(request):
            return as_json({"error": "no dboard %s" % name}, 404)
        return skinned("404", "<p>no dboard %s</p>\n" % esc(name), 404)
    return BoardView(board).respond(request)


serve(app)
