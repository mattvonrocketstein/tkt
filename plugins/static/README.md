<!-- generated from docs/plugins/static.md.j2 by make docs; edit that file instead -->

# static

Static sites in a card, served through the [hub](../hub/README.md) plugin's websocket instead of fossil's CGI.

## CLI

- `tkt static search <text> [<site>...] [--json]`

  The page sections holding the text, by site

## Web UI

**Static** in the lab menu lists each site, with a button that opens it in a sandboxed card.

```javascript
tkt.static.open('docs')
```

A service worker answers every request under the plugin's `site/<name>/` from the `static` socket, a `websocket.js` on the hub. It needs the hub running, and a page on https or localhost.

```bash
tkt services start hub
```

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:static
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                               | Summary                                                                                                            |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| GET    | `/static/plugins.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>              | Each active plugin's live page: its main, else its own page when a menu entry has no url, else its first menu url. |
| GET    | `/static/site/<path:rest>`                                                                                                          | Registered ahead of the site routes, which would otherwise take a path under site/ as a site of that name.         |
| GET    | `/static/<name>/<path:rest>`                                                                                                        |                                                                                                                    |
| GET    | `/static/<name>/`                                                                                                                   |                                                                                                                    |
| GET    | `/static/<name>`                                                                                                                    |                                                                                                                    |
| GET    | `/static/`: `urn:tkt:plugin:static` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                                                                                                    |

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

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "Static sites in a card, served through the hub's websocket instead of fossil's CGI.",
  "core": true,
  "menu": [
    {
      "label": "Static",
      "icon": "world-www",
      "group": "core"
    }
  ],
  "websocket": {
    "description": "A file server for one static site, its name the arg: each line asks for a path as json, and each answer carries the file in base64.",
    "args": [
      "demo"
    ],
    "sites": {
      "demo": {
        "path": "{plugin}/demo",
        "description": "A small site that ships with the static plugin."
      }
    }
  }
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
