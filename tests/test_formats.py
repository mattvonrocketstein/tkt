# the output-format contract every listing follows: no -f is -f default, --json is -f json, and json is an array
import json
import shutil

import pytest

from test_tkt import Tracker, install_plugins, run

PLUGINS = ("wiki", "kanban", "plugman", "jobs", "harness", "forum", "services", "mcp", "bots", "ircd")

LISTINGS = [
    ("list",),
    ("todo",),
    ("sql", "select 1 as a"),
    ("wiki", "list"),
    ("kanban", "list"),
    ("plugins", "list"),
    ("jobs", "list"),
    ("forum", "list"),
    ("services", "list", "--no-probe"),
    ("mcp", "manifest"),
]


@pytest.fixture(scope="session")
def template(tmp_path_factory):
    root = tmp_path_factory.mktemp("formats-template")
    install_plugins(root, *PLUGINS)
    db = root / "tracker.fossil"
    r = run("init", db=db)
    assert r.returncode == 0, r.stderr
    return db


@pytest.fixture
def tkt(template, tmp_path):
    install_plugins(tmp_path, *PLUGINS)
    db = tmp_path / "tracker.fossil"
    shutil.copy(template, db)
    return Tracker(db, tmp_path)


def usable(tkt, cmd):
    r = tkt(*cmd)
    if r.returncode and any(s in r.stderr for s in ("disabled", "unknown verb", "needs jq", "needs libtkt")):
        pytest.skip("%s is not available here: %s" % (cmd[0], r.stderr.strip()))
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.integration
@pytest.mark.parametrize("cmd", LISTINGS, ids=" ".join)
class TestListingFormats:
    def test_no_format_is_the_default_format(self, tkt, cmd):
        assert usable(tkt, cmd) == tkt.ok(*cmd, "-f", "default")

    def test_json_switch_is_f_json(self, tkt, cmd):
        usable(tkt, cmd)
        spelled = [tkt.ok(*cmd, *f) for f in (["-f", "json"], ["--json"], ["--format", "json"], ["--format=json"])]
        assert all(s == spelled[0] for s in spelled)
        assert isinstance(json.loads(spelled[0]), list)

    def test_unknown_format_is_misuse(self, tkt, cmd):
        usable(tkt, cmd)
        r = tkt(*cmd, "-f", "nope")
        assert r.returncode == 2 and "unknown format: nope" in r.stderr

    def test_two_formats_are_misuse(self, tkt, cmd):
        usable(tkt, cmd)
        r = tkt(*cmd, "-f", "default", "--json")
        assert r.returncode == 2 and "two output formats" in r.stderr


@pytest.mark.unit
class TestRender:
    def test_a_markdown_table_with_the_fields_as_header_in_field_order(self):
        from libtkt import render

        recs = [{"b": 2, "a": "x", "c": ["p", "q"]}]
        assert render(recs, ["a", "b", "c"]) == "| a | b | c |\n| --- | --- | --- |\n| x | 2 | p, q |\n"

    def test_a_flag_shows_its_name_and_empty_shows_a_dash(self):
        from libtkt import render

        recs = [{"n": "one", "on": True, "v": None}, {"n": "two", "on": False, "v": ""}]
        assert render(recs, ["n", "on", "v"]).splitlines()[2:] == ["| one | on | - |", "| two | - | - |"]

    def test_a_bar_in_a_cell_is_escaped_and_a_newline_is_a_space(self):
        from libtkt import render

        assert render([{"t": "a|b\nc"}], ["t"]).splitlines()[2] == "| a\\|b c |"

    def test_no_records_print_nothing(self):
        from libtkt import render

        assert render([], ["a"]) == ""

    def test_json_is_the_records_as_an_array(self):
        from libtkt import render

        recs = [{"a": 1, "z": None}]
        assert json.loads(render(recs, ["a"], "json")) == recs


@pytest.mark.unit
class TestFormatArgs:
    def test_default_when_none_given_and_other_words_kept(self):
        from libtkt import format_args

        assert format_args(["x", "--flag", "y"]) == ("default", ["x", "--flag", "y"])

    @pytest.mark.parametrize("words", [["--json"], ["-f", "json"], ["--format", "json"], ["--format=json"]])
    def test_each_spelling_picks_json(self, words):
        from libtkt import format_args

        assert format_args(["x", *words]) == ("json", ["x"])

    def test_words_after_a_double_dash_are_left_alone(self):
        from libtkt import format_args

        assert format_args(["--", "--json"]) == ("default", ["--", "--json"])
