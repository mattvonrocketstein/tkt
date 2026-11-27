"""harness's page, a placeholder: the agents and classifiers the config names, with a link to edit them in plugman."""

import os
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response

from libtkt import config
from libtkt.ui import card

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""
HOME = BASE.removesuffix("/ext/tkt/plugin/" + (os.environ.get("TKT_PLUGIN_NAME") or "harness"))


def names(kind):
    """The names under plugins.harness.<kind>, each with the command or backend it runs."""
    try:
        found = config("plugins.harness." + kind) or {}
    except RuntimeError:
        found = {}
    found = found if isinstance(found, dict) else {}
    rows = "".join(
        "<tr><td><code>%s</code></td><td><code>%s</code></td></tr>"
        % (esc(n), esc(v if isinstance(v, str) else ", ".join("%s=%s" % kv for kv in v.items())))
        for n, v in found.items()
    )
    return (
        '<table class="report tkt-wgt-table tkt-nofacets">%s</table>' % rows
        if rows
        else '<p class="tkt-card-meta">None configured.</p>'
    )


@app.get("/")
def index(request):
    edit = '<a href="%s/ext/tkt/plugin/plugman/harness">edit in Plugins</a>' % esc(HOME)
    body = card("Agents", names("agents"), meta=edit) + card("Classifiers", names("classifiers"), meta=edit)
    note = '<p class="tkt-card-meta">A placeholder page: the harness\'s own views are still to come.</p>\n'
    html = "<div class='fossil-doc' data-title='Harness'>\n%s%s</div>\n" % (note, body)
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


@app.get("/roles")
def roles(request):
    """The role prompts in tkt.mcp.selector as the page's whole view; picking one opens its prompt channel in irc's page."""
    mcp = HOME + "/ext/tkt/plugin/mcp"
    body = card(
        "Roles",
        "",
        kind="tkt-harness-roles",
        attrs={"data-irc": HOME + "/ext/tkt/plugin/session"},
        spa={"auto": True, "footer": False},
    )
    html = (
        "<div class='fossil-doc' data-title='Roles'>\n%s"
        '<script src="%s/ui.js"></script>\n<script src="%s/mcp-browser.js"></script>\n'
        '<script src="%s/roles.js"></script>\n</div>\n' % (body, esc(mcp), esc(mcp), esc(BASE))
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


def serve(app):
    """Run the app for the one request fossil handed tkt, mounted at this plugin's address."""
    env = os.environ
    root = Microdot()
    root.mount(app, url_prefix=env.get("SCRIPT_NAME") or "")
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


serve(app)
