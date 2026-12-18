"""hub's library, imported as from libtkt import hub: the sockets plugins contribute with a websocket.js, and where they go in the
hub's container."""

import functools
import http.client
import json
import os
import re
import subprocess

import libtkt
from libtkt import Plugin

REPO = os.environ.get("TKT_DB") or ""
STATE_DIR = os.path.join(os.path.dirname(REPO), ".tkt", "hub")
# every path the ingress serves that is not a page: services, sockets and the hub's own files
MACHINE = "/_/"
MUX = MACHINE + "mux"
PLUGINS_AT = "/opt/plugins"
PROJECT_AT = "/opt/project"
PROXY_JS = "ui.proxy.js"
WAIT_HTML = "wait.html"
# the keys whose values are links in a json answer
JSON_LINKS = ("href", "src", "api")


def tkt(*args, check=True):
    # through bash, which runs an ape binary that a host's own python cannot exec
    done = subprocess.run(
        ["bash", "-c", '"$@"', "_", os.environ.get("TKT_SELF") or "tkt", *args], capture_output=True, text=True
    )
    if check and done.returncode != 0:
        raise RuntimeError(libtkt.said(done.stderr, failed=True) or "tkt %s failed" % " ".join(args))
    return done.stdout


def port():
    return int(os.environ.get("TKT_SERVICE_PORT") or plugin.port)


def answers(port):
    """Whether websocketd itself answers behind the ingress: any reply but the ingress's own bad-gateway ones."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        conn.request("GET", MUX)
        return conn.getresponse().status not in (502, 503, 504)
    except OSError:
        return False
    finally:
        conn.close()


@functools.lru_cache(maxsize=None)
def found_plugins():
    """Every plugin tkt finds, asked once a process unless tkt handed this process the listing as it ran it."""
    given = libtkt.handed("plugins")
    if isinstance(given, dict):
        return given.get("plugins") or []
    return json.loads(tkt("config", "--plugins") or "{}").get("plugins") or []


def contributions():
    """Each enabled plugin with a websocket.js: its name, host folder, the script's path in the container, and whether
    that folder needs a mount, which one inside the tkt binary does not."""
    found = found_plugins()
    every = libtkt.config("plugins") or {}
    out = []
    for p in found:
        if p.get("enabled") is False:
            continue
        conf = every.get(p["name"]) or {}
        for entry, script in sorted((p.get("entries") or {}).items()):
            if entry != "websocket" and not entry.startswith("websocket/"):
                continue
            concern = entry.partition("/")[2]
            own = (conf.get(concern) or {}) if concern else conf
            shipped = script.startswith("/zip/")
            rel = "%s/%s/websocket.js" % (p["name"], concern) if concern else "%s/websocket.js" % p["name"]
            out.append(
                {
                    "name": "%s/%s" % (p["name"], concern) if concern else p["name"],
                    "plugin": p["name"],
                    "dir": p["dir"],
                    "mount": not shipped,
                    "config": socket_config(p["name"], concern, own.get("websocket") or {}),
                    "path": script if shipped else "%s/%s" % (PLUGINS_AT, rel),
                }
            )
    return out


def socket_config(name, concern, conf):
    """A socket's config, as its plugin or concern's library adds to it with a websocket_config of its own."""
    lib = libtkt.library(name)
    if lib is not None and concern:
        lib = getattr(lib, concern, None)
    hook = getattr(lib, "websocket_config", None)
    return hook(dict(conf)) if callable(hook) else conf


def registry():
    """The registry hub.js reads, the mounts of each contributing plugin's folder, and hub.js's folder."""
    found = contributions()
    hub_dir = next((os.path.dirname(c["path"]) for c in found if c["name"] == "hub"), None)
    sockets = {c["name"]: {"plugin": c["plugin"], "path": c["path"], "config": c["config"]} for c in found}
    mounts = sorted({"%s:%s/%s:ro" % (c["dir"], PLUGINS_AT, c["plugin"]) for c in found if c["mount"]})
    # the project folder, read-only, for sockets that serve its files: logs under .tkt, a built site
    mounts.append("%s:%s:ro" % (os.path.dirname(os.path.dirname(STATE_DIR)), PROJECT_AT))
    return sockets, mounts, hub_dir


def route(name: str) -> str:
    """A plugin's short path from the site's root: its route, else /<name>."""
    return (libtkt.config("plugins.%s.route" % name) or "/" + name) if name else ""


def concerns_in(folder) -> list:
    """A plugin folder's concerns, each subfolder with its own tkt.json, as tkt serves their pages; a plugin with no
    library of its own has them too."""
    if not folder or not os.path.isdir(folder):
        return []
    return [c for c in sorted(os.listdir(folder)) if os.path.isfile(os.path.join(folder, c, "tkt.json"))]


def subroutes() -> dict:
    """Each enabled plugin's declared routes for paths under its own, by <plugin>/<sub>."""
    out = {}
    for p in found_plugins():
        if p.get("enabled") is not False and p.get("name"):
            for sub, at in (libtkt.config("plugins.%s.subroutes" % p["name"]) or {}).items():
                out["%s/%s" % (p["name"], sub)] = at
    return out


