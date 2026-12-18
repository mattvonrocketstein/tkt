# harness's three languages as units: acl, a line said to a bot; ail, the instruction it binds to; aql, a query
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.unit

PLUGINS = Path(__file__).resolve().parent.parent / "plugins"
# what importing harness reads of the config: the server its tools are listed under
GATEWAY = {"plugins": {"mcp": {"servers": {"tkt": {"args": ["--rpc"]}}}}}
AGENTS = {"opus": ["claude", "-p", "{prompt}"], "qwen": {"backend": "llama", "model": "qwen3"}}
# the grants a test's agents may list, each under the plugin that defines it
GRANTS = {
    "project": {
        "project/read": {"instructions": "Read the files.", "capabilities": [{"files": "."}]},
        "project/shell": {"capabilities": [{"commands": ["*"]}]},
    },
    "harness": {
        "harness/web": {"instructions": "Search by fetching.", "capabilities": [{"web": True}]},
        "harness/tkt": {"capabilities": [{"commands": ["tkt"]}]},
    },
    "mcp": {"mcp/gateway": {"capabilities": [{"mcp": "*"}]}},
}
# command templates the anthropic plugin defines, so its compile writes their grants
TEMPLATES = {"anthropic/c": {"cmd": "c {prompt} {grants}"}, "anthropic/bare": {"cmd": "c {prompt}"}}
WEB_AGENT = {"backend": "cli", "template": "anthropic/c", "grants": ["harness/web"]}
WEB_COMMAND = "c {prompt} --allowedTools WebFetch WebSearch"
DIAGRAMMER = "urn:tkt:mcp:tools:tkt/planner/diagrammer"
SCHEMA = {"type": "object", "properties": {"severity": {}, "subsystem": {}, "why": {}}}


def no_tracker(*args, **named):
    raise RuntimeError("no such ticket")


@pytest.fixture(scope="module")
def harness():
    """harness's library from this repository's plugins, imported with no tracker: tkt refuses and the config is given."""
    import libtkt
    import libtkt.schema  # noqa: F401

    found = [{"name": "harness", "dir": str(PLUGINS / "harness"), "enabled": True}]
    patch = pytest.MonkeyPatch()
    patch.setattr(libtkt, "tkt", no_tracker)
    patch.setattr(libtkt, "_config", GATEWAY)
    patch.setattr(libtkt, "found_plugins", lambda: found)
    import libtkt.plugins

    patch.setattr(libtkt.plugins, "__path__", [str(PLUGINS)])
    from libtkt import harness, hub

    patch.setattr(hub, "found_plugins", lambda: found + [{"name": "hub", "dir": str(PLUGINS / "hub"), "enabled": True}])

    yield harness
    patch.undo()


@pytest.fixture
def configured(harness, monkeypatch):
    """Sets the merged config for one test: harness's agents, each plugin's grants and the anthropic plugin's
    templates, with any other keys given."""
    import libtkt

    def put(agents=AGENTS, harness=None, **keys):
        merged = dict(GATEWAY, **keys)
        plugins = {name: {"grants": grants} for name, grants in GRANTS.items()}
        plugins["mcp"] = dict(GATEWAY["plugins"]["mcp"], **plugins["mcp"])
        plugins["harness"] = {**plugins["harness"], "agents": agents, **(harness or {})}
        plugins["anthropic"] = {"templates": TEMPLATES}
        merged["plugins"] = plugins
        monkeypatch.setattr(libtkt, "_config", merged)

    put()
    monkeypatch.setattr(libtkt, "tkt", no_tracker)
    return put


@pytest.fixture
def shows(monkeypatch):
    """Makes tkt answer every call with one text, as a ticket shown."""
    import libtkt

    def put(text):
        monkeypatch.setattr(libtkt, "tkt", lambda *args, **named: text)

    return put


@pytest.fixture
def items(harness):
    """One library item of each kind and status."""
    from libtkt import mcp

    return SimpleNamespace(
        prompt=mcp.Prompt(ref="urn:tkt:mcp:prompts:roles/planner", text="Plan well."),
        resource=mcp.Resource(ref="file:///notes.md", text="notes"),
        tool=mcp.Tool(ref="urn:tkt:mcp:tools:tkt/wiki/show", text="{}"),
        withheld=mcp.Tool(ref="urn:tkt:mcp:tools:tkt/wiki/put", text="{}", status="withheld", why="not read-only"),
        failed=mcp.Resource(ref="file:///gone", status="failed", why="404"),
    )


class TestCommandParse:
    def test_a_plain_line_is_the_request(self, harness):
        c = harness.Command.parse("  draw   the flow ")
        assert c == harness.Command(bot="", agent=None, refs=[], request="draw the flow")

    def test_no_text_is_an_empty_command(self, harness):
        assert harness.Command.parse(None) == harness.Command()

    def test_a_leading_mention_names_the_bot(self, harness):
        assert harness.Command.parse("@opus draw it") == harness.Command(bot="opus", request="draw it")
        assert harness.Command.parse("@opus: draw it").bot == "opus"

    @pytest.mark.parametrize("line", ["@tkt go", "@tkt: go", "@tkt, go", "tkt: go", "tkt, go", "TKT: go"])
    def test_each_way_of_addressing_a_known_bot_names_it(self, harness, line):
        c = harness.Command.parse(line, ["tkt", "opus"])
        assert (c.bot.lower(), c.request) == ("tkt", "go")

    def test_a_nick_with_a_colon_names_no_bot_it_does_not_know(self, harness):
        c = harness.Command.parse("Summary: go", ["tkt"])
        assert (c.bot, c.request) == ("", "Summary: go")

    def test_a_nick_with_a_colon_names_no_bot_without_bots(self, harness):
        assert harness.Command.parse("tkt: go").bot == ""

    def test_a_mention_later_in_the_line_is_a_word(self, harness):
        c = harness.Command.parse("ask @opus")
        assert (c.bot, c.request) == ("", "ask @opus")

    def test_a_leading_colon_word_names_the_agent(self, harness):
        c = harness.Command.parse("@diagram :opus draw it")
        assert (c.bot, c.agent, c.request) == ("diagram", "opus", "draw it")

    def test_a_colon_word_later_in_the_line_is_a_word(self, harness):
        c = harness.Command.parse("ask :opus")
        assert (c.agent, c.request) == (None, "ask :opus")

    def test_a_ref_is_listed_and_named_in_place(self, harness):
        c = harness.Command.parse("draw !ticket:abc123, please")
        assert c.refs == [harness.Ref(ref="urn:tkt:ticket:abc123")]
        assert c.request == "draw urn:tkt:ticket:abc123 please"

    def test_a_ref_said_twice_is_listed_once(self, harness):
        c = harness.Command.parse("!ticket:abc and !urn:tkt:ticket:abc")
        assert [r.ref for r in c.refs] == ["urn:tkt:ticket:abc"]
        assert c.request == "urn:tkt:ticket:abc and urn:tkt:ticket:abc"

    def test_a_prompt_ref_keeps_its_arguments_and_its_place(self, harness):
        c = harness.Command.parse("go !urn:tkt:mcp:prompts:roles/planner?topic=cache now")
        assert c.refs == [harness.Ref(ref="urn:tkt:mcp:prompts:roles/planner", arguments={"topic": "cache"})]
        assert c.request == "go urn:tkt:mcp:prompts:roles/planner now"

    def test_a_bare_urn_is_a_ref(self, harness):
        c = harness.Command.parse("@diagram draw urn:tkt:wiki:SystemDiagrams.")
        assert c.refs == [harness.Ref(ref="urn:tkt:wiki:SystemDiagrams")]
        assert c.request == "draw urn:tkt:wiki:SystemDiagrams"

    def test_a_bare_word_that_is_no_urn_stays(self, harness):
        c = harness.Command.parse("see urn: and ticket:abc")
        assert (c.refs, c.request) == ([], "see urn: and ticket:abc")

    def test_a_bang_word_that_is_no_urn_stays(self, harness):
        c = harness.Command.parse("do it !now !ticket://abc")
        assert (c.refs, c.request) == ([], "do it !now !ticket://abc")

    def test_repr_shows_what_is_set(self, harness):
        c = harness.Command.parse("@diagrammer :opus draw !ticket:abc")
        assert repr(c) == "Command(@diagrammer, :opus, 'draw urn:tkt:ticket:abc', refs=[urn:tkt:ticket:abc])"


