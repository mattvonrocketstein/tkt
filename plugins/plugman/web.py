"""plugman's pages: the list of plugins, and one page per plugin's config drawn as a schema form beside its json."""

import json
import os
import re
import subprocess
from html import escape as esc
from urllib.parse import urlencode
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response, redirect

from libtkt import ui

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.environ.get("TKT_DB") or "")
TKT_DIR = os.path.join(PROJECT, ".tkt")
CONFIG_FILE = os.path.join(TKT_DIR, "tkt.json")
# the list's first row: not a plugin, but the tracker's own settings, so no plugin may take its name here
GLOBALS = "globals"
SELF = os.environ.get("TKT_PLUGIN_NAME") or "plugman"
CLI = "plugins"

UP = (
    '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M5 12l14 0"/><path d="M5 12l6 6"/><path d="M5 12l6 -6"/></svg>'
)


def tkt_json(*args):
    """What the tkt that ran this page prints for these arguments, as json."""
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", *args],
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=90,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "tkt %s failed" % " ".join(args))
    return json.loads(done.stdout or "null")


def plugins():
    return [p for p in tkt_json("config", "--plugins").get("plugins", []) if p["name"] != GLOBALS]


def shown_path(path):
    """A path as the server sees it: relative inside the project, with a tilde under home."""
    home = os.environ.get("HOME") or ""
    if PROJECT and path.startswith(PROJECT + "/"):
        return path[len(PROJECT) + 1 :]
    if home and path.startswith(home + "/"):
        return "~/" + path[len(home) + 1 :]
    return path


def origin(folder):
    if folder.startswith("/zip/"):
        return "builtin"
    return "project config" if folder.startswith(TKT_DIR + "/") else "search path"


def card(kind, label, body, **opts):
    """A card as tkt's own pages draw one, with its fold and copy controls."""
    return ui.card(label, body or None, kind=kind, controls=True, **opts)


def skinned(title, body, status=200):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    return Response(
        "<div class='fossil-doc' data-title='%s'>\n<div class='submenu tkt-submenu-group'></div>\n%s</div>\n"
        % (esc(title), body),
        status,
        {"Content-Type": "text/html; charset=utf-8"},
    )


def mark_icon(on, tip):
    """A tabler check for yes or an x for no, tinted by the stylesheet, with the tooltip given."""
    return (
        '<span class="tkt-plugin-on tkt-plugin-on-%s" role="img" aria-label="%s" title="%s" style="--tkt-icon: url(&quot;%s/icons/%s.svg&quot;)"></span>'
        % (
            "yes" if on else "no",
            esc(tip),
            esc(tip),
            esc(BASE.replace("/ext/tkt/plugin/", "/uv/plugin/")),
            "square-check" if on else "square-x",
        )
    )


def enabled_icon(p):
    on = p.get("enabled", True)
    return mark_icon(on, "enabled: %s" % ("yes" if on else "no"))


def skin_kinds(cfg):
    """Which of css and js a plugin's enabled skin entries add to fossil's pages."""
    skins = [s for s in cfg.get("skin") or [] if isinstance(s, dict) and s.get("enabled") is not False]
    return [k for k in ("css", "js") if any(s.get(k) for s in skins)]


def docs_url(name, folder, docs_base):
    """The plugin's page in the docs site the ui plugin names, for a plugin whose readme the docs generate."""
    try:
        with open(os.path.join(folder, "README.md")) as f:
            generated = "generated from docs/plugins/" in f.readline()
    except OSError:
        generated = False
    if not (docs_base and generated):
        return ""
    url = "%s/plugins/%s/" % (docs_base.rstrip("/"), name)
    if not docs_base.startswith("/"):
        return url
    home = BASE[: BASE.find("/ext/")] if "/ext/" in BASE else ""
    return home + url + "?" + urlencode({"back": BASE, "back_title": "All plugins"})


def plugin_chip(p, cfg, docs_base, href=None, switch=True, schema=""):
    """The plugin chip, which ui.js builds from these data attributes."""
    name, entries, folder = p["name"], p.get("entries") or {}, p.get("dir") or ""
    parts = [
        [k, os.path.basename(entries[e])]
        for k, e in (("cli", "main"), ("web", "web"), ("rpc", "rpc"))
        if entries.get(e)
    ]
    if skin_kinds(cfg):
        parts.append(["skin", " and ".join(skin_kinds(cfg))])
    attrs = {
        "name": name,
        "href": "%s/%s" % (BASE, name) if href is None else href,
        "enabled": "on" if p.get("enabled", True) else "off",
        "parts": json.dumps(parts),
        "docs": docs_url(name, folder, docs_base),
        "schema": schema,
        "page": "%s/%s" % (BASE.rsplit("/", 1)[0], name) if entries.get("web") else "",
        "origin": origin(folder),
        "folder": shown_path(os.path.dirname(folder)),
    }
    out = "".join(' data-%s="%s"' % (k, esc(v)) for k, v in attrs.items() if v)
    switchable = switch and name != SELF and not p.get("core")
    return '<span class="tkt-plugin"%s%s></span>' % (out, " data-switch" if switchable else "")


