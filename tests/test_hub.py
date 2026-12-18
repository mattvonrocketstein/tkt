# the hub plugin: its ingress routes, and tkt hub's reports on a tracker whose hub is not running
import json
import re
import shutil

import pytest

from test_tkt import PLUGINS, Tracker, install_plugins, run

COMPOSE = (PLUGINS / "hub" / "docker-compose.yml").read_text()


def location(path):
    """The ingress's rule for a path: its one line in the compose file, or its block up to the brace that closes it."""
    shape = r"^( +)location %s \{(?:([^\n]*)\}|((?:\n[^\n]*)*?)\n\1\})$"
    found = re.search(shape % re.escape(path), COMPOSE, re.M)
    assert found, "the ingress has no location %s" % path
    return found.group(2) if found.group(2) is not None else found.group(3)


@pytest.mark.unit
class TestIngressRoutes:
    def test_mux_goes_to_websocketd_at_its_root(self):
        rule = location("= /_/mux")
        assert "hub.hub.tkt:8096" in rule and "rewrite ^ / break" in rule

    def test_root_goes_to_the_hosts_fossil_on_the_servers_port(self):
        assert "scgi_pass $$fossil;" in location("/")
        assert "set $$fossil fossil;" in COMPOSE
        assert (
            COMPOSE.count("server ${TKT_HOST_IP:-host.docker.internal}:${TKT_FOSSIL_PORT:-${TKT_PORT:-3333}} resolve max_fails=0;") == 4
        )

    def test_fossil_is_looked_up_by_the_resolver_with_no_ipv6(self):
        assert "resolver 127.0.0.11 valid=10s ipv6=off;" in COMPOSE
        assert "proxy_pass http://host.docker.internal" not in COMPOSE

    def test_a_connect_the_host_loses_is_given_up_soon_and_tried_again(self):
        assert "scgi_connect_timeout 2s;" in COMPOSE and "upstream fossil {" in COMPOSE

    def test_fossil_takes_a_browser_for_the_local_user(self):
        assert "scgi_param REMOTE_ADDR 127.0.0.1;" in COMPOSE

    def test_ingress_can_reach_the_host(self):
        ingress = COMPOSE.split("\n  ingress:\n", 1)[1].split("\nconfigs:\n", 1)[0]
        assert '- "host.docker.internal:${TKT_HOST_IP:-host-gateway}"' in ingress


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    root = tmp_path_factory.mktemp("hub-template")
    install_plugins(root, "hub")
    db = root / "tracker.fossil"
    r = run("init", db=db)
    assert r.returncode == 0, r.stderr
    return db


@pytest.fixture
def tkt(template, tmp_path):
    install_plugins(tmp_path, "hub")
    db = tmp_path / "tracker.fossil"
    shutil.copy(template, db)
    return Tracker(db, tmp_path)


@pytest.mark.integration
class TestHubReports:
    def test_help_lists_stat_and_ps(self, tkt):
        names = [c["name"] for c in json.loads(tkt.ok("hub", "help", "--json"))["commands"]]
        assert "stat" in names and "ps" in names

    def test_stat_json_of_a_hub_that_is_not_running(self, tkt):
        found = json.loads(tkt.ok("hub", "stat", "--json"))
        assert set(found) == {"service", "websocketd", "project", "docker", "containers", "sockets"}
        assert found["service"]["name"] == "hub" and found["service"]["pid"] is None
        assert found["project"].startswith("tkt-hub-")
        assert found["containers"] == []

    def test_stat_names_the_mux_path(self, tkt):
        ws = json.loads(tkt.ok("hub", "stat", "--json"))["websocketd"]
        assert ws["url"] == "ws://127.0.0.1:%d/_/mux" % ws["port"]

    def test_stat_lists_the_hubs_own_socket(self, tkt):
        socks = {s["name"]: s for s in json.loads(tkt.ok("hub", "stat", "--json"))["sockets"]}
        assert socks["hub"]["args"] == ["echo", "clock"]
        assert socks["hub"]["path"].endswith("/websocket.js")

    def test_stat_plain_prints_a_line_for_the_service(self, tkt):
        assert "hub: the hub service is " in tkt.ok("hub", "stat")

    def test_ps_json_is_the_containers_of_stat(self, tkt):
        assert json.loads(tkt.ok("hub", "ps", "--json")) == []

    def test_stat_takes_no_other_argument(self, tkt):
        r = tkt("hub", "stat", "bogus")
        assert r.returncode == 2 and "usage: tkt hub" in r.stderr
