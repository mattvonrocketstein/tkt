"""report's library, imported as from libtkt import report: its urns, urn:tkt:report:<name>."""

import json
import re
from urllib.parse import quote_plus

from libtkt import Plugin, tkt
from libtkt.objects import literal
from libtkt.objects import window as sliced
from libtkt.paging import WINDOW, page, window
from libtkt.urn import Urn, slug

plugin = Plugin("report")


def key(name: str) -> str:
    """A report's name as it is matched: its letters and digits alone, lowercased, so RecentActivity, Recent-Activity
    and recent-activity all name Recent Activity."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


class Report(Urn, kind="report"):
    """A report, urn:tkt:report:<name>, the name its title in any spelling key reads alike; its title's slug is the
    canonical one. A filtered one, urn:tkt:report:<name>;<column>=<value>, each param a filter."""

    routes = {"": "/ext/tkt/plugin/report/{id}"}
    list_route = "/ext/tkt/plugin/report"

    @property
    def href(self) -> str:
        """Its page's address under the site, its filters in the fragment."""
        filters = "&".join("%s=%s" % (quote_plus(k), quote_plus(str(v))) for k, v in self.params.items())
        return super().href + ("#" + filters if filters else "")

    @classmethod
    def all(cls) -> list:
        """Every report's title, in order."""
        rows = json.loads(tkt("sql", "--json", "select title from reportfmt order by title") or "[]")
        return [row["title"] for row in rows]

    @classmethod
    def rows(cls) -> list:
        """Every report's number, title, owner and last change, in title order."""
        query = "select rn, title, coalesce(owner, '') as owner, case when mtime > 1e7 then datetime(mtime, 'unixepoch') else '' end as mtime from reportfmt order by title"
        return json.loads(tkt("sql", "--json", query) or "[]")

    @classmethod
    def lineage(cls) -> dict:
        """Every report's canonical id, its title's slug, all at the top."""
        return {slug(t): None for t in cls.all()}

    @property
    def title(self) -> str:
        """The title of the report it names, one whose slug is its id before any other; empty for none."""
        titles, want = self.all(), key(self.id)
        exact = [t for t in titles if slug(t) == self.id]
        return next(iter(exact or [t for t in titles if want and key(t) == want]), "")

    @property
    def canonical(self) -> "Report":
        """The same report named by its title's slug; itself when it names none."""
        title = self.title
        return Report(self.kind, slug(title), self.view, self.params) if title else self

    @property
    def page(self) -> str:
        """Fossil's own page for it, under the site; empty when it names none."""
        title = self.title
        return "/rptview?title=%s" % quote_plus(title) if title else ""

    def exists(self) -> bool:
        return bool(self.title)

    def sqlcode(self) -> str:
        """Its sql as fossil holds it, without a closing semicolon; empty when it names no report."""
        rows, want = (
            json.loads(tkt("sql", "--json", "select title, sqlcode from reportfmt order by title") or "[]"),
            key(self.id),
        )
        found = [r for r in rows if slug(r["title"]) == self.id] or [
            r for r in rows if want and key(r["title"]) == want
        ]
        return found[0]["sqlcode"].strip().rstrip(";") if found else ""

    def query(self) -> "Rows":
        """Its rows, narrowed by its params, as a lazy query."""
        return Rows(self, {k: v for k, v in self.params.items() if k not in WINDOW})

    def select(self, **filters) -> list:
        """Its rows as its sql gives them, narrowed by its params and the filters given: each a column's value, tags
        any of its words; a key no column has narrows nothing."""
        return self.query().filter(**filters).rows()

    def resolve(self):
        """Its query, (~x)(**filters) its rows narrowed."""
        return self.select

    def children(self) -> list:
        """Its rows as the urns they name: a ticket by its # column, a wiki page by its page column."""
        return [o for o in self.query() if isinstance(o, Urn)]

    def render_json(self, **asked) -> dict:
        """Its json view, a page of its rows; asked its offset and limit."""
        named = self.canonical
        offset, limit = window(asked)
        filters = {k: v for k, v in self.params.items() if k not in WINDOW}
        return dict(
            named.brief(),
            title=named.title,
            page=named.page,
            **page(self.query(), offset, limit, self, self.own(named.id), filters),
        )


class Rows:
    """A report's rows as a lazy query, as a kind's objects are one: filter narrows it by columns, a slice is sql's
    limit and offset, and iterating gives the urn each row names, a ticket by its # column, a wiki page by its page
    column, carrying its row; a row naming neither, as it is."""

    def __init__(self, report: Report, filters=None, offset: int = 0, limit=None):
        self.report, self.filters, self.offset, self.limit = report, dict(filters or {}), offset, limit

    def changed(self, **given) -> "Rows":
        now = dict(filters=self.filters, offset=self.offset, limit=self.limit)
        return Rows(self.report, **dict(now, **given))

    def all(self) -> "Rows":
        return self

    def filter(self, **filters) -> "Rows":
        """Those whose columns match: tags and # any of the words given, any other column its value; a name no column
        has narrows nothing."""
        return self.changed(filters=dict(self.filters, **filters))

    def where(self, code: str) -> str:
        """Its filters as a sql condition on the report's rows, only those naming a column."""
        named = json.loads(tkt("sql", "--json", "select * from (%s\n) limit 1" % code) or "[]")
        columns = set(named[0]) if named else set()
        tests = []
        for k, v in self.filters.items():
            if k not in columns:
                continue
            col = '"%s"' % k.replace('"', '""')
            if k in ("tags", "#"):
                words = str(v).split()
                tests.append(
                    "(%s)"
                    % " or ".join(
                        "instr(' ' || coalesce(%s, '') || ' ', %s) > 0" % (col, literal(" %s " % w)) for w in words
                    )
                    if words
                    else "0"
                )
            else:
                tests.append("cast(%s as text) = %s" % (col, literal(str(v))))
        return " and ".join(tests) or "1"

    def sql(self, what: str = "*", windowed: bool = True) -> str:
        """Its query as sql, its window as limit and offset; empty for a report that names none."""
        code = self.report.sqlcode()
        if not code:
            return ""
        out = "select %s from (%s\n) where %s" % (what, code, self.where(code))
        if windowed and (self.limit is not None or self.offset):
            out += " limit %d offset %d" % (-1 if self.limit is None else self.limit, self.offset)
        return out

    def rows(self) -> list:
        """Its rows as the report's sql gives them."""
        query = self.sql()
        return json.loads(tkt("sql", "--json", query) or "[]") if query else []

    def total(self) -> int:
        """How many rows it has, its window aside."""
        query = self.sql("count(*) as n", windowed=False)
        return json.loads(tkt("sql", "--json", query) or "[]")[0]["n"] if query else 0

    def __iter__(self):
        for row in self.rows():
            named = (
                Urn("ticket", row["#"]).typed
                if row.get("#")
                else Urn("wiki", row["page"]).typed
                if row.get("page")
                else None
            )
            if named is None:
                yield row
                continue
            object.__setattr__(named, "_row", row)
            yield named

    def __getitem__(self, i):
        if isinstance(i, slice) and i.step is None and (i.start or 0) >= 0 and (i.stop is None or i.stop >= 0):
            return self.changed(**sliced(self.offset, self.limit, i.start or 0, i.stop))
        return list(self)[i]

    def __bool__(self):
        return bool(self[:1].rows())

    def __repr__(self):
        return "<%s rows %s>" % (self.report, self.filters)

    def first(self):
        return next(iter(self[:1]), None)

    def count(self) -> int:
        return self.total()

    def exists(self) -> bool:
        return bool(self)
