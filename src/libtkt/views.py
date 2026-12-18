"""Plugin pages as Microdot views: a Resource is mixed into a urn's class, so a kind's list page and each urn's detail
page are its own methods, and serve runs an app for the one request fossil hands a plugin's page."""

import json
import os
import re
from html import escape as esc
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response, redirect

from .objects import field
from .paging import WINDOW, Mapped, page, window

NONCE = re.compile(rb"'nonce-([0-9a-f]{16,})'")
# the path under a plugin's address where its app answers with its own route table
ROUTES = "/_routes"


def serve(app):
    """Run a Microdot app for this request, mounted at the plugin's address, since Microdot matches whole paths."""
    env = os.environ
    root = Microdot()
    root.get((env.get("SCRIPT_NAME") or "") + ROUTES)(lambda request: as_json(routes(app)))
    root.mount(app, url_prefix=env.get("SCRIPT_NAME") or "")

    # the menu's topology chip asks every page for its graph, so a page with none answers that it has none
    def no_topology(request, response):
        return as_json(None) if response.status_code == 404 and request.path.endswith("/topo.json") else response

    root.after_request(no_topology)
    root.after_error_request(no_topology)
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


def answers_json(handler):
    """Mark a route's handler as one that answers json, alone or when asked, for the route table."""
    handler.answers_json = True
    return handler


def routes(app) -> list:
    """The app's route table, each route a view class serves with that view's urn, tabs, kind, and whether it has
    json of its own; a route marked as answering json, named as a json file or served by a view's own respond has
    json too. A route's summary is its handler's docstring, else its view's."""
    table = []
    for methods, pattern, handler, *_ in app.url_map:
        row = {"methods": list(methods), "path": pattern.url_pattern}
        view = getattr(handler, "view", None)
        summary = " ".join((handler.__doc__ or (view.__doc__ if view is not None else None) or "").split())
        if summary:
            row["summary"] = summary
        if view is not None:
            row.update(urn=view.at or None, tabs=[{"name": k, "label": v} for k, v in view.tabs])
            row["page_json"] = view.page_json is not BaseView.page_json
            if getattr(view, "held_kind", None):
                row["kind"] = view.held_kind
        elif (
            getattr(handler, "answers_json", False)
            or row["path"].endswith(".json")
            or isinstance(getattr(handler, "__self__", None), BaseView)
        ):
            row["page_json"] = True
        table.append(row)
    return table


def files() -> str:
    """Where tkt serves this plugin's page."""
    return os.environ.get("SCRIPT_NAME") or ""


def home() -> str:
    """Where tkt serves the site's own pages."""
    return files().split("/ext/tkt/plugin/")[0]


def skinned(title, html, status=200, head=""):
    """A page fossil wraps in the site's skin, which it does for html that opens with a fossil-doc div."""
    doc = "<div class='fossil-doc' data-title='%s'>\n%s%s</div>\n" % (esc(title), head, html)
    return Response(doc, status, {"Content-Type": "text/html; charset=utf-8"})


def lean(title, html, css=(), js=()):
    """A page of its own, out of the site's skin, as a frame shows: its head sets the theme, then the sheets and
    scripts named, each a plugin's file as plugin/file or a site path."""
    def at(p):
        return p if p.startswith("/") else "%s/ext/tkt/plugin/%s" % (home(), p)
    head = ['<script src="%s"></script>' % at("ui/embed-head.js")]
    head += ['<link rel="stylesheet" href="%s">' % esc(at(p)) for p in css]
    head += ['<script defer src="%s"></script>' % esc(at(p)) for p in js]
    doc = '<!doctype html>\n<html><head><meta charset="utf-8"><title>%s</title>\n%s\n</head><body>\n%s</body></html>\n'
    return Response(doc % (esc(title), "\n".join(head), html), 200, {"Content-Type": "text/html; charset=utf-8"})


