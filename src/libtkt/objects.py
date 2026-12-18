"""A kind's urns as a collection, after django's managers: Ticket.objects.all(), Page.objects.filter(parent=home).
A query is lazy and read afresh each time it is iterated; the urns it gives carry the kind's lineage as it was read,
so their parent, children and siblings take no further reads. A kind with a table names its columns, and a lookup on
one of them is asked of the tracker as sql, with a slice as its limit and offset; the urns read that way carry their row."""

import itertools
import json
import operator
import re

# each lookup's suffix after a double underscore, and how it tests a value against what was given
LOOKUPS = {
    "exact": operator.eq,
    "ne": operator.ne,
    "in": lambda value, given: value in given,
    "startswith": lambda value, given: str(value).startswith(given),
    "contains": lambda value, given: given in str(value),
}


def plain(value, given):
    """A urn's value compared as its id where a string or None is given, so parent="abc" matches urn:tkt:ticket:abc."""
    from .urn import Urn

    many = given if isinstance(given, (list, tuple, set)) else [given]
    return value.id if isinstance(value, Urn) and not any(isinstance(g, Urn) for g in many) else value


def field(obj, name: str):
    """A urn's value for a name: its row's column when it was read with one, else its attribute, called when a method."""
    row = obj.__dict__.get("_row") or {}
    if name in row:
        return row[name]
    from .urn import Urn

    value = getattr(obj, name)
    return value() if callable(value) and not isinstance(value, Urn) else value


def lookup(key: str, given):
    """A test of one urn for a keyword: its field against given, by the key's suffix."""
    name, _, how = key.partition("__")
    test = LOOKUPS.get(how or "exact")
    if test is None:
        raise ValueError("no lookup %s" % how)

    def check(obj):
        return test(plain(field(obj, name), given), given)

    check.key = (name, how or "exact", given)
    return check


def literal(value) -> str:
    """A value as a sql literal: a urn as its id, a number bare, anything else a quoted string."""
    from .urn import Urn

    value = value.id if isinstance(value, Urn) else value
    if value is None:
        return "null"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return "'%s'" % str(value).replace("'", "''")


def window(offset: int, limit, start: int, stop) -> dict:
    """A slice of a slice: start and stop taken within offset and limit, as the offset and limit they make."""
    end = None if limit is None else offset + limit
    if stop is not None:
        end = offset + stop if end is None else min(end, offset + stop)
    begin = offset + start if end is None else min(offset + start, end)
    return dict(offset=begin, limit=None if end is None else end - begin)


def where(expr: str, how: str, given) -> str:
    """A lookup as a sql condition on a column's expression."""
    if how == "exact":
        return "%s is null" % expr if given is None else "%s = %s" % (expr, literal(given))
    if how == "ne":
        return "%s is not null" % expr if given is None else "coalesce(%s != %s, 1)" % (expr, literal(given))
    if how == "in":
        return "%s in (%s)" % (expr, ", ".join(literal(g) for g in given) or "null")
    if how == "startswith":
        return "substr(%s, 1, %d) = %s" % (expr, len(str(given)), literal(given))
    return "instr(%s, %s) > 0" % (expr, literal(given))


