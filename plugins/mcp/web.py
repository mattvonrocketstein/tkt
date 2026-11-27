"""mcp's page: a console whose channel list is the gateway's prompts, resources and tools, over the hub's mcp socket."""

import os
from html import escape as esc
from wsgiref.handlers import CGIHandler

from microdot.wsgi import Microdot, Response, redirect

from libtkt.ircd import util as ircd
from libtkt.ui import card

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""


TABS = [("prompts", "Prompts"), ("roles", "Roles"), ("tools", "Tools"), ("resources", "Resources")]


def console(nav):
    """The card mcp-browser.js puts tkt.mcp.browser in, with the user's nick for it; its tabs open notebook branches,
    the one named by nav active."""
    nick = ircd.nick(suffix=False)
    return card(
        "MCP",
        "",
        kind="tkt-card-frame tkt-mcp-browser",
        tabs=TABS,
        active=nav,
        attrs={"data-nick": nick},
        spa={"footer": False},
        meta='<span class="tkt-mcp-state" hidden></span> <span class="tkt-mcp-keys">In the channel list, Up and Down move, '
        "Right opens a branch or runs the item, Left goes back.</span>",
    )


@app.get("/")
def index(request):
    body = console(request.args.get("nav") or "")
    scripts = [BASE + "/ui.js", BASE + "/mcp-browser.js"]
    html = "<div class='fossil-doc' data-title='MCP'>\n<link rel=\"stylesheet\" href=\"%s/mcp.css\">\n%s%s</div>\n" % (
        esc(BASE),
        body,
        "".join('<script src="%s"></script>\n' % esc(s) for s in scripts),
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


@app.get("/selector")
def selector(request):
    """tkt.mcp.selector in a card, each pick shown below it."""
    body = card(
        "MCP selector",
        '<pre class="tkt-mcp-picked">Pick an item: Right or Enter on a leaf.</pre>',
        kind="tkt-mcp-selector",
        tabs=TABS,
        active=request.args.get("nav") or "",
    )
    scripts = [BASE + "/ui.js", BASE + "/mcp-browser.js"]
    html = (
        "<div class='fossil-doc' data-title='MCP selector'>\n<link rel=\"stylesheet\" href=\"%s/mcp.css\">\n%s%s</div>\n"
        % (esc(BASE), body, "".join('<script src="%s"></script>\n' % esc(s) for s in scripts))
    )
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


@app.get("/<re:[a-z][a-z-]*:nav>")
def nav(request, nav):
    """A notebook branch as a path, such as /prompts: the page with that branch open."""
    return redirect("%s?nav=%s" % (BASE, nav))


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