def fetched(path: str) -> tuple:
    """One of the site's own pages as the reader would get it, fetched from this server as them: its status, content
    type and body."""
    env = os.environ
    url = "%s://%s%s%s" % (env.get("REQUEST_SCHEME") or "http", env.get("HTTP_HOST") or "localhost", home(), path)
    sent = {"Cookie": env.get("HTTP_COOKIE"), "User-Agent": env.get("HTTP_USER_AGENT")}
    try:
        got = urlopen(Request(url, headers={k: v for k, v in sent.items() if v}), timeout=20)
    except HTTPError as e:
        got = e
    with got:
        return got.code, got.headers.get("Content-Type") or "text/html; charset=utf-8", got.read()


def rewritten(body: bytes, swaps: dict = {}) -> bytes:
    """A fetched page's body with each swap made in it, its scripts' nonce made this request's, which the browser
    holds them to."""
    theirs, ours = NONCE.search(body), os.environ.get("FOSSIL_NONCE")
    if theirs and ours:
        body = body.replace(theirs.group(1), ours.encode())
    for old, new in swaps.items():
        body = body.replace(old.encode(), new.encode())
    return body


def proxied(path: str, swaps: dict = {}) -> Response:
    """One of the site's own pages, whole, served at this address in its place, each swap made in it."""
    status, kind, body = fetched(path)
    return Response(rewritten(body, swaps), status, {"Content-Type": kind})


def backed(href: str, back: str, title: str) -> str:
    """An address with back and back_title in its query, ahead of its fragment, for a page to offer a way back; a
    back that is no path on this site is left out."""
    if not back.startswith("/") or back.startswith("//"):
        return href
    path, mark, fragment = href.partition("#")
    query = urlencode({"back": back, "back_title": title})
    return path + ("&" if "?" in path else "?") + query + mark + fragment


def as_json(data, status=200) -> Response:
    return Response(json.dumps(data), status, {"Content-Type": "application/json", "Cache-Control": "no-cache"})


def wanted_json(request) -> bool:
    """Whether a request asks for json: format=json, or json alone in its Accept header."""
    accept = request.headers.get("Accept", "")
    return request.args.get("format") == "json" or accept.split(",")[0].strip() == "application/json"


class BaseView:
    """A page that shows one urn: html in the site's skin, marked with its urn, or that urn's json when asked."""

    # its urn, title, tabs as key and label, and files, each under the plugin's address; whether it marks its urn
    at = ""
    title = ""
    tabs = ()
    styles = ()
    scripts = ()
    marked = True

    @classmethod
    def head(cls) -> str:
        links = "".join('<link rel="stylesheet" href="%s/%s">\n' % (files(), esc(s)) for s in cls.styles)
        return links + "".join('<script src="%s/%s"></script>\n' % (files(), esc(s)) for s in cls.scripts)

    @classmethod
    def route(cls, app, path="/"):
        def handler(request):
            return cls().respond(request)

        handler.view = cls
        app.get(path)(handler)

    def page_urn(self, request):
        from .urn import Urn

        return Urn.parse(self.at)

    def page_title(self, request) -> str:
        return self.title or self.page_urn(request).label

    def page_html(self, request):
        """The page's html, or a whole response such as a redirect."""
        raise NotImplementedError

    def page_json(self, request):
        """Its urn's json view, else its urn and its tabs, for a urn that has none."""
        urn = self.page_urn(request)
        try:
            return ~urn(format="json")
        except NotImplementedError:
            return dict(
                urn.to_json(), tabs=[{"name": k, "label": v, "href": "%s/%s" % (files(), k)} for k, v in self.tabs]
            )

    def respond(self, request) -> Response:
        if wanted_json(request):
            return as_json(self.page_json(request))
        page = self.page_html(request)
        if isinstance(page, Response):
            return page
        mark = (
            '<span hidden data-tkt-subtitle-urn="%s"></span>\n' % esc(str(self.page_urn(request)))
            if self.marked
            else ""
        )
        return skinned(self.page_title(request), page, head=self.head() + mark)


