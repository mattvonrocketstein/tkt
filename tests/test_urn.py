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
        assert (found.kind, found.id, found.view, str(found)) == (
            case["kind"],
            case["id"],
            case["view"],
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
        "name, kind", [("Bot", "bot"), ("PrimarySource", "primary-source"), ("AIL", "ail"), ("HTTPServer", "http-server")]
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
        monkeypatch.setattr(urn, "repo", lambda: str(tmp_path))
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

        monkeypatch.setattr(urn.urllib.request, "urlopen", lambda url, timeout: asked.append(url) or Answer())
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
            "mcp": mcp.Primitive,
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
        assert u.resolve() == "the page" and asked == [("wiki", "show", "agents/Home")]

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

    def test_a_board(self, urn, harness, monkeypatch):  # noqa: F811
        from libtkt import kanban

        u = urn.Urn.parse("urn:tkt:kanban:default").typed
        assert type(u) is kanban.Board
        assert (u.board, u.noun, u.resolves) == ("default", "kanban board", True)
        asked = []
        monkeypatch.setattr(kanban, "tkt", lambda *args: asked.append(args) or "{}")
        assert u.resolve() == "{}" and asked == [("kanban", "show", "default", "--fmt", "json")]
        with pytest.raises(NotImplementedError, match="no way to tell whether a kanban exists"):
            u.exists()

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
        assert capsys.readouterr().err.splitlines() == ['{"aql": "attempt", "n": 1}', '{"aql": "query", "ok": true}']
        kept = (tmp_path / ".tkt" / "uvx.log").read_text().splitlines()
        assert [line.split(" ", 2)[1:] for line in kept] == [
            ["urn:tkt:src:plugin:harness:uvx/aql.py", '{"aql": "attempt", "n": 1}'],
            ["urn:tkt:src:plugin:harness:uvx/aql.py", '{"aql": "query", "ok": true}'],
        ]

    def test_an_mcp_prompt_and_tool(self, harness):  # noqa: F811
        from libtkt import mcp

        u = mcp.Primitive.parse("urn:tkt:mcp:prompts:roles/planner/diagrammer")
        assert (u.primitive, u.name, u.noun, u.label, u.resolves) == (
            "prompts",
            "roles/planner/diagrammer",
            "MCP prompt",
            "MCP prompt roles/planner/diagrammer",
            True,
        )
        tool = mcp.Primitive.parse("urn:tkt:mcp:tools:tkt/wiki/show")
        assert (tool.primitive, tool.name) == ("tools", "tkt/wiki/show")
        with pytest.raises(ValueError, match="a tools has no text"):
            tool.resolve()
        with pytest.raises(ValueError, match="not a mcp urn"):
            mcp.Primitive.parse("urn:tkt:mcp:resources:x")
        assert mcp.primitive("file:///notes.md") is None

    def test_a_published_tool_and_the_urn_the_gateway_lists_it_by(self, harness, configured):  # noqa: F811
        from libtkt import mcp

        assert str(mcp.Primitive.of("harness", "diagrammer")) == DIAGRAMMER
        assert harness.TOOLS["diagrammer"].ref == DIAGRAMMER

    def test_no_server_bridging_the_rpc_is_no_tool_urn(self, harness, monkeypatch):  # noqa: F811
        import libtkt
        from libtkt import mcp

        monkeypatch.setattr(libtkt, "_config", {})
        with pytest.raises(LookupError, match="no server under plugins.mcp.servers bridges"):
            mcp.Primitive.of("harness", "diagrammer")


class TestChannels:
    SOURCED = [
        ("urn:tkt:irc:t-20435bb456", "urn:tkt:ticket:20435bb456"),
        ("urn:tkt:irc:w-agents/Home", "urn:tkt:wiki:agents/Home"),
        ("urn:tkt:irc:b-default", "urn:tkt:kanban:default"),
        ("urn:tkt:irc:p-roles/planner/diagrammer", "urn:tkt:mcp:prompts:roles/planner/diagrammer"),
        ("urn:tkt:irc:s-src/libtkt/urn.py", "urn:tkt:src:git::src/libtkt/urn.py"),
    ]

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
        ["urn:tkt:mcp:tools:tkt/wiki/show", "urn:tkt:src:git:@abc:a.py", "urn:tkt:src:plugin:harness:a.py", "urn:tkt:x:y"],
    )
    def test_a_source_no_channel_can_carry_is_refused(self, urn, irc, text):
        with pytest.raises(ValueError, match="no irc channel for %s" % re.escape(text)):
            irc.Channel.of(urn.Urn.parse(text))

    def test_a_bot_in_a_channel(self, irc):
        u = irc.Channel.parse("urn:tkt:irc:opus@agent-opus")
        assert (u.bot, u.chan, u.channel, str(u)) == ("opus", "agent-opus", "#agent-opus", "urn:tkt:irc:opus@agent-opus")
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

        monkeypatch.setattr(mcp.Primitive, "resolve", lambda self: "Draw it.")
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
