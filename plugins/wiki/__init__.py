"""wiki's library, imported as from libtkt import wiki: its urns, urn:tkt:wiki:<page>."""

import json

from libtkt import Plugin, tkt
from libtkt.urn import ResourceUrn, Urn, slug

plugin = Plugin("wiki")

PAGES = """WITH w AS (
  SELECT substr(comment,2) AS page, comment, mtime, objid,
    row_number() OVER (PARTITION BY substr(comment,2) ORDER BY mtime DESC) AS n,
    count(*) OVER (PARTITION BY substr(comment,2)) AS edits,
    min(mtime) OVER (PARTITION BY substr(comment,2)) AS created
  FROM event WHERE type='w' AND substr(comment,1,1) IN ('+',':','-')
)
SELECT page, (SELECT size FROM blob WHERE rid=w.objid) AS size, edits,
  datetime(created) AS created, datetime(mtime) AS mtime
FROM w WHERE n=1 AND comment NOT LIKE '-%' ORDER BY page"""


class Page(ResourceUrn, kind="wiki"):
    """A wiki page, urn:tkt:wiki:<page>; a section of it, urn:tkt:wiki:<page>#<section>."""

    noun_given = "wiki page"
    section_field = "body"
    routes = {"": "/wiki?name={id}", "edit": "/wikiedit?name={id}", "history": "/whistory?name={id}"}
    list_route = "/ext/tkt/plugin/wiki"
    related_report = "tagged-wiki-pages"
    table, order = "(%s)" % PAGES, "page"
    columns = {"id": "page", "size": "size", "edits": "edits", "created": "created", "mtime": "mtime"}

    def read_field(self, name: str) -> str:
        """Its body, or one of its metadata fields as text; ValueError for any other."""
        if name == "body":
            return self.resolve()
        if name not in self.metadata_fields:
            raise ValueError("a wiki page has no field %s" % name)
        value = self.metadata_values().get(name)
        return " ".join(value) if isinstance(value, list) else str(value or "")

    def write_field(self, name: str, value: str) -> None:
        """Its body, or one of its metadata fields: tags as words, parent by linking, any other as its text."""
        if name == "body":
            tkt("wiki", "put", self.page, stdin=value)
        elif name == "tags":
            tkt("wiki", "tag", self.page, *(value.split() or ["--clear"]))
        elif name == "parent":
            tkt("wiki", "link", value, self.page)
        elif name in self.metadata_fields:
            tkt("wiki", "meta-set", self.page, "%s=%s" % (name, value))
        else:
            raise ValueError("a wiki page has no field %s" % name)

    metadata_fields = ("tags", "parent", "template", "favorite")
    # set by linking pages, never guessed
    lineage_fields = ("parent", "template")
    # a person's own choice, never guessed
    unguessed_fields = ("favorite",)

    def metadata_schema(self) -> dict:
        """Tags as free words, parent as another page, template as one of the templates/ pages."""
        pages = [p["page"] for p in self.all() if p["page"] != self.page]
        return {
            "title": "wiki page",
            "type": "object",
            "properties": {
                "tags": {"type": "array", "items": {"type": "string"}, "description": "short lowercase topic words"},
                "parent": {"type": "string", "enum": pages, "description": "the page this one belongs under"},
                "template": {
                    "type": "string",
                    "enum": [t.page for t in Template.objects.all() if t.page != self.page],
                    "description": "the template this page follows",
                },
                "favorite": {"type": "boolean", "description": "listed first in the wiki index"},
            },
        }

    def metadata_values(self) -> dict:
        lit = "'%s'" % self.page.replace("'", "''")
        found = json.loads(tkt("sql", "--json", "select meta from fx_wiki_metadata where page=%s" % lit) or "[]")
        meta = json.loads(found[0]["meta"]) if found else {}
        return {n: meta.get(n) for n in self.metadata_fields}

    def child(self, title: str, text: str) -> "Page":
        """A page below it named by the title's slug, <page>/<slug>, the title its heading, linked as its child;
        ValueError when that page is already there."""
        made = Page("wiki", "%s/%s" % (self.page, slug(title)))
        if made.exists():
            raise ValueError("there is already a wiki page %s" % made.page)
        made.write_field("body", "# %s\n\n%s" % (title, text))
        tkt("wiki", "link", self.page, made.page)
        return made

    @property
    def page(self) -> str:
        return self.id

    def exists(self) -> bool:
        """Whether the page's newest version is there and not emptied, as the wiki command judges it, in one query."""
        lit = "'%s'" % self.page.replace("'", "''")
        found = json.loads(
            tkt(
                "sql",
                "--json",
                "select substr(comment,1,1) as mark from event where type='w'"
                " and substr(comment,1,1) in ('+',':','-') and substr(comment,2)=%s"
                " order by mtime desc, objid desc limit 1" % lit,
            )
            or "[]"
        )
        return bool(found) and found[0]["mark"] != "-"

    @classmethod
    def metas(cls) -> dict:
        """Each page's parent, template, its children's order, its tags and whether it is a favorite, by page, from its metadata."""
        query = (
            "select page, json_extract(meta, '$.parent') as parent, json_extract(meta, '$.template') as template,"
            " json_extract(meta, '$.children') as children,"
            " coalesce(json_extract(meta, '$.favorite'), 0) as favorite, json_extract(meta, '$.tags') as tags,"
            " json_extract(meta, '$.singleton') as singleton"
            " from fx_wiki_metadata"
        )
        return {r["page"]: r for r in json.loads(tkt("sql", "--json", query) or "[]")}

    @classmethod
    def lineage(cls) -> dict:
        """Every page by name to its parent; None for a page with none, or with one no longer there."""
        metas = cls.metas()
        pages = [p["page"] for p in cls.all()]
        up = {p: (metas.get(p) or {}).get("parent") for p in pages}
        return {p: u if u in up else None for p, u in up.items()}

    @classmethod
    def ordered(cls, up, ids: list) -> list:
        """A parent's children in the order its metadata lists them, any it misses after them by name."""
        given = (cls.metas().get(up) or {}).get("children") if up else None
        given = [p for p in (json.loads(given) if isinstance(given, str) else given or []) if p in ids]
        return given + sorted(p for p in ids if p not in given)

    @classmethod
    def all(cls) -> list:
        """Every page not emptied, by name, each as a dict of page, size, edits, created and mtime."""
        return json.loads(tkt("sql", "--json", PAGES) or "[]")

    def resolve(self) -> str:
        """Its text as fossil exports it, which is what the wiki command's show prints."""
        return tkt("run", "wiki", "export", self.page)

    def heading(self) -> str:
        """Its title as its text gives it: its first heading of the top level, else empty; it reads the page."""
        from libtkt import markdown

        found = [h for h in markdown.headings(self.resolve()) if h[1] == 1]
        return found[0][2].strip() if found else ""

    def render_json(self) -> dict:
        """Its json view, with its metadata's values, which of them are empty, and its history: each version's author
        and time, oldest first."""
        have = self.metadata_values()
        name = self.page.replace("'", "''")
        query = (
            "select e.user as who, datetime(e.mtime) as time from tagxref x join tag t on t.tagid = x.tagid"
            " join event e on e.objid = x.rid where t.tagname = 'wiki-%s' order by e.mtime" % name
        )
        history = json.loads(tkt("sql", "--json", query) or "[]")
        return dict(super().render_json(), metadata=have, empties=self.empties(values=have), history=history)

    def delete(self) -> None:
        """The page retired, as the wiki command's rm does; its history stays in fossil."""
        tkt("wiki", "rm", self.page)

    def archive(self) -> "Page":
        """The page moved to Archive/<page>-<n>, n the first number no page there has yet."""
        stem = "Archive/%s-" % self.page
        taken = {p["page"][len(stem) :] for p in self.all() if p["page"].startswith(stem)}
        n = next(i for i in range(1, len(taken) + 2) if str(i) not in taken)
        tkt("wiki", "mv", self.page, "%s%d" % (stem, n))
        return Page("wiki", "%s%d" % (stem, n))

    def updated(self) -> str:
        return next((p["mtime"] for p in self.all() if p["page"] == self.page), "")

    def repoint(self, old: "Page") -> None:
        """Every page under old linked under it, and every page's urn or link to old made one to it."""
        import re

        ref = re.compile(r"(urn:tkt:wiki:|wiki\?name=)%s(?![\w/.~-])" % re.escape(old.page))
        for p in self.all():
            if p["page"] in (old.page, self.page):
                continue
            if (self.metas().get(p["page"]) or {}).get("parent") == old.page:
                tkt("wiki", "link", self.page, p["page"])
            body = tkt("wiki", "show", p["page"])
            if ref.search(body):
                tkt("wiki", "put", p["page"], stdin=ref.sub(lambda m: m.group(1) + self.page, body))

    def retire(self, into: "Page") -> None:
        """Noted as overtaken by events, naming into, then archived."""
        Page("wiki", self.page).annotate("OBE: Compacted neighborhood into %s" % into.urn())
        self.archive()

    def annotate(self, text: str, by: str = "", actor: str = "") -> str:
        """A page's note is a section appended to its end, its heading naming its actor, or a block placed in the
        section its at param names."""
        at = self.params.get("at") or ""
        said = (["--by", by] if by else []) + (["--actor", actor] if actor else []) + (["--at", at] if at else [])
        return tkt("wiki", "note", self.page, *said, stdin=text).strip()