def origin_tabs(found):
    """A tab for every plugin and one per origin, each counting its plugins; plugins.js filters the chips. The project
    config tab is always there, as project-config, since it holds the project's own settings too."""
    origins = [origin(p.get("dir") or "") for p in found]
    return [("all", "All", len(found))] + [
        ("project-config" if k == "project config" else "origin=" + k.replace(" ", "-"), k.capitalize(), origins.count(k))
        for k in ("builtin", "project config", "search path")
        if k in origins or k == "project config"
    ]


@app.get("/")
def route_page(request):
    found = plugins()
    config = tkt_json("config") or {}
    cfgs = {k: v for k, v in (config.get("plugins") or {}).items() if isinstance(v, dict)}
    docs_base = ((cfgs.get("ui") or {}).get("docs") or {}).get("base_url") or ""
    chips = "".join(
        plugin_chip(p, cfgs.get(p["name"], {}), docs_base) + "\n" for p in sorted(found, key=lambda p: p["name"])
    )
    grid = (
        '<div class="tkt-plugin-grid tkt-nav" id="tkt-plugins" data-base="%s">\n'
        '<span class="tkt-plugin" title="settings for the whole tracker" data-name="%s" data-href="%s/%s" data-origin="project config" data-folder="%s"></span>\n'
        "%s</div>\n"
        % (esc(BASE), GLOBALS, esc(BASE), GLOBALS, esc(shown_path(CONFIG_FILE)), chips)
        + '<link rel="stylesheet" href="%s/detail.css">\n<script defer src="%s/plugins.js"></script>\n'
        % (esc(BASE), esc(BASE))
    )
    return skinned("Plugins", card("tkt-card-report", "Plugins: ", grid, tabs=origin_tabs(found)))


def reply(json_reply, status, message=None, done=None):
    """An answer as the caller asked for it: json for the script, else a skinned page or a redirect back to the list."""
    if json_reply:
        return Response(
            json.dumps({"error": message} if message else done), status, {"Content-Type": "application/json"}
        )
    return skinned(str(status), "<p>%s</p>\n" % esc(message), status) if message else redirect(BASE)


def same_origin():
    env = os.environ
    return (env.get("HTTP_REFERER") or "").startswith(
        "%s://%s/" % (env.get("REQUEST_SCHEME") or "http", env.get("HTTP_HOST") or "")
    )


def route_switch(request, on):
    """Turn a plugin on or off in the project's config: same site and admin only, then through plugman's own command."""
    form = request.form or {}
    json_reply = form.get("json") == "1"
    if not same_origin():
        return reply(
            json_reply,
            403,
            "refused a request from another site (referer: %s)" % (os.environ.get("HTTP_REFERER") or "none"),
        )
    caps = os.environ.get("FOSSIL_CAPABILITIES") or ""
    if "a" not in caps and "s" not in caps:
        return reply(json_reply, 403, "turning a plugin %s takes admin" % ("on" if on else "off"))
    name = form.get("name") or ""
    if name == SELF or not any(p["name"] == name and (on or not p.get("core")) for p in plugins()):
        return reply(json_reply, 404, "no plugin named %s that can be switched" % name)
    verb = "enable" if on else "disable"
    try:
        tkt_json(CLI, verb, name)
    except RuntimeError as e:
        return reply(json_reply, 500, str(e))
    return reply(json_reply, 200, done={verb + "d": name})


@app.post("/enable")
def route_enable(request):
    return route_switch(request, True)


@app.post("/disable")
def route_disable(request):
    return route_switch(request, False)


def up_link():
    return '<a class="tkt-plugin-up" href="%s" aria-label="All plugins" title="All plugins">%s</a>' % (esc(BASE), UP)


