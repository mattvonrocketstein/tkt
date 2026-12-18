# planner as units: the microscope schema over the urn schema, and the microscope tool that holds its prompt to it
import json
import sys
from types import SimpleNamespace

import pytest

from test_harness import configured, harness  # noqa: F401

pytestmark = pytest.mark.unit


@pytest.fixture
def planner(harness):  # noqa: F811
    from libtkt import planner
    from libtkt.planner import tools  # noqa: F401

    return planner


def point(**given):
    return dict(
        {"source": {"ref": "urn:tkt:ticket:abc"}, "at": "urn:tkt:src:git:@0ecb637:a.py", "kind": "change"}, **given
    )


class TestSchema:
    def test_a_point_needs_only_its_source_where_and_kind(self, planner):
        item = planner.microscope_schema()["properties"]["points"]["items"]
        assert (item["required"], item["properties"]["source"]["required"]) == (["source", "at", "kind"], ["ref"])

    def test_its_source_and_where_are_urns_by_the_urn_schema(self, planner):
        from libtkt.urn import Urn

        props = planner.microscope_schema()["properties"]["points"]["items"]["properties"]
        for got in (props["at"], props["source"]["properties"]["ref"]):
            assert got["anyOf"] == Urn.json_schema()["anyOf"]

    def test_its_kinds_and_confidence_are_the_roles(self, planner):
        props = planner.microscope_schema()["properties"]["points"]["items"]["properties"]
        want = ["change", "caller", "contract", "deploy", "test", "doc", "reference"]
        assert props["kind"]["enum"] == want
        assert props["confidence"]["enum"] == ["confirmed", "likely", "guess"]

    def test_a_record_written_with_an_indexed_kind_reads_as_its_keyword(self, planner):
        old = [point(kind="K1"), point(kind="K7"), point(kind="K9")]
        assert [p["kind"] for p in planner.records(json.dumps(old))] == ["change", "reference", "K9"]


described = "\n".join(
    [
        "## Symptom",
        "",
        "It breaks.",
        "",
        "## Todo",
        "",
        "- fix `a.py`",
        "- the caller is in b.py",
        "- b.py",
        "- b.py",
        "",
    ]
)
records = [point(), point(at="urn:tkt:wiki:Home", kind="reference")]
hint = "See [Microscope](#microscope) for details."


