"""git's page: the project's tree in a card, at its root or at a project path below it, or a note that the project has
no git repo. Both take path, line, page, branch, back and back_title, in the query or a posted form, a path below the
root winning over the field; back, a path on this site, becomes a submenu entry back to it.
Below cgit/, a redirect to cgit on the hub's ingress, carrying the rest of the path and the query along; a path there
that starts with a cgit page, not a repo, is taken as the project's repo."""

import json
import os
import re
from html import escape as esc
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import urlopen

from microdot.wsgi import Microdot, Response

from libtkt import Plugin
from libtkt.git import find_git_dir, path_index, repo_name
from libtkt.ui import card
from libtkt.views import BaseView, answers_json, as_json, serve, wanted_json

PAGES = {"tree", "blame", "log", "commit", "diff", "plain", "refs", "stats", "about", "summary"}
CARD_PAGES = {"tree", "blame", "log", "plain"}

app = Microdot()
base = os.environ.get("SCRIPT_NAME") or ""


def card_opts(asked, at):
    """The tree card's options from the query and the path below the page, which wins."""
    one = {k: (v or [""])[0] for k, v in asked.items()}
    view = one.get("page") if one.get("page") in CARD_PAGES else "tree"
    opts = {"page": view, view: at or one.get("path", "")}
    if one.get("page") == "commit" and re.fullmatch(r"[0-9a-fA-F]{4,64}", one.get("commit", "")):
        return {"page": "commit", "commit": one["commit"]}
    if re.fullmatch(r"[1-9][0-9]*(-[1-9][0-9]*)?", one.get("line", "")):
        opts["line"] = one["line"]
    if one.get("branch"):
        opts["branch"] = one["branch"]
    back = one.get("back", "")
    if back.startswith("/") and not back.startswith("//"):
        opts["back"] = back
        opts["back_title"] = one.get("back_title", "")
    return opts


def asked(request):
    """The query's fields, then a posted form's over them."""
    fields = parse_qs(request.query_string or "")
    fields.update({k: request.form.getlist(k) for k in request.form or {}})
    return fields


class LogRows(HTMLParser):
    """The rows of cgit's log table as dicts: id, subject, author, date, age, files, deletions, insertions."""

    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell, self.field = [], None, -1, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and "list" in (a.get("class") or "").split():
            self.rows.append(None)
        elif tag == "tr" and self.rows:
            self.row, self.cell = {}, -1
        elif tag == "td" and self.row is not None:
            self.cell += 1
            self.field = [None, "subject", "author", "age", "files", "lines"][self.cell] if self.cell < 6 else None
        elif self.row is not None and tag == "a" and self.field == "subject":
            self.row["id"] = parse_qs(urlsplit(a.get("href", "")).query).get("id", [""])[0]
        elif self.row is not None and tag == "span" and self.field == "age":
            self.row["date"] = a.get("title", "")
        elif self.row is not None and tag == "span" and self.field == "lines":
            self.field = a.get("class")

    def handle_data(self, data):
        if self.row is not None and self.field:
            self.row[self.field] = self.row.get(self.field, "") + data.strip()

    def handle_endtag(self, tag):
        if tag == "span" and self.field in ("deletions", "insertions"):
            self.field = "lines"
        if tag == "tr" and self.row and self.row.get("id"):
            self.rows.append(self.row)
        if tag == "tr":
            self.row = None


def search(q, limit):
    """Commits whose message matches q, read from cgit's log search on the hub."""
    url = Plugin["hub"].url("/_/git/%s/log/?%s" % (quote(repo_name()), urlencode({"qt": "grep", "q": q})))
    with urlopen(url, timeout=5) as r:
        rows = LogRows()
        rows.feed(r.read().decode("utf-8", "replace"))
    out = []
    for row in [r for r in rows.rows if r][:limit]:
        row.pop("lines", None)
        row["files"] = int(row["files"]) if row.get("files", "").isdigit() else None
        for k in ("deletions", "insertions"):
            row[k] = int(row[k].lstrip("+-")) if row.get(k, "").lstrip("+-").isdigit() else None
        out.append(row)
    return out


