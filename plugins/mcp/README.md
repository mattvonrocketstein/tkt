<!-- generated from docs/plugins/mcp.md.j2 by make docs; edit that file instead -->

# mcp

The MCP plugin is a thin facade on [mcpjungle](https://github.com/mcpjungle/mcpjungle), a dockerized MCP gateway, run as a [tkt service](../services/README.md). The gateway routes between subservers, declared as config, registered fresh on every start, so nothing drifts. Technically subservers can use http or stdio for transport, and themselves use `npx` or `uvx` or `dockerx` as usual, but depending on what you want to accomplish mcpjungle might need to share the docker socket with the host. Not to be confused with [jsonrpc](../jsonrpc/README.md) or [the harness](../harness/README.md) at large, which gives agents the prompts and tools this gateway serves.

By default `plugins/mcp` serves one server, `tkt`, which publishes each enabled plugin's skill components as prompts named `<plugin>/<component>`: `skill/20-boards.md` (or `.prompt`) in kanban is `kanban/boards`, and a lone `skill.md` is `<plugin>/main`. Other plugins add servers of their own, as [git](../git/README.md) and [openwiki](../openwiki/README.md) do; see [Contributions](#contributions).

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: Servers, the gateway and its clients
---
flowchart LR
  config["tkt config: plugins.mcp"] -- "servers, mounts" --> up["tkt mcp up (host)"]
  up -- "servers/*.json" --> state["state folder"]
  up -- "mcpjungle register" --> gateway
  agent["agents (host)"] -- "http :3333/mcp" --> ingress
  page["MCP page"] -- "ws :3333, mcp socket" --> hub
  subgraph net["docker network tkt-&lt;id&gt;"]
    ingress["ingress (nginx)"] -- "/mcp, names as server/name" --> gateway["gateway.mcp.tkt:8080 (mcpjungle)"]
    hub["hub: websocket.js"] -- "JSON-RPC over http" --> gateway
    gateway -- "stdio" --> skills["tkt server: skills.py"]
  end
  state -. "read-only /state" .-> gateway
  plugins["plugin folders, mounts"] -. "read-only, same path" .-> skills
  gateway -- "streamable_http" --> remote["remote servers"]
```

## CLI

- `tkt mcp up`

  Run the gateway in the foreground and register the configured servers; the mcp service runs this.

- `tkt mcp bootstrap`

  Write the manifest and register its servers with the running gateway again; up does this on every start.

- `tkt mcp manifest [-f default|json | --json]`

  The server configs bootstrap writes and registers, resolved from config; reads no running gateway.

- `tkt mcp url`

  The gateway's MCP endpoint.

- `tkt mcp ls [-f default|json | --json] [server] [--tools] [--prompts] [--roles]`

  What the running gateway serves: each server with its count of tools and prompts, or with tools, prompts or roles the items themselves, optionally only one server's; fails at once when the gateway is down.

- `tkt mcp version`

  The running gateway's server name, its version, and the MCP protocol it speaks.

- `tkt mcp check [-f default|json | --json]`

  Each registered server, started in the gateway's container as the gateway starts it: whether it answers an MCP initialize, and the last line it wrote when it does not.

- `tkt mcp down`

  Remove the gateway's container.

## Web UI

This plugin does not contribute a [Web UI](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-web).

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:mcp
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                          | Summary                                                                                                                                                                                                                                                                                 |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/mcp/`: `urn:tkt:plugin:mcp` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                  | The console; the browser marks the picked item's urn itself.                                                                                                                                                                                                                            |
| GET    | `/mcp/selector`: `urn:tkt:plugin:mcp/selector` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | tkt.mcp.selector in a card, each pick shown below it.                                                                                                                                                                                                                                   |
| GET    | `/mcp/ready` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                                   | Whether the gateway answers an MCP initialize through the hub and every server starts and answers one too, as ready, with the gateway's server info and each server's check, as tkt mcp check gives it. Not ready is an answer, not an error, since the menu's lamp asks on every page. |
| GET    | `/mcp/<re:[a-z][a-z-]*:nav>`                                                                                                                   | A notebook branch as a path, such as /prompts: the page with that branch open.                                                                                                                                                                                                          |
| GET    | `/mcp/<re:[a-z][a-z-]*:nav>/<path:item>`                                                                                                       | An item as a path, such as /roles/roles/planner/researcher: the page with its branch open and the item run.                                                                                                                                                                             |

<a id="prompts"></a>

## Prompts

This plugin does not contribute [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts).

<a id="roles"></a>

## Roles

This plugin does not contribute [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles).

<a id="tools"></a>

## Tools

This plugin declares no tkt tools, the [harness tools](https://mattvonrocketstein.github.io/tkt/plugins/harness/#domain-model) a plugin's `tools.py` makes. It serves MCP tools instead: those of every server on the gateway. Some come from other plugins, such as [git](../git/README.md)'s `mcp-server-git`, which lets an agent read the project's history; see [Contributions](#contributions). A harness tool is published here as an MCP tool too, at `urn:tkt:mcp:tools:<name>`.

<a id="actions"></a>

## Actions

This plugin does not contribute [actions](https://mattvonrocketstein.github.io/tkt/plugins/jobs/#domain-model).

<a id="mcp"></a>

## MCP

Its servers on the [mcp](https://mattvonrocketstein.github.io/tkt/plugins/mcp/) gateway:

| Server    | Transport | Runs        |
| --------- | --------- | ----------- |
| `tkt`     | stdio     | `{python3}` |
| `roles`   | stdio     | `{python3}` |
| `prompts` | stdio     | `{python3}` |

<a id="base-container"></a>

## Base Container

| Image                   | Base                                                    | Adds                                                                                                               | Size   |
| ----------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------ |
| `tkt-mcp/gateway:spike` | [debian:bookworm-slim](https://hub.docker.com/_/debian) | [MCPJungle](https://github.com/mcpjungle/MCPJungle) (latest), the [docker 27](https://hub.docker.com/_/docker) cli | 240 MB |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json): a managed `mcp` service, on by default, and a `tkt` server for the plugins' skills.

```json
{
  "description": "An MCP gateway in docker as a tkt service, serving each plugin's skill components as prompts.",
  "init": [
    "init",
    "build"
  ],
  "proxy": {
    "/_/mcp/groups": {
      "up": "gateway.mcp.tkt:8080",
      "path": "/v0/groups/",
      "wait": false
    }
  },
  "ingress": {
    "njs": "ingress.js",
    "locations": [
      "location = /_/mcp { client_body_buffer_size 4m; client_max_body_size 4m; js_content mcp.route; }",
      "location = /_/mcp-gateway { internal; subrequest_output_buffer_size 8m; set $up gateway.mcp.tkt:8080; rewrite ^ /mcp break; proxy_pass http://$up; }",
      "location = /_/mcp-gateway-stream { internal; set $up gateway.mcp.tkt:8080; rewrite ^ /mcp break; proxy_pass http://$up; }"
    ]
  },
  "shortcut": [
    {
      "key": "m",
      "url": "/mcp",
      "label": "mcp",
      "hint": "the MCP gateway: its servers, tools and prompts"
    }
  ],
  "requires": {
    "tools": [
      "docker"
    ],
    "assert": [
      "docker compose version"
    ]
  },
  "grants": {
    "mcp/gateway": {
      "description": "call the project's MCP servers through the gateway",
      "capabilities": [
        {
          "mcp": "*"
        }
      ]
    },
    "mcp/git/read-only": {
      "description": "read the project's git history and working tree, read-only",
      "capabilities": [
        {
          "mcp": "git",
          "tools": [
            "git_status",
            "git_diff",
            "git_diff_staged",
            "git_diff_unstaged",
            "git_log",
            "git_show",
            "git_branch"
          ]
        }
      ]
    },
    "mcp/skills": {
      "description": "use the project's skills, tkt's among them",
      "capabilities": [
        {
          "skills": "project"
        }
      ]
    }
  },
  "servers": {
    "tkt": {
      "transport": "stdio",
      "session_mode": "stateful",
      "command": "{python3}",
      "args": [
        "{plugin}/skills.py",
        "--rpc",
        "{rpc}",
        "{skills}"
      ]
    },
    "roles": {
      "transport": "stdio",
      "session_mode": "stateful",
      "command": "{python3}",
      "args": [
        "{plugin}/skills.py",
        "--name",
        "roles",
        "{roles}"
      ]
    },
    "prompts": {
      "transport": "stdio",
      "session_mode": "stateful",
      "command": "{python3}",
      "args": [
        "{plugin}/skills.py",
        "--name",
        "prompts",
        "--rpc",
        "{rpc}",
        "--wiki",
        "Prompts"
      ]
    }
  },
  "mounts": [],
  "menu": [
    {
      "label": "MCP",
      "group": "agents",
      "icon": "hexagon-letter-m",
      "tooltip": "MCP"
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "lamp.js",
        "ui.js",
        "roles.js"
      ]
    }
  ],
  "urn_actions": [
    {
      "name": "roles",
      "label": "Roles",
      "hint": "Annotate this with a role's reading",
      "icon": "masks-theater",
      "ui": {
        "extends": "mcp.roles",
        "sinks": [
          "draft",
          "note",
          "in-situ"
        ]
      },
      "urn": [
        "urn:tkt:(ticket|wiki):*",
        "urn:tkt:(ticket|wiki):*:*:/*",
        "urn:tkt:src:**"
      ],
      "tags": [
        "roles",
        "submenu"
      ]
    }
  ],
  "websocket": {
    "description": "JSON-RPC to the MCP gateway: each line a request or notification, each reply a line.",
    "gateway": "ingress.hub.tkt:80/_/mcp",
    "args": [
      ""
    ]
  },
  "services": {
    "mcp": {
      "label": "MCP gateway",
      "description": "An MCP gateway: [MCPJungle](https://github.com/mcpjungle/MCPJungle) gathers the project's MCP servers behind one endpoint for agents to use.",
      "enabled": true,
      "type": "managed",
      "cmd": [
        "tkt",
        "mcp",
        "up"
      ]
    }
  }
}
```

Turn it off with `"services": {"mcp": {"enabled": false}}` in `.tkt/tkt.json`, or with the toggle on the Services page, then `tkt start`. It needs the omnibus tkt.

Servers go under `plugins.mcp.servers`, keyed by name. Each value is what `mcpjungle register -c` takes, less the name. A command that names a tool in braces, such as `{python3}` or `{tkt}`, runs the copy that ships with tkt. In args, `{plugin}` is this plugin's folder, and an arg of `{skills}` becomes the skill components of the enabled plugins, in the order `tkt skill` uses:

```json
{
  "plugins": {
    "mcp": {
      "mounts": ["/home/me/prompts"],
      "servers": {
        "prompts": {"transport": "stdio", "command": "{python3}", "args": ["/home/me/prompts/server.py"]},
        "context7": {"transport": "streamable_http", "url": "https://mcp.context7.com/mcp"}
      }
    }
  }
}
```

Another plugin can add servers from its own config; see [Contributions](#contributions).

Prompts and resources pass through the gateway. Restart the service after a server's prompts change.

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="contributions"></a>

## Contributions

Any plugin can put an MCP server on the gateway, as part of the [plugin contract](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract). It lists the server under `servers` in its own `tkt.json`, in the same shape as `plugins.mcp.servers`. The config merge files it there, marked with the plugin it came from, and the next `tkt mcp up` registers it.

A contributed server gets two things the gateway's own don't:

| #   | It gets                                                                                                                         | So that                                                    |
| --- | ------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| G1  | host fields in its words: `{project}`, `{uid}`, `{gid}`, `{compose_project}`, and each of its plugin's own scalar config values | a docker command can mount the project and run as the user |
| G2  | a tool group of its own name                                                                                                    | an agent can be given that server alone                    |

<a id="contributions-git"></a>

### Case study: git

The [git](../git/README.md) plugin serves `mcp-server-git` over the project's repo, read-only, in a container with no network. Its `tkt.json` has the image as its own config, and the server names it as `{image}`; trimmed:

```json
{
  "image": "tkt-git/cgit:spike",
  "init": ["build"],
  "requires": {"tools": ["docker", "git"]},
  "servers": {
    "git": {
      "transport": "stdio",
      "command": "docker",
      "args": ["run", "--rm", "-i", "--network", "none", "--user", "{uid}:{gid}",
               "--label", "com.docker.compose.project={compose_project}",
               "-w", "{project}", "-v", "{project}:{project}:ro",
               "{image}", "mcp-server-git", "--repository", "{project}"]
    }
  }
}
```

Its `build` phase makes the image, `requires` says what the host needs, and the compose label lets a stop find the container. [openwiki](../openwiki/README.md) does the same with a writable checkout and its own `{version}`.

```bash
tkt config plugins.mcp.servers.git
```
