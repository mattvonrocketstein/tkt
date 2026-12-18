import logging
import subprocess
import sys
import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import libtkt  # noqa: E402,F401


def forks(caplog, run):
    libtkt.log("fork")
    caplog.set_level(logging.DEBUG, logger="tkt.fork")
    logging.getLogger("tkt").addHandler(caplog.handler)
    try:
        run()
    finally:
        logging.getLogger("tkt").removeHandler(caplog.handler)
    return [r for r in caplog.records if r.name == "tkt.fork"]


def test_a_subprocess_is_logged_with_its_argv(caplog):
    [record] = forks(caplog, lambda: subprocess.run(["true", "x"]))
    assert record.getMessage().startswith("subprocess.Popen from pid ")
    assert record.data["argv"] == ["true", "x"]


def test_the_threads_alive_at_the_fork_are_named(caplog):
    gate = threading.Event()
    other = threading.Thread(target=gate.wait, name="held")
    other.start()
    try:
        [record] = forks(caplog, lambda: subprocess.run(["true"]))
    finally:
        gate.set()
        other.join()
    assert "held" in record.data["threads"]
    assert "with %d threads" % len(record.data["threads"]) in record.getMessage()
