"""Intent: pin a resource's neighborhood at each zoom, graph subtraction, and the compact_neighborhood urn action, a
deterministic merge of its siblings, a few at a time. Targets: Graph and Topology in libtkt.objects (neighborhood,
nearby, similar, sibling_graph, merge_groups, merged, the graph view); Ticket.updated, repoint and retire in
libtkt.kinds.ticket; Page.repoint and retire in the wiki plugin; the hub runner's compact tool. The tickets are the ui
plugin's demo tickets, in tests/fixtures/neighborhood.json, held in sqlite so the real sql runs."""

import copy
import json
import sqlite3
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit
SEED = json.loads((Path(__file__).parent / "fixtures" / "neighborhood.json").read_text())["tickets"]
GUIDE, PIKCHR, STATE, MERMAID, KETTLE, ROLLBACK, PARTITIONS = ("9a1c0de00%d" % n for n in range(1, 8))
FIELDS = ("title", "type", "status", "subsystem", "priority", "severity", "tags", "parent", "blockers", "description")
METADATA = ("type", "status", "subsystem", "priority", "severity", "tags")


def urn(id):
    return "urn:tkt:ticket:%s" % id


class Tracker:
    """The tracker as tkt answers it, its ticket table in sqlite; each write bumps the ticket's mtime."""

    def __init__(self, tickets):
        self.db, self.calls, self.closed, self.clock = (
            sqlite3.connect(":memory:", check_same_thread=False),
            [],
            {},
            2460100.0,
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            "create table ticket(tkt_id integer primary key, tkt_uuid, tkt_ctime, tkt_mtime, resolution, %s)"
            % ", ".join(FIELDS)
        )
        self.db.execute("create table ticketchng(tkt_id, tkt_mtime, icomment)")
        for n, t in enumerate(tickets):
            self.db.execute(
                "insert into ticket(tkt_uuid, tkt_ctime, tkt_mtime, %s) values (?, ?, ?, %s)"
                % (", ".join(FIELDS), ", ".join("?" * len(FIELDS))),
                [t["id"] + "0" * 30, n, t["mtime"]] + [t[f] for f in FIELDS],
            )

    def write(self, uuid, **values):
        self.clock += 1
        sets = ", ".join("%s=?" % k for k in values)
        self.db.execute(
            "update ticket set %s, tkt_mtime=? where tkt_uuid like ?" % sets, [*values.values(), self.clock, uuid + "%"]
        )

    def __call__(self, *args, stdin=None):
        self.calls.append((args, stdin))
        verb, rest = args[0], args[1:]
        if verb == "sql":
            try:
                return json.dumps([dict(r) for r in self.db.execute(rest[-1])])
            except sqlite3.OperationalError as e:
                raise RuntimeError(str(e))
        if verb == "show":
            if (
                "/" in rest[0]
                or not self.db.execute("select 1 from ticket where tkt_uuid like ?", [rest[0] + "%"]).fetchone()
            ):
                raise RuntimeError("no ticket %s" % rest[0])
            return "# %s" % self.ticket(rest[0])["title"]
        if verb == "edit":
            self.write(rest[0], description=stdin)
        elif verb == "set":
            self.write(rest[0], **{rest[1]: stdin if len(rest) < 3 else " ".join(rest[2:])})
        elif verb in ("tag", "block", "parent"):
            field = {"tag": "tags", "block": "blockers", "parent": "parent"}[verb]
            self.write(rest[0], **{field: "" if rest[1:] == ("--clear",) else " ".join(rest[1:])})
        elif verb == "close":
            given = dict(a.split("=", 1) for a in rest[1:])
            self.write(rest[0], status="Closed", resolution=given.get("resolution", ""))
            self.closed[rest[0][:10]] = stdin
        else:
            raise AssertionError("unexpected tkt %s" % (args,))
        return ""

    def ticket(self, id):
        return dict(self.db.execute("select * from ticket where tkt_uuid like ?", [id + "%"]).fetchone())

    def table(self):
        return [dict(r) for r in self.db.execute("select * from ticket order by tkt_uuid")]

    def writes(self):
        return [c for c in self.calls if c[0][0] != "sql"]


class Related:
    """A related view whose query finds every ticket sharing a tag word with the one asked about."""

    def __init__(self, tracker, of):
        self.tracker, self.of, self.typed = tracker, of, self

    def query(self):
        from libtkt.urn import Ticket

        words = set(self.tracker.ticket(self.of)["tags"].split())
        return [Ticket("ticket", r["tkt_uuid"][:10]) for r in self.tracker.table() if words & set(r["tags"].split())]


@pytest.fixture
def tracker(harness, monkeypatch):  # noqa: F811
    """The demo tickets as a tracker, its related view finding tickets by a shared tag word."""
    import libtkt
    from libtkt.urn import Ticket

    made = Tracker(copy.deepcopy(SEED))
    monkeypatch.setattr(libtkt, "tkt", made)
    monkeypatch.setattr(Ticket, "view_related", lambda self: Related(made, self.id))
    monkeypatch.setattr(Ticket, "metadata_schema", lambda self: {"properties": {f: {} for f in METADATA}})
    return made


