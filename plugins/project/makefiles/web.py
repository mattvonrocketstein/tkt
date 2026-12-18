"""The makefiles concern's page, urn:tkt:plugin:project/makefiles: the project's Makefile targets, as json for the data api and as the page mk.js draws from it."""

import json
import os
import subprocess
from html import escape as esc
from urllib.parse import quote, urlsplit

from microdot.wsgi import Microdot, Response

from libtkt import tkt, ui
from libtkt.views import answers_json, as_json, home, serve, skinned, wanted_json

app = Microdot()
AT = "urn:tkt:plugin:project/makefiles"
MAKEFILE = "urn:tkt:src:fs::Makefile"
FAVORITES = "$.makefiles.favorites"
# the groups of targets, in the order they stand
GROUPS = (("favorites", "Favorites"), ("plain", "Nonparametric"), ("parametric", "Parametric"))
NO_AMK = "Automation needs the amk platform, which only the omnibus tkt runs on."


def lit(s: str) -> str:
    return "'%s'" % s.replace("'", "''")


def favorites() -> list:
    """The targets marked favorite, as the project's own config in the tracker keeps them; none before tkt init made its table."""
    try:
        got = json.loads(
            tkt(
                "sql",
                "--json",
                "select json_extract(config, %s) as f from fx_project_config where id=1" % lit(FAVORITES),
            )
            or "[]"
        )
    except (RuntimeError, ValueError):
        return []
    found = json.loads(got[0]["f"] or "[]") if got and got[0].get("f") else []
    return [f for f in found if isinstance(f, str)]


def set_favorites(names: list) -> None:
    tkt(
        "run",
        "sql",
        stdin="update fx_project_config set config=json_set(json_set(config, '$.makefiles', json(coalesce(json_extract(config, '$.makefiles'), '{}'))),"
        " %s, json(%s)), mtime=datetime('now') where id=1;" % (lit(FAVORITES), lit(json.dumps(names))),
    )


def amk() -> str:
    """The omnibus binary this page runs under, which is built on amk; empty for the tkt script."""
    return os.environ.get("TKT_OMNIBUS", "")


def parse(binary: str, root: str) -> dict:
    """The project's Makefile as amk's parser reads it: targets by name, none for a project with no Makefile."""
    if not os.path.isfile(os.path.join(root, "Makefile")):
        return {}
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run(
        [binary, "--parse", "Makefile"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "--parse failed")
    return json.loads(done.stdout)


def source() -> dict:
    """The Makefile as a src chip's data."""
    at = MAKEFILE[len("urn:tkt:src:") :]
    return {
        "id": at,
        "path": "Makefile",
        "provider": "fs",
        "href": "%s/ext/tkt/plugin/src/?id=%s" % (home(), quote(at, safe="")),
    }


def listing(targets: dict) -> list:
    """The targets in the Makefile's order, each its name, the group it stands in while not a favorite, whether it is
    a favorite, whether it is parametric, its line and the page showing it there, its docs and its prerequisites."""
    # make's special targets are directives rather than things to run
    shown = {n: t for n, t in targets.items() if not (n.startswith(".") and n[1:].isupper())}
    favs = set(favorites())
    rows = []
    for n, t in sorted(shown.items(), key=lambda kv: (not kv[1].get("lineno"), kv[1].get("lineno") or 0)):
        line = t.get("lineno") or 0
        row = {
            "name": n,
            "group": "parametric" if t.get("parametric") else "plain",
            "favorite": n in favs,
            "parametric": bool(t.get("parametric")),
            "line": line,
            "docs": " ".join(t.get("docs") or []),
            "prereqs": [p for p in t.get("prereqs") or [] if p != "|"],
        }
        if line:
            row["href"] = "%s/ext/tkt/plugin/planner/symbolist/Makefile?symbol=%s&line=%d" % (
                home(),
                quote(n, safe=""),
                line,
            )
        rows.append(row)
    return rows


def data(binary: str, filter: str = "") -> dict:
    """The page's json: its urn, the Makefile, the groups in order, and the targets, only the favorites when the
    filter is favorite."""
    targets = listing(parse(binary, os.path.dirname(os.environ.get("TKT_DB") or "")))
    if filter == "favorite":
        targets = [t for t in targets if t["favorite"]]
    return {
        "urn": AT,
        "makefile": source(),
        "groups": [{"key": key, "label": label} for key, label in GROUPS],
        "targets": targets,
    }


@app.get("/")
@answers_json
def makefiles(request):
    binary, asked = amk(), wanted_json(request)
    if not binary:
        if asked:
            return as_json({"error": NO_AMK}, 503)
        return skinned("Automation", ui.card("Automation", "<p>%s</p>" % NO_AMK, kind="error"), 503)
    if asked:
        try:
            return as_json(data(binary, request.args.get("filter") or ""))
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
            return as_json({"error": str(e), "makefile": source()}, 500)
    at = "%s/ext/tkt/plugin/project" % esc(home())
    body = '<div class="tkt-mk" data-mk-api="%s/makefiles"><p class="tkt-card-meta">Loading…</p></div>' % at
    assets = '<link rel="stylesheet" href="%s/mk.css">\n<script src="%s/mk.js"></script>\n' % (at, at)
    return skinned("Automation", ui.card("Automation", body), head=assets)


@app.post("/favorite")
def favorite(request):
    """A target marked favorite or not; refused unless it comes from a page on this server."""
    if urlsplit(request.headers.get("Referer") or "").netloc != (request.headers.get("Host") or "?"):
        return refused("refused a request from another site", 403)
    got = request.json or {}
    name, on = str(got.get("target") or ""), bool(got.get("on"))
    if not name:
        return refused("no target named")
    have = favorites()
    want = [f for f in have if f != name] + ([name] if on else [])
    try:
        set_favorites(want)
    except RuntimeError as e:
        return refused(str(e), 500)
    return {"favorites": want}


def refused(text: str, status: int = 400) -> Response:
    """An error answer as json, its message in error, since fossil wraps a plain text answer in the site's page."""
    return Response({"error": text}, status_code=status)


serve(app)
