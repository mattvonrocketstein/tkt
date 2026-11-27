"""cpydemo's pages: a small Microdot app, run once for each request behind fossil's web server. Its command is main.py."""

import json
import os
import sys
from html import escape as esc
from urllib.parse import quote, urlsplit
from wsgiref.handlers import CGIHandler

# Microdot comes with the python the tkt binary carries; a host's own python3 has it only if someone installed it there
from microdot.wsgi import Microdot, Response, redirect

from libtkt import ui
from cpydemo import NAME, TOLD, by_severity, interpreter, open_tickets, plugin_actions

TABLER_ICONS = "https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline"
app = Microdot()
# where tkt serves this plugin's files, and where it serves the app's own paths
FILES = BASE = os.environ.get("SCRIPT_NAME") or ""
HOME = FILES.removesuffix("/ext/tkt/plugin/" + NAME)


def card(label, body):
    return ui.card(esc(label), body)


def skinned(title, body, status=200):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    html = "<div class='fossil-doc' data-title='%s'>\n<link rel=\"stylesheet\" href=\"%s/cpydemo.css\">\n%s</div>\n" % (
        esc(title),
        esc(FILES),
        body,
    )
    return Response(html, status, {"Content-Type": "text/html; charset=utf-8"})


def action_buttons():
    """A button per action: a script one runs in the browser, any other posts to the actions plugin, which starts its job."""
    forms = ""
    for a in plugin_actions():
        label = esc(str(a.get("label") or a["name"]))
        icon = (
            '<img class="tkt-action-icon" src="%s/%s.svg" alt="" width="16" height="16">'
            % (TABLER_ICONS, esc(str(a["icon"])))
            if a.get("icon")
            else ""
        )
        if "command" not in a and isinstance(a.get("script"), str):
            opening = '<form class="tkt-action-script" data-script="%s">' % esc(a["script"])
        else:
            opening = '<form method="post" action="%s/ext/tkt/plugin/actions/run/%s">' % (esc(HOME), esc(a["name"]))
        forms += '%s<button title="%s">%s%s</button></form>\n' % (opening, label, icon, label)
    return '<div class="tkt-ui-actions">\n%s</div>' % forms if forms else "<p>No actions; is the actions plugin on?</p>"


def ticket_list(tickets):
    """Plain links, which cpydemo.js swaps for ui's ticket chips, built from the same json."""
    rows = "".join(
        '<li><a href="%s/tktview/%s"><code>%s</code></a> %s <span class="tkt-card-meta">%s</span></li>\n'
        % (esc(HOME), esc(t["id"]), esc(t["id"]), esc(t["title"]), esc(t["severity"]))
        for t in tickets
    )
    if not rows:
        return "<p>No open tickets.</p>"
    return '<script defer src="%s/cpydemo.js"></script>\n<ul class="tkt-cpydemo-list" data-tickets="%s">%s</ul>' % (
        esc(FILES),
        esc(json.dumps(tickets)),
        rows,
    )


@app.get("/")
def index(request):
    tickets = open_tickets()
    rows = by_severity(tickets)
    top = max([n for _, n in rows] or [1])
    bars = "".join(
        '<a class="tkt-cpydemo-row" href="%s/severity/%s"><span>%s</span><span class="tkt-cpydemo-bar" style="width: %d%%"></span><span>%d</span></a>\n'
        % (esc(BASE), esc(s), esc(s), max(2, n * 100 // top), n)
        for s, n in rows
    )
    who = request.args.get("who")
    hello = "Hello, %s. " % esc(who) if who else ""
    form = (
        '<form method="post" action="%s/name"><input name="who" placeholder="your name" value="%s"> <button>Greet me</button></form>'
        % (esc(BASE), esc(who or ""))
    )
    told = "".join("<tr><td><code>%s</code></td><td>%s</td></tr>\n" % (n, esc(os.environ.get(n) or "-")) for n in TOLD)
    body = (
        '<p class="tkt-card-meta">%sThis page is a Microdot app on %s, started for this one request. <a href="%s/tickets.json">The same tickets as json</a>.</p>\n'
        % (hello, esc(interpreter()), esc(BASE))
    )
    body += card("Open tickets by severity", '<div class="tkt-cpydemo">%s</div>' % (bars or "<p>No open tickets.</p>"))
    body += card("Newest open tickets", ticket_list(tickets[:8]))
    body += card("A form and a redirect", form)
    body += card(
        "Actions",
        action_buttons()
        + '<p class="tkt-card-meta">Calls through jsonrpc and a job run by the actions plugin, all declared in this plugin\'s tkt.json. The ui plugin\'s own components are on <a href="%s/ext/tkt/plugin/ui">its page</a>.</p>'
        % esc(HOME),
    )
    body += card("What tkt told this plugin", '<table class="tkt-cpydemo-told">%s</table>' % told)
    return skinned("CPython", body)


@app.get("/severity/<name>")
def severity(request, name):
    tickets = [t for t in open_tickets() if t["severity"] == name]
    back = '<p><a href="%s">All severities</a></p>\n' % esc(BASE)
    return skinned(
        "CPython: %s" % name, back + card("%s tickets" % name, ticket_list(tickets)), 200 if tickets else 404
    )


@app.get("/tickets.json")
def tickets_json(request):
    return open_tickets()


@app.post("/name")
def remember(request):
    # as tkt's own pages do, a write is refused unless it comes from a page on this server
    if urlsplit(request.headers.get("Referer") or "").netloc != (request.headers.get("Host") or "?"):
        return "refused a request from another site", 403
    # the name rides in the address, since fossil drops a cookie the app sets; fossil keeps the parameter called name for itself
    return redirect(BASE + "?who=" + quote((request.form.get("who") or "").strip()[:40]))


def serve(app):
    """Run a Microdot app for the one request fossil handed tkt: mounted at this plugin's address, since Microdot matches whole paths."""
    env = os.environ
    root = Microdot()
    root.mount(app, url_prefix=env.get("SCRIPT_NAME") or "")
    # the page's bare address carries no path of its own, and fossil leaves out two things the adapter reads
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


serve(app)
