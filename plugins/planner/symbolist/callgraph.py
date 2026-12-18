"""A call graph around one definition, from definitions and references alone: who calls it (up), and on the down side
what it holds and what it and they call, out to some hops, at a zoom of symbol, file or directory. Definitions come from
ctags, references from a scan of identifiers in code, comments and strings left out, or from ast-grep's matches; names
are matched by name within a language family, preferring a definition in the caller's own file.
Run as python -m libtkt.planner.symbolist.callgraph resolve --hops 2 for a graph of this repo as libtkt.graph's json."""

import argparse
import collections
import dataclasses
import json
import os
import re
import subprocess
import sys

from libtkt import urn
from libtkt.graph import Edge, Graph, Node

# the ctags kinds that are called: definitions of any other kind are neither nodes nor targets
CALLABLE = frozenset(
    {"function", "method", "member", "class", "constructor", "subroutine", "procedure", "func", "macro"}
)

# the kinds a graph may draw as nodes, by the name its query gives
KINDS = {"callables": CALLABLE, "functions": CALLABLE - {"class"}, "classes": frozenset({"class"})}
ZOOMS = ("symbol", "file", "directory")
SIDES = ("center", "up", "down")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# what stands before a use's dot: a name, or a closing bracket for an anonymous value
QUALIFIER = re.compile(r"(?:([A-Za-z_][A-Za-z0-9_]*)|[)\]}])?\s*\.\s*$")
SELF = frozenset({"self", "this", "cls"})
RESOLVES = ("all", "nearest", "syntax")
# ctags languages whose prism name is not just the lowercased name
PRISM = {
    "C++": "cpp",
    "C#": "csharp",
    "ObjectiveC": "objectivec",
    "Sh": "bash",
    "Make": "makefile",
    "JavaScript": "javascript",
}

# ctags languages that call each other's definitions by name, as one family
FAMILY = {"C++": "C", "ObjectiveC": "C", "CUDA": "C", "TypeScript": "JavaScript"}
VENDORED = re.compile(r"(^|/)(vendor|node_modules|third_party)/|\.min\.(js|css)$")
LONGEST_LINE = 1000
TESTS = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*$|_test\.\w+$|\.(test|spec)\.\w+$")
PYTHON = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|#[^\n]*')
SLASHED = re.compile(r'/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`')
HASHED = re.compile(r"(?<![\w$])#[^\n]*")
# each family's comments and strings, as one pattern
NOISE = dict(
    {"Python": PYTHON},
    **{f: SLASHED for f in ("C", "JavaScript", "Java", "Go", "Rust", "C#", "Kotlin", "Scala", "Swift", "PHP")},
    **{f: HASHED for f in ("Sh", "Ruby", "Perl", "Make", "Tcl", "R", "CMake")},
)


def family(lang: str) -> str:
    """A language as matching counts it, C and its kin as one."""
    return FAMILY.get(lang, lang or "")


def nearness(a: str, b: str) -> int:
    """How many leading folders two paths share."""
    n = 0
    for x, y in zip(a.split("/")[:-1], b.split("/")[:-1]):
        if x != y:
            break
        n += 1
    return n


@dataclasses.dataclass(frozen=True)
class Def:
    """A definition: its file, name, kind, first and last line, the scope ctags names it in, its language, and its
    signature where ctags reads one."""

    path: str
    name: str
    kind: str = "function"
    line: int = 1
    end: int = 0
    scope: str = ""
    lang: str = ""
    signature: str = dataclasses.field(default="", compare=False)

    @property
    def key(self) -> str:
        return "%s#%s" % (self.path, "%s.%s" % (self.scope, self.name) if self.scope else self.name)

    @property
    def last(self) -> int:
        return max(self.end, self.line)

    def holds(self, path: str, line: int) -> bool:
        return path == self.path and self.line <= line <= self.last


@dataclasses.dataclass(frozen=True)
class Ref:
    """A use of a name at a file's line, and what stands before it: nothing for a bare name, the name before its dot,
    or a lone dot when that is no name."""

    path: str
    line: int
    name: str
    via: str = ""


def stem(path: str) -> str:
    """A file's module name: its name less its extension, or its folder's for a package's init."""
    name = os.path.splitext(os.path.basename(path))[0]
    return os.path.basename(os.path.dirname(path)) if name == "__init__" else name


