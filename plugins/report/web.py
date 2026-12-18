"""report's pages: the list of reports, and each report by its name, fossil's own page for it served at this address."""

import json
from html import escape as esc
from urllib.parse import quote_plus

from microdot.wsgi import Microdot, Response

from libtkt.report import Report
from libtkt.urn import slug
from libtkt import views
from libtkt.views import home, proxied, serve

app = Microdot()


class Reports(views.Resource, Report):
    plural = "Reports"
    title = Report.title

    @classmethod
    def index(cls, request):
        """Every report as a table row, with fossil's own pages to edit or copy it."""
        row = '<tr><td><a href="%s">%s</a></td><td>%s</td><td>%s</td><td><span class="tkt-report-chip" data-report="%s"></span></td></tr>'
        chip = lambda r: json.dumps(
            {
                "id": slug(r["title"]),
                "title": r["title"],
                "rn": r["rn"],
                "href": cls.link(slug(r["title"])),
                "home": home(),
                "icon": False,
                "label": False,
            }
        )
        when = lambda r: (
            '<time class="tkt-ago" datetime="%s">%s</time>' % (esc(r["mtime"]), esc(r["mtime"])) if r["mtime"] else ""
        )
        rows = "".join(
            row % (esc(cls.link(slug(r["title"]))), esc(r["title"]), esc(r["owner"]), when(r), esc(chip(r)))
            for r in Report.rows()
        )
        return (
            '<div class="submenu"><a class="label tkt-subicon" href="%s/rptnew" title="New report">'
            '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M12 5l0 14"/><path d="M5 12l14 0"/></svg><span>New Report</span></a>'
            '<a class="label tkt-subicon" href="%s/ext/tkt/plugin/dboard" title="Dashboard">'
            '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M5 4h4a1 1 0 0 1 1 1v6a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-6a1 1 0 0 1 1 -1"/><path d="M5 16h4a1 1 0 0 1 1 1v2a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-2a1 1 0 0 1 1 -1"/>'
            '<path d="M15 12h4a1 1 0 0 1 1 1v6a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-6a1 1 0 0 1 1 -1"/><path d="M15 4h4a1 1 0 0 1 1 1v2a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-2a1 1 0 0 1 1 -1"/></svg>'
            "<span>Dashboard</span></a></div>\n"
            '<table class="report tkt-report-list"><thead><tr><th>Report</th><th>Owner</th><th>Updated</th><th>Actions</th></tr></thead>'
            "<tbody>%s</tbody></table>\n" % (home(), home(), rows)
        )

    @classmethod
    def listing(cls, request):
        return [dict(cls(cls.held_kind, slug(t)).brief(), title=t) for t in Report.all()]

    def render_json(self, **asked):
        named = type(self)(self.held_kind, self.canonical.id)
        return dict(Report.render_json(self, **asked), href=home() + named.href, page=home() + named.page)

    def page_json(self, request):
        """Its json view, its query args its filters and its page."""
        asked = {k: request.args.get(k) for k in request.args if k != "format"}
        return ~type(self)(self.kind, self.id, "", dict(asked, format="json"))

    def detail(self, request):
        """The report's page under its canonical name; any other spelling is a redirect there."""
        named = self.canonical
        if named.id != self.id:
            return Response.redirect(home() + named.href)
        here, title = home() + named.href, quote_plus(self.title)
        # the page's base and its links to itself and to the report list name fossil's addresses
        swaps = {
            home() + "/rptview?tablist=1&amp;title=" + title: here + "?tablist=1",
            home() + "/reportlist?title=" + title: home() + self.list_route,
            home() + '/rptview">': here + '">',
        }
        return proxied(self.page + ("&tablist=1" if request.args.get("tablist") else ""), swaps)


Reports.mount(app)
serve(app)
