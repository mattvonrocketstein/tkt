# urns as units: the grammar in python and quickjs, the kinds, irc channels, primary sources and dataclass urns
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_harness import DIAGRAMMER, configured, harness, no_tracker, shows  # noqa: F401

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = json.loads((ROOT / "tests" / "fixtures" / "urn.json").read_text())
KINDS = EXAMPLES["kinds"]


@pytest.fixture
def urn():
    from libtkt import urn

    return urn


@pytest.fixture
def plugins(monkeypatch):
    """Sets the merged config's plugins for one test."""
    import libtkt

    def put(**given):
        monkeypatch.setattr(libtkt, "_config", {"plugins": given})

    return put


class TestGrammar:
    @pytest.mark.parametrize("case", EXAMPLES["parse"], ids=lambda c: c["text"])
    def test_each_example_parses_as_it_says(self, urn, case):
        if case.get("none"):
            with pytest.raises(ValueError):
                urn.Urn.parse(case["text"], KINDS)
            return
        found = urn.Urn.parse(case["text"], KINDS)
        assert (found.kind, found.id, found.view, found.params, str(found)) == (
            case["kind"],
            case["id"],
            case["view"],
            case.get("params", {}),
            case["canonical"],
        )

    @pytest.mark.parametrize("case", EXAMPLES["find"], ids=lambda c: c["text"])
    def test_free_text_gives_the_urns_it_holds(self, urn, case):
        assert [str(u) for u in urn.Urn.find(case["text"], KINDS)] == case["found"]

    @pytest.mark.parametrize("case", EXAMPLES["encode"], ids=lambda c: c["canonical"])
    def test_a_urn_encodes_to_its_canonical_form(self, urn, case):
        assert str(urn.Urn(case["kind"], case["id"], case["view"])) == case["canonical"]

    @pytest.mark.parametrize("group", EXAMPLES["same"], ids=lambda g: g[0])
    def test_every_form_and_view_names_the_same_thing(self, urn, group):
        assert len({urn.Urn.parse(t, KINDS) for t in group}) == 1
        assert {str(urn.Urn.parse(t, KINDS).identity) for t in group} == {group[0]}

    @pytest.mark.parametrize("pair", EXAMPLES["differ"], ids=lambda p: " ".join(p))
    def test_kind_and_id_tell_urns_apart(self, urn, pair):
        assert urn.Urn.parse(pair[0], KINDS) != urn.Urn.parse(pair[1], KINDS)

    @pytest.mark.parametrize("case", EXAMPLES["json"], ids=lambda c: json.dumps(c["from"]))
    def test_a_urn_loads_from_its_string_or_json_and_back(self, urn, harness, case):  # noqa: F811
        if case.get("none"):
            with pytest.raises(ValueError):
                urn.Urn.load(case["from"], KINDS)
            return
        u = urn.Urn.load(case["from"], KINDS)
        assert u.to_json() == case["json"]
        assert str(urn.Urn.load(u.to_json())) == str(urn.Urn.load(str(u))) == case["json"]["urn"]
        assert urn.Urn.from_json(case["json"]) == u and urn.Urn.load(u) is not u

    def test_a_kinds_class_loads_only_its_own_kind(self, urn):
        assert type(urn.Src.load({"urn": "github:o/r:a.md"}, KINDS)) is urn.Src
        with pytest.raises(ValueError):
            urn.Src.load("ticket:abc", KINDS)

    @pytest.mark.parametrize("case", [c for c in EXAMPLES["parse"] if not c.get("none")], ids=lambda c: c["text"])
    def test_the_urn_schema_takes_the_text_of_each_urn_that_parses(self, urn, case):
        schema = urn.Urn.json_schema()
        assert re.search(schema["anyOf"][0]["pattern"], case["text"])
        assert schema["anyOf"][1]["required"] == ["urn"]

    def test_the_urn_schema_holds_a_shaped_kind_to_its_shape(self, urn):
        pattern = urn.Urn.json_schema()["anyOf"][0]["pattern"]
        texts = ("src:git::a.py", "src:git:a.py", "wiki:X", "srcx:y", "src:git:@abc", "urn:tkt:src:a.py", "urn:x")
        assert [bool(re.search(pattern, t)) for t in texts] == [True, True, True, True, False, False, False]

    def test_a_kinds_schema_takes_only_that_kind_and_its_short_forms(self, urn):
        schema = urn.Src.json_schema()
        pattern, props = schema["anyOf"][0]["pattern"], schema["anyOf"][1]["properties"]
        texts = ("src:git::a", "urn:tkt:github:o/r:a", "src:git:a.py", "ticket:a", "a.py", "src:git:@abc")
        assert [bool(re.search(pattern, t)) for t in texts] == [True, True, True, False, False, False]
        assert (props["kind"]["enum"], props["provider"]["enum"]) == (["src"], ["git", "github", "plugin", "fs"])
        assert set(props) >= {"urn", "meta", "path", "ref"}

    def test_a_dataclass_gives_a_urn_field_as_its_string(self, urn):
        import libtkt

        @libtkt.dataclass(frozen=True)
        class Pin:
            at: object = None
            seen: list = ()

        made = Pin(at=urn.Urn("ticket", "abc"), seen=[urn.Urn.load("github:o/r:a.md", KINDS)])
        assert made.to_json() == {"at": "urn:tkt:ticket:abc", "seen": ["urn:tkt:src:github:o/r:a.md"]}
        assert urn.Urn.load(Pin.from_json(made.to_json()).at) == made.at

    def test_the_js_module_reads_the_same_examples(self):
        qjs = [shutil.which("qjs"), "--std"] if shutil.which("qjs") else ["sh", shutil.which("amk"), "--js"]
        if not qjs[-2]:
            pytest.skip("neither qjs nor amk on the PATH")
        check = [*qjs, str(ROOT / "tests" / "urn_check.js"), str(ROOT / "plugins" / "ui" / "web" / "urn.js")]
        ran = subprocess.run([*check, str(ROOT / "tests" / "fixtures" / "urn.json")], capture_output=True, text=True)
        assert (ran.returncode, ran.stderr) == (0, "")

    def test_the_js_module_finds_the_elements_standing_for_a_urn(self):
        qjs = [shutil.which("qjs"), "--std"] if shutil.which("qjs") else ["sh", shutil.which("amk"), "--js"]
        if not qjs[-2]:
            pytest.skip("neither qjs nor amk on the PATH")
        check = [*qjs, str(ROOT / "tests" / "urn_elements_check.js"), str(ROOT / "plugins" / "ui" / "web" / "urn.js")]
        ran = subprocess.run(check, capture_output=True, text=True)
        assert (ran.returncode, ran.stderr) == (0, "")


class TestKinds:
    def test_a_kind_is_its_plugins_name_unless_its_config_gives_one(self, urn, plugins):
        plugins(session={"kind": "irc"}, ircd={}, plugman={"kind": "plugin"}, wiki={})
        assert {"ticket", "irc", "plugin", "wiki"} <= urn.kinds()
        assert not {"session", "plugman"} & urn.kinds()
        owners = {k: urn.Urn(k, "x").plugin for k in ("irc", "plugin", "wiki", "plugman", "ticket")}
        assert owners == {"irc": "session", "plugin": "plugman", "wiki": "wiki", "plugman": None, "ticket": None}

    def test_a_bare_kind_is_read_against_the_configs_kinds(self, urn, plugins):
        plugins(plugman={"kind": "plugin"})
        assert str(urn.Urn.parse("plugin:wiki")) == "urn:tkt:plugin:wiki"
        with pytest.raises(ValueError):
            urn.Urn.parse("plugman:wiki")

    @pytest.mark.parametrize(
        "name, kind",
        [("Bot", "bot"), ("PrimarySource", "primary-source"), ("AIL", "ail"), ("HTTPServer", "http-server")],
    )
    def test_a_class_kind_is_its_name_dashed_and_lowercased(self, urn, name, kind):
        assert urn.class_kind(type(name, (), {})) == kind

    def test_a_class_may_give_its_own_kind(self, urn):
        assert urn.class_kind(type("Thing", (), {"urn_kind": "widget"})) == "widget"


