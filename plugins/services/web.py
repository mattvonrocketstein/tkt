"""services' pages: every service the config names and whether it is up, kept current by services.js polling the state
route, with routes to start, stop, enable and disable one. What tkt knows of each service comes from this plugin's own
command, and every change goes through it too."""

import json
import os
import re
import subprocess
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response, redirect

from libtkt import ui
from libtkt.ircd import util as ircd

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""
NAME = os.environ.get("TKT_PLUGIN_NAME") or "services"
ACTS = {
    "start": ("Start the service", "player-play"),
    "stop": ("Stop the service", "player-stop"),
    "restart": ("Restart the service", "refresh"),
}

DASH = '<span class="tkt-card-meta">&mdash;</span>'


class TktFailed(Exception):
    pass


def tkt(*args):
    """What the tkt that ran this page prints for these arguments; a failure carries what it said."""
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    try:
        done = subprocess.run(
            [os.environ.get("TKT_SELF") or "tkt", *args],
            env=env,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        raise TktFailed("tkt %s did not answer within 90s" % " ".join(args))
    if done.returncode:
        raise TktFailed(done.stderr.strip().removeprefix("tkt: ") or "tkt %s failed" % " ".join(args))
    return done.stdout


def tkt_json(*args):
    return json.loads(tkt(*args) or "null")


def listing(probe=True):
    """The plugin's one answer: services with their state, the services config, and the plugins."""
    return tkt_json(NAME, "state", *([] if probe else ["--no-probe"])) or {}


def services():
    return listing().get("services") or []


def card(kind, label, body, **opts):
    """A card as tkt's own pages draw one, with its fold and copy controls."""
    return ui.card(label, body, kind=kind, controls=True, **opts)


def skinned(title, body, status=200):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    return Response(
        "<div class='fossil-doc' data-title='%s'>\n<div class='submenu tkt-submenu-group'></div>\n%s</div>\n"
        % (esc(title), body),
        status,
        {"Content-Type": "text/html; charset=utf-8"},
    )


def command(cfg):
    cmd = cfg.get("cmd")
    if cmd is None:
        return ""
    return " ".join(str(c) for c in cmd) if isinstance(cmd, list) else str(cmd)


def switchable(s):
    """Whether a service has the enabled switch: managed ones other than tkt's own."""
    return s["name"] != "tkt" and s["type"] == "managed"


def action(s):
    """What a service's button does, as the plugin's own list says."""
    return s.get("act") or ""


def post_button(route, name, cls, title, inner, data_on=None):
    """A button in a form of its own, so it works without script; services.js swaps it for a script control."""
    on = "" if data_on is None else ' data-on="%s"' % data_on
    return (
        '<form method="post" action="%s/%s" class="tkt-svc-form"><input type="hidden" name="name" value="%s">'
        '<button type="submit"%s%s title="%s" aria-label="%s %s">%s</button></form>'
        % (esc(BASE), route, esc(name), ' class="%s"' % cls if cls else "", on, title, title, esc(name), inner)
    )


def act_button(name, act):
    label, icon = ACTS[act]
    inner = (
        '<span class="tkt-svc-icon" aria-hidden="true" style="--tkt-icon: url(&quot;%s/icons/%s.svg&quot;)"></span>'
        % (esc(BASE.replace("/ext/tkt/plugin/", "/uv/plugin/")), icon)
    )
    return post_button(act, name, "tkt-ui-iconbtn", label, inner)


def controls(name, act):
    """A chip of the service's controls: start or stop, then its log's copy and tail, which services.js draws on its first poll."""
    buttons = (
        act_button(name, act) + act_button(name, "restart") if act == "stop" else act_button(name, act) if act else ""
    )
    return '<span class="tkt-wgt tkt-svc-ctrl">%s<span class="tkt-svc-log" data-v=""></span></span>' % live(
        "act", act, buttons, "span"
    )


def live(cls, key, html, tag="td"):
    """A cell the script keeps current; it carries the value it shows, so the first poll leaves it be."""
    return '<%s class="tkt-svc-%s" data-v="%s">%s</%s>' % (tag, cls, esc(key), html, tag)


def service_widget(s, cfg, irc="", pm=""):
    """The service as ui's tkt-service chip, which ui.js draws from these attributes; the switch is left to services.js."""
    name, p = s["name"], s.get("plugin")
    attrs = {"name": name, "state": s.get("state") or "unknown", "type": s.get("type") or ""}
    if name != "tkt":
        attrs["enabled"] = "on" if s.get("enabled", True) is not False else "off"
        attrs["plugin"] = p or ""
        if p == name:
            attrs["plugin-own"] = ""
        if p and pm:
            attrs["plugin-href"] = "%s/%s" % (pm, p)
    if switchable(s):
        attrs["switch"] = ""
    if irc and cfg.get("kind") == "inference":
        nick = ircd.nick()
        attrs.update({"chat": "#" + name, "irc": irc, "nick": nick})
    return '<span class="tkt-service"%s>%s</span>' % (
        "".join(' data-%s="%s"' % (k, esc(v)) for k, v in attrs.items()),
        esc(name),
    )


def plugin_base(name, plugins):
    """Where another plugin's pages are, beside this plugin's, or nothing when it is off."""
    on = any(p.get("name") == name and p.get("enabled") for p in plugins)
    return BASE.rsplit("/", 1)[0] + "/" + name if on else ""


def inline_md(text):
    """A description's inline markdown as html: links to http(s) addresses, code, bold and italics, all else escaped."""
    out = esc(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s\"]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    return re.sub(r"(?<![*\w])\*([^*]+)\*(?!\w)", r"<i>\1</i>", out)


def service_row(s, cfg, pm="", irc=""):
    name = s["name"]
    label = "tkt" if name == "tkt" else str(cfg.get("label") or name)
    about = (
        "This tracker's own server: [Fossil](https://fossil-scm.org) serving its tickets, wiki and plugin pages."
        if name == "tkt"
        else str(cfg.get("description") or "")
    )
    cmd = "fossil server" if name == "tkt" else command(cfg)
    pid, port, act = s.get("pid") or "", s.get("port") or "", action(s)
    cells = [
        "<td>%s</td>" % service_widget(s, cfg, irc, pm),
        live("pid", pid, esc(pid) or DASH),
        live("port", port, esc(port) or DASH),
        "<td>%s</td>" % ("<code>%s</code>" % esc(cmd) if cmd else DASH),
        "<td>%s</td>" % controls(name, act),
    ]
    note = "<b>%s</b>%s" % (esc(label), ' <span class="tkt-card-meta">%s</span>' % inline_md(about) if about else "")
    # the label and description get a full-width row of their own above the service's row
    kind = esc(s["type"])
    return (
        '<tr class="tkt-svc-note tkt-nav-skip" id="svc-%s" data-type="%s"><td colspan="%d">%s</td></tr>\n<tr data-name="%s" data-type="%s">%s</tr>\n'
        % (esc(name), kind, len(cells), note, esc(name), kind, "".join(cells))
    )


def type_tabs(found):
    """A tab for every service and one per type, each counting its services; services.js filters the rows."""
    kinds = []
    for s in found:
        if s["type"] not in kinds:
            kinds.append(s["type"])
    return [("all", "All", len(found))] + [
        ("type=" + k, k.capitalize(), sum(1 for s in found if s["type"] == k)) for k in kinds
    ]


@app.get("/")
def route_page(request):
    # the rows are drawn unprobed, and the script's first poll fills in each state
    got = listing(probe=False)
    found, cfgs, plugins = got.get("services") or [], got.get("config") or {}, got.get("plugins") or []
    pm, irc = plugin_base("plugman", plugins), plugin_base("irc", plugins)
    rows = "".join(service_row(s, cfgs.get(s["name"], {}), pm, irc) for s in found)
    table = (
        '<table class="report tkt-wgt-table tkt-nofacets" id="tkt-services" data-base="%s"><thead><tr><th>Service</th><th>Pid</th>'
        "<th>Port</th><th>Command</th><th>Controls</th></tr></thead><tbody>\n%s</tbody></table>\n" % (esc(BASE), rows)
    )
    body = (
        '<link rel="stylesheet" href="%s/services.css">\n' % esc(BASE)
        + card("tkt-card-report", "Services: ", table, tabs=type_tabs(found))
        + '<script defer src="%s/services.js"></script>\n' % esc(BASE)
    )
    return skinned("Services", body)


@app.get("/state")
def route_state(request):
    found = [
        {k: s.get(k) for k in ("name", "type", "state", "enabled", "pid", "port", "act", "log")} for s in services()
    ]
    return Response(
        json.dumps({"services": found}), 200, {"Content-Type": "application/json", "Cache-Control": "no-store"}
    )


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


def change(request, what, check, verb, done_key, eligible=switchable):
    """A change to one service from a form: same site and admin only, then through the plugin's own command."""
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
        return reply(json_reply, 403, "%s takes admin" % what)
    name = form.get("name") or ""
    s = next((s for s in services() if s["name"] == name and eligible(s)), None)
    if not s:
        return reply(json_reply, 404, "no service named %s that can be changed so" % name)
    refusal = check(s)
    if refusal:
        return reply(json_reply, 409, refusal)
    try:
        for v in verb if isinstance(verb, list) else [verb]:
            tkt(NAME, v, name)
    except TktFailed as e:
        return reply(json_reply, 500, str(e))
    return reply(json_reply, 200, done={done_key: name})


def route_act(request, act):
    """Start a stopped service or stop a running one; a failed start says why, with the end of its log."""

    def check(s):
        if action(s) != act:
            return "the %s service cannot %s now" % (s["name"], act)

    return change(request, "a %s" % act, check, act, act, eligible=lambda s: s["name"] != "tkt")


def route_switch(request, on):
    """Turn a service on or off in the project's config."""
    verb = "enable" if on else "disable"
    return change(request, "turning a service %s" % ("on" if on else "off"), lambda s: None, verb, verb + "d")


@app.post("/enable")
def route_enable(request):
    return route_switch(request, True)


@app.post("/disable")
def route_disable(request):
    return route_switch(request, False)


@app.post("/start")
def route_start(request):
    return route_act(request, "start")


@app.post("/stop")
def route_stop(request):
    return route_act(request, "stop")


@app.post("/restart")
def route_restart(request):
    """Stop a running service and start it again; only one the page could stop."""

    def check(s):
        if action(s) != "stop":
            return "the %s service cannot restart now" % s["name"]

    return change(request, "a restart", check, ["stop", "start"], "restart", eligible=lambda s: s["name"] != "tkt")


@app.errorhandler(TktFailed)
def tkt_failed(request, e):
    return skinned("500", "<p>%s</p>\n" % esc(str(e)), 500)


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