class TestField:
    def test_an_empty_field_has_no_records(self, planner):
        assert planner.records("") == planner.records(None) == []

    def test_its_records_are_its_json_list(self, planner):
        assert planner.records(json.dumps(records)) == records

    def test_a_value_that_is_not_a_list_of_objects_holds_none(self, planner):
        assert planner.records('{"a": 1}') == planner.records("not json") == []
        assert planner.records('[1, {"a": 1}]') == [{"a": 1}]

    def test_planner_declares_the_field_it_owns(self, planner):
        from pathlib import Path

        conf = json.loads((Path(planner.__file__).parent / "tkt.json").read_text())
        assert conf["fields"][planner.FIELD]["type"] == "TEXT"

    def test_a_moved_passage_becomes_the_hint_once_and_others_stay(self, planner):
        moved = [{"text": "- the caller is in b.py"}, {"text": "absent"}, {"text": "It"}, {"text": "- b.py"}]
        made, left = planner.with_hints(described, moved, [point(at="urn:tkt:src:git::b.py")])
        assert "- the caller is in b.py" not in made and made.count(hint) == 1
        assert [m["text"] for m in left] == ["absent", "It", "- b.py"]

    def test_a_section_gets_one_hint_however_many_passages_move(self, planner):
        refs = ["## Refs", "", "- a.py one", "- a.py two", "", "a.py three", ""]
        text = "\n".join(refs + ["## Todo", "", "- a.py four", ""])
        moved = [{"text": t} for t in ("- a.py two", "- a.py one", "a.py three", "- a.py four")]
        made, left = planner.with_hints(text, moved, records)
        assert (made, left) == ("\n".join(["## Refs", "", hint, "", "## Todo", "", hint, ""]), [])

    def test_a_section_hinted_by_an_earlier_run_gets_no_other(self, planner):
        text = "\n".join(["## Refs", "", hint, "- a.py one", ""])
        made, left = planner.with_hints(text, [{"text": "- a.py one"}], records)
        assert (made, left) == ("\n".join(["## Refs", "", hint, ""]), [])

    def test_a_passage_naming_no_point_stays(self, planner):
        made, left = planner.with_hints(described, [{"text": "It breaks."}], records)
        assert (made, len(left)) == (described, 1)

    def test_a_passage_in_a_code_fence_stays(self, planner):
        text = "\n".join(["## Wanted", "", "```json", '{"at": "a.py"}', "```", ""])
        made, left = planner.with_hints(text, [{"text": '{"at": "a.py"}'}], records)
        assert (made, len(left)) == (text, 1)

    def test_the_same_point_is_its_at_less_its_ref_and_its_line(self, planner):
        a = point(at="src:git:@abc:a.py", line="f")
        assert planner.same_point(a) == planner.same_point(point(at={"urn": "urn:tkt:src:git::a.py"}, line="f"))
        assert planner.same_point(a) != planner.same_point(point(at="src:git:@abc:a.py", line="g"))
        assert planner.merged([a, point(kind="test")], [point(at="src:git:@def:a.py", line="f", note="new")]) == [
            point(at="src:git:@def:a.py", line="f", note="new"),
            point(kind="test"),
        ]


def written(tracker):
    """The value the run set its ticket's microscope_data to."""
    (got,) = [stdin for args, stdin in tracker.edits if args == ("set", "abc0123456ffff", "microscope_data")]
    return got