class TestResolving:
    def test_src_and_its_short_forms_are_kinds(self, urn, plugins):
        plugins()
        assert {"ticket", "src", "github"} <= urn.kinds()

    def test_a_kinds_class_resolves_its_urns_however_they_were_made(self, urn, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "tkt", lambda *args: "# T" if args == ("show", "abc") else "")
        made, parsed = urn.Urn("ticket", "abc"), urn.Urn.parse("ticket:abc", KINDS)
        assert (made.held, made.resolves, made.resolve(), parsed.resolve()) == (urn.Ticket, True, "# T", "# T")

    def test_a_tickets_note_is_a_comment_on_stdin_giving_its_anchor(self, urn, monkeypatch):
        import libtkt

        said = []

        def tkt(*args, stdin=None):
            said.append((args[0], stdin))
            return '[{"rid": 42}]' if args[0] == "sql" else ""

        monkeypatch.setattr(libtkt, "tkt", tkt)
        u = urn.Urn("ticket", "abc")
        assert u.annotatable is True
        assert u.annotate("one\ntwo") == "comment-42"
        assert said == [("comment", "one\ntwo"), ("sql", None)]

    def test_a_note_may_name_its_author(self, urn, monkeypatch):
        import libtkt

        said = []
        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: said.append(args) or "")
        urn.Urn("ticket", "abc").annotate("hi", by="bot:diagrammer")
        assert said[0] == ("comment", "abc", "as=bot:diagrammer")

    def test_a_comment_param_names_a_comment_by_its_changes_number(self, urn):
        assert urn.Urn.parse("ticket:abc#design;comment=317", KINDS).comment == "317"
        assert urn.Urn("ticket", "abc").comment == ""
        for bad in ("0", "07", "x"):
            with pytest.raises(ValueError, match="not a comment"):
                urn.Urn("ticket", "abc", params={"comment": bad}).comment

    def test_a_comment_is_not_written_back(self, urn):
        with pytest.raises(ValueError, match="not written back"):
            urn.Urn.parse("ticket:abc#design;comment=317;tool=compact", KINDS).field

    @staticmethod
    def commented(monkeypatch, rows):
        import libtkt

        asked = []
        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: asked.append(args) or json.dumps(rows))
        return asked

    def test_a_comment_resolves_to_its_own_text(self, urn, monkeypatch):
        asked = self.commented(monkeypatch, [{"value": "# Plan\n\nfirst\n\n# Risks\n\nsecond"}])
        u = urn.Urn.parse("ticket:abc;comment=317", KINDS)
        assert (u.resolve(), u.exists()) == ("# Plan\n\nfirst\n\n# Risks\n\nsecond", True)
        assert "c.tkt_rid=317" in asked[0][-1] and "tkt_uuid like 'abc%'" in asked[0][-1]

    def test_a_section_of_a_comment_resolves_to_that_section(self, urn, monkeypatch):
        self.commented(monkeypatch, [{"value": "# Plan\n\nfirst\n\n# Risks\n\nsecond"}])
        assert urn.Urn.parse("ticket:abc#risks;comment=317", KINDS).resolve() == "# Risks\n\nsecond"

    @staticmethod
    def hoisting(monkeypatch, sets="J icomment story\nJ login bot:user_story"):
        """The tracker as tkt answers a comment-extract: comment 7 on ticket abc, the change that added it setting what
        sets says; each call recorded."""
        import libtkt

        said = []

        def tkt(*args, stdin=None):
            said.append((args, stdin))
            query = args[-1] if args[0] == "sql" else ""
            if "join blob" in query:
                return json.dumps([{"hash": "h7"}])
            if "icomment as value" in query:
                return json.dumps([{"value": "# Story\n\nAs a user\n\n# Notes\n\naside"}])
            if args[0] == "sql":
                return json.dumps([{"tkt_uuid": "abcdef", "value": "old body"}])
            return sets if args[:2] == ("run", "artifact") else ""

        monkeypatch.setattr(libtkt, "tkt", tkt)
        return said

    def test_a_comment_extract_makes_it_the_description_then_shuns_it(self, urn, monkeypatch):
        said = self.hoisting(monkeypatch)
        made = urn.Urn.parse("ticket:abc;comment=7", KINDS).typed.extract()
        assert str(made) == "urn:tkt:ticket:abc"
        writes = [(a, s) for a, s in said if a[0] == "edit" or a[:2] == ("run", "sql") or a == ("run", "rebuild")]
        assert writes[0] == (("edit", "abcdef"), "# Story\n\nAs a user\n\n# Notes\n\naside")
        assert "values('h7'" in writes[1][0][-1] and writes[2][0] == ("run", "rebuild")

    def test_a_section_of_a_comment_extracts_as_the_whole_description(self, urn, monkeypatch):
        said = self.hoisting(monkeypatch)
        urn.Urn.parse("ticket:abc#notes;comment=7", KINDS).typed.extract()
        assert [s for a, s in said if a[0] == "edit"] == ["# Notes\n\naside"]

    def test_a_comment_whose_change_set_fields_is_not_extracted(self, urn, monkeypatch):
        said = self.hoisting(monkeypatch, sets="J icomment story\nJ status Closed")
        with pytest.raises(ValueError, match="also set status"):
            urn.Urn.parse("ticket:abc;comment=7", KINDS).typed.extract()
        assert not [a for a, _ in said if a[0] == "edit" or a[:2] == ("run", "sql")]

    def test_a_comment_with_an_actor_is_still_only_a_comment(self, urn, monkeypatch):
        self.hoisting(monkeypatch, sets="J icomment story\nJ login bot:tkt\nJ actor urn:tkt:tool:openspec:propose")
        assert urn.Urn.parse("ticket:abc;comment=7", KINDS).typed.comment_change() == "h7"

    def test_a_comment_extract_needs_an_administrator(self, urn, monkeypatch):
        said = self.hoisting(monkeypatch)
        monkeypatch.setenv("FOSSIL_CAPABILITIES", "ei")
        with pytest.raises(PermissionError, match="capabilities as"):
            urn.Urn.parse("ticket:abc;comment=7", KINDS).typed.extract()
        assert said == []

    def test_a_comment_moves_up_into_its_tickets_description_then_is_shunned(self, urn, monkeypatch):
        said = self.hoisting(monkeypatch)
        made = urn.Urn.parse("ticket:abc;comment=7", KINDS).move(urn.Urn.parse("ticket:abc", KINDS))
        assert str(made) == "urn:tkt:ticket:abc:description:/story"
        writes = [(a, s) for a, s in said if a[0] == "edit" or a[:2] == ("run", "sql") or a == ("run", "rebuild")]
        assert writes[0] == (("edit", "abcdef"), "old body\n\n# Story\n\nAs a user\n\n# Notes\n\naside")
        assert (
            "values('h7'" in writes[1][0][-1] and "moved to urn:tkt:ticket:abc:description:/story" in writes[1][0][-1]
        )
        assert writes[2][0] == ("run", "rebuild")

    @pytest.mark.parametrize(
        "text, to, why",
        [
            ("ticket:abc#notes;comment=7", "ticket:abc", "moved whole"),
            ("ticket:abc;comment=7", None, "no target is given"),
        ],
    )
    def test_a_comment_is_moved_whole_and_to_somewhere(self, urn, monkeypatch, text, to, why):
        said = self.hoisting(monkeypatch)
        with pytest.raises(ValueError, match=why):
            urn.Urn.parse(text, KINDS).move(to and urn.Urn.parse(to, KINDS))
        assert said == []

    def test_a_comment_the_ticket_lacks_neither_resolves_nor_exists(self, urn, monkeypatch):
        self.commented(monkeypatch, [])
        u = urn.Urn.parse("ticket:abc;comment=317", KINDS)
        with pytest.raises(ValueError, match="no comment 317 on ticket abc"):
            u.resolve()
        assert u.exists() is False

    def test_a_kind_that_takes_no_notes_refuses_one(self, urn, harness):  # noqa: F811
        u = urn.Urn("label-maker", "x")
        assert u.annotatable is False
        with pytest.raises(NotImplementedError, match="takes no notes"):
            u.annotate("hi")

    def test_a_kind_with_no_class_resolves_to_nothing(self, urn, harness):  # noqa: F811
        u = urn.Urn("label-maker", "x")
        assert u.resolves is False
        with pytest.raises(NotImplementedError):
            u.resolve()

    def test_a_src_splits_into_provider_meta_and_path(self, urn):
        u = urn.Src.parse("src:git:@abc:a:b.txt", KINDS)
        assert (u.provider, u.meta, u.ref, u.path, u.noun) == ("git", "@abc", "abc", "a:b.txt", "file")

    def test_a_git_src_with_no_ref_reads_a_tracked_file_of_the_working_tree(self, urn, monkeypatch, tmp_path):
        import subprocess

        (tmp_path / "a.txt").write_text("hello")
        (tmp_path / "secret.env").write_text("key")
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "add", "a.txt"], check=True)
        from libtkt.kinds import src

        monkeypatch.setattr(src, "repo", lambda: str(tmp_path))
        assert urn.Urn.parse("src:git::a.txt", KINDS).resolve() == "hello"
        assert urn.Urn.parse("src:git::secret.env", KINDS).exists() is False

    @pytest.mark.parametrize("meta", ["@--output=x", "@-p", "@a b", "abc"])
    def test_a_git_src_whose_ref_is_no_plain_name_does_not_resolve(self, urn, meta):
        with pytest.raises(ValueError):
            urn.Urn.parse("src:git:%s:a.txt" % meta, KINDS).resolve()

    def test_a_src_made_with_no_src_id_refuses_its_parts(self, urn):
        with pytest.raises(ValueError):
            urn.Urn("src", "x").typed.provider

    def test_a_github_src_reads_the_raw_file_at_its_ref(self, urn, monkeypatch):
        asked = []

        class Answer:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, size=-1):
                return b"text"

        from libtkt.kinds import src

        monkeypatch.setattr(src.urllib.request, "urlopen", lambda url, timeout: asked.append(url) or Answer())
        assert urn.Urn.parse("github:o/r@c3b:p/a.md", KINDS).resolve() == "text"
        assert urn.Urn.parse("github:o/r@c3b:p/a%3Fb.md", KINDS).resolve() == "text"
        assert asked == [
            "https://raw.githubusercontent.com/o/r/c3b/p/a.md",
            "https://raw.githubusercontent.com/o/r/c3b/p/a%3Fb.md",
        ]

    @pytest.mark.parametrize("text", ["src:git::../x", "src:git::/etc/hosts", "src:git::a//b", "src:nope::a"])
    def test_a_src_with_no_plain_path_or_known_provider_does_not_resolve(self, urn, text):
        u = urn.Urn.parse(text, KINDS)
        with pytest.raises(ValueError):
            u.resolve()
        assert u.exists() is False