class TestCommandBind:
    TOOL_BOTS = [
        SimpleNamespace(nick="diagrammer", kind="tool", tool=DIAGRAMMER),
        SimpleNamespace(nick="opus", kind="agent", tool=""),
    ]

    def test_an_agents_bot_runs_its_agent_with_the_frame(self, harness, configured):
        ail = harness.Command(bot="opus", request="hi").bind(self.TOOL_BOTS, history=("<a> yo",), frame="F")
        assert ail == harness.AIL(agent="opus", request="hi", history=["<a> yo"], frame="F")

    def test_an_agent_named_to_an_agents_bot_is_refused(self, harness, configured):
        with pytest.raises(
            harness.Command.Exception, match="opus is an agent; :qwen names the agent a tool bot runs on"
        ):
            harness.Command(bot="opus", agent="qwen").bind(self.TOOL_BOTS)

    def test_a_tool_bot_runs_its_tool_on_the_agent_named(self, harness, configured):
        refs = [{"ref": "urn:tkt:ticket:abc", "arguments": {}}]
        ail = harness.Command(bot="diagrammer", agent="qwen", refs=refs, request="draw").bind(self.TOOL_BOTS, frame="F")
        assert ail == harness.AIL(agent="qwen", request="draw", library=refs, tool=DIAGRAMMER)

    def test_a_tool_bot_falls_to_the_default_agent(self, harness, configured):
        configured(agent="opus")
        ail = harness.Command(bot="diagrammer", request="draw").bind(self.TOOL_BOTS)
        assert (ail.agent, ail.tool, ail.defaulted) == ("opus", DIAGRAMMER, True)

    def test_a_tool_bot_named_as_an_agent_runs_its_tool_on_that_agent(self, harness, configured):
        configured(agent="opus")
        both = [SimpleNamespace(nick="qwen", kind="tool", tool=DIAGRAMMER)]
        ail = harness.Command(bot="qwen", request="draw").bind(both)
        assert (ail.agent, ail.tool, ail.defaulted) == ("qwen", DIAGRAMMER, True)
        assert harness.Command(bot="qwen", agent="opus").bind(both).agent == "opus"

    def test_the_default_agent_may_be_given_by_its_config(self, harness, configured):
        configured(agent=AGENTS["qwen"])
        assert harness.Command(bot="diagrammer").bind(self.TOOL_BOTS).agent == "qwen"

    def test_a_tool_bot_with_no_agent_to_run_on_is_refused(self, harness, configured):
        with pytest.raises(
            harness.Command.Exception, match="the config names no default; name one, as @diagrammer :<agent> draw"
        ):
            harness.Command(bot="diagrammer", request="draw").bind(self.TOOL_BOTS)

    def test_an_agent_the_config_lacks_is_refused(self, harness, configured):
        with pytest.raises(harness.Command.Exception, match="no agent nope in the config"):
            harness.Command(bot="diagrammer", agent="nope").bind(self.TOOL_BOTS)
        with pytest.raises(harness.Command.Exception, match="no agent stranger in the config"):
            harness.Command(bot="stranger").bind(self.TOOL_BOTS)

    ACCOUNT_BOTS = TOOL_BOTS + [SimpleNamespace(nick="tkt", kind="account", tool="")]
    PROMPT = [{"ref": "urn:tkt:mcp:prompts:roles/planner/formalizer", "arguments": {}}]

    def test_the_account_bot_runs_a_prompt_on_the_agent_named(self, harness, configured):
        ail = harness.Command(bot="tkt", agent="qwen", refs=self.PROMPT).bind(self.ACCOUNT_BOTS, frame="F")
        assert ail == harness.AIL(agent="qwen", library=self.PROMPT, frame="F")

    def test_the_account_bot_falls_to_the_default_agent(self, harness, configured):
        configured(agent="opus")
        ail = harness.Command(bot="tkt", refs=self.PROMPT).bind(self.ACCOUNT_BOTS)
        assert (ail.agent, ail.tool, ail.defaulted) == ("opus", None, True)

    def test_the_account_bot_refuses_a_line_with_no_prompt(self, harness, configured):
        refs = [{"ref": "urn:tkt:ticket:abc", "arguments": {}}]
        with pytest.raises(harness.Command.Exception, match="tkt runs prompts"):
            harness.Command(bot="tkt", agent="opus", refs=refs, request="hello").bind(self.ACCOUNT_BOTS)

    def test_the_account_bot_with_no_agent_to_run_on_is_refused(self, harness, configured):
        with pytest.raises(harness.Command.Exception, match="the config names no default"):
            harness.Command(bot="tkt", refs=self.PROMPT).bind(self.ACCOUNT_BOTS)

    def test_the_source_is_passed_on(self, harness, configured):
        source = harness.PrimarySource(ref="urn:tkt:ticket:abc123")
        assert harness.Command(bot="opus").bind([], source=source).source is source


class TestInstruction:
    def test_a_source_is_taken_by_urn_or_as_json(self, harness):
        want = harness.PrimarySource(ref="urn:tkt:ticket:abc123")
        assert (want.kind, want.id) == ("ticket", "abc123")
        assert harness.AIL(source="urn:tkt:ticket:abc123").source == want
        assert harness.AIL(source={"ref": "urn:tkt:ticket:abc123"}).source == want
        assert harness.AIL(source="").source is None

    def test_json_holds_the_source_by_urn_and_comes_back_whole(self, harness):
        ail = harness.AIL(
            agent="opus",
            request="r",
            library=[{"ref": "urn:tkt:ticket:x", "arguments": {}}],
            source="urn:tkt:ticket:abc123",
            history=["<a> hi"],
            frame="F",
            tool=DIAGRAMMER,
            defaulted=True,
        )
        assert ail.to_json() == {
            "agent": "opus",
            "request": "r",
            "library": [{"ref": "urn:tkt:ticket:x", "arguments": {}}],
            "source": "urn:tkt:ticket:abc123",
            "history": ["<a> hi"],
            "frame": "F",
            "tool": DIAGRAMMER,
            "defaulted": True,
            "needs": [],
        }
        assert harness.AIL.from_json(json.loads(json.dumps(ail.to_json()))) == ail

    def test_repr_shows_what_is_set(self, harness):
        ail = harness.AIL(
            request="draw", source="urn:tkt:ticket:abc123", history=["a", "b"], tool=DIAGRAMMER, defaulted=True
        )
        want = "AIL(default (defaulted), 'draw', source=urn:tkt:ticket:abc123, history=2, tool=%s)" % DIAGRAMMER
        assert repr(ail) == want

    def test_no_tool_has_no_tags(self, harness, configured):
        assert harness.AIL(agent="opus").tags == {}

    def test_tags_name_the_agent_and_tool(self, harness, configured):
        assert harness.AIL(agent="opus", tool=DIAGRAMMER).tags == {"agent": "opus", "tool": "tkt/planner/diagrammer"}

    def test_tags_name_a_prompt_run_without_a_tool(self, harness, configured):
        prompt = "urn:tkt:mcp:prompts:roles/planner/formalizer"
        ail = harness.AIL(agent="opus", library=[{"ref": prompt}, {"ref": "urn:tkt:ticket:abc123"}])
        assert ail.tags == {"agent": "opus", "prompt": prompt}

    def test_tags_name_the_model_and_a_defaulted_agent(self, harness, configured):
        tags = harness.AIL(agent="qwen", tool=DIAGRAMMER, defaulted=True).tags
        assert tags == {"agent": "qwen", "tool": "tkt/planner/diagrammer", "model": "qwen3", "agent-default": "1"}

    def test_tags_of_an_agent_the_config_lacks_have_no_model(self, harness, configured):
        assert "model" not in harness.AIL(agent="nope", tool=DIAGRAMMER).tags


class TestInstructionResolve:
    def test_the_library_is_read_and_what_is_not_given_is_noted(self, harness, configured, items, monkeypatch):
        asked = []
        monkeypatch.setattr(
            harness.Library,
            "read",
            lambda library: asked.append(library) or [items.prompt, items.failed, items.withheld],
        )
        refs = [{"ref": items.prompt.ref, "arguments": {}}]
        pieces = harness.AIL(request="draw", library=refs, history=["<a> hi"]).resolve()
        assert asked == [harness.Library.of(refs)]
        assert (pieces.prompt, pieces.history, pieces.source) == ("draw", ["<a> hi"], None)
        assert pieces.items == [items.prompt, items.failed, items.withheld]
        assert pieces.notes == [
            "!file:///gone could not be read from the MCP gateway (404).",
            "The tool tkt/wiki/put changes things, so this read-only run does not have it.",
        ]

    def test_a_prompt_ref_leaves_the_prompt_and_others_stay_named(self, harness, configured, items, monkeypatch):
        monkeypatch.setattr(harness.Library, "read", lambda library: [items.prompt])
        c = harness.Command.parse("go !urn:tkt:mcp:prompts:roles/planner on !ticket:abc")
        pieces = harness.AIL(request=c.request, library=c.refs).resolve()
        assert pieces.prompt == "go on urn:tkt:ticket:abc"

    def test_a_source_the_tracker_shows_is_kept(self, harness, configured, shows):
        shows("# Title\n\nbody")
        pieces = harness.AIL(request="draw", source="urn:tkt:ticket:abc123").resolve()
        assert (pieces.source.text, pieces.notes) == ("# Title\n\nbody", [])

    def test_a_source_the_tracker_cannot_show_is_a_note(self, harness, configured):
        pieces = harness.AIL(request="draw", source="urn:tkt:ticket:abc123").resolve()
        assert pieces.source is None
        assert pieces.notes == ["The ticket abc123 could not be shown (no such ticket)."]


PROMPT = "urn:tkt:mcp:prompts:roles/planner"
TICKET = "urn:tkt:ticket:abc123"


