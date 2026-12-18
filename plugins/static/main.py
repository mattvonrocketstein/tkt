"""static's command, tkt static: search the sites' pages, each hit a urn of the page section it falls in."""

import json
import os
import re
import subprocess
import sys

from libtkt import format_args, misuse
from libtkt.static import sites
from libtkt.urn import Urn

USAGE = "usage: tkt static search <text> [<site>...] [--json]"
HELP = {
    "name": "static",
    "summary": "the static sites the hub serves",
    "commands": [
        {
            "name": "search",
            "args": "<text> [<site>...] [--json]",
            "summary": "the page sections holding the text, by site",
        },
    ],
}

ANCHOR = re.compile(r"<h[1-6][^>]*\bid=[\"']([^\"']+)[\"']", re.I)
MAIN = re.compile(r"<main\b|<article\b|\brole=[\"']main[\"']", re.I)
TAG = re.compile(r"<script\b.*?</script>|<style\b.*?</style>|<[^>]+>", re.I | re.S)


def folder(path):
    """A site's folder, as the static socket finds it."""
    if path.startswith("{plugin}"):
        return os.path.dirname(os.path.abspath(__file__)) + path[len("{plugin}") :]
    if path.startswith("/"):
        return path
    project = os.path.dirname(os.environ.get("TKT_DB") or "") or os.getcwd()
    return os.path.join(project, re.sub(r"^\./", "", path))


def candidates(base, text):
    """The site's html files holding the text anywhere, by grep."""
    out = subprocess.run(
        ["grep", "-rliF", "--include=*.html", "--include=*.htm", "--", text, base], capture_output=True, text=True
    )
    return sorted(out.stdout.splitlines())


def content(html):
    """A page's own content, from its main element to its footer, when it marks one; else the whole page."""
    start = MAIN.search(html)
    if not start:
        return html
    end = html.find("<footer", start.end())
    return html[start.start() : end if end > 0 else len(html)]


def sections(html):
    """A page's sections: the anchor each starts at, empty for the part before the first, and its text."""
    html = content(html)
    cuts = [(0, "")] + [(m.start(), m.group(1)) for m in ANCHOR.finditer(html)]
    for (start, at), (end, _) in zip(cuts, cuts[1:] + [(len(html), "")]):
        yield at, TAG.sub(" ", html[start:end])


def search(name, site, text):
    base = folder(site.get("path", "")).rstrip("/")
    hits, needle = [], text.lower()
    for path in candidates(base, text):
        rel = os.path.relpath(path, base)
        page = re.sub(r"(^|/)index\.html?$", r"\1", rel)
        with open(path, encoding="utf-8", errors="replace") as f:
            html = f.read()
        for at, body in sections(html):
            if needle in body.lower():
                params = dict({"path": page} if page else {}, **({"at": at} if at else {}))
                hits.append(str(Urn("static", name, params=params)))
    return hits


def main(args):
    verb = args[0] if args else ""
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
        return 0
    if verb != "search":
        misuse(USAGE)
    fmt, rest = format_args(args[1:], usage=USAGE)
    if not rest:
        misuse(USAGE)
    text, wanted, known = rest[0], rest[1:], sites()
    for name in wanted:
        if name not in known:
            misuse("static: no site named %s; the sites are %s" % (name, ", ".join(known)))
    found = {name: search(name, known[name], text) for name in wanted or known}
    if fmt == "json":
        print(json.dumps(found, indent=2))
    else:
        for urns in found.values():
            for urn in urns:
                print(urn)
    return 0


sys.exit(main(sys.argv[1:]))
