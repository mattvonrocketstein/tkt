# planner as units: the touch-points schema over the urn schema, and the touch_points tool that holds its role to it
import json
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
    return dict({"source": {"ref": "urn:tkt:ticket:abc"}, "at": "urn:tkt:src:git:@0ecb637:a.py", "kind": "change"}, **given)


class TestSchema:
    def test_a_point_needs_only_its_source_where_and_kind(self, planner):
        item = planner.touch_points_schema()["properties"]["points"]["items"]
        assert (item["required"], item["properties"]["source"]["required"]) == (["source", "at", "kind"], ["ref"])

    def test_its_source_and_where_are_urns_by_the_urn_schema(self, planner):
        from libtkt.urn import Urn

        props = planner.touch_points_schema()["properties"]["points"]["items"]["properties"]
        for got in (props["at"], props["source"]["properties"]["ref"]):
            assert got["anyOf"] == Urn.json_schema()["anyOf"]

    def test_its_kinds_and_confidence_are_the_roles(self, planner):
        props = planner.touch_points_schema()["properties"]["points"]["items"]["properties"]
        want = ["change", "caller", "contract", "deploy", "test", "doc", "reference"]
        assert props["kind"]["enum"] == want
        assert props["confidence"]["enum"] == ["confirmed", "likely", "guess"]

    def test_a_record_written_with_an_indexed_kind_reads_as_its_keyword(self, planner):
        old = [point(kind="K1"), point(kind="K7"), point(kind="K9")]
        assert [p["kind"] for p in planner.records(with_points(old))] == ["change", "reference", "K9"]


described = "\n".join(
    ["## Symptom", "", "It breaks.", "", "## Todo", "", "- fix `a.py`", "- the caller is in b.py", ""]
)
records = [point(), point(at="urn:tkt:wiki:Home", kind="reference")]
hint = "See [Touch Points](#touch-points) for details."


def with_points(points, before=described):
    body = "| table |\n\n```json\n%s\n```" % json.dumps(points)
    return before + '\n<a id="touch-points"></a>\n## Touch Points\n\n' + body + "\n\n## Notes\n\nmore\n"


class TestSection:
    def test_a_description_without_one_has_no_records(self, planner):
        assert (planner.section(described), planner.records(described)) == ("", [])

    def test_its_records_are_the_json_block_of_that_section_alone(self, planner):
        text = with_points(records).replace("more", '```json\n[{"x": 1}]\n```')
        assert planner.records(text) == records
        assert planner.section(text).endswith("```\n\n") and "## Notes" not in planner.section(text)

    def test_a_block_that_is_not_a_list_of_objects_holds_none(self, planner):
        assert planner.records(with_points({"a": 1})) == []
        assert planner.records(with_points([1, {"a": 1}])) == [{"a": 1}]

    def test_a_section_is_added_at_the_end_with_its_anchor(self, planner):
        made = planner.with_section(described, "body")
        assert made.endswith('\n\n<a id="touch-points"></a>\n## Touch Points\n\nbody\n')
        assert made.startswith(described.rstrip())

    def test_a_section_is_rewritten_in_place(self, planner):
        made = planner.with_section(with_points(records), "body")
        assert made.count("## Touch Points") == 1 and "| table |" not in made
        assert made.index("body") < made.index("## Notes")

    def test_a_moved_passage_becomes_the_hint_once_and_others_stay(self, planner):
        text = with_points(records)
        moved = [{"text": "- the caller is in b.py"}, {"text": "absent"}, {"text": "It"}, {"text": "| table |"}]
        made, left = planner.with_hints(text, moved)
        assert "- the caller is in b.py" not in made and made.count(hint) == 1
        assert [m["text"] for m in left] == ["absent", "It", "| table |"]
        assert planner.section(made) == planner.section(text)

    def test_the_same_point_is_its_at_less_its_ref_and_its_line(self, planner):
        a = point(at="src:git:@abc:a.py", line="f")
        assert planner.same_point(a) == planner.same_point(point(at={"urn": "urn:tkt:src:git::a.py"}, line="f"))
        assert planner.same_point(a) != planner.same_point(point(at="src:git:@abc:a.py", line="g"))
        assert planner.merged([a, point(kind="test")], [point(at="src:git:@def:a.py", line="f", note="new")]) == [
            point(at="src:git:@def:a.py", line="f", note="new"),
            point(kind="test"),
        ]


