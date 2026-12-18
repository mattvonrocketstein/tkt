"""Intent: pin our mirror of OpenWiki's graph json against the contract made from its pinned types: what it writes
meets the schema, types come sorted, links and backlinks follow the edges, size follows the body, and a written graph
loads back; an edge's relation, the graph plugin's one addition, is written only when given. Targets: Graph, Node and Edge in the graph plugin, the symbolist callgraph's code_graph and callgraph, and
plugins/openwiki/schema/graph-<version>.schema.json from make openwiki.graph.schema."""

import json
from pathlib import Path

import pytest

from test_callgraph import cg, graph

Edge, Graph, Node = graph.Edge, graph.Graph, graph.Node

pytestmark = pytest.mark.unit
repo = Path(__file__).parent.parent
version = json.loads((repo / "plugins/openwiki/tkt.json").read_text())["version"]
schema = json.loads((repo / ("plugins/openwiki/schema/graph-%s.schema.json" % version)).read_text())
# the graph plugin's own contract: OpenWiki's, with an edge's relation besides
related = json.loads(json.dumps(schema))
related["definitions"]["WikiEdge"]["properties"]["relation"] = {"type": "string"}
kinds = {"string": str, "number": (int, float), "array": list, "object": dict}


def problems(value, spec, at="$", root=None) -> list:
    """Where the value breaks the spec, for the keywords the generated schema uses, its refs read in root, the spec
    itself unless given."""
    root = root or spec
    if "$ref" in spec:
        spec = root["definitions"][spec["$ref"].rpartition("/")[2]]
    if "type" in spec and (not isinstance(value, kinds[spec["type"]]) or isinstance(value, bool)):
        return ["%s is not %s" % (at, spec["type"])]
    found = []
    if isinstance(value, dict):
        found += ["%s lacks %s" % (at, k) for k in spec.get("required", []) if k not in value]
        if spec.get("additionalProperties") is False:
            found += ["%s has %s" % (at, k) for k in value if k not in spec.get("properties", {})]
        for k, sub in spec.get("properties", {}).items():
            if k in value:
                found += problems(value[k], sub, "%s.%s" % (at, k), root)
    if isinstance(value, list) and "items" in spec:
        for i, item in enumerate(value):
            found += problems(item, spec["items"], "%s[%d]" % (at, i), root)
    return found


def sample() -> Graph:
    return Graph(
        "demo",
        [
            Node("b", "B", "zeta", body="hello"),
            Node("a", "A", "alpha", "one line", ["t"]),
            Node("c", "C", "alpha", size=9),
        ],
        [Edge("a", "b"), Edge("c", "b"), Edge("a", "c")],
    )


def test_the_checker_catches_what_the_schema_forbids():
    good = sample().json()
    assert problems(good, schema) == []
    bad = dict(good, extra=1, nodes=[dict(good["nodes"][0], size="5")])
    del bad["root"]
    assert sorted(problems(bad, schema)) == ["$ has extra", "$ lacks root", "$.nodes[0].size is not number"]


def test_written_graph_meets_the_schema_and_derives_its_fields():
    doc = sample().json()
    assert problems(doc, schema) == []
    assert doc["types"] == ["alpha", "zeta"]
    nodes = {n["id"]: n for n in doc["nodes"]}
    assert nodes["a"]["links"] == ["b", "c"] and nodes["a"]["backlinks"] == []
    assert nodes["b"]["backlinks"] == ["a", "c"]
    assert (nodes["b"]["size"], nodes["c"]["size"], nodes["a"]["size"]) == (5, 9, 0)
    assert doc["generatedAt"].endswith("Z")


def test_a_written_graph_loads_back():
    g = sample()
    g.generatedAt = "2026-01-01T00:00:00.000Z"
    doc = g.json()
    assert Graph.load(doc).json() == doc


def test_callgraph_over_a_repo_names_its_root_and_refuses_an_ambiguous_name(tmp_path):
    (tmp_path / "a.py").write_text("def main():\n    serve()\n\ndef serve():\n    pass\n")
    (tmp_path / "b.py").write_text("def serve():\n    pass\n")
    graph = cg.callgraph(str(tmp_path), "main", paths=["a.py", "b.py"], side="down")
    assert graph.root == tmp_path.name
    assert problems(graph.json(), related) == []
    assert [(e.target, e.relation) for e in graph.edges] == [("a.py#serve", "calls")]
    with pytest.raises(LookupError, match="serve has 2 definitions"):
        cg.callgraph(str(tmp_path), "serve", paths=["a.py", "b.py"])
    assert cg.callgraph(str(tmp_path), "serve", path="b.py", paths=["a.py", "b.py"]).nodes[0].id == "b.py#serve"


def test_callgraph_output_meets_the_schema():
    text = "def main():\n    serve()\n\ndef serve():\n    pass\n"
    defs = [cg.Def("app.py", "main", "function", 1, 2), cg.Def("app.py", "serve", "function", 4, 5)]
    ix = cg.Index(defs, cg.refs_from_text("app.py", text, {"main", "serve"}))
    graph = cg.neighborhood(ix, defs[1])
    for zoom in cg.ZOOMS:
        doc = cg.code_graph(cg.zoomed(graph, zoom)).json()
        assert problems(doc, related) == [], zoom
        assert doc["types"] == sorted(doc["types"])


def test_an_edge_writes_its_relation_only_when_it_has_one():
    doc = Graph("demo", [Node("a", "A", "t"), Node("b", "B", "t")], [Edge("a", "b"), Edge("b", "a", "calls")]).json()
    assert doc["edges"] == [{"source": "a", "target": "b"}, {"source": "b", "target": "a", "relation": "calls"}]
    assert problems(Graph("demo", [Node("a", "A", "t")], [Edge("a", "a")]).json(), schema) == []
    assert [e.relation for e in Graph.load(doc).edges] == ["", "calls"]
