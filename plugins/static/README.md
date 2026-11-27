<!-- generated from docs/plugins/static.md.j2 by make docs; edit that file instead -->
# static


Static sites in a card, served through the hub plugin's websocket instead of fossil's CGI.


## CLI

This plugin does not contribute a CLI.

## Web UI

**Static** in the lab menu lists each site, with a button that opens it in a sandboxed card.

```javascript
tkt.static.open('docs')
```

A service worker answers every request under `/ext/tkt/plugin/static/site/<name>/` from the `static` socket, a `websocket.js` on the hub. It needs the hub running, and a page on https or localhost.

```bash
tkt services start hub
```

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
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
      },
      "docs": {
        "path": "docs/site",
        "description": "tkt's docs, as mkdocs builds them into docs/site.",
        "inject": [
          "live.js"
        ]
      }
    }
  }
}
```


<a id="schema"></a>
## Schema

This plugin does not have a config schema.




