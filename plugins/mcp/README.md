<!-- generated from docs/plugins/mcp.md.j2 by make docs; edit that file instead -->
# mcp


Runs [mcpjungle](https://github.com/mcpjungle/mcpjungle), an MCP gateway, in docker as a tkt service. Docker is all it needs. The gateway's servers come from config and are registered fresh on every start, so nothing drifts. A server can run tkt and the tools it carries, such as its python, at the same version as the host.

By default it serves one server, `tkt`, which publishes each enabled plugin's skill components as prompts named `<plugin>/<component>`: `skill/20-boards.md` (or `.prompt`) in kanban is `kanban/boards`, and a lone `skill.md` is `<plugin>/main`.

<a id="diagrams"></a>
## Diagrams

```mermaid
flowchart LR
  config["tkt config: plugins.mcp"] -- "servers, mounts" --> up["tkt mcp up (host)"]
  up -- "servers/*.json" --> state["state folder"]
  up -- "mcpjungle register" --> gateway
  agent["agents (host)"] -- "http :18096/mcp" --> ingress
  page["MCP page"] -- "ws :18096, mcp socket" --> hub
  subgraph net["docker network tkt-&lt;id&gt;"]
    ingress["ingress (nginx)"] -- "/mcp" --> gateway["gateway.mcp.tkt:8080 (mcpjungle)"]
    hub["hub: websocket.js"] -- "JSON-RPC over http" --> gateway
    gateway -- "stdio" --> skills["tkt server: skills.py"]
  end
  state -. "read-only /state" .-> gateway
  plugins["plugin folders, mounts"] -. "read-only, same path" .-> skills
  gateway -- "streamable_http" --> remote["remote servers"]
```


## CLI

| Command | Effect |
| --- | --- |
| `tkt mcp up` | Run the gateway in the foreground and register the configured servers; the mcp service runs this. |
| `tkt mcp register` | Register the configured servers with the running gateway again. |
| `tkt mcp servers [-f default\|json \| --json]` | The server configs as the gateway gets them: name, transport, then its command or url. |
| `tkt mcp url` | The gateway's MCP endpoint. |
| `tkt mcp version` | The running gateway's server name, its version, and the MCP protocol it speaks. |
| `tkt mcp down` | Remove the gateway's container. |

## Web UI

This plugin does not contribute a Web UI.

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json): a managed `mcp` service, on by default, and a `tkt` server for the plugins' skills.

```json
{
  "shortcut": [
    {
      "key": "m",
      "url": "/ext/tkt/plugin/mcp",
      "label": "mcp"
    },
    {
      "key": "r",
      "url": "/ext/tkt/plugin/harness/roles",
      "label": "roles"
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
    }
  },
  "mounts": [],
  "menu": [
    {
      "label": "MCP",
      "group": "agents",
      "icon": "sitemap",
      "tooltip": "MCP"
    }
  ],
  "websocket": {
    "description": "JSON-RPC to the MCP gateway: each line a request or notification, each reply a line.",
    "gateway": "ingress.hub.tkt:80",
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

Another plugin can add servers or mounts from its own config.

Prompts and resources pass through the gateway. Restart the service after a server's prompts change.


<a id="schema"></a>
## Schema

This plugin does not have a config schema.




