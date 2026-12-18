"""The search page's results as data: fossil's ranked hits, each ticket hit with the fields its chip shows and each
forum hit with its author, and the commits the git plugin finds, as the page shows them after ui.js groups and chips them."""

import json
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

from libtkt import tkt, views

KINDS = {"ticket": "ticket", "wiki": "wiki", "forum post": "forum", "forum reply": "forum", "check-in": "checkin"}
STAMP = re.compile(r"\s*\((\d{4}-\d\d-\d\d(?: \d\d:\d\d(?::\d\d)?)?)\)\s*$")
TICKET_FIELDS = "substr(tkt_uuid,1,10) as id, title, status, severity, priority, type, tags"


class Hits(HTMLParser):
    """The hits of fossil's search page: each li of its result list, the page's one ordered list, as its link, its
    link's text, and its snippet's html, with the date its small tag gives."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hits, self.hit, self.where, self.ordered = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "ol":
            self.ordered += 1
        elif tag == "li" and self.ordered:
            self.hit = {"href": "", "text": "", "snippet": "", "small": ""}
            self.hits.append(self.hit)
        elif self.hit is None:
            return
        elif tag == "a" and not self.hit["href"]:
            self.hit["href"], self.where = a.get("href") or "", "text"
        elif tag == "span" and "snippet" in (a.get("class") or "").split():
            self.where = "snippet"
        elif tag == "small" and self.where == "snippet":
            self.where = "small"
        elif self.where == "snippet":
            self.hit["snippet"] += self.get_starttag_text()

    def handle_endtag(self, tag):
        if tag == "ol":
            self.ordered = max(self.ordered - 1, 0)
        if self.hit is None:
            return
        if tag == "a" and self.where == "text" or tag == "span" and self.where == "snippet":
            self.where = None
        elif tag == "small" and self.where == "small":
            self.where = "snippet"
        elif tag == "li":
            self.hit, self.where = None, None
        elif self.where == "snippet":
            self.hit["snippet"] += "</%s>" % tag

    def handle_data(self, data):
        if self.hit is not None and self.where:
            self.hit[self.where] += data


def hit(raw: dict) -> dict:
    """One hit as data: its kind, title, link, the id or name it is found by, its date, and its snippet's html."""
    if raw["text"].startswith("Forum "):
        label, title = "forum post", re.sub(r"^Reply:\s*", "", raw["text"][len("Forum ") :])
    else:
        label, _, title = raw["text"].partition(": ")
    stamp = STAMP.search(title) or STAMP.search(raw["small"])
    title = STAMP.sub("", title).strip()
    href, kind = raw["href"], KINDS.get(label.strip().lower(), label.strip().lower())
    out = {
        "kind": kind,
        "title": title,
        "href": href,
        "date": stamp.group(1) if stamp else "",
        "snippet": raw["snippet"].strip(),
    }
    path = urlparse(href)
    if kind == "ticket":
        out["id"] = path.path.rsplit("/", 1)[-1]
    elif kind == "wiki":
        query = parse_qs(path.query)
        out["name"] = (query.get("name") or query.get("id") or [unquote(path.path.split("/", 2)[-1])])[0]
    elif kind == "forum":
        out["id"], out["reply"] = path.path.rsplit("/", 1)[-1], False
    return out


def tickets(ids: list) -> dict:
    """The chip fields of the tickets the ids name, by each id as the hit gave it."""
    ids = [i for i in ids if re.fullmatch(r"[0-9a-f]{4,64}", i)]
    if not ids:
        return {}
    where = " or ".join("tkt_uuid like '%s%%'" % i for i in ids)
    rows = json.loads(tkt("sql", "-f", "json", "select %s from ticket where %s" % (TICKET_FIELDS, where)) or "[]")
    return {i: r for i in ids for r in rows if i.startswith(r["id"]) or r["id"].startswith(i[:10])}


def authors(ids: list) -> dict:
    """Who wrote each forum post the ids name, and whether it is a reply, by each id as the hit gave it."""
    ids = [i for i in ids if re.fullmatch(r"[0-9a-f]{4,64}", i)]
    if not ids:
        return {}
    where = " or ".join("b.uuid like '%s%%'" % i for i in ids)
    q = (
        "select b.uuid as id, e.user as author, f.firt is not null as reply from event e join blob b on b.rid = e.objid"
        " left join forumpost f on f.fpid = e.objid where e.type = 'f' and (%s)" % where
    )
    rows = json.loads(tkt("sql", "-f", "json", q) or "[]")
    return {i: r for i in ids for r in rows if r["id"].startswith(i)}


def commits(q: str) -> list:
    """The commits the git plugin's search finds for the query; none when it has no search or none is asked."""
    if not q.strip():
        return []
    status, _, body = views.fetched("/ext/tkt/plugin/git/search.json?q=%s" % quote(q))
    try:
        return json.loads(body) if status == 200 else []
    except ValueError:
        return []


def results(args: dict) -> dict:
    """The search page's results for its query args, s the text, as the page shows them."""
    asked = {k: v for k, v in args.items() if k != "format"}
    status, _, body = views.fetched("/search?" + urlencode(asked))
    parser = Hits()
    parser.feed(body.decode("utf-8", "replace"))
    hits = [dict(hit(h), rank=n) for n, h in enumerate(parser.hits) if h["href"]]
    found = tickets([h["id"] for h in hits if h["kind"] == "ticket"])
    wrote = authors([h["id"] for h in hits if h["kind"] == "forum"])
    # fossil lists ticket changes and wiki edits as forum hits; only real forum posts stay
    hits = [h for h in hits if h["kind"] != "forum" or h["id"] in wrote]
    for h in hits:
        if h["kind"] == "ticket" and h["id"] in found:
            h["ticket"] = found[h["id"]]
        elif h["kind"] == "forum":
            h["author"], h["reply"] = wrote[h["id"]]["author"], bool(wrote[h["id"]]["reply"])
    return {"query": asked.get("s", ""), "hits": hits, "commits": commits(asked.get("s", ""))}