def ticket(id):
    from libtkt.urn import Ticket

    return Ticket("ticket", id)


def compact(id):
    from libtkt.urn import Urn

    return (~Urn.parse("urn:tkt:ticket:%s;tool=self:compact_neighborhood" % id).typed)()


def edges(g):
    return sorted((e["to"], e["relation"]) for e in g["edges"])


def drawn(g):
    return {k: v for k, v in g.items() if k != "generatedAt"}


class TestDrawn:
    def test_a_blocker_between_two_of_its_nodes_is_an_edge_though_the_center_is_neither(self, tracker):
        g = ticket(PIKCHR).neighborhood(2).drawn().json()
        assert {(e["source"], e["target"]) for e in g["edges"] if e["relation"] == "blocker"} == {
            (urn(STATE), urn(PIKCHR))
        }

    def test_a_blocker_from_the_center_is_drawn_once(self, tracker):
        g = ticket(KETTLE).neighborhood(1).drawn().json()
        blockers = sorted((e["source"], e["target"]) for e in g["edges"] if e["relation"] == "blocker")
        assert blockers == [(urn(KETTLE), urn(STATE)), (urn(KETTLE), urn(ROLLBACK))]

    def test_each_tag_it_shares_is_a_node_sized_by_the_tickets_that_carry_it(self, tracker):
        g = ticket(PIKCHR).neighborhood(3).drawn().json()
        tags = {n["title"]: n["size"] for n in g["nodes"] if n["type"] == "tag"}
        assert tags == {"demo": 6 * 300, "example": 2 * 300}

    def test_a_related_ticket_is_reached_through_its_tags_not_from_the_center(self, tracker):
        g = ticket(PIKCHR).neighborhood(3).drawn().json()
        assert not [e for e in g["edges"] if e["relation"] == "related"]
        tagged = sorted(
            e["target"] for e in g["edges"] if e["relation"] == "tagged" and e["source"].endswith("tags=example")
        )
        assert tagged == sorted([urn(GUIDE), urn(STATE)])


def nodes(g):
    return {n["id"]: n for n in g["nodes"]}


class TestDrawnNodes:
    def test_the_center_is_typed_center_and_the_root(self, tracker):
        g = ticket(PIKCHR).neighborhood(2).drawn().json()
        assert g["root"] == urn(PIKCHR) and nodes(g)[urn(PIKCHR)]["type"] == "center"

    def test_a_node_reached_two_ways_is_typed_by_the_nearer(self, tracker):
        g = ticket(STATE).neighborhood(2).drawn().json()
        assert nodes(g)[urn(PIKCHR)]["type"] == "blocker"

    def test_each_node_has_its_title_and_a_link_to_its_page(self, tracker):
        n, title = nodes(ticket(PIKCHR).neighborhood(1).drawn().json())[urn(GUIDE)], SEED[0]["title"]
        assert n["title"] == title and n["body"].startswith("[%s](" % title)
        assert n["body"].endswith("/ticket/%s)" % GUIDE) and not n.get("description")

    def test_a_ticket_node_carries_its_chips_fields_and_leaves_out_an_empty_one(self, tracker):
        g = nodes(ticket(PIKCHR).neighborhood(2).drawn().json())
        assert g[urn(GUIDE)]["tags"] == [
            "hops:1",
            "severity:Important",
            "type:Feature_Request",
            "subsystem:ui",
            "status:WIP",
        ]
        assert g[urn(STATE)]["tags"] == ["hops:1", "severity:Minor", "type:Documentation", "status:Review"]


class TestHops:
    def test_one_hop_is_the_neighborhood_as_it_was(self, tracker):
        t = ticket(PIKCHR)
        assert edges(t.neighborhood(2, 1)) == edges(t.neighborhood(2))

    def test_each_hop_walks_those_the_last_found(self, tracker):
        g = ticket(MERMAID).neighborhood(1, 2)
        assert g["nodes"][urn(PIKCHR)]["hops"] == 1 and g["nodes"][urn(GUIDE)]["hops"] == 2
        assert (urn(PIKCHR), urn(GUIDE), "parent") in {(e["from"], e["to"], e["relation"]) for e in g["edges"]}

    def test_a_node_keeps_the_hop_that_first_reached_it(self, tracker):
        g = ticket(MERMAID).neighborhood(1, 3)
        assert g["nodes"][urn(PIKCHR)]["hops"] == 1 and g["nodes"][urn(MERMAID)]["hops"] == 0

    def test_a_node_two_hops_out_is_typed_by_the_edge_that_reached_it(self, tracker):
        g = nodes(ticket(MERMAID).neighborhood(1, 2).drawn().json())
        assert (g[urn(GUIDE)]["type"], g[urn(GUIDE)]["tags"][0]) == ("parent", "hops:2")

    def test_related_is_walked_from_the_center_alone(self, tracker, monkeypatch):
        from libtkt.urn import Ticket

        asked = []
        real = Ticket.view_related
        monkeypatch.setattr(Ticket, "view_related", lambda self: asked.append(self.id) or real(self))
        ticket(PIKCHR).neighborhood(3, 2)
        assert asked == [PIKCHR]

    def test_the_view_takes_its_hops_and_caps_them(self, tracker, monkeypatch):
        t, seen = ticket(MERMAID), []
        monkeypatch.setattr(type(t), "neighborhood", lambda self, zoom=1, hops=1: seen.append(hops) or Graph0(self))
        t.render_json_topo(zoom="1", hops="2")
        t.render_json_topo(zoom="1", hops="99")
        assert seen == [2, type(t).HOPS]