class Index:
    """Definitions and references, looked up by name and by file; a name matched within its language family only when
    same_family is set; resolved as all, every definition of a name, nearest, those sharing the most folders with
    the reference, or syntax, those the use's own form allows, nearest among them."""

    def __init__(self, defs, refs, kinds=CALLABLE, same_family: bool = True, resolve: str = "all"):
        self.same_family, self.resolve = same_family, resolve
        self.defs = [d for d in defs if d.kind in kinds]
        self.by_name, self.by_path = collections.defaultdict(list), collections.defaultdict(list)
        for d in self.defs:
            self.by_name[d.name].append(d)
            self.by_path[d.path].append(d)
        self.refs = [r for r in refs if r.name in self.by_name and not self.defines(r)]
        self.refs_by_name, self.refs_by_path = collections.defaultdict(list), collections.defaultdict(list)
        for r in self.refs:
            self.refs_by_name[r.name].append(r)
            self.refs_by_path[r.path].append(r)

    def defines(self, ref: Ref) -> bool:
        """Whether the reference is a definition's own name where it is defined."""
        return any(d.path == ref.path and d.line == ref.line for d in self.by_name.get(ref.name, ()))

    def find(self, name: str, path: str = "") -> list:
        """The definitions of a name, or of a dotted scope.name, in path when one is given; matched ignoring case when
        none match it exactly, as a urn's section, which is lowercase, names one."""
        scope, _, bare = name.rpartition(".")
        exact = [
            d
            for d in self.by_name.get(bare, ())
            if (not path or d.path == path) and (not scope or d.scope.endswith(scope))
        ]
        if exact:
            return exact
        scope, bare = scope.casefold(), bare.casefold()
        pool = self.by_path.get(path, ()) if path else self.defs
        return [d for d in pool if d.name.casefold() == bare and (not scope or d.scope.casefold().endswith(scope))]

    def lang(self, path: str) -> str:
        """The language of a file's definitions, or empty for a file with none."""
        return next((d.lang for d in self.by_path.get(path, ())), "")

    def enclosing(self, path: str, line: int):
        """The tightest definition holding the line, or None at a file's top level."""
        held = [d for d in self.by_path.get(path, ()) if d.holds(path, line)]
        return min(held, key=lambda d: d.last - d.line) if held else None

    def parent(self, d: Def):
        """The tightest other definition holding d, or None for one at its file's top level."""
        held = [o for o in self.by_path.get(d.path, ()) if o != d and o.line <= d.line and d.last <= o.last]
        return min(held, key=lambda o: o.last - o.line) if held else None

    def members(self, d: Def) -> list:
        """The definitions directly inside d, in line order."""
        return sorted(
            (m for m in self.by_path.get(d.path, ()) if m != d and d.holds(m.path, m.line) and self.parent(m) == d),
            key=lambda m: m.line,
        )

    def targets(self, ref: Ref) -> list:
        """The definitions a reference may mean, of its own file's language family when same_family is set: those in
        its own file when there are any, else every one of its name."""
        kin = family(self.lang(ref.path))
        named = [d for d in self.by_name.get(ref.name, []) if not self.same_family or family(d.lang) == kin]
        if self.resolve == "syntax":
            named = self.syntactic(ref, named)
        own = [d for d in named if d.path == ref.path]
        if own or not named or self.resolve == "all":
            return own or named
        best = max(nearness(d.path, ref.path) for d in named)
        return [d for d in named if nearness(d.path, ref.path) == best]

    def owner(self, ref: Ref):
        """The class around a reference, or None outside one."""
        d = self.enclosing(ref.path, ref.line)
        while d is not None and d.kind != "class":
            d = self.parent(d)
        return d

    def syntactic(self, ref: Ref, named: list) -> list:
        """Those of the named definitions a use's form allows: a bare name, a top-level one or one nested in a
        function around it; after self, a member of the class around it; after a name, one scoped in or filed under
        that name, else any member; after any other dot, any member."""
        if not ref.via:
            return [d for d in named if not d.scope or self.sees(ref, d)]
        members = [d for d in named if d.scope]
        if ref.via in SELF:
            cls = self.owner(ref)
            return members if cls is None else [d for d in members if self.parent(d) == cls]
        qualified = [
            d for d in named if d.scope.rpartition(".")[2] == ref.via or (not d.scope and stem(d.path) == ref.via)
        ]
        return qualified or members

    def sees(self, ref: Ref, d: Def) -> bool:
        """Whether a nested definition is in reach of a bare use: inside the function that holds it."""
        p = self.parent(d)
        return p is not None and p.kind != "class" and p.holds(ref.path, ref.line)

    def callers(self, d: Def) -> collections.Counter:
        """Each definition whose body uses d, with how many times; a top-level use counts for no caller."""
        found = collections.Counter()
        for r in self.refs_by_name.get(d.name, ()):
            caller = self.enclosing(r.path, r.line)
            if caller is not None and caller != d and d in self.targets(r):
                found[caller] += 1
        return found

    def callees(self, d: Def) -> collections.Counter:
        """Each definition used in d's own body, not in a definition nested in it, with how many times."""
        found = collections.Counter()
        for r in self.refs_by_path.get(d.path, ()):
            if d.holds(r.path, r.line) and self.enclosing(r.path, r.line) == d:
                for t in self.targets(r):
                    if t != d:
                        found[t] += 1
        return found