def detail_page(title, head, schema_def, doc, note, above=""):
    """A json document in a form drawn from the schema part named, beside the json it would save; nothing is saved yet."""
    switch = '<label class="tkt-switch"><input type="checkbox" id="tkt-plugin-split"><span class="tkt-switch-track" aria-hidden="true"></span>As JSON</label>'
    # inside a json script block only a closing tag could break out, so its slash is escaped
    data = (doc if isinstance(doc, str) else json.dumps(doc, indent=2)).replace("</", "<\\/")
    form = (
        '<div class="tkt-plugin-detail"><script type="application/json" class="tkt-jedison-data">%s</script>' % data
        + '<div class="tkt-jedison-form" data-schema="%s/tkt.schema.json" data-def="%s" data-readonly="false"></div>\n'
        % (esc(BASE), esc(schema_def))
        + '<div class="tkt-plugin-jsonpane"><pre class="tkt-jedison-json"></pre></div></div>\n'
    )
    body = (
        ("<p>%s</p>\n" % esc(note) if note else "") + form + '<p class="tkt-card-meta">Edits are not saved yet.</p>\n'
    )
    assets = (
        '<link rel="stylesheet" href="%s/detail.css">\n<script src="%s/vendor/jedison/jedison.umd.js"></script><script src="%s/detail.js"></script>\n'
        % ((esc(BASE),) * 3)
    )
    return skinned(title, above + card("tkt-card-report", head + switch, body) + assets)


def read_json(path):
    with open(path) as f:
        return json.load(f)


def route_globals():
    """The tracker's own tkt.json, less its plugins part, which each plugin's page stands for."""
    doc, note = {}, None
    if not os.path.isfile(CONFIG_FILE):
        note = "There is no tkt.json yet; the form starts empty."
    else:
        try:
            doc = read_json(CONFIG_FILE)
            doc.pop("plugins", None)
        except (OSError, ValueError, AttributeError):
            doc, note = {}, "This file is not valid json; the form starts empty."
    head = '%s%s <span class="tkt-card-meta"><code>%s</code> (project config)</span>' % (
        up_link(),
        GLOBALS,
        esc(shown_path(CONFIG_FILE)),
    )
    return detail_page("Globals", head, "globals", doc, note)


@app.get("/<name>")
def route_detail(request, name):
    """One plugin's own tkt.json."""
    if name == GLOBALS:
        return route_globals()
    p = next((p for p in plugins() if p["name"] == name), None) if re.fullmatch(r"[a-z0-9_-]+", name) else None
    if not p or not p.get("dir"):
        return skinned("404", "<p>no plugin %s</p>\n" % esc(name), 404)
    conf = os.path.join(p["dir"], "tkt.json")
    doc, note = {}, None
    if os.path.isfile(conf):
        # the file's own text goes to the form, once it is known to parse
        try:
            with open(conf) as f:
                doc = f.read().rstrip("\n")
            json.loads(doc)
        except (OSError, ValueError):
            doc = {}
            note = "This plugin's tkt.json is not valid json; the form starts empty."
    else:
        note = "This plugin has no tkt.json; the form starts empty."
    # a plugin with keys of its own has its own part of the schema
    defs = read_json(os.path.join(HERE, "tkt.schema.json")).get("$defs") or {}
    schema_def = "plugin-%s" % name if "plugin-%s" % name in defs else "plugin"
    head = 'Config <span class="tkt-card-meta"><code>%s</code> (%s)</span>' % (esc(shown_path(conf)), origin(p["dir"]))
    return detail_page("Plugin %s" % name, head, schema_def, doc, note, chip_card(p, schema_def))


def chip_card(p, schema_def):
    """The plugin's chip, naming its own page, docs and part of the schema; the switch stays on the plugins page."""
    name = p["name"]
    cfgs = {k: v for k, v in ((tkt_json("config") or {}).get("plugins") or {}).items() if isinstance(v, dict)}
    docs_base = ((cfgs.get("ui") or {}).get("docs") or {}).get("base_url") or ""
    main = "%s/%s" % (BASE.rsplit("/", 1)[0], name) if (p.get("entries") or {}).get("web") else ""
    chip = plugin_chip(
        p,
        cfgs.get(name, {}),
        docs_base,
        href=main,
        switch=False,
        schema="%s/tkt.schema.json#/$defs/%s" % (BASE, schema_def),
    )
    return card(
        "tkt-card-report tkt-card-chip",
        "%sPlugin: %s" % (up_link(), chip),
        markdown(cfgs.get(name, {}).get("description")),
    )


def markdown(text):
    """Markdown as fossil draws it, keeping only html that is safe to show."""
    if not isinstance(text, str) or not text.strip():
        return ""
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", "run", "test-markdown-render", "--safe", "-"],
        env=env,
        input=text,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return done.stdout if done.returncode == 0 else "<p>%s</p>" % esc(text)


def serve(app):
    """Run the app for the one request fossil handed tkt, mounted at this plugin's address."""
    env = os.environ
    root = Microdot()
    root.mount(app, url_prefix=BASE)
    # the page's bare address carries no path of its own, and fossil leaves out two things the adapter reads
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


serve(app)
