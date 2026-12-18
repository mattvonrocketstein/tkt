"""The symbolist's xref search, imported as from libtkt.planner.symbolist import xref: the other files that mention a
microscope point's symbol, by git grep at effort 1, by ast-grep from docker-compose.tools.yml and the ctags tkt carries
at effort 2."""

import io
import json
import os
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import time

from libtkt import git, urn

XREF_LIMIT = 200
TOOL_TIMEOUT = 240
TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docker-compose.tools.yml")
COMPOSE_NOISE = re.compile(r"^\s*Container |^time=\S+ level=(warning|info)")


def symbol(point: dict) -> str:
    """The site's last identifier, so a site such as pkg.mod.func() searches as func."""
    found = re.findall(r"[A-Za-z_]\w*", str(point.get("site") or ""))
    return found[-1] if found else ""


def src_at(point: dict):
    """The ref and path of the file a point is at, from its src urn in any form the urn grammar reads: git's in this
    repo, a plugin's under plugins/, or fs's below the tracker, read as the working tree; None for a point at anything else."""
    try:
        u = urn.Urn.load(point.get("at"))
        provider, meta, path = u.parts() if isinstance(u, urn.Src) else (None, "", "")
    except (ValueError, TypeError):
        return None
    if provider == "plugin" and meta:
        return "", "plugins/%s/%s" % (meta, path)
    if provider == "fs":
        return "", path
    return (meta.partition("@")[2], path) if provider == "git" else None


def point_lines(point: dict):
    """The point's line or interval, as a first and last line; None when it gives none."""
    m = re.match(r"^\D*(\d+)(?:\D+(\d+))?", str(point.get("line") or ""))
    return (int(m.group(1)), int(m.group(2) or m.group(1))) if m else None


def run(argv: list, env=None, shown=None, given=None, nomatch=None, cwd=None) -> dict:
    """One command's run, given its stdin: what it was, as shown, how long it took, its exit code, and its output, with
    its errors less compose's. It is ok on 0, or on the code a tool gives for no match when it says nothing on stderr."""
    start = time.monotonic()
    try:
        done = subprocess.run(argv, input=given, capture_output=True, text=True, env=env, cwd=cwd, timeout=TOOL_TIMEOUT)
        rc, stdout, stderr = done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired as e:
        rc, stdout, stderr = 124, "", "timed out after %ds\n%s" % (TOOL_TIMEOUT, e.stderr or "")
    except FileNotFoundError:
        rc, stdout, stderr = 127, "", "no %s on PATH" % argv[0]
    stderr = "\n".join(l for l in str(stderr).splitlines() if not COMPOSE_NOISE.search(l))
    return {
        "cmd": shlex.join(shown or argv),
        "ms": int((time.monotonic() - start) * 1000),
        "rc": rc,
        "ok": rc == 0 or rc == nomatch and not stderr.strip(),
        "stderr": stderr,
        "stdout": stdout,
    }


def compose(root: str, name: str, *args: str, nomatch=None) -> dict:
    """One run of a tool from docker-compose.tools.yml over root, mounted read-only; the file goes on stdin, since
    docker cannot read it inside the omnibus build."""
    with open(TOOLS) as f:
        spec = f.read()
    return run(
        ["docker", "compose", "-f", "-", "--project-directory", root, "run", "--rm", "-T", name, *args],
        env=dict(os.environ, TKT_SYMBOLIST_SRC=root),
        shown=[name, *args],
        given=spec,
        nomatch=nomatch,
    )


def ctags(root: str, *args: str, given=None) -> dict:
    """One run of ctags in root, given its stdin: the one the omnibus carries, else the one on PATH."""
    carried = os.path.join(os.environ.get("TKT_PATH", ""), "ctags")
    exe = carried if os.access(carried, os.X_OK) else "ctags"
    return run([exe, *args], cwd=root, shown=["ctags", *args], given=given)


def jsonl(out: dict) -> dict:
    """The run with its json lines as rows."""
    rows = []
    for line in out.pop("stdout").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    out["rows"] = rows
    return out


def template_maps(root: str, paths: list) -> list:
    """ctags options that read a template such as x.md.j2 in the language of its inner extension, as x.md."""
    inner = {os.path.splitext(os.path.basename(p)[:-3])[1][1:] for p in paths if p.endswith(".j2")} - {""}
    if not inner:
        return []
    langs = {}
    for line in ctags(root, "--list-maps")["stdout"].splitlines():
        lang, *globs = line.split()
        for g in globs:
            langs.setdefault(g[2:] if g.startswith("*.") else "", lang)
    return ["--map-%s=+(*.%s.j2)" % (langs[ext], ext) for ext in sorted(inner) if ext in langs]


