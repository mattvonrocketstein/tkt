# a kind's pages as a Resource: json on request at its own address, and the site's own page proxied in its place
import io
import json
import re
import runpy
import sys
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401
from test_objects import A, B, C, META, PAGES, TICKETS, checkout  # noqa: F401
from test_pages import page_python

PLUGINS = Path(__file__).resolve().parent.parent / "plugins"

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def views():
    """libtkt.views, with Microdot from wherever the pages get it; skipped where there is none."""
    found = page_python()
    if found is None:
        pytest.skip("no Microdot: neither installed nor fetched for the omnibus")
    if found:
        sys.path.insert(0, found["PYTHONPATH"])
    from libtkt import views

    return views


@pytest.fixture
def wiki(harness, views, monkeypatch):  # noqa: F811
    """A wiki Resource mounted on an app, the tracker answering with the pages of test_objects."""
    from libtkt import wiki
    from microdot.wsgi import Microdot

    def tkt(*args):
        if args[:3] == ("run", "wiki", "export"):
            return "# %s\n" % args[3]
        if args[-1].startswith("select meta from fx_wiki_metadata"):
            row = next((m for m in META if "'%s'" % m["page"] in args[-1]), None)
            return json.dumps([{"meta": json.dumps({"parent": row["parent"]})}] if row else [])
        if "fx_wiki_metadata" in args[-1]:
            return json.dumps(META)
        if "as mark" in args[-1]:
            return json.dumps([{"mark": "+"}] if "'Gone'" not in args[-1] else [])
        return json.dumps(PAGES)

    monkeypatch.setattr(wiki, "tkt", tkt)
    monkeypatch.setenv("SCRIPT_NAME", "/ext/tkt/plugin/wiki")

    class Pages(views.Resource, wiki.Page):
        @classmethod
        def index(cls, request):
            return "<p>pages</p>"

        def detail(self, request):
            return self.proxy("/wiki?name=%s" % self.page, {"/wiki?name=": self.own()})

    app = Microdot()
    Pages.mount(app)
    return Pages, app


def ask(app, path, query="", accept="text/html"):
    """The app's status, content type and body for one request for path."""
    env = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "SERVER_NAME": "x",
        "SERVER_PORT": "80",
        "HTTP_ACCEPT": accept,
        "wsgi.input": io.BytesIO(),
        "wsgi.url_scheme": "http",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "REMOTE_ADDR": "127.0.0.1",
    }
    said = {}
    body = b"".join(app(env, lambda status, headers: said.update(status=status, headers=dict(headers))))
    return int(said["status"].split()[0]), said["headers"].get("Content-Type", ""), body.decode()


class TestJson:
    def test_a_detail_as_json_has_its_urn_body_and_lineage(self, wiki):
        _, app = wiki
        status, kind, body = ask(app, "/Home/a", "format=json")
        got = json.loads(body)
        assert (status, kind) == (200, "application/json")
        assert (got["urn"], got["href"], got["body"]) == (
            "urn:tkt:wiki:Home/a",
            "/ext/tkt/plugin/wiki/Home/a",
            "# Home/a\n",
        )
        assert got["parent"]["id"] == "Home" and got["children"] == []
        assert [s["id"] for s in got["siblings"]] == ["Home/c", "Home/b"]

    def test_the_accept_header_asks_for_json_too(self, wiki):
        _, app = wiki
        assert ask(app, "/Home", accept="application/json")[1] == "application/json"

    def test_the_list_as_json(self, wiki):
        _, app = wiki
        status, _, body = ask(app, "/", "format=json")
        got = json.loads(body)
        assert status == 200 and [p["id"] for p in got["items"]] == [p["page"] for p in PAGES]
        assert got["items"][0]["href"] == "/ext/tkt/plugin/wiki/Home"
        assert (got["offset"], got["limit"], got["next"]) == (0, 50, None)

    def test_the_list_in_a_random_order(self, wiki, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "tkt", lambda *a, stdin=None: json.dumps([dict(p, id=p["page"]) for p in PAGES]))
        _, app = wiki
        status, _, body = ask(app, "/", "format=json&sort=%3F&limit=1")
        got = json.loads(body)
        assert status == 200 and len(got["items"]) == 1 and got["items"][0]["id"] in {p["page"] for p in PAGES}
        assert "?" not in got["items"][0]

    def test_none_there_is_a_json_404(self, wiki):
        _, app = wiki
        status, kind, body = ask(app, "/Gone", "format=json")
        assert (status, kind) == (404, "application/json") and "Gone" in json.loads(body)["error"]

    def test_a_kind_with_no_lineage_leaves_it_out(self, wiki, monkeypatch):
        Pages, _ = wiki
        monkeypatch.setattr(Pages, "lineage", classmethod(lambda cls: (_ for _ in ()).throw(NotImplementedError())))
        got = Pages("wiki", "Home").render_json()
        assert "siblings" not in got and got["body"] == "# Home\n"