def routes() -> dict:
    """Each enabled plugin's short route by its name, and each of its concerns' /<concern> by <plugin>/<concern>
    unless a plugin or an earlier concern has that route; concerns come first, so a longer address wins."""
    found = [p for p in found_plugins() if p.get("enabled") is not False and p.get("name")]
    plugins = {p["name"]: route(p["name"]) for p in found}
    taken, concerns = set(plugins.values()), subroutes()
    taken.update(concerns.values())
    for p in found:
        for c in concerns_in(p.get("dir")):
            if "/" + c not in taken:
                concerns["%s/%s" % (p["name"], c)] = "/" + c
                taken.add("/" + c)
    return dict(concerns, **plugins)


def proxy_rule(at, spec) -> str:
    """The ingress's location passing a path to a container on the tracker's network, as a plugin's proxy entry asks:
    its upstream as host:port, or an object with up and these, each optional: exact, to match the path alone rather
    than all under it; path, what the upstream sees, strip (the default) to drop the path, keep, a prefix ending in a
    slash to stand in for the path, or a fixed path; and wait, false to pass the upstream's gateway errors through
    rather than the skinned wait page."""
    spec = {"up": spec} if isinstance(spec, str) else dict(spec)
    path = str(spec.get("path") or "strip")
    rewrite = (
        ""
        if path == "keep"
        else "rewrite ^%s/(.*)$ %s$1 break; " % (at, path)
        if path.startswith("/") and path.endswith("/") and len(path) > 1
        else "rewrite ^ %s break; " % path
        if path.startswith("/")
        else "rewrite ^%s(/.*)$ $1 break; " % at
    )
    wait = "error_page 502 503 504 =503 %swait.html; " % MACHINE if spec.get("wait", True) else ""
    where = "= %s" % at if spec.get("exact") else "^~ %s/" % at
    return "location %s { %sset $up %s; %sproxy_pass http://$up; }" % (where, wait, spec["up"], rewrite)


def ingress_plugins():
    """Each enabled plugin whose config gives the ingress more than proxied paths: its name, folder and ingress entry,
    whose locations are nginx location blocks and whose njs is a module in its folder, imported under its name."""
    out = []
    for p in found_plugins():
        conf = (
            libtkt.config("plugins.%s.ingress" % p["name"]) if p.get("name") and p.get("enabled") is not False else None
        )
        if isinstance(conf, dict):
            out.append({"name": p["name"], "dir": p["dir"], "ingress": conf})
    return out


def njs_modules():
    """Each contributing plugin's njs module copied into the hub's folder, and the http-level imports of them."""
    folder = os.path.join(STATE_DIR, "njs")
    os.makedirs(folder, exist_ok=True)
    imports = []
    for p in ingress_plugins():
        if p["ingress"].get("njs"):
            with (
                open(os.path.join(p["dir"], p["ingress"]["njs"])) as src,
                open(os.path.join(folder, p["name"] + ".js"), "w") as f,
            ):
                f.write(src.read())
            imports.append("js_import %s from %s.js;" % (p["name"], p["name"]))
    return "\n".join(imports) + "\n"


LOCATION = re.compile(r"\s*location\s+(?:[=~^*]+\s+)?(\S+)")


def machinery(plugin: str, what: str, path: str) -> str:
    """The path, when it lies under the services prefix, where every proxied service and ingress location goes so none
    can shadow a page; else the error naming the plugin's entry."""
    if not path.startswith(MACHINE):
        raise ValueError("hub: %s's %s %s is not under %s" % (plugin, what, path or "(none)", MACHINE))
    return path


