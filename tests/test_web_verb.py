"""tkt web and tkt urn: one request to a plugin page with no server, and a urn fetched by the hub's resolution of it."""

import json
import shutil

import pytest

from test_pages import site  # noqa: F401
from test_tkt import run

pytestmark = [pytest.mark.integration, pytest.mark.skipif(shutil.which("jq") is None, reason="the config needs jq")]

BODY = "## Symptom\n\nIt breaks.\n\n## Cause\n\nThe widget.\n"


@pytest.fixture(scope="module")
def web(site):  # noqa: F811
    """A tkt call on the site, with a ticket filed on it, and that ticket's id."""
    tkt, env = site

    def call(*args, input=""):
        return run(*args, db=tkt.db, input=input, cwd=tkt.cwd, extra=env)

    filed = call("new", "title=web verb", input=BODY)
    assert filed.returncode == 0, filed.stderr
    return call, filed.stdout.split()[-1][:10]


def test_routes_list_a_plugins_routes_and_views(web):
    call, _ = web
    r = call("web", "/jobs/_routes", "--json")
    assert r.returncode == 0, r.stderr
    table = {row["path"]: row for row in json.loads(r.stdout)}
    assert table["/"]["urn"] == "urn:tkt:job"
    assert table["/"]["page_json"] is True
    assert table["/actions/"]["kind"] == "action"
    assert table["/job/<path:job>"] == {"methods": ["GET"], "path": "/job/<path:job>"}
    assert table["/run/<name>"]["methods"] == ["POST"]


def test_every_address_form_reaches_the_same_page(web):
    call, _ = web
    pages = [
        call("web", path, "--json").stdout
        for path in ("/jobs/_routes", "/plugin/jobs/_routes", "/ext/tkt/plugin/jobs/_routes")
    ]
    assert pages[0] == pages[1] == pages[2]


def test_a_short_route_is_its_plugins_page(web):
    call, id = web
    r = call("web", "/t/" + id, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["id"] == id


def test_a_missing_plugin_fails(web):
    call, _ = web
    r = call("web", "/nonesuch/x")
    assert r.returncode != 0
    assert "answered 404" in r.stderr


def test_a_urn_is_fetched_through_its_redirect(web):
    call, id = web
    r = call("urn", "urn:tkt:ticket:" + id, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["id"] == id


@pytest.mark.parametrize("section", ["#Cause", ":description:/Cause"])
def test_a_dereferenced_section_is_its_text(web, section):
    call, id = web
    r = call("urn", "!urn:tkt:ticket:" + id + section)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "## Cause\n\nThe widget."


def test_an_escaped_section_mark_is_a_section(web):
    call, id = web
    r = call("web", "/hub/find?text=!urn:tkt:ticket:%s%%23Cause" % id)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "## Cause\n\nThe widget."