def Graph0(t):
    from libtkt.objects import Graph

    return Graph(t.centered())

    def test_a_tag_node_links_to_the_tickets_with_its_tag(self, tracker):
        tag = [n for n in ticket(PIKCHR).neighborhood(3).drawn().json()["nodes"] if n["title"] == "example"][0]
        assert tag["type"] == "tag" and tag["body"] == "[example](/report/by-tag#tag=example)"


class TestPoints:
    POINTS = [
        {"source": {"ref": "urn:tkt:ticket:x"}, "at": "urn:tkt:ticket:%s" % GUIDE, "kind": "change"},
        {"source": {"ref": "urn:tkt:ticket:x"}, "at": {"urn": "urn:tkt:ticket:%s" % KETTLE}, "kind": "test"},
        {"source": {"ref": "urn:tkt:ticket:x"}, "at": "not a urn", "kind": "doc"},
    ]

    @pytest.fixture
    def scoped(self, tracker, monkeypatch):
        from libtkt.urn import Ticket

        real = Ticket.read_field
        monkeypatch.setattr(
            Ticket,
            "read_field",
            lambda self, name: json.dumps(self.POINTS) if name == "microscope_data" else real(self, name),
        )
        Ticket.POINTS = self.POINTS
        yield
        del Ticket.POINTS

    def test_its_points_are_each_kind_and_where_it_meets_the_world(self, scoped):
        assert [(k, str(u)) for k, u in ticket(PARTITIONS).points()] == [("change", urn(GUIDE)), ("test", urn(KETTLE))]

    def test_zoom_four_adds_an_edge_to_each_point_by_its_kind(self, scoped):
        g = ticket(PARTITIONS).neighborhood(4).drawn().json()
        assert {(e["target"], e["relation"]) for e in g["edges"] if e["relation"] in ("change", "test")} == {
            (urn(GUIDE), "change"),
            (urn(KETTLE), "test"),
        }

    def test_a_point_on_a_node_already_nearer_keeps_the_nearer_type(self, scoped):
        assert nodes(ticket(PARTITIONS).neighborhood(4).drawn().json())[urn(GUIDE)]["type"] == "parent"

    def test_points_are_read_of_the_center_alone(self, scoped, monkeypatch):
        from libtkt.urn import Ticket

        asked, real = [], Ticket.points
        monkeypatch.setattr(Ticket, "points", lambda self: asked.append(self.id) or real(self))
        ticket(PARTITIONS).neighborhood(4, 3)
        assert asked == [PARTITIONS]

    def test_zoom_three_reads_no_points(self, tracker, monkeypatch):
        from libtkt.urn import Ticket

        monkeypatch.setattr(Ticket, "points", lambda self: pytest.fail("zoom 3 reads no points"))
        ticket(PARTITIONS).neighborhood(3).drawn()


class TestDrawnComments:
    def test_a_node_says_how_many_comments_and_quotes_the_last(self, tracker):
        at = tracker.db.execute("select tkt_id from ticket where tkt_uuid like ?", (GUIDE + "%",)).fetchone()[0]
        tracker.db.executemany(
            "insert into ticketchng values (?, ?, ?)", [(at, 2460100.0, "first"), (at, 2460101.0, "second\nline")]
        )
        n = nodes(ticket(PIKCHR).neighborhood(2).drawn().json())[urn(GUIDE)]
        assert n["description"].startswith("2 comments, the last ")
        assert n["body"].endswith("> second\n> line")

    def test_a_node_with_none_says_nothing(self, tracker):
        n = nodes(ticket(PIKCHR).neighborhood(2).drawn().json())[urn(STATE)]
        assert not n.get("description") and "comment" not in n["body"]


class TestDrawnReads:
    def test_drawing_reads_its_nodes_fields_in_one_query(self, tracker):
        g = ticket(PIKCHR).neighborhood(2)
        before = len(tracker.calls)
        g.drawn()
        assert len(tracker.calls) - before == 1