class TestUpdates:
    """Targets: libtkt.urn.Urn's write-back address (field, at), its helper (tool, bot), written, and update."""

    @staticmethod
    def recording(monkeypatch, value="Open"):
        import libtkt

        said = []

        def tkt(*args, stdin=None):
            said.append((args, stdin))
            if args[0] == "sql":
                return json.dumps([{"tkt_uuid": "abcdef", "value": value, "rid": 7}])
            return ""

        monkeypatch.setattr(libtkt, "tkt", tkt)
        return said

    def test_a_param_value_keeps_its_case_and_a_key_section_or_view_does_not(self, urn):
        u = urn.Urn.parse("urn:tkt:ticket:abc#Design;TO=urn%3Atkt%3Awiki%3ANotes/Plan;View=Raw")
        assert u.params == {"at": "design", "to": "urn:tkt:wiki:Notes/Plan"} and u.view == "raw"
        assert str(u) == "urn:tkt:ticket:abc:description:/design;view=raw;to=urn:tkt:wiki:Notes/Plan"
        assert urn.Urn.parse(str(u)) == u and urn.Urn.parse(str(u)).params == u.params
        assert urn.Urn.parse("urn:tkt:ticket:abc;to=%4eotes").params == {"to": "Notes"}

    def test_a_param_value_may_be_a_negative_number_and_nothing_else_leads_with_a_minus(self, urn):
        u = urn.Urn.parse("urn:tkt:ticket:abc#plan;tool=lift;n=-1")
        assert u.params["n"] == "-1" and str(u) == "urn:tkt:ticket:abc:description:/plan;tool=lift;n=-1"
        for bad in ("urn:tkt:ticket:abc;n=-x", "urn:tkt:ticket:abc;n=-", "urn:tkt:ticket:abc#-1"):
            with pytest.raises(ValueError):
                urn.Urn.parse(bad)

    def test_a_lift_is_an_address_with_nothing_read_or_written(self, urn):
        comment, section = urn.Urn.parse("urn:tkt:ticket:abc;comment=7"), urn.Urn.parse("urn:tkt:ticket:abc#plan")
        assert (
            str(comment**1) == "urn:tkt:ticket:abc;replace=sections"
            and str(section**-1) == "urn:tkt:ticket:abc;note=new"
        )
        assert section**0 is section
        for bad in (lambda: comment**-1, lambda: section**1, lambda: comment**2):
            with pytest.raises(ValueError):
                bad()

    @pytest.mark.parametrize(
        "text",
        [
            "urn:tkt:ticket:abc;comment=7",
            "urn:tkt:ticket:abc#plan",
            "urn:tkt:ticket:abc",
            "urn:tkt:wiki:Notes;note=new",
        ],
    )
    def test_lifts_add_and_a_lift_and_its_inverse_land_at_the_same_level(self, urn, text):
        x = urn.Urn.parse(text)
        n = 1 if x.level < 0 else -1
        back = (x**n) ** -n
        assert back.level == x.level and str(((back**n) ** 0)) == str(x**n)

    def test_calling_a_urn_adds_params_and_reads_and_writes_nothing(self, urn):
        x = urn.Urn.parse("urn:tkt:ticket:abc#plan")
        assert str(x(tool="lift", n=-1)) == "urn:tkt:ticket:abc:description:/plan;tool=lift;n=-1" and str(x()) == str(x)

    @pytest.mark.parametrize("text", ["urn:tkt:ticket", "tkt:ticket", "urn:tkt:ticket:", "urn:tkt:kind:ticket"])
    def test_a_kind_on_its_own_is_a_urn_with_no_id(self, urn, text):
        u = urn.Urn.parse(text, known=["ticket"])
        assert (u.kind, u.id, str(u)) == ("ticket", "", "urn:tkt:ticket")

    def test_a_kinds_params_follow_it_and_a_bare_word_is_still_not_a_urn(self, urn):
        assert (
            str(urn.Urn.parse("urn:tkt:ticket;view=list;to=urn%3Atkt%3Awiki%3AX"))
            == "urn:tkt:ticket;view=list;to=urn:tkt:wiki:X"
        )
        with pytest.raises(ValueError):
            urn.Urn.parse("ticket", known=["ticket"])

    def test_a_kind_indexed_by_an_id_is_the_one_of_that_kind_and_nothing_else_indexes(self, urn):
        tickets = urn.Urn.parse("urn:tkt:ticket")
        assert tickets["abc"] == urn.Urn("ticket", "abc") and str(tickets["abc"]) == "urn:tkt:ticket:abc"
        comment = urn.Urn.parse("urn:tkt:ticket:abc;comment=7")
        for bad in (lambda: comment["x"], lambda: urn.Urn.parse("urn:tkt:/")["x"], lambda: iter(tickets)):
            with pytest.raises(TypeError):
                bad()

    def test_a_view_given_in_a_call_is_its_view_as_parse_reads_it(self, urn):
        x = urn.Urn.parse("urn:tkt:ticket:abc")
        assert x(view="Raw").view == "raw" and str(x(view="raw")) == str(urn.Urn.parse("urn:tkt:ticket:abc;view=raw"))
        with pytest.raises(ValueError):
            x(view="no good")

    def test_calling_or_indexing_keeps_its_class(self, urn):
        tickets = urn.Ticket("ticket", "")
        assert type(tickets["abc"]) is urn.Ticket and type(tickets["abc"](at="plan")) is urn.Ticket

    def test_a_kinds_class_indexes_to_one_of_it_and_urn_indexes_to_a_kind(self, urn):
        assert type(urn.Ticket["abc"]) is urn.Ticket and str(urn.Ticket["abc"]) == "urn:tkt:ticket:abc"
        assert str(urn.Urn["ticket"]) == "urn:tkt:ticket" and urn.Urn["ticket"]["abc"] == urn.Ticket["abc"]

    def test_dereferencing_an_action_gives_what_runs_it_and_a_urn_with_none_has_nothing_to_run(self, urn, monkeypatch):
        monkeypatch.setattr(urn.Urn, "acted_lift", lambda self: "ran")
        assert (~urn.Urn.parse("urn:tkt:ticket:abc#plan;tool=self:lift"))() == "ran"
        with pytest.raises(TypeError):
            urn.Urn.parse("urn:tkt:ticket:abc#plan").run()

    @pytest.mark.parametrize(
        "text, src, to",
        [
            (
                "urn:tkt:ticket:abc#plan;tool=self:lift;n=-1",
                "urn:tkt:ticket:abc:description:/plan",
                "urn:tkt:ticket:abc;note=new",
            ),
            (
                "urn:tkt:ticket:abc;comment=7;tool=self:lift;n=1",
                "urn:tkt:ticket:abc:/7",
                "urn:tkt:ticket:abc;replace=sections",
            ),
            (
                "urn:tkt:ticket:abc:description:/plan;tool=self:move;to=urn%3Atkt%3Awiki%3ANotes",
                "urn:tkt:ticket:abc:description:/plan",
                "urn:tkt:wiki:Notes",
            ),
            ("urn:tkt:ticket:abc:description:/plan;tool=self:move", "urn:tkt:ticket:abc:description:/plan", None),
        ],
    )
    def test_calling_a_move_or_lift_moves_what_it_names_and_answers_where_it_landed(
        self, urn, monkeypatch, text, src, to
    ):
        seen, landed = [], urn.Urn("ticket", "new1", "", {"at": "plan"})
        monkeypatch.setattr(urn.Urn, "move", lambda self, to=None: seen.append((str(self), to and str(to))) or landed)
        assert (~urn.Urn.parse(text))() is landed and seen == [(src, to)]

    BODY = "Intro\n\n## Plan\n\nsteps\n\n### Next\n\nthen\n\n## Risks\n\nsome\n"

    @pytest.fixture
    def body(self, urn, monkeypatch):
        """A ticket's description held here, read and written in place of the tracker."""
        held = {"text": self.BODY}
        monkeypatch.setattr(urn.Ticket, "read_field", lambda self, name: held["text"])
        monkeypatch.setattr(urn.Ticket, "write_field", lambda self, name, value: held.update(text=value))
        return held

    def test_a_ticket_indexed_by_a_section_is_that_section_and_dereferenced_is_the_whole_of_it(self, urn, body):
        plan = urn.Ticket["abc"]["Plan"]
        assert str(plan) == "urn:tkt:ticket:abc:description:/plan" and type(plan) is urn.Ticket
        assert ~plan == "## Plan\n\nsteps\n\n### Next\n\nthen" and ~urn.Ticket["abc"]["next"] == "### Next\n\nthen"

    def test_a_whole_slice_is_its_json_address_and_dereferenced_is_its_json_view(self, urn, body, monkeypatch):
        plan = urn.Ticket["abc"]["plan"]
        assert str(plan[:]) == "urn:tkt:ticket:abc:description:/plan;format=json"
        got = ~plan[:]
        assert (
            got["body"] == ""
            and list(got["sections"]) == ["plan"]
            and list(got["sections"]["plan"]["sections"]) == ["next"]
        )
        monkeypatch.setattr(urn.Ticket, "render_json", lambda self: {"urn": str(self)})
        assert ~urn.Ticket["abc"][:] == {"urn": "urn:tkt:ticket:abc"}
        for bad in (lambda: plan[1:2], lambda: plan[:3], lambda: urn.Urn["ticket"][:]):
            with pytest.raises(TypeError):
                bad()

    def test_a_slice_to_a_name_is_that_action_and_dereferenced_runs_it(self, urn, monkeypatch):
        plan = urn.Ticket["abc"]["plan"]
        assert str(plan[:"compact"]) == "urn:tkt:ticket:abc:description:/plan;tool=compact"
        written = []
        monkeypatch.setitem(urn.MAKERS, "tool", lambda u: "short")
        monkeypatch.setattr(urn.Urn, "update", lambda self, value, by="": written.append((str(self), value)) or "plan")
        assert str((~plan[:"compact"])()) == "urn:tkt:ticket:abc:description:/plan"
        assert written == [("urn:tkt:ticket:abc:description:/plan;tool=compact", "short")]

    def test_a_field_is_at_or_an_index_by_at_or_its_path_segment(self, urn):
        t = urn.Ticket["abc"]
        assert (
            str(t @ "title")
            == str(t["@title"])
            == str(t[":title"])
            == str(t[["title"]])
            == str(urn.Urn.parse("urn:tkt:ticket:abc:title"))
        )
        assert str((t @ "title")[:"compact"]) == "urn:tkt:ticket:abc:title;tool=compact"
        assert str((t @ "description")["plan"]) == "urn:tkt:ticket:abc:description:/plan"
        assert t[:"compact"].field == "description" and (t @ "title")[:"compact"].field == "title"
        for bad in (
            lambda: t @ "No Good",
            lambda: urn.Urn.parse("urn:tkt:ticket:abc;comment=7") @ "title",
            lambda: t @ 1,
        ):
            with pytest.raises(TypeError):
                bad()

    def test_calling_a_delete_cuts_the_section_and_its_subsections_and_answers_the_field(self, urn, body):
        assert str((~urn.Urn.parse("urn:tkt:ticket:abc#plan;tool=self:delete"))()) == "urn:tkt:ticket:abc:description"
        assert "## Plan" not in body["text"] and "### Next" not in body["text"] and "## Risks" in body["text"]

    def test_a_bodys_sections_are_addressed_by_their_names_top_first(self, urn, monkeypatch):
        monkeypatch.setattr(urn.Ticket, "read_field", lambda self, name: TestUpdates.BODY)
        top = urn.Urn.parse("urn:tkt:ticket:abc").typed
        assert [str(s) for s in top.sections()] == [
            "urn:tkt:ticket:abc:description:/plan",
            "urn:tkt:ticket:abc:description:/risks",
        ]
        assert [str(s) for s in urn.Urn.parse("urn:tkt:ticket:abc#Plan").children()] == [
            "urn:tkt:ticket:abc:description:/next"
        ]

    def test_a_sections_parent_is_the_section_above_it_else_what_it_is_a_section_of(self, urn, monkeypatch):
        monkeypatch.setattr(urn.Ticket, "read_field", lambda self, name: TestUpdates.BODY)
        assert str(urn.Urn.parse("urn:tkt:ticket:abc#next").parent()) == "urn:tkt:ticket:abc:description:/plan"
        assert str(urn.Urn.parse("urn:tkt:ticket:abc#plan").parent()) == "urn:tkt:ticket:abc"

    def test_a_comments_parent_is_its_ticket_and_it_has_no_children(self, urn):
        c = urn.Urn.parse("urn:tkt:ticket:abc;comment=7")
        assert str(c.parent()) == "urn:tkt:ticket:abc" and c.children() == []

    def test_a_tickets_comments_are_addressed_by_their_change(self, urn, monkeypatch):
        import libtkt

        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: '[{"rid": 7}, {"rid": 9}]')
        got = urn.Urn.parse("urn:tkt:ticket:abc").typed.comments()
        assert [str(c) for c in got] == ["urn:tkt:ticket:abc:/7", "urn:tkt:ticket:abc:/9"]

    def test_an_action_is_an_address_until_it_is_called(self, urn):
        u = urn.Urn.parse("urn:tkt:ticket:abc#plan;prompt=p")
        assert (
            str(u.action("self:retitle", title="New Plan"))
            == "urn:tkt:ticket:abc:description:/plan;tool=self:retitle;title=New%20Plan"
        )

    def test_calling_a_delete_with_no_section_deletes_what_it_names(self, urn, monkeypatch):
        gone = []
        monkeypatch.setattr(urn.Urn, "delete", lambda self: gone.append(str(self)))
        assert str((~urn.Urn.parse("urn:tkt:ticket:abc").action("self:delete"))()) == "urn:tkt:ticket:abc" and gone == [
            "urn:tkt:ticket:abc"
        ]

    def test_calling_a_delete_on_a_field_empties_it_and_keeps_what_it_is_a_field_of(self, urn, monkeypatch):
        gone, written = [], []
        monkeypatch.setattr(urn.Urn, "delete", lambda self: gone.append(str(self)))
        monkeypatch.setattr(urn.Ticket, "write_field", lambda self, name, value: written.append((name, value)))
        assert (
            str((~(urn.Ticket["abc"] @ "microscope_data").action("self:delete"))())
            == "urn:tkt:ticket:abc:microscope_data"
        )
        assert written == [("microscope_data", "")] and gone == []

    def test_a_move_to_a_place_ahead_of_a_sibling_is_a_position_move_in_one_field(self, urn, body):
        went = urn.Urn.parse("urn:tkt:ticket:abc#next").move(urn.Urn("ticket", "abc", "", {"before": "risks"}))
        assert str(went) == "urn:tkt:ticket:abc:description:/next"
        assert body["text"].index("## Next") < body["text"].index("## Risks") and "### Next" not in body["text"]

    def test_a_move_under_a_parent_ahead_of_a_sibling_levels_it_below_the_parent(self, urn, body):
        urn.Urn.parse("urn:tkt:ticket:abc#risks").move(urn.Urn("ticket", "abc", "", {"at": "plan", "before": "next"}))
        assert body["text"].index("### Risks") < body["text"].index("### Next")

    def test_shifts_are_moves_beside_a_section_with_nothing_read_or_written(self, urn):
        t = urn.Ticket["abc"]
        assert (
            str(t["plan"] << t["risks"])
            == "urn:tkt:ticket:abc:description:/risks;tool=self:move;to=urn:tkt:ticket:abc%3Bafter%3Dplan"
        )
        assert (
            str(t["risks"] >> t["plan"])
            == "urn:tkt:ticket:abc:description:/risks;tool=self:move;to=urn:tkt:ticket:abc%3Bbefore%3Dplan"
        )
        for bad in (lambda: t << t["plan"], lambda: t["plan"] >> t, lambda: t["plan"] << "risks"):
            with pytest.raises(TypeError):
                bad()

    def test_running_a_shift_moves_the_section_beside_the_other_at_its_level(self, urn, body):
        t = urn.Ticket["abc"]
        (~(t["risks"] << t["next"]))()
        assert body["text"] == "Intro\n\n## Plan\n\nsteps\n\n## Risks\n\nsome\n\n## Next\n\nthen\n"
        (~(t["next"] >> t["plan"]))()
        assert body["text"].startswith("Intro\n\n## Next\n\nthen\n\n## Plan")

    def test_adding_a_number_is_a_step_along_its_siblings_with_nothing_read_or_written(self, urn):
        plan = urn.Ticket["abc"]["plan"]
        assert (
            str(plan + 1) == "urn:tkt:ticket:abc:description:/plan;tool=self:move;n=1"
            and str(plan - 2) == "urn:tkt:ticket:abc:description:/plan;tool=self:move;n=-2"
        )
        assert plan + 0 is plan
        for bad in (lambda: urn.Ticket["abc"] + 1, lambda: plan + "1", lambda: plan + True):
            with pytest.raises(TypeError):
                bad()

    def test_running_a_step_moves_the_section_past_its_neighbour_with_its_subsections(self, urn, body):
        t = urn.Ticket["abc"]
        assert str((~(t["plan"] + 1))()) == "urn:tkt:ticket:abc:description:/plan"
        assert body["text"] == "Intro\n\n## Risks\n\nsome\n\n## Plan\n\nsteps\n\n### Next\n\nthen\n"
        (~(t["plan"] - 1))()
        assert body["text"] == "Intro\n\n## Plan\n\nsteps\n\n### Next\n\nthen\n\n## Risks\n\nsome\n"

    def test_a_step_past_the_first_or_last_sibling_is_refused_and_writes_nothing(self, urn, body):
        t = urn.Ticket["abc"]
        for move in (t["plan"] - 1, t["risks"] + 1, t["next"] + 1):
            with pytest.raises(ValueError, match="already"):
                (~move)()
        assert body["text"] == self.BODY

    def test_a_section_is_not_shifted_beside_one_inside_it(self, urn, body):
        t = urn.Ticket["abc"]
        with pytest.raises(ValueError):
            (~(t["next"] << t["plan"]))()

    def test_a_position_move_is_an_action_urn_like_any_other(self, urn, body):
        to = str(urn.Urn("ticket", "abc", "", {"before": "plan"}))
        (~urn.Urn.parse("urn:tkt:ticket:abc#risks").action("self:move", to=to))()
        assert body["text"].index("## Risks") < body["text"].index("## Plan")

    def test_calling_a_retitle_renames_the_heading_and_answers_the_section_by_its_new_name(self, urn, body):
        assert (
            str((~urn.Urn.parse("urn:tkt:ticket:abc#plan").action("self:retitle", title="Next Step"))())
            == "urn:tkt:ticket:abc:description:/next-step"
        )
        assert "## Next Step" in body["text"] and "## Plan" not in body["text"]

    def test_an_index_is_a_sections_address_and_inverting_it_reads_the_section_as_a_move_carries_it(self, urn, body):
        plan = urn.Urn.parse("urn:tkt:ticket:abc")["plan"]
        assert str(plan) == "urn:tkt:ticket:abc:description:/plan" and ~plan == "## Plan\n\nsteps\n\n### Next\n\nthen"
        assert ~plan["next"] == "### Next\n\nthen"

    def test_calling_a_rewrite_replaces_the_sections_own_text_and_keeps_its_subsections(self, urn, body):
        plan = urn.Urn.parse("urn:tkt:ticket:abc#plan")
        assert str((~plan.action("self:rewrite", text="new steps"))()) == "urn:tkt:ticket:abc:description:/plan"
        assert (
            ~plan == "## Plan\n\nnew steps\n\n### Next\n\nthen"
            and "### Next\n\nthen" in body["text"]
            and "steps\n" not in body["text"].replace("new steps", "")
        )

    def test_calling_a_reorder_puts_the_siblings_in_its_order(self, urn, body):
        assert (
            str((~urn.Urn.parse("urn:tkt:ticket:abc").action("self:reorder", order="risks,plan"))())
            == "urn:tkt:ticket:abc"
        )
        assert body["text"].index("## Risks") < body["text"].index("## Plan")

    def test_calling_a_field_write_writes_what_its_kinds_maker_makes(self, urn, monkeypatch):
        written = []
        monkeypatch.setitem(urn.MAKERS, "mcp", lambda u: "WIP")
        monkeypatch.setattr(urn.Urn, "update", lambda self, value, by="": written.append((self.field, value)) or "")
        assert str(
            (~urn.Urn.parse("urn:tkt:ticket:abc:status;prompt=p"))()
        ) == "urn:tkt:ticket:abc:status" and written == [("status", "WIP")]
        with pytest.raises(NotImplementedError):
            urn.Urn.parse("urn:tkt:ticket:abc;field=status;bot=b").make_value()

    def test_field_at_and_tool_are_read_from_the_params(self, urn):
        u = urn.Urn.parse("urn:tkt:ticket:abc;field=status;at=design;tool=aql")
        assert (u.field, u.at, str(u.helper)) == ("status", "design", "urn:tkt:tool::aql")
        assert u == urn.Urn("ticket", "abc")

    @pytest.mark.parametrize(
        "key, name, made",
        [
            ("bot", "diagrammer", "urn:tkt:bot:diagrammer"),
            ("tool", "aql", "urn:tkt:tool::aql"),
            ("tool", "self:lift", "urn:tkt:tool:self:lift"),
            ("tool", "mcp:tkt/wiki/show", "urn:tkt:tool:mcp:tkt/wiki/show"),
            ("prompt", "roles/planner", "urn:tkt:mcp:prompts:roles/planner"),
        ],
    )
    def test_a_helper_param_names_its_urn_by_a_bare_name(self, urn, key, name, made):
        assert str(urn.Urn.parse("urn:tkt:ticket:abc;%s=%s" % (key, name)).helper) == made

    def test_no_helper_param_is_no_helper(self, urn):
        assert urn.Urn("ticket", "abc").helper is None

    def test_more_than_one_helper_is_refused(self, urn):
        with pytest.raises(ValueError, match="more than one of bot, prompt"):
            urn.Urn("ticket", "abc", params={"bot": "x", "prompt": "roles/planner"}).helper

    def test_a_slash_in_a_value_is_kept_and_encoded_only_first(self, urn):
        assert (urn.encode_value("roles/planner"), urn.encode_value("/x")) == ("roles/planner", "%2Fx")

    def test_a_field_param_must_name_a_column(self, urn):
        with pytest.raises(ValueError, match="not a field"):
            urn.Urn("ticket", "abc", params={"field": "a.b"}).field

    def test_written_without_at_is_the_whole_value(self, urn):
        assert urn.Urn.written("old", "new") == ("new", "")

    def test_written_with_at_is_placed_as_markdown_places_it(self, urn):
        from libtkt import markdown

        old = "# Design\n\nsome text\n"
        assert urn.Urn.written(old, "drawn", "design", "bot:diagrammer") == markdown.place(
            old, "design", "drawn", "diagrammer"
        )

    def test_an_update_with_a_field_sets_it_from_stdin(self, urn, monkeypatch):
        said = self.recording(monkeypatch)
        u = urn.Urn("ticket", "abc", params={"field": "status"})
        assert (u.updatable, u.update("Closed")) == (True, "")
        assert said[-1] == (("set", "abcdef", "status"), "Closed")

    def test_an_update_at_a_section_of_the_description_edits_it(self, urn, monkeypatch):
        said = self.recording(monkeypatch, value="# Design\n\nsome text\n")
        mark = urn.Urn("ticket", "abc", params={"field": "description", "at": "design", "bot": "diagrammer"}).update(
            "drawn"
        )
        assert mark == "design-diagrammer"
        assert said[-1][0] == ("edit", "abcdef") and "drawn" in said[-1][1]

    def test_an_update_without_a_field_is_a_note_by_its_helper(self, urn, monkeypatch):
        said = self.recording(monkeypatch)
        assert urn.Urn("ticket", "abc", params={"bot": "diagrammer"}).update("hi") == "comment-7"
        assert said[0] == (("comment", "abc", "as=bot:diagrammer"), "hi")

    def test_a_tickets_note_keeps_the_actor_that_made_it(self, urn, monkeypatch):
        said = self.recording(monkeypatch)
        urn.Urn("ticket", "abc").annotate("drafted", "plugin:openspec", "urn:tkt:tool:openspec:propose")
        assert said[0] == (("comment", "abc", "as=plugin:openspec", "actor=urn:tkt:tool:openspec:propose"), "drafted")

    def test_a_kind_with_no_fields_refuses_a_field_update(self, urn, harness):  # noqa: F811
        u = urn.Urn("label-maker", "x", params={"field": "status"})
        assert u.updatable is False
        with pytest.raises(NotImplementedError, match="no fields"):
            u.update("v")