class ViewPane:
    """A plugin's named panes from its config, one shown at a time, as kanban's boards and ui's dboards: the plugin's
    root goes to the default one, its index lists them all, and each pane's card has a tab for every pane."""

    # where the index of every pane is, under the plugin's address
    index = "boards"

    def __init__(self, panes: dict, base: str = None):
        from .panes import showing

        self.panes, self.base = showing(panes), files() if base is None else base

    def first(self) -> str:
        """The pane the root goes to: the one named default, else the first; empty when there are none."""
        return "default" if "default" in self.panes else next(iter(self.panes), "")

    def home(self):
        """A redirect to the first pane; None when there are none, for the caller to show its index."""
        first = self.first()
        return redirect(self.href(first)) if first else None

    def href(self, name: str) -> str:
        return "%s/%s" % (self.base, name)

    def tabs(self, name: str) -> str:
        """The card title for the pane named: every pane as a tab, that one marked; ui hides the ones that overflow
        behind a More link to the index."""
        tab = '<a href="%s" class="tkt-tab%s"%s>%s</a>'
        return '<span class="tkt-tabs" data-more="%s/%s">%s</span>' % (
            esc(self.base),
            esc(self.index),
            "".join(
                tab
                % (
                    esc(self.href(other)),
                    " tkt-tab-active" if other == name else "",
                    ' aria-current="page"' if other == name else "",
                    esc(str(pane.get("label") or other) if isinstance(pane, dict) else other),
                )
                for other, pane in self.panes.items()
            ),
        )