class Query:
    """Some of a kind's urns, in its lineage's order or the order given; filter and exclude narrow it."""

    def __init__(self, cls, ids=None, tree=None, tests=(), limit=None, ordering=(), offset=0, of=None):
        self.cls, self.ids, self.tree, self.tests, self.limit, self.ordering = (
            cls,
            ids,
            tree,
            tuple(tests),
            limit,
            tuple(ordering),
        )
        self.offset, self.of = offset, of

    def changed(self, **given) -> "Query":
        now = dict(
            ids=self.ids,
            tree=self.tree,
            tests=self.tests,
            limit=self.limit,
            ordering=self.ordering,
            offset=self.offset,
            of=self.of,
        )
        return Query(self.cls, **dict(now, **given))

    def narrowed(self, test) -> "Query":
        return self.changed(tests=self.tests + (test,))

    def order_by(self, *names) -> "Query":
        """The same, sorted by the fields named, a leading dash for descending, or ? for a random order; as sql when
        each is a column or ?."""
        return self.changed(ordering=names)

    def random(self):
        """One of them picked at random, or None for none; a kind with its own random_one picks it unfiltered."""
        own = getattr(self.cls, "random_one", None)
        if own is not None and self.ids is None and not self.tests:
            return own()
        return self.order_by("?").first()

    def sql_ordered(self) -> bool:
        """Whether every field it is ordered by is a column of its kind, or the random order."""
        columns = getattr(self.cls, "columns", None) or {}
        return all(n == "?" or n.lstrip("-") in columns for n in self.ordering)

    def sql(self) -> bool:
        """Whether it is asked of the tracker: a kind with a table, no ids given, and a lookup or an order on its columns."""
        if self.ids is not None or not getattr(self.cls, "table", ""):
            return False
        return (bool(self.ordering) and self.sql_ordered()) or bool(self.pushed())

    def pushed(self) -> list:
        """The tests asked of the tracker as sql: the lookups on its kind's columns."""
        columns = getattr(self.cls, "columns", None) or {}
        return [t for t in self.tests if getattr(t, "key", None) and t.key[0] in columns]

    def sorted(self, objs: list) -> list:
        """Objects in its order, a pass per field from the last, so the first field leads."""
        if "?" in self.ordering:
            import random

            random.shuffle(objs)
            return objs
        for name in reversed(self.ordering):
            objs.sort(
                key=lambda o: (field(o, name.lstrip("-")) is not None, field(o, name.lstrip("-"))),
                reverse=name.startswith("-"),
            )
        return objs

    def rows(self, pushed: list) -> list:
        """The rows the tracker gives for the pushed tests, every column named, the limit applied when nothing is left to test."""
        from . import tkt

        cls = self.cls
        sql_order = self.sql_ordered()
        each = lambda n: "random()" if n == "?" else cls.columns[n.lstrip("-")] + (" desc" if n.startswith("-") else "")
        order = ", ".join(each(n) for n in self.ordering) if self.ordering and sql_order else getattr(cls, "order", "")
        query = "select %s from %s where %s%s%s" % (
            ", ".join("%s as %s" % (e, n) for n, e in cls.columns.items()),
            cls.table,
            " and ".join(where(cls.columns[t.key[0]], t.key[1], t.key[2]) for t in pushed) or "1",
            " order by %s" % order if order else "",
            self.sql_window() if len(pushed) == len(self.tests) and sql_order else "",
        )
        return json.loads(tkt("sql", "--json", query) or "[]")

    def sql_window(self) -> str:
        """Its slice as sql's limit and offset; empty for the whole."""
        if self.limit is None and not self.offset:
            return ""
        return " limit %d offset %d" % (-1 if self.limit is None else self.limit, self.offset)

    def windowed(self) -> bool:
        """Whether the tracker took its slice."""
        return self.sql() and len(self.pushed()) == len(self.tests) and self.sql_ordered()

    def __iter__(self):
        if self.windowed():
            return iter(self.found())
        stop = None if self.limit is None else self.offset + self.limit
        if self.ordering and not (self.sql() and self.sql_ordered()):
            return iter(self.sorted(list(self.found()))[self.offset : stop])
        return itertools.islice(self.found(), self.offset, stop)

    def found(self):
        if self.sql():
            pushed = self.pushed()
            rest = len(pushed) < len(self.tests)
            tree = self.tree if self.tree is not None else self.cls.lineage() if rest else None
            for row in self.rows(pushed):
                obj = self.cls.made(row["id"], tree)
                object.__setattr__(obj, "_row", row)
                if all(t(obj) for t in self.tests):
                    yield obj
            return
        tree = self.tree if self.tree is not None or self.ids is not None else self.cls.lineage()
        for id in tree if self.ids is None else self.ids:
            obj = self.cls.made(id, tree)
            if all(t(obj) for t in self.tests):
                yield obj

    def __getitem__(self, i):
        if isinstance(i, slice) and i.step is None and (i.start or 0) >= 0 and (i.stop is None or i.stop >= 0):
            return self.changed(**window(self.offset, self.limit, i.start or 0, i.stop))
        return list(self)[i]

    def related(self) -> "Query":
        """Those related to the urn it was read from, as its kind's related view finds them; for a kind with none,
        TypeError."""
        if self.of is None or getattr(self.of, "view_related", None) is None:
            raise TypeError("%s has no related" % (self.of if self.of is not None else self.cls.__name__))
        return self.of.view_related().typed.query()

    def values(self, *names) -> list:
        """Each one as a dict of the fields named, columns read with it and anything else from the urn."""
        return [{n: field(o, n) for n in names} for o in self]

    def __bool__(self):
        return any(True for _ in self)

    def __repr__(self):
        return "<%s.objects %s>" % (self.cls.__name__, [str(o) for o in self])

    def all(self) -> "Query":
        return self

    def filter(self, *tests, **lookups) -> "Query":
        """Those every test passes and every lookup matches: name=value, or name__<lookup>=value with a lookup of
        exact, ne, in, startswith or contains; a method such as parent is called."""
        out = self
        for t in tests + tuple(lookup(k, v) for k, v in lookups.items()):
            out = out.narrowed(t)
        return out

    def exclude(self, *tests, **lookups) -> "Query":
        """Those that fail at least one test or lookup."""
        kept = self.filter(*tests, **lookups).tests[len(self.tests) :]
        return self.narrowed(lambda obj: not all(t(obj) for t in kept))

    def get(self, *tests, **lookups):
        """The one that matches; LookupError for none or more than one."""
        found = list(self.filter(*tests, **lookups))
        if len(found) != 1:
            raise LookupError("%d %ss match, not one" % (len(found), self.cls.held_kind))
        return found[0]

    def first(self):
        return next(iter(self), None)

    def count(self) -> int:
        return sum(1 for _ in self)

    def exists(self) -> bool:
        return bool(self)

    def merge(self, found):
        """Those found, a query, a graph's nodes or any urns of its kind, merged deterministically into the most recently
        updated: bodies joined oldest first, tags joined, fields dict-updated oldest first so the newest's own win,
        every reference to the others repointed to it, and the others retired into it. The one merged into; None for
        none found. TypeError for one of another kind."""
        group = [u.typed for u in (found.all() if isinstance(found, Graph) else found)]
        strays = [str(u) for u in group if not isinstance(u, self.cls)]
        if strays:
            raise TypeError("only %ss are merged here, not %s" % (self.cls.held_kind, ", ".join(strays)))
        group = list({str(u.urn()): u for u in group}.values())
        if len(group) < 2:
            return group[0] if group else None
        order = sorted(group, key=lambda u: (u.updated(), str(u.urn())))
        into, olds = order[-1], order[:-1]
        field = into.section_field
        into.write_field(field, "\n\n".join(t for t in (u.read_field(field).strip() for u in order) if t))
        fields = {}
        for u in order:
            fields.update({k: v for k, v in u.metadata_values().items() if v not in (None, "", [])})
        own = into.metadata_values()
        for name, value in fields.items():
            if name != "tags" and name not in getattr(into, "lineage_fields", ()) and value != own.get(name):
                into.write_field(name, str(value).lower() if isinstance(value, bool) else str(value))
        into.write_field("tags", " ".join(sorted({w for u in order for w in u.read_field("tags").split()})))
        for old in olds:
            into.repoint(old)
            old.retire(into)
        return into


