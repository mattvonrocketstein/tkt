"""git's page: the project's tree in a card, at its root or at a project path below it, or a note that the project has
no git repo. Both take path, line, page, branch, back and back_title, in the query or a posted form, a path below the
root winning over the field; back, a path on this site, becomes a submenu entry back to it.
Below cgit/, a redirect to cgit on the hub's ingress, carrying the rest of the path and the query along; a path there
that starts with a cgit page, not a repo, is taken as the project's repo."""

import json
import os
import re
import sys
from html import escape as esc
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import urlopen

from libtkt import config
from libtkt.git import find_git_dir, index_file, repo_name
from libtkt.ui import card

PAGES = {"tree", "blame", "log", "commit", "diff", "plain", "refs", "stats", "about", "summary"}
CARD_PAGES = {"tree", "blame", "log", "plain"}

env = os.environ
base = env.get("SCRIPT_NAME") or ""
path = (env.get("PATH_INFO") or "/").lstrip("/")
query = env.get("QUERY_STRING") or ""


def page(title, body):
    print("Content-Type: text/html; charset=utf-8\r\n\r")
    print("<div class='fossil-doc' data-title='%s'>\n%s<script src=\"%s/ui.js\"></script>\n</div>" % (esc(title), body, esc(base)))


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


def asked():
    """The query's fields, then a posted form's over them."""
    fields = parse_qs(query)
    if env.get("REQUEST_METHOD") == "POST":
        size = int(env.get("CONTENT_LENGTH") or 0)
        fields.update(parse_qs(sys.stdin.read(size) if size > 0 else ""))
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
    port = config("services.hub.port") or 18096
    url = "http://127.0.0.1:%s/git/%s/log/?%s" % (port, quote(repo_name()), urlencode({"qt": "grep", "q": q}))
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


def missing(rel):
    """Whether a project path git tracks is gone from the working tree."""
    found = find_git_dir()
    if not found or not rel or rel.startswith("/") or ".." in rel.split("/"):
        return False
    return not os.path.lexists(os.path.join(os.path.dirname(found), rel))


if path == "stat.json":
    one = {k: v[0] for k, v in parse_qs(query).items()}
    print("Content-Type: application/json\r\nCache-Control: no-cache\r\n\r\n" + json.dumps({"missing": missing(one.get("path", ""))}))
elif path == "search.json":
    one = {k: v[0] for k, v in parse_qs(query).items()}
    limit = int(one["limit"]) if one.get("limit", "").isdigit() else 20
    try:
        body = json.dumps(search(one.get("q", ""), limit) if one.get("q") and find_git_dir() else [])
        print("Content-Type: application/json\r\nCache-Control: no-cache\r\n\r\n" + body)
    except (OSError, ValueError) as e:
        print("Status: 502 Bad Gateway\r\nContent-Type: application/json\r\n\r\n" + json.dumps({"error": str(e)}))
elif path == "paths.json":
    try:
        with open(index_file()) as f:
            body, stamp = f.read(), int(os.fstat(f.fileno()).st_mtime)
        print("Content-Type: application/json\r\nCache-Control: max-age=300\r\nETag: \"%d\"\r\n\r\n%s" % (stamp, body))
    except OSError:
        print("Status: 404 Not Found\r\nContent-Type: application/json\r\n\r\nnull")
elif path == "cgit" or path.startswith("cgit/"):
    rest = path[5:]
    given = parse_qs(query)
    # a rest fossil would refuse in the path, one with a segment starting with a dot or dash, comes as the field p
    if not rest and given.get("p"):
        rest = given.pop("p")[0].lstrip("/")
        query = urlencode([(k, v) for k, vs in given.items() for v in vs])
    host = (env.get("HTTP_HOST") or "localhost").rsplit(":", 1)[0]
    port = config("services.hub.port") or 18096
    if rest.split("/", 1)[0] in PAGES:
        rest = repo_name() + "/" + rest
    url = "http://%s:%s/git/%s%s" % (host, port, rest, "?" + query if query else "")
    print("Status: 302 Found\r\nLocation: %s\r\nContent-Type: text/plain\r\n\r\n%s" % (url, url))
elif find_git_dir():
    page("Tree", "<div data-tkt-git='%s'></div>\n" % esc(json.dumps(card_opts(asked(), path.rstrip("/")))))
else:
    root = os.path.dirname(env.get("TKT_DB") or "") or "."
    page(
        "Tree",
        card(
            "Project isn't versioned with git",
            "<p>The project at <code>%s</code> has no git repo, so there is no tree to show. "
            "Run <code>git init</code> there, then come back.</p>" % esc(root),
            kind="tkt-tone-info",
        ),
    )
