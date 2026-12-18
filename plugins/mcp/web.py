"""mcp's page: a console whose channel list is the gateway's prompts, resources and tools, over the hub's mcp socket."""

import json
import os

from microdot.wsgi import Microdot, Response

from libtkt import tkt
from libtkt.ircd import util as ircd
from libtkt.mcp.client import Client
from libtkt.ui import card
from libtkt.views import BaseView, answers_json, serve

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


def nav_of(request):
    """The branch the page opens: the path's first part, as /prompts, else ?nav=."""
    return (getattr(request, "url_args", None) or {}).get("nav") or request.args.get("nav") or ""


class Console(BaseView):
    """The console; the browser marks the picked item's urn itself."""

    at, title, tabs, styles, scripts, marked = (
        "urn:tkt:plugin:mcp",
        "MCP",
        TABS,
        ("mcp.css",),
        ("ui.js", "mcp-browser.js"),
        False,
    )

    def page_html(self, request):
        return console(nav_of(request))


class Selector(Console):
    """tkt.mcp.selector in a card, each pick shown below it."""

    at, title = "urn:tkt:plugin:mcp/selector", "MCP selector"

    def page_html(self, request):
        picked = '<pre class="tkt-mcp-picked">Pick an item: Right or Enter on a leaf.</pre>'
        return card("MCP selector", picked, kind="tkt-mcp-selector", tabs=TABS, active=request.args.get("nav") or "")


Console.route(app)
Selector.route(app, "/selector")


@app.get("/ready")
@answers_json
def ready(request):
    """Whether the gateway answers an MCP initialize through the hub and every server starts and answers one too, as
    ready, with the gateway's server info and each server's check, as tkt mcp check gives it. Not ready is an answer,
    not an error, since the menu's lamp asks on every page."""
    try:
        info = Client(timeout=3).initialized["serverInfo"]
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        return Response('{"ready":false}', 200, {"Content-Type": "application/json", "Cache-Control": "no-store"})
    try:
        servers = json.loads(tkt("mcp", "check", "--format", "json") or "[]")
    except (RuntimeError, ValueError) as e:
        servers = [{"name": "", "ok": False, "why": str(e)}]
    failing = [s for s in servers if not s.get("ok")]
    out = json.dumps({"ready": not failing, "server": info, "servers": servers})
    return Response(out, 200, {"Content-Type": "application/json", "Cache-Control": "no-store"})


@app.get("/<re:[a-z][a-z-]*:nav>")
def nav(request, nav):
    """A notebook branch as a path, such as /prompts: the page with that branch open."""
    return Console().respond(request)


@app.get("/<re:[a-z][a-z-]*:nav>/<path:item>")
def nav_item(request, nav, item):
    """An item as a path, such as /roles/roles/planner/researcher: the page with its branch open and the item run."""
    return Console().respond(request)


serve(app)
