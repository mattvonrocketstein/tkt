<!-- generated from docs/plugins/graph.md.j2 by make docs; edit that file instead -->

# graph

Draws any graph json with [force-graph](https://github.com/vasturiano/force-graph): its nodes by type in a list beside it, and a reader for the one selected. The json is [OpenWiki](../openwiki/README.md)'s graph contract, and the page knows nothing of who made it.

See also [planner](../planner/README.md), whose symbolist makes a call graph in this form.

## CLI

This plugin does not contribute a CLI.

## Web UI

`/graph/<address>` draws the graph json at `/<address>`, and passes its query on to it. `layout` in the query picks the layout: `force`, `lr`, `td`, `radialout` or `rings`.

```text
/graph/symbolist/callgraph.json?layout=lr
```

A graph json posted to `/graph` is drawn as it is. One that is not a graph gets a 400 that says what is wrong.

```bash
curl -X POST --data @graph.json http://localhost:3333/graph
```

`tkt.ui.graph` draws the same graph in any page's element.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:graph
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                  | Summary                                                                                                                                                         |
| ------ | ---------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/graph/`                                                                                                              | A graph json in the body drawn on the page; a 400 saying what is wrong with one that isn't.                                                                     |
| GET    | `/graph/` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>              | The demo: the graph plugins.graph.landing names, a graph json's address and query, drawn by its demo script through the script call; the hint when none is set. |
| GET    | `/graph/<path:source>` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                                                                                                                                                 |

<a id="prompts"></a>

## Prompts

This plugin does not contribute [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts).

<a id="roles"></a>

## Roles

This plugin does not contribute [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles).

<a id="tools"></a>

## Tools

This plugin does not contribute [tools](https://mattvonrocketstein.github.io/tkt/plugins/harness/#domain-model).

<a id="actions"></a>

## Actions

This plugin does not contribute [actions](https://mattvonrocketstein.github.io/tkt/plugins/jobs/#domain-model).

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json). `landing` is the address of the graph `/graph` draws when given none.

```json
{
  "description": "A graph of pages drawn from any graph json, with a reader beside it: OpenWiki's graph contract, read by whoever makes one.",
  "label": "Graph",
  "core": true,
  "landing": "",
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "graph.js",
        "tuning.js",
        "demo.js"
      ],
      "css": [
        "graph.css"
      ]
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="graph-json"></a>

## Graph json

A graph is nodes, each with its own id, and edges between them. The plugin's library builds one, and fills in each node's links and backlinks from the edges.

```python
from libtkt.graph import Edge, Graph, Node

nodes = [Node("a", "Alpha", "page", body="# Alpha"), Node("b", "Beta", "page")]
Graph("demo", nodes, [Edge("a", "b", relation="cites")]).json()
```

A node's `type` colors it, its `body` is the markdown the reader shows, and its `size` scales its radius.
