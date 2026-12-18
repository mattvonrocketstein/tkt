"""ticket's pages: the ticket list, and each ticket's own, fossil's pages for them served at this address; each as json
on request, a ticket's with its fields, each choice field's choices and its open blockers."""

from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt.ticket import Comment, tickets
from libtkt.paging import Mapped
from libtkt.urn import Ticket
from libtkt import views
from libtkt.views import as_json, home, proxied, serve, skinned, wanted_json

app = Microdot()


class Tickets(views.Resource, Ticket):
    plural = "Tickets"

    # the report the list page is
    listed_by = "/ext/tkt/plugin/report/recent-activity"

    @classmethod
    def index(cls, request):
        """The ticket report this kind lists itself with, served here and marked with the kind's own urn."""
        mark = '<meta name="tkt-urn" content="%s">\n</head>' % esc(str(cls(cls.held_kind, "")))
        return proxied(cls.listed_by, {"</head>": mark})

    def detail(self, request):
        """Fossil's page for it, served here, its links to tickets made links here."""
        return self.proxy("/tktview/%s" % self.id, {home() + "/tktview/": self.own()})

    @classmethod
    def listing(cls, request):
        """Every ticket's brief; with ids, a comma list, or a sort or limit, only those tickets, each with its fields,
        its mtime and open blockers."""
        ids = request.args.get("ids")
        full = lambda ids: [dict(cls[t["id"]].brief(), **t) for t in tickets(ids)]
        if ids:
            return full(ids.lower().split(","))
        if cls.sorts(request) or cls.limit(request) is not None:
            return Mapped(super().listing(request), lambda rows: full([t["id"] for t in rows]))
        return super().listing(request)


@app.route("/comment/<id>")
def comment(request, id):
    """A comment's place on its ticket's page; as json, the comment."""
    try:
        row = Comment("comment", id).row()
    except ValueError as e:
        return (
            as_json({"error": str(e)}, 404)
            if wanted_json(request)
            else skinned("Not found", "<p>%s</p>" % esc(str(e)), 404)
        )
    if wanted_json(request):
        return as_json(dict(row, urn="urn:tkt:comment:%s" % row["hash"][:10]))
    return Response(
        status_code=302, headers={"Location": "%s/tktview/%s#comment-%s" % (home(), row["ticket"], row["rid"])}
    )


Tickets.mount(app)
if __name__ == "__main__":
    serve(app)
