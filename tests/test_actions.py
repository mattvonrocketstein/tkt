# the actions plugin: tkt actions, its jobs, and the pages that start and show them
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
    TKT,
    cgi,
    config,
    install_plugins,
    names_this_tkt,
    no_git_path,
    run,
    template,
    tkt,
    wait_for,
)

pytestmark = [pytest.mark.integration, pytest.mark.skipif(shutil.which("jq") is None, reason="actions need jq")]


def actions_page(*actions):
    """The actions list, for put_actions."""
    return list(actions)


def put_actions(tkt, actions):
    """A .tkt.json beside the tracker holding these actions, with those the actions and harness plugins give switched
    off so a test sees only its own."""
    off = {
        "plugins": {
            "actions": {
                "actions": [
                    {"name": n, "enabled": False} for n in ("test-action", "clean-jobs", "tickets-clean", "ticket-split", "ticket-clean")
                ]
            },
            "harness": {"actions": [{"name": "ticket-elaborate", "enabled": False}]},
        }
    }
    (tkt.db.parent / ".tkt.json").write_text(json.dumps({"actions": list(actions), **off}, indent=2) + "\n")


@pytest.fixture
def with_actions(tkt):
    """The actions plugin, with the harness plugin it runs agents through, laid out in the tracker's own folder of plugins."""
    install_plugins(tkt.db.parent, "actions", "harness")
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

    def test_none_configured(self, tkt):
        (tkt.db.parent / ".tkt.json").unlink(missing_ok=True)
        r = tkt("actions", "list")
        # with no file there are still the actions the plugins themselves give
        assert r.stdout.splitlines() == [
            'test-action | Test Action | flask | project | - | for i in 1 2 3 4 5; do echo "test action: step $i"; sleep 1; done',
            "clean-jobs | Clean Jobs | archive | project | - | tkt actions clean --keep 0",
            "tickets-clean | Purge Closed | trash | project | - | tkt clean --force",
            "ticket-elaborate | Elaborate | sparkles | ticket | - | uvx: urn:tkt:src:plugin:harness:uvx/aql.py",
        ]
        assert "tkt init writes a starting one" in r.stderr

    def test_init_writes_a_default_with_clean_jobs(self, tkt):
        conf = tkt.db.parent / ".tkt" / "tkt.json"
        conf.unlink(missing_ok=True)
        assert "wrote " + str(conf) in tkt("init").stderr
        assert json.loads(conf.read_text()) == {"actions": []}
        r = tkt("actions", "list")
        assert "clean-jobs | Clean Jobs | archive | project | - | tkt actions clean --keep 0" in r.stdout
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
        out = tkt.ok("actions", "list")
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
                "comment": True,
                "command": ["echo", "hi", "{ticket}"],
            },
        )
        assert "hi | Say hi | hand-stop | ticket | comment | echo hi {ticket}" in tkt.ok("actions", "list")
        assert {
            "name": "hi",
            "label": "Say hi",
            "icon": "hand-stop",
            "scope": "ticket",
            "comment": True,
            "command": "echo hi {ticket}",
        } in json.loads(tkt.ok("actions", "list", "-f", "json"))

    def test_invalid_entries_are_skipped(self, tkt):
        self.put(
            tkt,
            {"name": "Bad Name", "command": ["true"]},
            {"name": "nocmd"},
            {"name": "empty", "command": []},
            {"name": "ok", "icon": "../x", "command": ["true"]},
        )
        rows = tkt.ok("actions", "list").splitlines()
        assert rows == ["ok | ok | - | project | - | true"]

    def test_invalid_json_says_so(self, tkt):
        (tkt.db.parent / ".tkt.json").write_text("{nope")
        r = tkt("actions", "list")
        # the broken file is ignored, and what the plugins themselves give is still there
        assert [row.split(" | ")[0] for row in r.stdout.splitlines()] == ["test-action", "clean-jobs", "tickets-clean", "ticket-elaborate"]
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
        r = tkt("actions", "list")
        assert "wiki | " not in r.stdout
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
        out = run("actions", "clean", "--keep", "2", db=tkt.db, cwd=tkt.cwd, extra={"TMPDIR": str(tmp_path)}).stdout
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
        assert "nothing to retire" in tkt.ok("actions", "clean", "--keep", "9")

    def test_clean_rejects_a_bad_count(self, tkt):
        assert "not a count" in tkt("actions", "clean", "--keep", "x").stderr

    def test_needs_jq(self, tkt, no_git_path):
        if os.environ.get("TKT_CMD"):
            pytest.skip("a distribution carries its own jq")
        # tkt runs under bash and the plugin under python3, both from the PATH, so the bare PATH keeps them, and only jq is missing
        (no_git_path / "bash").symlink_to(BASH)
        # a wrapper, not a link: the venv's python, which has libtkt, is a venv only when run from its own folder
        wrapper = no_git_path / "python3"
        wrapper.write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable)
        wrapper.chmod(0o755)
        r = run("actions", "list", db=tkt.db, path=no_git_path)
        assert r.returncode != 0 and "actions need jq" in r.stderr

    @pytest.mark.smoke
    def test_run_streams_the_log_and_fills_placeholders(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "show", "command": ["printf", "[%s]\\n", "an arg with spaces", "{ticket}", "{repo}"]})
        r = tkt("actions", "run", "show", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == ["[an arg with spaces]", f"[{id}]", f"[{tkt.db}]"]

    def test_a_string_command_is_a_line_of_bash_with_quoted_placeholders(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "sh", "command": "printf '[%s]\\n' {ticket} {repo} | sort && test -x {tkt} && echo ok"})
        r = tkt("actions", "run", "sh", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == sorted([f"[{id}]", f"[{tkt.db}]"]) + ["ok"]

    def test_a_string_command_takes_its_scope_from_the_placeholder_and_lists_as_written(self, tkt):
        self.put(tkt, {"name": "proj", "command": "make test"}, {"name": "tick", "command": "echo {ticket}"})
        rows = tkt.ok("actions", "list").splitlines()
        assert rows == [
            "proj | proj | - | project | - | make test",
            'tick | tick | - | ticket | - | echo "$TKT_TICKET"',
        ]

    def test_run_runs_from_the_tracker_directory(self, tkt):
        self.put(tkt, {"name": "pwd", "command": ["pwd", "-P"]})
        assert tkt.ok("actions", "run", "pwd").strip() == str(tkt.db.parent.resolve())

    def test_run_exits_with_the_actions_code(self, tkt):
        self.put(tkt, {"name": "three", "command": ["sh", "-c", "echo out; exit 3"]})
        r = tkt("actions", "run", "three")
        assert r.returncode == 3
        assert r.stdout == "out\n"
        assert "exit 3" in r.stderr

    def test_run_unknown_action_fails(self, tkt):
        tkt.fails("actions", "run", "nope", match="no action named nope")

    def test_comment_posts_the_result_to_the_ticket(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "say", "comment": True, "command": ["echo", "said it"]})
        tkt.ok("actions", "run", "say", id)
        shown = tkt.show(id)
        assert "action `say` exited 0" in shown and "said it" in shown

    def test_usage(self, tkt):
        r = tkt("actions")
        assert r.returncode == 2 and "tkt actions --help" in r.stderr
        r = tkt("actions", "run")
        assert r.returncode == 2 and "usage: tkt actions" in r.stderr

    def test_scope_is_inferred_from_the_ticket_placeholder(self, tkt):
        self.put(tkt, {"name": "proj", "command": ["true"]}, {"name": "tick", "command": ["echo", "id={ticket}"]})
        rows = tkt.ok("actions", "list").splitlines()
        assert rows == ["proj | proj | - | project | - | true", "tick | tick | - | ticket | - | echo id={ticket}"]

    def test_a_ticket_action_needs_a_ticket(self, tkt):
        self.put(tkt, {"name": "tick", "command": ["echo", "{ticket}"]})
        tkt.fails("actions", "run", "tick", match="tick is a ticket action")
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_project_action_takes_a_ticket_as_context(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "proj", "command": ["echo", "plain"]})
        assert tkt.ok("actions", "run", "proj", id) == "plain\n"
        [job] = self.jobs(tkt)
        assert (job / "ticket").read_text() == id

    def test_comment_without_a_ticket_says_it_was_not_posted(self, tkt):
        self.put(tkt, {"name": "proj", "comment": True, "command": ["true"]})
        r = tkt("actions", "run", "proj")
        assert r.returncode == 0 and "comment not posted: no ticket" in r.stderr

    def test_comment_posted_is_recorded(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "proj", "comment": True, "command": ["true"]})
        r = tkt("actions", "run", "proj", id)
        assert f"comment posted to {id}" in r.stderr
        [job] = self.jobs(tkt)
        assert "succeeded" in (job / "post.log").read_text() and "succeeded" not in (job / "log").read_text()

    def test_tkt_placeholder_is_this_script(self, tkt):
        self.put(tkt, {"name": "self", "command": ["echo", "{tkt}"]})
        assert names_this_tkt(tkt.ok("actions", "run", "self").strip())

    def test_plain_tkt_in_a_job_is_this_one(self, tkt):
        self.put(tkt, {"name": "which", "command": ["sh", "-c", "command -v tkt; tkt version"]})
        found, version = tkt.ok("actions", "run", "which").split("\n", 1)
        assert found == str(tkt.db.parent / ".tkt" / "ext" / "tkt") and names_this_tkt(found)
        assert "version" in json.loads(version)["tkt"]

    def test_tkt_inside_a_job_says_so(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "peek", "command": ["sh", "-c", "tkt show {ticket} 2>&1 >/dev/null"]})
        out = tkt.ok("actions", "run", "peek", id)
        [job] = self.jobs(tkt)
        assert f"running inside project action peek, job {job.name}" in out
        assert "running inside" not in tkt("show", id).stderr

    def test_job_records(self, tkt):
        self.put(tkt, {"name": "hi", "command": ["echo", "hi"]})
        tkt.ok("actions", "run", "hi")
        [job] = self.jobs(tkt)
        assert (job / "action").read_text() == "hi"
        assert (job / "exit").read_text().strip() == "0"
        assert (job / "log").read_text() == "hi\n"

    def test_a_plugin_action_fills_context_from_key_values(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": ["printf", "[%s]\\n", "{board}", "{size}"]})
        assert tkt.ok("actions", "run", "p", "board=deep end", "size=3").splitlines() == ["[deep end]", "[3]"]
        [job] = self.jobs(tkt)
        assert (job / "context").read_text() == "board=deep end\nsize=3\n"
        assert "\np | p | - | plugin | - | " in "\n" + tkt.ok("actions", "list")

    def test_a_plugin_string_command_gets_context_as_variables(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": 'echo {board} "$TKT_CTX_board"'})
        assert tkt.ok("actions", "run", "p", "board=a b").strip() == "a b a b"

    def test_a_plugin_string_command_leaves_bash_expansions_alone(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": "board=local; echo {board} ${board}"})
        assert tkt.ok("actions", "run", "p", "board=given").strip() == "given local"

    def test_a_plugin_action_takes_a_ticket_and_context(self, tkt):
        id = tkt.new("target")
        self.put(tkt, {"name": "p", "scope": "plugin", "command": ["echo", "{ticket}", "{board}"]})
        assert tkt.ok("actions", "run", "p", id, "board=x").strip() == f"{id} x"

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
        tkt.fails("actions", "run", "p", *args, match=match)
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_string_plugin_command_needs_its_context_too(self, tkt):
        self.put(tkt, {"name": "p", "scope": "plugin", "command": "echo {board}"})
        tkt.fails("actions", "run", "p", match="p needs context board")

    def test_only_a_plugin_action_takes_context(self, tkt):
        self.put(tkt, {"name": "proj", "command": ["true"]}, {"name": "tick", "command": ["echo", "{ticket}"]})
        tkt.fails("actions", "run", "proj", "board=a", match="proj is a project action, which takes no context")
        id = tkt.new("target")
        tkt.fails("actions", "run", "tick", id, "board=a", match="tick is a ticket action, which takes no context")

    def test_an_explicit_scope_wins_and_a_bad_one_drops_the_action(self, tkt):
        self.put(
            tkt,
            {"name": "t", "scope": "ticket", "command": ["true"]},
            {"name": "pr", "scope": "project", "command": ["echo", "{ticket}"]},
            {"name": "bad", "scope": "global", "command": ["true"]},
        )
        rows = tkt.ok("actions", "list").splitlines()
        assert rows == ["t | t | - | ticket | - | true", "pr | pr | - | project | - | echo {ticket}"]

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
        out = run("actions", "run", "env", id, "board=p", db=tkt.db, cwd=tkt.cwd, extra={"QUERY_STRING": "leak"}).stdout
        assert out.splitlines() == [f"env|{id}|{tkt.db}|p", "unset"]

    def test_comment_posting_that_fails_is_recorded(self, tkt):
        id = tkt.new("target")
        away = tkt.db.with_name(tkt.db.name + ".away")
        self.put(tkt, {"name": "break", "comment": True, "command": ["mv", "{repo}", str(away)]})
        try:
            r = tkt("actions", "run", "break", id)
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
        assert "retired 3 job(s)" in run("actions", "clean", db=tkt.db, cwd=tkt.cwd, extra=extra).stdout
        assert len(list(jobs.iterdir())) == 20
        assert "retired 15 job(s)" in run("actions", "clean", "--keep=5", db=tkt.db, cwd=tkt.cwd, extra=extra).stdout
        assert sorted(p.name for p in jobs.iterdir())[0] == "20260119-000000-x"

    def test_clean_spares_the_job_doing_the_cleaning(self, tkt, tmp_path):
        jobs = tkt.db.parent / ".tkt" / "jobs"
        self._finished(jobs, "20260101-000000-me", "20260102-000000-x")
        out = run(
            "actions",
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
        assert tkt("actions", "clean", *args).returncode != 0

    def test_list_takes_no_arguments(self, tkt):
        r = tkt("actions", "list", "extra")
        assert r.returncode == 2 and "usage: tkt actions" in r.stderr

    def test_help_is_rendered_from_json(self, tkt):
        out = tkt.ok("actions", "--help")
        assert out.startswith("tkt actions: ") and "\n  tkt actions run <name>" in out
        assert tkt("actions").returncode == 2


@pytest.mark.usefixtures("with_actions")
class TestActionsCgi:
    @pytest.fixture
    def ticket(self, tkt):
        id = tkt.new("target")
        put_actions(
            tkt,
            actions_page(
                {"name": "hi", "label": "Say <hi>", "comment": True, "command": ["echo", "hi", "{ticket}"]},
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
        assert h["Status"] == "303 See Other"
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
        _, page = cgi(tkt, f"/job/{job}")
        assert "500 lines" in page and f"/job/{job}?full=1" in page
        assert '<pre class="tkt-log-pre">301\n' in page and "\n300\n" not in page
        _, page = cgi(tkt, f"/job/{job}", "full=1")
        assert "<pre>1\n" in page and "500 lines" in page and "last 200" not in page

    def test_job_page_is_cards_linking_back(self, tkt, ticket):
        job = self.job_of(cgi(tkt, "/run/hi", body=f"ticket={ticket}")[0])
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        _, page = cgi(tkt, f"/job/{job}")
        assert 'class="tkt-card tkt-card-fields"' in page and 'class="tkt-card tkt-card-log tkt-card-frame tkt-log-ok"' in page
        assert 'class="tkt-fold"' in page and 'class="tkt-copy"' in page
        assert '<span class="tkt-job-chip" data-job=' in page and "&quot;state&quot;: &quot;exit 0&quot;" in page
        assert f'href="{ACTIONS_URL}?ticket={ticket}"' in page
        assert "Started:" in page and "Duration:" in page

    def test_ticket_actions_show_only_with_a_ticket(self, tkt, ticket):
        _, page = cgi(tkt)
        assert page.count("<button ") == 2 and ">Say" not in page
        assert "From a ticket&rsquo;s page: Say &lt;hi&gt;." in page
        _, page = cgi(tkt, "/buttons", "ticket=")
        assert page == ""
        _, page = cgi(tkt, "/buttons", f"ticket={ticket}")
        assert page.count("<button ") == 1 and ">Say" in page
        _, page = cgi(tkt, query=f"ticket={ticket}")
        assert page.count("<button ") == 3

    def test_a_ticket_action_refuses_no_ticket(self, tkt, ticket):
        h, page = cgi(tkt, "/run/hi", body="ticket=")
        assert h["Status"] == "400" and "ticket action" in page

    def test_a_ticket_action_runs_once_per_ticket(self, tkt, ticket):
        put_actions(
            tkt,
            actions_page(
                {"name": "wait", "command": ["sh", "-c", "sleep 30", "{ticket}"]},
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
        assert 'class="tkt-card tkt-card-report"' in page and '<table class="report">' in page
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

    def test_runs_under_the_system_bash(self, tkt, ticket):
        # fossil starts the script with an empty PATH, so env finds /bin/bash, which is 3.2 on macOS
        h, page = cgi(tkt, query=f"ticket={ticket}", shell="/bin/bash")
        assert h["Status"] == "200" and page.count("<button ") == 3

    def test_jobs_get_the_server_users_home_and_local_bin(self, tkt):
        put_actions(tkt, actions_page({"name": "env", "command": ["sh", "-c", "echo $HOME; echo $PATH"]}))
        job = cgi(tkt, "/run/env", body="ticket=")[0]["Location"].rsplit("/", 1)[1]
        wait_for((tkt.db.parent / ".tkt" / "jobs") / job / "exit")
        home, path = ((tkt.db.parent / ".tkt" / "jobs") / job / "log").read_text().splitlines()
        assert home == os.path.expanduser("~")
        assert path.split(":")[:2] == [str(tkt.db.parent / ".tkt" / "ext"), f"{home}/.local/bin"]

    def test_header_has_the_page_reload_toggle(self, tkt):
        header = config(tkt.db, "header")
        assert "function reloadToggle()" in header and "'Page Reload: '" in header
        assert (
            "function displayMenu()" in header and "['Zoom out','Zoom in','Page Reload','Toggle dark mode']" in header
        )

    def test_ticket_view_gets_the_button_row_script(self, tkt):
        tkt.ok("init")
        header = config(tkt.db, "header")
        assert '$current_page eq "tktview"' in header and 'src="$home/ext/tkt/plugin/actions/ticket.js" defer' in header
        assert "tkt-actions-row" not in config(tkt.db, "ticket-viewpage")

    def test_the_old_addresses_are_gone(self, tkt):
        for path in ("", "/buttons", "/run/hi", "/job/x"):
            h, _ = cgi(tkt, path, raw=True)
            assert h["Status"] == "404", path


@pytest.mark.usefixtures("with_actions")
class TestActionsServed:
    def test_serve_runs_tkt_as_ext_cgi(self, tkt):
        """The whole path through a real fossil server: its /ext reaches tkt, whose buttons start a job."""
        import socket
        import urllib.request

        id = tkt.new("target")
        put_actions(tkt, actions_page({"name": "hi", "label": "Hi", "command": ["echo", "served"]}))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        p = subprocess.Popen(
            [*TKT, "serve", f"port={port}"],
            cwd=tkt.cwd,
            env={**os.environ, "TKT_DB": str(tkt.db), "TKT_OPEN": "0"},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        base = f"http://localhost:{port}"
        try:
            for _ in range(100):
                with socket.socket() as s:
                    if s.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.1)
            assert names_this_tkt(tkt.db.parent / ".tkt" / "ext" / "tkt")
            page = urllib.request.urlopen(f"{base}{ACTIONS_URL}?ticket={id}").read().decode()
            assert "<title>" in page and '<button title="Hi">Hi</button>' in page
            req = urllib.request.Request(
                f"{base}{ACTIONS_URL}/run/hi", data=f"ticket={id}".encode(), headers={"Referer": f"{base}/tktview/{id}"}
            )
            with urllib.request.urlopen(req) as r:
                assert f"{ACTIONS_URL}/job/" in r.url
            [job] = (tkt.db.parent / ".tkt" / "jobs").iterdir()
            wait_for(job / "exit")
            assert (job / "log").read_text() == "served\n"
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
            actions=[{"name": "groom", "skill": ["groom"]}, {"name": "rev", "skill": ["review", "closely"]}],
        )
        out = tkt.ok("actions", "list")
        assert "groom | groom | - | ticket | - | claude -p /tkt {ticket} groom --allowedTools Bash(tkt:*)" in out
        assert "| claude -p /tkt {ticket} review closely --allowedTools" in out

    def test_skill_runs_the_agent_with_the_ticket(self, tkt):
        id = tkt.new("target")
        self.conf(tkt, agent=["printf", "[%s]\\n", "{prompt}"], actions=[{"name": "groom", "skill": ["groom"]}])
        r = tkt("actions", "run", "groom", id)
        assert f"[/tkt {id[:10]} groom]" in r.stdout

    def test_a_string_agent_gets_the_prompt_as_one_quoted_word(self, tkt):
        id = tkt.new("target")
        self.conf(
            tkt,
            agent="printf '[%s]\\n' {prompt} | cat",
            actions=[{"name": "odd", "skill": ["say", "$HOME", "`x`", 'a"b']}],
        )
        r = tkt("actions", "run", "odd", id)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == [f'[/tkt {id[:10]} say $HOME `x` a"b]']

    def test_without_an_agent_skill_actions_are_skipped(self, tkt):
        self.conf(tkt, actions=[{"name": "groom", "skill": ["groom"]}, {"name": "ok", "command": ["true"]}])
        out = tkt.ok("actions", "list")
        assert "ok | ok | " in out and "groom" not in out
        self.conf(tkt, agent=["claude", "-p"], actions=[{"name": "groom", "skill": ["groom"]}])
        assert "groom" not in tkt.ok("actions", "list")

    def test_command_wins_over_skill(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "both", "skill": ["groom"], "command": ["true"]}])
        assert "both | both | - | project | - | true" in tkt.ok("actions", "list")

    def test_a_prompt_action_gives_the_agent_its_own_text(self, tkt):
        self.conf(tkt, agent=["printf", "[%s]\\n", "{prompt}"], actions=[{"name": "ask", "prompt": "tidy the docs"}])
        assert "ask | ask | - | project | - | printf [%s]\\n tidy the docs" in tkt.ok("actions", "list")
        assert tkt.ok("actions", "run", "ask").splitlines() == ["[tidy the docs]"]

    def test_a_prompt_action_through_a_string_agent_is_one_quoted_word(self, tkt):
        self.conf(tkt, agent="printf '[%s]\\n' {prompt}", actions=[{"name": "ask", "prompt": 'say "$HOME" `x`'}])
        assert tkt.ok("actions", "run", "ask").splitlines() == ['[say "$HOME" `x`]']

    def test_an_at_prompt_reads_its_file_from_the_project(self, tkt):
        (tkt.db.parent / "ask.md").write_text("tidy the docs\n")
        self.conf(tkt, agent=["printf", "[%s]\\n", "{prompt}"], actions=[{"name": "ask", "prompt": "@ask.md"}])
        assert tkt.ok("actions", "run", "ask").splitlines() == ["[tidy the docs]"]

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
        assert tkt.ok("actions", "run", "a").splitlines() == ["[tidy the docs]"]
        assert tkt.ok("actions", "run", "b").splitlines() == ["[tidy the docs]"]

    def test_the_shipped_prompts_resolve(self, tkt):
        install_plugins(tkt.db.parent, "wiki")
        self.conf(tkt, agent=["printf", "[%.20s]\\n", "{prompt}"])
        assert "printf [%.20s]\\n Improve the wiki page {wiki_page}" in tkt.ok("actions", "list")

    def test_an_at_prompt_without_its_file_is_no_action(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "ask", "prompt": "@missing.md"}])
        r = tkt("actions", "list")
        assert not any(row.startswith("ask | ") for row in r.stdout.splitlines()) and "missing.md" in r.stderr

    def test_a_blank_prompt_is_no_action(self, tkt):
        self.conf(tkt, agent=self.AGENT, actions=[{"name": "ask", "prompt": "  "}])
        assert not any(row.startswith("ask | ") for row in tkt.ok("actions", "list").splitlines())


@pytest.mark.usefixtures("with_actions")
class TestScriptActions:
    def test_a_script_is_listed_and_scoped_by_the_word_ticket(self, tkt):
        put_actions(tkt, [{"name": "tick", "script": "return ticket"}, {"name": "proj", "script": "return 'hi'"}])
        rows = tkt.ok("actions", "list").splitlines()
        assert rows == [
            "tick | tick | - | ticket | - | js: return ticket",
            "proj | proj | - | project | - | js: return 'hi'",
        ]

    def test_a_command_wins_over_a_script(self, tkt):
        put_actions(tkt, [{"name": "both", "script": "return 1", "command": ["true"]}])
        assert "both | both | - | project | - | true" in tkt.ok("actions", "list")

    def test_a_script_does_not_run_on_the_command_line(self, tkt):
        put_actions(tkt, [{"name": "proj", "script": "return 'hi'"}])
        tkt.fails("actions", "run", "proj", match="proj is a script action, which runs only in the browser")
        assert not (tkt.db.parent / ".tkt" / "jobs").exists()

    def test_a_script_is_a_form_that_posts_nowhere(self, tkt):
        id = tkt.new("target")
        put_actions(tkt, [{"name": "tick", "label": "Tick", "script": 'return "<" + ticket'}])
        _, page = cgi(tkt, "/buttons", f"ticket={id}")
        assert (
            f'<form class="tkt-action-script" data-action-name="tick" data-script="return &quot;&lt;&quot; + ticket"><input type="hidden" name="ticket" value="{id}">'
            '<button title="Tick">Tick</button></form>'
        ) in page

    def test_a_script_is_refused_by_the_run_page(self, tkt):
        put_actions(tkt, [{"name": "proj", "script": "return 'hi'"}])
        h, page = cgi(tkt, "/run/proj", body="ticket=")
        assert h["Status"] == "400" and "proj is a script action, which runs in the browser" in page

    def test_every_page_gets_the_script_runner(self, tkt):
        tkt.ok("init")
        assert "plugin/actions/script.js" in config(tkt.db, "header")