def routes_conf() -> str:
    """The ingress's pass of each path an enabled plugin's proxy names to its container on the tracker's network, its
    rewrite of each plugin's route to its pages, handed back to the fossil location, and the resolver every path fossil
    has no page for goes to."""
    rules = []
    for p in found_plugins():
        if p.get("enabled") is not False and p.get("name"):
            for sub, spec in (libtkt.config("plugins.%s.proxy" % p["name"]) or {}).items():
                at = (
                    sub
                    if sub.startswith("/")
                    else MACHINE[:-1] + "/".join(filter(None, (route(p["name"]), sub.strip("/"))))
                )
                rules.append(proxy_rule(machinery(p["name"], "proxy", at), spec))
    for p in ingress_plugins():
        for loc in p["ingress"].get("locations") or []:
            machinery(p["name"], "ingress location", (LOCATION.match(str(loc)) or [None, ""])[1])
            rules.append(str(loc))
    found = routes()
    for name, at in found.items():
        if at.startswith(MACHINE[:-1]):
            raise ValueError("hub: %s's route %s is under %s, which is for services, not pages" % (name, at, MACHINE))
    for name, at in found.items():
        # fossil refuses a path segment that starts with a dot or a dash, so such a path goes as the page's id
        plugin, _, sub = name.partition("/")
        rules.append(
            "location ~ ^%s/(.*/)?[.-][^/]*(/.*)?$ { rewrite ^%s/(.*)$ /ext/tkt/plugin/%s/?id=%s$1 last; }"
            % (at, at, plugin, sub + "/" if sub else "")
        )
        rules.append("location ~ ^%s(/.*)?$ { rewrite ^%s(/.*)?$ /ext/tkt/plugin/%s$1 last; }" % (at, at, name))
    # the path goes as a param, since fossil refuses a colon in a path, and raw, since a urn is already percent-encoded
    rules.append("location @find { rewrite ^ /ext/tkt/plugin/hub/find?text=$request_uri? last; }")
    return "\n".join(rules) + "\n"


def redirects_conf() -> str:
    """The ingress's http-level map of where fossil redirects to: a plugin's long address made its route, anything
    else as fossil gave it."""
    rules = [
        '"~^(?<site>https?://[^/]+)?/ext/tkt/plugin/%s(?<rest>[/?].*)?$" "$site%s$rest";' % (name, at)
        for name, at in routes().items()
    ]
    return "map $upstream_http_location $tkt_location {\ndefault $upstream_http_location;\n%s\n}\n" % "\n".join(rules)


def head_conf() -> str:
    """The ingress's http-level map of the script links_conf adds before a </head>: only an html answer gets it."""
    tag = '<script src="%s%s"></script>' % (MACHINE, PROXY_JS)
    return "map $sent_http_content_type $tkt_head {\ndefault \"\";\n\"~^text/html\" '%s';\n}\n" % tag


def links_conf() -> str:
    """The ingress's filter of the fossil html and json it passes through: its one added script, each link to a
    plugin's long address, a ticket or a wiki page made its short route, and its redirects by redirects_conf."""
    rules = ["sub_filter_once off;", "sub_filter_types application/json;"]
    rules += ["scgi_hide_header Location;", "add_header Location $tkt_location always;"]
    rules += ["sub_filter '</head>' '${tkt_head}</head>';"]
    found = dict(subroutes(), **{name: at for name, at in routes().items() if "/" not in name})
    # a route other than its name needs its own patterns, ahead of the one prefix every other route shares, since nginx takes at most 255 and the first declared wins where two match
    odd = {name: at for name, at in found.items() if at != "/" + name}
    # fossil quotes an href either way, and nginx's own string takes the other quote
    for q, s in (('"', "'"), ("'", '"')):
        pairs = [("/ext/tkt/plugin/" + name + end, at + end) for name, at in odd.items() for end in q + "/?#"]
        if "ticket" in found:
            pairs.append(("/tktview/", found["ticket"] + "/"))
        if "wiki" in found:
            pairs.append(("/wiki?name=", found["wiki"] + "?id="))
        pairs.append(("/ext/tkt/plugin/", "/"))
        rules += ["sub_filter %shref=%s%s%s %shref=%s%s%s;" % (s, q, old, s, s, q, new, s) for old, new in pairs]
        # a json answer's links are the values of these keys
        if q == '"':
            rules += [
                'sub_filter \'"%s": "%s\' \'"%s": "%s\';' % (k, old, k, new) for k in JSON_LINKS for old, new in pairs
            ]
    return "\n".join(rules) + "\n"


def short(href: str) -> str:
    """A site address by the short routes, as the ingress rewrites the links it passes through."""
    import re
    from urllib.parse import quote, unquote

    found = routes()
    # a page's id that starts with a subroute's name and has no meta is that subroute's path
    for name, at in found.items():
        plugin, _, sub = name.partition("/")
        asked = (
            re.match(
                r"(?:/ext/tkt/plugin/%s|%s)/\?id=([^&#]*)(.*)$"
                % (re.escape(plugin), re.escape(found.get(plugin, "/" + plugin))),
                href,
            )
            if sub
            else None
        )
        if asked and unquote(asked.group(1)).startswith(sub + "::"):
            more = asked.group(2)
            return "%s/%s%s" % (
                at,
                quote(unquote(asked.group(1))[len(sub) + 2 :], safe="/"),
                "?" + more[1:] if more.startswith("&") else more,
            )
    for name, at in found.items():
        long = "/ext/tkt/plugin/" + name
        if href == long or href[len(long) : len(long) + 1] in ("/", "?", "#") and href.startswith(long):
            return at + href[len(long) :]
    if "ticket" in found and href.startswith("/tktview/"):
        return found["ticket"] + "/" + href[len("/tktview/") :]
    if "wiki" in found and href.startswith("/wiki?name="):
        return found["wiki"] + "?id=" + href[len("/wiki?name=") :]
    return href


