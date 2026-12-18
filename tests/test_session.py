"""Targets: plugins/session/__init__.py, an ask as a job: the folder begin makes, the run's log lines kept as the job's
log, and its result and exit code as tkt jobs reads them."""

import json

import pytest

from test_harness import configured, harness  # noqa: F401

pytestmark = pytest.mark.unit


@pytest.fixture
def session(harness, configured, monkeypatch, tmp_path):  # noqa: F811
    """session's library with a tracker file to be local to, no events sent, and an agent that logs and answers."""
    from libtkt import event, log, session

    db = tmp_path / "repo.fossil"
    db.write_text("")
    monkeypatch.setenv("TKT_DB", str(db))
    monkeypatch.setattr(event, "emit", lambda *args, **ctx: None)

    def run(agent, pieces, timeout=None, cwd=None, needs=()):
        log("harness.agent").info("runs %s", agent.name)
        if "fail" in pieces.prompt:
            raise harness.Agent.Exception("the agent exited 2")
        return "said"

    monkeypatch.setattr(harness.Agent, "run", run)
    return session


def job(tmp_path, done):
    d = tmp_path / ".tkt" / "jobs" / done["job"]
    return {p.name: p.read_text() for p in d.iterdir()}


def test_an_ask_is_a_job_with_the_runs_log(session, tmp_path):
    done = session.ask("opus", "", "hello")
    files = job(tmp_path, done)
    assert (done["code"], done["reply"]) == (0, "said")
    assert (files["action"], files["exit"].strip(), files["cmd"]) == ("ask", "0", "@opus hello")
    assert json.loads(files["result.json"]) == {"reply": "said", "tags": {}}
    assert "tkt.harness.agent: runs opus" in files["log"]


def test_an_ask_runs_the_job_begun_for_it(session, tmp_path):
    led = session.begin("opus", "", "hello")
    assert led.read("exit") is None and led.job["bot"] == "opus"
    assert session.ask("opus", "", "hello", job=led.id)["job"] == led.id
    assert led.read("exit").strip() == "0"


def test_a_failed_run_fails_its_job(session, tmp_path):
    done = session.ask("opus", "", "fail now")
    files = job(tmp_path, done)
    assert (done["code"], files["exit"].strip()) == (1, "1")
    assert json.loads(files["result.json"]) == {"error": "the agent exited 2"}
    assert "failed: the agent exited 2" in files["log"]


def test_a_job_that_is_no_open_ask_is_refused(session):
    done = session.ask("opus", "", "hello")
    with pytest.raises(ValueError, match="no ask job"):
        session.ask("opus", "", "hello", job=done["job"])
    with pytest.raises(ValueError, match="not a job id"):
        session.ask("opus", "", "hello", job="../x")