class TestLibrary:
    """Intent: a library is its refs in order, added to without repeating a ref, asked of by ref, and read over one
    gateway session into the items they name, every one failed when the gateway cannot be reached.
    Targets: plugins/harness/library.py, Library and Ref."""

    def test_it_is_made_from_json_refs_one_ref_or_none(self, harness):
        ref = harness.Ref(TICKET)
        assert harness.Library.of([{"ref": TICKET}]).refs == (ref,)
        assert harness.Library.of([ref]) == harness.Library.of({"ref": TICKET}) == harness.Library.of(ref)
        assert harness.Library.of(None) == harness.Library() and not harness.Library()

    def test_it_is_made_by_subscript_from_urns_their_text_or_refs(self, harness):
        from libtkt.urn import Urn

        assert harness.Library[TICKET, PROMPT].refs == (harness.Ref(TICKET), harness.Ref(PROMPT))
        assert harness.Library[Urn.parse(TICKET)] == harness.Library[TICKET] == harness.Library.of(TICKET)
        assert harness.Library[*[TICKET, PROMPT]] == harness.Library[TICKET, PROMPT]
        assert harness.Library[()] == harness.Library()

    def test_a_subscript_mixes_urns_and_refs_with_arguments(self, harness):
        lib = harness.Library[TICKET, harness.Ref(PROMPT, {"topic": "x"})]
        assert [r.ref for r in lib] == [TICKET, PROMPT] and lib.refs[1].arguments == {"topic": "x"}

    def test_of_a_library_is_itself(self, harness):
        lib = harness.Library.of([{"ref": TICKET}])
        assert harness.Library.of(lib) is lib

    def test_a_ref_keeps_its_arguments(self, harness):
        lib = harness.Library.of([{"ref": PROMPT, "arguments": {"topic": "x"}}])
        assert lib.refs[0].arguments == {"topic": "x"}

    def test_adding_keeps_order_and_skips_a_ref_already_there(self, harness):
        lib = harness.Library.of([{"ref": TICKET}]) + [{"ref": PROMPT}, {"ref": TICKET, "arguments": {"a": 1}}]
        assert [r.ref for r in lib] == [TICKET, PROMPT] and lib.refs[0].arguments == {}

    def test_adding_takes_one_ref_and_leaves_both_sides_alone(self, harness):
        a = harness.Library.of([{"ref": TICKET}])
        b = a + harness.Ref(PROMPT)
        assert (len(a), len(b)) == (1, 2)

    def test_in_asks_by_urn_text_or_ref(self, harness):
        lib = harness.Library.of([{"ref": TICKET}])
        assert TICKET in lib and harness.Ref(TICKET) in lib and PROMPT not in lib

    def test_prompts_are_its_mcp_prompt_refs(self, harness):
        lib = harness.Library.of([{"ref": TICKET}, {"ref": PROMPT}])
        assert lib.prompts == harness.Library.of([{"ref": PROMPT}])

    def test_json_is_each_ref_and_its_arguments(self, harness):
        lib = harness.Library.of([{"ref": TICKET}])
        assert lib.to_json() == [{"ref": TICKET, "arguments": {}}]
        assert harness.Library.of(lib.to_json()) == lib and str(lib) == "[%s]" % TICKET

    def test_an_empty_library_reads_without_the_gateway(self, harness, monkeypatch):
        from libtkt.harness import library

        monkeypatch.setattr(library, "Client", lambda: pytest.fail("no gateway for an empty library"))
        assert harness.Library().read() == []

    def test_an_unreachable_gateway_fails_every_ref(self, harness, monkeypatch):
        from libtkt.harness import library

        def down():
            raise OSError("refused")

        monkeypatch.setattr(library, "Client", down)
        got = harness.Library.of([{"ref": "file:///a"}, {"ref": "file:///b"}]).read()
        assert [(i.ref, i.status) for i in got] == [("file:///a", "failed"), ("file:///b", "failed")]
        assert got[0].why == "the MCP gateway is not reachable (refused)"

    def test_every_ref_is_read_over_one_session(self, harness, monkeypatch):
        from libtkt import mcp
        from libtkt.harness import library

        made, seen = [], []
        monkeypatch.setattr(library, "Client", lambda: made.append(object()) or made[-1])
        monkeypatch.setattr(
            mcp.Item,
            "of",
            classmethod(lambda cls, ref, args, client, listed: seen.append((ref, args, client, id(listed)))),
        )
        harness.Library.of([{"ref": PROMPT, "arguments": {"t": 1}}, {"ref": "file:///a"}]).read()
        assert len(made) == 1 and [s[:3] for s in seen] == [(PROMPT, {"t": 1}, made[0]), ("file:///a", {}, made[0])]
        assert seen[0][3] == seen[1][3]


A, B, C = ("urn:tkt:src:github:o/r:a.py#f", "urn:tkt:src:github:o/r:b.py#g", "urn:tkt:src:github:o/r:c.py")


class TestTrace:
    """Intent: a trace is a library that is a path: its urns in the order reached, a urn again where the path comes back,
    and the step it stands on; a step to a new urn drops what was ahead, and its moves are its consecutive pairs.
    Targets: plugins/harness/library.py, Trace."""

    def test_it_is_a_library_made_by_subscript_and_stands_at_its_tip(self, harness):
        t = harness.Trace[A, B]
        assert isinstance(t, harness.Library) and [r.ref for r in t] == [A, B]
        assert (t.at, t.here.ref, t.behind, t.ahead) == (1, B, 1, 0)

    def test_an_empty_trace_stands_nowhere(self, harness):
        t = harness.Trace()
        assert (len(t), t.here, t.behind, t.ahead) == (0, None, 0, 0)

    def test_a_path_may_come_back_to_a_urn(self, harness):
        assert [r.ref for r in harness.Trace[A, B, A]] == [A, B, A]

    def test_a_step_back_and_forward_moves_only_where_there_is_a_step(self, harness):
        t = harness.Trace[A, B, C]
        assert t.step(-1).here.ref == B and t.step(-2).step(1).here.ref == B
        assert t.step(1) == t and t.step(-3) == t and t.step(0) == t

    def test_adding_steps_on_dropping_what_was_ahead(self, harness):
        t = harness.Trace[A, B, C].step(-2) + B
        assert [r.ref for r in t] == [A, B] and t.here.ref == B and t.ahead == 0

    def test_adding_where_it_stands_is_no_step(self, harness):
        t = harness.Trace[A, B]
        assert t + B == t

    def test_adding_keeps_a_urn_already_behind(self, harness):
        assert [r.ref for r in harness.Trace[A, B] + A] == [A, B, A]

    def test_adding_stays_a_trace_and_leaves_the_trace_alone(self, harness):
        t = harness.Trace[A]
        u = t + B
        assert isinstance(u, harness.Trace) and (len(t), len(u)) == (1, 2)

    def test_its_moves_are_consecutive_pairs_of_different_urns(self, harness):
        assert harness.Trace[A, B, B, C].moves == [(A, B), (B, C)]
        assert harness.Trace[A].moves == []

    def test_a_trace_is_not_the_library_of_its_urns(self, harness):
        assert harness.Trace[A, B] != harness.Library[A, B]
        assert harness.Trace[A, B] != harness.Trace[A, B].step(-1)


@pytest.fixture
def log_trace(harness, monkeypatch):
    """jobs' trace module, finding the ui plugin here and running the omnibus's js engine, as amk on the path gives it."""
    import shutil

    import libtkt

    found = [{"name": n, "dir": str(PLUGINS / n), "enabled": True} for n in ("harness", "ui", "jobs", "git")]
    monkeypatch.setattr(libtkt, "found_plugins", lambda: found)
    from libtkt.jobs import trace

    if not trace.engine():
        if not shutil.which("amk"):
            pytest.skip("neither the omnibus nor qjs nor amk to run js")
        monkeypatch.setenv("TKT_OMNIBUS", shutil.which("amk"))
    return trace