class TestModes:
    @pytest.mark.parametrize(
        "mode, graph",
        [("nearby", "nearby"), ("similar", "similar"), ("sibling", "sibling_graph"), ("related", "related_graph")],
    )
    def test_each_mode_is_its_graph_drawn(self, tracker, mode, graph):
        t = ticket(PIKCHR)
        assert drawn(t.render_json_topo(of=mode)) == drawn(getattr(t, graph).drawn().json())

    def test_the_related_graph_holds_none_of_zoom_two_but_the_center(self, tracker):
        t = ticket(PIKCHR)
        assert set(t.related_graph.urns) & set(t.neighborhood(2).urns) == {urn(PIKCHR)}

    def test_a_mode_it_does_not_have_is_the_zoom_asked(self, tracker):
        t = ticket(PIKCHR)
        assert drawn(t.render_json_topo(of="bogus", zoom="1")) == drawn(t.neighborhood(1).drawn().json())

    def test_a_topo_urn_carries_its_mode_to_the_view(self, tracker):
        from libtkt.urn import Urn

        g = ~Urn.parse("urn:tkt:ticket:%s;view=topo;format=json;of=sibling" % PIKCHR)
        assert {n["type"] for n in g["nodes"]} == {"center", "sibling"}


class TestTopoRoutes:
    @pytest.fixture
    def app(self, tracker, monkeypatch):
        from test_views import page_app, page_python

        found = page_python()
        if found is None:
            pytest.skip("no Microdot: neither installed nor fetched for the omnibus")
        if found:
            monkeypatch.syspath_prepend(found["PYTHONPATH"])
        return page_app("ticket", monkeypatch)

    def get(self, app, path, query=""):
        from test_views import ask

        status, kind, body = ask(app, path, query)
        return status, kind, json.loads(body) if "json" in kind else body

    def test_a_topo_json_is_its_topo_view(self, app):
        status, kind, g = self.get(app, "/%s/topo.json" % PIKCHR)
        assert status == 200 and "json" in kind and g["root"] == urn(PIKCHR)
        assert {n["type"] for n in g["nodes"]} == {"center", "parent", "child", "sibling", "tag", "related"}

    def test_a_topo_json_takes_its_zoom(self, app):
        g = self.get(app, "/%s/topo.json" % PIKCHR, "zoom=1")[2]
        assert {n["type"] for n in g["nodes"]} == {"center", "parent", "child"}

    def test_a_modes_topo_json_is_that_mode(self, app):
        g = self.get(app, "/%s/sibling/topo.json" % PIKCHR)[2]
        assert {n["type"] for n in g["nodes"]} == {"center", "sibling"}

    def test_a_name_that_is_no_mode_is_not_found(self, app):
        assert self.get(app, "/%s/bogus/topo.json" % PIKCHR)[0] == 404