class Resource(BaseView):
    """A urn's pages, mixed in ahead of its class: the kind's list at the plugin's root, each urn's detail under it.
    It adds no fields and passes no kind, so the urn stays a value and its kind's class stays the one urns parse to."""

    # the list page's title; a detail page is marked by the page it shows
    plural = ""
    marked = False

    @property
    def title(self) -> str:
        """The detail page's title."""
        return self.label

    def page_urn(self, request):
        return self

    def page_html(self, request):
        return self.detail(request)

    @classmethod
    def link(cls, id: str = "", view: str = "") -> str:
        """The site address of the kind's list, or of one urn's view, from the kind's routes."""
        return home() + (cls[id](view=view).href if id else cls.list_route)

    @classmethod
    def index(cls, request) -> str:
        """The list page's html, or a whole response."""
        raise NotImplementedError

    def detail(self, request) -> str:
        """This urn's page html, or a whole response such as a redirect."""
        raise NotImplementedError

    def proxy(self, path: str, swaps: dict = {}) -> Response:
        """The site's own page at path served here in its place, each swap made, marked with its urn so the page's
        scripts know what it shows wherever it is served."""
        mark = '<meta name="tkt-urn" content="%s">\n</head>' % esc(str(self.identity))
        return proxied(path, dict(swaps, **{"</head>": mark}))

    @staticmethod
    def sorts(request) -> list:
        """The fields the list is asked to be sorted by, a leading dash for descending, or ? for a random order."""
        return [n for n in (request.args.get("sort") or "").split(",") if n.strip("-")]

    @staticmethod
    def limit(request):
        """How many the list is asked for, or None."""
        got = request.args.get("limit") or ""
        return int(got) if got.isdigit() else None

    @classmethod
    def arranged(cls, request, rows: list) -> list:
        """Rows in the order asked, a field a row lacks sorting last."""
        if "?" in cls.sorts(request):
            import random

            return random.sample(rows, len(rows))
        for name in reversed(cls.sorts(request)):
            key = name.lstrip("-")
            rows = sorted(rows, key=lambda r: (r.get(key) is not None, r.get(key) or ""), reverse=name.startswith("-"))
        return rows

    @classmethod
    def listing(cls, request):
        """The list, sliceable and lazy: each of the kind's brief with any field it is sorted by; the order and the
        page are asked of the tracker where its table has them."""
        names = [n.lstrip("-") for n in cls.sorts(request) if n != "?"]
        found = cls.objects.all().order_by(*cls.sorts(request))
        return Mapped(found, lambda objs: [dict(o.brief(), **{n: field(o, n) for n in names}) for o in objs])

    @classmethod
    def paged(cls, request) -> dict:
        """The list's page as the data api gives it; an empty one for a kind that cannot list itself."""
        offset, limit = window(request.args)
        args = {k: request.args.get(k) for k in request.args if k != "format"}
        try:
            found = cls.listing(request)
            if isinstance(found, list):
                found = cls.arranged(request, found)
            return page(found, offset, limit, cls(cls.held_kind, ""), cls.own(), args)
        except NotImplementedError:
            return page([], offset, limit, cls(cls.held_kind, ""))

    @classmethod
    def mount(cls, app):
        """Route the list at the root and a urn's detail at its id, each as html or, when asked, json; an id naming
        nothing is a 404."""

        class Listing(BaseView):
            head = staticmethod(cls.head)

            def page_urn(self, request):
                return cls(cls.held_kind, "")

            def page_title(self, request):
                return cls.plural or cls.held_kind

            def page_html(self, request):
                return cls.index(request)

            def page_json(self, request):
                return cls.paged(request)

        def listed(request):
            if request.args.get("id"):
                return detailed(request, request.args["id"])
            return Listing().respond(request)

        def detailed(request, id):
            urn, view = cls[cls.id_of(id)], request.args.get("view")
            # a neighborhood mode's topo, as id/related/topo.json is id;view=topo;of=related
            m = re.fullmatch(r"(.+)/([a-z]+)/topo\.json", id)
            if (
                m
                and m.group(2) in getattr(cls, "MODES", {})
                and "topo" in getattr(cls, "views", ())
                and cls[cls.id_of(m.group(1))].exists()
            ):
                return as_json(~cls[cls.id_of(m.group(1))](view="topo", format="json", of=m.group(2)))
            # an id with a last segment naming no urn of its own is its head's view, as id/related is id;view=related
            head, _, last = id.rpartition("/")
            # a view's json by its name with .json, as id/topo.json is id;view=topo;format=json
            there = urn.exists()
            dotted = not there and last.endswith(".json") and last[:-5] in getattr(cls, "views", ())
            last = last[:-5] if dotted else last
            if not there and head and re.fullmatch(r"[a-z][a-z0-9-]*", last) and cls[cls.id_of(head)].exists():
                if cls[cls.id_of(head)](view=last).href or last in getattr(cls, "views", ()):
                    urn, view, there = cls[cls.id_of(head)], last, True
            if dotted and view == last:
                return as_json(
                    ~urn(
                        view=view,
                        format="json",
                        **{k: request.args[k] for k in WINDOW + ("zoom", "hops") if request.args.get(k)},
                    )
                )
            if not there:
                if wanted_json(request):
                    return as_json({"error": "no %s %s" % (urn.noun, id)}, 404)
                return skinned("Not found", "<p>No %s %s.</p>" % (esc(urn.noun), esc(id)), 404)
            if view:
                seen = urn(view=view, **{k: request.args[k] for k in WINDOW + ("zoom", "hops") if request.args.get(k)})
                # a view with no page of its own is the page itself, left for its scripts to read
                if wanted_json(request):
                    urn = seen
                elif seen.href:
                    return Response.redirect(
                        home()
                        + backed(
                            seen.href,
                            request.args.get("back") or urn.href,
                            request.args.get("back_title") or "%s %s" % (urn.noun.capitalize(), urn.id),
                        )
                    )
            return urn.respond(request)

        listed.view, detailed.view = Listing, cls
        Listing.held_kind = cls.held_kind
        app.route("/")(listed)
        app.route("/<path:id>")(detailed)
        return cls
