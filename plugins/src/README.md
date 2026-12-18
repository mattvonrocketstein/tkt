<!-- generated from docs/plugins/src.md.j2 by make docs; edit that file instead -->

# src

The repo's files and the tracker's folder as pages, one per file or folder, and the `src` kind.

Not to be confused with [git](../git/README.md), cgit's view of the same tree, or [wiki](../wiki/README.md), fossil's own pages.

## CLI

This plugin does not contribute a CLI.

## Web UI

`/s` is the top of the repo. A markdown file gets an **Edit** action.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:src
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                         | Summary |
| ------ | ----------------------------------------------------------------------------------------------------------------------------- | ------- |
| GET    | `/s/`: of kind `src` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          |         |
| GET    | `/s/<path:id>`: of kind `src` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |         |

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

Its [actions](https://mattvonrocketstein.github.io/tkt/actions/):

| Action | Name      | Shows on                                              | Runs   |
| ------ | --------- | ----------------------------------------------------- | ------ |
| Edit   | `md-edit` | `urn:tkt:src:git:*:*.md`, `urn:tkt:src:git:*:*.md.j2` | script |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "The repo's files and the tracker's folder as pages, one per file or folder.",
  "core": true,
  "route": "/s",
  "subroutes": {
    "git": "/gitfs",
    "fs": "/fs"
  },
  "main": "/ext/tkt/plugin/src",
  "kinds": {
    "src": {
      "icon": "circles-dots",
      "icons": {
        ".py": "brand-python",
        ".micropy": "brand-python",
        ".js": "file-type-js",
        ".mjs": "file-type-js",
        ".jsx": "file-type-jsx",
        ".ts": "file-type-ts",
        ".tsx": "file-type-tsx",
        ".css": "file-type-css",
        ".html": "file-type-html",
        ".htm": "file-type-html",
        ".md": "markdown",
        ".j2": "file-code",
        ".json": "json",
        ".toml": "toml",
        ".yml": "settings",
        ".yaml": "settings",
        ".sql": "file-type-sql",
        ".xml": "file-type-xml",
        ".csv": "file-type-csv",
        ".txt": "file-type-txt",
        ".svg": "file-type-svg",
        ".png": "file-type-png",
        ".jpg": "file-type-jpg",
        ".jpeg": "file-type-jpg",
        ".pdf": "file-type-pdf",
        ".zip": "file-type-zip",
        ".rs": "file-type-rs",
        ".sh": "terminal-2",
        ".bash": "terminal-2",
        "Makefile": "terminal-2",
        "Dockerfile": "brand-docker",
        ".c": "file-code",
        ".h": "file-code",
        ".patch": "file-code",
        ".prompt": "file-type-txt"
      }
    }
  },
  "shortcut": [
    {
      "key": "r f",
      "call": "randomFile",
      "label": "random file",
      "hint": "land at a project file picked at random"
    }
  ],
  "actions": [
    {
      "name": "md-edit",
      "label": "Edit",
      "hint": "Edit: Markdown",
      "icon": "swipe",
      "urn": [
        "urn:tkt:src:git:*:*.md",
        "urn:tkt:src:git:*:*.md.j2"
      ],
      "script": "location.href = window.tkt.route('/ext/tkt/plugin/src/git/' + ctx.src_path + '?plain&md_edit=1');"
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