class TestProxy:
    def test_the_sites_page_is_served_here_with_links_made_ours_and_marked(self, wiki, views, monkeypatch):
        _, app = wiki
        page = b"<html><head><title>t</title></head><body><a href='/wiki?name=Home/b'>b</a></body></html>"
        asked = []
        monkeypatch.setattr(views, "fetched", lambda path: asked.append(path) or (200, "text/html", page))
        status, _, body = ask(app, "/Home/a")
        assert status == 200 and asked == ["/wiki?name=Home/a"]
        assert "href='/ext/tkt/plugin/wiki/Home/b'" in body and "/wiki?name=" not in body
        assert '<meta name="tkt-urn" content="urn:tkt:wiki:Home/a">\n</head>' in body

    def test_a_list_page_may_be_a_whole_response(self, wiki, views, monkeypatch):
        Pages, app = wiki
        monkeypatch.setattr(Pages, "index", classmethod(lambda cls, request: views.Response("raw", 202)))
        assert ask(app, "/")[0] == 202

    def test_the_fetchs_nonce_becomes_this_requests(self, views, monkeypatch):
        monkeypatch.setenv("FOSSIL_NONCE", "b" * 16)
        out = views.rewritten(b"<script nonce='%s'> 'nonce-%s' </script>" % (b"a" * 16, b"a" * 16))
        assert b"a" * 16 not in out and out.count(b"b" * 16) == 2


def page_app(name, monkeypatch):
    """A plugin's page app, loaded without serving it, its folder first on the path as pages.py puts it."""
    monkeypatch.setenv("SCRIPT_NAME", "/ext/tkt/plugin/%s" % name)
    monkeypatch.syspath_prepend(str(PLUGINS / name))
    return runpy.run_path(str(PLUGINS / name / "web.py"), run_name="page")["app"]


@pytest.fixture
def ticket(harness, views, monkeypatch):  # noqa: F811
    """The ticket plugin's app, the tracker answering with the tickets of test_objects."""
    import libtkt

    def tkt(*args, stdin=None):
        if args[0] == "show":
            return "# shown"
        if "as value" in args[-1]:
            return json.dumps([{"tkt_uuid": B + "0" * 30, "value": "the description"}])
        if " as v " in args[-1] or "from config" in args[-1] or "pragma_table_info" in args[-1]:
            return "[]"
        return json.dumps(TICKETS)

    monkeypatch.setattr(libtkt, "tkt", tkt)
    return page_app("ticket", monkeypatch)


class TestTicketPages:
    def test_a_tickets_page_is_fossils_served_here(self, ticket, views, monkeypatch):
        page = b"<html><head></head><body><a href='/tktview/%s'>c</a></body></html>" % C.encode()
        asked = []
        monkeypatch.setattr(views, "fetched", lambda path: asked.append(path) or (200, "text/html", page))
        status, _, body = ask(ticket, "/" + B)
        assert status == 200 and asked == ["/tktview/%s" % B]
        assert "href='/ext/tkt/plugin/ticket/%s'" % C in body
        assert 'content="urn:tkt:ticket:%s"' % B in body

    def test_a_ticket_as_json(self, ticket):
        got = json.loads(ask(ticket, "/" + B, "format=json")[2])
        assert (got["urn"], got["href"], got["body"]) == (
            "urn:tkt:ticket:" + B,
            "/ext/tkt/plugin/ticket/" + B,
            "the description",
        )
        assert got["parent"]["id"] == A and [s["id"] for s in got["siblings"]] == [C]

    def test_the_list_proxies_the_ticket_report(self, ticket, views, monkeypatch):
        asked = []
        monkeypatch.setattr(views, "fetched", lambda path: asked.append(path) or (200, "text/html", b"<p>report</p>"))
        assert ask(ticket, "/")[2] == "<p>report</p>" and asked == ["/ext/tkt/plugin/report/recent-activity"]