def parser(root: str, path: str) -> tuple:
    """The language ctags reads the path in, templates by their inner extension, empty when it has none, None when
    ctags failed; and the run."""
    out = ctags(root, *template_maps(root, [path]), "--print-language", path)
    lang = out["stdout"].rpartition(":")[2].strip()
    return (None if not out["ok"] else "" if lang in ("", "NONE") else lang), out


def failure(out: dict) -> str:
    """What a failed run said, or its exit code when it said nothing."""
    return out["stderr"].strip() or "%s exited %d" % (out["cmd"].split()[0], out["rc"])


def tree_at(root: str, ref: str) -> str:
    """A folder holding the repo's files at the ref, for the tools that read files rather than git; root itself for
    the working tree. The caller removes a folder it was given that is not root."""
    if not ref:
        return root
    tar = subprocess.run(["git", "-C", root, "archive", "--format=tar", ref], capture_output=True, timeout=TOOL_TIMEOUT)
    if tar.returncode:
        raise ValueError("git archive %s: %s" % (ref, tar.stderr.decode("utf-8", "replace").strip()))
    folder = tempfile.mkdtemp(prefix="tkt-symbolist-")
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(folder, filter="data")
    return folder


def spans(root: str, paths: list) -> dict:
    """ctags over the paths: each named definition with its start and end line, as its rows."""
    return named(
        jsonl(ctags(root, *template_maps(root, paths), "--output-format=json", "--fields=+nKse", "-o", "-", *paths))
    )


def named(out: dict) -> dict:
    """The run with only its named definitions as rows, the anonymous functions ctags names for itself left out."""
    out["rows"] = [
        t
        for t in out["rows"]
        if t.get("_type") == "tag" and t.get("line") and not t.get("name", "").lower().startswith("anonymousfunction")
    ]
    return out


def own_symbols(tags: list, own: str) -> list:
    """The tags in own, each its name, kind, lines and scope, in line order."""
    return sorted(
        ({k: t.get(k) for k in ("name", "kind", "line", "end", "scope")} for t in tags if t.get("path") == own),
        key=lambda t: t["line"],
    )


def definitions(point: dict) -> dict:
    """The definitions in the point's file, by ctags, with the language it read the file in; symbols is None for a
    point at no file in this repo, or a file ctags has no parser for."""
    found, root = src_at(point), os.path.dirname(git.find_git_dir() or "")
    if not found or not root:
        return {"parser": None, "symbols": None}
    ref, own = found
    tree = tree_at(root, ref)
    try:
        lang, out = parser(tree, own)
        if lang is None:
            return {"parser": None, "symbols": None, "stderr": failure(out)}
        if not lang:
            return {"parser": "", "symbols": None}
        out = spans(tree, [own])
        if not out["ok"]:
            return {"parser": lang, "symbols": None, "stderr": failure(out)}
        return {"parser": lang, "symbols": own_symbols(out.pop("rows"), own), "stderr": out["stderr"]}
    finally:
        if tree != root:
            shutil.rmtree(tree, ignore_errors=True)


CALLABLE = {"function", "method", "class", "constructor", "macro", "prototype", "member"}


def tracked(root: str, ref: str) -> list:
    """The repo's files at the ref, or in the working tree, that are there to read."""
    argv = ["git", "-C", root] + (["ls-tree", "-r", "--name-only", ref] if ref else ["ls-files"])
    names = run(argv)["stdout"].splitlines()
    return names if ref else [n for n in names if os.path.isfile(os.path.join(root, n))]


def module_paths(module: str, files: list) -> list:
    """The tracked files a dotted module may be, as a.b.c is a/b/c.py or a/b/c/__init__.py: the longest tail of its
    name that some file ends with, since a repo may mount a package under another name."""
    parts = module.split(".")
    for i in range(len(parts)):
        rel = "/".join(parts[i:])
        found = [f for f in files if ("/" + f).endswith(("/" + rel + ".py", "/" + rel + "/__init__.py"))]
        if found:
            return found
    return []