TEMPLATES = "templates/"


def is_singleton(flag) -> bool:
    """A template's singleton flag as read from its metadata, true when it has none."""
    return flag is None or bool(flag)


class Template(Page, kind="template"):
    """A template, urn:tkt:template:<name>, the wiki page templates/<name>; a singleton one starts one page at most."""

    table = "(select * from (%s) where substr(page, 1, %d) = '%s')" % (PAGES, len(TEMPLATES), TEMPLATES)
    columns = dict(Page.columns, id="substr(page, %d)" % (len(TEMPLATES) + 1))

    noun_given = "wiki template"
    routes = {
        "": "/wiki?name=templates/{id}",
        "edit": "/wikiedit?name=templates/{id}",
        "history": "/whistory?name=templates/{id}",
    }

    metadata_fields = Page.metadata_fields + ("singleton", "folder")
    unguessed_fields = Page.unguessed_fields + ("singleton", "folder")

    @property
    def page(self) -> str:
        return TEMPLATES + self.id

    @property
    def plugin(self):
        return "wiki"

    def metadata_schema(self) -> dict:
        schema = super().metadata_schema()
        schema["title"] = "wiki template"
        schema["properties"]["singleton"] = {"type": "boolean", "description": "starts one page at most; the default"}
        schema["properties"]["folder"] = {"type": "string", "description": "where its clones land, as prompts"}
        return schema

    def singleton(self) -> bool:
        """Whether it starts one page at most: unless its metadata says false."""
        return is_singleton((self.metas().get(self.page) or {}).get("singleton"))

    def copies(self) -> list:
        """The pages started from it, by their metadata's template."""
        return [Page("wiki", p) for p, m in sorted(self.metas().items()) if m.get("template") == self.page]

    @classmethod
    def lineage(cls) -> dict:
        """Every template by name, each at the top."""
        return {p["page"][len(TEMPLATES) :]: None for p in Page.all() if p["page"].startswith(TEMPLATES)}