def untracked(opts):
    """The path a tree, blame or plain view asks for when git has no such path at the branch asked for but the disk
    has it, which the src plugin shows instead; empty otherwise."""
    from libtkt.urn import Src

    at = opts.get(opts.get("page"), "")
    if not at or opts.get("page") not in ("tree", "blame", "plain"):
        return ""
    ref = opts.get("branch", "")
    if Src.of("git", "@" + ref if ref else "", at).exists():
        return ""
    return at if Src.of("fs", "", at).exists() else ""


def missing(rel):
    """Whether a project path git tracks is gone from the working tree."""
    found = find_git_dir()
    if not found or not rel or rel.startswith("/") or ".." in rel.split("/"):
        return False
    return not os.path.lexists(os.path.join(os.path.dirname(found), rel))


@app.get("/stat.json")
def stat(request):
    return as_json({"missing": missing(request.args.get("path") or "")})


@app.get("/search.json")
def search_json(request):
    q, got = request.args.get("q") or "", request.args.get("limit") or ""
    try:
        return as_json(search(q, int(got) if got.isdigit() else 20) if q and find_git_dir() else [])
    except (OSError, ValueError) as e:
        return as_json({"error": str(e)}, 502)


@app.get("/paths.json")
def paths(request):
    # a project with no git repository has no listing, which its reader takes as none
    return as_json(path_index() or None)


@app.route("/cgit", methods=["GET", "POST"])
@app.route("/cgit/<path:rest>", methods=["GET", "POST"])
def cgit(request, rest=""):
    given = parse_qs(request.query_string or "")
    # a rest fossil would refuse in the path, one with a segment starting with a dot or dash, comes as the field p
    if not rest and given.get("p"):
        rest = given.pop("p")[0].lstrip("/")
    query = urlencode([(k, v) for k, vs in given.items() for v in vs])
    host = (request.headers.get("Host") or "localhost").rsplit(":", 1)[0]
    if rest.split("/", 1)[0] in PAGES:
        rest = repo_name() + "/" + rest
    return Response.redirect("http://%s:%s/_/git/%s%s" % (host, Plugin["hub"].port, rest, "?" + query if query else ""))


class Tree(BaseView):
    """The tree card at a path, which marks its own subtitle; its urn is the git source at that path."""

    title, marked = "Tree", False

    def __init__(self, at):
        self.path = at

    def page_urn(self, request):
        from libtkt.urn import Src, Urn

        opts = card_opts(asked(request), self.path)
        at, ref = opts.get(opts["page"]) or "", opts.get("branch", "")
        return Src.of("git", "@" + ref if ref else "", at) if at and opts["page"] != "commit" else Urn("plugin", "git")

    def page_html(self, request):
        script = '<script src="%s/ui.js"></script>\n' % esc(base)
        if not find_git_dir():
            root = os.path.dirname(os.environ.get("TKT_DB") or "") or "."
            note = "<p>The project at <code>%s</code> has no git repo, so there is no tree to show. Run <code>git init</code> there, then come back.</p>"
            return card("Project isn't versioned with git", note % esc(root), kind="tkt-tone-info") + script
        opts = card_opts(asked(request), self.path)
        gone = untracked(opts)
        if gone:
            query = request.query_string
            return Response.redirect(
                "%s/ext/tkt/plugin/src/fs/%s%s"
                % (base.split("/ext/tkt/plugin/")[0], quote(gone, safe="/@"), "?" + query if query else "")
            )
        self.title = "git: %s" % (opts.get(opts["page"]) or "/")
        return "<div data-tkt-git='%s' data-tkt-subtitle-own></div>\n" % esc(json.dumps(opts)) + script


@app.route("/", methods=["GET", "POST"])
@app.route("/<path:at>", methods=["GET", "POST"])
@answers_json
def tree(request, at=""):
    try:
        return Tree(at.rstrip("/")).respond(request)
    except OSError as e:
        # json of a tree in a project with no git repository is none, where its page says so itself
        if not wanted_json(request):
            raise
        return as_json({"error": str(e)}, 404)


serve(app)
