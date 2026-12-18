# the jobs plugin: tkt jobs, its actions' jobs, and the pages that start and show them
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_tkt import (
    ACTIONS_URL,
    BASH,
    PLUGINS,
    TKT,
    cgi,
    config,
    install_plugins,
    names_this_tkt,
    no_git_path,
    page_python,
    run,
    script_only,
    template,
    tkt,
    wait_for,
)

pytestmark = [pytest.mark.integration, pytest.mark.skipif(shutil.which("jq") is None, reason="actions need jq")]


def said(job):
    """What a job's command said: its log after the header the jobs layer writes first."""
    log, header = (job / "log").read_text(), (job / "header").read_text()
    assert log.startswith(header)
    return log[len(header) :]


def header_lines(job):
    """How many lines the jobs layer's header takes in a job's log."""
    return (job / "header").read_text().count("\n")


def actions_page(*actions):
    """The actions list, for put_actions."""
    return list(actions)


# the actions of plugins these tests do not install, by plugin, which a distribution still carries and lists
BUNDLED_BY = {
    f.parent.name: [
        a["name"]
        for a in json.loads(f.read_text()).get("actions") or []
        if isinstance(a, dict) and isinstance(a.get("name"), str)
    ]
    for f in sorted(PLUGINS.glob("*/tkt.json")) + sorted(PLUGINS.glob("*/*/tkt.json"))
    if f.parent.name not in ("jobs", "harness", "mcp")
}
BUNDLED = {n for names in BUNDLED_BY.values() for n in names}


def put_actions(tkt, actions):
    """A .tkt.json beside the tracker holding these actions, with those the jobs plugin and every bundled plugin give
    switched off so a test sees only its own."""
    planner = BUNDLED_BY.get("planner", []) + ["ticket-clean", "ticket-split", "ticket-elaborate"]
    given = dict(BUNDLED_BY, jobs=["test-action", "clean-jobs", "tickets-clean"], planner=list(dict.fromkeys(planner)))
    off = {
        "plugins": {
            p: {"actions": [{"name": n, "enabled": False} for n in names]} for p, names in given.items() if names
        }
    }
    (tkt.db.parent / ".tkt.json").write_text(json.dumps({"actions": list(actions), **off}, indent=2) + "\n")


def listed(text):
    """The rows of tkt jobs list, each its cells joined by a bar without the table's edges, less bundled plugins' actions."""
    rows = [line[2:-2] for line in text.splitlines()[2:]]
    return [r for r in rows if r.split(" | ")[0] not in BUNDLED]


@pytest.fixture
def with_actions(tkt):
    """The actions plugin, with the harness plugin it runs agents through, laid out in the tracker's own folder of plugins."""
    install_plugins(tkt.db.parent, "jobs", "harness", "mcp")
    return tkt


@pytest.fixture
def with_mcp(with_actions):
    """The mcp, bots and ircd plugins as well, which harness imports once an action resolves an agent."""
    install_plugins(with_actions.db.parent, "mcp", "bots", "ircd")
    return with_actions