class TestLogTrace:
    """Intent: a log reads as the trace of the urns it names, found by the console's own urn.js under the js engine, in
    order and by line, a urn named again kept.
    Targets: plugins/jobs/trace.py, plugins/jobs/scan.js, plugins/ui/web/urn.js."""

    LOG = "\n".join(
        [
            '2026-12-15T09:14:20Z INFO  tkt.session.bot_note: binding {"source": "urn:tkt:ticket:abc123"}',
            "read github:o/r:a.md, then urn:tkt:ticket:abc123.",
            "nothing here",
            "back to (urn:tkt:wiki:Mapping)",
        ]
    )

    def test_each_urn_is_found_with_its_line(self, log_trace):
        assert log_trace.scanned(self.LOG) == [
            {"line": 1, "urn": "urn:tkt:ticket:abc123"},
            {"line": 2, "urn": "urn:tkt:src:github:o/r:a.md"},
            {"line": 2, "urn": "urn:tkt:ticket:abc123"},
            {"line": 4, "urn": "urn:tkt:wiki:Mapping"},
        ]

    def test_a_log_is_the_trace_of_its_urns_in_order(self, log_trace, harness):
        t = log_trace.of(self.LOG)
        assert isinstance(t, harness.Trace) and t.here.ref == "urn:tkt:wiki:Mapping"
        assert [r.ref for r in t] == [
            "urn:tkt:ticket:abc123",
            "urn:tkt:src:github:o/r:a.md",
            "urn:tkt:ticket:abc123",
            "urn:tkt:wiki:Mapping",
        ]

    def test_a_text_naming_nothing_is_an_empty_trace(self, log_trace, harness):
        assert log_trace.of("no urns here") == harness.Trace()

    TOOL, OTHER = "urn:tkt:mcp:tools:tkt/harness/heal", "urn:tkt:job:j2"

    def test_drawn_is_a_topo_json_its_root_the_center_each_urn_one_node(self, log_trace, harness):
        g = log_trace.drawn(harness.Trace[self.OTHER, self.TOOL, self.OTHER], "urn:tkt:job:j1")
        assert g["root"] == "urn:tkt:job:j1" and set(g) >= {"generatedAt", "types", "nodes", "edges"}
        assert [(n["id"], n["type"], n["tags"]) for n in g["nodes"]] == [
            ("urn:tkt:job:j1", "center", ["hops:0"]),
            (self.OTHER, "trace", ["hops:1"]),
            (self.TOOL, "tool", ["hops:2"]),
        ]
        assert g["nodes"][2]["title"] == "heal" and g["nodes"][2]["body"].startswith("[heal](")

    def test_drawn_each_move_is_one_edge_from_the_root_on(self, log_trace, harness):
        g = log_trace.drawn(harness.Trace[self.OTHER, self.TOOL, self.OTHER, self.TOOL], "urn:tkt:job:j1")
        assert [(e["source"], e["target"], e["relation"]) for e in g["edges"]] == [
            ("urn:tkt:job:j1", self.OTHER, "trace"),
            (self.OTHER, self.TOOL, "tool"),
            (self.TOOL, self.OTHER, "trace"),
        ]

    TREE = {
        "root": "/home/h/proj",
        "name": "proj",
        "files": ["plugins/jobs/util.py", "README.md"],
        "dirs": ["plugins", "plugins/jobs"],
        "enabled": True,
    }

    def test_a_tool_call_s_path_is_its_src_urn_and_the_tool_that_named_it(self, log_trace, monkeypatch):
        monkeypatch.setattr(log_trace, "tree", lambda: self.TREE)
        call = '{"type":"tool_use","name":"Edit","input":{"file_path":"/home/h/proj/plugins/jobs/util.py","old_string":"README.md"}}'
        assert log_trace.scanned(call) == [{"line": 1, "urn": "urn:tkt:src:git::plugins/jobs/util.py", "tool": "Edit"}]

    def test_a_path_in_text_is_its_src_urn_as_the_console_links_it(self, log_trace, monkeypatch):
        monkeypatch.setattr(log_trace, "tree", lambda: self.TREE)
        hits = log_trace.scanned("see jobs/util.py and ./README.md, not https://x.io/README.md nor nope/gone.py")
        assert [h["urn"] for h in hits] == ["urn:tkt:src:git::plugins/jobs/util.py", "urn:tkt:src:git::README.md"]

    def test_a_template_urn_names_nothing(self, log_trace):
        assert log_trace.scanned("close as urn:tkt:job:<id>, or urn:tkt:job:$TKT_JOB, in urn:tkt:job:j1") == [
            {"line": 1, "urn": "urn:tkt:job:j1"}
        ]

    def test_a_move_is_typed_by_what_it_reaches(self, log_trace):
        assert log_trace.move("urn:tkt:mcp:tools:tkt/harness/heal") == "tool"
        assert log_trace.move(A) == "file"
        assert (log_trace.move(TICKET), log_trace.move("urn:tkt:job")) == ("trace", "trace")

    def test_a_job_s_topo_view_is_the_trace_of_its_log(self, log_trace, tmp_path, monkeypatch):
        from libtkt.jobs import Job, ledger

        (tmp_path / "j1").mkdir()
        (tmp_path / "j1" / "log").write_text("after urn:tkt:job:j2\nused urn:tkt:mcp:tools:tkt/harness/heal\n")
        monkeypatch.setattr(ledger, "jobs_dir", lambda: str(tmp_path))
        job = Job("job", "j1")
        g = job.render_json_topo()
        assert job.exists() and not Job("job", "j2").exists() and "topo" in Job.views
        assert [(e["target"], e["relation"]) for e in g["edges"]] == [(self.OTHER, "trace"), (self.TOOL, "tool")]
        assert g["nodes"][0]["body"] == "[j1](/ext/tkt/plugin/jobs/job/j1)"

    def test_drawn_an_empty_trace_is_its_root_alone(self, log_trace, harness):
        g = log_trace.drawn(harness.Trace(), "urn:tkt:job:j1")
        assert [n["id"] for n in g["nodes"]] == ["urn:tkt:job:j1"] and g["edges"] == []

    def test_no_engine_is_said(self, log_trace, monkeypatch):
        monkeypatch.setattr(log_trace, "engine", lambda: [])
        with pytest.raises(RuntimeError, match="no js engine"):
            log_trace.scanned("urn:tkt:ticket:abc123")


class TestPieces:
    def test_only_given_items_count_each_by_its_kind(self, harness, items):
        pieces = harness.Pieces(items=[items.prompt, items.resource, items.tool, items.withheld, items.failed])
        assert (pieces.prompts, pieces.resources, pieces.tools) == ([items.prompt], [items.resource], [items.tool])

    def test_used_says_what_became_of_every_item(self, harness, items):
        pieces = harness.Pieces(items=[items.prompt, items.failed])
        assert pieces.used == [
            {"ref": "urn:tkt:mcp:prompts:roles/planner", "kind": "prompts", "status": "given", "why": ""},
            {"ref": "file:///gone", "kind": "resources", "status": "failed", "why": "404"},
        ]

    def test_instructions_are_metadata_then_notes_then_prompts(self, harness, items):
        pieces = harness.Pieces(
            items=[items.prompt, items.resource],
            notes=["n1"],
            metadata={"frame": "F", "tags": ["a", "b"], "blank": " "},
        )
        assert pieces.instructions == "frame: F\ntags: a\ntags: b\nnotes: n1\n\nMCP prompt roles/planner:\nPlan well."

    def test_nothing_to_tell_is_no_instructions(self, harness):
        assert harness.Pieces(prompt="draw").instructions == ""

    def test_the_request_follows_what_it_reads(self, harness, items):
        pieces = harness.Pieces(
            prompt="draw", history=["<a> hi", "<b> yo"], items=[items.prompt, items.resource, items.tool]
        )
        read = "The conversation so far, oldest first:\n<a> hi\n<b> yo\n\nMCP resource file:///notes.md:\nnotes\n\n"
        listing = "MCP tool tkt/wiki/show, which needs the gateway to call:\n{}\n\n"
        assert pieces.request(listings=True) == read + listing + "Request: draw"
        assert pieces.request(listings=False) == read + "Request: draw"

    def test_no_prompt_asks_to_follow_the_instructions(self, harness):
        assert harness.Pieces().request(listings=True) == "Request: none was said; follow the instructions above"

    def test_a_section_is_labelled_by_its_heading_its_resource_and_its_urn(self, harness, shows):
        shows("# Title\n\n## Plan\n\nstep one\n\n## Notes\n\nlater")
        source = harness.PrimarySource(ref="urn:tkt:ticket:abc123", at="plan")
        assert source.text == "## Plan\n\nstep one"
        assert source.label == "section Plan of ticket abc123, " + source.ref
        assert harness.PrimarySource(ref="urn:tkt:ticket:abc123").label == "ticket abc123"

    def test_the_source_follows_a_text_when_it_has_any(self, harness, shows):
        shows("# Title")
        source = harness.PrimarySource(ref="urn:tkt:ticket:abc123")
        assert harness.Pieces(source=source).with_source("text") == "text\n\nticket abc123:\n# Title"
        assert harness.Pieces().with_source("text") == "text"

    def test_a_source_with_no_text_is_left_out(self, harness, shows):
        shows("  \n")
        assert harness.Pieces(source=harness.PrimarySource(ref="urn:tkt:ticket:abc123")).with_source("text") == "text"

    def test_repr_counts_the_items_by_status(self, harness, items):
        pieces = harness.Pieces(prompt="draw", items=[items.prompt, items.resource, items.failed], notes=["n"])
        assert repr(pieces) == "Pieces('draw', items=[2 given, 1 failed], notes=1)"


class TestInstructionRun:
    @pytest.fixture
    def ran(self, harness, monkeypatch):
        """Stands in for the agent's run, keeping what each was asked."""
        calls = []

        def run(agent, pieces, timeout=300, cwd=None, needs=()):
            calls.append(SimpleNamespace(agent=agent, pieces=pieces, timeout=timeout, cwd=cwd, needs=needs))
            return "said"

        monkeypatch.setattr(harness.Agent, "run", run)
        monkeypatch.delenv("TKT_DB", raising=False)
        return calls

    def test_nothing_to_ask_is_refused(self, harness, configured, ran):
        with pytest.raises(harness.AIL.Exception, match="an instruction needs a request"):
            harness.AIL(agent="opus", request="  ").run()
        assert ran == []

    def test_its_agent_runs_the_pieces_and_the_reply_keeps_the_ail(self, harness, configured, ran):
        ail = harness.AIL(agent="opus", request="draw", history=["<a> hi"])
        reply = ail.run(timeout=7)
        assert isinstance(reply, harness.AIL.Reply) and reply.data == "said"
        assert reply.metadata == {"ail": ail.to_json(), "used": []} and reply.used == []
        assert (ran[0].agent.name, ran[0].timeout, ran[0].cwd) == ("opus", 7, None)
        assert (ran[0].pieces.prompt, ran[0].pieces.history, ran[0].pieces.metadata) == ("draw", ["<a> hi"], {})

    def test_its_needs_go_to_an_agent_that_grants_them(self, harness, configured, ran):
        configured(agents=dict(AGENTS, web=WEB_AGENT))
        harness.AIL(agent="web", request="look", needs=["harness/web"]).run()
        assert ran[0].needs == ["harness/web"]

    def test_needs_an_agent_cannot_grant_are_refused_before_it_runs(self, harness, configured, ran):
        with pytest.raises(harness.Agent.Exception, match="agent opus cannot grant 'harness/web'"):
            harness.AIL(agent="opus", request="look", needs=["harness/web"]).run()
        assert ran == []

    def test_no_agent_is_the_one_the_config_names(self, harness, configured, ran):
        configured(agent="qwen")
        reply = harness.AIL(request="draw").run()
        assert ran[0].agent.name == "qwen" and reply.metadata["ail"]["agent"] == "qwen"

    def test_the_frame_is_told_as_metadata(self, harness, configured, ran):
        harness.AIL(agent="opus", request="draw", frame="F").run()
        assert ran[0].pieces.metadata == {"frame": "F"} and ran[0].pieces.instructions == "frame: F"

    def test_a_library_alone_is_enough_to_ask(self, harness, configured, ran, items, monkeypatch):
        monkeypatch.setattr(harness.Library, "read", lambda library: [items.prompt])
        reply = harness.AIL(agent="opus", library=[{"ref": items.prompt.ref, "arguments": {}}]).run()
        assert reply.used == [items.prompt.used]

    def test_the_run_is_in_the_trackers_folder(self, harness, configured, ran, monkeypatch, tmp_path):
        monkeypatch.setenv("TKT_DB", str(tmp_path / "tracker.fossil"))
        harness.AIL(agent="opus", request="draw").run()
        harness.AIL(agent="opus", request="draw").run(cwd="/elsewhere")
        assert [r.cwd for r in ran] == [str(tmp_path), "/elsewhere"]


