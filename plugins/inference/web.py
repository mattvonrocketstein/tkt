"""inference's page: one models card with a tab per inference server, as a Microdot app run once for each request. The
page itself asks no server anything; inference.js fetches a tab's models the first time it is shown. The listing is util's."""

import json
import os
import re
import sys
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from libtkt import config, ui  # noqa: E402
from libtkt.ircd import util as ircd  # noqa: E402
from util import base_url, servers, survey, tkt_json  # noqa: E402

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""


def skinned(title, body, status=200):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    return Response(
        "<div class='fossil-doc' data-title='%s'>\n<div class='submenu tkt-submenu-group'></div>\n%s</div>\n"
        % (esc(title), body),
        status,
        {"Content-Type": "text/html; charset=utf-8"},
    )


def inline_md(text):
    """A description's inline markdown as html: links to http(s) addresses, code, bold and italics, all else escaped."""
    out = esc(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s\"]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    return re.sub(r"(?<![*\w])\*([^*]+)\*(?!\w)", r"<i>\1</i>", out)


def plugin_base(name):
    """Where another plugin's page is, beside this plugin's, or nothing when it is off."""
    try:
        on = any(p.get("name") == name and p.get("enabled") for p in tkt_json("plugins", "list", "-f", "json") or [])
    except RuntimeError:
        on = False
    return BASE.rsplit("/", 1)[0] + "/" + name if on else ""


def listed():
    """What the services plugin knows of each service, its state and plugin among it, or nothing while it is off."""
    try:
        return {s["name"]: s for s in tkt_json("services", "list", "--json") or []}
    except RuntimeError:
        return {}


def service(name, cfg, svc="", irc="", known=None, pm=""):
    """The service as ui's tkt-service chip, which ui.js draws from these attributes; its name links to the services page."""
    s = (known or {}).get(name) or {}
    p = s.get("plugin")
    attrs = {"name": name, "enabled": "on" if cfg.get("enabled") is not False else "off"}
    if svc:
        attrs["href"] = "%s#svc-%s" % (svc, name)
    if s.get("state"):
        attrs["state"] = s["state"]
    if s:
        attrs["plugin"] = p or ""
        if p == name:
            attrs["plugin-own"] = ""
        if p and pm:
            attrs["plugin-href"] = "%s/%s" % (pm, p)
    if irc:
        nick = ircd.nick()
        attrs.update({"chat": "#" + name, "irc": irc, "nick": nick})
    return '<span class="tkt-service"%s>%s</span>' % (
        "".join(' data-%s="%s"' % (k, esc(v)) for k, v in attrs.items()),
        esc(name),
    )


def details(name, cfg, svc="", irc="", known=None, pm=""):
    """A server's metadata as label and value pairs, above its models; its name links to its row on the services page."""
    rows = [
        ("Service", service(name, cfg, svc, irc, known, pm)),
        ("API", "<code>%s</code>" % esc(base_url(cfg))),
        ("Health", "<code>%s</code>" % esc(str(cfg["health"])) if cfg.get("health") else ""),
    ]
    about = inline_md(str(cfg.get("description") or ""))
    return ('<p class="tkt-inf-about">%s</p>' % about if about else "") + '<dl class="tkt-inf-meta">%s</dl>' % "".join(
        "<dt>%s</dt><dd>%s</dd>" % (k, v) for k, v in rows if v
    )


def model_nicks(name, agents):
    """Each of a server's models that an agent serves, mapped to that agent's nick, the one its bot answers on."""
    return {
        a["model"]: n
        for n, a in agents.items()
        if isinstance(a, dict) and a.get("backend") == name and a.get("model") and n != "bot"
    }


def panel(name, cfg, first, svc="", irc="", agents=None, known=None, pm=""):
    nicks = json.dumps(model_nicks(name, agents or {})) if irc else "{}"
    return (
        '<div class="tkt-tab-panel" data-tab="%s" data-models="%s" data-nicks="%s"%s>%s'
        '<div class="tkt-inf-models"><p class="tkt-card-meta">Loading models&hellip;</p></div></div>'
        % (esc(name), esc(name), esc(nicks), "" if first else " hidden", details(name, cfg, svc, irc, known, pm))
    )


@app.get("/")
def route_page(request):
    found = list(servers(every=True).items())
    if not found:
        return skinned("Inference", '<p class="tkt-card-meta">No service in the config has kind inference.</p>')
    tabs = [(n, str(c.get("label") or n)) for n, c in found]
    svc, irc = plugin_base("services"), plugin_base("session")
    try:
        agents = (config("plugins.harness.agents") or {}) if irc else {}
    except RuntimeError:
        agents = {}
    agents = agents if isinstance(agents, dict) else {}
    known, pm = listed() if svc else {}, plugin_base("plugman")
    panels = "".join(panel(n, c, i == 0, svc, irc, agents, known, pm) for i, (n, c) in enumerate(found))
    body = ui.card(
        "Inference Servers: ",
        panels,
        kind="tkt-card-report",
        tabs=tabs,
        attrs={"id": "tkt-inference", "data-base": BASE},
    ) + '<link rel="stylesheet" href="%s/inference.css">\n<script defer src="%s/inference.js"></script>\n' % (
        esc(BASE),
        esc(BASE),
    )
    return skinned("Inference", body)


@app.get("/models")
def route_models(request):
    """Every server's models as json, or one server's with server; fossil keeps name for itself."""
    only = request.args.get("server") or None
    return Response(
        json.dumps({"servers": survey(every=True, only=only)}),
        200,
        {"Content-Type": "application/json", "Cache-Control": "no-store"},
    )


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