def nearness(a: str, b: str) -> int:
    """How many leading folders two paths share."""
    n = 0
    for x, y in zip(a.split("/")[:-1], b.split("/")[:-1]):
        if x != y:
            break
        n += 1
    return n


FAMILY = {"C++": "C", "ObjectiveC": "C", "CUDA": "C", "TypeScript": "JavaScript"}


def family(lang) -> str:
    """A language as ranking counts it, C and its kin as one."""
    return FAMILY.get(lang, lang or "")


def brief(t: dict) -> dict:
    """A definition as the page shows it."""
    return {k: t.get(k) for k in ("path", "line", "end", "kind", "scope")}


def rank(name: str, own: str, lang: str, defs: list, imports: list, includes: list, files: list, called: bool) -> dict:
    """Where the name is defined, by the first rule that holds: in own; where own imports it, or the head of the name
    it is reached by, from, or else that it comes from outside the repo; in a header own includes; the one definition
    in own's language; every definition, own's language first, then nearest own, then callables for a call; or
    nowhere in the repo."""
    named = [t for t in defs if t["name"] == name]
    here = [t for t in named if t["path"] == own]
    if here:
        return {"rule": "same-file", "definitions": here}
    for imp in imports:
        source = imp.get("scope") if imp.get("scopeKind") == "module" else ""
        module = ".".join(filter(None, [source, imp["name"]]))
        whole = module_paths(module, files) if imp["name"] == name else []
        paths = module_paths(module if imp["name"] != name else source or module, files)
        if whole:
            return {
                "rule": "imported",
                "module": module,
                "definitions": [{"path": p, "line": 1, "kind": "module"} for p in whole],
            }
        if paths:
            found = [t for t in named if t["path"] in paths]
            if found:
                return {"rule": "imported", "module": module, "definitions": found}
        else:
            return {"rule": "external", "module": module, "definitions": []}
    stems = {os.path.splitext(os.path.basename(h["name"]))[0] for h in includes}
    found = [t for t in named if os.path.splitext(os.path.basename(t["path"]))[0] in stems]
    if found:
        return {"rule": "included", "definitions": found}
    alike = [t for t in named if family(t.get("language")) == family(lang)]
    if len(alike) == 1:
        return {"rule": "only", "definitions": alike}
    if named:
        named.sort(
            key=lambda t: (
                family(t.get("language")) != family(lang),
                -nearness(own, t["path"]),
                not (called and t.get("kind") in CALLABLE),
                t["path"],
                t["line"],
            )
        )
        return {"rule": "ranked", "definitions": named}
    return {"rule": "none", "definitions": []}


def resolve(point: dict) -> dict:
    """Where the point's symbol is defined, read from one ctags run over the repo's tracked files and one over the
    point's own file for what it imports and includes; rule says which held, module names an import's source."""
    found, root = src_at(point), os.path.dirname(git.find_git_dir() or "")
    result = {"name": symbol(point), "rule": "", "module": None, "definitions": [], "ok": False}
    if not found or not root:
        result["error"] = "no file in this repo at %r" % point.get("at")
        return result
    ref, own = found
    tree = tree_at(root, ref)
    try:
        files = tracked(root, ref)
        everything = spans_of(tree, files)
        if not everything["ok"]:
            result["error"] = "ctags failed: " + failure(everything)
            return result
        defs = everything["rows"]
        if not result["name"]:
            lines = point_lines(point)
            t = enclosing(defs, own, lines[0]) if lines else None
            result["name"] = t["name"] if t else ""
        if not result["name"]:
            result["error"] = "no symbol and no definition at that line"
            return result
        refs = jsonl(ctags(tree, "--extras=+r", "--fields=+nKserl", "--output-format=json", "-o", "-", own))["rows"]
        lang = next((t.get("language") for t in refs if t.get("language")), "")
        site = re.findall(r"[A-Za-z_]\w*", str(point.get("site") or ""))
        reached = {result["name"], site[0]} if site else {result["name"]}
        imports = [t for t in refs if t.get("name") in reached and "imported" in str(t.get("roles", ""))]
        imports.sort(key=lambda t: t.get("name") != result["name"])
        includes = [t for t in refs if t.get("kind") == "header" and "local" in str(t.get("roles", ""))]
        called = re.search(r"\b%s\s*\(" % re.escape(result["name"]), str(point.get("site") or "")) is not None
        found = rank(result["name"], own, lang, defs, imports, includes, files, called)
        result.update(found, definitions=[brief(t) for t in found["definitions"]], ok=True, ms=everything["ms"])
        line = (point_lines(point) or (None,))[0]
        if any(d["path"] == own and d["line"] == line for d in result["definitions"]):
            kin = {t["path"] for t in defs if family(t.get("language")) == family(lang)} | {own} if lang else None
            result.update(
                rule="definition", usages=roles(usages(root, ref, result["name"], own, line, kin), defs, result["name"])
            )
        return result
    finally:
        if tree != root:
            shutil.rmtree(tree, ignore_errors=True)


