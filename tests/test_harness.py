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
DIAGRAMMER = "urn:tkt:mcp:tools:tkt/harness/diagrammer"
SCHEMA = {"type": "object", "properties": {"severity": {}, "subsystem": {}, "why": {}}}


def no_tracker(*args, **named):
    raise RuntimeError("no such ticket")


@pytest.fixture(scope="module")
def harness():
    """harness's library from this repository's plugins, imported with no tracker: tkt refuses and the config is given."""
    import libtkt
    import libtkt.schema  # noqa: F401

    patch = pytest.MonkeyPatch()
    patch.setattr(libtkt, "tkt", no_tracker)
    patch.setattr(libtkt, "_config", GATEWAY)
    import libtkt.plugins

    patch.setattr(libtkt.plugins, "__path__", [str(PLUGINS)])
    from libtkt import harness

    yield harness
    patch.undo()


@pytest.fixture
def configured(harness, monkeypatch):
    """Sets the merged config for one test: harness's agents, with any other keys given."""
    import libtkt

    def put(agents=AGENTS, harness=None, **keys):
        merged = dict(GATEWAY, **keys)
        merged["plugins"] = dict(GATEWAY["plugins"], harness=dict({"agents": agents}, **(harness or {})))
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
        c = harness.Command.parse("  draw   the flow ", bot="opus")
        assert c == harness.Command(bot="opus", agent=None, refs=[], request="draw the flow")

    def test_no_text_is_an_empty_command(self, harness):
        assert harness.Command.parse(None) == harness.Command()

    def test_a_leading_colon_word_names_the_agent(self, harness):
        c = harness.Command.parse(":opus draw it")
        assert (c.agent, c.request) == ("opus", "draw it")

    def test_a_colon_word_later_in_the_line_is_a_word(self, harness):
        c = harness.Command.parse("ask :opus")
        assert (c.agent, c.request) == (None, "ask :opus")

    def test_a_ref_is_listed_and_named_in_place(self, harness):
        c = harness.Command.parse("draw !ticket:abc123, please")
        assert c.refs == [{"ref": "urn:tkt:ticket:abc123", "arguments": {}}]
        assert c.request == "draw urn:tkt:ticket:abc123 please"

    def test_a_ref_said_twice_is_listed_once(self, harness):
        c = harness.Command.parse("!ticket:abc and !urn:tkt:ticket:abc")
        assert [r["ref"] for r in c.refs] == ["urn:tkt:ticket:abc"]
        assert c.request == "urn:tkt:ticket:abc and urn:tkt:ticket:abc"

    def test_a_prompt_ref_keeps_its_arguments_and_leaves_the_request(self, harness):
        c = harness.Command.parse("go !urn:tkt:mcp:prompts:roles/planner?topic=cache now")
        assert c.refs == [{"ref": "urn:tkt:mcp:prompts:roles/planner", "arguments": {"topic": "cache"}}]
        assert c.request == "go now"

    def test_a_bang_word_that_is_no_urn_stays(self, harness):
        c = harness.Command.parse("do it !now !ticket://abc")
        assert (c.refs, c.request) == ([], "do it !now !ticket://abc")

    def test_repr_shows_what_is_set(self, harness):
        c = harness.Command.parse(":opus draw !ticket:abc", bot="diagrammer")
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
        assert harness.AIL(agent="opus", tool=DIAGRAMMER).tags == {"agent": "opus", "tool": "tkt/harness/diagrammer"}

    def test_tags_name_the_model_and_a_defaulted_agent(self, harness, configured):
        tags = harness.AIL(agent="qwen", tool=DIAGRAMMER, defaulted=True).tags
        assert tags == {"agent": "qwen", "tool": "tkt/harness/diagrammer", "model": "qwen3", "agent-default": "1"}

    def test_tags_of_an_agent_the_config_lacks_have_no_model(self, harness, configured):
        assert "model" not in harness.AIL(agent="nope", tool=DIAGRAMMER).tags


class TestInstructionResolve:
    def test_the_library_is_read_and_what_is_not_given_is_noted(self, harness, configured, items, monkeypatch):
        from libtkt import mcp

        asked = []
        monkeypatch.setattr(
            mcp, "read", lambda library: asked.append(library) or [items.prompt, items.failed, items.withheld]
        )
        refs = [{"ref": items.prompt.ref, "arguments": {}}]
        pieces = harness.AIL(request="draw", library=refs, history=["<a> hi"]).resolve()
        assert asked == [refs]
        assert (pieces.prompt, pieces.history, pieces.source) == ("draw", ["<a> hi"], None)
        assert pieces.library == [items.prompt, items.failed, items.withheld]
        assert pieces.notes == [
            "!file:///gone could not be read from the MCP gateway (404).",
            "The tool tkt/wiki/put changes things, so this read-only run does not have it.",
        ]

    def test_a_source_the_tracker_shows_is_kept(self, harness, configured, shows):
        shows("# Title\n\nbody")
        pieces = harness.AIL(request="draw", source="urn:tkt:ticket:abc123").resolve()
        assert (pieces.source.text, pieces.notes) == ("# Title\n\nbody", [])

    def test_a_source_the_tracker_cannot_show_is_a_note(self, harness, configured):
        pieces = harness.AIL(request="draw", source="urn:tkt:ticket:abc123").resolve()
        assert pieces.source is None
        assert pieces.notes == ["The ticket abc123 could not be shown (no such ticket)."]


