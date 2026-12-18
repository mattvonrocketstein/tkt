"""Targets: plugins/hub/runner.py, the urn runner: which urns it takes, a run's job as tkt jobs reads it, its helper's
value written back through Urn.update, and the http service that starts runs."""

import importlib.util
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("jobs_util", ROOT / "plugins" / "jobs" / "util.py")
util = importlib.util.module_from_spec(spec)
spec.loader.exec_module(util)

URN = "urn:tkt:ticket:abc:status;prompt=roles/planner"


@pytest.fixture
def runner(harness, monkeypatch):  # noqa: F811
    from libtkt import event
    from libtkt.hub import runner

    monkeypatch.setattr(event, "emit", lambda *args, **ctx: None)
    return runner


@pytest.fixture
def tracker(monkeypatch):
    """The tracker as tkt answers a ticket's row and field writes, recording each call."""
    import libtkt

    said = []

    def tkt(*args, stdin=None):
        said.append((args, stdin))
        return json.dumps([{"tkt_uuid": "abcdef", "value": "Open"}]) if args[0] == "sql" else ""

    monkeypatch.setattr(libtkt, "tkt", tkt)
    return said


@pytest.mark.parametrize(
    "text, why",
    [
        ("urn:tkt:ticket:abc;prompt=roles/planner", "no field"),
        ("urn:tkt:ticket:abc;field=status", "no prompt, tool or bot"),
        ("urn:tkt:label-maker:x;field=status;prompt=p", "no field status"),
        ("urn:tkt:ticket:abc;comment=7;tool=compact", "only self:extract"),
        ("urn:tkt:ticket:abc;comment=7", "only self:extract"),
        ("urn:tkt:ticket:abc#plan;tool=lift", "no registered tool lift; did you mean self:lift"),
        ("urn:tkt:ticket:abc#plan;tool=self:nope", "no self tool nope"),
        ("urn:tkt:ticket:abc#plan;tool=bogus:x", "not a tool: urn:tkt:tool:bogus:x"),
    ],
)
def test_a_urn_it_cannot_run_is_refused(runner, text, why):
    with pytest.raises(ValueError, match=why):
        runner.target(text)


def test_a_prompts_value_is_written_back_and_is_the_jobs_result(runner, tracker, monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "prompt_text", lambda helper: "Pick a status for %s." % helper)
    monkeypatch.setattr(runner, "asked", lambda u, prompt: "WIP")
    led, u = runner.begin(URN, root=str(tmp_path))
    assert runner.work(led, u) == 0
    info = util.job_info(led.dir, led.id)
    assert (info["action"], info["ticket"], info["context"], info["state"]) == (
        "urn",
        "abc",
        {"field": "status"},
        "exit 0",
    )
    assert info["result"] == {"urn": URN, "field": "status", "value": "WIP", "anchor": ""}
    assert tracker[-1] == (("set", "abcdef", "status"), "WIP")


def test_a_failed_helper_fails_the_job_and_writes_nothing(runner, tracker, monkeypatch, tmp_path):
    def broke(u, prompt):
        raise RuntimeError("the model left status unset")

    monkeypatch.setattr(runner, "prompt_text", lambda helper: "P")
    monkeypatch.setattr(runner, "asked", broke)
    led, u = runner.begin(URN, root=str(tmp_path))
    assert runner.work(led, u) == 1
    info = util.job_info(led.dir, led.id)
    assert (info["state"], info["result"]["error"]) == ("exit 1", "the model left status unset")
    assert not [a for a, _ in tracker if a[0] == "set"]


def test_a_tools_text_is_the_value(runner, tracker, monkeypatch, tmp_path):
    from libtkt.mcp import client

    asked = []

    class Client:
        def request(self, method, params):
            asked.append((method, params))
            return {"content": [{"type": "text", "text": "Closed"}]}

    monkeypatch.setattr(client, "Client", Client)
    led, u = runner.begin("urn:tkt:ticket:abc;field=status;tool=mcp:aql", root=str(tmp_path))
    assert runner.work(led, u) == 0
    assert asked == [("tools/call", {"name": "aql", "arguments": {"urn": "urn:tkt:ticket:abc", "field": "status"}})]
    assert tracker[-1] == (("set", "abcdef", "status"), "Closed")