@pytest.mark.usefixtures("with_actions")
class TestActions:
    def put(self, tkt, *actions):
        put_actions(tkt, actions_page(*actions))

    def jobs(self, tkt):
        return sorted((tkt.db.parent / ".tkt" / "jobs").iterdir())

    def test_a_urn_pattern_limits_a_wiki_action_to_the_pages_it_matches(self, tkt):
        echo = {"name": "echo", "urn": "urn:tkt:wiki:templates/*", "command": "echo page: {wiki_page}"}
        self.put(tkt, echo)
        assert tkt.ok("jobs", "run", "echo", "templates/Style").strip() == "page: templates/Style"
        tkt.fails(
            "jobs",
            "run",
            "echo",
            "notes/Plan",
            match="echo is for urn:tkt:wiki:templates/\\*; give it a wiki page that matches",
        )
        rows = json.loads(tkt.ok("jobs", "list", "-f", "json"))
        assert [(r["scope"], r["urn"]) for r in rows if r["name"] == "echo"] == [("wiki", "urn:tkt:wiki:templates/*")]

    @pytest.mark.parametrize("scope", ["ticket", "wiki", "src", "instance", "auto", "template"])
    def test_a_scope_other_than_plugin_or_project_drops_the_action_quietly(self, tkt, scope):
        self.put(tkt)
        quiet = tkt("jobs", "list", "-f", "json").stderr
        self.put(tkt, {"name": "old", "scope": scope, "command": "echo {wiki_page}"})
        r = tkt("jobs", "list", "-f", "json")
        assert "old" not in [a["name"] for a in json.loads(r.stdout)]
        assert r.stderr == quiet

    @pytest.mark.parametrize(
        "bad",
        [
            {"urn": "notes/*"},
            {"urn": 3},
            {"urn": "urn:tkt:wiki:"},
            {"urn": "urn:tkt:src:git:"},
            {"urn": "urn:tkt:forum:x"},
            {"scope": "project", "urn": "urn:tkt:wiki:x/*"},
            {"scope": "plugin", "urn": "urn:tkt:src:git::x/*"},
        ],
    )
    def test_a_urn_must_name_a_ticket_wiki_or_src_pattern_and_takes_no_scope(self, tkt, bad):
        self.put(tkt, dict(bad, name="echo", command="echo {wiki_page}"))
        assert "echo" not in [r["name"] for r in json.loads(tkt.ok("jobs", "list", "-f", "json"))]

    def test_a_urn_pattern_limits_a_src_action_to_the_tree_paths_it_matches(self, tkt):
        echo = {"name": "echo", "urn": "urn:tkt:src:git::plugins/*", "command": "echo path: {src_path}"}
        self.put(tkt, echo, dict(echo, name="slashed", urn="urn:tkt:src:git::/docs/*"))
        assert tkt.ok("jobs", "run", "echo", "plugins/git/web.py").strip() == "path: plugins/git/web.py"
        assert tkt.ok("jobs", "run", "slashed", "docs/a.md").strip() == "path: docs/a.md"
        tkt.fails(
            "jobs",
            "run",
            "echo",
            "docs/a.md",
            match="echo is for urn:tkt:src:git::plugins/\\*; give it a path in the tree that matches",
        )
        rows = json.loads(tkt.ok("jobs", "list", "-f", "json"))
        assert [(r["scope"], r["urn"]) for r in rows if r["name"] == "echo"] == [("src", "urn:tkt:src:git::plugins/*")]

    def test_a_src_urn_action_needs_a_path(self, tkt):
        self.put(tkt, {"name": "echo", "urn": "urn:tkt:src:git::*", "command": "echo [{src_path}] [$TKT_SRC_PATH]"})
        assert tkt.ok("jobs", "run", "echo", "/src/libtkt/").strip() == "[src/libtkt] [src/libtkt]"
        tkt.fails(
            "jobs", "run", "echo", match="echo is for urn:tkt:src:git::\\*; give it a path in the tree that matches"
        )
        tkt.fails("jobs", "run", "echo", "../outside", match="give it a path in the tree that matches")
        (job,) = self.jobs(tkt)
        assert (job / "src_path").read_text() == "src/libtkt"
        assert json.loads((job / "job.json").read_text())["src_path"] == "src/libtkt"

    def test_a_command_that_uses_src_path_without_a_urn_is_a_project_action(self, tkt):
        self.put(tkt, {"name": "echo", "command": "echo {src_path}"})
        assert "echo | echo | player-play | project | - | " in tkt.ok("jobs", "list")

    def test_the_buttons_for_a_tree_path_are_the_src_actions_that_fit_it(self, tkt):
        self.put(
            tkt,
            {"name": "anywhere", "urn": "urn:tkt:src:git::*", "command": "echo {src_path}"},
            {"name": "plugins", "urn": "urn:tkt:src:git::plugins/*", "command": "echo {src_path}"},
            {"name": "said", "urn": "urn:tkt:src:git::*", "script": "return ctx.src_path"},
            {"name": "project", "command": "true"},
        )
        _, page = cgi(tkt, "/buttons", "src_path=plugins/git")
        assert [n in page for n in ("run/anywhere", "run/plugins", 'data-action-name="said"', "run/project")] == [
            True,
            True,
            True,
            False,
        ]
        assert page.count('<input type="hidden" name="src_path" value="plugins/git">') == 2
        assert '<input type="hidden" name="ctx_src_path" value="plugins/git">' in page
        _, root = cgi(tkt, "/buttons", "src_path=")
        assert "run/anywhere" in root and "run/plugins" not in root and 'name="src_path" value=""' in root
        # a ticket's row has no src actions
        _, row = cgi(tkt, "/buttons", "ticket=")
        assert "run/anywhere" not in row and "said" not in row

    def test_a_posted_src_path_runs_a_src_action_on_it_and_none_is_refused(self, tkt):
        self.put(tkt, {"name": "echo", "urn": "urn:tkt:src:git::plugins/*", "command": "echo {src_path}"})
        h, _ = cgi(tkt, "/run/echo", body="ticket=&src_path=plugins/git")
        assert h["Status"] == "303"
        job = tkt.db.parent / ".tkt" / "jobs" / h["Location"].rsplit("/", 1)[1]
        wait_for(job / "exit")
        assert (job / "src_path").read_text() == "plugins/git" and said(job).strip() == "plugins/git"
        for body in ("ticket=", "ticket=&src_path=docs"):
            h, page = cgi(tkt, "/run/echo", body=body)
            assert h["Status"].startswith("400") and "give it a path in the tree that matches" in page

    def test_none_configured(self, tkt):
        (tkt.db.parent / ".tkt.json").unlink(missing_ok=True)
        r = tkt("jobs", "list")
        # with no file there are still the actions the plugins themselves give
        assert listed(r.stdout) == [
            'test-action | Test Action | flask | project | - | for i in 1 2 3 4 5; do echo "test action: step $i"; sleep 1; done',
            "clean-jobs | Clean Jobs | archive | project | - | tkt jobs clean --keep 0",
            "tickets-clean | Purge Closed | trash | project | - | tkt clean --force",
        ]
        assert "tkt init writes a starting one" in r.stderr

    def test_init_writes_a_default_with_clean_jobs(self, tkt):
        conf = tkt.db.parent / ".tkt" / "tkt.json"
        conf.unlink(missing_ok=True)
        assert "wrote .tkt/tkt.json" in tkt("init").stderr
        assert json.loads(conf.read_text()) == {"actions": []}
        r = tkt("jobs", "list")
        assert "clean-jobs | Clean Jobs | archive | project | - | tkt jobs clean --keep 0" in r.stdout
        assert "from " + str(conf) in r.stderr

    def test_init_never_overwrites_the_config(self, tkt):
        conf = tkt.db.parent / ".tkt.json"
        conf.write_text("mine")
        tkt.ok("init")
        assert conf.read_text() == "mine"

    def test_dot_tkt_config_is_preferred_over_the_old_file(self, tkt):
        self.put(tkt, {"name": "old", "command": ["true"]})
        new = tkt.db.parent / ".tkt" / "tkt.json"
        new.parent.mkdir(exist_ok=True)
        new.write_text(json.dumps({"actions": [{"name": "new", "command": ["true"]}]}))
        out = tkt.ok("jobs", "list")
        assert "new | " in out and "old | " not in out

    def test_init_moves_the_old_jobs_and_ext_dirs(self, tkt):
        # what sat in the old extension folder was plugins, so it ends up in the folder of plugins
        moves = ((".jobs", "jobs"), (".ext", "plugins"))
        for old, new in moves:
            (Path(f"{tkt.db}{old}") / "j1").mkdir(parents=True)
        tkt.ok("init")
        for old, new in moves:
            assert not Path(f"{tkt.db}{old}").exists() and (tkt.db.parent / ".tkt" / new / "j1").is_dir()

    def test_listed_from_the_file(self, tkt):
        self.put(
            tkt,
            {
                "name": "hi",
                "label": "Say hi",
                "icon": "hand-stop",
                "urn": "urn:tkt:ticket:*",
                "comment": True,
                "command": ["echo", "hi", "{ticket}"],
            },
        )
        assert "hi | Say hi | hand-stop | ticket | comment | echo hi {ticket}" in tkt.ok("jobs", "list")
        assert {
            "name": "hi",
            "label": "Say hi",
            "icon": "hand-stop",
            "scope": "ticket",
            "urn": "urn:tkt:ticket:*",
            "group": "",
            "comment": True,
            "command": "echo hi {ticket}",
        } in json.loads(tkt.ok("jobs", "list", "-f", "json"))

    def test_invalid_entries_are_skipped(self, tkt):
        self.put(
            tkt,
            {"name": "Bad Name", "command": ["true"]},
            {"name": "nocmd"},
            {"name": "empty", "command": []},
            {"name": "ok", "icon": "../x", "command": ["true"]},
        )
        rows = listed(tkt.ok("jobs", "list"))
        assert rows == ["ok | ok | player-play | project | - | true"]

    def test_invalid_json_says_so(self, tkt):
        (tkt.db.parent / ".tkt.json").write_text("{nope")
        r = tkt("jobs", "list")
        # the broken file is ignored, and what the plugins themselves give is still there
        assert [row.split(" | ")[0] for row in listed(r.stdout)] == ["test-action", "clean-jobs", "tickets-clean"]
        assert ".tkt.json is not valid json" in r.stderr

    def test_the_old_wiki_page_is_ignored_with_a_note(self, tkt):
        tkt.ok(
            "run",
            "wiki",
            "create",
            "config/Actions",
            "-",
            "--mimetype",
            "text/x-markdown",
            input='```json\n[{"name": "wiki", "command": ["true"]}]\n```\n',
        )
        r = tkt("jobs", "list")
        assert "wiki | " not in "\n".join(listed(r.stdout))
        assert "config/Actions wiki page is no longer read" in r.stderr

    def test_clean_retires_all_but_the_newest(self, tkt, tmp_path):
        jobs = tkt.db.parent / ".tkt" / "jobs"
        for i in range(5):
            d = jobs / f"2026010{i}-000000-x"
            d.mkdir(parents=True)
            (d / "action").write_text("x")
            (d / "exit").write_text("0")
        running = jobs / "20250101-000000-run"
        running.mkdir()
        (running / "pid").write_text(str(os.getpid()))
        out = run("jobs", "clean", "--keep", "2", db=tkt.db, cwd=tkt.cwd, extra={"TMPDIR": str(tmp_path)}).stdout
        assert "retired 3 job(s)" in out
        assert sorted(p.name for p in jobs.iterdir()) == [
            "20250101-000000-run",
            "20260103-000000-x",
            "20260104-000000-x",
        ]
        retired = tmp_path / "tkt-jobs" / tkt.db.parent.name
        assert sorted(p.name for p in retired.iterdir()) == [
            "20260100-000000-x",
            "20260101-000000-x",
            "20260102-000000-x",
        ]
        assert "nothing to retire" in tkt.ok("jobs", "clean", "--keep", "9")

    def test_clean_rejects_a_bad_count(self, tkt):
        assert "not a count" in tkt("jobs", "clean", "--keep", "x").stderr

    def test_needs_jq(self, tkt, no_git_path):
        if os.environ.get("TKT_CMD"):
            pytest.skip("a distribution carries its own jq")
        # tkt runs under bash and the plugin under python3, both from the PATH, so the bare PATH keeps them, and only jq is missing
        (no_git_path / "bash").symlink_to(BASH)
        # a wrapper, not a link: the venv's python, which has libtkt, is a venv only when run from its own folder
        wrapper = no_git_path / "python3"
        wrapper.write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable)
        wrapper.chmod(0o755)
        r = run("jobs", "list", db=tkt.db, path=no_git_path)
        assert r.returncode != 0 and "actions need jq" in r.stderr

    @pytest.mark.smoke
    def test_run_streams_the_log_and_fills_placeholders(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "show", "command": ["printf", "[%s]\\n", "an arg with spaces", "{ticket}", "{repo}"]})
        r = tkt("jobs", "run", "show", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == ["[an arg with spaces]", f"[{id}]", f"[{tkt.db}]"]

    def test_a_string_command_is_a_line_of_bash_with_quoted_placeholders(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "sh", "command": "printf '[%s]\\n' {ticket} {repo} | sort && test -x {tkt} && echo ok"})
        r = tkt("jobs", "run", "sh", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == sorted([f"[{id}]", f"[{tkt.db}]"]) + ["ok"]

    def test_a_string_command_takes_its_scope_from_the_urn_and_lists_as_written(self, tkt):
        self.put(
            tkt,
            {"name": "proj", "command": "make test"},
            {"name": "tick", "urn": "urn:tkt:ticket:*", "command": "echo {ticket}"},
        )
        rows = listed(tkt.ok("jobs", "list"))
        assert rows == [
            "proj | proj | player-play | project | - | make test",
            'tick | tick | player-play | ticket | - | echo "$TKT_TICKET"',
        ]

    def test_run_runs_from_the_tracker_directory(self, tkt):
        self.put(tkt, {"name": "pwd", "command": ["pwd", "-P"]})
        assert tkt.ok("jobs", "run", "pwd").strip() == str(tkt.db.parent.resolve())

    def test_run_exits_with_the_actions_code(self, tkt):
        self.put(tkt, {"name": "three", "command": ["sh", "-c", "echo out; exit 3"]})
        r = tkt("jobs", "run", "three")
        assert r.returncode == 3
        assert r.stdout == "out\n"
        assert "exit 3" in r.stderr

    def test_run_unknown_action_fails(self, tkt):
        tkt.fails("jobs", "run", "nope", match="no action named nope")

    def test_comment_posts_the_result_to_the_ticket(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "say", "comment": True, "command": ["echo", "said it"]})
        tkt.ok("jobs", "run", "say", id)
        shown = tkt.show(id)
        assert "action `say` exited 0" in shown and "said it" in shown

    def test_usage(self, tkt):
        r = tkt("jobs")
        assert r.returncode == 2 and "tkt jobs --help" in r.stderr
        r = tkt("jobs", "run")
        assert r.returncode == 2 and "usage: tkt jobs" in r.stderr

    def test_scope_is_the_kind_the_urn_names(self, tkt):
        self.put(
            tkt,
            {"name": "proj", "command": ["echo", "id={ticket}"]},
            {"name": "tick", "urn": "urn:tkt:ticket:*", "command": ["echo", "id={ticket}"]},
        )
        rows = listed(tkt.ok("jobs", "list"))
        assert rows == [
            "proj | proj | player-play | project | - | echo id={ticket}",
            "tick | tick | player-play | ticket | - | echo id={ticket}",
        ]

    def test_a_ticket_action_needs_a_ticket(self, tkt):
        self.put(tkt, {"name": "tick", "urn": "urn:tkt:ticket:*", "command": ["echo", "{ticket}"]})
        tkt.fails("jobs", "run", "tick", match="tick is for urn:tkt:ticket:\\*; give it a ticket that matches")
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_project_action_takes_a_ticket_as_context(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "proj", "command": ["echo", "plain"]})
        assert tkt.ok("jobs", "run", "proj", id) == "plain\n"
        [job] = self.jobs(tkt)
        assert (job / "ticket").read_text() == id

    def test_comment_without_a_ticket_says_it_was_not_posted(self, tkt):
        self.put(tkt, {"name": "proj", "comment": True, "command": ["true"]})
        r = tkt("jobs", "run", "proj")
        assert r.returncode == 0 and "comment not posted: no ticket" in r.stderr

    def test_comment_posted_is_recorded(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "proj", "comment": True, "command": ["true"]})
        r = tkt("jobs", "run", "proj", id)
        assert f"comment posted to {id}" in r.stderr
        [job] = self.jobs(tkt)
        assert "succeeded" in (job / "post.log").read_text() and "succeeded" not in (job / "log").read_text()

    def test_tkt_placeholder_is_this_script(self, tkt):
        self.put(tkt, {"name": "self", "command": ["echo", "{tkt}"]})
        assert names_this_tkt(tkt.ok("jobs", "run", "self").strip())

    def test_plain_tkt_in_a_job_is_this_one(self, tkt):
        self.put(tkt, {"name": "which", "command": ["sh", "-c", "command -v tkt; tkt version 2>/dev/null"]})
        found, version = tkt.ok("jobs", "run", "which").split("\n", 1)
        assert found == str(tkt.db.parent / ".tkt" / "ext" / "tkt") and names_this_tkt(found)
        assert "version" in json.loads(version)["tkt"]

    def test_tkt_inside_a_job_says_so(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "peek", "command": ["sh", "-c", "tkt show {ticket} 2>&1 >/dev/null"]})
        out = tkt.ok("jobs", "run", "peek", id)
        [job] = self.jobs(tkt)
        assert f"running inside project action peek, job {job.name}" in out
        assert "running inside" not in tkt("show", id).stderr

    def test_job_records(self, tkt):
        self.put(tkt, {"name": "hi", "command": ["echo", "hi"]})
        tkt.ok("jobs", "run", "hi")
        [job] = self.jobs(tkt)
        assert (job / "action").read_text() == "hi"
        assert (job / "exit").read_text().strip() == "0"
        assert said(job) == "hi\n"

    def test_a_plugin_action_fills_context_from_key_values(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": ["printf", "[%s]\\n", "{board}", "{size}"]})
        assert tkt.ok("jobs", "run", "p", "board=deep end", "size=3").splitlines() == ["[deep end]", "[3]"]
        [job] = self.jobs(tkt)
        assert (job / "context").read_text() == "board=deep end\nsize=3\n"
        assert "\n| p | p | player-play | plugin | - | " in tkt.ok("jobs", "list")

    def test_a_plugin_string_command_gets_context_as_variables(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": 'echo {board} "$TKT_CTX_board"'})
        assert tkt.ok("jobs", "run", "p", "board=a b").strip() == "a b a b"

    def test_a_plugin_string_command_leaves_bash_expansions_alone(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": "board=local; echo {board} ${board}"})
        assert tkt.ok("jobs", "run", "p", "board=given").strip() == "given local"

    def test_a_plugin_action_takes_a_ticket_and_context(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "p", "scope": "plugin", "command": ["echo", "{ticket}", "{board}"]})
        assert tkt.ok("jobs", "run", "p", id, "board=x").strip() == f"{id} x"

    @pytest.mark.parametrize(
        "args,match",
        [
            ((), "p needs context board; pass board=<value>"),
            (("size=1",), "p needs context board"),
            (("Board=a",), "not a context key=value: Board=a"),
            (("ticket=a",), "ticket is not context"),
            (("repo=a",), "repo is not context"),
            (("tkt=a",), "tkt is not context"),
        ],
    )
    def test_plugin_context_refusals(self, tkt, args, match):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": ["echo", "{board}"]})
        tkt.fails("jobs", "run", "p", *args, match=match)
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_string_plugin_command_needs_its_context_too(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": "echo {board}"})
        tkt.fails("jobs", "run", "p", match="p needs context board")

    def test_only_a_plugin_action_takes_context(self, tkt):
        self.put(
            tkt,
            {"name": "proj", "command": ["true"]},
            {"name": "tick", "urn": "urn:tkt:ticket:*", "command": ["echo", "{ticket}"]},
        )
        tkt.fails("jobs", "run", "proj", "board=a", match="proj is a project action, which takes no context")
        id = tkt.new("target")
        tkt.fails("jobs", "run", "tick", id, "board=a", match="tick is a ticket action, which takes no context")

    def test_an_rpc_action_takes_only_a_sink_it_lists_as_context(self, tkt):
        self.put(tkt, {"name": "r", "urn": "urn:tkt:ticket:*", "rpc": "session.bot_note", "sinks": ["note", "bogus"]})
        id = tkt.new("target")
        tkt.fails("jobs", "run", "r", id, "sink=draft", match="r takes sink note, not draft")
        tkt.fails("jobs", "run", "r", id, "sink=note", "board=a", match="r is a ticket action, which takes no context")

    def test_a_command_action_takes_no_sink(self, tkt):
        self.put(tkt, {"name": "tick", "urn": "urn:tkt:ticket:*", "command": ["true"], "sinks": ["note"]})
        id = tkt.new("target")
        tkt.fails("jobs", "run", "tick", id, "sink=note", match="tick takes sink none, not note")

    def test_a_urn_or_a_named_scope_sets_it_and_a_bad_one_drops_the_action(self, tkt):
        self.put(
            tkt,
            {"name": "t", "urn": "urn:tkt:ticket:*", "command": ["true"]},
            {"name": "pr", "scope": "project", "command": ["echo", "{ticket}"]},
            {"name": "bad", "scope": "global", "command": ["true"]},
        )
        rows = listed(tkt.ok("jobs", "list"))
        assert rows == [
            "t | t | player-play | ticket | - | true",
            "pr | pr | player-play | project | - | echo {ticket}",
        ]

    def test_a_job_sees_its_own_environment(self, tkt):
        id = tkt.new("target")
        self.put(
            tkt,
            {
                "name": "env",
                "scope": "plugin",
                "command": [
                    "sh",
                    "-c",
                    'echo "$TKT_ACTION|$TKT_TICKET|$TKT_DB|$TKT_CTX_board"; echo "${QUERY_STRING-unset}"',
                ],
            },
        )
        out = run("jobs", "run", "env", id, "board=p", db=tkt.db, cwd=tkt.cwd, extra={"QUERY_STRING": "leak"}).stdout
        assert out.splitlines() == [f"env|{id}|{tkt.db}|p", "unset"]

    def test_comment_posting_that_fails_is_recorded(self, tkt):
        id = tkt.new("target")
        away = tkt.db.with_name(tkt.db.name + ".away")
        self.put(tkt, {"name": "break", "comment": True, "command": ["mv", "{repo}", str(away)]})
        try:
            r = tkt("jobs", "run", "break", id)
        finally:
            away.rename(tkt.db)
        assert r.returncode == 0 and "comment posting failed; see post.log in the job" in r.stderr
        [job] = self.jobs(tkt)
        assert (job / "post.log").read_text()

    def _finished(self, jobs, *names):
        for n in names:
            d = jobs / n
            d.mkdir(parents=True)
            (d / "action").write_text("x")
            (d / "exit").write_text("0")

    def test_clean_takes_keep_with_an_equals_and_defaults_to_twenty(self, tkt, tmp_path):
        jobs = tkt.db.parent / ".tkt" / "jobs"
        self._finished(jobs, *(f"202601{i:02}-000000-x" for i in range(1, 24)))
        extra = {"TMPDIR": str(tmp_path)}
        assert "retired 3 job(s)" in run("jobs", "clean", db=tkt.db, cwd=tkt.cwd, extra=extra).stdout
        assert len(list(jobs.iterdir())) == 20
        assert "retired 15 job(s)" in run("jobs", "clean", "--keep=5", db=tkt.db, cwd=tkt.cwd, extra=extra).stdout
        assert sorted(p.name for p in jobs.iterdir())[0] == "20260119-000000-x"

    def test_clean_spares_the_job_doing_the_cleaning(self, tkt, tmp_path):
        jobs = tkt.db.parent / ".tkt" / "jobs"
        self._finished(jobs, "20260101-000000-me", "20260102-000000-x")
        out = run(
            "jobs",
            "clean",
            "--keep",
            "0",
            db=tkt.db,
            cwd=tkt.cwd,
            extra={"TMPDIR": str(tmp_path), "TKT_JOB": "20260101-000000-me"},
        ).stdout
        assert "retired 1 job(s)" in out
        assert [p.name for p in jobs.iterdir()] == ["20260101-000000-me"]

    @pytest.mark.parametrize("args", [("--keep",), ("--bogus",), ("--keep", "-1")])
    def test_clean_rejects_bad_arguments(self, tkt, args):
        assert tkt("jobs", "clean", *args).returncode != 0

    def test_list_takes_no_arguments(self, tkt):
        r = tkt("jobs", "list", "extra")
        assert r.returncode == 2 and "usage: tkt jobs" in r.stderr

    def test_help_is_rendered_from_json(self, tkt):
        out = tkt.ok("jobs", "--help")
        assert out.startswith("tkt jobs: ") and "\n  tkt jobs run <name>" in out
        assert tkt("jobs").returncode == 2


@pytest.mark.usefixtures("with_actions")
class TestActionsCgi:
    @pytest.fixture
    def ticket(self, tkt):
        id = tkt.new("target")
        put_actions(
            tkt,
            actions_page(
                {
                    "name": "hi",
                    "label": "Say <hi>",
                    "urn": "urn:tkt:ticket:*",
                    "comment": True,
                    "command": ["echo", "hi", "{ticket}"],
                },
                {"name": "slow", "command": ["sleep", "30"]},
                {"name": "noisy", "command": ["seq", "1", "500"]},
            ),
        )
        return id

    def job_of(self, headers):
        return headers["Location"].rsplit("/", 1)[1]

    def test_index_is_skinned_and_lists_buttons(self, tkt, ticket):
        h, page = cgi(tkt, query=f"ticket={ticket}")
        assert h["Status"] == "200"
        assert page.startswith("<div class='fossil-doc' data-title='Actions'>")
        assert page.count("<button ") == 3
        assert "Say &lt;hi&gt;" in page
        assert f'value="{ticket}"' in page

    def test_buttons_are_bare(self, tkt, ticket):
        h, page = cgi(tkt, "/buttons", f"ticket={ticket}")
        assert "fossil-doc" not in page
        # the row a ticket's page fetches holds ticket actions only; project actions stay on the actions page
        assert (
            page.startswith('<div class="tkt-ui-actions">') and page.count("<button ") == 1 and "Say &lt;hi&gt;" in page
        )

    def test_no_actions_no_buttons(self, tkt):
        _, page = cgi(tkt, "/buttons", "ticket=")
        assert page == ""

    def test_run_redirects_to_its_job(self, tkt, ticket):
        h, _ = cgi(tkt, "/run/hi", body=f"ticket={ticket}")
        assert h["Status"] == "303"
        job = self.job_of(h)
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert "exit 0" in page and f"hi {ticket}" in page
        assert "tkt-reload" not in page
        assert "action `hi` exited 0" in tkt.show(ticket)
        assert tkt.sql("select user from event where type='t' order by mtime desc limit 1;").strip(
            "'"
        ) == os.environ.get("TKT_USER", os.environ["USER"])

    def test_a_running_action_is_not_started_twice(self, tkt, ticket):
        first = self.job_of(cgi(tkt, "/run/slow", body="ticket=")[0])
        try:
            second = self.job_of(cgi(tkt, "/run/slow", body="ticket=")[0])
            assert first == second
            _, page = cgi(tkt, f"/job/{first}")
            assert "&quot;state&quot;: &quot;running&quot;" in page
            assert (
                f'<span hidden class="tkt-job-follow" data-job="{first}" data-status="{ACTIONS_URL}/job/{first}.json">'
                in page
            )
        finally:
            pid = int(((tkt.db.parent / ".tkt" / "jobs") / first / "pid").read_text())
            os.kill(pid, 9)
            subprocess.run(["pkill", "-9", "-f", "^sleep 30$"])

    def test_a_killed_job_shows_as_died(self, tkt, ticket):
        job = self.job_of(cgi(tkt, "/run/slow", body="ticket=")[0])
        pid = int(((tkt.db.parent / ".tkt" / "jobs") / job / "pid").read_text())
        os.kill(pid, 9)
        subprocess.run(["pkill", "-9", "-f", "^sleep 30$"])
        time.sleep(0.2)
        _, page = cgi(tkt, f"/job/{job}")
        assert "died" in page and "tkt-reload" not in page
        assert self.job_of(cgi(tkt, "/run/slow", body="ticket=")[0]) != job
        subprocess.run(["pkill", "-9", "-f", "^sleep 30$"])

    def test_long_logs_show_their_tail(self, tkt, ticket):
        job = self.job_of(cgi(tkt, "/run/noisy", body="ticket=")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        total = "&quot;lines&quot;: %d" % (500 + header_lines((tkt.db.parent / ".tkt" / "jobs") / job))
        _, page = cgi(tkt, f"/job/{job}")
        assert total in page and f"/job/{job}?full=1" in page
        assert '<pre class="tkt-log-pre">301\n' in page and "\n300\n" not in page
        _, page = cgi(tkt, f"/job/{job}", "full=1")
        assert "\n1\n2\n" in page and total in page and "last 200" not in page

    def test_job_page_is_cards_linking_back(self, tkt, ticket):
        job = self.job_of(cgi(tkt, "/run/hi", body=f"ticket={ticket}")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert (
            'class="tkt-card tkt-card-metadata tkt-collapsed"' in page
            and 'class="tkt-card tkt-card-log tkt-card-frame tkt-log-ok"' in page
        )
        assert 'class="tkt-fold"' in page and 'class="tkt-copy"' in page
        assert '<span class="tkt-job-chip" data-job=' in page and "&quot;state&quot;: &quot;exit 0&quot;" in page
        # the way back is the page's subtitle urn, whose kind leads to all actions and jobs
        assert f'data-tkt-subtitle-urn="urn:tkt:job:{job}"' in page

    def test_ticket_actions_show_only_with_a_ticket(self, tkt, ticket):
        _, page = cgi(tkt)
        assert page.count("<button ") == 2 and ">Say" not in page
        _, page = cgi(tkt, "/buttons", "ticket=")
        assert page == ""
        _, page = cgi(tkt, "/buttons", f"ticket={ticket}")
        assert page.count("<button ") == 1 and ">Say" in page
        _, page = cgi(tkt, query=f"ticket={ticket}")
        assert page.count("<button ") == 3

    def test_a_ticket_action_refuses_no_ticket(self, tkt, ticket):
        h, page = cgi(tkt, "/run/hi", body="ticket=")
        assert h["Status"] == "400" and "hi is for urn:tkt:ticket:*; give it a ticket that matches" in page

    def test_a_ticket_action_runs_once_per_ticket(self, tkt, ticket):
        put_actions(
            tkt,
            actions_page(
                {"name": "wait", "urn": "urn:tkt:ticket:*", "command": ["sh", "-c", "sleep 30", "{ticket}"]},
                {"name": "slow", "command": ["sleep", "30"]},
            ),
        )
        other = tkt.new("other")
        try:
            a = self.job_of(cgi(tkt, "/run/wait", body=f"ticket={ticket}")[0])
            assert self.job_of(cgi(tkt, "/run/wait", body=f"ticket={ticket}")[0]) == a
            assert self.job_of(cgi(tkt, "/run/wait", body=f"ticket={other}")[0]) != a
            p = self.job_of(cgi(tkt, "/run/slow", body=f"ticket={ticket}")[0])
            assert self.job_of(cgi(tkt, "/run/slow", body=f"ticket={other}")[0]) == p
        finally:
            for job in (tkt.db.parent / ".tkt" / "jobs").iterdir():
                try:
                    os.kill(int((job / "pid").read_text()), 9)
                except ProcessLookupError:
                    pass
            subprocess.run(["pkill", "-9", "-f", "^sleep 30"])
            subprocess.run(["pkill", "-9", "-f", "^sh -c sleep 30"])

    def test_job_page_says_where_the_comment_went(self, tkt, ticket):
        job = self.job_of(cgi(tkt, "/run/hi", body=f"ticket={ticket}")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert f'Comment:</td><td class="tktDspValue">posted to {ticket}' in page
        put_actions(tkt, actions_page({"name": "proj", "comment": True, "command": ["true"]}))
        job = self.job_of(cgi(tkt, "/run/proj", body="ticket=")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert "not posted: no ticket" in page

    def test_index_lists_jobs_as_a_report(self, tkt, ticket):
        _, page = cgi(tkt)
        assert "No jobs yet." in page
        job = self.job_of(cgi(tkt, "/run/hi", body=f"ticket={ticket}")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt)
        assert (
            'class="tkt-card tkt-card-rsrc tkt-card-report"' in page and '<table class="report tkt-jobs-list">' in page
        )
        assert f'<a href="{ACTIONS_URL}/job/{job}">{job}</a>' in page and "<th>Ticket</th>" not in page

    def test_ctx_fields_are_a_plugin_actions_context(self, tkt, ticket):
        put_actions(tkt, actions_page({"name": "p", "scope": "plugin", "command": ["echo", "{board}"]}))
        job = self.job_of(cgi(tkt, "/run/p", body="ticket=&ctx_board=deep%20end&other=x")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert "deep end" in page and 'Context:</td><td class="tktDspValue"><code>board=deep end' in page

    def test_a_plugin_action_without_its_context_is_refused(self, tkt, ticket):
        put_actions(tkt, actions_page({"name": "p", "scope": "plugin", "command": ["echo", "{board}"]}))
        h, page = cgi(tkt, "/run/p", body="ticket=")
        assert h["Status"] == "400" and "p needs context board" in page

    def test_a_plugin_action_runs_once_per_context(self, tkt, ticket):
        put_actions(tkt, actions_page({"name": "p", "scope": "plugin", "command": ["sh", "-c", "sleep 30 # {board}"]}))
        jobs = tkt.db.parent / ".tkt" / "jobs"
        started = []
        try:
            for board in ("a", "a", "b"):
                started.append(self.job_of(cgi(tkt, "/run/p", body=f"ticket=&ctx_board={board}")[0]))
            assert started[0] == started[1] and started[2] != started[0]
        finally:
            for job in set(started):
                try:
                    os.kill(int((jobs / job / "pid").read_text()), 9)
                except ProcessLookupError:
                    pass
            subprocess.run(["pkill", "-9", "-f", "^sh -c sleep 30"])

    @pytest.mark.parametrize(
        "kw,status",
        [
            (dict(path="/run/hi", method="GET"), "405"),
            (dict(path="/run/hi", body="ticket=", referer="http://evil.example/"), "403"),
            (dict(path="/run/hi", body="ticket=", referer=""), "403"),
            (dict(path="/run/nope", body="ticket="), "404"),
            (dict(path="/run/hi", body="ticket=zz"), "400"),
            (dict(path="/run/hi", body="ticket=abcdef"), "400"),
            (dict(query="ticket=../x"), "400"),
            (dict(path="/job/nope"), "404"),
            (dict(path="/job/.."), "400"),
            (dict(path="/elsewhere"), "404"),
        ],
    )
    def test_refusals(self, tkt, ticket, kw, status):
        h, page = cgi(tkt, **kw)
        assert h["Status"] == status
        assert page.startswith("<div class='fossil-doc'") and page.rstrip().endswith("</div>")

    @script_only
    def test_runs_under_the_system_bash(self, tkt, ticket):
        # fossil starts the script with an empty PATH, so env finds /bin/bash, which is 3.2 on macOS
        h, page = cgi(tkt, query=f"ticket={ticket}", shell="/bin/bash")
        assert h["Status"] == "200" and page.count("<button ") == 3

    @script_only
    def test_jobs_get_the_server_users_home_and_local_bin(self, tkt):
        put_actions(tkt, actions_page({"name": "env", "command": ["sh", "-c", "echo $HOME; echo $PATH"]}))
        job = cgi(tkt, "/run/env", body="ticket=")[0]["Location"].rsplit("/", 1)[1]
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        home, path = said((tkt.db.parent / ".tkt" / "jobs") / job).splitlines()
        assert home == os.path.expanduser("~")
        mine = [p for p in path.split(":") if p != os.path.dirname(sys.executable)]
        assert mine[:2] == [str(tkt.db.parent / ".tkt" / "ext"), f"{home}/.local/bin"]

    def test_header_has_the_page_reload_toggle(self, tkt):
        header = config(tkt.db, "header")
        assert "function reloadToggle()" in header and "'Page Reload: '" in header
        assert (
            "function displayMenu()" in header and "['Zoom out','Zoom in','Page Reload','Toggle dark mode']" in header
        )

    def test_ticket_view_gets_the_button_row_script(self, tkt):
        tkt.ok("init")
        header = config(tkt.db, "header")
        assert '$current_page eq "tktview"' in header and 'src="$home/ext/tkt/plugin/jobs/ticket.js" defer' in header
        assert "tkt-actions-row" not in config(tkt.db, "ticket-viewpage")

    def test_the_old_addresses_are_gone(self, tkt):
        for path in ("", "/buttons", "/run/hi", "/job/x"):
            h, _ = cgi(tkt, path, raw=True)
            assert h["Status"] == "404", path


@pytest.mark.usefixtures("with_actions")
class TestActionsServed:
    @pytest.mark.parametrize(
        "platform, job_at",
        [("slim", f"{ACTIONS_URL}/job/"), ("omnibus", "/jobs/job/")],
        ids=["slim", "omnibus"],
    )
    def test_serve_runs_tkt_as_ext_cgi(self, tkt, tkt_platform, platform, job_at):
        """The whole path through a real fossil server: its /ext reaches tkt, whose buttons start a job; the job's
        page is at its canonical url on a bare fossil, and at its plugin's route through the omnibus's hub."""
        if tkt_platform != platform:
            pytest.skip(f"the platform under test is {tkt_platform}")
        import socket
        import urllib.request

        id = tkt.new("target")
        put_actions(tkt, actions_page({"name": "hi", "label": "Hi", "command": ["echo", "served"]}))
        import random

        def free(n):
            with socket.socket() as s:
                return s.connect_ex(("127.0.0.1", n)) != 0

        # low enough that each service's offset from it is still a port
        port = next(n for n in random.sample(range(20000, 56000), 200) if free(n))
        p = subprocess.Popen(
            [*TKT, "serve", "--fg", f"port={port}"],
            cwd=tkt.cwd,
            env={
                **os.environ,
                "TKT_DB": str(tkt.db),
                "TKT_OPEN": "0",
                "TKT_PATH": os.path.dirname(sys.executable),
                **(page_python() or {}),
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base = f"http://localhost:{port}"
        try:
            for _ in range(600):
                with socket.socket() as s:
                    if s.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.1)
            else:
                raise AssertionError(f"tkt serve never listened on port {port}")
            assert names_this_tkt(tkt.db.parent / ".tkt" / "ext" / "tkt")
            # a hub that listens before it reaches fossil answers 503 until it does
            for _ in range(600):
                try:
                    page = urllib.request.urlopen(f"{base}{ACTIONS_URL}?ticket={id}").read().decode()
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 503:
                        raise
                time.sleep(0.1)
            else:
                raise AssertionError(f"tkt serve on port {port} still answers 503")
            assert (
                "<title>" in page
                and '<button title="Hi"><img class="tkt-action-icon"' in page
                and ">Hi</button>" in page
            )
            req = urllib.request.Request(
                f"{base}{ACTIONS_URL}/run/hi", data=f"ticket={id}".encode(), headers={"Referer": f"{base}/tktview/{id}"}
            )

            class Unfollowed(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *args, **kwargs):
                    return None

            with pytest.raises(urllib.error.HTTPError) as moved:
                urllib.request.build_opener(Unfollowed).open(req)
            location = moved.value.headers["Location"]
            assert moved.value.code in (302, 303) and f"localhost:{port}{job_at}" in location, (
                moved.value.code,
                location,
            )
            [job] = (tkt.db.parent / ".tkt" / "jobs").iterdir()
            wait_for(job / "exit")
            assert said(job) == "served\n"
        finally:
            p.terminate()
            p.wait(timeout=10)
            tkt.ok("stop")


@pytest.mark.usefixtures("with_actions")
class TestActionIcons:
    def test_icon_is_a_cdn_image_beside_a_titled_label(self, tkt):
        put_actions(tkt, [{"name": "go", "label": "Go & run", "icon": "player-play", "command": ["true"]}])
        _, page = cgi(tkt)
        assert (
            '<button title="Go &amp; run"><img class="tkt-action-icon" src="https://cdn.jsdelivr.net/npm/@tabler/icons@'
            in page
        )
        assert '/outline/player-play.svg" alt="" width="16" height="16">Go &amp; run</button>' in page

    def test_config_tab_shows_the_files(self, tkt):
        put_actions(tkt, [{"name": "go", "command": ["true"]}])
        _, page = cgi(tkt)
        assert 'data-tab="config" role="tabpanel"' in page and "clean-jobs" in page


@pytest.mark.usefixtures("with_mcp")
class TestSkillActions:
    AGENT = ["claude", "-p", "{prompt}", "--allowedTools", "Bash(tkt:*)"]

    def conf(self, tkt, **c):
        (tkt.db.parent / ".tkt.json").write_text(json.dumps(c))

    def test_skill_expands_through_the_agent(self, tkt):
        self.conf(
            tkt,
            agent=self.AGENT,
            actions=[
                {"name": "groom", "urn": "urn:tkt:ticket:*", "skill": ["groom"]},
                {"name": "rev", "urn": "urn:tkt:ticket:*", "skill": ["review", "closely"]},
            ],
        )
        out = tkt.ok("jobs", "list")
        assert (
            "groom | groom | player-play | ticket | - | claude -p /tkt {ticket} groom --allowedTools Bash(tkt:*)" in out
        )
        assert "| claude -p /tkt {ticket} review closely --allowedTools" in out

    def test_skill_runs_the_agent_with_the_ticket(self, tkt):
        id = tkt.new("target")
        self.conf(
            tkt,
            agent=["printf", "[%s]\\n", "{prompt}"],
            actions=[{"name": "groom", "urn": "urn:tkt:ticket:*", "skill": ["groom"]}],
        )
        r = tkt("jobs", "run", "groom", id)
        assert f"[/tkt {id[:10]} groom]" in r.stdout

    def test_a_string_agent_gets_the_prompt_as_one_quoted_word(self, tkt):
        id = tkt.new("target")
        self.conf(
            tkt,
            agent="printf '[%s]\\n' {prompt} | cat",
            actions=[{"name": "odd", "urn": "urn:tkt:ticket:*", "skill": ["say", "$HOME", "`x`", 'a"b']}],
        )
        r = tkt("jobs", "run", "odd", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == [f'[/tkt {id[:10]} say $HOME `x` a"b]']

    def test_without_an_agent_skill_actions_are_skipped(self, tkt):
        self.conf(
            tkt,
            actions=[
                {"name": "groom", "urn": "urn:tkt:ticket:*", "skill": ["groom"]},
                {"name": "ok", "command": ["true"]},
            ],
        )
        out = tkt.ok("jobs", "list")
        assert "ok | ok | " in out and "groom |" not in out
        self.conf(
            tkt, agent=["claude", "-p"], actions=[{"name": "groom", "urn": "urn:tkt:ticket:*", "skill": ["groom"]}]
        )
        assert "groom |" not in tkt.ok("jobs", "list")

    def test_command_wins_over_skill(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "both", "skill": ["groom"], "command": ["true"]}])
        assert "both | both | player-play | project | - | true" in tkt.ok("jobs", "list")

    def test_a_prompt_action_gives_the_agent_its_own_text(self, tkt):
        self.conf(tkt, agent=["printf", "[%s]\\n", "{prompt}"], actions=[{"name": "ask", "prompt": "tidy the docs"}])
        assert "ask | ask | player-play | project | - | printf [%s]\\n tidy the docs" in tkt.ok("jobs", "list")
        assert tkt.ok("jobs", "run", "ask").splitlines() == ["[tidy the docs]"]

    def test_a_prompt_action_through_a_string_agent_is_one_quoted_word(self, tkt):
        self.conf(tkt, agent="printf '[%s]\\n' {prompt}", actions=[{"name": "ask", "prompt": 'say "$HOME" `x`'}])
        assert tkt.ok("jobs", "run", "ask").splitlines() == ['[say "$HOME" `x`]']

    def test_an_at_prompt_reads_its_file_from_the_project(self, tkt):
        (tkt.db.parent / "ask.md").write_text("tidy the docs\n")
        self.conf(tkt, agent=["printf", "[%s]\\n", "{prompt}"], actions=[{"name": "ask", "prompt": "@ask.md"}])
        assert tkt.ok("jobs", "run", "ask").splitlines() == ["[tidy the docs]"]

    def test_an_at_prompt_fills_in_its_folder_placeholders(self, tkt):
        (tkt.db.parent / "prompts").mkdir()
        (tkt.db.parent / "prompts" / "ask.prompt").write_text("tidy the docs\n")
        self.conf(
            tkt,
            agent=["printf", "[%s]\\n", "{prompt}"],
            actions=[
                {"name": "a", "prompt": "@{plugin_dir}/prompts/ask.prompt"},
                {"name": "b", "prompt": "@{project}/prompts/ask.prompt"},
            ],
        )
        assert tkt.ok("jobs", "run", "a").splitlines() == ["[tidy the docs]"]
        assert tkt.ok("jobs", "run", "b").splitlines() == ["[tidy the docs]"]

    def test_the_shipped_prompts_resolve(self, tkt):
        install_plugins(tkt.db.parent, "wiki")
        self.conf(tkt, agent=["printf", "[%.20s]\\n", "{prompt}"])
        assert "printf [%.20s]\\n The wiki page {wiki_page} is too big" in tkt.ok("jobs", "list")

    def test_an_at_prompt_without_its_file_is_no_action(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "ask", "prompt": "@missing.md"}])
        r = tkt("jobs", "list")
        assert not any(row.startswith("| ask | ") for row in r.stdout.splitlines()) and "missing.md" in r.stderr

    def test_a_blank_prompt_is_no_action(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "ask", "prompt": "  "}])
        assert not any(row.startswith("| ask | ") for row in tkt.ok("jobs", "list").splitlines())


@pytest.mark.usefixtures("with_actions")
class TestScriptActions:
    def test_a_script_is_listed_and_scoped_by_its_urn(self, tkt):
        put_actions(
            tkt,
            [
                {"name": "tick", "urn": "urn:tkt:ticket:*", "script": "return ticket"},
                {"name": "proj", "script": "return 'hi'"},
            ],
        )
        rows = listed(tkt.ok("jobs", "list"))
        assert rows == [
            "tick | tick | player-play | ticket | - | js: return ticket",
            "proj | proj | player-play | project | - | js: return 'hi'",
        ]

    def test_a_command_wins_over_a_script(self, tkt):
        put_actions(tkt, [{"name": "both", "script": "return 1", "command": ["true"]}])
        assert "both | both | player-play | project | - | true" in tkt.ok("jobs", "list")

    def test_a_script_does_not_run_on_the_command_line(self, tkt):
        put_actions(tkt, [{"name": "proj", "script": "return 'hi'"}])
        tkt.fails("jobs", "run", "proj", match="proj is a script action, which runs only in the browser")


@pytest.mark.usefixtures("with_actions")
class TestDraftActions:
    PROMPT = "urn:tkt:mcp:prompts:roles/planner/formalizer"

    def test_a_prompt_param_is_a_draft_said_to_tkt(self, tkt):
        put_actions(tkt, [{"name": "fz", "urn": "urn:tkt:ticket:*", "params": {"prompt": self.PROMPT}}])
        assert (
            "| fz | fz | player-play | ticket | - | draft: @tkt !%s |" % self.PROMPT
            in tkt.ok("jobs", "list").splitlines()
        )

    def test_a_draft_does_not_run_on_the_command_line(self, tkt):
        put_actions(tkt, [{"name": "fz", "urn": "urn:tkt:ticket:*", "params": {"prompt": self.PROMPT}}])
        id = tkt.new("target")
        tkt.fails("jobs", "run", "fz", id, match="fz is a draft action, which runs only in the browser")

    def test_a_draft_may_take_ticket_and_wiki_patterns_together(self, tkt):
        put_actions(
            tkt, [{"name": "fz", "urn": ["urn:tkt:ticket:*", "urn:tkt:wiki:*"], "params": {"prompt": self.PROMPT}}]
        )
        assert any(row.startswith("| fz | ") for row in tkt.ok("jobs", "list").splitlines())

    def test_a_job_action_takes_patterns_of_one_kind_or_several(self, tkt):
        put_actions(
            tkt,
            [
                {"name": "one", "urn": ["urn:tkt:wiki:a/*", "urn:tkt:wiki:b/*"], "command": ["true"]},
                {"name": "two", "urn": ["urn:tkt:ticket:*", "urn:tkt:wiki:*"], "command": ["true"]},
            ],
        )
        names = [row.split(" | ")[0] for row in listed(tkt.ok("jobs", "list"))]
        assert "one" in names and "two" in names

    @pytest.mark.parametrize(
        "record",
        [
            {"name": "fz", "params": {"prompt": "urn:tkt:mcp:prompts:roles/planner/formalizer"}},
            {"name": "fz", "urn": "urn:tkt:ticket:*", "params": {"prompt": "urn:tkt:ticket:abc"}},
        ],
    )
    def test_a_draft_needs_a_ticket_or_wiki_urn_and_a_prompt(self, tkt, record):
        put_actions(tkt, [record])
        assert not any(row.startswith("| fz | ") for row in tkt.ok("jobs", "list").splitlines())
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_script_is_a_form_that_posts_nowhere(self, tkt):
        id = tkt.new("target")
        put_actions(
            tkt, [{"name": "tick", "label": "Tick", "urn": "urn:tkt:ticket:*", "script": 'return "<" + ticket'}]
        )
        _, page = cgi(tkt, "/buttons", f"ticket={id}")
        assert (
            f'<form class="tkt-action-script" data-action-name="tick" data-scope="ticket" data-script="return &quot;&lt;&quot; + ticket"><input type="hidden" name="ticket" value="{id}">'
            '<button title="Tick"><img class="tkt-action-icon" src="https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline/player-play.svg" alt="" width="16" height="16">Tick</button></form>'
        ) in page

    def test_a_script_is_refused_by_the_run_page(self, tkt):
        put_actions(tkt, [{"name": "proj", "script": "return 'hi'"}])
        h, page = cgi(tkt, "/run/proj", body="ticket=")
        assert h["Status"] == "400" and "proj is a script action, which runs in the browser" in page

    def test_every_page_gets_the_script_runner(self, tkt):
        tkt.ok("init")
        assert "plugin/jobs/script.js" in config(tkt.db, "header")