class TestZoom:
    def test_zoom_one_is_its_parent_and_children(self, tracker):
        assert edges(ticket(PIKCHR).neighborhood(1)) == [(urn(GUIDE), "parent"), (urn(MERMAID), "child")]

    def test_zoom_one_takes_in_its_blockers_though_no_lineage_joins_them(self, tracker):
        assert edges(ticket(KETTLE).neighborhood(1)) == [(urn(STATE), "blocker"), (urn(ROLLBACK), "blocker")]
        assert ticket(KETTLE).neighborhood() == ticket(KETTLE).neighborhood(1)

    def test_the_topo_view_has_its_blockers_unasked(self, tracker):
        g = ticket(KETTLE).render_json_topo()
        assert sorted(
            (e["target"], e["relation"])
            for e in g["edges"]
            if e["relation"] == "blocker" and e["source"] == urn(KETTLE)
        ) == [(urn(STATE), "blocker"), (urn(ROLLBACK), "blocker")]

    def test_a_blocker_that_is_a_sibling_is_one_node_under_both_relations(self, tracker):
        g = ticket(STATE).neighborhood(2)
        assert sorted(r for to, r in edges(g) if to == urn(PIKCHR)) == ["blocker", "sibling"]
        assert len(g["nodes"]) == 5

    def test_a_blocker_no_ticket_matches_is_left_out(self, tracker):
        tracker.db.execute("update ticket set blockers=? where tkt_uuid like ?", ["feedfacade " + STATE, KETTLE + "%"])
        assert edges(ticket(KETTLE).neighborhood(1)) == [(urn(STATE), "blocker")]

    def test_what_a_ticket_blocks_is_no_neighbor_of_it(self, tracker):
        assert urn(KETTLE) not in ticket(ROLLBACK).neighborhood(2)["nodes"]

    def test_zoom_two_adds_its_siblings(self, tracker):
        assert edges(ticket(PIKCHR).neighborhood(2)) == [
            (urn(GUIDE), "parent"),
            (urn(STATE), "sibling"),
            (urn(MERMAID), "child"),
            (urn(ROLLBACK), "sibling"),
            (urn(PARTITIONS), "sibling"),
        ]

    def test_zoom_three_adds_what_its_tags_relate_it_to(self, tracker):
        related = [to for to, r in edges(ticket(PIKCHR).neighborhood(3)) if r == "related"]
        assert related == [urn(GUIDE), urn(STATE), urn(MERMAID), urn(KETTLE), urn(ROLLBACK), urn(PARTITIONS)]

    def test_a_node_reached_twice_is_one_node_under_both_relations(self, tracker):
        g = ticket(PIKCHR).neighborhood(3)
        assert sorted(r for to, r in edges(g) if to == urn(GUIDE)) == ["parent", "related"]
        assert len(g["nodes"]) == 7

    def test_every_node_is_one_hop_out_and_the_center_none(self, tracker):
        g = ticket(PIKCHR).neighborhood(3)
        assert {k: n["hops"] for k, n in g["nodes"].items() if n["hops"] != 1} == {urn(PIKCHR): 0}

    def test_zoom_zero_is_the_center_alone(self, tracker):
        g = ticket(PIKCHR).neighborhood(0)
        assert (list(g["nodes"]), g["edges"]) == ([urn(PIKCHR)], [])

    def test_a_lower_zoom_asks_nothing_of_the_related_view(self, tracker, monkeypatch):
        from libtkt.urn import Ticket

        monkeypatch.setattr(Ticket, "view_related", lambda self: pytest.fail("zoom 2 reads no related view"))
        ticket(PIKCHR).neighborhood(2)

    def test_at_the_top_there_are_no_siblings_and_no_parent(self, tracker):
        assert edges(ticket(GUIDE).neighborhood(2)) == [
            (urn(n), "child") for n in (PIKCHR, STATE, ROLLBACK, PARTITIONS)
        ]

    def test_nearby_and_similar_are_zoom_two_and_three(self, tracker):
        t = ticket(PIKCHR)
        assert (t.nearby, t.similar) == (t.neighborhood(2), t.neighborhood(3))

    def test_the_topo_view_is_zoom_three_unless_asked(self, tracker):
        t = ticket(PIKCHR)
        assert drawn(t.render_json_topo()) == drawn(t.neighborhood(3).drawn().json())
        assert drawn(t.render_json_topo(zoom="1")) == drawn(t.neighborhood(1).drawn().json())

    def test_a_topo_urn_carries_its_zoom_to_the_view(self, tracker):
        from libtkt.urn import Urn

        assert drawn(~Urn.parse("urn:tkt:ticket:%s;view=topo;format=json;zoom=1" % PIKCHR)) == drawn(
            ticket(PIKCHR).neighborhood(1).drawn().json()
        )

    def test_the_topo_view_is_the_graph_page_json(self, tracker):
        g = ticket(PIKCHR).render_json_topo(zoom="1")
        center = "urn:tkt:ticket:%s" % ticket(PIKCHR).id
        assert g["root"] == center
        assert [n["type"] for n in g["nodes"] if n["id"] == center] == ["center"]
        ids = {n["id"] for n in g["nodes"]}
        assert all(e["source"] in ids and e["target"] in ids and e["relation"] for e in g["edges"])
        assert {n["type"] for n in g["nodes"] if n["id"] != center} <= {
            "parent",
            "child",
            "blocker",
            "sibling",
            "related",
        }


class TestSubtraction:
    def test_zoom_two_less_zoom_one_is_its_siblings(self, tracker):
        t = ticket(PIKCHR)
        left = t.neighborhood(2) - t.neighborhood(1)
        assert [str(u) for u in left.all()] == [urn(STATE), urn(ROLLBACK), urn(PARTITIONS)]
        assert edges(left) == [(urn(STATE), "sibling"), (urn(ROLLBACK), "sibling"), (urn(PARTITIONS), "sibling")]
        assert t.sibling_graph == left

    def test_the_center_is_kept(self, tracker):
        t = ticket(PIKCHR)
        left = t.neighborhood(2) - t.neighborhood(2)
        assert (left["center"], list(left["nodes"]), left["edges"], left.all()) == (urn(PIKCHR), [urn(PIKCHR)], [], [])

    def test_a_difference_is_a_graph_as_json(self, tracker):
        from libtkt.objects import Graph

        left = ticket(PIKCHR).neighborhood(3) - ticket(PIKCHR).neighborhood(2)
        assert isinstance(left, Graph)
        assert json.loads(json.dumps(left))["center"] == urn(PIKCHR)
        assert {e["relation"] for e in left["edges"]} == {"related"}

    def test_a_node_the_smaller_graph_has_goes_with_all_its_edges(self, tracker):
        left = ticket(PIKCHR).neighborhood(3) - ticket(PIKCHR).neighborhood(1)
        assert urn(GUIDE) not in left["nodes"] and all(e["to"] != urn(GUIDE) for e in left["edges"])

    def test_only_a_graph_is_subtracted(self, tracker):
        with pytest.raises(TypeError):
            ticket(PIKCHR).neighborhood(1) - {}


class Node:
    """A graph's node, its kind and its key."""

    def __init__(self, kind, key):
        self.kind, self.key, self.typed = kind, key, self

    def __repr__(self):
        return self.key