class TestInstructionToolRun:
    @pytest.fixture
    def gateway(self, harness, monkeypatch):
        """Stands in for the gateway's client, answering a tool call with what the test sets."""
        from libtkt.harness import ail

        seen = SimpleNamespace(calls=[], timeout=None, answer={})

        class Client:
            def __init__(self, timeout=20):
                seen.timeout = timeout

            def request(self, method, params=None):
                seen.calls.append((method, params))
                return seen.answer

        monkeypatch.setattr(ail, "Client", Client)
        return seen

    def test_a_tool_is_called_with_the_instruction_less_its_tool(self, harness, gateway):
        made = {"data": "```mermaid```", "metadata": {"tool": {"name": "diagrammer"}}}
        gateway.answer = {"content": [{"type": "text", "text": json.dumps(made)}]}
        ail = harness.AIL(agent="opus", request="draw", tool=DIAGRAMMER)
        reply = ail.run(timeout=10)
        assert isinstance(reply, harness.Tool.Reply)
        assert (reply.data, reply.metadata) == (made["data"], made["metadata"])
        assert gateway.timeout == 30
        assert gateway.calls == [
            ("tools/call", {"name": "tkt/planner/diagrammer", "arguments": dict(ail.to_json(), tool=None)})
        ]

    def test_a_task_runs_in_this_process_and_calls_no_gateway(self, harness, configured, gateway, monkeypatch):
        from libtkt.harness import tools

        configured(agents={"coder": {"backend": "cli", "template": "anthropic/c", "grants": list(tools.Task.NEEDS)}})
        asked = []
        monkeypatch.setattr(harness.Agent, "run", lambda agent, pieces, **named: asked.append(pieces) or "did it")
        reply = harness.AIL(agent="coder", request="go", tool="urn:tkt:mcp:tools:tkt/harness/instruct").run()
        assert reply.data == "did it" and reply.metadata["tool"]["name"] == "instruct"
        assert len(asked) == 1 and gateway.calls == []

    def test_a_tool_that_fails_says_why(self, harness, gateway):
        gateway.answer = {"isError": True, "content": [{"type": "text", "text": " no valid diagram \n"}]}
        with pytest.raises(harness.AIL.Exception, match="^no valid diagram$"):
            harness.AIL(request="draw", tool=DIAGRAMMER).run()

    def test_a_tool_that_fails_without_a_word_still_says_so(self, harness, gateway):
        gateway.answer = {"isError": True}
        with pytest.raises(harness.AIL.Exception, match="the tool failed"):
            harness.AIL(request="draw", tool=DIAGRAMMER).run()


class TestQueryReply:
    def reply(self, harness, data, **query):
        return harness.AQL.Reply(data=data, metadata={"aql": harness.AQL(schema=SCHEMA, **query).to_json()})

    def test_the_fields_named_are_the_ones_asked(self, harness):
        r = self.reply(
            harness, {"severity": "Minor", "why": None}, fields=["why", "severity"], known={"subsystem": "core"}
        )
        assert (r.asked, r.resolved, r.unresolved, r.pending) == (["severity", "why"], ["severity"], ["why"], [])

    def test_with_no_fields_named_every_one_not_known_is_asked(self, harness):
        r = self.reply(harness, {"severity": "Minor", "why": "x"}, known={"subsystem": "core"})
        assert (r.asked, r.resolved, r.unresolved) == (["severity", "why"], ["severity", "why"], [])

    def test_what_is_neither_asked_nor_known_is_pending(self, harness):
        r = self.reply(harness, {}, fields=["severity"], known={"why": "x"})
        assert (r.unresolved, r.pending) == (["severity"], ["subsystem"])

    def test_the_query_comes_back_from_the_metadata(self, harness):
        q = harness.AQL(schema=SCHEMA, prompt="p", fields=["why"], clean=["strip"])
        assert harness.AQL.Reply(metadata={"aql": q.to_json()}).aql == q
        assert harness.AQL.Reply().aql == harness.AQL()


class TestQuery:
    def test_but_changes_only_what_is_named(self, harness):
        q = harness.AQL(schema=SCHEMA, prompt="p", retries=1)
        assert q.but(prompt="q", partial=False) == harness.AQL(schema=SCHEMA, prompt="q", retries=1, partial=False)
        assert q.prompt == "p"

    def test_repr_shows_what_is_set(self, harness):
        q = harness.AQL(
            schema=SCHEMA, prompt="p", input="12345", known={"why": "x"}, model="opus", partial=False, clean=["strip"]
        )
        assert (
            repr(q)
            == "AQL([severity, subsystem, why], prompt='p', input=5 chars, known=[why], model=opus, whole=True, clean=[strip])"
        )
        assert repr(harness.AQL(schema=SCHEMA, fields=["why"])) == "AQL([why])"

    def test_a_request_drops_what_is_not_set(self, harness, configured):
        req = harness.AQL(schema=SCHEMA, prompt="p").request()
        assert req == {
            "schema": SCHEMA,
            "prompt": "p",
            "input": "",
            "fields": None,
            "known": {},
            "partial": True,
            "retries": 2,
            "clean": [],
            "op": "query",
        }

    def test_a_request_keeps_a_timeout_and_what_else_is_given(self, harness, configured):
        req = harness.AQL(schema=SCHEMA, timeout=5).request("validate", data={"why": "x"})
        assert (req["timeout"], req["op"], req["data"]) == (5, "validate", {"why": "x"})

    def test_only_a_query_is_sent_its_model(self, harness, configured):
        q = harness.AQL(schema=SCHEMA, model="llm {prompt}")
        assert q.request()["model"] == {"command": "llm {prompt}"}
        assert "model" not in q.request("validate") and "model" not in q.request("schema")

    def test_about_fills_the_query_from_an_instruction(self, harness, configured, items, monkeypatch, shows):
        monkeypatch.setattr(harness.Library, "read", lambda library: [items.prompt, items.tool])
        shows("# Title")
        ail = harness.AIL(
            agent="opus",
            request="draw",
            frame="F",
            history=["<a> hi"],
            source="urn:tkt:ticket:abc123",
            library=[{"ref": items.prompt.ref, "arguments": {}}],
        )
        q = harness.AQL(schema=SCHEMA, known={"why": "x"}, timeout=9, clean=["strip"]).about(ail)
        assert q.prompt == "F\n\nMCP prompt roles/planner:\nPlan well."
        assert q.input == (
            "The conversation so far, oldest first:\n<a> hi\n\n"
            "MCP tool tkt/wiki/show, which needs the gateway to call:\n{}\n\n"
            "Request: draw\n\nticket abc123:\n# Title"
        )
        assert (q.known, q.model, q.partial, q.timeout, q.clean, q.schema) == ({}, "opus", False, 9, ["strip"], SCHEMA)

    def test_about_takes_a_timeout_of_its_own_and_no_agent_is_no_model(self, harness, configured):
        q = harness.AQL(schema=SCHEMA, timeout=9).about(harness.AIL(request="draw"), 30)
        assert (q.timeout, q.model, q.prompt, q.input) == (30, None, "", "Request: draw")


class TestQueryModel:
    def test_none_given_and_none_configured_is_none(self, harness, configured):
        assert harness.AQL().sent_model() is None

    def test_an_object_is_sent_as_it_is(self, harness, configured):
        assert harness.AQL(model={"base_url": "http://x/v1", "model": "m"}).sent_model() == {
            "base_url": "http://x/v1",
            "model": "m",
        }

    @pytest.mark.parametrize("template", ["llm {prompt}", ["llm", "-p", "{prompt}"], ["llm"]])
    def test_a_template_is_a_command(self, harness, configured, template):
        assert harness.AQL(model=template).sent_model() == {"command": template}

    def test_an_agents_name_is_its_command(self, harness, configured):
        assert harness.AQL(model="opus").sent_model() == {"command": AGENTS["opus"]}

    def test_a_classifier_is_found_before_an_agent_of_its_name(self, harness, configured):
        configured(harness={"classifiers": {"opus": "fast {prompt}", "quick": {"backend": "cli", "cmd": "q {prompt}"}}})
        assert harness.AQL(model="opus").sent_model() == {"command": "fast {prompt}"}
        assert harness.AQL(model="quick").sent_model() == {"command": "q {prompt}"}

    def test_the_configured_classifier_stands_in_for_no_model(self, harness, configured):
        configured(classifier="llm {prompt}")
        assert harness.AQL().sent_model() == {"command": "llm {prompt}"}
        configured(classifier="llm {prompt}", harness={"classifier": "opus"})
        assert harness.AQL().sent_model() == {"command": AGENTS["opus"]}
        assert harness.AQL(model="other {prompt}").sent_model() == {"command": "other {prompt}"}

    def test_a_provider_name_is_sent_as_it_is(self, harness, configured):
        assert harness.AQL(model="anthropic:claude-haiku").sent_model() == "anthropic:claude-haiku"

    def test_a_name_the_config_lacks_is_refused(self, harness, configured):
        with pytest.raises(harness.AQL.Exception, match="no classifier or agent named 'nope' in the config") as e:
            harness.AQL(model="nope").sent_model()
        assert e.value.response == {"error": "no classifier or agent named 'nope' in the config"}

    def test_an_inference_agent_is_sent_as_its_model_and_service(self, harness, configured):
        configured(services={"llama": {"kind": "inference", "port": 8081}})
        assert harness.AQL(model="qwen").sent_model() == {"model": "qwen3", "base_url": "http://127.0.0.1:8081/v1"}

    def test_an_agent_on_no_inference_service_is_refused(self, harness, configured):
        with pytest.raises(harness.AQL.Exception, match="backend 'llama' is neither cli nor an inference service"):
            harness.AQL(model="qwen").sent_model()

    def test_needs_are_granted_in_the_agents_command(self, harness, configured):
        configured(agents={"web": WEB_AGENT})
        assert harness.AQL(model="web", needs=["harness/web"]).sent_model() == {"command": WEB_COMMAND}

    @pytest.mark.parametrize("model", ["llm {prompt}", "opus"])
    def test_needs_a_cli_command_cannot_grant_are_refused(self, harness, configured, model):
        with pytest.raises(harness.AQL.Exception, match="cannot grant"):
            harness.AQL(model=model, needs=["harness/web"]).sent_model()

    def test_needs_with_no_model_are_refused(self, harness, configured):
        with pytest.raises(harness.AQL.Exception, match="no model to grant harness/web"):
            harness.AQL(needs=["harness/web"]).sent_model()

    def test_needs_are_not_sent_to_aql(self, harness, configured):
        assert "needs" not in harness.AQL(needs=["harness/web"]).request("schema")


