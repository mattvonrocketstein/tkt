"""The pipeliner concern's page, urn:tkt:plugin:ui/pipeliner: a demo of tkt.ui.pipeliner, a toolbox of urns dragged
into an editor and wired into a graph."""

import os
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt import ui
from libtkt.views import serve

app = Microdot()
FILES = os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/ui/pipeliner"


@app.get("/")
def index(request):
    mcp = FILES.removesuffix("/ui/pipeliner") + "/mcp"
    body = (
        '<script defer src="%s/ui.js"></script>\n<script defer src="%s/mcp-browser.js"></script>\n'
        '<script defer src="%s/pipeliner.js"></script>\n<script defer src="%s/demo.js"></script>\n'
        % (esc(mcp), esc(mcp), esc(FILES), esc(FILES))
    )
    body += '<p class="tkt-card-meta">Pick on the left to add a node, and drag nodes where you want them. Pull a port onto another node '
    body += "to connect them; pull a wire's end off its node to move it to another, or let it go to cut it. "
    body += "Drop a node on <i>remove</i> to delete it. The json switch shows the graph as json.</p>\n"
    for key, label, note in (
        ("tree", "URN tree", "<code>tree</code>: the urn tree, opened at a parent urn"),
        ("items", "Items", "<code>items</code>: a flat list of urns and subgraphs"),
        (
            "prompts",
            "Prompts",
            "<code>toolbox</code>: <code>tkt.mcp.selector</code> on the gateway's prompts and roles",
        ),
    ):
        body += ui.card(label, '<div class="tkt-pipeliner-demo" data-demo="%s"></div>' % key, note=note)
    html = "<div class='fossil-doc' data-title='UI Pipeliner'>\n%s</div>\n" % body
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


serve(app)
