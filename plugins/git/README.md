<!-- generated from docs/plugins/git.md.j2 by make docs; edit that file instead -->

# git

The project's git tree in tkt: cgit in docker as the git service, served by the [hub](../hub/README.md) under `/git/`.

Not to be confused with [src](../src/README.md), which shows the same files as tkt pages, with no container.

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: The Tree page and cgit
---
flowchart LR
  page["Tree page, /g"] -- "frame of /git/" --> ingress["ingress (hub)"]
  subgraph net["docker network tkt-&lt;id&gt;"]
    ingress -- "/git/" --> cgit["git.git.tkt:8080 (cgit)"]
  end
  repo["project's repo (host)"] -. "read-only" .-> cgit
```

## CLI

- `tkt git up`

  Cgit in the foreground; the git service runs this

- `tkt git down`

  Stop and remove cgit's container

- `tkt git ps`

  Cgit's container

- `tkt git init [--build]`

  Build the image, when the git service is enabled; tkt init runs it

## Web UI

**Project → Tree** in the menu, or the `g` shortcut, opens the tree at `/g`, at the root or at a path below it.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:git
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method    | Route                                                                                                            | Summary |
| --------- | ---------------------------------------------------------------------------------------------------------------- | ------- |
| GET       | `/g/stat.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>   |         |
| GET       | `/g/search.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |         |
| GET       | `/g/paths.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>  |         |
| GET, POST | `/g/cgit/<path:rest>`                                                                                            |         |
| GET, POST | `/g/cgit`                                                                                                        |         |
| GET, POST | `/g/<path:at>` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>   |         |
| GET, POST | `/g/` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>            |         |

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

Its servers on the [mcp](https://mattvonrocketstein.github.io/tkt/plugins/mcp/) gateway:

| Server | Transport | Runs     |
| ------ | --------- | -------- |
| `git`  | stdio     | `docker` |

<a id="base-container"></a>

## Base Container

| Image                | Base                                           | Adds                                                                                                                                    | Size   |
| -------------------- | ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| `tkt-git/cgit:spike` | [alpine:3.21](https://hub.docker.com/_/alpine) | [cgit](https://git.zx2c4.com/cgit/), lighttpd, git, [mcp-server-git](https://github.com/modelcontextprotocol/servers/tree/main/src/git) | 282 MB |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json): the cgit image, the Tree menu entry and shortcuts, and the git service.

```json
{
  "description": "The project's git tree: cgit in docker as a tkt service, with a Tree page.",
  "init": [
    "build"
  ],
  "route": "/g",
  "image": "tkt-git/cgit:spike",
  "servers": {
    "git": {
      "transport": "stdio",
      "session_mode": "stateful",
      "command": "docker",
      "args": [
        "run",
        "--rm",
        "-i",
        "--init",
        "--network",
        "none",
        "--user",
        "{uid}:{gid}",
        "--label",
        "com.docker.compose.project={compose_project}",
        "-e",
        "HOME=/tmp",
        "-e",
        "GIT_CONFIG_COUNT=1",
        "-e",
        "GIT_CONFIG_KEY_0=safe.directory",
        "-e",
        "GIT_CONFIG_VALUE_0=*",
        "-w",
        "{project}",
        "-v",
        "{project}:{project}:ro",
        "{image}",
        "mcp-server-git",
        "--repository",
        "{project}"
      ]
    }
  },
  "shortcut": [
    {
      "key": "g",
      "url": "/g",
      "label": "tree",
      "hint": "the project's git tree"
    }
  ],
  "menu_groups": {
    "project": {
      "label": "Project",
      "icon": "folder"
    }
  },
  "menu": [
    {
      "label": "Tree",
      "icon": "git-branch",
      "tooltip": "Tree",
      "group": "project"
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "xref.js",
        "ui.js"
      ]
    }
  ],
  "requires": {
    "tools": [
      "docker",
      "git"
    ]
  },
  "proxy": {
    "/_/git": {
      "up": "git.git.tkt:8080",
      "path": "keep"
    }
  },
  "services": {
    "git": {
      "label": "Git browser",
      "description": "[cgit](https://git.zx2c4.com/cgit/about/) over the project's git repo, read-only, served by the hub's ingress under `/_/git/`.",
      "enabled": true,
      "type": "managed",
      "cmd": [
        "tkt",
        "git",
        "up"
      ]
    }
  }
}
```

| Key                                      | Default              | Effect                                                                                                       |
| ---------------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------ |
| `image`                                  | `tkt-git/cgit:spike` | The git service's image, passed to its compose file as `TKT_GIT_IMAGE`; `tkt init` builds it under this name |
| `services.git.enabled`, at the top level | `true`               | Whether `tkt init` builds the image and `tkt serve` runs the service                                         |
| `xref.enabled`                           | `true`               | Whether project paths in pages link to the tree                                                              |
| `xref.aliases`                           | `[]`                 | Other absolute paths that count as the project's root                                                        |
| `xref.frames`                            | `false`              | Whether paths inside same-origin frames, such as the irc and console ones, link too                          |
| `xref.bare`                              | `false`              | Whether a file name with no folder links too, when it has a known extension                                  |

A tracker changes them in `.tkt/tkt.json`, the others under `plugins.git`:

```json
{
  "plugins": {
    "git": {"image": "registry.example.com/cgit:1.2", "xref": {"bare": true}}
  },
  "services": {"git": {"enabled": false}}
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
