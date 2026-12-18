# a kind's urns as a collection: objects, filter, parent, children and siblings, for tickets, wiki pages and srcs
import json
import os
import subprocess

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit

A, B, C, D, E = "a1a1a1a1a1", "b2b2b2b2b2", "c3c3c3c3c3", "d4d4d4d4d4", "e5e5e5e5e5"
TICKETS = [
    {"id": A, "parent": None},
    {"id": B, "parent": A},
    {"id": C, "parent": "a1a1"},
    {"id": D, "parent": ""},
    {"id": E, "parent": "ffff"},
]


@pytest.fixture
def tickets(monkeypatch):
    """Tickets the tracker answers with, and the sql asked of it."""
    import libtkt

    asked = []
    monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: asked.append(args) or json.dumps(TICKETS))
    from libtkt.urn import Ticket

    return Ticket, asked


class TestManager:
    def test_all_gives_every_one_of_the_kind_in_its_order(self, tickets):
        Ticket, _ = tickets
        assert [t.id for t in Ticket.objects.all()] == [A, B, C, D, E]
        assert all(type(t) is Ticket for t in Ticket.objects.all())

    def test_a_query_is_read_when_iterated_not_when_made(self, tickets):
        Ticket, asked = tickets
        query = Ticket.objects.filter(parent=A)
        assert asked == []
        list(query), list(query)
        assert len(asked) == 2

    def test_filter_by_a_method_compares_a_urn_by_its_id(self, tickets):
        Ticket, _ = tickets
        assert [t.id for t in Ticket.objects.filter(parent=A)] == [B, C]
        assert [t.id for t in Ticket.objects.filter(parent=Ticket("ticket", A))] == [B, C]
        assert [t.id for t in Ticket.objects.filter(parent=None)] == [A, D, E]

    @pytest.mark.parametrize(
        "lookup, found",
        [({"id__in": [A, D]}, [A, D]), ({"id__startswith": "c3"}, [C]), ({"id__ne": A}, [B, C, D, E])],
    )
    def test_lookups(self, tickets, lookup, found):
        Ticket, _ = tickets
        assert [t.id for t in Ticket.objects.filter(**lookup)] == found

    def test_exclude_and_chained_filters(self, tickets):
        Ticket, _ = tickets
        assert [t.id for t in Ticket.objects.exclude(parent=None)] == [B, C]
        assert [t.id for t in Ticket.objects.filter(parent=None).exclude(id=D)] == [A, E]
        assert [t.id for t in Ticket.objects.filter(lambda t: t.id > "c")] == [C, D, E]

    def test_get_gives_exactly_one(self, tickets):
        Ticket, _ = tickets
        assert Ticket.objects.get(id=B).id == B
        with pytest.raises(LookupError):
            Ticket.objects.get(parent=A)
        with pytest.raises(LookupError):
            Ticket.objects.get(id="nope")

    def test_first_count_exists(self, tickets):
        Ticket, _ = tickets
        assert Ticket.objects.first().id == A and Ticket.objects.count() == 5
        assert Ticket.objects.filter(id="nope").exists() is False and Ticket.objects.filter(id="nope").first() is None

    def test_an_unknown_lookup_is_refused(self, tickets):
        Ticket, _ = tickets
        with pytest.raises(ValueError, match="no lookup"):
            Ticket.objects.filter(id__near=A)

    def test_a_class_that_holds_no_kind_has_no_objects(self):
        from libtkt.urn import Urn

        with pytest.raises(TypeError):
            Urn.objects

    def test_a_kind_with_no_listing_says_so(self):
        from libtkt.urn import Src

        with pytest.raises(NotImplementedError):
            list(Src.objects.all())