class TestDataclass:
    def test_its_urn_is_its_kind_and_id(self, urn, plugins):
        import libtkt

        @libtkt.dataclass(frozen=True)
        class LabelMaker:
            id: str = ""

        plugins()
        assert str(LabelMaker(id="Why?").urn()) == "urn:tkt:label-maker:Why%3F"
        assert "label-maker" in urn.kinds()
        assert urn.Urn.parse("label-maker:x") == urn.Urn("label-maker", "x")

    def test_one_without_an_id_has_no_urn(self):
        import libtkt

        @libtkt.dataclass
        class Plain:
            text: str = ""

        assert Plain(text="x").urn() is None
        assert Plain.from_json({"text": "y"}).urn() is None

    def test_its_own_urn_and_urn_kind_are_kept(self):
        import libtkt

        @libtkt.dataclass(frozen=True)
        class Mine:
            id: str = ""
            urn_kind = "widget"

        @libtkt.dataclass(frozen=True)
        class Fixed:
            def urn(self):
                return "fixed"

        assert (str(Mine(id="a").urn()), Fixed().urn()) == ("urn:tkt:widget:a", "fixed")

    def test_the_plugins_dataclasses_alias_their_ids(self, harness):  # noqa: F811
        from libtkt import bots, mcp
        from libtkt.harness import agent

        assert str(bots.Bot(nick="opus").urn()) == "urn:tkt:bot:opus"
        assert str(agent.Agent(name="opus").urn()) == "urn:tkt:agent:opus"
        assert str(mcp.Prompt(ref="urn:tkt:mcp:prompts:roles/planner").urn()) == "urn:tkt:prompt:roles/planner"

    def test_a_primary_source_is_the_urn_of_what_it_is_about(self, harness):  # noqa: F811
        assert str(harness.PrimarySource(kind="wiki", id="agents/Home").urn()) == "urn:tkt:wiki:agents/Home"