def graph(keys, kinds=None):
    from libtkt.objects import Graph

    g = Graph.__new__(Graph)
    dict.__init__(g, center="c", nodes={}, edges=[{"from": "c", "to": k, "relation": "sibling"} for k in keys])
    g.urns = dict({k: Node((kinds or {}).get(k, "ticket"), k) for k in keys}, c=Node("ticket", "c"))
    return g


class TestGroups:
    def groups(self, g):
        from libtkt.urn import Urn

        return [[n.key for n in grp] for grp in Urn.parse("urn:tkt:ticket:c").typed.merge_groups(g)]

    def test_batched_three_at_a_time_in_key_order(self):
        assert self.groups(graph("fedba")) == [["a", "b", "d"], ["e", "f"]]

    def test_a_group_of_one_is_left_alone(self):
        assert self.groups(graph("abde")) == [["a", "b", "d"]]

    def test_the_center_is_never_merged(self):
        assert self.groups(graph("ab")) == [["a", "b"]]

    def test_another_kind_is_never_merged_in(self):
        assert self.groups(graph("awb", kinds={"w": "wiki"})) == [["a", "b"]]


class TestTicketMerge:
    def test_it_answers_with_the_center(self, tracker):
        assert str(compact(PARTITIONS)) == urn(PARTITIONS)

    def test_only_its_siblings_are_merged(self, tracker):
        before = tracker.ticket(PARTITIONS)
        compact(PARTITIONS)
        assert tracker.ticket(PARTITIONS) == before
        assert [tracker.ticket(k)["status"] for k in (GUIDE, MERMAID, KETTLE)] == ["WIP", "Open", "Open"]

    def test_the_newest_of_a_group_is_kept_and_the_rest_closed_as_obe(self, tracker):
        compact(PARTITIONS)
        assert {k: tracker.ticket(k)["status"] for k in (PIKCHR, ROLLBACK, STATE)} == {
            PIKCHR: "Closed",
            ROLLBACK: "Closed",
            STATE: "Review",
        }
        assert tracker.ticket(PIKCHR)["resolution"] == tracker.ticket(ROLLBACK)["resolution"] == "OBE"
        assert tracker.closed == {
            PIKCHR: "OBE: Compacted neighborhood into %s" % urn(STATE),
            ROLLBACK: "OBE: Compacted neighborhood into %s" % urn(STATE),
        }

    def test_the_kept_one_is_the_newest_whichever_sibling_asks(self, tracker):
        compact(PIKCHR)
        assert {k: tracker.ticket(k)["status"] for k in (STATE, ROLLBACK, PARTITIONS, PIKCHR)} == {
            STATE: "Closed",
            ROLLBACK: "Closed",
            PARTITIONS: "Open",
            PIKCHR: "WIP",
        }

    def test_bodies_are_joined_oldest_first(self, tracker):
        compact(PARTITIONS)
        assert tracker.ticket(STATE)["description"] == (
            "# Pikchr\n\nA box and an arrow.\n\n# Rollback\n\nDragged under partitions.\n\n# States\n\nThe kettle switches itself off."
        )

    def test_tags_are_joined(self, tracker):
        compact(PARTITIONS)
        assert tracker.ticket(STATE)["tags"] == "demo example rollback"

    def test_fields_are_dict_updated_so_the_newest_wins_and_fills_its_blanks(self, tracker):
        compact(PARTITIONS)
        got = tracker.ticket(STATE)
        assert (got["type"], got["status"], got["severity"]) == ("Documentation", "Review", "Minor")
        assert (got["subsystem"], got["priority"]) == ("ux", "High")

    def test_references_to_the_old_ones_name_the_kept_one(self, tracker):
        compact(PARTITIONS)
        assert tracker.ticket(MERMAID)["parent"] == STATE
        assert tracker.ticket(MERMAID)["description"] == "# Mindmap\n\nDrawn in the style of %s." % STATE
        assert tracker.ticket(GUIDE)["description"] == (
            "# Field guide\n\nWaiting on urn:tkt:ticket:%s for the diagram style, then the states in %s."
            % (STATE, STATE)
        )

    def test_blockers_are_repointed_once_and_the_kept_one_never_blocks_itself(self, tracker):
        compact(PARTITIONS)
        assert tracker.ticket(KETTLE)["blockers"] == STATE
        assert tracker.ticket(STATE)["blockers"] == ""

    def test_the_merge_keeps_the_topology(self, tracker):
        compact(PARTITIONS)
        open_children = [
            r["tkt_uuid"][:10] for r in tracker.table() if r["parent"] == GUIDE and r["status"] != "Closed"
        ]
        assert open_children == [STATE, PARTITIONS]
        assert tracker.ticket(PIKCHR)["parent"] == tracker.ticket(ROLLBACK)["parent"] == GUIDE

    def test_the_same_tracker_compacts_the_same_way(self, tracker, monkeypatch):
        import libtkt

        compact(PARTITIONS)
        first = (tracker.table(), tracker.writes())
        again = Tracker(copy.deepcopy(SEED))
        monkeypatch.setattr(libtkt, "tkt", again)
        compact(PARTITIONS)
        assert (again.table(), again.writes()) == first

    def test_the_seeds_order_does_not_change_the_outcome(self, tracker, monkeypatch):
        import libtkt

        compact(PARTITIONS)
        shuffled = Tracker(copy.deepcopy(SEED[::-1]))
        monkeypatch.setattr(libtkt, "tkt", shuffled)
        compact(PARTITIONS)
        strip = lambda rows: [
            {k: v for k, v in r.items() if k not in ("tkt_id", "tkt_ctime", "tkt_mtime")} for r in rows
        ]
        assert strip(shuffled.table()) == strip(tracker.table())

    def test_a_tie_in_time_goes_to_the_later_urn(self, tracker):
        tracker.db.execute("update ticket set tkt_mtime=1")
        compact(PARTITIONS)
        assert tracker.ticket(ROLLBACK)["status"] == "Open"
        assert tracker.ticket(PIKCHR)["status"] == tracker.ticket(STATE)["status"] == "Closed"

    def test_related_tickets_and_children_are_never_merged(self, tracker):
        compact(GUIDE)
        compact(KETTLE)
        compact(MERMAID)
        assert tracker.writes() == []

    def test_a_kept_ones_parent_that_was_merged_away_becomes_that_ones_parent(self, tracker):
        tracker.db.execute("update ticket set parent=? where tkt_uuid like ?", [PIKCHR, STATE + "%"])
        ticket(STATE).repoint(ticket(PIKCHR))
        assert tracker.ticket(STATE)["parent"] == GUIDE