class TestRandom:
    def test_a_random_order_gives_every_one_once(self, tickets):
        Ticket, _ = tickets
        assert sorted(t.id for t in Ticket.objects.order_by("?")) == [A, B, C, D, E]

    def test_a_random_one_is_asked_of_the_tracker(self, tickets):
        Ticket, asked = tickets
        list(Ticket.objects.order_by("?")[:1])
        assert "order by random()" in asked[-1][-1] and asked[-1][-1].endswith("limit 1 offset 0")

    def test_random_gives_one_or_none(self, tickets):
        Ticket, _ = tickets
        assert Ticket.objects.random().id in {A, B, C, D, E}
        assert Ticket.objects.filter(id="nope").random() is None

    def test_random_stays_inside_a_filter(self, tickets):
        Ticket, _ = tickets
        assert {Ticket.objects.filter(parent=A).random().id for _ in range(10)} <= {B, C}

    def test_a_random_wiki_page(self, harness, monkeypatch):  # noqa: F811
        import libtkt
        from libtkt import wiki

        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: json.dumps([dict(p, id=p["page"]) for p in PAGES]))
        assert wiki.Page.objects.random().page in {p["page"] for p in PAGES}


class TestTicketLineage:
    def test_parent_by_a_prefix_of_its_id(self, tickets):
        Ticket, _ = tickets
        assert Ticket("ticket", C).parent() == Ticket("ticket", A)
        assert Ticket("ticket", A).parent() is None

    def test_a_parent_no_ticket_matches_is_none(self, tickets):
        Ticket, _ = tickets
        assert Ticket("ticket", E).parent() is None

    def test_children(self, tickets):
        Ticket, _ = tickets
        assert [t.id for t in Ticket("ticket", A).children()] == [B, C]
        assert list(Ticket("ticket", B).children()) == []

    def test_siblings_share_a_parent_and_leave_it_out(self, tickets):
        Ticket, _ = tickets
        assert [t.id for t in Ticket("ticket", B).siblings()] == [C]
        assert [t.id for t in Ticket("ticket", D).siblings()] == [A, E]

    def test_a_short_or_plain_urn_finds_its_ticket(self, tickets):
        from libtkt.urn import Urn

        Ticket, _ = tickets
        assert [t.id for t in Urn("ticket", "b2b2").siblings()] == [C]
        assert Urn.parse("urn:tkt:ticket:c3c3c3").parent().id == A

    def test_urns_from_a_query_take_no_further_reads(self, tickets):
        Ticket, asked = tickets
        found = Ticket.objects.all()
        for t in found:
            t.parent(), list(t.siblings()), list(t.children())
        assert len(asked) == 1


class TestUrnOf:
    def test_urn_is_the_plain_urn_with_a_view_and_params(self, tickets):
        from libtkt.urn import Urn

        Ticket, _ = tickets
        t = Ticket.objects.get(id=A)
        assert str(t.urn()) == "urn:tkt:ticket:%s" % A and type(t.urn()) is Urn
        assert str(t.urn("history", bot="diagrammer")) == "urn:tkt:ticket:%s;view=history;bot=diagrammer" % A


PAGES = [{"page": p} for p in ("Home", "Home/a", "Home/b", "Home/c", "Other", "Orphan")]
META = [
    {"page": "Home", "parent": None, "children": '["Home/c", "Home/a"]'},
    {"page": "Home/a", "parent": "Home", "children": None},
    {"page": "Home/b", "parent": "Home", "children": None},
    {"page": "Home/c", "parent": "Home", "children": None},
    {"page": "Orphan", "parent": "Gone", "children": None},
]


@pytest.fixture
def pages(harness, monkeypatch):  # noqa: F811
    from libtkt import wiki

    monkeypatch.setattr(wiki, "tkt", lambda *args: json.dumps(META if "fx_wiki_metadata" in args[-1] else PAGES))
    return wiki.Page


