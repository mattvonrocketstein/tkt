"""Targets: plugins/ui/search.py, the search page's json: the shape /search?format=json answers with, read from
fossil's search page, its ticket hits filled with their chip fields and its forum hits with their authors."""

import importlib.util
import json
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401
from test_views import views  # noqa: F401

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parent.parent

# fossil's search page as it writes it: a menu of its own lis, then the one ordered list of ranked hits
PAGE = """<html><body><ul class="mainmenu"><li><a href="/timeline">Timeline</a></li></ul>
<div class="content"><ol>
<li><p><a href='/tktview/1754a23e9601647ca0a0'>Ticket: DEMO: mermaid mindmap (2026-12-01 00:32:57)</a>
<br><span class='snippet'>DEMO: <mark>mermaid</mark> mindmap </span></li>
<li><p><a href='/wiki?name=templates/Mapping'>Wiki: templates/Mapping</a>
<br><span class='snippet'> ... a rough <mark>mermaid</mark> sketch ...  <small>(2026-12-01)</small>
</span></li>
<li><p><a href='/w/System/docs'>Wiki: System/docs</a>
<br><span class='snippet'>about <mark>mermaid</mark> <small>(2026-11-30)</small></span></li>
<li><p><a href='/forumpost/b6420cf7f58f88aa675984cd601f5657446c0236'>Forum Reply: Demo thread</a>
<br><span class='snippet'>From matt: on <mark>mermaid</mark> <small>(2026-11-22)</small></span></li>
</ol></div></body></html>"""

TICKET = {
    "id": "1754a23e96",
    "title": "DEMO: mermaid mindmap",
    "status": "Open",
    "severity": "Important",
    "priority": "Medium",
    "type": "Feature_Request",
    "tags": "demo",
}
COMMIT = {"id": "abc123", "subject": "draw it in mermaid"}


@pytest.fixture
def search(views, monkeypatch):  # noqa: F811
    """The plugin's search module over a faked site: fossil's page above, the git plugin's search, and tkt sql."""
    spec = importlib.util.spec_from_file_location("ui_search", ROOT / "plugins" / "ui" / "search.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fetched = []

    def fetch(path):
        fetched.append(path)
        if path.startswith("/search?"):
            return 200, "text/html", PAGE.encode()
        if path.startswith("/ext/tkt/plugin/git/search.json"):
            return 200, "application/json", json.dumps([COMMIT]).encode()
        return 404, "text/html", b""

    def sql(*args, stdin=None):
        q = args[-1]
        if "from ticket" in q:
            return json.dumps([TICKET])
        if "from event" in q:
            return json.dumps([{"id": "b6420cf7f58f88aa675984cd601f5657446c0236", "author": "matt", "reply": 1}])
        return "[]"

    monkeypatch.setattr(mod.views, "fetched", fetch)
    monkeypatch.setattr(mod, "tkt", sql)
    mod.fetched = fetched
    return mod


def test_the_search_json_is_the_pages_hits_in_rank_with_their_chip_data(search):
    assert search.results({"s": "mermaid", "format": "json"}) == {
        "query": "mermaid",
        "hits": [
            {
                "kind": "ticket",
                "title": "DEMO: mermaid mindmap",
                "href": "/tktview/1754a23e9601647ca0a0",
                "date": "2026-12-01 00:32:57",
                "snippet": "DEMO: <mark>mermaid</mark> mindmap",
                "id": "1754a23e9601647ca0a0",
                "ticket": TICKET,
                "rank": 0,
            },
            {
                "kind": "wiki",
                "title": "templates/Mapping",
                "href": "/wiki?name=templates/Mapping",
                "date": "2026-12-01",
                "snippet": "... a rough <mark>mermaid</mark> sketch ...",
                "name": "templates/Mapping",
                "rank": 1,
            },
            {
                "kind": "wiki",
                "title": "System/docs",
                "href": "/w/System/docs",
                "date": "2026-11-30",
                "snippet": "about <mark>mermaid</mark>",
                "name": "System/docs",
                "rank": 2,
            },
            {
                "kind": "forum",
                "title": "Demo thread",
                "href": "/forumpost/b6420cf7f58f88aa675984cd601f5657446c0236",
                "date": "2026-11-22",
                "snippet": "From matt: on <mark>mermaid</mark>",
                "id": "b6420cf7f58f88aa675984cd601f5657446c0236",
                "reply": True,
                "author": "matt",
                "rank": 3,
            },
        ],
        "commits": [COMMIT],
    }


def test_the_search_json_asks_fossil_the_same_query_without_its_format(search):
    search.results({"s": "mermaid", "y": "w", "format": "json"})
    assert search.fetched[0] == "/search?s=mermaid&y=w"


def test_a_search_with_no_text_finds_no_commits(search):
    assert search.results({"s": ""})["commits"] == []