class TestPieces:
    def test_only_given_items_count_each_by_its_kind(self, harness, items):
        pieces = harness.Pieces(library=[items.prompt, items.resource, items.tool, items.withheld, items.failed])
        assert (pieces.prompts, pieces.resources, pieces.tools) == ([items.prompt], [items.resource], [items.tool])

    def test_used_says_what_became_of_every_item(self, harness, items):
        pieces = harness.Pieces(library=[items.prompt, items.failed])
        assert pieces.used == [
            {"ref": "urn:tkt:mcp:prompts:roles/planner", "kind": "prompts", "status": "given", "why": ""},
            {"ref": "file:///gone", "kind": "resources", "status": "failed", "why": "404"},
        ]

    def test_instructions_are_metadata_then_notes_then_prompts(self, harness, items):
        pieces = harness.Pieces(
            library=[items.prompt, items.resource],
            notes=["n1"],
            metadata={"frame": "F", "tags": ["a", "b"], "blank": " "},
        )
        assert pieces.instructions == "frame: F\ntags: a\ntags: b\nnotes: n1\n\nMCP prompt roles/planner:\nPlan well."

    def test_nothing_to_tell_is_no_instructions(self, harness):
        assert harness.Pieces(prompt="draw").instructions == ""

    def test_the_request_follows_what_it_reads(self, harness, items):
        pieces = harness.Pieces(
            prompt="draw", history=["<a> hi", "<b> yo"], library=[items.prompt, items.resource, items.tool]
        )
        read = "The conversation so far, oldest first:\n<a> hi\n<b> yo\n\nMCP resource file:///notes.md:\nnotes\n\n"
        listing = "MCP tool tkt/wiki/show, which needs the gateway to call:\n{}\n\n"
        assert pieces.request(listings=True) == read + listing + "Request: draw"
        assert pieces.request(listings=False) == read + "Request: draw"

    def test_no_prompt_asks_to_follow_the_instructions(self, harness):
        assert harness.Pieces().request(listings=True) == "Request: follow the instructions above"

    def test_the_source_follows_a_text_when_it_has_any(self, harness, shows):
        shows("# Title")
        source = harness.PrimarySource(ref="urn:tkt:ticket:abc123")
        assert harness.Pieces(source=source).with_source("text") == "text\n\nticket abc123:\n# Title"
        assert harness.Pieces().with_source("text") == "text"

    def test_a_source_with_no_text_is_left_out(self, harness, shows):
        shows("  \n")
        assert harness.Pieces(source=harness.PrimarySource(ref="urn:tkt:ticket:abc123")).with_source("text") == "text"

    def test_repr_counts_the_library_by_status(self, harness, items):
        pieces = harness.Pieces(prompt="draw", library=[items.prompt, items.resource, items.failed], notes=["n"])
        assert repr(pieces) == "Pieces('draw', library=[2 given, 1 failed], notes=1)"


class TestInstructionRun:
    @pytest.fixture
    def ran(self, harness, monkeypatch):
        """Stands in for the agent's run, keeping what each was asked."""
        calls = []

        def run(agent, pieces, timeout=300, cwd=None):
            calls.append(SimpleNamespace(agent=agent, pieces=pieces, timeout=timeout, cwd=cwd))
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

    def test_no_agent_is_the_one_the_config_names(self, harness, configured, ran):
        configured(agent="qwen")
        reply = harness.AIL(request="draw").run()
        assert ran[0].agent.name == "qwen" and reply.metadata["ail"]["agent"] == "qwen"

    def test_the_frame_is_told_as_metadata(self, harness, configured, ran):
        harness.AIL(agent="opus", request="draw", frame="F").run()
        assert ran[0].pieces.metadata == {"frame": "F"} and ran[0].pieces.instructions == "frame: F"

    def test_a_library_alone_is_enough_to_ask(self, harness, configured, ran, items, monkeypatch):
        from libtkt import mcp

        monkeypatch.setattr(mcp, "read", lambda library: [items.prompt])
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
        from libtkt import mcp

        seen = SimpleNamespace(calls=[], timeout=None, answer={})

        class Client:
            def __init__(self, timeout=20):
                seen.timeout = timeout

            def request(self, method, params=None):
                seen.calls.append((method, params))
                return seen.answer

        monkeypatch.setattr(mcp, "Client", Client)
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
            ("tools/call", {"name": "tkt/harness/diagrammer", "arguments": dict(ail.to_json(), tool=None)})
        ]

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
        from libtkt import mcp

        monkeypatch.setattr(mcp, "read", lambda library: [items.prompt, items.tool])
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

    def test_an_inference_agent_is_refused(self, harness, configured):
        with pytest.raises(harness.AQL.Exception, match="qwen has backend llama; aql runs only cli agents so far"):
            harness.AQL(model="qwen").sent_model()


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
        from libtkt import actions

        monkeypatch.setattr(actions, "action_schema", lambda fields: {"properties": dict.fromkeys(fields, {})})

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
        "step",
        [
            {"prompt": "P"},
            {"fields": {}, "prompt": "P"},
            {"fields": ["why"], "prompt": "P"},
            {"fields": {"why": "Why."}},
        ],
    )
    def test_a_step_without_fields_and_a_prompt_is_refused(self, harness, schemas, step):
        with pytest.raises(ValueError, match="an aql step takes fields, as an object, and a prompt"):
            harness.AQL.of_step(step, {"ticket": "abc123"})

    def test_no_ticket_is_refused(self, harness, schemas):
        with pytest.raises(ValueError, match="an aql action runs on a ticket"):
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