@pytest.fixture
def src(harness, views, checkout, monkeypatch):  # noqa: F811
    return page_app("src", monkeypatch)


# a file's link in a src list: its icon, then its name
FILE_LINK = r'<a href="%s"><span class="tkt-ui-icon tkt-src-icon tkt-src-file-icon"[^>]*></span>%s</a>'


class TestSrcPages:
    def test_a_folder_lists_its_entries_and_names_its_urn_for_the_locbars_crumbs(self, src):
        status, _, body = ask(src, "/", "id=git::docs/deep")
        assert status == 200
        assert "data-tkt-subtitle-urn='urn:tkt:src:git::docs/deep'" in body
        assert re.search(FILE_LINK % ("/ext/tkt/plugin/src/git/docs/deep/x.md", "x.md"), body)

    def test_a_file_shows_its_text_and_names_its_urn_for_the_locbars_crumbs(self, src):
        status, _, body = ask(src, "/", "id=fs::docs/three.md&raw")
        assert (
            status == 200
            and "<code>new</code>" in body
            and "data-tkt-subtitle-urn='urn:tkt:src:fs::docs/three.md'" in body
        )

    def test_a_markdown_file_is_rendered_unless_raw_is_asked(self, harness, views, checkout, monkeypatch):  # noqa: F811
        import libtkt

        monkeypatch.setattr(
            libtkt,
            "tkt",
            lambda *args, stdin=None: (
                "<p>%s</p>" % stdin.strip() if args[:2] == ("run", "test-markdown-render") else ""
            ),
        )
        app = page_app("src", monkeypatch)
        body = ask(app, "/", "id=fs::docs/three.md")[2]
        assert '<div class="tkt-card-body"><p>new</p></div>' in body
        assert "<p>new</p>" not in ask(app, "/", "id=fs::docs/three.md&raw")[2]

    def test_a_src_with_no_meta_is_served_at_its_provider_and_path(self, src):
        status, _, body = ask(src, "/fs/docs/three.md", "raw")
        assert (
            status == 200
            and "<code>new</code>" in body
            and "data-tkt-subtitle-urn='urn:tkt:src:fs::docs/three.md'" in body
        )

    def test_a_file_as_json(self, src):
        got = json.loads(ask(src, "/", "id=git::docs/one.md&format=json")[2])
        assert (got["body"], got["folder"], got["parent"]["id"]) == ("docs/one.md", False, "git::docs")
        assert got["href"] == "/ext/tkt/plugin/src/git/docs/one.md"
        assert [s["id"] for s in got["siblings"]] == ["git::docs/deep", "git::docs/two.md"]
        assert got["children"] == []

    def test_the_list_shows_each_providers_top(self, src):
        body = ask(src, "/")[2]
        assert re.search(FILE_LINK % ("/ext/tkt/plugin/src/git/a.md", "a.md"), body)
        assert re.search(FILE_LINK % ("/ext/tkt/plugin/src/fs/loose.md", "loose.md"), body)

    def test_none_there_is_a_404(self, src):
        assert ask(src, "/", "id=git::docs/nope.md")[0] == 404

    def test_the_list_in_a_random_order_is_one_tracked_file(self, src):
        status, _, body = ask(src, "/", "format=json&sort=%3F&limit=1")
        (item,) = json.loads(body)["items"]
        assert status == 200 and item["folder"] is False
        assert item["id"] in {"git::a.md", "git::docs/one.md", "git::docs/two.md", "git::docs/deep/x.md"}