class Ran:
    """A tool here, as the runner runs one: what it was given, and a value made from it."""

    name = "ran"

    def __init__(self, made):
        self.made, self.given = made, []

    def run(self, ail):
        from types import SimpleNamespace

        self.given.append(ail)
        return SimpleNamespace(data=self.made(json.loads(ail.request)["body"]))


def test_a_tool_here_runs_on_the_fields_value_alone(runner, tracker, monkeypatch, tmp_path):
    from libtkt.harness import TOOLS

    tool = Ran(lambda text: text[:2] + "\n")
    monkeypatch.setitem(TOOLS, "compact", tool)
    led, u = runner.begin("urn:tkt:ticket:abc;field=title;tool=compact", root=str(tmp_path))
    assert runner.work(led, u) == 0
    assert [json.loads(a.request) for a in tool.given] == [{"context": {}, "target": "", "body": "Open"}]
    assert tool.given[0].source is None
    assert tracker[-1] == (("set", "abcdef", "title"), "Op")


def test_a_tool_here_has_nothing_to_work_from_in_an_empty_field(runner, monkeypatch, tmp_path):
    import libtkt
    from libtkt.harness import TOOLS

    monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: json.dumps([{"tkt_uuid": "abcdef", "value": None}]))
    monkeypatch.setitem(TOOLS, "compact", Ran(lambda text: "x"))
    led, u = runner.begin("urn:tkt:ticket:abc;field=title;tool=compact", root=str(tmp_path))
    assert runner.work(led, u) == 1
    assert "title is empty" in util.job_info(led.dir, led.id)["result"]["error"]


def test_an_extract_runs_no_tool_and_its_result_names_what_it_made(runner, tracker, monkeypatch, tmp_path):
    from libtkt.urn import Urn

    monkeypatch.setattr(Urn, "extract", lambda self: Urn("ticket", "new123"))
    monkeypatch.setattr(Urn, "make_value", lambda self: pytest.fail("an extract makes no value"))
    text = "urn:tkt:ticket:abc:description:/plan;tool=self:extract"
    led, u = runner.begin(text, root=str(tmp_path))
    assert runner.work(led, u) == 0
    made = "urn:tkt:ticket:new123"
    assert util.job_info(led.dir, led.id)["result"] == {
        "urn": text,
        "field": "description",
        "value": made,
        "anchor": "plan",
        "made": made,
        "href": "/tktview/new123",
    }


def test_a_comment_extract_writes_no_field_and_names_the_ticket_it_went_into(runner, tracker, monkeypatch, tmp_path):
    from libtkt.urn import Ticket, Urn

    monkeypatch.setattr(Ticket, "extract", lambda self: Urn("ticket", self.id))
    text = "urn:tkt:ticket:abc:/7;tool=self:extract"
    led, u = runner.begin(text, root=str(tmp_path))
    assert runner.work(led, u) == 0
    info = util.job_info(led.dir, led.id)
    assert info["result"] == {
        "urn": text,
        "field": "",
        "value": "urn:tkt:ticket:abc",
        "anchor": "",
        "made": "urn:tkt:ticket:abc",
        "href": "/tktview/abc",
    }
    assert "running " + text in led.read("log")


