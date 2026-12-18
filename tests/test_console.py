"""The in-page irc stand-in behind a console toast's tabs (ticket 1cd6c68707), run under node; unit."""

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent


def test_ring_marker_join_beside_and_part_on_close():
    """A ring that overflowed says how many lines it dropped; a tab joins only beside its toast; closing it parts and calls onPart."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node on the PATH")
    ran = subprocess.run(
        [node, str(ROOT / "tests" / "console_check.js"), str(ROOT / "plugins" / "ui" / "web" / "console.js")],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert (ran.returncode, ran.stderr) == (0, "")