@dataclasses.dataclass
class Neighborhood:
    """A neighborhood: its center's key, each node by key with its side and hops, and each edge by its ends and
    relation, calls or contains, with how many uses it stands for."""

    center: str
    nodes: dict = dataclasses.field(default_factory=dict)
    edges: dict = dataclasses.field(default_factory=dict)

    def add(self, key: str, side: str, hops: int, **info) -> bool:
        """The node at its side and hops; False for one it already has."""
        if key in self.nodes:
            return False
        self.nodes[key] = dict(info, side=side, hops=hops)
        return True

    def link(self, at: str, to: str, count: int = 1, relation: str = "calls") -> None:
        self.edges[(at, to, relation)] = self.edges.get((at, to, relation), 0) + count

    def json(self) -> dict:
        return {
            "center": self.center,
            "nodes": self.nodes,
            "edges": [{"from": a, "to": b, "relation": r, "count": n} for (a, b, r), n in self.edges.items()],
        }


def info(d: Def) -> dict:
    return {
        "name": d.name,
        "path": d.path,
        "kind": d.kind,
        "line": d.line,
        "end": d.last,
        "signature": d.signature,
        "language": d.lang,
    }


def held(index: Index, d: Def) -> list:
    """d and everything defined inside it, outermost first."""
    out, todo = [], [d]
    while todo:
        x = todo.pop(0)
        out.append(x)
        todo += index.members(x)
    return out


def neighborhood(index: Index, seed, hops: int = 1, up: bool = True, down: bool = True) -> Neighborhood:
    """The seed's callers out to hops on the up side; on the down side what each definition holds, at its own hops,
    and what it and they call, a hop further; each found once. A seed that is a path centers the graph on that file:
    its top-level definitions stand for it, and uses within the file are its own."""
    whole = isinstance(seed, str)
    center = seed if whole else seed.key
    graph = Neighborhood(center)
    if whole:
        tops = [d for d in index.by_path.get(seed, ()) if index.parent(d) is None]
        last = max((d.last for d in tops), default=1)
        graph.add(center, "center", 0, name=os.path.basename(seed), path=seed, kind="file", line=1, end=last)
    else:
        tops = [seed]
        graph.add(center, "center", 0, **info(seed))
    outside = lambda d: not (whole and d.path == seed)
    frontier, seen = ([(d, center) for d in tops] if up else []), set(tops)
    for hop in range(1, hops + 1):
        ahead = []
        for d, at in frontier:
            for other, n in sorted(index.callers(d).items(), key=lambda kv: kv[0].key):
                if outside(other):
                    graph.add(other.key, "up", hop, **info(other))
                    graph.link(other.key, at, n)
                    if other not in seen:
                        seen.add(other)
                        ahead.append((other, other.key))
        frontier = ahead
    frontier, seen = ([(d, center if whole else "") for d in tops] if down else []), set(tops)
    for hop in range(1, hops + 1):
        ahead, bodies = [], []
        for d, holder in frontier:
            inside = held(index, d)
            if holder:
                graph.add(d.key, "down", hop - 1, **info(d))
                graph.link(holder, d.key, relation="contains")
            for m in inside[1:]:
                graph.add(m.key, "down", hop - 1, **info(m))
                graph.link(index.parent(m).key, m.key, relation="contains")
            seen.update(inside)
            bodies += inside
        for b in bodies:
            for other, n in sorted(index.callees(b).items(), key=lambda kv: kv[0].key):
                graph.add(other.key, "down", hop, **info(other))
                graph.link(b.key, other.key, n)
                if other not in seen:
                    seen.add(other)
                    ahead.append((other, ""))
        frontier = ahead
    return graph


