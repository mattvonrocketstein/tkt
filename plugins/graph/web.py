"""graph's page: the graph json at the address after its own, with that address's query, drawn by its script with a
reader beside it; it knows nothing of who made the json."""

import json
from html import escape as esc

from microdot.wsgi import Microdot

from libtkt import config
from libtkt.views import BaseView, answers_json, serve

app = Microdot()


class GraphView(BaseView):
    """One graph: its source is a site address, as /graph/some/graph.json?k=v draws /some/graph.json?k=v."""

    at = "urn:tkt:plugin:graph"
    marked = False

    def __init__(self, source: str = ""):
        self.source = source

    def page_title(self, request) -> str:
        return "Graph"

    def page_html(self, request):
        if not self.source:
            return "<p>Give a graph json's address after this page's, as <code>/graph/&lt;address&gt;</code>.</p>"
        query = "&".join(p for p in (request.query_string or "").split("&") if p and not p.startswith("layout="))
        src = "/%s%s" % (self.source, "?" + query if query else "")
        return (
            "<div class='tkt-graph' data-src='%s'>\n<nav class='tkt-graph-pages'></nav>\n<div class='tkt-graph-canvas'></div>\n"
            "<aside class='tkt-graph-reader'></aside>\n</div>\n" % esc(src)
        )


class DemoView(GraphView):
    """The landing graph, built in the page by a script call rather than by this page's own markup."""

    def page_html(self, request):
        if not self.source:
            return super().page_html(request)
        return "<div class='tkt-graph-demo' data-landing='%s'></div>\n" % esc(self.source)


class PostedView(GraphView):
    """A graph json posted to this page, drawn as it is, the address's query its options as for the demo."""

    def __init__(self, graph: dict):
        super().__init__()
        self.graph = graph

    def page_html(self, request):
        data = json.dumps(self.graph).replace("</", "<\\/")
        return (
            "<div class='tkt-graph-demo'><script type='application/json' class='tkt-graph-data'>%s</script></div>\n"
            % data
        )


def compliant(graph) -> str:
    """What keeps a posted body from being a graph json: nodes, each with an id, and edges, each with a source and
    target among them; empty when it is one."""
    if (
        not isinstance(graph, dict)
        or not isinstance(graph.get("nodes"), list)
        or not isinstance(graph.get("edges"), list)
    ):
        return "a graph json is an object with a list of nodes and a list of edges"
    ids = {n.get("id") for n in graph["nodes"] if isinstance(n, dict)}
    if len(ids) != len(graph["nodes"]) or None in ids:
        return "every node needs its own id"
    for e in graph["edges"]:
        if not isinstance(e, dict) or e.get("source") not in ids or e.get("target") not in ids:
            return "every edge needs a source and a target among the nodes: %s" % json.dumps(e)[:200]
    return ""


@app.post("/")
def graph_posted(request):
    """A graph json in the body drawn on the page; a 400 saying what is wrong with one that isn't."""
    try:
        graph = json.loads(request.body or b"")
    except ValueError as e:
        return "not json: %s\n" % e, 400, {"Content-Type": "text/plain"}
    wrong = compliant(graph)
    if wrong:
        return wrong + "\n", 400, {"Content-Type": "text/plain"}
    return PostedView(graph).respond(request)


@app.get("/")
@answers_json
def graph_home(request):
    """The demo: the graph plugins.graph.landing names, a graph json's address and query, drawn by its demo script
    through the script call; the hint when none is set."""
    return DemoView((config("plugins.graph.landing") or "").lstrip("/")).respond(request)


@app.get("/<path:source>")
@answers_json
def graph_page(request, source):
    return GraphView(source).respond(request)


serve(app)