@pytest.mark.parametrize(
    "text, src, to",
    [
        (
            "urn:tkt:ticket:abc#plan;tool=self:lift;n=-1",
            "urn:tkt:ticket:abc:description:/plan",
            "urn:tkt:ticket:abc;note=new",
        ),
        (
            "urn:tkt:ticket:abc;comment=7;tool=self:lift;n=1",
            "urn:tkt:ticket:abc:/7",
            "urn:tkt:ticket:abc;replace=sections",
        ),
        (
            "urn:tkt:wiki:A#plan;to=urn%3Atkt%3Awiki%3ANotes/Plan%23Next;tool=self:move",
            "urn:tkt:wiki:A:body:/plan",
            "urn:tkt:wiki:Notes/Plan:body:/next",
        ),
        ("urn:tkt:ticket:abc:description:/plan;tool=self:move", "urn:tkt:ticket:abc:description:/plan", None),
    ],
)
def test_a_move_runs_no_tool_and_its_result_says_where_it_landed(runner, tracker, monkeypatch, tmp_path, text, src, to):
    from libtkt.urn import Urn

    seen = []
    monkeypatch.setattr(
        Urn,
        "move",
        lambda self, to=None: seen.append((str(self), to and str(to))) or Urn("ticket", "new1", "", {"at": "plan"}),
    )
    led, u = runner.begin(text, root=str(tmp_path))
    assert runner.work(led, u) == 0
    assert seen == [(src, to)]
    result = util.job_info(led.dir, led.id)["result"]
    landed = "urn:tkt:ticket:new1:description:/plan"
    assert (result["made"], result["moved"], result["href"], result["anchor"]) == (
        landed,
        landed,
        "/tktview/new1",
        "plan",
    )


def test_a_tool_on_a_bare_urn_writes_its_kinds_text_whole(runner, tracker, monkeypatch, tmp_path):
    from libtkt.harness import TOOLS

    tool = Ran(lambda text: text + " more")
    monkeypatch.setitem(TOOLS, "elaborate", tool)
    led, u = runner.begin("urn:tkt:ticket:abc;tool=elaborate", root=str(tmp_path))
    assert u.field == "description" and runner.work(led, u) == 0
    assert tracker[-1] == (("edit", "abcdef"), "Open more")


EXTRACT_ELAB = {
    "name": "extract-elab",
    "urn": ["urn:tkt:ticket:*:*:/*", "urn:tkt:wiki:*:*:/*"],
    "steps": [
        {"name": "extract", "urn": "{urn};tool=self:extract"},
        {"name": "elaborate", "urn": "{last_urn};tool=elaborate"},
    ],
}


@pytest.fixture
def stepped(runner, tracker, monkeypatch):
    """The runner with the extract-elab step action defined, each step's run recorded by its urn instead of done: an
    extract makes ticket new123, and a step whose urn is in failing fails."""
    ran, failing = [], set()

    def work(led, u):
        ran.append((str(u), led.job.get("parent")))
        if str(u) in failing:
            led.result({"urn": str(u), "field": u.field, "error": "no model"})
            return led.finish(1) or 1
        made = {"made": "urn:tkt:ticket:new123"} if u.acted == "extract" else {}
        led.result(dict({"urn": str(u), "field": u.field, "value": "v", "anchor": u.at}, **made))
        return led.finish(0) or 0

    monkeypatch.setattr(runner, "step_actions", lambda: {"extract-elab": EXTRACT_ELAB})
    monkeypatch.setattr(runner, "work", work)
    return ran, failing


def test_a_step_actions_steps_run_in_turn_down_the_lineage(runner, stepped, tmp_path):
    ran, _ = stepped
    first = "urn:tkt:ticket:abc:description:/plan"
    led, action, u = runner.begin_steps("extract-elab", first, root=str(tmp_path))
    assert runner.work_steps(led, action, u, str(tmp_path)) == 0
    steps = [first + ";tool=self:extract", "urn:tkt:ticket:new123;tool=elaborate"]
    assert ran == [(steps[0], led.id), (steps[1], led.id)]
    info = util.job_info(led.dir, led.id)
    assert (info["action"], info["ticket"], info["context"], info["state"]) == (
        "urn",
        "abc",
        {"action": "extract-elab"},
        "exit 0",
    )
    result = info["result"]
    assert (
        result["lineage"] == [first, "urn:tkt:ticket:new123", "urn:tkt:ticket:new123"]
        and result["value"] == result["lineage"][-1]
    )
    assert [(s["name"], s["urn"], s["exit"]) for s in result["steps"]] == [
        ("extract", steps[0], 0),
        ("elaborate", steps[1], 0),
    ]