def group(node: dict, zoom: str) -> str:
    """The node's key at a zoom: its file, or its file's directory."""
    return node["path"] if zoom == "file" else os.path.dirname(node["path"]) or "."


def zoomed(graph: Neighborhood, zoom) -> Neighborhood:
    """The graph with its nodes merged at a zoom, symbol, file or directory, or that zoom's index: each group at its
    nearest node's hops, the center's side where it holds the center, and its edges summed, those within a group dropped."""
    zoom = ZOOMS[zoom] if isinstance(zoom, int) else zoom
    if zoom == "symbol":
        return graph
    keys = {k: group(n, zoom) for k, n in graph.nodes.items()}
    out = Neighborhood(keys[graph.center])
    for k, n in sorted(graph.nodes.items(), key=lambda kv: (kv[1]["hops"], SIDES.index(kv[1]["side"]))):
        out.add(keys[k], n["side"], n["hops"], name=keys[k], path=keys[k], kind=zoom, members=[])
        out.nodes[keys[k]]["members"].append(n["name"])
    for (a, b, r), count in graph.edges.items():
        if keys[a] != keys[b]:
            out.link(keys[a], keys[b], count, r)
    return out


def merged(graph: Neighborhood) -> Neighborhood:
    """The graph with the nodes of one name on one side as one, though nothing says they are the same definition, the
    center never merged: each under its nearest member's key, at that one's hops, listing where every member is, and
    the edges summed, those within one dropped."""
    order = sorted(graph.nodes.items(), key=lambda kv: (kv[1]["hops"], kv[0]))
    firsts, keys = {}, {}
    for k, n in order:
        keys[k] = firsts.setdefault(k if n["side"] == "center" else (n["side"], n["name"]), k)
    out = Neighborhood(graph.center)
    for k, n in order:
        lead = graph.nodes[keys[k]]
        out.add(
            keys[k],
            lead["side"],
            lead["hops"],
            **{x: v for x, v in lead.items() if x not in ("side", "hops")},
            alike=[],
        )
        out.nodes[keys[k]]["alike"].append("%s:%d" % (n["path"], n["line"]))
    for (a, b, r), count in graph.edges.items():
        if keys[a] != keys[b]:
            out.link(keys[a], keys[b], count, r)
    return out


EXCERPT = 30


def excerpt(n: dict, source) -> str:
    """A symbol's own lines from its file, all of them when there are few, else its head and a count of the rest; its
    signature when the file can't be read."""
    lines = source(n["path"]).splitlines()[n["line"] - 1 : n["end"]] if source else []
    if not lines:
        return "%s%s" % (n["name"], n["signature"]) if n.get("signature") else ""
    rest = len(lines) - EXCERPT
    return "\n".join(lines[:EXCERPT] + (["… %d more lines" % rest] if rest > 0 else []))


def body(n: dict, source=None) -> str:
    """A node's markdown for the reader: where a symbol is and its source, and every place one merged with it is; or
    which symbols a group holds."""
    if len(n.get("alike", ())) > 1:
        return "%s %s, %d hops %s, %d definitions of the name:\n\n%s" % (
            n["kind"],
            n["name"],
            n["hops"],
            n["side"],
            len(n["alike"]),
            "\n".join("- `%s`" % a for a in n["alike"]),
        )
    if "line" in n:
        at = "`%s:%d-%d` %s %s, %d hops %s" % (
            n["path"],
            n["line"],
            n["end"],
            n["kind"],
            n["name"],
            n["hops"],
            n["side"],
        )
        fence = PRISM.get(n.get("language", ""), (n.get("language") or "").lower())
        code = excerpt(n, source)
        return at + ("\n\n```%s\n%s\n```" % (fence, code) if code else "")
    return "%s, %d hops %s:\n\n%s" % (n["path"], n["hops"], n["side"], "\n".join("- %s" % m for m in n["members"]))


