"""planner's xref search, imported as from libtkt.planner import xref: the other files that mention a touch point's
symbol, by git grep at effort 1, by ast-grep and ctags from symbolist/docker-compose.tools.yml at effort 2."""

import json
import os
import re
import shlex
import subprocess
import time

from libtkt import git, urn

XREF_LIMIT = 200
TOOL_TIMEOUT = 240
TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "symbolist", "docker-compose.tools.yml")
COMPOSE_NOISE = re.compile(r"^\s*Container |^time=\S+ level=(warning|info)")


def symbol(point: dict) -> str:
    """The site's last identifier, so a site such as pkg.mod.func() searches as func."""
    found = re.findall(r"[A-Za-z_]\w*", str(point.get("site") or ""))
    return found[-1] if found else ""


def src_at(point: dict):
    """The ref and path of the file a point is at, from its src urn in any form the urn grammar reads: git's in this
    repo, or a plugin's under plugins/; None for a point at anything else."""
    try:
        u = urn.Urn.load(point.get("at"))
        provider, meta, path = u.parts() if isinstance(u, urn.Src) else (None, "", "")
    except (ValueError, TypeError):
        return None
    if provider == "plugin" and meta:
        return "", "plugins/%s/%s" % (meta, path)
    return (meta.partition("@")[2], path) if provider == "git" else None


def point_lines(point: dict):
    """The point's line or interval, as a first and last line; None when it gives none."""
    m = re.match(r"^\D*(\d+)(?:\D+(\d+))?", str(point.get("line") or ""))
    return (int(m.group(1)), int(m.group(2) or m.group(1))) if m else None


def run(argv: list, env=None, shown=None) -> dict:
    """One command's run: what it was, as shown, how long it took, and its output, with its errors less compose's."""
    start = time.monotonic()
    try:
        done = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=TOOL_TIMEOUT)
        rc, stdout, stderr = done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired as e:
        rc, stdout, stderr = 124, "", "timed out after %ds\n%s" % (TOOL_TIMEOUT, e.stderr or "")
    return {
        "cmd": shlex.join(shown or argv),
        "ms": int((time.monotonic() - start) * 1000),
        "ok": rc in (0, 1),
        "stderr": "\n".join(l for l in str(stderr).splitlines() if not COMPOSE_NOISE.search(l)),
        "stdout": stdout,
    }


def tool(root: str, name: str, *args: str) -> dict:
    """One run of a tool from docker-compose.tools.yml over root, mounted read-only, with its json lines as rows."""
    out = run(
        ["docker", "compose", "-f", TOOLS, "run", "--rm", "-T", name, *args],
        env=dict(os.environ, TKT_SYMBOLIST_SRC=root),
        shown=[name, *args],
    )
    rows = []
    for line in out.pop("stdout").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    out["rows"] = rows
    return out


def spans(root: str, paths: list) -> dict:
    """ctags over the paths: each named definition with its start and end line, as its rows."""
    out = tool(root, "ctags", "--output-format=json", "--fields=+nKse", "-o", "-", *paths)
    out["rows"] = [
        t for t in out["rows"] if t.get("_type") == "tag" and t.get("line") and not t.get("name", "").startswith("AnonymousFunction")
    ]
    return out


def enclosing(tags: list, path: str, line: int):
    """The tightest definition in path whose lines hold line; None outside them all."""
    held = [t for t in tags if t.get("path") == path and t["line"] <= line <= t.get("end", t["line"])]
    return min(held, key=lambda t: t.get("end", t["line"]) - t["line"]) if held else None


def by_file(pairs, own: str) -> dict:
    """Hits as path and line pairs, grouped as each path's lines, leaving out the point's own file."""
    files = {}
    for path, num in pairs:
        if path != own:
            files.setdefault(path, []).append(num)
    return dict(sorted(files.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:XREF_LIMIT])


def grep(root: str, ref: str, own: str, name: str) -> dict:
    """Each line that holds the name as a word, by git grep at the ref."""
    out = run(["git", "-C", root, "grep", "-n", "-w", "-F", "-I", "-e", name] + ([ref] if ref else []) + ["--"])
    pairs = []
    for line in out.pop("stdout").splitlines():
        parts = line.split(":", 3 if ref else 2)
        path, num = (parts[1], parts[2]) if ref else (parts[0], parts[1])
        if num.isdigit():
            pairs.append((path, int(num)))
    out["files"] = by_file(pairs, own)
    return out


def code(root: str, own: str, name: str) -> dict:
    """Each place the name is code, not comment or string, by ast-grep over the working tree."""
    out = tool(root, "sg", "run", "--pattern", name, "--json=stream", ".")
    out["files"] = by_file(((h["file"], h["range"]["start"]["line"] + 1) for h in out.pop("rows")), own)
    return out


def scope(root: str, files: dict, name: str) -> dict:
    """For each file's hits, the definitions that hold them, by ctags, and whether a hit is the name's own one."""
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
    the files that mention it, and at effort 2 where each mention sits. ok is false once a step fails."""
    found = src_at(point)
    root = os.path.dirname(git.find_git_dir() or "")
    result = {"name": symbol(point), "ref": "", "files": {}, "scopes": {}, "ok": False, "effort": effort}
    if not found or not root:
        say("xref needs a point at a file in this repo; this one is at %r" % point.get("at"))
        return result
    ref, own = found
    steps = (["define"] if not result["name"] else []) + (["code", "scope"] if effort >= 2 else ["grep"])
    for step in steps:
        say("== %s" % step)
        if step == "define":
            lines = point_lines(point)
            out = spans(root, [own])
            t = enclosing(out.pop("rows"), own, lines[0]) if lines else None
            result["name"] = t["name"] if t else ""
            shown = ["%s:%d  %s (%s)" % (own, t["line"], t["name"], t.get("kind", ""))] if t else ["no definition holds that line"]
        elif step == "grep":
            out = grep(root, ref, own, result["name"])
            result["files"], result["ref"] = out.pop("files"), ref
            shown = ["%s:%d  ×%d" % (p, min(n), len(n)) for p, n in result["files"].items()]
        elif step == "code":
            out = code(root, own, result["name"])
            result["files"] = out.pop("files")
            shown = ["%s:%d  ×%d" % (p, min(n), len(n)) for p, n in result["files"].items()]
        else:
            out = scope(root, result["files"], result["name"])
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
        if not out["ok"] or not result["name"]:
            return result
    result["ok"] = True
    return result
