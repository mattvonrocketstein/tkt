"""Intent: an OpenWiki page is a tracker resource, urn:tkt:openwiki:<page>, owned by the openwiki plugin: its kind's
class reads the page and the export's metadata, and its urn and its page's address read into each other.
Targets: libtkt.openwiki Page, libtkt.urn route_table and unroute, plugins/openwiki/tkt.json kinds and urn_actions."""

import json
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "plugins" / "openwiki" / "tkt.json").read_text())
NODE = {"id": "ai-usage/index", "title": "AI Usage", "type": "Section", "description": "where AI runs"}


@pytest.fixture
def wiki(harness, tmp_path, monkeypatch):  # noqa: F811
    """A tracker in tmp_path whose openwiki workspace holds one page and the export's node for it."""
    work = tmp_path / ".tkt" / "openwiki"
    (work / "wiki" / "ai-usage").mkdir(parents=True)
    (work / "wiki" / "ai-usage" / "index.md").write_text("# Files\n")
    (work / "visualizer").mkdir()
    (work / "visualizer" / "graph.json").write_text(json.dumps({"nodes": [NODE]}))
    monkeypatch.setenv("TKT_DB", str(tmp_path / ".tkt.fossil"))
    from libtkt import openwiki

    return openwiki


def test_its_kind_is_the_openwiki_plugins_page(wiki):
    from libtkt.urn import Urn

    u = Urn.parse("urn:tkt:openwiki:ai-usage/index")
    assert (type(u.typed), str(u), u.noun) == (wiki.Page, "urn:tkt:openwiki:ai-usage/index", "openwiki page")


def test_a_page_reads_its_file_and_the_exports_metadata(wiki):
    page = wiki.Page("openwiki", "ai-usage/index")
    assert page.exists() and page.resolve() == "# Files\n"
    assert page.to_json() == {
        "urn": "urn:tkt:openwiki:ai-usage/index",
        "kind": "openwiki",
        "id": "ai-usage/index",
        "view": "",
        "title": "AI Usage",
        "type": "Section",
        "description": "where AI runs",
    }


@pytest.mark.parametrize("id", ["ai-usage/missing", "../wiki/ai-usage/index", "/etc/passwd", "ai-usage//index"])
def test_a_page_the_wiki_has_not_got_is_not_there(wiki, id):
    page = wiki.Page("openwiki", id)
    assert not page.exists() and page.title == ""
    with pytest.raises(ValueError, match="openwiki: no page"):
        page.resolve()


@pytest.mark.parametrize(
    "id, href",
    [
        ("ai-usage/index", "/ext/tkt/plugin/openwiki/page/ai-usage/index"),
        ("dev workflows/a b", "/ext/tkt/plugin/openwiki/page/dev%20workflows/a%20b"),
    ],
)
def test_a_pages_address_reads_back_into_its_urn(wiki, id, href):
    from libtkt.urn import unroute

    page = wiki.Page("openwiki", id)
    assert page.href == href
    assert unroute(href, {}, {"openwiki": {"routes": wiki.Page.routes}}) == page


def test_the_route_table_gives_the_kind_its_page_and_list(wiki):
    from libtkt.urn import route_table

    assert route_table({"openwiki": CONFIG})["openwiki"] == {
        "routes": {"": "/ext/tkt/plugin/openwiki/page/{path}"},
        "list": "/ext/tkt/plugin/openwiki",
        "noun": "openwiki page",
    }


def test_the_plugin_owns_the_kind_with_its_own_icon():
    assert CONFIG["kinds"] == {"openwiki": {"icon": "hexagon-letter-o", "icon_plugin": "openwiki"}}
    assert (ROOT / "plugins" / "openwiki" / "web" / "icons" / "hexagon-letter-o.svg").is_file()


@pytest.mark.parametrize(
    "urn, fit",
    [
        ("urn:tkt:openwiki:ai-usage/index", True),
        ("urn:tkt:openwiki:index", True),
        ("urn:tkt:wiki:ai-usage/index", False),
        ("urn:tkt:openwiki:ai-usage/index;view=irc", False),
    ],
)
@pytest.mark.parametrize("name", ["search", "update"])
def test_its_actions_fit_every_openwiki_page_alone(urn, fit, name):
    from libtkt.urn import fits

    (action,) = [a for a in CONFIG["urn_actions"] if a["name"] == name]
    assert action["ui"] == {"extends": "openwiki." + name} and fits(action["urn"], urn) is fit


def test_page_update_is_labelled_as_its_tooltip_says():
    (update,) = [a for a in CONFIG["urn_actions"] if a["name"] == "update"]
    assert (update["label"], update["icon"], "hint" in update) == ("Page: Update", "player-play", False)


def test_page_update_is_kept_off_the_submenu():
    (update,) = [a for a in CONFIG["urn_actions"] if a["name"] == "update"]
    assert "submenu" not in update.get("tags", [])