class TestQueryCapabilities:
    @pytest.fixture
    def served(self, configured, monkeypatch):
        """Sets the config with the llama service up and the gateway at one address."""
        from libtkt import mcp

        def put(agents=AGENTS):
            configured(agents=agents, services={"llama": {"kind": "inference", "port": 8081}})

        monkeypatch.setattr(mcp.Mcp, "gateway", "http://hub/mcp")
        put()
        return put

    @pytest.mark.parametrize("model", ["qwen", "anthropic:claude-haiku", {"base_url": "http://x/v1", "model": "m"}])
    def test_a_model_pydantic_runs_is_sent_the_needs_pydantic_form(self, harness, served, model):
        req = harness.AQL(model=model, prompt="Answer.", needs=["harness/web"]).request()
        assert req["capabilities"] == [{"class": "WebFetch", "local": True}]
        assert req["prompt"] == "Answer.\n\nSearch by fetching."

    def test_the_projects_files_are_the_trackers_folder(self, harness, served, monkeypatch, tmp_path):
        monkeypatch.setenv("TKT_DB", str(tmp_path / ".tkt.fossil"))
        req = harness.AQL(model="qwen", prompt="Answer.", needs=["project/read"]).request()
        assert [c.get("root_dir") or c.get("working_dir") for c in req["capabilities"]] == [str(tmp_path)] * 2

    def test_a_need_that_is_no_grant_is_refused_though_the_agent_lists_it(self, harness, served):
        served(agents=dict(AGENTS, qwen={"backend": "llama", "model": "qwen3", "grants": ["harness/nope"]}))
        with pytest.raises(harness.AQL.Exception, match="no grant 'harness/nope'"):
            harness.AQL(model="qwen", needs=["harness/nope"]).request()

    def test_a_cli_agent_is_granted_by_its_command_and_told_its_grants_rules(self, harness, served):
        served(agents={"web": WEB_AGENT})
        req = harness.AQL(model="web", prompt="Answer.", needs=["harness/web"]).request()
        assert req["model"] == {"command": WEB_COMMAND} and "capabilities" not in req
        assert req["prompt"] == "Answer.\n\nSearch by fetching."

    def test_a_cli_run_is_told_its_grants_rules_before_its_request(self, harness, served, monkeypatch):
        served(agents={"web": WEB_AGENT})
        agent, ran = harness.Agent.named("web"), {}
        monkeypatch.setattr(
            type(agent), "fill", lambda self, command, prompt, fields=None: ran.update(prompt=prompt) or ["true"]
        )
        agent.run("Do it.", needs=["harness/web"])
        assert ran["prompt"].index("What you are allowed:\n\nSearch by fetching.") < ran["prompt"].index("Do it.")

    def test_no_needs_send_no_capabilities(self, harness, served):
        assert "capabilities" not in harness.AQL(model="qwen").request()

    def test_the_gateway_in_a_command_is_its_address_and_flags_follow_names(self, harness, served):
        import shlex

        agent = harness.Agent.of(
            {"backend": "cli", "template": "anthropic/c", "grants": ["mcp/gateway", "harness/tkt"]}, "a"
        )
        who = '"headers":{"X-Tkt-Bot":"$TKT_BOT","X-Tkt-Job":"$TKT_JOB"}'
        flag = '--mcp-config={"mcpServers":{"tkt":{"type":"http","url":"http://hub/mcp",%s}}}' % who
        said = shlex.split(agent.granted(["mcp/gateway", "harness/tkt"]))
        assert said == ["c", "{prompt}", "--allowedTools", "mcp__tkt", "Bash(tkt:*)", flag]

    def test_the_gateway_in_a_pydantic_form_is_its_address(self, harness, served):
        assert harness.AQL(model="qwen", needs=["mcp/gateway"]).request()["capabilities"] == [
            {"class": "MCP", "url": "http://hub/mcp", "local": True, "id": "tkt"}
        ]

    def test_an_agent_is_able_to_grant_only_what_its_config_lists(self, harness, configured):
        agent = harness.Agent.of({"backend": "cli", "template": "anthropic/c", "grants": ["harness/tkt"]})
        assert agent.able(harness.agent.SKILLED) == ["harness/tkt"]


class TestAgentGrants:
    def test_no_needs_leave_grants_empty(self, harness, configured):
        assert harness.Agent.of(WEB_AGENT, "a").command == "c {prompt} "
        assert harness.Agent.of({"backend": "cli", "cmd": ["c", "{prompt}", "{grants}"]}).command == ["c", "{prompt}"]

    def test_a_template_without_grants_is_unchanged(self, harness):
        assert harness.Agent.of(["claude", "-p", "{prompt}"]).command == ["claude", "-p", "{prompt}"]

    def test_needs_fill_grants_in_its_command(self, harness, configured):
        assert harness.Agent.of(WEB_AGENT, "a").granted(["harness/web"]) == WEB_COMMAND

    def test_a_word_that_is_not_plain_is_double_quoted(self, harness, configured):
        agent = harness.Agent.of({"backend": "cli", "template": "anthropic/c", "grants": ["harness/tkt"]}, "a")
        assert agent.granted(["harness/tkt"]) == 'c {prompt} --allowedTools "Bash(tkt:*)"'

    def test_a_need_it_does_not_list_is_refused(self, harness, configured):
        with pytest.raises(harness.Agent.Exception, match="agent a cannot grant 'project/shell'"):
            harness.Agent.of(WEB_AGENT, "a").granted(["project/shell"])

    def test_a_cmd_with_no_grants_placeholder_cannot_be_granted(self, harness, configured):
        with pytest.raises(harness.Agent.Exception, match="its cmd has no {grants}"):
            harness.Agent.of(dict(WEB_AGENT, template="anthropic/bare"), "a").granted(["harness/web"])

    def test_an_inference_agent_grants_what_its_config_lists(self, harness):
        agent = harness.Agent.of({"backend": "llama", "model": "m", "grants": ["harness/web"]}, "q")
        agent.check(["harness/web"])
        with pytest.raises(harness.Agent.Exception, match="cannot grant 'project/shell'"):
            agent.check(["project/shell"])

    def test_the_shipped_project_automation_grant_runs_make_and_nothing_else(self):
        plugins = Path(__file__).parent.parent / "plugins"
        shipped = json.loads((plugins / "project" / "tkt.json").read_text())["grants"]["project/automation"]
        assert shipped["capabilities"] == [{"commands": ["make"]}]

    def test_the_shipped_project_shell_grant_reads_git_but_never_writes_it(self):
        plugins = Path(__file__).parent.parent / "plugins"
        shipped = json.loads((plugins / "project" / "tkt.json").read_text())["grants"]["project/shell"]
        commands = shipped["capabilities"][0]["commands"]
        assert commands[0] == "*" and "!git" not in commands
        assert {"!git commit", "!git push", "!git reset", "!git checkout", "!git add", "!git -C"} <= set(commands)
        assert not {"!git status", "!git diff", "!git log", "!git show", "!git check-ignore"} & set(commands)

    def test_every_shipped_agent_lists_grants_that_are_defined(self):
        plugins = Path(__file__).parent.parent / "plugins"
        shipped = {p.parent.name: json.loads(p.read_text()) for p in plugins.glob("*/tkt.json")}
        defined = {name for own in shipped.values() for name in own.get("grants") or {}}
        for own in shipped.values():
            for agent in dict(own.get("agents") or {}, **(own.get("classifiers") or {})).values():
                listed = agent.get("grants", []) if isinstance(agent, dict) else []
                assert isinstance(listed, list) and set(listed) <= defined

    def test_the_release_review_needs_project_automation_beside_its_reading(self, harness):
        import importlib

        needs = importlib.import_module("libtkt.project.tools").release_review.needs
        assert "project/read" in needs and "project/automation" in needs