class TestSrcDefersToGit:
    @pytest.mark.parametrize(
        "id, address",
        [
            ("git::plugins/wiki/main.py", "/ext/tkt/plugin/git/plugins/wiki/main.py"),
            ("git::a.py#L10-L20", "/ext/tkt/plugin/git/a.py?line=10-20"),
            ("git::a.py#L7", "/ext/tkt/plugin/git/a.py?line=7"),
            ("git:@v1:a.py", "/ext/tkt/plugin/git/a.py?branch=v1"),
            ("git::.github/x.yml", "/ext/tkt/plugin/git/?path=.github%2Fx.yml"),
            ("fs::a.py", ""),
        ],
    )
    def test_a_srcs_git_page(self, harness, id, address):  # noqa: F811
        from libtkt import git
        from libtkt.urn import Src

        assert git.page_for(Src("src", id)) == address

    def test_the_git_page_shows_only_a_git_src_there_with_the_plugin_and_hub_up(self, harness, checkout, monkeypatch):  # noqa: F811
        import libtkt
        from libtkt import git

        Src = checkout
        monkeypatch.setattr(libtkt, "_config", {"plugins": {"git": {}}})
        monkeypatch.delenv("TKT_SERVICE_PORT", raising=False)
        assert git.shows(Src.of("git", "", "docs/one.md")) is False
        monkeypatch.setenv("TKT_SERVICE_PORT", "3333")
        monkeypatch.setattr("socket.create_connection", lambda *a, **k: open("/dev/null"))
        assert git.shows(Src.of("git", "", "docs/one.md")) is True
        assert git.shows(Src.of("git", "", "docs/three.md")) is False
        assert git.shows(Src.of("fs", "", "docs/one.md")) is False
        monkeypatch.setattr(libtkt, "_config", {"plugins": {}})
        assert git.shows(Src.of("git", "", "docs/one.md")) is False

    def test_the_src_page_shows_what_git_shows_itself_and_keeps_its_json(self, src, monkeypatch):
        from libtkt import git

        monkeypatch.setattr(git, "shows", lambda s: s.provider == "git")
        assert ask(src, "/", "id=git::docs/one.md&raw")[0] == 200
        assert json.loads(ask(src, "/", "id=git::docs/one.md&format=json")[2])["body"] == "docs/one.md"
        assert ask(src, "/", "id=fs::docs/one.md&raw")[0] == 200


class TestSrcCallgraph:
    """A src urn's section names a symbol of a code file, and its callgraph view is the visualizer's call graph."""

    @pytest.mark.parametrize(
        "text, symbol, href",
        [
            (
                "urn:tkt:src:fs::a/b.py#Ticket.retire;view=callgraph",
                "ticket.retire",
                "path=a%2Fb.py&symbol=ticket.retire&zoom=file",
            ),
            ("urn:tkt:src:fs::a/b.py;view=callgraph", "", "path=a%2Fb.py&zoom=file"),
            (
                "urn:tkt:src:fs::a/b.py#run;view=callgraph;zoom=symbol;hops=2",
                "run",
                "path=a%2Fb.py&symbol=run&zoom=symbol&hops=2",
            ),
        ],
    )
    def test_the_callgraph_view_is_the_graph_page_at_file_zoom_by_default(self, text, symbol, href):
        from libtkt import urn

        typed = urn.Urn.parse(text).typed
        assert typed.symbol == symbol
        assert typed.href == "/graph/symbolist/callgraph.json?" + href

    def test_lines_are_not_a_symbol(self):
        from libtkt import urn

        typed = urn.Urn.parse("urn:tkt:src:fs::a/b.py#L7").typed
        assert typed.lines == "L7" and typed.symbol == ""


class TestAddresses:
    @pytest.mark.parametrize(
        "id, address",
        [
            ("Home/a", "/ext/tkt/plugin/wiki/Home/a"),
            ("a1a1a1a1a1", "/ext/tkt/plugin/wiki/a1a1a1a1a1"),
            ("git::a.md", "/ext/tkt/plugin/wiki/?id=git::a.md"),
            (".github/x", "/ext/tkt/plugin/wiki/?id=.github/x"),
            ("Two words", "/ext/tkt/plugin/wiki/?id=Two%20words"),
        ],
    )
    def test_an_id_fossil_refuses_in_a_path_goes_as_a_field(self, wiki, id, address):
        Pages, _ = wiki
        assert Pages.own(id) == address


class TestMakefiles:
    def test_a_project_with_no_makefile_has_no_targets(self, harness, views, monkeypatch, tmp_path):  # noqa: F811
        import importlib.util

        monkeypatch.setattr(views, "serve", lambda app: None)
        spec = importlib.util.spec_from_file_location("makefiles_web", PLUGINS / "project" / "makefiles" / "web.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.parse("no-such-binary", str(tmp_path)) == {}