class TestTend:
    @pytest.fixture
    def tracker(self, planner, harness, configured, monkeypatch):  # noqa: F811
        """Stands in for the tracker, the uvx script and the tool's query; seen.answer is what the tool finds."""
        from libtkt.planner import tools

        seen = SimpleNamespace(description=described, edits=[], asked=[])
        seen.data = json.dumps(records + [{"at": "a.py", "kind": "change"}])
        seen.answer = {"points": [point(note="still true")], "moved": [{"text": "- fix `a.py`"}]}

        def tkt(*args, stdin=None):
            if args[0] == "sql":
                return json.dumps(
                    [{"tkt_uuid": "abc0123456ffff", "description": seen.description, "microscope_data": seen.data}]
                )
            seen.edits.append((args, stdin))
            return ""

        def uvx(req, script=None):
            bad = [p for p in req["data"]["points"] if not str(p.get("at")).startswith(("urn:", "wiki:"))]
            return {"error": "the data does not fit the schema"} if bad else {"data": req["data"]}

        def query(ail, timeout=300):
            seen.asked.append(ail)
            return SimpleNamespace(data=seen.answer, metadata={})

        monkeypatch.setattr(sys.modules[tools.tend.__module__], "tkt", tkt)
        monkeypatch.setattr(sys.modules[tools.tend.__module__], "present", lambda p: "gone" not in str(p.get("at")))
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", uvx)
        monkeypatch.setattr(tools.microscope, "query", query)
        return seen

    def test_bad_records_are_dropped_good_ones_kept_and_the_tool_asked_again(self, planner, tracker):
        from libtkt.planner import tools

        out = tools.tend("abc0123456")
        assert (out["kept"], out["dropped"], out["points"], out["moved"]) == (
            2,
            [{"at": "a.py", "kind": "change"}],
            2,
            1,
        )
        assert json.dumps(records, indent=2) in tracker.asked[0].request
        assert tracker.edits[0][0] == ("edit", "abc0123456ffff")
        made = tracker.edits[0][1]
        assert hint in made and "fix `a.py`" not in made
        assert planner.records(written(tracker)) == [point(note="still true"), records[1]]

    def test_a_found_point_at_a_file_that_is_not_there_is_dropped(self, planner, tracker):
        from libtkt.planner import tools

        tracker.answer = {"points": [point(at="urn:tkt:src:git:@HEAD:gone.py"), point(kind="test", line="test_a")]}
        out = tools.tend("abc0123456")
        assert out["dropped"][-1]["at"] == "urn:tkt:src:git:@HEAD:gone.py"
        assert "gone.py" not in written(tracker)

    def test_a_found_point_whose_urn_does_not_load_is_dropped(self, planner, tracker):
        from libtkt.planner import tools

        tracker.answer = {"points": [point(at="urn:tkt:src:git:@abc"), point(kind="test", line="test_a")]}
        out = tools.tend("abc0123456")
        assert out["dropped"][-1]["at"] == "urn:tkt:src:git:@abc"
        assert [p["kind"] for p in planner.records(written(tracker))] == ["change", "test", "reference"]

    def test_each_enrichment_step_runs_on_the_points_before_the_render(self, planner, tracker, monkeypatch):
        from libtkt.planner import tools

        monkeypatch.setattr(planner, "ENRICH", [lambda p: dict(p, as_of="0ecb637"), lambda p: dict(p, note=p["as_of"])])
        monkeypatch.setattr(sys.modules[tools.tend.__module__], "ENRICH", planner.ENRICH)
        tools.tend("abc0123456")
        assert {(p["as_of"], p["note"]) for p in planner.records(written(tracker))} == {("0ecb637", "0ecb637")}

    def test_an_unchanged_field_is_not_written_again(self, planner, tracker):
        from libtkt.planner import tools

        tracker.answer = {"points": records, "moved": []}
        tracker.data = planner.render(records)
        assert tools.tend("abc0123456")["changed"] is False and tracker.edits == []

    def test_a_dry_run_changes_nothing(self, tracker):
        from libtkt.planner import tools

        assert tools.tend("abc0123456", write=False)["changed"] is True and tracker.edits == []

    @pytest.mark.parametrize("id", ["", "zz", "abc'; drop"])
    def test_an_id_that_is_not_one_is_refused(self, tracker, id):
        from libtkt.planner import tools

        with pytest.raises(ValueError):
            tools.tend(id)