class TestRegistry:
    def test_it_holds_what_is_put_in_it(self):
        from libtkt import Registry

        held = Registry()
        held["a"] = 1
        assert (held["a"], list(held), len(held), "a" in held, held.get("b")) == (1, ["a"], 1, True, None)
        del held["a"]
        assert dict(held) == {}

    def test_find_is_asked_once_for_a_name_not_held(self):
        from libtkt import Registry

        asked = []
        held = Registry(find=lambda name: asked.append(name) or (name.upper() if name != "none" else None))
        assert (held["a"], held["a"], held.get("none")) == ("A", "A", None)
        assert asked == ["a", "none"] and list(held) == ["a"]
        with pytest.raises(KeyError):
            held["none"]

    def test_read_is_asked_afresh_on_each_use(self):
        from libtkt import Registry

        source = {"a": 1}
        held = Registry(read=lambda: dict(source))
        assert held.values() == [1]
        source["b"] = 2
        assert (dict(held), len(held)) == ({"a": 1, "b": 2}, 2)

    def test_filter_keeps_the_values_whose_fields_match(self):
        from libtkt import Registry

        held = Registry()
        held.update(
            a=SimpleNamespace(kind="x", on=True),
            b=SimpleNamespace(kind="y", on=True),
            c=SimpleNamespace(kind="x", on=False),
        )
        assert held.filter(kind="x") == [held["a"], held["c"]]
        assert held.filter(kind="x", on=True) == [held["a"]]
        assert held.filter() == held.values()


@pytest.fixture
def irc(harness):  # noqa: F811
    from libtkt import session

    return session


class TestKindClasses:
    def test_every_kind_is_registered_under_its_class(self, urn, irc, harness):  # noqa: F811
        from libtkt import kanban, mcp, wiki

        want = {
            "ticket": urn.Ticket,
            "src": urn.Src,
            "wiki": wiki.Page,
            "kanban": kanban.Board,
            "mcp": mcp.Urn,
            "irc": irc.Channel,
        }
        assert {kind: urn.KINDS.get(kind) for kind in want} == want
        assert all(held.held_kind == kind for kind, held in want.items())

    def test_a_kinds_class_parses_only_its_own(self, urn):
        u = urn.Ticket.parse("urn:tkt:ticket:abc")
        assert (type(u), u.id) == (urn.Ticket, "abc")
        with pytest.raises(ValueError, match="not a ticket urn: urn:tkt:wiki:Home"):
            urn.Ticket.parse("urn:tkt:wiki:Home")

    def test_a_urn_is_typed_as_its_kinds_class_or_kept_as_it_is(self, urn, harness):  # noqa: F811
        from libtkt import wiki

        page = urn.Urn("wiki", "agents/Home", "irc").typed
        assert (type(page), page.page, page.view) == (wiki.Page, "agents/Home", "irc")
        assert type(urn.Urn("label-maker", "x").typed) is urn.Urn