def node_size(n: dict) -> int:
    """A node's size for the graph's radius: a symbol's lines, a group's members, each worth what a few dozen
    characters of a page's body are."""
    count = n["end"] - n["line"] + 1 if "line" in n else len(n.get("members", ()))
    return 24 * max(1, count)


def src_urn(key: str, provider: str) -> str:
    """A node's key as a src urn of the provider: a file or folder whole, a symbol as the file's section."""
    path, _, at = key.partition("#")
    return str(urn.Urn("src", "%s::%s" % (provider, path), "", {"at": at} if at else {}))


def code_graph(graph: Neighborhood, root: str = "callgraph", provider: str = "", source=None) -> Graph:
    """The neighborhood as a graph, each node typed by its side and tagged with its hops and kind, and one edge
    for each pair of ends and relation, calls or contains; its ids src urns of the provider when one is given."""
    ident = (lambda k: src_urn(k, provider)) if provider else (lambda k: k)
    nodes = [
        Node(
            ident(k),
            n["name"],
            n["side"],
            "%s:%d" % (n["path"], n["line"]) if "line" in n else ", ".join(n["members"]),
            ["hops:%d" % n["hops"], n["kind"]] + (["×%d" % len(n["alike"])] if len(n.get("alike", ())) > 1 else []),
            body(n, source),
            node_size(n),
        )
        for k, n in graph.nodes.items()
    ]
    return Graph(root, nodes, [Edge(ident(a), ident(b), r) for (a, b, r) in graph.edges])


def defs_from_ctags(rows) -> list:
    """Definitions from ctags' json rows, read with its end, scope, language and signature fields."""
    return [
        Def(
            t["path"],
            t["name"],
            t.get("kind", ""),
            t["line"],
            t.get("end", 0),
            t.get("scope", ""),
            t.get("language", ""),
            t.get("signature", ""),
        )
        for t in rows
        if t.get("_type") == "tag" and t.get("line") and t.get("name")
    ]


def code_only(text: str, lang: str) -> str:
    """The text with its comments and strings blanked, as its language's family writes them, its lines kept; as it is
    for a family with no pattern."""
    noise = NOISE.get(family(lang))
    return noise.sub(lambda m: "\n" * m.group().count("\n"), text) if noise else text


def refs_from_text(path: str, text: str, names) -> list:
    """Every identifier in the text that is one of the names, at its line, with what stands before its dot if any."""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        for m in IDENT.finditer(line):
            if m.group() in names:
                q = QUALIFIER.search(line, 0, m.start())
                found.append(Ref(path, n, m.group(), (q.group(1) or ".") if q else ""))
    return found


def refs_from_astgrep(rows) -> list:
    """References from ast-grep's json rows, its lines counted from zero."""
    return [Ref(h["file"], h["range"]["start"]["line"] + 1, h["text"]) for h in rows]


def kept(path: str, text: str) -> bool:
    """Whether a file is the project's own source: not vendored, and not minified, as a line longer than any a person
    writes says."""
    return not VENDORED.search(path) and all(len(line) <= LONGEST_LINE for line in text.splitlines())


def ctags_rows(root: str, paths: list) -> list:
    """ctags' json rows for the paths, read in root: the ctags the omnibus carries, else the one on PATH."""
    carried = os.path.join(os.environ.get("TKT_PATH", ""), "ctags")
    exe = carried if os.access(carried, os.X_OK) else "ctags"
    done = subprocess.run(
        [exe, "-L", "-", "--output-format=json", "--fields=+nKselS", "-o", "-"],
        cwd=root,
        input="\n".join(paths),
        capture_output=True,
        text=True,
        check=True,
    )
    return [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]


def tracked(root: str) -> list:
    """The files git tracks under root."""
    return subprocess.run(
        ["git", "-C", root, "ls-files"], capture_output=True, text=True, check=True
    ).stdout.splitlines()


def is_test(path: str) -> bool:
    """Whether a path is a test's, by the folders and file names test runners look for."""
    return bool(TESTS.search(path))


