"""Targets: plugins/jobs/util.py, a job's log: its header naming what runs, as an rpc call, a classifier or agent, or a
command, its scope and where it runs, a still-running line while it is quiet, and an rpc's input and result; what an
action's console toast streams."""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("jobs_util", ROOT / "plugins" / "jobs" / "util.py")
util = importlib.util.module_from_spec(spec)
spec.loader.exec_module(util)


def rpc_job(tmp_path, script, timeout=30):
    """A job folder for an rpc call that runs script, its params on stdin; the folder and the job."""
    (tmp_path / "cmd").write_text("rpc session.bot_note")
    job = {"name": "ticket-user-story", "ticket": "abc123", "argv": [sys.executable, "-c", script], "timeout": timeout}
    job.update(stdin=json.dumps({"bot": "user_story", "ticket": "abc123"}), result=True)
    return str(tmp_path), job


def test_an_rpc_jobs_log_names_its_call_scope_and_input_then_its_result(tmp_path):
    d, job = rpc_job(
        tmp_path,
        "import sys, json; p = json.load(sys.stdin); print('asking', p['bot'], file=sys.stderr); print(json.dumps({'anchor': 'comment-9'}))",
    )
    assert util.run_argv(d, job) == 0
    text = (tmp_path / "log").read_text()
    stamp = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z ", re.M)
    assert len(stamp.findall(text)) == 4
    shown = util.shown_paths
    cmd, runner = util.lean(shown(util.shlex.join(job["argv"]))), shown(util.shutil.which(sys.executable))
    assert stamp.sub("", text).splitlines() == [
        "INFO  tkt.jobs: ticket-user-story · rpc session.bot_note on ticket abc123",
        "INFO  tkt.jobs: runs %s · runner %s · cwd %s · timeout 30s" % (cmd, runner, shown(os.getcwd())),
        'INFO  tkt.jobs: input {"bot": "user_story", "ticket": "abc123"}',
        "asking user_story",
        'INFO  tkt.jobs: result {"exit": 0, "reply": {"anchor": "comment-9"}}',
    ]


def test_a_log_shows_paths_relative_to_the_working_folder_and_home_as_a_tilde(tmp_path, monkeypatch):
    work = tmp_path / "home" / "code" / "proj"
    work.mkdir(parents=True)
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    cwd, home = os.getcwd(), os.path.expanduser("~")
    assert util.shown_paths("%s/bin/run --out %s/.cache/x" % (cwd, home)) == "bin/run --out ~/.cache/x"
    assert util.shown_paths(cwd) == "~/code/proj"
    assert util.shown_paths("/usr/bin/env") == "/usr/bin/env"


def test_a_slow_rpc_job_says_it_is_still_running(tmp_path, monkeypatch):
    real = util.beating
    monkeypatch.setattr(util, "beating", lambda run, given, timeout, log: real(run, given, timeout, log, every=0.2))
    d, job = rpc_job(tmp_path, "import time, sys; sys.stdin.read(); time.sleep(0.7); print('{}')")
    assert util.run_argv(d, job) == 0
    assert "still running · " in (tmp_path / "log").read_text()


def test_a_prompt_jobs_log_names_its_agent_template_and_prompt(tmp_path):
    template = "%s -c pass {prompt} --model opus" % sys.executable
    job = {"name": "ticket-update", "ticket": "abc123", "argv": ["bash", "-c", "echo done"], "timeout": None}
    job.update(agent="opus", agent_kind="agent", agent_template=template, prompt="urn:tkt:src:plugin:planner:p.prompt")
    assert util.run_argv(str(tmp_path), job) == 0
    text = (tmp_path / "log").read_text()
    assert "INFO  tkt.jobs: ticket-update · agent opus on ticket abc123\n" in text
    shown = util.shown_paths
    said = (shown(template), job["prompt"], shown(util.shutil.which(sys.executable)), shown(os.getcwd()))
    assert "INFO  tkt.jobs: runs %s · prompt %s · runner %s · cwd %s\n" % said in text
    assert (tmp_path / "reply").read_text() == "done\n"


def test_a_command_job_says_it_is_still_running_only_while_it_is_quiet(tmp_path, monkeypatch):
    real = util.beating
    monkeypatch.setattr(util, "beating", lambda run, given, timeout, log: real(run, given, timeout, log, every=0.3))
    chatty = "import time\nfor i in range(8):\n    print(i, flush=True)\n    time.sleep(0.1)\ntime.sleep(1)"
    job = {"name": "say", "ticket": "", "argv": [sys.executable, "-c", chatty], "timeout": None}
    assert util.run_argv(str(tmp_path), job) == 0
    text = (tmp_path / "log").read_text()
    assert "INFO  tkt.jobs: say · command on the tracker\n" in text
    assert "still running · " in text.split("\n7\n")[1] and "still running" not in text.split("\n7\n")[0]


def test_an_rpc_job_past_its_timeout_is_ended(tmp_path):
    d, job = rpc_job(tmp_path, "import time; time.sleep(30)", timeout=1)
    assert util.run_argv(d, job) == 124
    assert "timed out after 1s" in (tmp_path / "log").read_text()