class TestQueryRun:
    @pytest.fixture
    def uvx(self, harness, monkeypatch):
        """Stands in for the uvx script, answering each request with what the test sets."""
        seen = SimpleNamespace(calls=[], answer={})

        def run(request, script=None):
            seen.calls.append((request, script))
            return seen.answer

        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", run)
        return seen

    def test_a_query_is_sent_and_its_reply_keeps_the_query(self, harness, configured, uvx):
        uvx.answer = {"data": {"why": "x"}}
        q = harness.AQL(schema=SCHEMA, prompt="p", fields=["why"])
        reply = q.run()
        assert isinstance(reply, harness.AQL.Reply)
        assert (reply.data, reply.metadata, reply.resolved) == ({"why": "x"}, {"aql": q.to_json()}, ["why"])
        assert uvx.calls == [(q.request("query"), "aql")]

    def test_data_given_is_checked_in_the_models_place(self, harness, configured, uvx):
        uvx.answer = {"data": {"why": "x"}}
        q = harness.AQL(schema=SCHEMA, model="opus")
        assert q.run({"why": " x "}).data == {"why": "x"}
        assert uvx.calls == [(q.request("validate", data={"why": " x "}), "aql")]
        assert uvx.calls[0][0]["op"] == "validate" and "model" not in uvx.calls[0][0]

    def test_a_reply_with_no_data_is_empty(self, harness, configured, uvx):
        assert harness.AQL(schema=SCHEMA).run().data == {}

    def test_an_error_is_raised_with_the_response(self, harness, configured, uvx):
        uvx.answer = {"error": "2 validation errors", "errors": [{"loc": ["why"]}]}
        with pytest.raises(harness.AQL.Exception, match="2 validation errors") as e:
            harness.AQL(schema=SCHEMA).run()
        assert e.value.response == uvx.answer

    def test_the_schema_is_the_scripts_response(self, harness, configured, uvx):
        uvx.answer = {"schema": {"title": "ticket"}, "fields": ["why"]}
        assert harness.AQL(schema=SCHEMA).pydantic_schema() == uvx.answer
        assert uvx.calls[0][0]["op"] == "schema"

    def test_it_is_the_runner_harness_gives_for_aql(self, harness):
        assert harness.plugin.runners["aql"] is harness.AQL


class TestQueryOfStep:
    ACTION = {
        "name": "elaborate",
        "model": "opus",
        "steps": [
            {"name": "one", "fields": {"why": "Why it matters."}, "prompt": "P1"},
            {"name": "two", "fields": {"severity": ["Minor"], "subsystem": None}, "prompt": "P2", "model": "qwen"},
        ],
    }

    @pytest.fixture
    def schemas(self, harness, monkeypatch):
        """Stands in for the ticket schema, which the tracker holds: each field named, as an empty property."""
        from libtkt import jobs

        monkeypatch.setattr(jobs, "action_schema", lambda fields: {"properties": dict.fromkeys(fields, {})})

    def test_a_step_is_its_fields_prompt_and_the_ticket_as_shown(self, harness, schemas, shows):
        shows("# Title\n\nbody")
        q = harness.AQL.of_step(self.ACTION, {"ticket": "abc123"}, "one", known={"severity": "Minor"})
        assert q == harness.AQL(
            schema={"properties": {"why": {}}},
            prompt="P1",
            input="# Title\n\nbody",
            fields=["why"],
            known={"severity": "Minor"},
            model="opus",
        )

    def test_a_steps_own_model_wins(self, harness, schemas, shows):
        shows("# Title")
        q = harness.AQL.of_step(self.ACTION, {"ticket": "abc123"}, "two")
        assert (q.fields, q.known, q.model) == (["severity", "subsystem"], {}, "qwen")

    def test_an_action_with_no_steps_is_one_step(self, harness, schemas, shows):
        shows("# Title")
        q = harness.AQL.of_step({"fields": {"why": "Why."}, "prompt": "P"}, {"ticket": "abc123"})
        assert (q.prompt, q.fields, q.model) == ("P", ["why"], None)

    @pytest.mark.parametrize(
        "step, said",
        [
            ({"prompt": "P"}, "an aql step takes fields, as an object, or empties"),
            ({"fields": {}, "prompt": "P"}, "an aql step takes fields, as an object, or empties"),
            ({"fields": ["why"], "prompt": "P"}, "an aql step takes fields, as an object, or empties"),
            ({"fields": {"why": "Why."}}, "an aql step takes a prompt"),
        ],
    )
    def test_a_step_without_fields_and_a_prompt_is_refused(self, harness, schemas, step, said):
        with pytest.raises(ValueError, match=said):
            harness.AQL.of_step(step, {"ticket": "abc123"})

    def test_no_ticket_is_refused(self, harness, schemas):
        with pytest.raises(ValueError, match="an aql action with fields runs on a ticket"):
            harness.AQL.of_step(self.ACTION, {}, "one")


class TestQueryVerdict:
    ACTION = {"verdict": {"field": "ready", "map": {"yes": "pass", "no": "fail"}, "else": "unsure", "why": "why"}}

    def test_the_map_gives_the_word_and_the_why_field_the_reason(self, harness):
        assert harness.AQL.verdict(self.ACTION, {"ready": "no", "why": "no repro"}, ["ready", "why"]) == {
            "word": "fail",
            "why": "no repro",
        }

    def test_a_value_the_map_lacks_takes_the_fallback(self, harness):
        assert harness.AQL.verdict(self.ACTION, {"ready": "maybe"}, ["ready"]) == {"word": "unsure", "why": ""}

    def test_no_fallback_and_no_mapped_value_is_no_verdict(self, harness):
        action = {"verdict": {"field": "ready", "map": {"yes": "pass"}}}
        assert harness.AQL.verdict(action, {"ready": "no"}, ["ready"]) is None

    def test_a_field_no_step_asked_for_is_no_verdict(self, harness):
        assert harness.AQL.verdict(self.ACTION, {"ready": "yes"}, ["why"]) is None

    def test_an_action_with_no_rule_has_no_verdict(self, harness):
        assert harness.AQL.verdict({}, {"ready": "yes"}, ["ready"]) is None
        assert harness.AQL.verdict({"verdict": "pass"}, {"ready": "yes"}, ["ready"]) is None


class TestTask:
    """A task: a tool whose prompt frames a free run of the agent, with no aql, and whose action is a bot's."""

    @pytest.fixture
    def tasks(self, harness):
        from libtkt.harness import tools

        return tools

    @pytest.fixture
    def ran(self, harness, monkeypatch):
        """The instructions the agent was given, each answered with the same text."""
        seen = []

        def run(self, timeout=None, cwd=None):
            seen.append(self)
            return harness.AIL.Reply(data="did it", metadata={})

        monkeypatch.setattr(harness.AIL, "run", run)
        return seen

    def test_dispatch_and_instruct_are_harness_tasks(self, harness, tasks):
        for name in ("dispatch", "instruct"):
            assert isinstance(harness.TOOLS[name], tasks.Task)
            assert harness.TOOLS[name].plugin.name == "harness"

    def test_its_frame_is_its_prompt_text_between_the_opening_and_the_rules(self, tasks):
        assert tasks.dispatch.frame() == "\n\n".join((tasks.PRELUDE, tasks.DISPATCH, tasks.RULES))
        assert tasks.instruct.frame() == "\n\n".join((tasks.PRELUDE, tasks.INSTRUCT, tasks.RULES))

    def test_it_needs_a_coding_agents_grants_and_its_own(self, tasks):
        task = tasks.Task(prompt="p", needs=["harness/web", "harness/tkt"])
        assert task.needs == list(tasks.Task.NEEDS) + ["harness/web"]

    def test_it_runs_the_instruction_on_the_agent_framed_and_without_a_tool(self, harness, tasks, ran):
        asked = harness.AIL(
            agent="opus", request="go", tool="urn:tkt:mcp:tools:tkt/harness/dispatch", needs=["harness/web"]
        )
        got = tasks.dispatch.run(asked)
        (told,) = ran
        assert (told.tool, told.agent, told.request, told.frame) == (None, "opus", "go", tasks.dispatch.frame())
        assert told.needs == list(tasks.Task.NEEDS) + ["harness/web"]
        assert got.data == "did it"
        assert got.metadata["tool"] == {"name": "dispatch", "agent": "opus", "needs": told.needs}

    def test_its_action_is_a_bot_of_its_name_into_its_sinks(self, tasks):
        assert tasks.dispatch.action == {
            "name": "dispatch",
            "label": "Dispatch",
            "icon": "speakerphone",
            "tags": ["content", "tools"],
            "urn": tasks.BODIES,
            "ui": {"extends": "ui.bot", "bot": "dispatch", "sinks": ["log"]},
        }

    def test_instruct_asks_for_instructions(self, tasks):
        assert list(tasks.instruct.action["ui"]["ask"]) == ["instructions"]
        assert tasks.instruct.action["ui"]["bot"] == "instruct"

    def test_heal_is_for_whole_tickets_and_asks_nothing(self, tasks):
        assert tasks.heal.action["urn"] == ["urn:tkt:ticket:*"]
        assert tasks.heal.action["ui"] == {"extends": "ui.bot", "bot": "heal", "sinks": ["log"]}
        assert tasks.heal.frame() == "\n\n".join((tasks.PRELUDE, tasks.HEAL, tasks.RULES))
        assert tasks.heal.action["tags"] == tasks.instruct.action["tags"] == ["content", "tools"]

    def test_a_task_writes_for_itself_so_its_reply_goes_only_to_its_log(self, tasks):
        assert tasks.instruct.action["ui"]["sinks"] == ["log"]
        assert tasks.Task(prompt="p", urn=["urn:tkt:ticket:*"], sinks=["note"]).action["ui"]["sinks"] == ["log"]

    def test_one_with_no_urn_has_no_action(self, tasks):
        assert tasks.Task(prompt="p").action is None

    def test_declare_makes_and_registers_one_of_its_class_by_the_functions_name(self, harness, tasks):
        assert tasks.dispatch is harness.TOOLS["dispatch"]
        assert (tasks.dispatch.name, tasks.dispatch.fn.__name__) == ("dispatch", "dispatch")
        assert tasks.dispatch.description.startswith("A resource or a section of one run as the request")