class TestObjectsMerge:
    def test_a_filter_is_merged_into_its_newest(self, tracker):
        from libtkt.urn import Ticket

        kept = Ticket.objects.merge(Ticket.objects.filter(id__in=[KETTLE, MERMAID]))
        assert str(kept) == urn(KETTLE)
        assert tracker.closed == {MERMAID: "OBE: Compacted neighborhood into %s" % urn(KETTLE)}
        assert tracker.ticket(KETTLE)["tags"] == "demo split"

    def test_any_urns_of_its_kind_merge_whatever_their_place(self, tracker):
        from libtkt.urn import Ticket

        kept = Ticket.objects.merge([ticket(GUIDE), ticket(MERMAID), ticket(PARTITIONS)])
        assert str(kept) == urn(PARTITIONS)
        assert [tracker.ticket(k)["status"] for k in (GUIDE, MERMAID, PARTITIONS)] == ["Closed", "Closed", "Open"]

    def test_a_graphs_nodes_merge_and_its_center_does_not(self, tracker):
        from libtkt.urn import Ticket

        assert str(Ticket.objects.merge(ticket(PARTITIONS).sibling_graph)) == urn(STATE)
        assert tracker.ticket(PARTITIONS)["status"] == "Open"

    def test_the_same_one_named_twice_is_one(self, tracker):
        from libtkt.urn import Ticket

        assert str(Ticket.objects.merge([ticket(KETTLE), ticket(KETTLE)])) == urn(KETTLE)
        assert tracker.writes() == []

    def test_none_or_one_writes_nothing(self, tracker):
        from libtkt.urn import Ticket

        assert Ticket.objects.merge([]) is None
        assert Ticket.objects.merge(Ticket.objects.filter(id__in=[KETTLE])).id == KETTLE
        assert tracker.writes() == []

    def test_another_kind_is_refused_before_anything_is_written(self, tracker):
        from libtkt.urn import Ticket, Urn

        with pytest.raises(TypeError):
            Ticket.objects.merge([ticket(KETTLE), Urn.parse("urn:tkt:wiki:Guide"), ticket(MERMAID)])
        assert tracker.writes() == []


@pytest.fixture
def wiki(harness, monkeypatch):  # noqa: F811
    """Wiki pages as tkt answers them: each page's body and parent, and every wiki call made."""
    import libtkt
    from libtkt.urn import Urn

    Page = type(Urn.parse("urn:tkt:wiki:x").typed)
    wiki_lib = __import__(Page.__module__, fromlist=["tkt"])
    bodies = {
        "Guide": "# Guide\n\nSee urn:tkt:wiki:Guide/Pikchr and [the states](/wiki?name=Guide/Pikchr/States), not Guide/Pikchrs.",
        "Guide/Pikchr": "# Pikchr",
        "Guide/Pikchr/States": "# States",
        "Guide/State": "# State",
    }
    parents = {"Guide/Pikchr": "Guide", "Guide/Pikchr/States": "Guide/Pikchr", "Guide/State": "Guide"}
    calls = []

    def tkt(*args, stdin=None):
        calls.append((args, stdin))
        if args[:2] == ("wiki", "show"):
            return bodies[args[2]]
        if args[:2] == ("wiki", "put"):
            bodies[args[2]] = stdin
        return ""

    monkeypatch.setattr(wiki_lib, "tkt", tkt)
    monkeypatch.setattr(libtkt, "tkt", tkt)
    monkeypatch.setattr(
        Page,
        "all",
        classmethod(lambda cls: [{"page": p, "mtime": "2026-01-0%d" % n} for n, p in enumerate(sorted(bodies), 1)]),
    )
    monkeypatch.setattr(Page, "metas", classmethod(lambda cls: {p: {"parent": u} for p, u in parents.items()}))
    return Page, bodies, calls


