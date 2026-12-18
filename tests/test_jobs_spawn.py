"""Targets: plugins/jobs/util.py, Tracker.spawn: the detached supervisor a job starts under keeps none of the request's
descriptors, so the request's reply ends when the request does, not when the job does."""

import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("jobs_util", ROOT / "plugins" / "jobs" / "util.py")
util = importlib.util.module_from_spec(spec)
spec.loader.exec_module(util)

# a descriptor a runtime keeps for itself, as a cosmopolitan python keeps a copy of stderr, out of closerange's reach
KEPT_FD = 100


def spawned(tmp_path, monkeypatch):
    """What the supervisor of a spawned job had open while it ran, when the request held a pipe at KEPT_FD: its open
    descriptors, and whether each standard stream is the null device."""
    seen = tmp_path / "seen"

    def supervise(d):
        def is_open(fd):
            try:
                os.fstat(fd)
                return True
            except OSError:
                return False

        null = os.stat(os.devnull)
        shown = {
            "open": [fd for fd in range(util.MAX_FD) if is_open(fd)],
            "null": [os.path.samestat(os.fstat(fd), null) for fd in (0, 1, 2)],
        }
        (Path(d) / "seen.tmp").write_text(json.dumps(shown))
        os.rename(Path(d) / "seen.tmp", seen)

    monkeypatch.setattr(util, "supervise", supervise)
    monkeypatch.setattr(util.Tracker, "ext_link", lambda self: None)
    # a closerange that closes nothing, as it leaves the descriptor a runtime keeps
    monkeypatch.setattr(os, "closerange", lambda lo, hi: None)
    r, w = os.pipe()
    os.dup2(w, KEPT_FD)
    os.close(w)
    try:
        util.Tracker(repo=str(tmp_path / "tracker.fossil")).spawn("job", str(tmp_path), {})
        for _ in range(200):
            if seen.exists():
                break
            time.sleep(0.05)
        return json.loads(seen.read_text())
    finally:
        os.close(KEPT_FD)
        os.close(r)


def test_the_supervisor_keeps_only_its_standard_streams_on_the_null_device(tmp_path, monkeypatch):
    shown = spawned(tmp_path, monkeypatch)
    assert shown["open"] == [0, 1, 2]
    assert shown["null"] == [True, True, True]