class Graph(dict):
    """A neighborhood as its json: its center's urn, each node by its urn with its hops from the center, and each edge
    as from, to and relation; the urns themselves in urns, by the same keys."""

    def __init__(self, center):
        super().__init__(center=str(center.urn()), nodes={}, edges=[])
        self.urns, self.linked, self.points = {}, set(), {}
        self.add(center, 0)

    def add(self, urn, hops: int) -> bool:
        """The urn as a node hops from the center; False for one it already has."""
        from .paging import item

        key = str(urn.urn())
        if getattr(urn, "point", None):
            self.points.setdefault(key, []).append(urn.point)
        if key in self.urns:
            return False
        self.urns[key] = urn
        self["nodes"][key] = dict(item(urn), hops=hops)
        return True

    def link(self, at, to, relation: str) -> None:
        edge = (str(at.urn()), str(to.urn()), relation)
        if edge not in self.linked:
            self.linked.add(edge)
            self["edges"].append(dict(zip(("from", "to", "relation"), edge)))

    def targets(self, relation: str, of: str = "") -> list:
        """The urns at the end of each edge of a relation from a node's key, the center's by default."""
        of = of or self["center"]
        return [self.urns[e["to"]] for e in self["edges"] if e["from"] == of and e["relation"] == relation]

    # the relations a neighbor is typed by, nearest first, as the first that reaches it
    RELATIONS = ("parent", "child", "blocker", "sibling", "related")

    def drawn(self):
        """It as the graph page draws it: the center typed center, each neighbor by the nearest relation reaching it,
        each node's body a link to it, and each edge typed by its relation."""
        from libtkt.graph import Edge, Graph as Drawn, Node

        rank = lambda r: self.RELATIONS.index(r) if r in self.RELATIONS else len(self.RELATIONS)
        hops = {k: n.get("hops", 0) for k, n in self["nodes"].items()}
        reached, best = {}, {}
        for e in self["edges"]:
            near = (hops.get(e["from"], 0), rank(e["relation"]))
            if e["to"] != self["center"] and (e["to"] not in best or near < best[e["to"]]):
                reached[e["to"]], best[e["to"]] = e["relation"], near
        rows = self.rows()
        titles = self.titles(rows)
        nodes = []
        for key, n in self["nodes"].items():
            urn = self.urns[key]
            title = titles[key]
            kind = "center" if key == self["center"] else reached.get(key, "other")
            href = (urn.view and getattr(urn, "point", None) and urn.href) or n.get("href", "")
            body, said = "[%s](%s)" % (title, href), self.said(rows.get(key))
            node = Node(
                key,
                title,
                kind,
                tags=["hops:%d" % hops[key]] + self.fields(rows.get(key)),
                body=body + said[1],
                size=24,
            )
            node.description = said[0]
            node.points = getattr(self, "points", {}).get(key, [])
            nodes.append(node)
        edges = [Edge(e["from"], e["to"], e["relation"]) for e in self["edges"]]
        tags, tagged = self.tagged(
            sorted({e.target for e in edges if e.relation == "related" and e.source == self["center"]}), rows
        )
        for t in tags:
            t.size = 300 * sum(1 for e in tagged.edges if e.source == t.id)
        nodes += tags
        edges = [
            e for e in edges if not (e.relation == "related" and e.source == self["center"] and e.target in tagged)
        ] + tagged.edges
        return Drawn(self["center"], nodes, edges + self.blocking(edges, rows))

    def titles(self, rows: dict) -> dict:
        """Each node's title by key: its row's, else its id's last part; a title two nodes share grown by its id's
        parts before it until it is theirs alone, as kinds/__init__.py."""
        parts = {k: [p for p in re.split(r"[:/]", str(u.id).rstrip("/")) if p] for k, u in self.urns.items()}
        named = lambda u: (
            (getattr(u, "point", None) or {}).get("name") if isinstance(getattr(u, "point", None), dict) else None
        )
        out = {
            k: (rows.get(k) or {}).get("title") or named(u) or (parts[k] or [""])[-1] or u.label
            for k, u in self.urns.items()
        }
        for depth in range(2, max(map(len, parts.values()), default=1) + 1):
            seen = {}
            for k, t in out.items():
                seen.setdefault(t, []).append(k)
            shared = [k for ks in seen.values() if len(ks) > 1 for k in ks if not (rows.get(k) or {}).get("title")]
            if not shared:
                break
            for k in shared:
                out[k] = "/".join(parts[k][-depth:]) or out[k]
        return out

    CHIPPED = ("severity", "type", "subsystem", "status")
    # the fields its drawing reads of each node: the chip's, and its title, tags and blockers
    READ = ("title", "tags", "blockers") + CHIPPED

    def rows(self) -> dict:
        """The fields its drawing reads, by node key: one query for each kind that reads many at once, and one node at
        a time for any other; none for a node of a kind that keeps no fields."""
        by, out = {}, {}
        for key, urn in self.urns.items():
            by.setdefault(type(urn.typed), []).append(key)
        for kind, keys in by.items():
            if hasattr(kind, "read_many"):
                got = kind.read_many([self.urns[k].id for k in keys], self.READ)
                out.update({k: got.get(self.urns[k].id.lower()[:10]) for k in keys})
                continue
            for k in keys:
                try:
                    out[k] = dict(
                        self.urns[k].typed.metadata(list(self.CHIPPED + ("tags",))),
                        title=self.urns[k].titled(self.urns[k]).get("title"),
                    )
                except (KeyError, NotImplementedError, AttributeError, ValueError):
                    out[k] = None
        return out

    def blocking(self, edges: list, rows: dict) -> list:
        """An edge from each of its nodes to each of its blockers it also holds, but those it already has."""
        from libtkt.graph import Edge

        have = {(e.source, e.target, e.relation) for e in edges}
        ids = {self.urns[k].id.lower(): k for k in self.urns}
        out = []
        for key, row in rows.items():
            for b in str((row or {}).get("blockers") or "").lower().split():
                to = next((k for i, k in ids.items() if i.startswith(b) or b.startswith(i)), None)
                edge = (key, to, "blocker")
                if to and edge not in have:
                    have.add(edge)
                    out.append(Edge(*edge))
        return out

    def said(self, row) -> tuple:
        """Its comments as a line for its description, and the last one quoted for its body; empty for none."""
        n = int((row or {}).get("comments") or 0)
        if not n:
            return "", ""
        line = "%d comment%s, the last %s" % (n, "" if n == 1 else "s", row.get("commented") or "")
        last = str(row.get("last_comment") or "").strip()
        return line, "\n\n**%s:**\n\n> %s" % (line, "\n> ".join(last.splitlines())) if last else ""

    def fields(self, row) -> list:
        """The fields a ticket's chip shows, each as field:value; none for a node that keeps none."""
        return ["%s:%s" % (f, row[f]) for f in self.CHIPPED if (row or {}).get(f)]

    def tagged(self, related: list, rows: dict):
        """Each tag the center shares with a related node as a tag node, its tagged report filtered to it, and the
        edges center to tag to node; a set of the nodes so reached, with those edges as its edges."""
        from libtkt.graph import Edge, Node
        from .urn import Urn

        def words(key):
            tags = (rows.get(key) or {}).get("tags") or ""
            return (" ".join(tags) if isinstance(tags, list) else str(tags)).split()

        center = self.urns[self["center"]]
        mine, nodes, reached = words(self["center"]), {}, type("Tagged", (set,), {})()
        reached.edges = []
        report = getattr(center, "related_report", "")
        for key in related:
            for word in [w for w in words(key) if w in mine]:
                tag = str(Urn("report", report, "", {"tags": word}))
                if tag not in nodes:
                    nodes[tag] = Node(tag, word, "tag", body="[%s](/report/by-tag#tag=%s)" % (word, word), size=18)
                    reached.edges.append(Edge(self["center"], tag, "tag"))
                reached.edges.append(Edge(tag, key, "tagged"))
                reached.add(key)
        return list(nodes.values()), reached

    def __sub__(self, other: "Graph") -> "Graph":
        """Its nodes other lacks, its center kept, and its edges between those left, as a graph of the same center."""
        if not isinstance(other, Graph):
            return NotImplemented
        left = Graph.__new__(Graph)
        keep = {k for k in self.urns if k not in other.urns} | {self["center"]}
        dict.__init__(
            left, center=self["center"], nodes={k: v for k, v in self["nodes"].items() if k in keep}, edges=[]
        )
        left.urns, left.linked = {k: v for k, v in self.urns.items() if k in keep}, set()
        for e in self["edges"]:
            if e["from"] in keep and e["to"] in keep:
                left.linked.add((e["from"], e["to"], e["relation"]))
                left["edges"].append(dict(e))
        return left

    def all(self) -> list:
        """Its nodes' urns but the center's, in key order."""
        return [self.urns[k] for k in sorted(self.urns) if k != self["center"]]


