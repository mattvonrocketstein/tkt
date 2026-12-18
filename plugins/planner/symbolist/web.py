"""The symbolist concern's page, urn:tkt:plugin:planner/symbolist: it takes one point posted from a ticket's
Microscope card, and runs its xref search as the symbolist-xref action's job."""

import json
import os
import re
from html import escape as esc
from microdot.wsgi import Microdot, Response

from libtkt import git, ui, urn
from libtkt.planner.symbolist.xref import definitions, search, src_at, symbol
from libtkt.planner.symbolist import callgraph
from libtkt.views import BaseView, serve

app = Microdot()
HTML = {"Content-Type": "text/html; charset=utf-8"}
TEXT = {"Content-Type": "text/plain; charset=utf-8"}
JSON = {"Content-Type": "application/json; charset=utf-8"}
SYMBOL = re.compile(r"[A-Za-z_]\w*")


def page(title, body, kind=""):
    return "<div class='fossil-doc' data-title='%s'>\n%s</div>\n" % (esc(title), ui.card(esc(title), body, kind=kind))


def assets() -> str:
    """The planner's microscope script and style, whose chip and json toggle the page's own script draws with."""
    own = os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/planner/symbolist"
    base, own = esc(own.rsplit("/", 1)[0]), esc(own)
    return (
        '<link rel="stylesheet" href="%s/microscope.css">\n<script src="%s/microscope.js"></script>\n'
        '<script src="%s/symbolist.js"></script>\n' % (base, base, own)
    )


def point_body(point: dict, posted: bool = False) -> str:
    """The places the page's script fills from the page's json: the point's chip, the json itself hidden until its
    toggle shows it, and the results; a posted point, which has no address to ask, comes with the page instead."""
    data = '<script type="application/json" class="tkt-symbolist-point">%s</script>\n' % json.dumps(point).replace(
        "</", "<\\/"
    )
    return (
        '<div class="tkt-symbolist-view" data-searchable="%s"><div class="tkt-symbolist-chip"></div></div>\n'
        '<div class="tkt-symbolist-json" hidden><pre></pre></div>\n'
        '<div class="tkt-symbolist-results"></div>\n%s'
        % ("1" if src_at(point) or not point.get("at") and symbol(point) else "", data if posted else "")
    )


@app.post("/")
def symbolist(request):
    """One point, posted as json in the form's point field; the page's script runs the xref search for ?xref."""
    try:
        point = json.loads((request.form or {}).get("point") or "")
    except ValueError:
        point = None
    if not isinstance(point, dict):
        return Response("no point posted", 400, TEXT)
    return PointView(point).respond(request)


@app.get("/")
def symbolist_get(request):
    """A symbol's page for symbol, a file's for path, else how to reach either; fossil takes a name param as the page's
    own path, so the symbol cannot be name."""
    args = request.args or {}
    path, name = args.get("path") or "", args.get("symbol") or ""
    if path:
        return at_file(request, path)
    if not name:
        body = "<p>Open a site from a ticket's Microscope to post it here, name a symbol as ?symbol=tree_at, or a file after #, as #plugins/ui/web/ui.js:10.</p>"
        return Response(page("Symbolist", body) + assets(), 200, HTML)
    if not SYMBOL.fullmatch(name):
        return Response("not a symbol name: %s" % name, 400, TEXT)
    return PointView({"site": name}).respond(request)


@app.get("/callgraph.json")
def symbolist_callgraph(request):
    """A definition's callers and callees in this repo as OpenWiki's graph json, by its callgraph module."""
    args = request.args or {}
    graph = callgraph.callgraph(
        os.path.dirname(git.find_git_dir()),
        args.get("symbol") or "",
        path=args.get("path") or "",
        hops=int(args.get("hops") or 1),
        zoom=args.get("zoom") or "symbol",
        side=args.get("side") or "both",
        same_family=args.get("family") != "0",
        resolve=args.get("resolve") or "all",
        tests=args.get("tests") == "1",
        provider="fs",
        merge=args.get("merge") == "1",
        kinds=args.get("kinds") or "callables",
        private=args.get("private") == "1",
    )
    return Response(json.dumps(graph.json()), 200, JSON)


@app.get("/<path:path>")
def symbolist_file(request, path):
    """A file's symbolist view, its project path below this page, with a symbol of it in symbol or its lines in line,
    10 or 10-20, as urn:tkt:src:fs::<path>#L10;view=symbolist routes it; path in the query serves a path fossil
    refuses below a page."""
    return at_file(request, path)


def at_file(request, path):
    """The file's point: its symbol as the site when symbol names one, else its lines when line gives them."""
    args = request.args or {}
    name, m = args.get("symbol") or "", re.fullmatch(r"(\d+)(?:-(\d+))?", args.get("line") or "")
    if name and not SYMBOL.fullmatch(name):
        return Response("not a symbol name: %s" % name, 400, TEXT)
    at = "urn:tkt:src:fs::" + path.strip("/")
    if not urn.Src.split(at[len("urn:tkt:src:") :]):
        return Response("not a project path: %s" % path, 400, TEXT)
    if name:
        return PointView({"at": at, "site": name}).respond(request)
    if m:
        at += "#L%s" % m[1] + ("-L%s" % m[2] if m[2] else "")
        return PointView({"at": at, "line": urn.Src("src", at[len("urn:tkt:src:") :]).lines}).respond(request)
    return PointView({"at": at}).respond(request)


class PointView(BaseView):
    """One point's page, marked with its urn in the symbolist view, or as json its urn's fields and the point."""

    def __init__(self, point: dict):
        self.point = point

    @staticmethod
    def head() -> str:
        return assets()

    def page_urn(self, request):
        own = urn.Urn.load("urn:tkt:plugin:planner/symbolist")
        if self.alone():
            return own(symbol=symbol(self.point))
        named = {"symbol": symbol(self.point)} if self.point.get("site") else {}
        try:
            return urn.Urn.load(self.point.get("at"))(view="symbolist", **named)
        except (ValueError, TypeError):
            return own

    def alone(self) -> bool:
        """Whether the point is a symbol alone, at no file."""
        return not self.point.get("at") and bool(symbol(self.point))

    def page_title(self, request) -> str:
        name = symbol(self.point)
        return (
            "Symbolist: @%s" % name
            if name
            else "Symbolist: %s" % (src_at(self.point) or ("", self.point.get("at") or ""))[1]
        )

    def page_html(self, request):
        posted = request.method == "POST"
        return ui.card(esc(self.page_title(request)), point_body(self.point, posted), kind="tkt-card-symbolist")

    def page_json(self, request):
        """The urn's fields and the point, then for a point that names a symbol the files that mention it, by git grep
        as the xref job's first search finds them, else its file's definitions."""
        found = mentions(self.point) if symbol(self.point) else definitions(self.point)
        return dict(self.page_urn(request).to_json(), point=self.point, **found)


def mentions(point: dict) -> dict:
    """The xref job's grep search for the point's symbol, its log left out."""
    found = search(point, 1, say=lambda line: None)
    return {k: found.get(k) for k in ("name", "ref", "files", "total", "ok", "error") if k in found}


serve(app)
