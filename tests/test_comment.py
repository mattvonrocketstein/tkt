"""Targets: plugins/ticket/__init__.py, the comment kind, urn:tkt:comment:<hash>; plugins/ticket/web.py, its /comment/<id>
route; and the kinds a plugin's config registers, as urn.kinds and the ui plugin's urn_routes read them."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_harness import harness  # noqa: F401
from test_views import views  # noqa: F401

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parent.parent
HASH = "3fcff5292a03cb2f0cbdd105841c22ec7849fd399581f0251fa8b652f0bd654b"
ROW = {
    "hash": HASH,
    "rid": 592,
    "ticket": "0ccc5cf960",
    "text": "Done.",
    "login": "bot:diagrammer",
    "mtime": "2026-12-01 06:25:58",
}


@pytest.fixture
def ticket(harness, monkeypatch):  # noqa: F811
    """The ticket plugin's library over a faked tkt sql, answering with the rows the test sets; each query is kept."""
    import libtkt
    from libtkt import ticket

    state = SimpleNamespace(rows=[dict(ROW)], asked=[])

    def sql(*args, stdin=None):
        state.asked.append(args[-1])
        return json.dumps(state.rows)

    monkeypatch.setattr(libtkt, "tkt", sql)
    ticket.state = state
    return ticket


class TestKind:
    def test_comment_is_registered_under_its_class(self, ticket):
        from libtkt import urn

        assert urn.KINDS.get("comment") is ticket.Comment
        assert type(urn.Urn("comment", HASH[:10]).typed) is ticket.Comment

    def test_a_plugins_kinds_are_kinds(self, monkeypatch):
        import libtkt
        from libtkt import urn

        monkeypatch.setattr(
            libtkt, "_config", {"plugins": {"ticket": {"kinds": {"ticket": {}, "comment": {"icon": "x"}}}}}
        )
        assert {"ticket", "comment"} <= urn.kinds()
        assert str(urn.Urn.parse("comment:" + HASH[:10])) == "urn:tkt:comment:" + HASH[:10]

    def test_its_page_is_the_ticket_plugins_comment_route(self, ticket):
        assert ticket.Comment("comment", "3fcff5292a").href == "/ext/tkt/plugin/ticket/comment/3fcff5292a"


class TestResolving:
    def test_a_comment_is_found_by_a_prefix_of_its_changes_hash(self, ticket):
        c = ticket.Comment("comment", "3FCFF5292A")
        assert c.row() == ROW
        assert "hash like '3fcff5292a%'" in ticket.state.asked[-1]
        assert (c.exists(), c.resolve()) == (True, "Done.")

    def test_its_parent_is_its_ticket(self, ticket):
        from libtkt.urn import Ticket

        up = ticket.Comment("comment", "3fcff5292a").parent()
        assert (type(up), up.id) == (Ticket, "0ccc5cf960")

    @pytest.mark.parametrize("bad", ["xyz", "3fc", "3fcf'--"])
    def test_an_id_that_is_no_hash_prefix_asks_nothing(self, ticket, bad):
        c = ticket.Comment("comment", bad)
        with pytest.raises(ValueError, match="not a comment"):
            c.row()
        assert c.exists() is False
        assert ticket.state.asked == []

    @pytest.mark.parametrize("found, says", [([], "no comments"), ([ROW, ROW], "2 comments")])
    def test_an_id_naming_no_single_comment_does_not_exist(self, ticket, found, says):
        ticket.state.rows = found
        c = ticket.Comment("comment", "3fcf")
        with pytest.raises(ValueError, match=says):
            c.row()
        assert c.exists() is False


class TestRoute:
    @pytest.fixture
    def web(self, ticket, views, monkeypatch):  # noqa: F811
        monkeypatch.syspath_prepend(str(ROOT / "plugins" / "ticket"))
        spec = importlib.util.spec_from_file_location("ticket_web_comment", ROOT / "plugins" / "ticket" / "web.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    @staticmethod
    def request(json_=False):
        return SimpleNamespace(args={"format": "json"} if json_ else {}, headers={})

    def test_a_comment_redirects_to_its_place_on_its_tickets_page(self, web):
        r = web.comment(self.request(), "3fcff5292a")
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/tktview/0ccc5cf960#comment-592")

    def test_as_json_it_is_the_comment_with_its_urn(self, web):
        r = web.comment(self.request(json_=True), "3fcff5292a")
        assert r.status_code == 200
        assert json.loads(r.body) == dict(ROW, urn="urn:tkt:comment:3fcff5292a")

    def test_a_comment_that_is_not_there_is_a_404(self, web, ticket):
        ticket.state.rows = []
        assert web.comment(self.request(), "ffff0000").status_code == 404
        assert web.comment(self.request(json_=True), "ffff0000").status_code == 404


def test_the_skin_routes_a_kind_a_plugin_registers(ticket):
    spec = importlib.util.spec_from_file_location("ui_main_comment", ROOT / "plugins" / "ui" / "main.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    routes = mod.urn_routes({"ticket": {"kinds": {"ticket": {}, "comment": {}}}})
    assert routes["comment"] == {"routes": {"": "/ext/tkt/plugin/ticket/comment/{id}"}, "list": ""}