class TestToolOrTask:
    """A tool's reply is data held to a schema, and a task's is the agent's own text, whichever model runs either."""

    MODELS = ["opus", "qwen", "anthropic:claude-haiku", "llm {prompt}"]

    @pytest.fixture
    def tasks(self, harness):
        from libtkt.harness import tools

        return tools

    @pytest.fixture
    def asked(self, harness, configured, monkeypatch):
        """The requests sent across to aql, each answered with the same data, with the llama service up."""
        configured(services={"llama": {"kind": "inference", "port": 8081}})
        sent = []
        monkeypatch.setattr(
            harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": {"why": "x"}}
        )
        return sent

    @pytest.mark.parametrize("model", MODELS)
    def test_a_tools_reply_is_data_asked_for_by_its_schema_of_any_model(self, harness, asked, model):
        tool = harness.Tool(prompt="Judge it.", aql=harness.AQL(schema=SCHEMA))
        tool.fn, tool.name = (lambda reply: dict(reply.data, made=True)), "judged"
        got = tool.run(harness.AIL(agent=model, request="this one"))
        assert [r["schema"] for r in asked] == [SCHEMA]
        assert got.data == {"why": "x", "made": True} and got.metadata["tool"]["name"] == "judged"

    @pytest.mark.parametrize("model", MODELS)
    def test_a_tasks_reply_is_the_agents_text_and_no_schema_is_asked_of_any_model(
        self, harness, tasks, asked, monkeypatch, model
    ):
        monkeypatch.setattr(
            harness.AIL, "run", lambda self, timeout=None, cwd=None: harness.AIL.Reply(data="did it", metadata={})
        )
        got = tasks.dispatch.run(harness.AIL(agent=model, request="go"))
        assert got.data == "did it" and asked == []

    def test_a_tool_declared_with_no_aql_is_refused(self, harness):
        before = dict(harness.TOOLS)
        with pytest.raises(ValueError, match="unheld is a tool, its reply data held to a schema: it needs an aql"):

            @harness.Tool.declare(prompt="p")
            def unheld(reply):
                return reply.data

        assert dict(harness.TOOLS) == before

    def test_a_task_declared_with_an_aql_is_refused(self, harness, tasks):
        before = dict(harness.TOOLS)
        with pytest.raises(ValueError, match="held is a task, its reply the agent's own text: it takes no aql"):

            @tasks.Task.declare(prompt="p", aql=harness.AQL(schema=SCHEMA))
            def held(reply):
                return reply.data

        assert dict(harness.TOOLS) == before

    def test_a_reader_tool_is_held_as_any_tool_is(self, harness, tasks):
        assert harness.Tool.HELD and harness.ReaderTool.HELD and not tasks.Task.HELD


class TestReaderTool:
    """A reader tool: a tool whose prompt sends the model to the project's files, so reading them is a need of its own,
    granted in whatever way the model that runs it is granted anything, or the run refused."""

    @pytest.fixture
    def reader(self, harness):
        return harness.ReaderTool(prompt="Find where.", aql=harness.AQL(schema=SCHEMA))

    @pytest.fixture
    def asked(self, harness, monkeypatch):
        """The requests sent across to aql, each answered with empty data."""
        sent = []
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": {}})
        return sent

    def test_it_needs_the_projects_files_to_read_and_its_own(self, harness):
        assert harness.ReaderTool(prompt="p").needs == ["project/read"]
        needs = ["harness/web", "project/read"]
        assert harness.ReaderTool(prompt="p", needs=needs).needs == ["project/read", "harness/web"]

    def test_a_plain_tool_needs_nothing(self, harness):
        assert harness.Tool(prompt="p").needs == []

    def test_a_cli_agent_that_grants_it_runs_with_the_grants_words(self, harness, configured, reader, asked):
        configured(agents={"reads": {"backend": "cli", "template": "anthropic/c", "grants": ["project/read"]}})
        got = reader.query(harness.AIL(agent="reads", request="where?"))
        assert asked[0]["model"] == {"command": "c {prompt} --allowedTools Read Grep Glob"}
        assert "capabilities" not in asked[0]
        assert got.metadata["tool"]["needs"] == ["project/read"]

    @pytest.mark.parametrize("agent", ["opus", WEB_AGENT])
    def test_a_cli_model_that_cannot_grant_it_is_refused_before_it_runs(
        self, harness, configured, reader, asked, agent
    ):
        configured(agents=dict(AGENTS, other=agent) if isinstance(agent, dict) else AGENTS)
        with pytest.raises(harness.AQL.Exception, match="cannot grant"):
            reader.query(harness.AIL(agent="other" if isinstance(agent, dict) else agent, request="where?"))
        assert asked == []

    def test_the_classifier_it_falls_to_must_grant_it_too(self, harness, configured, reader, asked):
        configured(classifier="llm {prompt}")
        with pytest.raises(harness.AQL.Exception, match="a command template cannot grant project/read"):
            reader.query(harness.AIL(request="where?"))
        assert asked == []

    def test_a_model_pydantic_runs_is_sent_the_grants_pydantic_form(
        self, harness, configured, reader, asked, monkeypatch, tmp_path
    ):
        configured(services={"llama": {"kind": "inference", "port": 8081}})
        monkeypatch.setenv("TKT_DB", str(tmp_path / ".tkt.fossil"))
        reader.query(harness.AIL(agent="qwen", request="where?"))
        assert [c["read_only"] for c in asked[0]["capabilities"]] == [True, True]
        assert asked[0]["prompt"].endswith("Read the files.")


class TestToolResolve:
    """Intent: Tool.resolve follows a tool urn to what it leads to, by its namespace.
    Targets: plugins/harness/tool.py, Tool.resolve."""

    @pytest.fixture(autouse=True)
    def tasks(self, harness):
        from libtkt.harness import tools

        return tools

    @pytest.mark.parametrize(
        "text", ["urn:tkt:tool:dispatch", "urn:tkt:tool::dispatch", "urn:tkt:tool:harness:dispatch"]
    )
    def test_a_registered_one_leads_to_its_tool(self, harness, text):
        assert harness.Tool.resolve(text) is harness.TOOLS["dispatch"]

    def test_it_takes_a_urn_as_well_as_its_text(self, harness):
        from libtkt.urn import Urn

        assert harness.Tool.resolve(Urn.parse("urn:tkt:tool:dispatch")) is harness.TOOLS["dispatch"]

    def test_a_self_one_leads_to_the_resources_act(self, harness):
        from libtkt.urn import ResourceUrn

        assert harness.Tool.resolve("urn:tkt:tool:self:lift") is ResourceUrn.acted_lift

    @pytest.mark.parametrize("namespace", ["js", "python", "websockets"])
    def test_one_that_runs_elsewhere_leads_to_itself(self, harness, namespace):
        text = "urn:tkt:tool:%s:anything" % namespace
        assert str(harness.Tool.resolve(text)) == text

    @pytest.mark.parametrize(
        "text, why",
        [
            ("urn:tkt:tool:lift", "no registered tool lift; did you mean self:lift"),
            ("urn:tkt:tool:self:dispatch", "no self tool dispatch"),
            ("urn:tkt:tool:bogus:x", "not a tool: urn:tkt:tool:bogus:x"),
        ],
    )
    def test_one_that_leads_nowhere_is_refused(self, harness, text, why):
        with pytest.raises(ValueError, match=why):
            harness.Tool.resolve(text)


class TestRolesBound:
    ROLE = "urn:tkt:mcp:prompts:roles/planner/critic"
    TOOLS = [
        SimpleNamespace(prompt=ROLE, ref="urn:tkt:mcp:tools:tkt/planner/critic"),
        SimpleNamespace(
            prompt="urn:tkt:mcp:prompts:roles/planner/botless", ref="urn:tkt:mcp:tools:tkt/planner/botless"
        ),
    ]
    BOTS = [
        SimpleNamespace(nick="critic", tool="urn:tkt:mcp:tools:tkt/planner/critic"),
        SimpleNamespace(nick="opus", tool=""),
    ]

    def test_a_role_a_tool_is_framed_by_has_that_tools_bot(self, harness):
        from libtkt.harness import roles

        assert roles.bound(self.TOOLS, self.BOTS) == {self.ROLE: "critic"}

    def test_a_listed_role_names_its_bot_only_when_bound(self, harness, monkeypatch, tmp_path):
        from libtkt.harness import roles

        home = tmp_path / "planner" / "roles"
        home.mkdir(parents=True)
        (home.parent / "tkt.json").write_text("{}")
        for name in ("critic", "mapper"):
            (home / (name + ".md")).write_text("# %s\n\nA role.\n" % name)
        monkeypatch.setattr(roles, "files", lambda: [str(home / "critic.md"), str(home / "mapper.md")])
        monkeypatch.setattr(roles, "bound", lambda tools, bots: {self.ROLE: "critic"})
        monkeypatch.setattr("libtkt.bots.BOTS", {})
        by_name = {r["name"]: r for r in roles.listed()}
        assert by_name["planner/critic"]["bot"] == "critic" and "bot" not in by_name["planner/mapper"]


class TestMchatClear:
    URN = "urn:tkt:agent:instruct"

    class Via:
        closed = False

        async def close(self):
            self.closed = True

    def test_clear_begins_an_open_mchat_again(self, harness, monkeypatch):
        import asyncio

        from libtkt.harness.mchat import service

        old, new, sent = self.Via(), self.Via(), []
        monkeypatch.setattr(service, "transport", lambda urn, cwd: new)
        svc = service.Service(".")
        svc.send = sent.append
        m = svc.mchats[self.URN] = service.Mchat(self.URN, old)
        m.transcript.append({"who": "Human", "text": "hi"})
        asyncio.run(svc.clear(self.URN, "web-1"))
        assert old.closed and m.via is new and m.transcript == []
        assert sent == [{"op": "clear", "urn": self.URN, "client": "web-1"}]

    def test_clear_of_an_mchat_not_open_says_nothing(self, harness):
        import asyncio

        from libtkt.harness.mchat import service

        svc, sent = service.Service("."), []
        svc.send = sent.append
        asyncio.run(svc.clear(self.URN))
        assert sent == []