class TestWiki:
    def test_updated_is_the_pages_mtime(self, wiki):
        Page, _, _ = wiki
        assert Page("wiki", "Guide/State").updated() == "2026-01-04"

    def test_repoint_links_the_old_ones_children_under_the_kept_one(self, wiki):
        Page, _, calls = wiki
        Page("wiki", "Guide/State").repoint(Page("wiki", "Guide/Pikchr"))
        assert (("wiki", "link", "Guide/State", "Guide/Pikchr/States"), None) in calls

    def test_repoint_rewrites_urns_and_links_to_the_old_one_and_no_longer_name(self, wiki):
        Page, bodies, _ = wiki
        Page("wiki", "Guide/State").repoint(Page("wiki", "Guide/Pikchr"))
        assert (
            bodies["Guide"]
            == "# Guide\n\nSee urn:tkt:wiki:Guide/State and [the states](/wiki?name=Guide/Pikchr/States), not Guide/Pikchrs."
        )

    def test_repoint_leaves_the_old_and_the_kept_ones_own_bodies(self, wiki):
        Page, _, calls = wiki
        Page("wiki", "Guide/State").repoint(Page("wiki", "Guide/Pikchr"))
        assert not [a for a, _ in calls if a[:2] == ("wiki", "put") and a[2] in ("Guide/Pikchr", "Guide/State")]

    def test_retire_notes_the_kept_one_then_archives(self, wiki, monkeypatch):
        Page, _, _ = wiki
        noted = []
        monkeypatch.setattr(Page, "annotate", lambda self, text, by="", mcp="": noted.append((self.page, text)) or "")
        monkeypatch.setattr(Page, "archive", lambda self: noted.append((self.page, "archived")))
        Page("wiki", "Guide/Pikchr").retire(Page("wiki", "Guide/State"))
        assert noted == [
            ("Guide/Pikchr", "OBE: Compacted neighborhood into urn:tkt:wiki:Guide/State"),
            ("Guide/Pikchr", "archived"),
        ]


class TestRunner:
    def test_a_compact_runs_no_tool_and_its_result_names_the_center(self, harness, monkeypatch, tmp_path):  # noqa: F811
        import importlib.util

        import libtkt
        from libtkt import event
        from libtkt.hub import runner
        from libtkt.objects import Topology
        from libtkt.urn import Urn

        monkeypatch.setattr(event, "emit", lambda *args, **ctx: None)
        monkeypatch.setattr(
            libtkt,
            "tkt",
            lambda *args, stdin=None: (
                json.dumps([{"tkt_uuid": GUIDE + "0" * 30, "value": ""}]) if args[0] == "sql" else ""
            ),
        )
        monkeypatch.setattr(Urn, "make_value", lambda self: pytest.fail("a compact makes no value"))
        ran = []
        monkeypatch.setattr(
            Topology, "acted_compact_neighborhood", lambda self: ran.append(str(self)) or Urn("ticket", GUIDE)
        )
        text = "urn:tkt:ticket:%s;tool=self:compact_neighborhood" % GUIDE
        led, u = runner.begin(text, root=str(tmp_path))
        assert runner.work(led, u) == 0
        assert ran == [text]
        root = Path(__file__).resolve().parent.parent
        spec = importlib.util.spec_from_file_location("jobs_util", root / "plugins" / "jobs" / "util.py")
        util = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(util)
        result = util.job_info(led.dir, led.id)["result"]
        assert (result["made"], result["href"], result["value"]) == (urn(GUIDE), "/tktview/%s" % GUIDE, urn(GUIDE))

    def test_the_action_is_offered_on_a_whole_ticket_or_page_and_not_a_section(self, harness):  # noqa: F811
        from libtkt.urn import Urn, fits

        actions = json.loads((Path(__file__).resolve().parent.parent / "plugins" / "hub" / "tkt.json").read_text())[
            "urn_actions"
        ]
        found = next(a for a in actions if a["name"] == "compact-neighborhood")
        assert found["steps"] == [{"name": "compact_neighborhood", "urn": "{urn};tool=self:compact_neighborhood"}]
        assert fits([found["urn"]], Urn.parse(urn(GUIDE))) and fits([found["urn"]], Urn.parse("urn:tkt:wiki:Guide"))
        assert not fits([found["urn"]], Urn.parse("urn:tkt:ticket:%s:description:/plan" % GUIDE))