class TestTool:
    def test_planner_publishes_its_tools_and_harness_only_its_tasks(self, planner, harness, capsys):  # noqa: F811
        from libtkt import mcp
        from libtkt.harness import rpc

        for name in ("microscope", "diagrammer"):
            tool = harness.TOOLS[name]
            assert (tool.plugin.name, tool.ref) == ("planner", str(mcp.Urn.of("planner", name)))
        rpc.main([], plugin="planner")
        rpc.main([])
        assert capsys.readouterr().out.split() == [
            '["critic",',
            '"diagrammer",',
            '"judge",',
            '"microscope",',
            '"research_concept",',
            '"research_topic",',
            '"skeleton",',
            '"symbolist.define",',
            '"symbolist.xref",',
            '"user_story"]',
            '["dispatch",',
            '"heal",',
            '"instruct"]',
        ]

    def test_it_gives_data_its_urns_canonical_and_its_nulls_dropped(self, planner, harness):  # noqa: F811
        found = {
            "points": [
                point(
                    at={"urn": "tkt:wiki:Home", "kind": None}, line=None, source={"ref": "tkt:ticket:abc", "span": None}
                ),
                point(at="src:git:a.py"),
                point(at="not a urn"),
            ],
            "moved": [{"text": "- a.py", "section": None}, "junk"],
        }
        got = harness.TOOLS["microscope"].fn(SimpleNamespace(data=found))
        assert [p["at"] for p in got["points"]] == ["urn:tkt:wiki:Home", "urn:tkt:src:git::a.py", "not a urn"]
        assert got["points"][0] == {
            "source": {"ref": "urn:tkt:ticket:abc"},
            "at": "urn:tkt:wiki:Home",
            "kind": "change",
        }
        assert got["moved"] == [{"text": "- a.py"}]

    @pytest.mark.parametrize("line", ["12", "12-20"])
    def test_a_line_is_a_line_or_a_range(self, planner, line):
        assert planner.LINE.match(line)

    @pytest.mark.parametrize("line", ["0", "12-", "Urn.__eq__", "12, 14", "L12"])
    def test_anything_else_is_not_a_line(self, planner, line):
        assert not planner.LINE.match(line)

    @pytest.mark.parametrize(
        "given, made",
        [
            ({"line": "L12-L20"}, {"line": "12-20"}),
            ({"line": "Urn.__eq__"}, {"site": "Urn.__eq__"}),
            ({"line": "143, 145"}, {"site": "143, 145"}),
            ({"line": "f", "site": "g"}, {"line": "f", "site": "g"}),
        ],
    )
    def test_a_loose_line_becomes_its_site(self, planner, harness, given, made):  # noqa: F811
        from libtkt.planner import tools

        assert tools.canonical(point(**given)) == point(**made)

    def test_no_points_is_empty_data(self, planner, harness):  # noqa: F811
        assert harness.TOOLS["microscope"].fn(SimpleNamespace(data={})) == {"points": [], "moved": []}

    def test_every_declared_tool_has_an_aql_and_every_task_has_none(self, planner, harness):  # noqa: F811
        from libtkt.harness import tools as tasks

        kinds = {name: isinstance(tool, tasks.Task) for name, tool in harness.TOOLS.items()}
        assert {"microscope", "critic", "judge", "dispatch", "instruct"} <= set(kinds)
        for name, tool in harness.TOOLS.items():
            assert (tool.aql is None) == kinds[name], name
            assert kinds[name] or callable(tool.aql) or tool.aql.schema, name

    def test_the_microscope_is_a_reader_tool_and_needs_no_more_than_the_projects_files(self, planner, harness):  # noqa: F811
        tool = harness.TOOLS["microscope"]
        assert isinstance(tool, harness.ReaderTool) and tool.needs == ["project/read"]

    @pytest.mark.parametrize(
        "beyond", ["tkt show", "tkt wiki", "tkt init", "MCP", "plugins/", "wiki page", "mapper", "symbolist"]
    )
    def test_its_prompt_sends_the_model_nowhere_a_reader_tool_cannot_go(self, planner, harness, beyond):  # noqa: F811
        import importlib

        microscope = importlib.import_module("libtkt.planner.tools.microscope")
        assert harness.TOOLS["microscope"].prompt == microscope._prompt()
        assert beyond not in microscope._prompt()

    def test_the_shipped_haiku_classifier_grants_a_reader_tool_its_files(self):
        from pathlib import Path

        shipped = json.loads((Path(__file__).parent.parent / "plugins" / "anthropic" / "tkt.json").read_text())
        assert shipped["classifiers"]["haiku"]["grants"] == ["project/read"]

    def test_a_run_asks_aql_with_the_microscope_schema_and_prompt(self, planner, harness, configured, monkeypatch):  # noqa: F811
        sent = []
        monkeypatch.setattr(
            harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": {"points": [point()]}}
        )
        configured(agents={"reads": {"backend": "cli", "template": "anthropic/c", "grants": ["project/read"]}})
        reply = harness.TOOLS["microscope"].run(harness.AIL(agent="reads", request="find them"))
        assert sent[0]["schema"] == planner.microscope_schema()
        assert sent[0]["model"] == {"command": "c {prompt} --allowedTools Read Grep Glob"}
        assert "A point is a place where that text meets something" in json.dumps(sent[0])
        assert reply.data["points"] == [point()] and reply.metadata["tool"]["name"] == "microscope"


