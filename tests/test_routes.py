# each plugin's short route from the site's root: its tkt.json route, else /<name>, clear of fossil's pages and of /_/, where the hub's services go
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"
COMPOSE = (PLUGINS / "hub" / "docker-compose.yml").read_text()


def routes():
    """Each plugin's route by its name."""
    out = {}
    for conf in sorted(PLUGINS.glob("*/tkt.json")):
        given = json.loads(conf.read_text()).get("route")
        out[conf.parent.name] = given or "/" + conf.parent.name
    return out


def hub_paths(own=True):
    """The first segment of every path the hub's ingress takes, but its catch-all for fossil: its own locations unless
    own is false, and each plugin's ingress locations and proxied paths, a relative one under the plugin's route."""
    rules, proxied = [COMPOSE] if own else [], []
    for conf in PLUGINS.glob("*/tkt.json"):
        cfg = json.loads(conf.read_text())
        rules += (cfg.get("ingress") or {}).get("locations") or []
        proxied += [p if p.startswith("/") else "/_/" + conf.parent.name for p in cfg.get("proxy") or {}]
    found = re.findall(r"location\s+(?:(?:=|\^~)\s+)?(/[^\s{]*)", "\n".join(rules)) + proxied
    return {p.strip("/").split("/")[0] for p in found if p != "/"}


@pytest.fixture(scope="module")
def fossil_pages():
    """Every web page fossil serves, as its help lists them; skipped without a fossil."""
    fossil = shutil.which("fossil")
    if not fossil:
        pytest.skip("no fossil to list its pages")
    said = subprocess.run([fossil, "help", "-w"], capture_output=True, text=True).stdout
    return {w.strip("/") for w in said.split() if w.startswith("/")}


def test_no_route_is_a_fossil_page(fossil_pages):
    clash = {n: r for n, r in routes().items() if r.strip("/") in fossil_pages}
    assert clash == {}


def test_every_plugins_hub_path_is_under_the_services_prefix():
    assert hub_paths(own=False) == {"_"}


def test_no_route_is_a_hub_path():
    assert {n: r for n, r in routes().items() if r.strip("/").split("/")[0] in hub_paths()} == {}


def test_routes_are_one_each():
    seen = {}
    for name, route in routes().items():
        assert route not in seen, "%s and %s share %s" % (seen.get(route), name, route)
        seen[route] = name


@pytest.fixture
def hub(harness, monkeypatch):  # noqa: F811
    """The hub's library with three plugins found, wiki routed at /w and kanban disabled."""
    import libtkt
    from libtkt import hub

    monkeypatch.setattr(libtkt, "_config", {"plugins": {"wiki": {"route": "/w"}}})
    monkeypatch.setattr(
        hub, "found_plugins", lambda: [{"name": "wiki"}, {"name": "report"}, {"name": "kanban", "enabled": False}]
    )
    return hub


class TestIngressRoutes:
    def test_each_enabled_plugins_route_is_rewritten_to_its_pages(self, hub):
        conf = hub.routes_conf()
        assert "location ~ ^/w(/.*)?$ { rewrite ^/w(/.*)?$ /ext/tkt/plugin/wiki$1 last; }" in conf
        assert "rewrite ^/report(/.*)?$ /ext/tkt/plugin/report$1 last;" in conf
        assert "kanban" not in conf

    def test_redirects_to_a_plugins_pages_go_out_by_its_route(self, hub):
        assert '"~^(?<site>https?://[^/]+)?/ext/tkt/plugin/wiki(?<rest>[/?].*)?$" "$site/w$rest";' in hub.redirects_conf()
        assert "add_header Location $tkt_location always;" in hub.links_conf()

    def test_only_an_html_answer_gets_the_proxy_script(self, hub):
        assert "sub_filter '</head>' '${tkt_head}</head>';" in hub.links_conf()
        assert "ui.proxy.js" not in hub.links_conf()
        assert hub.head_conf() == (
            "map $sent_http_content_type $tkt_head {\n"
            'default "";\n'
            '"~^text/html" \'<script src="/_/ui.proxy.js"></script>\';\n'
            "}\n"
        )

    def test_the_pages_script_gets_the_same_routes(self, hub):
        assert hub.routes() == {"wiki": "/w", "report": "/report"}

    def test_a_miss_goes_to_the_resolver(self, hub):
        assert "location @find { rewrite ^ /ext/tkt/plugin/hub/find?text=$request_uri? last; }" in hub.routes_conf()

    def test_a_relative_proxy_goes_under_the_services_prefix_and_the_plugins_route(self, hub, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "_config", {"plugins": {"wiki": {"route": "/w", "proxy": {"viz": "web:80"}}}})
        assert "location ^~ /_/w/viz/ {" in hub.routes_conf()

    def test_a_proxy_outside_the_services_prefix_is_refused(self, hub, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "_config", {"plugins": {"wiki": {"route": "/w", "proxy": {"/viz": "web:80"}}}})
        with pytest.raises(ValueError, match="wiki's proxy /viz is not under /_/"):
            hub.routes_conf()

    def test_an_ingress_location_outside_the_services_prefix_is_refused(self, hub, monkeypatch):
        monkeypatch.setattr(
            hub,
            "ingress_plugins",
            lambda: [{"name": "wiki", "ingress": {"locations": ["location = /api { return 204; }"]}}],
        )
        with pytest.raises(ValueError, match="wiki's ingress location /api is not under /_/"):
            hub.routes_conf()

    def test_a_route_under_the_services_prefix_is_refused(self, hub, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "_config", {"plugins": {"wiki": {"route": "/_/w"}}})
        with pytest.raises(ValueError, match="wiki's route /_/w is under /_/"):
            hub.routes_conf()

    def test_the_ingress_includes_them_ahead_of_fossil(self):
        assert (
            COMPOSE.index("include /opt/hub/routes.conf;")
            < COMPOSE.index("error_page 404 = @find;")
            < COMPOSE.index("location / {")
        )


class TestResolver:
    def there(self, monkeypatch, *kinds):
        """Only the kinds named exist, whatever their id."""
        from libtkt import report, wiki
        from libtkt.urn import Src, Ticket

        for cls, kind in ((Ticket, "ticket"), (wiki.Page, "wiki"), (report.Report, "report"), (Src, "src")):
            monkeypatch.setattr(cls, "exists", lambda self, k=kind: k in kinds)
        monkeypatch.setattr(report.Report, "canonical", property(lambda self: self))

    @pytest.mark.parametrize(
        "text, kinds, found",
        [
            ("44a84feea6", ("ticket", "wiki"), "/t/44a84feea6"),
            ("44a84feea6", ("wiki",), "/w/44a84feea6"),
            ("agents/Home", ("ticket", "wiki", "report"), "/w/agents/Home"),
            ("recent-activity", ("report", "src"), "/report/recent-activity"),
            ("src/libtkt/urn.py", ("src",), "/src/?id=git::src/libtkt/urn.py"),
            ("nothing", (), ""),
        ],
    )
    def test_a_bare_name_is_tried_as_ticket_wiki_report_then_file(self, hub, monkeypatch, text, kinds, found):
        import libtkt

        monkeypatch.setattr(libtkt, "_config", {"plugins": {"wiki": {"route": "/w"}, "ticket": {"route": "/t"}}})
        self.there(monkeypatch, *kinds)
        assert hub.found_page(text) == found


@pytest.mark.parametrize(
    "name, route", [("wiki", "/w"), ("ticket", "/t"), ("forum", "/f"), ("chat", "/c"), ("git", "/g"), ("mcp", "/mcp")]
)
def test_the_short_routes(name, route):
    assert routes()[name] == route