class TestEachKind:
    def test_a_ticket(self, urn, shows):  # noqa: F811
        u = urn.Urn.parse("urn:tkt:ticket:abc123")
        assert (u.noun, u.label, u.resolves) == ("ticket", "ticket abc123", True)
        shows("# Title")
        assert u.exists() is True and u.resolve() == "# Title"

    def test_a_ticket_the_tracker_lacks(self, urn, configured):  # noqa: F811
        u = urn.Urn.parse("urn:tkt:ticket:abc123")
        assert u.exists() is False
        with pytest.raises(RuntimeError, match="no such ticket"):
            u.resolve()

    def test_a_wiki_page(self, urn, harness, monkeypatch):  # noqa: F811
        from libtkt import wiki

        u = urn.Urn.parse("urn:tkt:wiki:agents/Home").typed
        assert type(u) is wiki.Page
        assert (u.page, u.noun, u.label, u.resolves) == ("agents/Home", "wiki page", "wiki page agents/Home", True)
        asked = []
        monkeypatch.setattr(wiki, "tkt", lambda *args: asked.append(args) or "the page")
        assert u.resolve() == "the page" and asked == [("run", "wiki", "export", "agents/Home")]

    @pytest.mark.parametrize(
        "found, there",
        [('[{"mark": "+"}]', True), ('[{"mark": ":"}]', True), ('[{"mark": "-"}]', False), ("[]", False), ("", False)],
    )
    def test_a_wiki_page_exists_unless_its_newest_version_is_emptied(self, urn, harness, monkeypatch, found, there):  # noqa: F811
        from libtkt import wiki

        asked = []
        monkeypatch.setattr(wiki, "tkt", lambda *args: asked.append(args) or found)
        assert urn.Urn("wiki", "it's").exists() is there
        assert asked[0][:2] == ("sql", "--json") and "substr(comment,2)='it''s'" in asked[0][2]

    def test_a_tickets_section_is_extracted_as_its_subtask(self, urn, monkeypatch):
        import libtkt

        text = "intro\n\n## Plan\n\nstep\n\n### Sub\n\nx\n\n## Next\n\ny"
        said = []

        def tkt(*args, stdin=None):
            said.append((args, stdin))
            if args[0] == "sql":
                return json.dumps(
                    [{"tkt_uuid": "abc123def456", "value": "Feature_Request" if " type " in args[2] else text}]
                )
            return "ticket add succeeded for %s\n" % ("9" * 40) if args[0] == "new" else ""

        monkeypatch.setattr(libtkt, "tkt", tkt)
        made = urn.Urn.parse("urn:tkt:ticket:abc#plan;tool=extract").extract()
        assert (type(made), str(made)) == (urn.Ticket, "urn:tkt:ticket:9999999999")
        new, edit = [s for s in said if s[0][0] in ("new", "edit")]
        assert new == (("new", "title=Plan", "parent=abc123def4", "type=Feature_Request"), "step\n\n### Sub\n\nx")
        assert edit == (("edit", "abc123def456"), "intro\n\n## Plan\n\nurn:tkt:ticket:9999999999\n\n## Next\n\ny")

    @pytest.fixture
    def notes(self, harness, monkeypatch):  # noqa: F811
        """The wiki as tkt answers for the page notes/Plan, each call recorded; a page named in there is there."""
        from libtkt import wiki

        said, there = [], set()

        def tkt(*args, stdin=None):
            said.append((args, stdin))
            if args[0] == "sql":
                return json.dumps([{"mark": "+"}] if any("=%r" % p in args[2] for p in there) else [])
            return "# Notes\n\n## The Plan / Next\n\nstep\n" if args[:3] == ("run", "wiki", "export") else ""

        monkeypatch.setattr(wiki, "tkt", tkt)
        return said, there

    def test_a_wiki_pages_section_is_extracted_as_a_page_below_it_named_by_the_section(self, urn, notes):
        from libtkt import wiki

        said, _ = notes
        made = urn.Urn.parse("urn:tkt:wiki:notes/Plan#the-plan-next;tool=extract").extract()
        assert (type(made), made.page) == (wiki.Page, "notes/Plan/the-plan-next")
        assert [s for s in said if s[0][1] == "put"] == [
            (("wiki", "put", "notes/Plan/the-plan-next"), "# The Plan / Next\n\nstep"),
            (("wiki", "put", "notes/Plan"), "# Notes\n\n## The Plan / Next\n\nurn:tkt:wiki:notes/Plan/the-plan-next"),
        ]
        assert (("wiki", "link", "notes/Plan", "notes/Plan/the-plan-next"), None) in said

    def test_a_wiki_page_links_to_fossils_own_page_by_name(self, urn, harness):  # noqa: F811
        assert (
            urn.Urn.parse("urn:tkt:wiki:SystemDiagrams/Control%20flow").href
            == "/wiki?name=SystemDiagrams%2FControl%20flow"
        )

    def test_a_wiki_section_is_not_extracted_over_a_page_already_there(self, urn, notes):
        said, there = notes
        there.add("notes/Plan/the-plan-next")
        with pytest.raises(ValueError, match="already a wiki page notes/Plan/the-plan-next"):
            urn.Urn.parse("urn:tkt:wiki:notes/Plan#the-plan-next;tool=extract").extract()
        assert not [s for s in said if s[0][1] == "put"]

    @pytest.mark.parametrize(
        "text, why",
        [
            ("urn:tkt:ticket:abc;field=title;tool=extract", "only a section of a ticket's description"),
            ("urn:tkt:ticket:abc#empty;tool=extract", "empty has nothing under its heading"),
        ],
    )
    def test_what_cannot_be_extracted_is_refused_with_nothing_written(self, urn, monkeypatch, text, why):
        import libtkt

        said = []

        def tkt(*args, stdin=None):
            said.append(args)
            return json.dumps([{"tkt_uuid": "abc123def456", "value": "## Empty\n\n## Next\n\ny"}])

        monkeypatch.setattr(libtkt, "tkt", tkt)
        with pytest.raises(ValueError, match=why):
            urn.Urn.parse(text).extract()
        assert not [a for a in said if a[0] != "sql"]

    plan_text = "intro\n\n## Plan\n\nstep\n\n### Sub\n\nx\n\n## Next\n\ny"
    other_text = "## Other\n\no\n\n## Next\n\nn"

    @pytest.fixture
    def moving(self, monkeypatch):
        """The tracker as tkt answers a move: ticket abc with a description of a plan and what is next, ticket def
        with two sections, a comment numbered 9, and a new ticket of nines; each write recorded."""
        import libtkt

        said = []

        def tkt(*args, stdin=None):
            if args[0] == "sql":
                other = "like 'def" in args[2]
                value = "Feature_Request" if " type " in args[2] else self.other_text if other else self.plan_text
                return json.dumps([{"tkt_uuid": "def456" if other else "abc123def456", "value": value, "rid": 9}])
            said.append((args, stdin))
            return "ticket add succeeded for %s\n" % ("9" * 40) if args[0] == "new" else ""

        monkeypatch.setattr(libtkt, "tkt", tkt)
        return said

    def test_a_section_moves_under_another_of_its_ticket_in_one_write(self, urn, moving):
        made = urn.Urn.parse("urn:tkt:ticket:abc#plan").move(urn.Urn.parse("urn:tkt:ticket:abc#next"))
        assert str(made) == "urn:tkt:ticket:abc:description:/plan"
        assert moving == [(("edit", "abc123def456"), "intro\n\n## Next\n\ny\n\n### Plan\n\nstep\n\n#### Sub\n\nx")]

    def test_a_section_moves_to_the_end_of_another_ticket_and_leaves_nothing_behind(self, urn, moving):
        made = urn.Urn.parse("urn:tkt:ticket:abc#plan").move(urn.Urn.parse("urn:tkt:ticket:def"))
        assert str(made) == "urn:tkt:ticket:def:description:/plan"
        assert moving == [
            (("edit", "def456"), self.other_text + "\n\n## Plan\n\nstep\n\n### Sub\n\nx"),
            (("edit", "abc123def456"), "intro\n\n## Next\n\ny"),
        ]

    def test_a_section_moves_down_to_a_comment(self, urn, moving):
        made = urn.Urn.parse("urn:tkt:ticket:abc#plan").move(urn.Urn.parse("urn:tkt:ticket:abc;note=new"))
        assert str(made) == "urn:tkt:ticket:abc:/9"
        assert moving == [
            (("comment", "abc"), "## Plan\n\nstep\n\n### Sub\n\nx"),
            (("edit", "abc123def456"), "intro\n\n## Next\n\ny"),
        ]

    def test_a_section_moves_out_as_a_subtask_with_no_target(self, urn, moving):
        made = urn.Urn.parse("urn:tkt:ticket:abc#plan").move()
        assert str(made) == "urn:tkt:ticket:9999999999"
        assert moving == [
            (("new", "title=Plan", "parent=abc123def4", "type=Feature_Request"), "step\n\n### Sub\n\nx"),
            (("edit", "abc123def456"), "intro\n\n## Next\n\ny"),
        ]

    @pytest.mark.parametrize(
        "text, to, why",
        [
            ("urn:tkt:ticket:abc#plan", "urn:tkt:ticket:abc#sub", "no section sub outside the one moved"),
            ("urn:tkt:ticket:abc#plan", "urn:tkt:ticket:def#other;comment=3", "nothing is moved into"),
            ("urn:tkt:ticket:abc#next", "urn:tkt:ticket:def", "already a section next there"),
            ("urn:tkt:ticket:abc", "urn:tkt:ticket:def", "only a section of a ticket's description"),
        ],
    )
    def test_a_move_that_is_refused_writes_nothing(self, urn, moving, text, to, why):
        with pytest.raises(ValueError, match=why):
            urn.Urn.parse(text).move(urn.Urn.parse(to))
        assert moving == []

    def test_a_board(self, urn, harness, monkeypatch):  # noqa: F811
        from libtkt import kanban

        u = urn.Urn.parse("urn:tkt:kanban:default").typed
        assert type(u) is kanban.Board
        assert (u.board, u.noun, u.resolves) == ("default", "kanban board", True)
        asked = []
        monkeypatch.setattr(kanban, "tkt", lambda *args: asked.append(args) or "{}")
        assert u.resolve() == "{}" and asked == [("kanban", "show", "default", "--fmt", "json")]
        monkeypatch.setattr(kanban.plugin, "panes", lambda: {"default": {}})
        assert u.exists() and not urn.Urn.parse("urn:tkt:kanban:nope").typed.exists()

    def test_a_plugins_action_runs_its_uvx_script_by_its_src_urn(self, harness, monkeypatch):  # noqa: F811
        import libtkt

        ran = []
        monkeypatch.setattr(
            libtkt,
            "run_uvx",
            lambda *args, **named: ran.append(named) or SimpleNamespace(stdout="[]", stderr="", returncode=0),
        )
        want = "urn:tkt:src:plugin:harness:uvx/aql.py failed (exit 0): []"
        assert harness.plugin.uvx({}, "aql") == {"error": want}
        assert ran[0]["script"] == "aql"

    def test_a_uvx_scripts_stderr_is_passed_on_and_kept(self, harness, monkeypatch, tmp_path, capsys):  # noqa: F811
        import libtkt

        (tmp_path / ".tkt").mkdir()
        monkeypatch.setenv("TKT_DB", str(tmp_path / ".tkt.fossil"))
        said = '{"aql": "attempt", "n": 1}\n\n{"aql": "query", "ok": true}\n'
        monkeypatch.setattr(
            libtkt, "run_uvx", lambda *a, **k: SimpleNamespace(stdout='{"data": {}}', stderr=said, returncode=0)
        )
        assert harness.plugin.uvx({}, "aql") == {"data": {}}
        err = capsys.readouterr().err.splitlines()
        assert re.match(r"\S+Z INFO  tkt\.uvx: runs harness aql\b", err[0])
        assert "urn:tkt:" not in err[0] and "aql.py" not in err[0]
        assert err[-2:] == ['{"aql": "attempt", "n": 1}', '{"aql": "query", "ok": true}']
        kept = (tmp_path / ".tkt" / "uvx.log").read_text().splitlines()
        assert [line.split(" ", 2)[1:] for line in kept] == [
            ["urn:tkt:src:plugin:harness:uvx/aql.py", '{"aql": "attempt", "n": 1}'],
            ["urn:tkt:src:plugin:harness:uvx/aql.py", '{"aql": "query", "ok": true}'],
        ]

    def test_an_mcp_prompt_and_tool(self, harness):  # noqa: F811
        from libtkt import mcp

        u = mcp.Urn.parse("urn:tkt:mcp:prompts:roles/planner/diagrammer")
        assert (u.primitive, u.name, u.noun, u.label, u.resolves) == (
            "prompts",
            "roles/planner/diagrammer",
            "MCP prompt",
            "MCP prompt roles/planner/diagrammer",
            True,
        )
        tool = mcp.Urn.parse("urn:tkt:mcp:tools:tkt/wiki/show")
        assert (tool.primitive, tool.name) == ("tools", "tkt/wiki/show")
        with pytest.raises(ValueError, match="a tools has no text"):
            tool.resolve()
        with pytest.raises(ValueError, match="not a mcp urn"):
            mcp.Urn.parse("urn:tkt:mcp:resources:x")
        assert mcp.primitive("file:///notes.md") is None

    def test_a_wiki_prompt_is_its_prompts_page(self, harness):  # noqa: F811
        from libtkt import mcp

        assert str(mcp.Urn.make("prompts", "prompts/team/janitor").file) == "urn:tkt:wiki:Prompts/team/janitor"
        assert mcp.Urn.make("prompts", "prompts").file is None

    def test_a_plugin_prompt_is_its_prompts_file(self, harness, configured):  # noqa: F811
        from libtkt import mcp

        got = mcp.Urn.make("prompts", "%s/planner/guess-empties" % mcp.rpc_server()).file
        assert str(got) == "urn:tkt:src:plugin:planner:prompts/guess-empties.md"
        assert mcp.Urn.make("prompts", "planner/guess-empties").file is None

    def test_a_published_tool_and_the_urn_the_gateway_lists_it_by(self, harness, configured):  # noqa: F811
        from libtkt import mcp
        from libtkt.planner import tools  # noqa: F401

        assert str(mcp.Urn.of("planner", "diagrammer")) == DIAGRAMMER
        assert harness.TOOLS["diagrammer"].ref == DIAGRAMMER

    def test_no_server_bridging_the_rpc_is_no_tool_urn(self, harness, monkeypatch):  # noqa: F811
        import libtkt
        from libtkt import mcp

        monkeypatch.setattr(libtkt, "_config", {})
        with pytest.raises(LookupError, match="no server under plugins.mcp.servers bridges"):
            mcp.Urn.of("harness", "diagrammer")


SECTION, PAGE, COMMENT, TICKET = (
    "urn:tkt:ticket:abc:description:/plan",
    "urn:tkt:wiki:a/b",
    "urn:tkt:ticket:abc:/7",
    "urn:tkt:ticket:abc",
)


