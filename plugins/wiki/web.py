"""wiki's pages: the index of wiki pages, and each page's own, as views of its urns."""

import json
from html import escape as esc
from urllib.parse import quote

from microdot.wsgi import Microdot

from libtkt import views
from libtkt.views import home, serve
from libtkt.wiki import TEMPLATES, Page, is_singleton

app = Microdot()


class Wiki(views.Resource, Page):
    plural = "Wiki Pages"

    @classmethod
    def listing(cls, request):
        """The index's rows as json, each with its urn, its address here, its tags and whether it is a favorite; with of,
        only the pages whose parent or template is that page."""
        metas = Page.metas()
        of = request.args.get("of")

        picked = None
        if cls.sorts(request) == ["?"] and not of:
            picked = {p.id for p in Page.objects.order_by("?")[: cls.limit(request) or 1]}

        def kept(page):
            m = metas.get(page) or {}
            return (picked is None or page in picked) and (not of or of in (m.get("parent"), m.get("template")))

        def tags(page):
            got = (metas.get(page) or {}).get("tags")
            return json.loads(got) if isinstance(got, str) else got or []

        def lineage(page):
            m = metas.get(page) or {}
            kids = m.get("children")
            try:
                kids = json.loads(kids) if isinstance(kids, str) else kids
            except ValueError:
                kids = None
            return {
                "parent": m.get("parent"),
                "template": m.get("template"),
                "children": kids if isinstance(kids, list) else [],
            }

        return [
            dict(
                cls(cls.held_kind, p["page"]).brief(),
                page=p["page"],
                size=p["size"] or 0,
                edits=p["edits"],
                created=p["created"],
                mtime=p["mtime"],
                favorite=bool((metas.get(p["page"]) or {}).get("favorite")),
                template=p["page"].startswith(TEMPLATES),
                singleton=p["page"].startswith(TEMPLATES)
                and is_singleton((metas.get(p["page"]) or {}).get("singleton")),
                tags=tags(p["page"]),
                lineage=lineage(p["page"]),
            )
            for p in Page.all()
            if kept(p["page"])
        ]

    scripts = ("tree.js",)

    @classmethod
    def index(cls, request):
        """The page tree, drawn by tree.js from this page's own json; with of, that page's children and instances."""
        of = request.args.get("of")
        shown = (
            ' <span class="label tkt-wiki-of">Children and instances of <a href="%s">%s</a> · <a href="%s">all pages</a></span>'
            % (esc(cls.own(of)), esc(of), esc(cls.own()))
            if of
            else ""
        )
        src = "%s?format=json%s" % (cls.own(), "&of=" + quote(of, safe="/") if of else "")
        return (
            '<div class="submenu"><a class="label tkt-wikinew" href="%s/wikinew">New Page</a>%s</div>\n'
            '<div class="tkt-wtree-box" data-src="%s"></div>\n' % (home(), shown, esc(src))
        )

    def detail(self, request):
        """Fossil's own page for it, served here, its links to wiki pages made links here."""
        return self.proxy("/wiki?name=%s" % quote(self.page, safe="/"), {home() + "/wiki?name=": self.own() + "?id="})


Wiki.mount(app)
serve(app)