def urn_page(text: str) -> str:
    """The address, by the short routes, of what a urn names: its view's, its kind's list for a bare kind or its root
    id, a plugin's page by its path and params, the tracker's home for urn:tkt: alone; empty for text that is no urn,
    or one whose kind routes nowhere."""
    import re
    from urllib.parse import quote, urlencode

    from libtkt.urn import Urn

    if re.fullmatch(r"urn:tkt:/?", text):
        return "/"
    bare = re.fullmatch(r"urn:tkt:([a-z][a-z0-9-]*):?", text)
    if bare:
        return short(getattr(Urn(bare.group(1), "x").held, "list_route", "") or "")
    try:
        found = Urn.parse(text)
    except ValueError:
        return ""
    if found.root and not found.view:
        return "/"
    if found.kind == "plugin":
        query = urlencode(found.params)
        return short("/ext/tkt/plugin/%s%s" % (quote(found.id, safe="/"), "?" + query if query else ""))
    if found.id in ("/", "/*"):
        return short(getattr(found.held, "list_route", "") or "")
    return short(found.typed.href)


def found_page(text: str, raw: str = None) -> str:
    """The address, by the short routes, of what a bare name names, tried in order: a urn in any of its forms, read
    from raw, the address's own still percent-encoded text, when it is given; a ticket by its id, a wiki page, a
    report, then a file git tracks; empty for none."""
    from urllib.parse import quote

    from libtkt.urn import Src, Ticket

    def by(name, id):
        return "%s/%s" % (route(name), quote(id, safe="/"))

    at = urn_page(text if raw is None else raw)
    if at:
        return at

    if 4 <= len(text) <= 40 and all(c in "0123456789abcdef" for c in text.lower()) and Ticket("ticket", text).exists():
        return by("ticket", text.lower())
    wiki, report = libtkt.library("wiki"), libtkt.library("report")
    if wiki and wiki.Page("wiki", text).exists():
        return by("wiki", text)
    if report and report.Report("report", text).exists():
        return by("report", report.Report("report", text).canonical.id)
    try:
        if Src.of("git", "", text).exists():
            return "%s/?id=%s" % (route("src"), quote("git::" + text, safe="/:"))
    except ValueError:
        pass
    return ""


@functools.lru_cache(maxsize=None)
def state():
    """The registry written into the hub's folder for hub.js, once a process; the mounts and hub.js's folder."""
    sockets, mounts, hub_dir = registry()
    if not hub_dir:
        libtkt.die("the hub plugin has no websocket.js, so hub.js has no folder to run from")
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, "sockets.json"), "w") as f:
        json.dump(sockets, f, indent=2)
    with open(os.path.join(STATE_DIR, "routes.conf"), "w") as f:
        f.write(routes_conf())
    with open(os.path.join(STATE_DIR, "links.conf"), "w") as f:
        f.write(links_conf())
    imports = njs_modules() + redirects_conf() + head_conf()
    with open(os.path.join(STATE_DIR, "imports.conf"), "w") as f:
        f.write(imports)
    # the ingress's own files, its proxy script and its wait page, copied out since the plugin may be inside the binary
    for name in (PROXY_JS, WAIT_HTML):
        with (
            open(os.path.join(os.path.dirname(__file__), "ingress", name)) as src,
            open(os.path.join(STATE_DIR, name), "w") as f,
        ):
            if name == PROXY_JS:
                f.write("window.TKT_ROUTES = %s;\n" % json.dumps(routes()))
            f.write(src.read())
    return mounts, hub_dir


class Hub(Plugin):
    """The hub as its siblings ask it: the tracker's front door, which every plugin's route on the hub is behind."""

    @property
    def port(self) -> int:
        return int(libtkt.config("services.tkt.port"))

    def url(self, path: str = "") -> str:
        return "http://127.0.0.1:%d%s" % (self.port, path)


plugin = Hub(__file__)
plugin.compose.overlays.append(
    lambda stack: {"services": {"hub": {"volumes": state()[0]}, "ingress": {"volumes": ["%s:/opt/hub:ro" % STATE_DIR]}}}
)
plugin.compose.env = lambda stack: {"HUB_STATE": STATE_DIR, "HUB_DIR": state()[1]}

from . import rpc, urn  # noqa: E402,F401