class TestRoutesReadBack:
    """Intent: an address reads back into the urn whose href it is, by the same route table.
    Targets: libtkt.urn route_table, unroute and here; Plugin.urn and Plugin.tool."""

    TABLE = {
        "ticket": {"routes": {"": "/tktview/{id}", "edit": "/tktedit/{id}"}},
        "wiki": {"routes": {"": "/wiki?name={id}", "history": "/whistory?name={id}"}},
        "job": {"routes": {"": "/ext/tkt/plugin/jobs/job/{id}"}},
        "src": {"routes": {"symbolist": "/ext/tkt/plugin/planner/symbolist/{src}?line={line}"}},
        "mcp": {"routes": {"": "/ext/tkt/plugin/mcp/{path}"}},
    }

    @pytest.mark.parametrize(
        "path, query, made",
        [
            ("/tktview/abc123", {}, "urn:tkt:ticket:abc123"),
            ("/tktedit/abc123", {}, "urn:tkt:ticket:abc123;view=edit"),
            ("/wiki", {"name": "Notes/Plan"}, "urn:tkt:wiki:Notes/Plan"),
            ("/whistory", {"name": "Home"}, "urn:tkt:wiki:Home;view=history"),
            ("/ext/tkt/plugin/jobs/job/20261208-032245-42627", {}, "urn:tkt:job:20261208-032245-42627"),
            (
                "/ext/tkt/plugin/planner/symbolist/src/a.py",
                {"line": "10-12"},
                "urn:tkt:src:fs::src/a.py#L10-L12;view=symbolist",
            ),
            ("/ext/tkt/plugin/planner/symbolist/src/a.py", {}, "urn:tkt:src:fs::src/a.py;view=symbolist"),
            ("/ext/tkt/plugin/mcp/tools/tkt/wiki", {}, "urn:tkt:mcp:tools/tkt/wiki"),
        ],
    )
    def test_an_address_reads_back_into_the_urn_its_route_names(self, urn, path, query, made):
        assert str(urn.unroute(path, query, self.TABLE)) == made

    @pytest.mark.parametrize("path", ["/tktview", "/tktview/a/b", "/nowhere/abc", "/wiki"])
    def test_an_address_no_route_names_is_none(self, urn, path):
        assert urn.unroute(path, {}, self.TABLE) is None

    @pytest.mark.parametrize("view", ["", "edit", "history", "timeline"])
    def test_a_tickets_href_reads_back_into_the_same_urn(self, urn, view):
        u = urn.Urn("ticket", "abc123", view)
        assert (
            urn.unroute(u.href, {}, {"ticket": {"routes": urn.Ticket.routes}}) == u
            and urn.unroute(u.href, {}, {"ticket": {"routes": urn.Ticket.routes}}).view == view
        )

    def test_the_tables_routes_are_the_kinds_with_a_plugins_views_added(self, urn):
        table = urn.route_table({"ticket": {}, "planner": {"routes": {"src": {"symbolist": "/s/{src}"}}}})
        assert table["ticket"]["routes"][""] == "/tktview/{id}" and table["src"]["routes"]["symbolist"] == "/s/{src}"

    def test_here_is_the_urn_of_the_requests_address_under_its_site(self, urn, monkeypatch):
        monkeypatch.setattr(urn, "route_table", lambda plugins=None: self.TABLE)
        env = {"SCRIPT_NAME": "/site/ext/tkt/plugin/jobs", "PATH_INFO": "/job/20261208-1", "QUERY_STRING": ""}
        assert str(urn.here(env)) == "urn:tkt:job:20261208-1"
        env = {"SCRIPT_NAME": "/ext/tkt/plugin/planner/symbolist", "PATH_INFO": "/a.py", "QUERY_STRING": "line=3"}
        assert str(urn.here(env)) == "urn:tkt:src:fs::a.py#L3;view=symbolist"

    def test_a_plugins_urns_are_of_its_kind_and_its_tools_of_its_namespace(self, urn, harness, plugins):  # noqa: F811
        import libtkt

        plugins(jobs={"kind": "job"})
        p = libtkt.Plugin("jobs")
        assert (str(p.urn("20261208-1")), str(p.urn("abc", kind="ticket", view="edit"))) == (
            "urn:tkt:job:20261208-1",
            "urn:tkt:ticket:abc;view=edit",
        )
        assert str(libtkt.Plugin("openspec").tool("propose")) == "urn:tkt:tool:openspec:propose"


class TestPatterns:
    """Urn patterns, as actions name what they are for: a kind's alternatives, and a * that stays in its segment."""

    @pytest.mark.parametrize(
        "pattern, hits",
        [
            ("urn:tkt:ticket:*", {TICKET}),
            ("urn:tkt:(ticket|wiki):*", {TICKET, PAGE}),
            ("urn:tkt:(ticket|wiki):*:*:/*", {SECTION}),
            ("urn:tkt:ticket:*:/*", {COMMENT}),
            ("urn:tkt:wiki:a/*", {PAGE}),
        ],
        ids=["one-segment", "kinds", "sections", "comments", "slash"],
    )
    def test_a_pattern_names_only_its_own(self, pattern, hits):
        from libtkt.urn import fits

        assert {u for u in (SECTION, PAGE, COMMENT, TICKET) if fits(pattern, u)} == hits

    def test_the_algebra_spells_the_same_union(self):
        from libtkt.urn import Ticket, Urn

        either = Ticket["*"] | Urn["wiki"]["*"]
        every = either | either["*"]
        assert [Urn.parse(u) in every for u in (SECTION, PAGE, COMMENT, TICKET)] == [True, True, False, True]
        assert Urn.parse(SECTION) in Ticket["*"]["*"] and Urn.parse(TICKET) not in Ticket["*"]["*"]

    def test_the_page_reads_patterns_as_python_does(self):
        node = shutil.which("node")
        if not node:
            pytest.skip("no node on the PATH")
        js = Path(__file__).resolve().parent.parent / "plugins" / "ui" / "web" / "urn.js"
        cases = [
            [p, u]
            for p in ("urn:tkt:(ticket|wiki):*", "urn:tkt:(ticket|wiki):*:*:/*", "urn:tkt:ticket:*:/*")
            for u in (SECTION, PAGE, COMMENT, TICKET)
        ]
        script = (
            "global.window=global;global.tkt={};require(%s);console.log(JSON.stringify(%s.map(c=>tkt.urn.fits(c[0],c[1]))))"
            % (json.dumps(str(js)), json.dumps(cases))
        )
        from libtkt.urn import fits

        got = subprocess.run([node, "-e", script], capture_output=True, text=True)
        assert json.loads(got.stdout) == [fits(p, u) for p, u in cases], got.stderr