def scan(root: str, paths=None, same_family: bool = True, resolve: str = "all", tests: bool = True) -> Index:
    """An index of the paths under root, every tracked file when none are given, less the vendored and minified, and
    the tests unless tests is set: ctags' definitions and each use of their names in code."""
    texts = {}
    for p in paths or tracked(root):
        if not tests and is_test(p):
            continue
        try:
            with open(os.path.join(root, p), encoding="utf-8") as f:
                texts[p] = f.read()
        except (OSError, UnicodeDecodeError):
            pass
    texts = {p: t for p, t in texts.items() if kept(p, t)}
    defs = defs_from_ctags(ctags_rows(root, list(texts)))
    names = {d.name for d in defs if d.kind in CALLABLE}
    langs = {d.path: d.lang for d in defs}
    refs = [r for p, t in texts.items() if p in langs for r in refs_from_text(p, code_only(t, langs[p]), names)]
    return Index(defs, refs, same_family=same_family, resolve=resolve)


def is_private(name: str) -> bool:
    """Whether a definition's name marks it private: a leading underscore, but not a dunder."""
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))


def callgraph(
    root: str,
    name: str,
    path: str = "",
    hops: int = 1,
    zoom: str = "symbol",
    side: str = "both",
    paths: list = None,
    same_family: bool = True,
    resolve: str = "all",
    tests: bool = True,
    provider: str = "",
    merge: bool = False,
    kinds: str = "callables",
    private: bool = True,
) -> Graph:
    """The neighborhood of the one definition name gives, in path when given, or of the file at path when name is
    empty, over the repo at root, as openwiki's graph, its ids src urns of the provider when one is given; a
    LookupError naming each definition when there is not exactly one, or for a file with none. With merge, at symbol
    zoom, the nodes of one name on one side are drawn as one. Kinds names which definitions are nodes, callables,
    functions or classes; without private, definitions named with a leading underscore are left out, dunders kept.
    The center is kept whatever its kind or name."""
    index = scan(root, paths, same_family, resolve, tests)
    if name:
        found = index.find(name, path)
        if len(found) != 1:
            raise LookupError("%s has %d definitions%s" % (name, len(found), "".join("\n  " + d.key for d in found)))
        seed = found[0]
    elif path in index.by_path:
        seed = path
    else:
        raise LookupError("%s has no definitions" % (path or "no path"))
    wanted = KINDS.get(kinds, CALLABLE)
    if wanted != CALLABLE or not private:
        keep = [d for d in index.defs if d == seed or (d.kind in wanted and (private or not is_private(d.name)))]
        index = Index(keep, index.refs, same_family=same_family, resolve=resolve)
    graph = neighborhood(index, seed, hops, up=side != "down", down=side != "up")
    if merge and zoom in ("symbol", 0):
        graph = merged(graph)
    texts = {}

    def source(p):
        if p not in texts:
            try:
                with open(os.path.join(root, p), encoding="utf-8") as f:
                    texts[p] = f.read()
            except (OSError, UnicodeDecodeError):
                texts[p] = ""
        return texts[p]

    return code_graph(
        zoomed(graph, zoom), root=os.path.basename(os.path.abspath(root)), provider=provider, source=source
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="callgraph", description="openwiki graph json of a definition's callers and callees"
    )
    ap.add_argument("name", help="a definition's name, or scope.name")
    ap.add_argument("paths", nargs="*", help="files to read; every tracked file when none")
    ap.add_argument("--root", default=".")
    ap.add_argument("--hops", type=int, default=1)
    ap.add_argument("--zoom", choices=ZOOMS, default="symbol")
    ap.add_argument("--side", choices=("both", "up", "down"), default="both")
    ap.add_argument("--any-family", action="store_true", help="match names across language families")
    ap.add_argument("--resolve", choices=RESOLVES, default="all")
    ap.add_argument("--no-tests", action="store_true", help="leave test files out")
    ap.add_argument("--merge", action="store_true", help="draw the definitions of one name on one side as one node")
    ap.add_argument("--no-private", action="store_true", help="leave out definitions named with a leading underscore")
    a = ap.parse_args(argv)
    try:
        graph = callgraph(
            a.root,
            a.name,
            hops=a.hops,
            zoom=a.zoom,
            side=a.side,
            paths=a.paths,
            same_family=not a.any_family,
            resolve=a.resolve,
            tests=not a.no_tests,
            merge=a.merge,
            private=not a.no_private,
        )
    except LookupError as e:
        print(e, file=sys.stderr)
        return 1
    json.dump(graph.json(), sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