class Topology:
    """Mixed into a resource's kind: its edges to those one hop away, and its neighborhood at a zoom as a graph."""

    # the relations each zoom adds: lineage and blockers, then siblings, then what its tags relate it to, then its points
    ZOOMS = (("parent", "child", "blocker"), ("sibling",), ("related",), ("point",))

    def blockers(self) -> list:
        """Those it waits on; none for a kind that keeps no blockers."""
        return []

    def points(self) -> list:
        """Where it meets the world, as kind and urn pairs; none for a kind that keeps no points."""
        return []

    # the relations walked from the center alone: a related report per node is slow, a tag shared with a neighbor is not near, and a neighbor's points are its own
    CENTERED = ("related", "point")

    def edges(self, zoom: int = len(ZOOMS), skip: tuple = ()):
        """Each relation and urn one hop away, of the relations zoom takes in: its parent and children by its kind's
        lineage and its blockers, then under a parent its siblings, then what its related view finds; none of a kind
        it cannot read."""
        from .urn import Urn

        wanted = {r for level in self.ZOOMS[: max(0, int(zoom))] for r in level} - set(skip)
        try:
            up = self.parent() if wanted & {"parent", "sibling"} else None
            near = [("child", o) for o in self.children()] if "child" in wanted else []
            if up is not None:
                near = (
                    ([("parent", up)] if "parent" in wanted else [])
                    + near
                    + ([("sibling", o) for o in self.siblings()] if "sibling" in wanted else [])
                )
        except (NotImplementedError, OSError):
            near = []
        yield from near
        if "blocker" in wanted:
            for o in self.blockers():
                yield "blocker", o
        if "related" in wanted and getattr(self, "related_report", ""):
            for o in self.view_related().typed.query():
                if isinstance(o, Urn) and o != self:
                    yield "related", o
        if "point" in wanted:
            yield from self.points()

    def centered(self):
        """It as its kind's lineage keys it, bare of view and params."""
        try:
            tree = self.tree()
        except NotImplementedError:
            return self.urn()
        return self.made(self.keyed(tree), tree)

    def neighborhood(self, zoom: int = 1, hops: int = 1) -> Graph:
        """Those out to hops from it by the relations zoom takes in, and the edges to them, as a graph: zoom 1 its
        parent, children and blockers, 2 its siblings too, 3 what its tags relate it to as well, 4 its points. Each
        hop walks those the last one found of its own kind, a ticket's tickets and so on, a node at the hop that first
        reached it; its related and points only from it. A node is under each relation that reaches it."""
        center = self.centered()
        if hasattr(center, "prefetch"):
            center.prefetch()
        graph = Graph(center)
        frontier, trees = [center], {}

        # a node to walk, holding its kind's lineage, read once a walk, so its parent, children and siblings take no reads
        def held(to):
            kind = type(to.typed)
            if kind not in trees:
                try:
                    trees[kind] = kind.lineage()
                except (NotImplementedError, AttributeError, ValueError):
                    trees[kind] = None
            tree = trees[kind]
            return (
                to.typed
                if tree is None
                else kind.made(to.typed.keyed(tree) if hasattr(to.typed, "keyed") else to.id, tree)
            )

        for hop in range(1, max(1, int(hops)) + 1):
            ahead = []
            for at in frontier:
                walk = getattr(at, "edges", None)
                for relation, to in walk(zoom, skip=() if hop == 1 else self.CENTERED) if walk else ():
                    onward = type(to.typed) is type(center.typed) and getattr(to, "point", None) is None
                    if graph.add(to, hop) and str(to.urn()) != graph["center"] and hop < int(hops) and onward:
                        ahead.append(held(to))
                    graph.link(at, to, relation)
            frontier = ahead
        return graph

    @property
    def nearby(self) -> Graph:
        """Its lineage and siblings, the graph at zoom 2."""
        return self.neighborhood(2)

    @property
    def similar(self) -> Graph:
        """Its whole neighborhood, the graph at zoom 3."""
        return self.neighborhood(3)

    @property
    def sibling_graph(self) -> Graph:
        """Its siblings alone: zoom 2 less zoom 1."""
        return self.neighborhood(2) - self.neighborhood(1)

    @property
    def related_graph(self) -> Graph:
        """What its tags relate it to alone: zoom 3 less zoom 2."""
        return self.neighborhood(3) - self.neighborhood(2)

    # each mode of its neighborhood that the topo view draws, by name, and the graph it is
    MODES = {"nearby": "nearby", "similar": "similar", "sibling": "sibling_graph", "related": "related_graph"}

    BATCH = 3

    def acted_compact_neighborhood(self):
        """Its siblings merged, a group at a time, as its kind's objects merge them: a topology preserving merge. Its
        own urn."""
        for group in self.merge_groups(self.sibling_graph):
            type(self).objects.merge(group)
        return self.centered()

    def merge_groups(self, graph: Graph) -> list:
        """The graph's nodes of its kind, in key order, in groups of at most three; a group of one is left out."""
        keys = [u.typed for u in graph.all() if u.kind == self.kind]
        groups = [keys[i : i + self.BATCH] for i in range(0, len(keys), self.BATCH)]
        return [g for g in groups if len(g) > 1]

    def updated(self):
        """When it last changed, comparable with its kind's others; NotImplementedError for a kind that keeps none."""
        raise NotImplementedError("a %s keeps no time it changed" % self.noun)

    def repoint(self, old) -> None:
        """Every reference to old made one to it; NotImplementedError for a kind that cannot."""
        raise NotImplementedError("a %s's references are not repointed" % self.noun)

    def retire(self, into) -> None:
        """It taken out of circulation as merged into into; NotImplementedError for a kind that cannot."""
        raise NotImplementedError("a %s is not retired" % self.noun)

    def render_json_topo(self, **asked) -> dict:
        """Its topo view: its neighborhood at the zoom asked, its lineage, siblings and related by default, out to the hops asked,
        one by default, as the graph page's json; of one of its modes, that mode's graph."""
        of = asked.get("of")
        if of in self.MODES:
            return getattr(self, self.MODES[of]).drawn().json()
        hops = min(self.HOPS, max(1, int(asked.get("hops") or 1)))
        return self.neighborhood(int(asked.get("zoom") or 4), hops).drawn().json()

    # the most hops the topo view walks, as a walk grows with each
    HOPS = 3

    def render_json_related(self, **asked) -> dict:
        """Its related view's json, as its related report's page gives it, of the related edges of its graph."""
        from .paging import page, window

        report = self.view_related()
        named = report.canonical
        offset, limit = window(asked)
        found = self.neighborhood(3).targets("related")
        return dict(
            named.brief(),
            title=named.title,
            page=named.page,
            **page(found, offset, limit, report, report.own(named.id), report.params),
        )


class Manager:
    """A kind's objects, read from its class, Ticket.objects, or from one of them, t.objects, whose related() are
    those related to t. TypeError on a class that holds no kind."""

    def __get__(self, obj, cls):
        if not getattr(cls, "held_kind", ""):
            raise TypeError("%s holds no kind" % cls.__name__)
        return Query(cls, of=obj)
