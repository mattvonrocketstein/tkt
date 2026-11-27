"""Render docs/**/*.md.j2, for the mkdocs site or for GitHub.

Usage: python3 render.py SRC_DIR OUT_DIR
       python3 render.py --github SRC_DIR REPO_ROOT
The first renders each SRC_DIR/<path>.md.j2 to OUT_DIR/<path>.md for the site; macros/ and includes/ are import-only.
The second renders the templates that back a file in the repo, as GITHUB maps them, leaving header markers for mdheaders.
Templates see `name` (the file name without .md.j2), `target` ("site" or "github"), and `site`, for links to site pages,
`read(path)`, a file's text by path from the repo root, `plugin_help(name)`, what `tkt <name> help --json` says,
`schema_doc(name)`, a plugin's config schema as Markdown reference,
and `plugin_roles(name)` and `plugin_tools(name)`, its roles and tools as its directory layout has them.
"""

import ast
import glob
import json
import os
import re
import subprocess
import sys
import urllib.parse

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

import schemadoc

SKIP = ("macros", "includes", "theme", "tools", "img", ".stage", ".venv", "site")


def sh(cmd):
    proc = subprocess.run(cmd, shell=True, text=True, capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write("render: %s exited %s\n%s" % (cmd, proc.returncode, proc.stderr))
    return proc.stdout


def reader(src):
    """A file's text, by path from the repo root; empty when it does not exist."""
    root = os.path.dirname(os.path.abspath(src))

    def read(path):
        path = os.path.join(root, path)
        if not os.path.exists(path):
            return ""
        with open(path) as handle:
            return handle.read().rstrip("\n")

    return read


def cataloger(src):
    """A plugin's roles and tools, read from its directory layout: roles/*.md, and each @Tool def in tools.py."""
    plugins = os.path.join(os.path.dirname(os.path.abspath(src)), "plugins")

    def roles(name):
        out = []
        for path in sorted(glob.glob(os.path.join(plugins, name, "roles", "*.md"))):
            with open(path) as handle:
                head = next((line for line in handle if line.startswith("# ")), "")
            stem = os.path.basename(path)[: -len(".md")]
            out.append({"name": stem, "title": head[2:].strip() or stem, "path": "roles/" + stem + ".md"})
        return out

    def tools(name):
        path = os.path.join(plugins, name, "tools.py")
        if not os.path.exists(path):
            return []
        with open(path) as handle:
            tree = ast.parse(handle.read())
        out = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and any(
                isinstance(d, ast.Call) and getattr(d.func, "id", "") == "Tool" for d in node.decorator_list
            ):
                doc = " ".join((ast.get_docstring(node) or "").split())
                out.append({"name": node.name, "summary": doc, "path": "tools.py"})
        return out

    return roles, tools


def helper(src):
    """A plugin's help json, from the tkt on PATH over this repo's plugins; None when it has none."""
    root = os.path.dirname(os.path.abspath(src))
    env = {**os.environ, "TKT_PLUGINS": os.path.join(root, "plugins")}

    def plugin_help(name):
        # through sh, since the omnibus is an APE binary that only a shell can exec
        proc = subprocess.run(
            ["sh", "-c", 'exec tkt "$@"', "tkt", name, "help", "--json"],
            cwd=root,
            env=env,
            text=True,
            capture_output=True,
        )
        try:
            out = json.loads(proc.stdout)
        except ValueError:
            sys.stderr.write("render: tkt %s help --json gave no json\n%s" % (name, proc.stderr))
            return None
        return out if isinstance(out, dict) else None

    return plugin_help


class ConfigLoader(yaml.SafeLoader):
    """A safe loader that reads mkdocs's python tags, such as a fence's format function, as nothing."""


ConfigLoader.add_multi_constructor("tag:yaml.org,2002:python/", lambda loader, suffix, node: None)


def environment(src):
    with open(os.path.join(src, "mkdocs.yml")) as handle:
        config = yaml.load(handle, Loader=ConfigLoader) or {}
    env = Environment(loader=FileSystemLoader([src]), undefined=StrictUndefined, keep_trailing_newline=True)
    site_url = config.get("site_url") or ""
    plugins = os.path.join(os.path.dirname(os.path.abspath(src)), "plugins")
    roles, tools = cataloger(src)
    env.globals.update(
        plugin_roles=roles,
        plugin_tools=tools,
        sh=sh,
        bash=sh,
        env=os.getenv,
        config=config,
        read=reader(src),
        plugin_help=helper(src),
        schema_doc=lambda name: schemadoc.schema_doc(plugins, name),
    )
    env.globals["_"] = urllib.parse.urlparse(site_url).path.rstrip("/")
    return env


def site_root(rel):
    """The site's root relative to the page built from `rel`, so the site works under any mount path."""
    stem = rel[: -len(".md.j2")]
    page = os.path.dirname(stem) if os.path.basename(stem) == "index" else stem
    depth = len([part for part in page.split(os.sep) if part])
    return "/".join([".."] * depth) or "."


def render(env, rel, target):
    """`site` is the site's base url: absolute on GitHub, relative to the page on the site itself."""
    name = os.path.basename(rel)[: -len(".md.j2")]
    site = env.globals["config"]["site_url"].rstrip("/") if target == "github" else site_root(rel)
    return env.get_template(rel).render(name=name, target=target, site=site)


def templates(src):
    for base, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for name in sorted(files):
            if name.endswith(".md.j2"):
                yield os.path.relpath(os.path.join(base, name), src)


def github_targets(src):
    """Each template that backs a file in the repo, paired with that file, relative to the repo root."""
    yield "overview.md.j2", "README.md"
    for path in sorted(glob.glob(os.path.join(src, "plugins", "*.md.j2"))):
        name = os.path.basename(path)[: -len(".md.j2")]
        if name == "index":
            continue
        yield os.path.join("plugins", name + ".md.j2"), os.path.join("plugins", name, "README.md")


MARKER = re.compile(
    r'^<!--\s*header\s+(?:(?P<level>#{1,6})\s+)?(?P<id>[a-z0-9][a-z0-9-]*)\s+"(?P<title>[^"]+)".*?-->\n'
    r"(?:.*\n)*?<!--\s*/header\s*-->$",
    re.M,
)

# the site themes images by its own toggle, so a picture's OS dark-mode variant is dropped
DARK_SOURCE = re.compile(r'<source media="\(prefers-color-scheme: dark\)"[^>]*>')

RELATIVE_LINK = re.compile(r"\]\((?![a-z]+:|#|/)([^)\s]+)\)")


def for_site(body, env, rel):
    """Turn header markers into plain headings, and repo paths into site or repository urls."""
    body = MARKER.sub(lambda m: "%s %s {#%s}" % (m["level"] or "##", m["title"], m["id"]), body)
    body = DARK_SOURCE.sub("", body)
    body = body.replace("docs/img/", site_root(rel) + "/img/")
    if rel.startswith("plugins" + os.sep) and os.path.basename(rel) != "index.md.j2":
        tree = "%s/tree/main/plugins/%s/" % (env.globals["config"]["repo_url"], os.path.basename(rel)[: -len(".md.j2")])
        body = RELATIVE_LINK.sub(lambda m: "](%s)" % urllib.parse.urljoin(tree, m[1]), body)
    return body


def github(src, root):
    env = environment(src)
    for rel, dest in github_targets(src):
        with open(os.path.join(root, dest), "w") as handle:
            handle.write(render(env, rel, "github"))
        print("render: %s -> %s" % (rel, dest))


def main(src, out):
    env = environment(src)
    failed = []
    for rel in templates(src):
        dest = os.path.join(out, rel[:-3])
        try:
            body = for_site(render(env, rel, "site"), env, rel)
        except Exception as exc:
            failed.append(rel)
            sys.stderr.write("render: %s failed: %s: %s\n" % (rel, type(exc).__name__, exc))
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w") as handle:
            handle.write(body)
        print("render: %s -> %s" % (rel, dest))
    if failed:
        raise SystemExit("render: %d template(s) failed" % len(failed))


if __name__ == "__main__":
    if sys.argv[1] == "--github":
        github(*sys.argv[2:4])
    else:
        main(*sys.argv[1:3])