def usages(root: str, ref: str, name: str, own: str, line: int, kin=None) -> list:
    """Each line that holds the name as a word, by git grep at the ref, its definition's own line left out, and only
    in the kin paths when given: own's first, then by path, at most XREF_LIMIT."""
    out = run(
        ["git", "-C", root, "grep", "-n", "-w", "-F", "-I", "-e", name] + ([ref] if ref else []) + ["--"], nomatch=1
    )
    hits = []
    for found in out["stdout"].splitlines():
        parts = found.split(":", 3 if ref else 2)
        path, num, text = parts[-3], parts[-2], parts[-1]
        if num.isdigit() and not (path == own and int(num) == line) and (kin is None or path in kin):
            hits.append({"path": path, "line": int(num), "text": text.strip()[:160]})
    hits.sort(key=lambda h: (h["path"] != own, h["path"], h["line"]))
    return hits[:XREF_LIMIT]


def roles(hits: list, defs: list, name: str) -> list:
    """Each hit with its role: a definition of the same name where one starts on its line, else a call where the
    name is followed by a paren, else a reference; and the definition it sits in, when it sits in one."""
    defined = {(t["path"], t["line"]): t for t in defs if t["name"] == name}
    called = re.compile(r"\b%s\s*\(" % re.escape(name))
    for h in hits:
        same = defined.get((h["path"], h["line"]))
        h["role"] = "definition" if same else "call" if called.search(h["text"]) else "reference"
        held = same or enclosing(defs, h["path"], h["line"])
        if held:
            h["in"] = brief(held) | {"name": held["name"]}
    return hits


def spans_of(root: str, files: list) -> dict:
    """spans over a file list too long for argv, handed to ctags on its stdin."""
    return named(
        jsonl(ctags(root, "-L", "-", "--output-format=json", "--fields=+nKsel", "-o", "-", given="\n".join(files)))
    )


def enclosing(tags: list, path: str, line: int):
    """The tightest definition in path whose lines hold line; None outside them all."""
    held = [t for t in tags if t.get("path") == path and t["line"] <= line <= t.get("end", t["line"])]
    return min(held, key=lambda t: t.get("end", t["line"]) - t["line"]) if held else None


def by_file(pairs, own: str) -> tuple:
    """Hits as path and line pairs, grouped as each path's lines, leaving out the point's own file: the most-hit
    XREF_LIMIT of them, and how many files there were in all."""
    files = {}
    for path, num in pairs:
        if path != own:
            files.setdefault(path, []).append(num)
    return dict(sorted(files.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:XREF_LIMIT]), len(files)


def grep(root: str, ref: str, own: str, name: str) -> dict:
    """Each line that holds the name as a word, by git grep at the ref."""
    out = run(
        ["git", "-C", root, "grep", "-n", "-w", "-F", "-I", "-e", name] + ([ref] if ref else []) + ["--"], nomatch=1
    )
    pairs = []
    for line in out.pop("stdout").splitlines():
        parts = line.split(":", 3 if ref else 2)
        path, num = (parts[1], parts[2]) if ref else (parts[0], parts[1])
        if num.isdigit():
            pairs.append((path, int(num)))
    out["files"], out["total"] = by_file(pairs, own)
    return out


def code(root: str, own: str, name: str) -> dict:
    """Each place the name is code, not comment or string, by ast-grep over the tree at root: only hits that are the
    name itself, since a language can read the bare pattern as other syntax, as Markdown reads an underscore."""
    out = jsonl(compose(root, "ast-grep", "run", "--pattern", name, "--json=stream", ".", nomatch=1))
    hits = ((h["file"], h["range"]["start"]["line"] + 1) for h in out.pop("rows") if h.get("text") == name)
    out["files"], out["total"] = by_file(hits, own)
    return out