def test_a_failed_step_ends_the_action_there_with_the_lineage_so_far(runner, stepped, tmp_path):
    ran, failing = stepped
    failing.add("urn:tkt:ticket:new123;tool=elaborate")
    led, action, u = runner.begin_steps("extract-elab", "urn:tkt:ticket:abc:description:/plan", root=str(tmp_path))
    assert runner.work_steps(led, action, u, str(tmp_path)) == 1
    result = util.job_info(led.dir, led.id)["result"]
    assert result["error"] == "elaborate failed: no model" and result["lineage"] == [
        "urn:tkt:ticket:abc:description:/plan",
        "urn:tkt:ticket:new123",
    ]
    assert [s["exit"] for s in result["steps"]] == [0, 1]


def test_a_step_action_the_config_lacks_is_refused(runner, stepped, tmp_path):
    with pytest.raises(ValueError, match="no urn action nope with steps"):
        runner.begin_steps("nope", "urn:tkt:ticket:abc#plan", root=str(tmp_path))


@pytest.mark.parametrize("urn", ["urn:tkt:ticket:abc", "urn:tkt:ticket:abc:/4", "urn:tkt:wiki:Home"])
def test_a_step_action_is_refused_a_urn_its_patterns_do_not_match(runner, stepped, tmp_path, urn):
    with pytest.raises(ValueError, match="urn action extract-elab is not for"):
        runner.begin_steps("extract-elab", urn, root=str(tmp_path))


def test_the_elaborate_tool_is_framed_by_hubs_elab_role_and_held_to_a_longer_value(runner):
    from libtkt.harness import TOOLS, SectionEdit
    from libtkt.hub.urn import tools  # noqa: F401

    assert TOOLS["elaborate"].prompt.startswith("# Elab\n")
    assert TOOLS["elaborate"].plugin.name == "hub"
    assert SectionEdit.schema(" abc ", "longer")["properties"]["body"] == {"type": "string", "minLength": 4}


def test_the_compact_tool_is_framed_by_hubs_compact_prompt(runner):
    from libtkt.harness import TOOLS
    from libtkt.hub.urn import tools  # noqa: F401

    assert TOOLS["compact"].prompt.startswith("# Compact\n")
    assert TOOLS["compact"].plugin.name == "hub"


def test_a_bot_cannot_make_a_value_yet(runner, tracker, tmp_path):
    led, u = runner.begin("urn:tkt:ticket:abc;field=status;bot=diagrammer", root=str(tmp_path))
    assert runner.work(led, u) == 1
    assert "cannot make a value" in util.job_info(led.dir, led.id)["result"]["error"]