class TestWikiLineage:
    def test_all_pages(self, pages):
        assert [p.page for p in pages.objects.all()] == [p["page"] for p in PAGES]

    def test_children_in_the_order_the_parent_lists_then_by_name(self, pages):
        assert [p.page for p in pages("wiki", "Home").children()] == ["Home/c", "Home/a", "Home/b"]

    def test_siblings(self, pages):
        assert [p.page for p in pages("wiki", "Home/a").siblings()] == ["Home/c", "Home/b"]
        assert [p.page for p in pages("wiki", "Other").siblings()] == ["Home", "Orphan"]

    def test_parent_and_a_parent_no_longer_there(self, pages):
        assert pages("wiki", "Home/b").parent() == pages("wiki", "Home")
        assert pages("wiki", "Orphan").parent() is None


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A git repo with a folder of files, one of them untracked, as the src providers' repo and disk."""
    from libtkt.kinds import src as urn

    for name in ("a.md", "docs/one.md", "docs/two.md", "docs/deep/x.md", "loose.md"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(name)
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(git[:3] + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "a.md", "docs"], check=True)
    subprocess.run(git + ["commit", "-qm", "x"], check=True)
    (tmp_path / "docs" / "three.md").write_text("new")
    monkeypatch.setattr(urn, "repo", lambda: str(tmp_path))
    monkeypatch.setattr(urn, "fs_root", lambda: str(tmp_path))
    return urn.Src


class TestSrcRandom:
    TRACKED = {"a.md", "docs/one.md", "docs/two.md", "docs/deep/x.md"}

    def test_a_random_file_is_one_git_tracks(self, checkout):
        Src = checkout
        picked = {Src.objects.random() for _ in range(20)}
        assert {(s.provider, s.meta) for s in picked} == {("git", "")} and {s.path for s in picked} <= self.TRACKED

    def test_a_tracked_file_gone_from_disk_is_not_picked(self, checkout):
        from libtkt.kinds import src as urn

        Src = checkout
        for name in self.TRACKED - {"a.md"}:
            os.remove(os.path.join(urn.repo(), name))
        assert {Src.objects.random().path for _ in range(10)} == {"a.md"}


class TestSrcLineage:
    def paths(self, query):
        return [s.path for s in query]

    def test_siblings_are_the_folders_other_entries(self, checkout):
        Src = checkout
        assert self.paths(Src.of("git", "", "docs/one.md").siblings()) == ["docs/deep", "docs/two.md"]
        assert self.paths(Src.of("fs", "", "docs/one.md").siblings()) == ["docs/deep", "docs/three.md", "docs/two.md"]

    def test_siblings_at_a_ref(self, checkout):
        Src = checkout
        assert self.paths(Src.of("git", "@HEAD", "docs/two.md").siblings()) == ["docs/deep", "docs/one.md"]

    def test_siblings_at_the_top(self, checkout):
        Src = checkout
        assert self.paths(Src.of("git", "", "a.md").siblings()) == ["docs"]
        assert self.paths(Src.of("fs", "", "a.md").siblings()) == [".git", "docs", "loose.md"]

    def test_a_line_range_is_still_its_file(self, checkout):
        Src = checkout
        assert self.paths(Src.of("git", "", "docs/one.md#L2").siblings()) == ["docs/deep", "docs/two.md"]

    def test_parent_and_children(self, checkout):
        Src = checkout
        assert Src.of("git", "", "docs/deep/x.md").parent() == Src.of("git", "", "docs/deep")
        assert Src.of("git", "", "a.md").parent() is None
        assert self.paths(Src.of("git", "", "docs").children()) == ["docs/deep", "docs/one.md", "docs/two.md"]
        assert list(Src.of("git", "", "a.md").children()) == []

    def test_a_provider_with_no_listing_says_so(self, checkout):
        Src = checkout
        with pytest.raises(NotImplementedError):
            Src.of("github", "o/r", "x/y.md").siblings()

    def test_srcs_have_no_kind_wide_listing(self, checkout):
        with pytest.raises(NotImplementedError):
            list(checkout.objects.all())
