"""Targets: plugins/jobs/ledger.py, a job folder written by a runner other than tkt jobs' own, read back by
plugins/jobs/util.py as its status json and jobs list read one."""

import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.unit


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ledger = load("jobs_ledger", ROOT / "plugins" / "jobs" / "ledger.py")
util = load("jobs_util", ROOT / "plugins" / "jobs" / "util.py")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path = tmp_path / ".tkt.fossil"
    monkeypatch.setenv("TKT_DB", str(path))
    return path


@pytest.fixture
def said(monkeypatch):
    from libtkt import event

    heard = []
    monkeypatch.setattr(event, "emit", lambda sink, kind, message, **ctx: heard.append((sink, kind, message, ctx)))
    return heard


def test_its_folder_is_under_the_trackers_jobs(repo):
    assert ledger.jobs_dir() == str(repo.parent / ".tkt" / "jobs")


def test_a_finished_job_reads_back_as_tkt_jobs_reads_one(repo, said):
    led = ledger.Ledger.start("urn", ticket="abc", context={"field": "status"}, cmd="urn urn:tkt:ticket:abc", urn="u")
    led.pid()
    led.log("one\ntwo\n")
    led.result({"field": "status", "value": "WIP"})
    led.finish(0)
    info = util.job_info(led.dir, led.id)
    assert (info["action"], info["ticket"], info["context"]) == ("urn", "abc", {"field": "status"})
    assert (info["state"], info["exit"], info["running"], info["lines"]) == ("exit 0", 0, False, 2)
    assert info["result"] == {"field": "status", "value": "WIP"}
    assert led.job["urn"] == "u"


def test_a_job_whose_process_lives_is_running(repo, said):
    led = ledger.Ledger.start("urn", ticket="abc")
    led.pid(os.getpid())
    info = util.job_info(led.dir, led.id)
    assert (info["state"], info["running"], "result" in info) == ("running", True, False)


def test_its_jobs_are_listed_with_tkt_jobs_own_newest_first(repo, said):
    first = ledger.Ledger.start("urn", ticket="abc")
    second = ledger.Ledger.start("urn", ticket="abc")
    assert util.Tracker(str(repo)).job_ids()[:2] == [second.id, first.id]


def test_its_start_and_end_are_announced_as_tkt_jobs_announces_its_own(repo, said):
    led = ledger.Ledger.start("urn", ticket="abc", plugin="hub")
    led.finish(1)
    kinds = [(s, k, m.split(" with ")[0]) for s, k, m, _ in said]
    assert kinds == [("irc", "start", "action urn on abc started"), ("irc", "fail", "action urn on abc failed")]
    assert {c["job"] for *_, c in said} == {led.id} and said[0][3]["plugin"] == "hub"
