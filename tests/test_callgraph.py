"""Intent: pin the call graph a definition's neighborhood makes from definitions and references: callers up, callees
down, hops, names resolved in the caller's own file first, zoom by file and directory, openwiki's graph json, and the
ctags and ast-grep adapters. Targets: the symbolist's callgraph, over small sources held here, with no tool run."""

import importlib.util
import sys
from pathlib import Path

import pytest

PLUGINS = Path(__file__).resolve().parent.parent / "plugins"


def loaded(name: str, path: str):
    """A plugin's module from its file, under the name it is imported by, once."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, PLUGINS / path)
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


graph = loaded("libtkt.graph", "graph/__init__.py")
cg = loaded("symbolist_callgraph", "planner/symbolist/callgraph.py")

pytestmark = pytest.mark.unit

app_src = "\n".join(
    [
        "def main():",
        "    serve()",
        "    log()",
        "",
        "def serve():",
        "    handle()",
        "    handle()",
        "",
        "def handle():",
        "    log()",
    ]
)
util_src = "\n".join(["def log():", "    pass", "", "def unused():", "    pass"])
other_src = "\n".join(["def log():", "    pass", "", "def caller():", "    log()"])
app_defs = [
    cg.Def("pkg/app.py", "main", "function", 1, 3),
    cg.Def("pkg/app.py", "serve", "function", 5, 7),
    cg.Def("pkg/app.py", "handle", "function", 9, 10),
    cg.Def("lib/util.py", "log", "function", 1, 2),
    cg.Def("lib/util.py", "unused", "function", 4, 5),
    cg.Def("lib/util.py", "limit", "variable", 7, 7),
]


def index(extra_defs=(), extra_path="", extra_src=""):
    defs = app_defs + list(extra_defs)
    names = {d.name for d in defs}
    refs = cg.refs_from_text("pkg/app.py", app_src, names) + cg.refs_from_text("lib/util.py", util_src, names)
    return cg.Index(defs, refs + cg.refs_from_text(extra_path, extra_src, names))


def key(path, name):
    return "%s#%s" % (path, name)


def test_refs_from_text_finds_named_identifiers_at_their_lines():
    refs = cg.refs_from_text("a.py", "x = log(log)\n# serve\n", {"log", "serve"})
    assert refs == [cg.Ref("a.py", 1, "log"), cg.Ref("a.py", 1, "log"), cg.Ref("a.py", 2, "serve")]


def test_index_drops_uncallable_kinds_and_a_definitions_own_name():
    ix = index()
    assert "limit" not in ix.by_name
    assert cg.Ref("pkg/app.py", 5, "serve") not in ix.refs
    assert cg.Ref("pkg/app.py", 2, "serve") in ix.refs


def test_enclosing_is_the_tightest_definition():
    outer, inner = cg.Def("a.py", "outer", "function", 1, 10), cg.Def("a.py", "inner", "function", 3, 5)
    ix = cg.Index([outer, inner], [])
    assert ix.enclosing("a.py", 4) == inner
    assert ix.enclosing("a.py", 8) == outer
    assert ix.enclosing("a.py", 20) is None


def test_callers_and_callees_count_uses():
    ix = index()
    serve, handle, log = (ix.find(n)[0] for n in ("serve", "handle", "log"))
    assert ix.callees(serve) == {handle: 2}
    assert ix.callers(log) == {ix.find("main")[0]: 1, handle: 1}


def test_callees_skip_a_nested_definitions_body():
    outer, inner = cg.Def("a.py", "outer", "function", 1, 4), cg.Def("a.py", "inner", "function", 2, 3)
    leaf = cg.Def("a.py", "leaf", "function", 6, 7)
    text = "def outer():\n  def inner():\n    leaf()\n  inner()\n\ndef leaf():\n  pass\n"
    ix = cg.Index([outer, inner, leaf], cg.refs_from_text("a.py", text, {"outer", "inner", "leaf"}))
    assert ix.callees(outer) == {inner: 1}
    assert ix.callees(inner) == {leaf: 1}


def test_a_name_prefers_the_definition_in_its_own_file():
    other = cg.Def("lib/other.py", "log", "function", 1, 2)
    caller = cg.Def("lib/other.py", "caller", "function", 4, 5)
    ix = index([other, caller], "lib/other.py", other_src)
    util_log = ix.find("log", path="lib/util.py")[0]
    assert ix.callees(caller) == {other: 1}
    assert caller not in ix.callers(util_log)


def test_find_by_name_path_and_scope():
    method = cg.Def("a.py", "add", "member", 3, 4, scope="Graph")
    ix = cg.Index([method, cg.Def("b.py", "add", "function")], [])
    assert len(ix.find("add")) == 2
    assert ix.find("add", path="a.py") == [method]
    assert ix.find("Graph.add") == [method]
    assert method.key == "a.py#Graph.add"


def test_neighborhood_one_hop_both_sides():
    ix = index()
    g = cg.neighborhood(ix, ix.find("serve")[0])
    assert {k: (n["side"], n["hops"]) for k, n in g.nodes.items()} == {
        key("pkg/app.py", "serve"): ("center", 0),
        key("pkg/app.py", "main"): ("up", 1),
        key("pkg/app.py", "handle"): ("down", 1),
    }
    assert g.edges == {
        (key("pkg/app.py", "main"), key("pkg/app.py", "serve"), "calls"): 1,
        (key("pkg/app.py", "serve"), key("pkg/app.py", "handle"), "calls"): 2,
    }


def test_neighborhood_hops_and_one_side():
    ix = index()
    down = cg.neighborhood(ix, ix.find("serve")[0], hops=2, up=False)
    assert (down.nodes[key("lib/util.py", "log")]["side"], down.nodes[key("lib/util.py", "log")]["hops"]) == ("down", 2)
    assert key("pkg/app.py", "main") not in down.nodes
    assert (key("pkg/app.py", "handle"), key("lib/util.py", "log"), "calls") in down.edges
    up = cg.neighborhood(ix, ix.find("log")[0], hops=3, down=False)
    assert {n["side"] for n in up.nodes.values()} == {"center", "up"}
    assert up.nodes[key("pkg/app.py", "main")]["hops"] == 1


def test_neighborhood_of_an_unused_definition_is_the_seed_alone():
    ix = index()
    g = cg.neighborhood(ix, ix.find("unused")[0], hops=2)
    assert list(g.nodes) == [key("lib/util.py", "unused")] and not g.edges


def test_zoom_by_file_and_directory_merges_nodes_and_sums_edges():
    ix = index()
    g = cg.neighborhood(ix, ix.find("log")[0], hops=2, down=False)
    by_file = cg.zoomed(g, "file")
    assert by_file.center == "lib/util.py"
    assert by_file.nodes["pkg/app.py"]["side"] == "up"
    assert sorted(by_file.nodes["pkg/app.py"]["members"]) == ["handle", "main", "serve"]
    assert by_file.edges == {("pkg/app.py", "lib/util.py", "calls"): 2}
    assert set(cg.zoomed(g, 2).nodes) == {"lib", "pkg"}
    assert cg.zoomed(g, "symbol") is g


def test_code_graph_types_nodes_by_side_and_keeps_edges():
    ix = index()
    wg = cg.code_graph(cg.neighborhood(ix, ix.find("serve")[0]), root="app")
    assert wg.root == "app"
    seed = [n for n in wg.nodes if n.type == "center"][0]
    assert (seed.id, seed.title, seed.description, seed.tags) == (
        key("pkg/app.py", "serve"),
        "serve",
        "pkg/app.py:5",
        ["hops:0", "function"],
    )
    assert seed.body.startswith("`pkg/app.py:5-7`")
    assert (key("pkg/app.py", "serve"), key("pkg/app.py", "handle")) in {(e.source, e.target) for e in wg.edges}
    by_file = cg.code_graph(cg.zoomed(cg.neighborhood(ix, ix.find("log")[0], down=False), "file"))
    group = {n.id: n for n in by_file.nodes}["pkg/app.py"]
    assert group.description == "handle, main" and "- main" in group.body


def test_graph_json_uses_the_neighborhood_vocabulary():
    ix = index()
    out = cg.neighborhood(ix, ix.find("serve")[0]).json()
    assert out["center"] == key("pkg/app.py", "serve")
    assert {
        "from": key("pkg/app.py", "serve"),
        "to": key("pkg/app.py", "handle"),
        "relation": "calls",
        "count": 2,
    } in out["edges"]


def test_defs_from_ctags_reads_end_and_scope_and_skips_other_rows():
    rows = [
        {"_type": "tag", "name": "add", "path": "a.py", "line": 3, "kind": "member", "end": 9, "scope": "Graph"},
        {"_type": "tag", "name": "x", "path": "a.py", "line": 1, "kind": "variable"},
        {"_type": "ptag", "name": "program"},
    ]
    assert cg.defs_from_ctags(rows) == [
        cg.Def("a.py", "add", "member", 3, 9, "Graph"),
        cg.Def("a.py", "x", "variable", 1, 0, ""),
    ]


def test_members_and_the_down_side_of_a_class():
    text = "\n".join(
        [
            "class Box:",
            "    def put(self):",
            "        leaf()",
            "    def get(self):",
            "        pass",
            "",
            "def leaf():",
            "    pass",
        ]
    )
    box, put, get = (
        cg.Def("a.py", "Box", "class", 1, 5),
        cg.Def("a.py", "put", "member", 2, 3, "Box"),
        cg.Def("a.py", "get", "member", 4, 5, "Box"),
    )
    leaf = cg.Def("a.py", "leaf", "function", 7, 8)
    ix = cg.Index([box, put, get, leaf], cg.refs_from_text("a.py", text, {"Box", "put", "get", "leaf"}))
    assert ix.members(box) == [put, get] and ix.parent(put) == box and ix.parent(box) is None
    g = cg.neighborhood(ix, box, up=False)
    assert {k: n["hops"] for k, n in g.nodes.items()} == {box.key: 0, put.key: 0, get.key: 0, leaf.key: 1}
    assert (box.key, put.key, "contains") in g.edges and (put.key, leaf.key, "calls") in g.edges


def test_code_only_blanks_comments_and_strings_and_keeps_lines():
    text = 'x = log()  # serve\ny = "serve"\n"""\nserve\n"""\nserve()\n'
    out = cg.code_only(text, "Python")
    assert out.count("\n") == text.count("\n")
    assert [r.line for r in cg.refs_from_text("a.py", out, {"log", "serve"})] == [1, 6]
    assert cg.code_only("a // serve\nb /* serve */ c", "TypeScript") == "a \nb  c"
    assert cg.code_only("# serve", "Lisp") == "# serve"


def test_names_match_within_a_language_family_unless_toggled_off():
    py, js = (
        cg.Def("a.py", "log", "function", 1, 2, lang="Python"),
        cg.Def("b.js", "log", "function", 1, 2, lang="JavaScript"),
    )
    caller = cg.Def("c.ts", "run", "function", 1, 3, lang="TypeScript")
    refs = [cg.Ref("c.ts", 2, "log")]
    assert cg.Index([py, js, caller], refs).callees(caller) == {js: 1}
    assert cg.Index([py, js, caller], refs, same_family=False).callees(caller) == {py: 1, js: 1}


def test_nearest_resolution_keeps_the_definitions_sharing_the_most_folders():
    near, far = cg.Def("src/pkg/a.py", "tkt", "function"), cg.Def("plugins/x/b.py", "tkt", "function")
    caller = cg.Def("src/pkg/sub/c.py", "run", "function", 1, 3)
    refs = [cg.Ref("src/pkg/sub/c.py", 2, "tkt")]
    assert cg.Index([near, far, caller], refs).callees(caller) == {near: 1, far: 1}
    assert cg.Index([near, far, caller], refs, resolve="nearest").callees(caller) == {near: 1}
    assert cg.nearness("src/pkg/a.py", "src/pkg/sub/c.py") == 2


def test_a_use_keeps_what_stands_before_its_dot():
    refs = cg.refs_from_text("a.py", "foo()\nself.foo()\nproc.foo()\nx().foo\nfoo . foo", {"foo"})
    assert [r.via for r in refs] == ["", "self", "proc", ".", "", "foo"]


def test_syntax_resolution_follows_the_form_of_the_use():
    top = cg.Def("lib/proc.py", "run", "function", 1, 2)
    cls = cg.Def("app/c.py", "Job", "class", 1, 20)
    member = cg.Def("app/c.py", "run", "method", 2, 4, scope="Job")
    other = cg.Def("lib/w.py", "run", "method", 1, 2, scope="Worker")
    caller = cg.Def("app/c.py", "go", "method", 5, 12, scope="Job")
    defs = [top, cls, member, other, caller]

    def callees(via):
        return set(cg.Index(defs, [cg.Ref("app/c.py", 6, "run", via)], resolve="syntax").callees(caller))

    assert callees("") == {top}
    assert callees("self") == {member}
    assert callees("proc") == {top}
    assert callees("Worker") == {other}
    assert callees("job") == {member}
    assert set(cg.Index(defs, [cg.Ref("app/c.py", 6, "run")]).callees(caller)) == {member}


def test_find_falls_back_to_any_case_as_a_urn_section_names_it():
    method = cg.Def("a.py", "add", "member", 3, 4, scope="Graph")
    ix = cg.Index([method, cg.Def("a.py", "Add", "function", 6, 7)], [])
    assert ix.find("Add") == [cg.Def("a.py", "Add", "function", 6, 7)]
    assert ix.find("graph.add") == [method]
    assert len(ix.find("ADD")) == 2


def test_a_file_centered_neighborhood():
    ix = index()
    g = cg.neighborhood(ix, "pkg/app.py", up=True)
    app = "pkg/app.py"
    assert g.center == app and g.nodes[app]["kind"] == "file"
    assert {k for k, n in g.nodes.items() if n["side"] == "down" and n["hops"] == 0} == {
        key(app, "main"),
        key(app, "serve"),
        key(app, "handle"),
    }
    assert (app, key(app, "main"), "contains") in g.edges
    assert (key(app, "handle"), key("lib/util.py", "log"), "calls") in g.edges
    assert not [n for n in g.nodes.values() if n["side"] == "up"]
    up = cg.neighborhood(ix, "lib/util.py", down=False)
    assert (key(app, "main"), "lib/util.py", "calls") in up.edges


def test_code_graph_ids_are_src_urns_of_a_provider():
    ix = index()
    wg = cg.code_graph(cg.zoomed(cg.neighborhood(ix, ix.find("serve")[0]), "symbol"), provider="fs")
    ids = {n.id for n in wg.nodes}
    assert "urn:tkt:src:fs::pkg/app.py#serve" in ids
    assert ("urn:tkt:src:fs::pkg/app.py#serve", "urn:tkt:src:fs::pkg/app.py#handle") in {
        (e.source, e.target) for e in wg.edges
    }
    by_file = cg.code_graph(cg.zoomed(cg.neighborhood(ix, "pkg/app.py"), "file"), provider="fs")
    assert {n.id for n in by_file.nodes} == {"urn:tkt:src:fs::pkg/app.py", "urn:tkt:src:fs::lib/util.py"}


def test_merged_draws_one_name_on_one_side_as_one_node():
    g = cg.Neighborhood("c.py#run")
    g.add("c.py#run", "center", 0, name="run", path="c.py", kind="function", line=1, end=3)
    for path, line in (("a.py", 4), ("b.py", 9)):
        g.add("%s#log" % path, "down", 1, name="log", path=path, kind="function", line=line, end=line + 1)
        g.link("c.py#run", "%s#log" % path, 2)
    g.add("d.py#run", "down", 1, name="run", path="d.py", kind="function", line=1, end=2)
    g.link("a.py#log", "b.py#log")
    g.add("e.py#log", "up", 1, name="log", path="e.py", kind="function", line=1, end=2)
    out = cg.merged(g)
    assert set(out.nodes) == {"c.py#run", "a.py#log", "d.py#run", "e.py#log"}
    assert out.nodes["a.py#log"]["alike"] == ["a.py:4", "b.py:9"]
    assert out.edges == {("c.py#run", "a.py#log", "calls"): 4}
    node = [n for n in cg.code_graph(out).nodes if n.id == "a.py#log"][0]
    assert "×2" in node.tags and "- `b.py:9`" in node.body


def test_is_test_knows_test_folders_and_file_names():
    for p in (
        "tests/test_a.py",
        "pkg/test/x.go",
        "test_b.py",
        "a/b_test.go",
        "web/c.test.js",
        "web/__tests__/d.js",
        "spec/e.rb",
    ):
        assert cg.is_test(p), p
    for p in ("plugins/planner/symbolist/callgraph.py", "plugins/testing/x.py", "contest.py", "latest/a.py"):
        assert not cg.is_test(p), p


def test_kept_skips_vendored_and_minified_files():
    assert cg.kept("src/a.js", "x()\n")
    assert not cg.kept("web/vendor/lib.js", "x()\n")
    assert not cg.kept("a.min.js", "x()")
    assert not cg.kept("a.js", "x" * (cg.LONGEST_LINE + 1))


def test_refs_from_astgrep_counts_lines_from_one():
    rows = [{"file": "a.py", "text": "log", "range": {"start": {"line": 0, "column": 4}}}]
    assert cg.refs_from_astgrep(rows) == [cg.Ref("a.py", 1, "log")]


def test_is_private_takes_a_leading_underscore_but_not_a_dunder():
    assert [cg.is_private(n) for n in ("_helper", "__mangled", "__init__", "public")] == [True, True, False, False]


def test_callgraph_without_private_drops_underscored_definitions_but_keeps_the_center(tmp_path):
    (tmp_path / "a.py").write_text(
        "def main():\n    _helper()\n    serve()\n\ndef _helper():\n    pass\n\ndef serve():\n    pass\n"
    )
    ids = lambda g: sorted(n.id for n in g.nodes)
    assert ids(cg.callgraph(str(tmp_path), "main", paths=["a.py"])) == ["a.py#_helper", "a.py#main", "a.py#serve"]
    assert ids(cg.callgraph(str(tmp_path), "main", paths=["a.py"], private=False)) == ["a.py#main", "a.py#serve"]
    assert ids(cg.callgraph(str(tmp_path), "_helper", paths=["a.py"], private=False)) == ["a.py#_helper", "a.py#main"]


def test_a_symbol_body_holds_its_source_whole_when_short_else_its_head_and_a_count():
    src = "\n".join("line %d" % i for i in range(1, 101))
    node = lambda line, end: {
        "name": "f",
        "path": "a.py",
        "kind": "function",
        "line": line,
        "end": end,
        "hops": 0,
        "side": "center",
        "signature": "(x)",
        "language": "Python",
    }
    short = cg.body(node(3, 5), lambda p: src)
    assert "```python\nline 3\nline 4\nline 5\n```" in short
    long = cg.body(node(10, 10 + cg.EXCERPT + 4), lambda p: src).split("```python\n")[1]
    assert long.splitlines()[0] == "line 10" and long.splitlines()[cg.EXCERPT - 1] == "line %d" % (10 + cg.EXCERPT - 1)
    assert long.splitlines()[cg.EXCERPT] == "… 5 more lines"
    assert "```python\nf(x)\n```" in cg.body(node(3, 5), lambda p: "")
