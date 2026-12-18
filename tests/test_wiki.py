# the wiki plugin: tkt wiki, and the pages its init seeds
import functools
import json
import os
import re
import shutil

import pytest

import subprocess
import sys

from test_tkt import PLUGINS, TKT, Tracker, install_plugins, run

pytestmark = pytest.mark.integration


@functools.cache
def self_exec():
    """The path a plugin execs as tkt with no shell: the script itself, or the launcher an omnibus names."""
    out = subprocess.run([*TKT, "exec-prefix", "tkt"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)[-1]


# a tracker initialized with the wiki plugin installed beside it, so init has seeded its pages
@pytest.fixture(scope="session")
def template(tmp_path_factory):
    root = tmp_path_factory.mktemp("wiki-template")
    install_plugins(root, "wiki")
    db = root / "tracker.fossil"
    r = run("init", db=db)
    assert r.returncode == 0, r.stderr
    return db


@pytest.fixture
def tkt(template, tmp_path):
    install_plugins(tmp_path, "wiki")
    db = tmp_path / "tracker.fossil"
    shutil.copy(template, db)
    return Tracker(db, tmp_path)


class TestWikiSeeding:
    def test_seeds_agent_home(self, tkt):
        home = tkt.ok("run", "wiki", "export", "agents/Home")
        assert "templates/SystemDiagrams" in home and "Keep pages current" in home
        assert "/uv/help/formatting.md" in home

    def test_without_the_plugin_tkt_has_no_wiki_verb(self, tmp_path):
        db = tmp_path / "tracker.fossil"
        assert run("init", db=db).returncode == 0
        r = run("wiki", "ls", db=db)
        if os.environ.get("TKT_CMD") and r.returncode == 0:
            pytest.skip("the tkt under test carries the wiki plugin itself")
        assert r.returncode != 0 and "unknown verb: wiki" in r.stderr

    def test_seeds_template_only_when_missing(self, tkt):
        def page():
            return tkt.ok("run", "wiki", "export", "templates/SystemDiagrams")

        assert "## Overview" in page() and "tkt:fill" not in page()
        term = tkt.ok("run", "wiki", "export", "templates/Lexicon")
        assert "## Avoid" in term
        style = tkt.ok("run", "wiki", "export", "templates/Style")
        assert "## Tooling" in style
        flows = tkt.ok("run", "wiki", "export", "templates/Workflows")
        assert "## Recover" in flows
        tkt.ok(
            "run",
            "wiki",
            "commit",
            "templates/SystemDiagrams",
            "-",
            "--mimetype",
            "text/x-markdown",
            input="# filled in\n",
        )
        tkt.ok("run", "wiki", "commit", "agents/Home", "-", "--mimetype", "text/x-markdown", input="# ours\n")
        tkt.ok("init")
        assert page().strip() == "# filled in"
        home = tkt.ok("run", "wiki", "export", "agents/Home")
        assert home.strip() == "# ours"


class TestWiki:
    def version(self, tkt, page):
        r = tkt("wiki", "show", page)
        assert r.returncode == 0, r.stderr
        return re.search(r"at version ([0-9a-f]{10})", r.stderr).group(1)

    @pytest.mark.smoke
    def test_put_creates_then_updates_and_show_prints_it(self, tkt):
        r = tkt("wiki", "put", "notes/Plan", input="# Plan\n\none\n")
        assert r.returncode == 0 and "created notes/Plan" in r.stderr
        assert tkt.ok("wiki", "show", "notes/Plan") == "# Plan\n\none\n"
        r = tkt("wiki", "put", "notes/Plan", input="# Plan\n\ntwo\n")
        assert "updated notes/Plan" in r.stderr
        assert "two" in tkt.ok("wiki", "show", "notes/Plan")

    def test_put_stores_markdown_and_skips_unchanged_text(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="# Plan\n")
        r = tkt("wiki", "put", "notes/Plan", input="# Plan\n")
        assert "unchanged" in r.stderr
        assert tkt.sql("select count(*) from event where type='w' and substr(comment,2)='notes/Plan';") == "1"
        uuid = tkt.sql(
            "select b.uuid from event e join blob b on b.rid=e.objid where e.type='w' and substr(e.comment,2)='notes/Plan';"
        )
        assert "N text/x-markdown" in tkt.ok("run", "artifact", uuid)

    def test_put_refuses_an_empty_body(self, tkt):
        tkt.fails("wiki", "put", "notes/Plan", input="  \n", match="tkt wiki rm")

    def test_put_rewrites_bare_ticket_hashes(self, tkt):
        id = tkt.new("linked")
        tkt.ok("wiki", "put", "notes/Plan", input=f"see [{id}]\n")
        assert f"[]({id})" in tkt.ok("wiki", "show", "notes/Plan")

    def test_base_refuses_a_stale_write(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        v = self.version(tkt, "notes/Plan")
        tkt.ok("wiki", "put", "notes/Plan", "--base", v, input="two\n")
        tkt.fails("wiki", "put", "notes/Plan", "--base", v, input="three\n", match="changed since version")
        tkt.fails("wiki", "rm", "notes/Plan", "--base", v, match="changed since version")
        assert "two" in tkt.ok("wiki", "show", "notes/Plan")

    def test_undo_writes_the_previous_text_back_and_keeps_history(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        tkt.fails("wiki", "undo", "notes/Plan", match="nothing to undo")
        tkt.ok("wiki", "put", "notes/Plan", input="two\n")
        tkt.ok("wiki", "undo", "notes/Plan")
        assert tkt.ok("wiki", "show", "notes/Plan") == "one\n"
        tkt.ok("wiki", "undo", "notes/Plan")
        assert tkt.ok("wiki", "show", "notes/Plan") == "two\n"
        assert len(tkt.ok("wiki", "history", "notes/Plan").splitlines()[2:]) == 4

    def test_undo_brings_back_a_removed_page(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        tkt.ok("wiki", "rm", "notes/Plan")
        tkt.ok("wiki", "undo", "notes/Plan")
        assert tkt.ok("wiki", "show", "notes/Plan") == "one\n"
        assert "| removed" in tkt.ok("wiki", "history", "notes/Plan")

    def test_undo_honors_base_and_agents_force(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        tkt.ok("wiki", "put", "notes/Plan", input="two\n")
        tkt.fails("wiki", "undo", "notes/Plan", "--base", "0000", match="changed since version")
        tkt.ok("wiki", "put", "agents/Home", "--force", input="# ours\n")
        tkt.fails("wiki", "undo", "agents/Home", match="--force")

    def test_show_version_prints_an_earlier_text(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        first = self.version(tkt, "notes/Plan")
        tkt.ok("wiki", "put", "notes/Plan", input="two\n")
        assert tkt.ok("wiki", "show", "notes/Plan", "--version", first) == "one\n"
        rows = json.loads(tkt.ok("wiki", "history", "-f", "json", "notes/Plan"))
        assert [r["version"] for r in rows][-1] == first
        tkt.fails("wiki", "show", "notes/Plan", "--version", "zz", match="not a version")

    def test_rm_hides_the_page_from_show_and_list(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="one\n")
        tkt.ok("wiki", "rm", "notes/Plan")
        tkt.fails("wiki", "show", "notes/Plan", match="no wiki page")
        assert "notes/Plan" not in tkt.ok("wiki", "list")
        tkt.fails("wiki", "rm", "notes/Plan", match="no wiki page")
        tkt.ok("wiki", "put", "notes/Plan", input="back\n")
        assert "back" in tkt.ok("wiki", "show", "notes/Plan")

    def test_list_filters_by_prefix(self, tkt):
        tkt.ok("wiki", "put", "notes/Plan", input="x\n")
        tkt.ok("wiki", "put", "notesy", input="x\n")
        out = tkt.ok("wiki", "list", "notes")
        assert out.splitlines()[2].startswith("| notes/Plan | ") and "notesy" not in out and "templates/" not in out
        assert "\n| templates/Style | " in tkt.ok("wiki", "list")

    def test_archive_lists_then_cleans_only_what_is_under_archive(self, tkt):
        for page in ("Archive/Plan-1", "Archive/notes/Old-2", "Archived", "notes/Plan"):
            tkt.ok("wiki", "put", page, input="x\n")
        held = ["Archive/notes/Old-2", "Archive/Plan-1"]
        assert [r["page"] for r in json.loads(tkt.ok("wiki", "archive", "ls", "--json"))] == held
        assert tkt.ok("wiki", "archive") == tkt.ok("wiki", "archive", "ls")
        assert [r["page"] for r in json.loads(tkt.ok("wiki", "archive", "clean", "--json"))] == held
        assert json.loads(tkt.ok("wiki", "archive", "ls", "--json")) == []
        listed = tkt.ok("wiki", "list")
        assert "\n| Archived | " in listed and "\n| notes/Plan | " in listed and "| Archive/" not in listed

    def test_copy_starts_a_page_from_a_template(self, tkt):
        tkt.ok("wiki", "copy", "templates/Style", "Style")
        assert tkt.ok("wiki", "show", "Style") == tkt.ok("wiki", "show", "templates/Style")
        assert tkt.ok("wiki", "meta", "Style", "template").strip() == "templates/Style"
        tkt.fails("wiki", "copy", "templates/Style", "Style", match="already exists")
        tkt.fails("wiki", "copy", "templates/Nope", "Nope", match="no wiki page")
        tkt.fails("wiki", "cp", "Style", "Style2", match="not a template")
        tkt.ok("wiki", "cp", "Style", "Style2", "--force")
        assert tkt.ok("wiki", "get", "Style2") == tkt.ok("wiki", "show", "Style")
        assert "\n| Style2 | " in tkt.ok("wiki", "ls")

    def test_mv_renames_a_page_and_retires_the_old_name(self, tkt):
        tkt.ok("wiki", "copy", "templates/Style", "Style")
        text = tkt.ok("wiki", "show", "Style")
        tkt.ok("wiki", "tag", "Style", "guide", "draft")
        tkt.fails("wiki", "mv", "Nope", "Other", match="no wiki page")
        tkt.fails("wiki", "mv", "Style", "templates/Style", match="already exists")
        tkt.fails("wiki", "mv", "Style", "agents/Style", match="--force")
        tkt.fails("wiki", "mv", "Style", "House", "--base", "0000", match="changed since")
        tkt.ok("wiki", "mv", "Style", "House")
        assert tkt.ok("wiki", "show", "House") == text
        assert "guide draft" in tkt.ok("wiki", "tags", "House")
        tkt.fails("wiki", "show", "Style", match="no wiki page")
        listed = tkt.ok("wiki", "ls")
        assert "\n| House | " in listed and "\n| Style | " not in listed
        assert tkt.ok("wiki", "history", "Style")

    def test_each_seeded_template_has_a_guide_for_every_section(self, tkt):
        for name in ("Lexicon", "Style", "SystemDiagrams", "Workflows"):
            heads = re.findall(r"^## (.+)$", tkt.ok("wiki", "template", name), re.M)
            guide = re.findall(r"^## (.+)$", tkt.ok("wiki", "template", name, "--guide"), re.M)
            assert [h for h in heads if h != "Conventions"] == guide, name
        tkt.ok("wiki", "put", "templates/Bare", input="# Bare\n")
        tkt.fails("wiki", "template", "Bare", "--guide", match="has no guide")

    def test_templates_lists_and_shows_by_name(self, tkt):
        names = [line[2:].split(" | ")[0] for line in tkt.ok("wiki", "templates").splitlines()[2:]]
        assert {"Lexicon", "Style", "SystemDiagrams", "Workflows"} <= set(names)
        assert tkt.ok("wiki", "template", "Style") == tkt.ok("wiki", "template", "templates/Style")
        tkt.fails("wiki", "template", "Nope", match="no template Nope")

    def test_template_new_fills_vars_and_marks_its_source(self, tkt):
        tkt.ok("wiki", "put", "templates/Card", input="# {{title}}\n\nby {{ who }}, {{left}}\n")
        r = tkt("wiki", "template-new", "Card", "notes/Card", "title=Plan", "who=bot")
        assert r.returncode == 0 and "unfilled vars: left" in r.stderr
        v = self.version(tkt, "templates/Card")
        made = tkt.ok("wiki", "show", "notes/Card")
        assert made == "# Plan\n\nby bot, {{left}}\n"
        meta = json.loads(tkt.ok("wiki", "meta", "notes/Card"))
        assert meta == {"template": "templates/Card"}
        assert json.loads(tkt.ok("wiki", "template-status", "notes/Card", "-f", "json"))[0]["version"] == v
        tkt.fails("wiki", "template-new", "Card", "notes/Card", match="already exists")
        tkt.fails("wiki", "template-new", "Card", "notes/X", match="singleton")
        tkt.ok("wiki", "meta-set", "templates/Card", "singleton=false")
        tkt.fails("wiki", "template-new", "Card", "notes/X", "bad", match="not a var=value")
        tkt.fails("wiki", "template-new", "Card", "agents/X", match="--force")

    def test_template_status_tracks_filling_and_drift(self, tkt):
        def status():
            return json.loads(tkt.ok("wiki", "template-status", "Lexicon", "-f", "json"))[0]

        tkt.ok("wiki", "template-new", "Lexicon", "Lexicon")
        assert status()["state"] == "unfilled" and not status()["drifted"]
        assert status()["left"] == 4
        tkt.ok("wiki", "put", "Lexicon", input="# Lexicon\n\n## Domain\n\n## System\n\ndone\n")
        assert status()["state"] == "partial" and status()["sections"] == ["## Domain"]
        tkt.ok("wiki", "put", "Lexicon", input="# Lexicon\n\ndone\n")
        assert status()["state"] == "filled"
        tkt.ok("wiki", "put", "templates/Lexicon", input="# changed\n")
        assert status()["drifted"]
        tkt.ok("wiki", "put", "notes/Plan", input="x\n")
        tkt.fails("wiki", "template-status", "notes/Plan", match="names no template")

    def test_template_status_reads_an_older_pages_comment(self, tkt):
        v = self.version(tkt, "templates/Style")
        tkt.ok("wiki", "put", "Old", input=f"<!-- tkt:template templates/Style@{v} -->\n# Old\n")
        got = json.loads(tkt.ok("wiki", "template-status", "Old", "-f", "json"))[0]
        assert got["template"] == "templates/Style" and got["version"] == v

    def test_meta_set_get_and_rm(self, tkt):
        tkt.fails("wiki", "meta-set", "notes/A", "k=v", match="no wiki page")
        tkt.ok("wiki", "put", "notes/A", input="# A\n")
        assert json.loads(tkt.ok("wiki", "meta", "notes/A")) == {}
        got = json.loads(tkt.ok("wiki", "meta-set", "notes/A", "owner=bot", "n=3", 'tags=["a","b"]', "on=true"))
        assert got == {"owner": "bot", "n": 3, "tags": ["a", "b"], "on": True}
        assert tkt.ok("wiki", "meta", "notes/A", "owner").strip() == "bot"
        assert json.loads(tkt.ok("wiki", "meta", "notes/A", "tags")) == ["a", "b"]
        tkt.fails("wiki", "meta", "notes/A", "nope", match="no metadata key nope")
        tkt.fails("wiki", "meta-set", "notes/A", "bad key=x", match="not a metadata key")
        tkt.fails("wiki", "meta-set", "notes/A", "novalue", match="not a key=value")
        assert json.loads(tkt.ok("wiki", "meta-rm", "notes/A", "n", "on")) == {"owner": "bot", "tags": ["a", "b"]}
        assert json.loads(tkt.ok("wiki", "meta-set", "notes/A", input='{"x": 1}')) == {"x": 1}
        tkt.fails("wiki", "meta-set", "notes/A", input="[1]", match="json object")
        assert json.loads(tkt.ok("wiki", "meta-rm", "notes/A")) == {}

    def test_meta_outlives_edits_and_follows_mv(self, tkt):
        tkt.ok("wiki", "put", "notes/A", input="# A\n")
        tkt.ok("wiki", "meta-set", "notes/A", "owner=bot")
        tkt.ok("wiki", "put", "notes/A", input="# A2\n")
        assert tkt.ok("wiki", "show", "notes/A") == "# A2\n"
        tkt.ok("wiki", "mv", "notes/A", "notes/B")
        assert json.loads(tkt.ok("wiki", "meta", "notes/B")) == {"owner": "bot", "renamed_from": "notes/A"}
        assert json.loads(tkt.ok("wiki", "meta", "notes/A")) == {}

    def test_link_sets_parent_and_children_and_follows_mv(self, tkt):
        for p in ("P", "Q", "C", "D"):
            tkt.ok("wiki", "put", p, input="# %s\n" % p)
        tkt.fails("wiki", "link", "P", "Nope", match="no wiki page")
        tkt.fails("wiki", "link", "P", "P", match="its own child")
        tkt.ok("wiki", "link", "P", "C")
        assert json.loads(tkt.ok("wiki", "link", "P", "D")) == {"children": ["C", "D"]}
        assert json.loads(tkt.ok("wiki", "link", "P", "C")) == {"children": ["D", "C"]}
        assert json.loads(tkt.ok("wiki", "meta", "C")) == {"parent": "P"}
        tkt.ok("wiki", "link", "Q", "C")
        assert json.loads(tkt.ok("wiki", "meta", "P")) == {"children": ["D"]}
        assert json.loads(tkt.ok("wiki", "meta", "Q")) == {"children": ["C"]}
        tkt.ok("wiki", "mv", "C", "C2")
        tkt.ok("wiki", "mv", "P", "P2")
        assert json.loads(tkt.ok("wiki", "meta", "Q")) == {"children": ["C2"]}
        assert json.loads(tkt.ok("wiki", "meta", "D")) == {"parent": "P2"}
        assert json.loads(tkt.ok("wiki", "unlink", "C2")) == {"renamed_from": "C"}
        assert json.loads(tkt.ok("wiki", "meta", "Q")) == {"children": []}

    def test_clone_copies_a_page_beside_itself_naming_it_the_template(self, tkt):
        tkt.ok("wiki", "put", "Top", input="# Top\n")
        tkt.ok("wiki", "put", "Top/A", input="# A\n")
        assert tkt.ok("wiki", "clone", "Top/A").strip() == "Top/A-1"
        assert tkt.ok("wiki", "show", "Top/A-1") == "# A\n"
        assert json.loads(tkt.ok("wiki", "meta", "Top/A-1")) == {"template": "Top/A", "parent": "Top"}
        assert "children" not in json.loads(tkt.ok("wiki", "meta", "Top/A"))
        assert json.loads(tkt.ok("wiki", "meta", "Top"))["children"] == ["Top/A", "Top/A-1"]
        tkt.ok("wiki", "rm", "Top/A-1")
        assert tkt.ok("wiki", "clone", "Top/A").strip() == "Top/A-2"
        status = json.loads(tkt.ok("wiki", "template-status", "Top/A-2", "-f", "json"))[0]
        assert (status["template"], status["state"]) == ("Top/A", "unfilled")
        tkt.fails("wiki", "clone", "Nope", match="no wiki page")

    def test_tags_live_in_the_metadata_and_outlive_edits(self, tkt):
        tkt.ok("wiki", "put", "notes/A", input="# A\n")
        tkt.fails("wiki", "tag", "notes/A", match="--clear")
        tkt.ok("wiki", "tag", "notes/A", "guide", "draft")
        tkt.ok("wiki", "put", "notes/A", input="# A2\n")
        assert json.loads(tkt.ok("wiki", "meta", "notes/A", "tags")) == ["guide", "draft"]
        assert "| notes/A | guide draft |" in tkt.ok("wiki", "tags").splitlines()
        tkt.ok("wiki", "tag", "notes/A", "--clear")
        assert json.loads(tkt.ok("wiki", "meta", "notes/A")) == {}
        assert not [line for line in tkt.ok("wiki", "tags").splitlines() if line.startswith("notes/")]

    def test_a_new_page_is_linked_as_its_name_implies(self, tkt):
        tkt.ok("wiki", "put", "Top/A", input="# A\n")
        tkt.ok("wiki", "put", "Top/A/Deep", input="# Deep\n")
        assert json.loads(tkt.ok("wiki", "meta", "Top/A/Deep")) == {"parent": "Top/A"}
        tkt.ok("wiki", "put", "Top", input="# Top\n")
        assert json.loads(tkt.ok("wiki", "meta", "Top")) == {"children": ["Top/A"]}
        assert json.loads(tkt.ok("wiki", "meta", "Top/A")) == {"parent": "Top", "children": ["Top/A/Deep"]}

    def test_meta_migrate_moves_the_comment_into_metadata(self, tkt):
        tkt.ok("wiki", "put", "Old", input="<!-- tkt:template templates/Style@f18c117efe -->\n# Old\n")
        tkt.ok("wiki", "put", "Old/Part", input="# Part\n")
        tkt.ok("wiki", "unlink", "Old/Part")
        assert json.loads(tkt.ok("wiki", "meta-migrate")) == ["Old", "Old/Part"]
        assert tkt.ok("wiki", "show", "Old") == "# Old\n"
        assert json.loads(tkt.ok("wiki", "meta", "Old")) == {"template": "templates/Style", "children": ["Old/Part"]}
        assert json.loads(tkt.ok("wiki", "meta", "Old/Part")) == {"parent": "Old"}
        assert json.loads(tkt.ok("wiki", "meta-migrate")) == []

    def test_agents_pages_need_force(self, tkt):
        tkt.fails("wiki", "put", "agents/Home", input="x\n", match="--force")
        tkt.fails("wiki", "rm", "agents/Home", match="--force")
        tkt.fails("wiki", "copy", "templates/Style", "agents/Style", match="--force")
        tkt.ok("wiki", "put", "agents/Home", "--force", input="# ours\n")
        assert tkt.ok("wiki", "show", "agents/Home") == "# ours\n"

    def lexicon(self, tkt):
        tkt.ok("wiki", "copy", "templates/Lexicon", "Lexicon")
        return tkt.ok("wiki", "show", "Lexicon")

    def test_lex_lists_each_tables_rows_with_the_pages_version(self, tkt):
        self.lexicon(tkt)
        assert tkt.ok("wiki", "lex") == ""
        tkt.ok("wiki", "lex-set", "Domain", "example", "one or two sentences", "`Example`")
        r = tkt("wiki", "lex")
        assert r.stdout.splitlines()[2:] == ["| Domain | example | one or two sentences |"]
        v = re.search(r"at version ([0-9a-f]{10}); lex-set and lex-rm take it as --base", r.stderr).group(1)
        rows = json.loads(tkt.ok("wiki", "lex", "-f", "json"))
        assert rows == [
            {
                "section": "Domain",
                "term": "example",
                "meaning": "one or two sentences",
                "in-code": "`Example`",
                "version": v,
            }
        ]
        assert tkt.ok("wiki", "lex", "--section", "System") == ""
        tkt.fails("wiki", "lex", "--section", "Conventions", match="no table under Conventions")

    def test_lex_set_adds_sorted_rows_and_leaves_the_rest_of_the_page(self, tkt):
        before = self.lexicon(tkt)
        tkt.ok("wiki", "lex-set", "Domain", "widget", "a | b", "`Widget`")
        tkt.ok("wiki", "lex-set", "Domain", "apple", "fruit")
        after = tkt.ok("wiki", "show", "Lexicon")
        assert after == before.replace(
            "| Term | Meaning | In code |\n| --- | --- | --- |\n",
            "| Term | Meaning | In code |\n| --- | --- | --- |\n| apple | fruit |  |\n| widget | a \\| b | `Widget` |\n",
            1,
        )
        assert json.loads(tkt.ok("wiki", "lex", "Widget", "-f", "json"))[0]["meaning"] == "a | b"

    def test_lex_set_replaces_a_row_and_skips_an_unchanged_one(self, tkt):
        self.lexicon(tkt)
        tkt.ok("wiki", "lex-set", "Domain", "example", "old")
        tkt.ok("wiki", "lex-set", "Domain", "example", "new meaning")
        assert "| example | new meaning |  |" in tkt.ok("wiki", "show", "Lexicon")
        r = tkt("wiki", "lex-set", "Domain", "example", "new meaning")
        assert r.returncode == 0 and "nothing changed" in r.stderr

    def test_each_lex_write_prints_the_base_for_the_next(self, tkt):
        self.lexicon(tkt)
        v = self.version(tkt, "Lexicon")
        v = tkt.ok("wiki", "lex-set", "Domain", "a", "x", "--base", v).strip()
        v = tkt.ok("wiki", "lex-set", "Domain", "b", "y", "--base", v).strip()
        assert v == self.version(tkt, "Lexicon")
        assert tkt.ok("wiki", "lex-rm", "Domain", "a", "--base", v).strip() == self.version(tkt, "Lexicon")

    def test_a_section_with_no_table_takes_the_columns_above(self, tkt):
        tkt.ok("wiki", "put", "notes/Terms", input="## A\n\n| K | V |\n| --- | --- |\n\n## B\n\nwords\n")
        tkt.ok("wiki", "lex-set", "B", "k", "v", "--page", "notes/Terms")
        assert tkt.ok("wiki", "lex", "--section", "B", "--page", "notes/Terms").splitlines()[2:] == ["| B | k | v |"]
        assert "words\n\n| K | V |\n| --- | --- |\n| k | v |" in tkt.ok("wiki", "show", "notes/Terms")

    def test_lex_rm_removes_a_row(self, tkt):
        self.lexicon(tkt)
        tkt.ok("wiki", "lex-set", "Domain", "example", "x")
        tkt.ok("wiki", "lex-rm", "Domain", "example")
        assert tkt.ok("wiki", "lex") == ""
        tkt.fails("wiki", "lex-rm", "Domain", "example", match="no term example")
        tkt.fails("wiki", "lex", "example", match="no term example")

    def test_lex_writes_check_base_columns_and_sections(self, tkt):
        self.lexicon(tkt)
        v = self.version(tkt, "Lexicon")
        tkt.ok("wiki", "lex-set", "Domain", "a", "--base", v)
        tkt.fails("wiki", "lex-set", "Domain", "b", "--base", v, match="changed since version")
        tkt.fails("wiki", "lex-rm", "Domain", "a", "--base", v, match="changed since version")
        tkt.fails("wiki", "lex-set", "Avoid", "x", "a", "b", "c", match="takes 2 values")
        tkt.fails("wiki", "lex-set", "Nope", "x", match="no section Nope")
        tkt.fails("wiki", "lex", "--page", "Missing", match="no wiki page")
        assert tkt("wiki", "terms").returncode == 2

    def rpc(self, tkt, *args, params=None):
        return self.py(tkt, str(PLUGINS / "wiki" / "rpc.py"), *args, params=params)

    def py(self, tkt, *args, params=None):
        """The test venv's python run on args, beside the tracker, with libtkt finding this checkout's plugins."""
        env = dict(
            os.environ, TKT_SELF=self_exec(), TKT_PLUGIN_DIR=str(PLUGINS / "wiki"), TKT_PLUGIN_ROOTS=str(PLUGINS)
        )
        env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
        if tkt is not None:
            env["TKT_DB"] = str(tkt.db)
        return subprocess.run(
            [sys.executable, *args],
            cwd=tkt.cwd if tkt is not None else None,
            input=json.dumps(params or {}),
            capture_output=True,
            text=True,
            env=env,
        )

    def test_rpc_describes_its_methods_and_which_write(self, tkt):
        methods = {m["method"]: m for m in json.loads(self.rpc(tkt, "--describe").stdout)}
        want = {"show", "put", "lex", "lex_set", "templates", "template_new", "template_status"}
        assert want <= set(methods)
        assert methods["show"]["read"] and not methods["put"]["read"] and not methods["lex_set"]["read"]
        assert methods["put"]["params"]["required"] == ["page", "text"]
        assert methods["lex_set"]["params"]["properties"]["values"]["type"] == "array"

    def test_rpc_put_and_show_carry_text_and_version(self, tkt):
        r = self.rpc(tkt, "put", params={"page": "notes/A", "text": "# A\n"})
        assert r.returncode == 0, r.stderr
        v = json.loads(r.stdout)["version"]
        assert json.loads(self.rpc(tkt, "show", params={"page": "notes/A"}).stdout) == {
            "page": "notes/A",
            "version": v,
            "text": "# A",
        }
        self.rpc(tkt, "put", params={"page": "notes/A", "text": "# B", "base": v})
        r = self.rpc(tkt, "put", params={"page": "notes/A", "text": "# C", "base": v})
        assert r.returncode == 1 and "changed since version" in r.stderr

    def test_rpc_lex_and_template_methods(self, tkt):
        assert self.rpc(tkt, "template_new", params={"name": "Lexicon", "page": "Lexicon"}).returncode == 0
        r = self.rpc(tkt, "lex_set", params={"section": "Domain", "name": "rpc", "values": ["a call", "`rpc.py`"]})
        assert r.returncode == 0, r.stderr
        found = json.loads(self.rpc(tkt, "lex", params={"name": "rpc"}).stdout)[0]
        assert found["in-code"] == "`rpc.py`" and found["version"] == json.loads(r.stdout)
        assert json.loads(self.rpc(tkt, "template_status", params={"page": "Lexicon"}).stdout)[0]["state"] == "partial"
        assert self.rpc(tkt, "nope").returncode == 2

    def test_rpc_meta_methods(self, tkt):
        methods = {m["method"]: m for m in json.loads(self.rpc(tkt, "--describe").stdout)}
        assert methods["meta"]["read"] and not methods["meta_set"]["read"] and not methods["meta_rm"]["read"]
        assert methods["meta_set"]["params"]["properties"]["meta"]["type"] == "object"
        self.rpc(tkt, "put", params={"page": "notes/A", "text": "# A"})
        r = self.rpc(tkt, "meta_set", params={"page": "notes/A", "meta": {"owner": "bot", "n": [1, 2]}})
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout) == {"owner": "bot", "n": [1, 2]}
        assert json.loads(self.rpc(tkt, "meta", params={"page": "notes/A", "key": "n"}).stdout) == [1, 2]
        r = self.rpc(tkt, "meta_rm", params={"page": "notes/A", "keys": ["n"]})
        assert json.loads(r.stdout) == {"owner": "bot"}

    def test_rejects_bad_names_and_usage(self, tkt):
        tkt.fails("wiki", "put", "branch/trunk", input="x\n", match="reserves")
        tkt.fails("wiki", "put", "/lead", input="x\n", match="bad page name")
        tkt.fails("wiki", "show", match="usage: tkt wiki")
        tkt.fails("wiki", "put", "x", "--bogus", input="x\n", match="usage: tkt wiki")
        tkt.fails("wiki", match="tkt wiki --help")
        assert tkt.ok("wiki", "help").startswith("tkt wiki: ")
        assert tkt("wiki", "bogus").returncode == 2