class TestChannels:
    SOURCED = [
        ("urn:tkt:irc:t-20435bb456", "urn:tkt:ticket:20435bb456"),
        ("urn:tkt:irc:w-agents/Home", "urn:tkt:wiki:agents/Home"),
        ("urn:tkt:irc:b-default", "urn:tkt:kanban:default"),
        ("urn:tkt:irc:p-roles/planner/diagrammer", "urn:tkt:mcp:prompts:roles/planner/diagrammer"),
        ("urn:tkt:irc:o-tkt/wiki/show", "urn:tkt:mcp:tools:tkt/wiki/show"),
        ("urn:tkt:irc:s-src/libtkt/urn.py", "urn:tkt:src:git::src/libtkt/urn.py"),
    ]

    def test_a_reply_offers_a_note_by_its_sources_word_only_where_it_takes_them(self, irc):
        assert irc.offers(irc.Channel.named("#t-20435bb456")) == {"note": "comment"}
        assert irc.offers(irc.Channel.named("#w-agents/Home")) == {"note": "note"}
        assert irc.offers(irc.Channel.named("#b-main")) == {}
        assert irc.offers(None) == {}

    def test_a_note_goes_on_the_channels_source(self, urn, irc, monkeypatch):
        import libtkt

        said = []
        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: said.append((args, stdin)) or "")
        got = irc.note("#t-20435bb456", "a\nb")
        assert got == {"urn": "urn:tkt:ticket:20435bb456", "kind": "ticket", "id": "20435bb456", "anchor": ""}
        assert said[0] == (("comment", "20435bb456"), "a\nb")

    def test_a_wiki_pages_note_is_appended_by_wiki_note(self, urn, irc, monkeypatch):
        import libtkt

        said = []
        from libtkt import wiki

        for mod in (libtkt, wiki):
            monkeypatch.setattr(mod, "tkt", lambda *args, stdin=None: said.append((args, stdin)) or "note-x\n")
        got = irc.note("#w-agents/Home", "drawn", bot="")
        assert said[0] == (("wiki", "note", "agents/Home"), "drawn")
        assert (got["kind"], got["anchor"]) == ("wiki", "note-x")

    def test_a_bots_note_names_the_bot_and_only_a_bot_tkt_runs(self, irc, monkeypatch):
        import libtkt
        from libtkt import bots, wiki

        said = []
        for mod in (libtkt, wiki):
            monkeypatch.setattr(mod, "tkt", lambda *args, stdin=None: said.append(args) or "")
        monkeypatch.setattr(bots, "BOTS", {"diagrammer": object()})
        irc.note("#t-20435bb456", "drawn", bot="Diagrammer")
        assert said[0] == ("comment", "20435bb456", "as=bot:Diagrammer")
        irc.note("#w-Home", "drawn", bot="diagrammer")
        assert said[-1] == ("wiki", "note", "Home", "--by", "bot:diagrammer")
        with pytest.raises(ValueError, match="not a bot: stranger"):
            irc.note("#t-20435bb456", "drawn", bot="stranger")

    def test_a_bots_reply_on_a_resource_is_saved_as_its_note(self, urn, irc, harness, monkeypatch):  # noqa: F811
        import libtkt
        from libtkt import bots

        said, bound = [], []

        class Ran:
            agent = tool = None
            actor = ""
            library = harness.Library()

            def run(self):
                return SimpleNamespace(data="```mermaid\ngraph TD\n```")

        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: said.append((args, stdin)) or "")
        monkeypatch.setattr(bots, "BOTS", {"diagrammer": object()})
        monkeypatch.setattr(
            harness.Command, "bind", lambda self, bots, source=None: bound.append((self, source)) or Ran()
        )
        got = irc.bot_note(urn.Urn("ticket", "abc"), "diagrammer")
        assert (bound[0][0].bot, bound[0][0].request, bound[0][1].ref) == ("diagrammer", "", "urn:tkt:ticket:abc")
        assert said[0] == (("comment", "abc", "as=bot:diagrammer"), "```mermaid\ngraph TD\n```")
        assert got["urn"] == "urn:tkt:ticket:abc"
        with pytest.raises(ValueError, match="takes no notes"):
            irc.bot_note(urn.Urn("kanban", "main").typed, "diagrammer")

    def test_a_bots_reply_goes_to_the_sink_asked_for(self, urn, irc, harness, monkeypatch):  # noqa: F811
        from libtkt import bots

        class Ran:
            agent = tool = None
            actor = ""
            library = harness.Library()

            def run(self):
                return SimpleNamespace(data="told")

        body = {"description": "# T\n\n## Plan\n\nold\n\n## Next\n\nkept\n"}
        kind = type(urn.Urn("ticket", "abc").typed)
        monkeypatch.setattr(kind, "read_field", lambda self, name: body[name])
        monkeypatch.setattr(kind, "write_field", lambda self, name, value: body.__setitem__(name, value))
        monkeypatch.setattr(bots, "BOTS", {"diagrammer": object()})
        monkeypatch.setattr(harness.Command, "bind", lambda self, bots, source=None: Ran())
        got = irc.bot_note(urn.Urn("ticket", "abc"), "diagrammer", at="plan", sink="in-situ")
        assert body["description"] == "# T\n\n## Plan\n\ntold\n\n## Next\n\nkept\n" and got["anchor"] == "plan"
        for sink in ("draft", "bogus"):
            with pytest.raises(ValueError, match="sink is note or in-situ or log, not " + sink):
                irc.bot_note(urn.Urn("ticket", "abc"), "diagrammer", sink=sink)

    def test_a_bot_run_to_the_log_is_a_job_and_writes_nothing(self, urn, irc, harness, monkeypatch, tmp_path):  # noqa: F811
        import json

        import libtkt
        from libtkt import bots

        said = []

        class Ran:
            agent = tool = None
            actor = ""
            library = harness.Library()

            def run(self):
                return SimpleNamespace(data="did it")

        monkeypatch.setenv("TKT_DB", str(tmp_path / "t.fossil"))
        monkeypatch.setattr(libtkt, "tkt", lambda *args, stdin=None: said.append(args) or "")
        monkeypatch.setattr(
            type(urn.Urn("ticket", "abc").typed), "read_field", lambda self, name: "# T\n\n## Plan\n\nold\n"
        )
        monkeypatch.setattr(bots, "BOTS", {"dispatch": SimpleNamespace(kind="tool")})
        monkeypatch.setattr(harness.Command, "bind", lambda self, bots, source=None: Ran())
        got = irc.bot_note(urn.Urn("ticket", "abc"), "dispatch", at="plan", sink="log")
        job = tmp_path / ".tkt" / "jobs" / got["job"]
        assert (got["sink"], got["urn"], got["anchors"]) == ("log", "urn:tkt:ticket:abc:description:/plan", [])
        assert json.loads((job / "job.json").read_text())["name"] == "dispatch"
        assert (job / "exit").read_text().strip() == "0"
        assert "session.bot_note: binding" in (job / "log").read_text()
        assert (job / "log").read_text().endswith("did it\n")
        assert not [a for a in said if a[0] == "comment"]

    def test_the_sections_a_run_changed_are_the_innermost_whose_own_text_moved(self, irc):
        before = "# T\n\nintro\n\n## Plan\n\nold\n\n### Steps\n\n1. a\n\n## Notes\n\nkept\n"
        after = "# T\n\nintro\n\n## Plan\n\nold\n\n### Steps\n\n1. b\n\n## Notes\n\nkept\n\n## Risks\n\nnew\n"
        assert irc.changed_sections(before, after) == ["steps", "risks"]
        assert irc.changed_sections(before, before) == []

    @pytest.mark.parametrize(
        "channel, text, why",
        [("#all", "hi", "has no source"), ("#b-main", "hi", "takes no notes"), ("#t-abc", " ", "nothing")],
    )
    def test_a_note_with_nowhere_to_go_is_refused(self, irc, channel, text, why):
        with pytest.raises(ValueError, match=why):
            irc.note(channel, text)

    @pytest.mark.parametrize("text, source", SOURCED)
    def test_a_sources_channel_names_its_source(self, urn, irc, text, source):
        u = irc.Channel.parse(text)
        assert (u.channel, str(u.source)) == ("#" + text[len("urn:tkt:irc:") :], source)
        assert type(u.source) is urn.KINDS[u.source.kind]

    @pytest.mark.parametrize("text, source", SOURCED)
    def test_a_source_its_irc_view_and_its_channel_find_each_other(self, urn, irc, text, source):
        u = irc.Channel.parse(text)
        assert irc.Channel.of(urn.Urn.parse(source)) == u
        assert irc.Channel.of(urn.Urn.parse(source + ";view=irc")) == u
        assert irc.Channel.named(u.channel) == u

    def test_a_tickets_channel_keeps_ten_of_its_id(self, urn, irc):
        assert irc.Channel.of(urn.Urn("ticket", "20435bb456aabbccdd")).channel == "#t-20435bb456"

    @pytest.mark.parametrize(
        "text",
        [
            "urn:tkt:mcp:resources:tkt/wiki/show",
            "urn:tkt:src:git:@abc:a.py",
            "urn:tkt:src:plugin:harness:a.py",
            "urn:tkt:x:y",
        ],
    )
    def test_a_source_no_channel_can_carry_is_refused(self, urn, irc, text):
        with pytest.raises(ValueError, match="no irc channel for %s" % re.escape(text)):
            irc.Channel.of(urn.Urn.parse(text))

    def test_a_bot_in_a_channel(self, irc):
        u = irc.Channel.parse("urn:tkt:irc:opus@agent-opus")
        assert (u.bot, u.chan, u.channel, str(u)) == (
            "opus",
            "agent-opus",
            "#agent-opus",
            "urn:tkt:irc:opus@agent-opus",
        )
        assert irc.Channel.make("#agent-opus", bot="opus") == u
        with pytest.raises(ValueError, match="urn:tkt:irc:opus@agent-opus has no source"):
            u.source

    def test_a_bot_in_a_sources_channel_has_that_source(self, irc):
        u = irc.Channel.parse("urn:tkt:irc:opus@t-20435bb456")
        assert (u.bot, u.channel, u.source.id) == ("opus", "#t-20435bb456", "20435bb456")

    def test_a_bots_urn_is_its_home_unless_given_a_channel(self, harness):  # noqa: F811
        from libtkt import bots

        bot = bots.Bot(nick="opus")
        assert (str(bot.at()), bot.at().channel) == ("urn:tkt:irc:opus@agent-opus", "#agent-opus")
        assert str(bot.at("#t-abc")) == "urn:tkt:irc:opus@t-abc"
        assert bots.Bot(nick="tkt", kind=bots.ACCOUNT).at().channel == "#tkt"

    @pytest.mark.parametrize("name", ["#all", "#agent-opus", "t-abc", "#x-abc", "#t-", "", None])
    def test_a_channel_with_no_source_has_no_name_for_one(self, irc, name):
        assert irc.Channel.named(name) is None

    @pytest.mark.parametrize(
        "text", ["urn:tkt:irc:t-", "urn:tkt:irc:t-" + "a" * 62, "urn:tkt:irc:9bot@all", "urn:tkt:irc:opus@a,b"]
    )
    def test_a_urn_that_names_no_channel_is_refused(self, irc, text):
        with pytest.raises(ValueError, match="not a irc urn"):
            irc.Channel.parse(text)

    def test_a_channel_exists_when_its_source_does(self, irc, configured, shows):  # noqa: F811
        u = irc.Channel.parse("urn:tkt:irc:t-20435bb456")
        assert u.exists() is False
        shows("# Title")
        assert u.exists() is True

    def test_a_channels_primary_source_is_its_source_by_reference(self, irc, harness):  # noqa: F811
        assert irc.Channel.parse("urn:tkt:irc:w-agents/Home").primary == harness.PrimarySource(
            kind="wiki", id="agents/Home"
        )

    def test_a_tickets_topic_is_its_urn_and_nothing_is_posted(self, irc, shows):  # noqa: F811
        shows("# Title here\n\nbody")
        u = irc.Channel.parse("urn:tkt:irc:t-20435bb456")
        assert u.topic() == ("urn:tkt:ticket:20435bb456", None)

    def test_any_other_topic_is_its_sources_urn_too(self, irc, monkeypatch):
        from libtkt import kanban

        monkeypatch.setattr(kanban, "tkt", lambda *args: "{}")
        assert irc.Channel.parse("urn:tkt:irc:b-default").topic() == ("urn:tkt:kanban:default", None)

    def test_a_prompts_channel_posts_its_text(self, irc, monkeypatch):
        from libtkt import mcp

        monkeypatch.setattr(mcp.Urn, "resolve", lambda self: "Draw it.")
        u = irc.Channel.parse("urn:tkt:irc:p-roles/planner/diagrammer")
        assert u.topic() == ("urn:tkt:mcp:prompts:roles/planner/diagrammer", "Draw it.")


class TestPrimarySource:
    def test_a_urn_or_a_kind_and_id_each_fill_in_the_other(self, harness):  # noqa: F811
        by_urn = harness.PrimarySource(ref="urn:tkt:wiki:agents/Home;view=irc")
        assert (by_urn.ref, by_urn.kind, by_urn.id, by_urn.noun, by_urn.label) == (
            "urn:tkt:wiki:agents/Home",
            "wiki",
            "agents/Home",
            "wiki page",
            "wiki page agents/Home",
        )
        by_parts = harness.PrimarySource(kind="ticket", id="abc123")
        assert (by_parts.ref, by_parts.kind, by_parts.id) == ("urn:tkt:ticket:abc123", "ticket", "abc123")
        assert repr(by_parts) == "PrimarySource(urn:tkt:ticket:abc123)"

    def test_a_file_is_a_source_by_its_src_urn_in_any_form(self, harness):  # noqa: F811
        want = harness.PrimarySource(ref="urn:tkt:src:github:o/r@v1:a.md")
        assert harness.PrimarySource(ref="github:o/r@v1:a.md") == want
        assert (want.kind, want.id, want.noun) == ("src", "github:o/r@v1:a.md", "file")

    @pytest.mark.parametrize("text", ["urn:tkt:irc:opus@all", "urn:tkt:x:y"])
    def test_a_urn_that_resolves_to_nothing_is_no_source(self, harness, text):  # noqa: F811
        with pytest.raises(ValueError, match="no such source: %s" % re.escape(text)):
            harness.PrimarySource(ref=text)

    @pytest.mark.parametrize("text", ["tkt://ticket/abc", "wiki://agents/Home", "https://example.com/x"])
    def test_a_uri_is_no_source(self, harness, text):  # noqa: F811
        with pytest.raises(ValueError, match="not a urn"):
            harness.PrimarySource(ref=text)

    def test_a_tickets_title_is_its_heading_and_any_other_its_id(self, harness, shows):  # noqa: F811
        shows("# Title here\n\nbody")
        assert harness.PrimarySource(kind="ticket", id="abc123").title == "Title here"
        assert harness.PrimarySource(kind="wiki", id="agents/Home").title == "agents/Home"

    def test_the_text_is_read_once(self, harness, monkeypatch):  # noqa: F811
        import libtkt

        asked = []
        monkeypatch.setattr(libtkt, "tkt", lambda *args: asked.append(args) or "# T")
        source = harness.PrimarySource(kind="ticket", id="abc123")
        assert (source.text, source.text, asked) == ("# T", "# T", [("show", "abc123")])
