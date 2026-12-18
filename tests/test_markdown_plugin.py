"""Targets: plugins/markdown/main.py, tkt markdown json, diff and reconcile over files and stdin; unit."""

import importlib.util
import io
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.unit

was = "## Goals\n\nWhat it is for.\n\n## Files\n\n| path | role |\n\n## Old\n\nstale guidance\n"
now = "## Aims\n\nWhat it is for.\n\n## Entry points\n\nWhere it starts.\n\n## Files\n\n| path | role | owner |\n"
filled = "## Goals\n\nShip it.\n\n## Files\n\n| a.py | main |\n\n## Old\n\nmy notes\n"


@pytest.fixture
def cli():
    spec = importlib.util.spec_from_file_location("markdown_main", ROOT / "plugins" / "markdown" / "main.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.plugin.main


@pytest.fixture
def files(tmp_path):
    for name, text in (("was", was), ("now", now), ("filled", filled)):
        (tmp_path / (name + ".md")).write_text(text)
    return tmp_path


def test_json_prints_a_files_sections(cli, files, capsys):
    cli(["json", str(files / "now.md")])
    assert list(json.loads(capsys.readouterr().out)["sections"]) == ["aims", "entry-points", "files"]


def test_diff_prints_a_line_per_edit_and_json_with_json(cli, files, capsys):
    cli(["diff", str(files / "was.md"), str(files / "now.md")])
    assert capsys.readouterr().out.splitlines() == [
        "rename goals -> aims",
        "add entry-points before files",
        "set aims title",
        "set files body",
        "remove old",
    ]
    cli(["diff", str(files / "was.md"), str(files / "now.md"), "--json"])
    assert [o["op"] for o in json.loads(capsys.readouterr().out)] == ["rename", "add", "set", "set", "remove"]


def test_reconcile_reads_its_delta_from_stdin_and_exits_1_on_a_conflict(cli, files, capsys, monkeypatch):
    cli(["diff", str(files / "was.md"), str(files / "now.md"), "--json"])
    delta = capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO(delta))
    with pytest.raises(SystemExit) as done:
        cli(["reconcile", "-", str(files / "filled.md")])
    assert done.value.code == 1
    out, err = capsys.readouterr()
    assert [line for line in out.splitlines() if line.startswith("#")] == [
        "## Aims",
        "## Entry points",
        "## Files",
        "## Old",
    ]
    assert "Ship it." in out and "| a.py | main |" in out and "my notes" in out
    assert "set files body" in err and "remove old" in err


def test_reconcile_of_an_untouched_copy_exits_0(cli, files, capsys, monkeypatch):
    cli(["diff", str(files / "was.md"), str(files / "now.md"), "--json"])
    monkeypatch.setattr("sys.stdin", io.StringIO(capsys.readouterr().out))
    cli(["reconcile", "-", str(files / "was.md"), "--json"])
    got = json.loads(capsys.readouterr().out)
    assert got["conflicts"] == [] and got["text"].startswith("## Aims")