def scope(root: str, files: dict, name: str) -> dict:
    """For each file's hits, the definitions that hold them, by ctags, and whether a hit is the name's own one; with
    no files, nothing to run."""
    if not files:
        return {"cmd": "(no files to scope)", "stderr": "", "ok": True, "ms": 0, "scopes": {}}
    out = spans(root, sorted(files))
    tags = out.pop("rows")
    out["scopes"] = {}
    for path, nums in files.items():
        held, defines = [], False
        for n in nums:
            t = enclosing(tags, path, n)
            if t and t["name"] == name and t["line"] == n:
                defines = True
            elif t and t["name"] not in held:
                held.append(t["name"])
        out["scopes"][path] = {"in": held, "defines": defines}
    return out


def search(point: dict, effort: int, say=print) -> dict:
    """The effort's steps in turn, each said as it starts and ends with its findings as path:line lines: the symbol,
    from the point's site or else the definition that holds its line, the files that mention it, and at effort 2
    where each mention sits. ok is false once a step fails. A point with a site and no at is the symbol alone,
    searched across the working tree with no file of its own."""
    found = src_at(point) or (("", "") if symbol(point) and not point.get("at") else None)
    root = os.path.dirname(git.find_git_dir() or "")
    result = {"name": symbol(point), "ref": "", "files": {}, "scopes": {}, "ok": False, "effort": effort}
    if not found or not root:
        say("xref needs a symbol, or a point at a file in this repo; this one is at %r" % point.get("at"))
        return result
    if not result["name"] and not point_lines(point):
        say("xref needs a symbol, or a line of the file to find one at")
        result["error"] = "no symbol and no line"
        return result
    ref, own = found
    result["ref"] = ref
    steps = (["define"] if not result["name"] else []) + (["code", "scope"] if effort >= 2 else ["grep"])
    if steps == ["grep"]:
        return run_steps(point, steps, root, root, ref, own, result, say)
    try:
        tree = tree_at(root, ref)
    except ValueError as e:
        say(str(e))
        result["error"] = str(e)
        return result
    try:
        if ref:
            say("reading %s as it is at %s" % (own, ref))
        return run_steps(point, steps, root, tree, ref, own, result, say)
    finally:
        if tree != root:
            shutil.rmtree(tree, ignore_errors=True)


def run_steps(point: dict, steps: list, root: str, tree: str, ref: str, own: str, result: dict, say) -> dict:
    """The steps in turn over the repo at root, the tools that read files reading tree, its files at the ref."""
    if steps != ["grep"] and own:
        result["parser"], out = parser(tree, own)
        if result["parser"] is None:
            result["error"] = "ctags failed: " + failure(out)
            say(result["error"])
            return result
        if not result["parser"]:
            say("no parser for %s: ctags reads no language from its name" % own)
            if not result["name"]:
                return result
            say("falling back to git grep")
            steps = ["grep"]
    for step in steps:
        say("== %s" % step)
        if step == "define":
            lines = point_lines(point)
            out = spans(tree, [own])
            t = enclosing(out.pop("rows"), own, lines[0]) if lines else None
            result["name"] = t["name"] if t else ""
            shown = (
                ["%s:%d  %s (%s)" % (own, t["line"], t["name"], t.get("kind", ""))]
                if t
                else ["no definition holds that line"]
            )
        elif step in ("grep", "code"):
            out = grep(root, ref, own, result["name"]) if step == "grep" else code(tree, own, result["name"])
            result["files"], result["total"] = out.pop("files"), out.pop("total")
            shown = ["%s:%d  ×%d" % (p, min(n), len(n)) for p, n in result["files"].items()]
            if result["total"] > len(result["files"]):
                shown.append("showing the %d most-hit of %d files" % (len(result["files"]), result["total"]))
        else:
            out = scope(tree, result["files"], result["name"])
            result["scopes"] = out.pop("scopes")
            shown = [
                "%s%s%s" % (p, "  defines" if s["defines"] else "", "  in " + ", ".join(s["in"][:3]) if s["in"] else "")
                for p, s in result["scopes"].items()
            ]
        say("$ %s" % out["cmd"])
        for line in shown:
            say(line)
        if out["stderr"].strip():
            say(out["stderr"].rstrip())
        say("-- %s %s in %dms" % (step, "ok" if out["ok"] else "failed", out["ms"]))
        if not out["ok"]:
            result["error"] = "%s failed: %s" % (step, failure(out))
            return result
        if not result["name"]:
            return result
    result["ok"] = True
    return result