class TestResearch:
    CONCEPT = {
        "what": "A JSON parser.",
        "answer": "Not yet.",
        "options": [
            {"id": "A1", "name": "fastjson", "fit": "drop-in", "size": "pure py", "license": "MIT", "upkeep": "active"}
        ],
        "evidence": [{"claim": "stdlib is fast enough", "cite": "tkt sql", "confidence": "confirmed"}],
        "questions": [{"id": "Q1", "question": "Does load justify it?", "guess": None}],
    }
    TOPIC = {
        "answer": "Actions are picked in one filter.",
        "where": [{"at": "plugins/jobs/util.py#L304-L345", "role": "picks each action's kind"}],
        "evidence": [{"claim": "no mcp kind", "cite": "plugins/jobs/util.py#L326", "confidence": "confirmed"}],
    }

    @pytest.fixture
    def web(self, configured):  # noqa: F811
        configured(
            agents={"web": {"backend": "cli", "template": "anthropic/c", "grants": ["harness/web", "project/read"]}}
        )

    @pytest.mark.parametrize(
        "name, schema, needs, granted",
        [
            ("research_concept", "CONCEPT", ["harness/web"], "c {prompt} --allowedTools WebFetch WebSearch"),
            ("research_topic", "TOPIC", ["project/read"], "c {prompt} --allowedTools Read Grep Glob"),
        ],
    )
    def test_each_tool_asks_aql_with_its_schema_granted_its_needs_and_its_own_prompt(
        self, planner, harness, web, monkeypatch, name, schema, needs, granted
    ):  # noqa: F811
        from libtkt import mcp
        from libtkt.planner import tools

        monkeypatch.setattr(mcp, "prompt_text", lambda ref, args: pytest.fail("fetched a prompt"))
        sent = []
        data = self.CONCEPT if name == "research_concept" else self.TOPIC
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": data})
        reply = harness.TOOLS[name].run(harness.AIL(agent="web", request="fastjson?"))
        assert sent[0]["schema"] == getattr(tools, schema) and sent[0]["model"] == {"command": granted}
        assert reply.metadata["tool"]["needs"] == needs and sent[0]["prompt"].startswith("Research a ")

    def test_the_shipped_planner_config_runs_each_research_tool_on_opus(self):
        from pathlib import Path

        shipped = json.loads((Path(__file__).parents[1] / "plugins/planner/tkt.json").read_text())["tools"]
        assert {name: t["agent"] for name, t in shipped.items()} == {
            "critic": "opus",
            "research_concept": "opus",
            "research_topic": "opus",
        }

    def test_the_configured_agent_runs_a_tool_unless_the_instruction_names_one(
        self, planner, harness, web, monkeypatch
    ):  # noqa: F811
        import libtkt

        merged = dict(libtkt._config)
        harness_config = dict(merged["plugins"]["harness"], tools={"research_topic": {"agent": "web"}})
        merged["plugins"] = dict(merged["plugins"], harness=harness_config)
        monkeypatch.setattr(libtkt, "_config", merged)
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", lambda req, script=None: {"data": self.TOPIC})
        assert harness.TOOLS["research_topic"].run(harness.AIL(request="where?")).metadata["tool"]["agent"] == "web"
        with pytest.raises(harness.AQL.Exception, match="named 'opus'"):
            harness.TOOLS["research_topic"].run(harness.AIL(agent="opus", request="where?"))

    def test_the_schemas_share_the_research_parts(self, planner):  # noqa: F811
        from libtkt.planner import tools

        for s in (tools.CONCEPT, tools.TOPIC, tools.CRITIQUE):
            assert s["properties"]["evidence"] == tools.EVIDENCE and s["properties"]["questions"] == tools.QUESTIONS
        assert "where" in tools.TOPIC["required"] and "what" in tools.CONCEPT["required"]

    def test_a_run_on_a_source_reads_in_the_urns_it_names_and_asks_the_default(
        self, planner, harness, web, monkeypatch
    ):  # noqa: F811
        monkeypatch.setattr(harness.PrimarySource, "text", property(lambda self: "see !urn:tkt:wiki:Mapping"))
        seen = []
        monkeypatch.setattr(harness.AQL, "about", lambda q, ail, timeout=None: seen.append(ail) or q.but(input="x"))
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", lambda req, script=None: {"data": self.TOPIC})
        ail = harness.AIL(agent="web", source=harness.PrimarySource(ref="urn:tkt:ticket:abc123"))
        harness.TOOLS["research_topic"].run(ail)
        assert [r.ref for r in seen[0].library] == ["urn:tkt:wiki:Mapping"] and seen[0].request.startswith("Say where")

    def test_an_agent_that_cannot_grant_the_web_is_refused(self, planner, harness, configured, monkeypatch):  # noqa: F811
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", lambda req, script=None: pytest.fail("asked"))
        with pytest.raises(harness.AQL.Exception, match="cannot grant 'harness/web'"):
            harness.TOOLS["research_concept"].run(harness.AIL(agent="opus", request="fastjson?"))

    def test_its_markdown_leads_with_what_it_is_and_indexes_each_part(self, planner, harness):  # noqa: F811
        from libtkt.planner import tools

        shown = tools.research_markdown(self.CONCEPT).splitlines()
        assert shown[:3] == ["*A JSON parser.*", "", "Not yet."]
        assert "| A1 | fastjson | drop-in | pure py | MIT | active |" in shown
        assert (
            "- E1: stdlib is fast enough (confirmed: tkt sql)" in shown and shown[-1] == "- Q1: Does load justify it?"
        )

    def test_a_topics_markdown_lists_where_it_lives(self, planner):  # noqa: F811
        from libtkt.planner import tools

        shown = tools.research_markdown(self.TOPIC).splitlines()
        assert "- W1: plugins/jobs/util.py#L304-L345 (picks each action's kind)" in shown

    def test_refs_in_a_text_are_each_urn_word_once_in_order(self, planner, harness):  # noqa: F811
        from libtkt.planner import tools

        text = "See !urn:tkt:wiki:Mapping, then urn:tkt:ticket:abc123. Again !urn:tkt:wiki:Mapping; not urn or !x."
        assert [r.ref for r in tools.refs_in(text)] == ["urn:tkt:wiki:Mapping", "urn:tkt:ticket:abc123"]

    def test_research_runs_on_the_urn_with_the_refs_its_text_names(self, planner, harness, web, monkeypatch):  # noqa: F811
        from libtkt.planner import tools

        monkeypatch.setattr(
            harness.PrimarySource, "text", property(lambda self: "Is this right? see !urn:tkt:wiki:Mapping")
        )
        monkeypatch.setattr(
            harness.AIL, "resolve", lambda self: harness.Pieces(prompt=self.request, source=self.source)
        )
        asked = []
        monkeypatch.setattr(
            harness.aql.PLUGIN, "uvx", lambda req, script=None: asked.append(req) or {"data": self.TOPIC}
        )
        out = tools.research("urn:tkt:ticket:abc123", agent="web")
        assert out["source"] == "urn:tkt:ticket:abc123" and out["refs"] == ["urn:tkt:wiki:Mapping"]
        assert out["data"]["where"] == self.TOPIC["where"]
        assert asked[0]["model"] == {"command": "c {prompt} --allowedTools Read Grep Glob"}

    def test_an_answer_alone_has_no_options_table(self, planner, harness):  # noqa: F811
        from libtkt.planner import tools

        shown = tools.research_markdown({"answer": "Yes.", "evidence": self.TOPIC["evidence"]})
        assert shown.splitlines()[0] == "Yes." and "|" not in shown