@pytest.fixture
def served(runner, monkeypatch, tmp_path):
    """The service on a free loopback port, its runs started in tmp_path and ended at once with nothing made; its url."""
    begin, ended = runner.begin, runner.ended
    monkeypatch.setattr(runner, "begin", lambda text, root=None: begin(text, str(tmp_path)))
    monkeypatch.setattr(
        runner, "ended", lambda job, root=None, timeout=600, wait=0: ended(job, str(tmp_path), timeout, wait)
    )
    monkeypatch.setattr(runner, "work", lambda led, u: led.finish(0) or 0)
    server = ThreadingHTTPServer(("127.0.0.1", 0), runner.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d/" % server.server_port
    server.shutdown()


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_the_service_answers_a_run_with_its_job_at_once(served):
    code, reply = post(served, {"urn": URN})
    assert code == 200 and reply["status"] == "/ext/tkt/plugin/jobs/job/%s.json" % reply["job"]


def test_the_service_refuses_a_urn_with_its_reason(served):
    assert post(served, {"urn": "urn:tkt:ticket:abc"}) == (400, {"error": "no field to write in urn:tkt:ticket:abc"})


def relayed(url, *lines):
    """Each reply the hub/urn socket gives for lines, run as the hub runs it, with tkt's quickjs and the hub's lib."""
    import os
    import shutil
    import subprocess

    if not shutil.which("tkt") or not shutil.which("nc"):
        pytest.skip("the socket runs with tkt --js and nc")
    host, port = url.split("//")[1].rstrip("/").split(":")
    env = dict(
        os.environ,
        HUB_LIB=str(ROOT / "plugins" / "hub" / "lib.js"),
        TKT_SOCKET_CONFIG=json.dumps({"service": "%s:%s" % (host, port)}),
    )
    ran = subprocess.run(
        ["sh", shutil.which("tkt"), "--js", str(ROOT / "plugins" / "hub" / "urn" / "websocket.js")],
        input="".join(line + "\n" for line in lines),
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )
    return [json.loads(line) for line in ran.stdout.splitlines() if line.strip()]


def test_the_socket_relays_a_urn_and_its_id_to_the_service(served):
    started, finished = relayed(served, json.dumps({"urn": URN, "id": 7}))
    assert started["id"] == 7 and started["status"] == "/ext/tkt/plugin/jobs/job/%s.json" % started["job"]
    assert finished["id"] == 7 and finished["job"] == started["job"] and "exit" in finished


def test_the_socket_relays_a_refusal_with_its_reason(served):
    assert relayed(served, "urn:tkt:ticket:abc") == [{"error": "no field to write in urn:tkt:ticket:abc"}]


BODIES = [
    "urn:tkt:ticket:abc",
    "urn:tkt:wiki:Home",
    "urn:tkt:ticket:abc:description:/plan",
    "urn:tkt:wiki:Home:body:/intro",
]


@pytest.mark.parametrize(
    "tool, hits, misses",
    [
        (
            "compact",
            ["urn:tkt:ticket:abc:title", *BODIES],
            ["urn:tkt:ticket:abc:status", "urn:tkt:wiki:Home:title", "urn:tkt:ticket:abc:/7"],
        ),
        ("elaborate", BODIES, ["urn:tkt:ticket:abc:title", "urn:tkt:ticket:abc:/7"]),
    ],
)
def test_a_tool_declares_its_own_action_and_the_urns_it_is_for(runner, monkeypatch, tool, hits, misses):
    import libtkt
    from libtkt import urn as urns
    from libtkt.harness import TOOLS
    from libtkt.hub.urn import tools  # noqa: F401

    from libtkt.harness import tool as harness_tool

    monkeypatch.setattr(harness_tool, "tools", lambda: TOOLS)
    monkeypatch.setattr(libtkt, "config", lambda *a, **k: [])

    action = runner.step_actions()[tool]
    assert (
        action["steps"] == [{"name": tool, "urn": "{urn};tool=" + tool}]
        and action["label"]
        and action["tags"] == ["content"]
    )
    assert [urns.fits(action["urn"], u) for u in hits + misses] == [True] * len(hits) + [False] * len(misses)


@pytest.mark.parametrize(
    "given, tags",
    [({}, ["content"]), ({"tags": ["structure"]}, ["structure"])],
    ids=["inherits", "own-tags-kept"],
)
def test_a_config_action_without_tags_takes_its_steps_tools_tags(runner, given, tags):
    from libtkt.harness import TOOLS
    from libtkt.hub.urn import tools  # noqa: F401

    action = dict(
        {
            "name": "x",
            "steps": [{"name": "e", "urn": "{urn};tool=self:extract"}, {"name": "c", "urn": "{last_urn};tool=compact"}],
        },
        **given,
    )
    assert runner.inherit(action, TOOLS)["tags"] == tags