class TestTend:
    @pytest.fixture
    def tracker(self, planner, harness, configured, monkeypatch):  # noqa: F811
        """Stands in for the tracker, the uvx script and the tool's query; seen.answer is what the tool finds."""
        from libtkt.planner import tools

        seen = SimpleNamespace(description=with_points(records + [{"at": "a.py", "kind": "change"}]), edits=[], asked=[])
        seen.answer = {"points": [point(note="still true")], "moved": [{"text": "- the caller is in b.py"}]}

        def tkt(*args, stdin=None):
            if args[0] == "sql":
                return json.dumps([{"tkt_uuid": "abc0123456ffff", "description": seen.description}])
            seen.edits.append((args, stdin))
            return ""

        def uvx(req, script=None):
            bad = [p for p in req["data"]["points"] if not str(p.get("at")).startswith(("urn:", "wiki:"))]
            return {"error": "the data does not fit the schema"} if bad else {"data": req["data"]}

        def query(ail, timeout=300):
            seen.asked.append(ail)
            return SimpleNamespace(data=seen.answer, metadata={})

        monkeypatch.setattr(tools, "tkt", tkt)
        monkeypatch.setattr(harness.aql.PLUGIN, "uvx", uvx)
        monkeypatch.setattr(tools.touch_points, "query", query)
        return seen

    def test_bad_records_are_dropped_good_ones_kept_and_the_tool_asked_again(self, planner, tracker):
        from libtkt.planner import tools

        out = tools.tend("abc0123456")
        assert (out["kept"], out["dropped"], out["points"], out["moved"]) == (2, [{"at": "a.py", "kind": "change"}], 2, 1)
        assert json.dumps(records, indent=2) in tracker.asked[0].request
        args, made = tracker.edits[0]
        assert args == ("edit", "abc0123456ffff")
        assert planner.records(made) == [point(note="still true"), records[1]]
        assert hint in made and "b.py" not in made.split("## Touch Points")[0]

    def test_a_found_point_whose_urn_does_not_load_is_dropped(self, planner, tracker):
        from libtkt.planner import tools

        tracker.answer = {"points": [point(at="urn:tkt:src:git:@abc"), point(kind="test", line="test_a")]}
        out = tools.tend("abc0123456")
        assert out["dropped"][-1]["at"] == "urn:tkt:src:git:@abc"
        assert [p["kind"] for p in planner.records(tracker.edits[0][1])] == ["change", "test", "reference"]

    def test_each_enrichment_step_runs_on_the_points_before_the_render(self, planner, tracker, monkeypatch):
        from libtkt.planner import tools

        monkeypatch.setattr(planner, "ENRICH", [lambda p: dict(p, as_of="0ecb637"), lambda p: dict(p, note=p["as_of"])])
        monkeypatch.setattr(tools, "ENRICH", planner.ENRICH)
        tools.tend("abc0123456")
        assert {(p["as_of"], p["note"]) for p in planner.records(tracker.edits[0][1])} == {("0ecb637", "0ecb637")}

    def test_a_dry_run_changes_nothing(self, tracker):
        from libtkt.planner import tools

        assert tools.tend("abc0123456", write=False)["changed"] is True and tracker.edits == []

    @pytest.mark.parametrize("id", ["", "zz", "abc'; drop"])
    def test_an_id_that_is_not_one_is_refused(self, tracker, id):
        from libtkt.planner import tools

        with pytest.raises(ValueError):
            tools.tend(id)


class TestTool:
    def test_planner_publishes_it_and_harness_does_not(self, planner, harness, capsys):  # noqa: F811
        from libtkt import mcp
        from libtkt.harness import rpc

        tool = harness.TOOLS["touch_points"]
        assert (tool.plugin.name, tool.ref) == ("planner", str(mcp.Primitive.of("planner", "touch_points")))
        rpc.main([], plugin="planner")
        rpc.main([])
        assert capsys.readouterr().out.split() == ['["touch_points"]', '["diagrammer"]']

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
        got = harness.TOOLS["touch_points"].fn(SimpleNamespace(data=found))
        assert [p["at"] for p in got["points"]] == ["urn:tkt:wiki:Home", "urn:tkt:src:git::a.py", "not a urn"]
        assert got["points"][0] == {"source": {"ref": "urn:tkt:ticket:abc"}, "at": "urn:tkt:wiki:Home", "kind": "change"}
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
        assert harness.TOOLS["touch_points"].fn(SimpleNamespace(data={})) == {"points": [], "moved": []}

    def test_a_run_asks_aql_with_the_touch_points_schema_and_role(self, planner, harness, configured, monkeypatch):  # noqa: F811
        from libtkt import mcp

        sent = []
        monkeypatch.setattr(mcp, "prompt_text", lambda ref, args: "role: " + ref)
        monkeypatch.setattr(
            harness.aql.PLUGIN, "uvx", lambda req, script=None: sent.append(req) or {"data": {"points": [point()]}}
        )
        reply = harness.TOOLS["touch_points"].run(harness.AIL(agent="opus", request="find them"))
        assert sent[0]["schema"] == planner.touch_points_schema()
        assert "role: urn:tkt:mcp:prompts:roles/planner/touch-points" in json.dumps(sent[0])
        assert reply.data["points"] == [point()] and reply.metadata["tool"]["name"] == "touch_points"


class TestRender:
    def test_it_writes_the_records_alone_by_kind(self, planner):
        points = [point(kind="test"), point(kind="reference"), point(line="12"), point(kind="K9")]
        shown = planner.render(points)
        assert shown.startswith("```json\n") and shown.endswith("\n```") and "|" not in shown
        assert json.loads(shown[8:-4]) == [points[2], points[0], points[1], points[3]]
        assert planner.records(planner.with_section("", shown)) == json.loads(shown[8:-4])

    def test_no_points_is_an_empty_list(self, planner):
        assert planner.render([]) == "```json\n[]\n```"

    def test_the_page_draws_by_the_display_schema_written_out(self, planner):
        from pathlib import Path

        written = Path(planner.__file__).parent / "web" / "touch-points.schema.json"
        assert json.loads(written.read_text()) == planner.display_schema()
        props = planner.display_schema()["items"]["properties"]
        assert props["at"]["type"] == props["source"]["properties"]["ref"]["type"] == "string"