class TestCritic:
    VERDICT = {
        "subject": "fastjson",
        "verdict": "hold",
        "answer": "The stdlib is fast enough today.",
        "options": [
            {
                "id": "A1",
                "name": "orjson",
                "fit": "drop-in",
                "size": "compiled",
                "license": "MIT",
                "upkeep": "active",
                "verdict": "assess",
            }
        ],
        "evidence": [{"claim": "stdlib is fast enough", "cite": "tkt sql", "confidence": "confirmed"}],
        "unless": ["json parsing shows up in a profile"],
        "next": ["profile the sql export", "judge again at 10k tickets"],
    }

    @pytest.fixture(autouse=True)
    def role(self, harness, monkeypatch):  # noqa: F811
        from libtkt import mcp

        monkeypatch.setattr(mcp, "prompt_text", lambda ref, args: "role: " + ref)

    def test_its_schema_is_the_research_schema_with_a_required_verdict(self, planner):  # noqa: F811
        from libtkt.planner import tools

        assert set(tools.RESEARCH["properties"]) < set(tools.CRITIQUE["properties"])
        assert {"subject", "verdict", "answer", "evidence"} == set(tools.CRITIQUE["required"])
        assert "verdict" in tools.CRITIQUE["properties"]["options"]["items"]["required"]
        assert "verdict" not in tools.OPTIONS["items"]["required"]

    def test_it_reads_refs_and_needs_the_web_and_project_and_asks_for_a_verdict(
        self, planner, harness, configured, monkeypatch
    ):  # noqa: F811
        from libtkt.planner import tools

        configured(
            agents={"web": {"backend": "cli", "template": "anthropic/c", "grants": ["harness/web", "project/read"]}}
        )
        monkeypatch.setattr(harness.PrimarySource, "text", property(lambda self: "use !urn:tkt:wiki:Mapping"))
        monkeypatch.setattr(
            harness.AIL, "resolve", lambda self: harness.Pieces(prompt=self.request, source=self.source)
        )
        sent = []
        monkeypatch.setattr(
            harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": self.VERDICT}
        )
        out = tools.research("urn:tkt:ticket:abc123", agent="web", tool=tools.critic)
        assert sent[0]["schema"] == tools.CRITIQUE
        assert sent[0]["model"] == {"command": "c {prompt} --allowedTools WebFetch WebSearch Read Grep Glob"}
        assert out["refs"] == ["urn:tkt:wiki:Mapping"] and out["data"]["verdict"] == "hold"
        assert tools.critic.needs == ["harness/web", "project/read"]

    def test_its_markdown_leads_with_the_verdict_on_its_subject(self, planner):  # noqa: F811
        from libtkt.planner import tools

        shown = tools.critique_markdown(self.VERDICT).splitlines()
        assert shown[0] == "**hold: fastjson**" and shown[2] == "The stdlib is fast enough today."
        assert "| A1 | orjson (assess) | drop-in | compiled | MIT | active |" in shown
        assert "- U1: json parsing shows up in a profile" in shown
        assert shown[-2:] == ["- N1: profile the sql export", "- N2: judge again at 10k tickets"]


class TestRender:
    def test_it_writes_the_records_alone_by_kind(self, planner):
        points = [point(kind="test"), point(kind="reference"), point(line="12"), point(kind="K9")]
        shown = planner.render(points)
        assert json.loads(shown) == [points[2], points[0], points[1], points[3]]
        assert planner.records(shown) == json.loads(shown)

    def test_no_points_is_an_empty_list(self, planner):
        assert planner.render([]) == "[]"

    def test_the_page_draws_by_the_display_schema_written_out(self, planner):
        from pathlib import Path

        written = Path(planner.__file__).parent / "web" / "microscope.schema.json"
        assert json.loads(written.read_text()) == planner.display_schema()
        props = planner.display_schema()["items"]["properties"]
        assert props["at"]["type"] == props["source"]["properties"]["ref"]["type"] == "string"
