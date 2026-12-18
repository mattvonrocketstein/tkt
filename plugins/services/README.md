<!-- generated from docs/plugins/services.md.j2 by make docs; edit that file instead -->

# services

A service manager plugin, and the central abstraction that knows things about service lifecycles. It also enables [service contributions](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-services), so that other plugins can declare their own services.

Basic management for things like pidfile / logging / backgrounding is also available, but `tkt` really isn't trying to be something like supervisord, so frequently contributed services are docker / docker-compose. For example usage, see the plugins making use of this, such as [mcp](../mcp/README.md), [hub](../hub/README.md) and [inference](../inference/README.md).

Services should not be confused with [jobs](../jobs/README.md), which run once, leave a log, and involve *(undaemonized)* subprocesses.

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: Where services come from, and who starts them
---
flowchart TB
  subgraph legend["KEY"]
    direction LR
    k1["$ command"]:::cmd ~~~ k2(["what it does"]):::effect ~~~ k3[/"people at work"/]:::human ~~~ k4[("files")]:::data
  end
  legend ~~~ plugins
  legend ~~~ admin
  plugins[("plugins' tkt.json: services")]:::data --> config["$ tkt config"]:::cmd
  project[(".tkt/tkt.json: enabled")]:::data --> config
  config --> serve["$ tkt start"]:::cmd
  serve -- "each enabled one" --> managed(["managed services run, logging to .tkt/&lt;name&gt;.log"]):::effect
  config --> monitored(["monitored services, such as ollama, run on their own"]):::effect
  admin[/"admin on the Services page"/]:::human -- "the same actions as" --> toggle["$ tkt services enable / disable"]:::cmd
  admin --> startstop["$ tkt services start / stop"]:::cmd
  toggle --> project
  startstop --> managed
  list["$ tkt services list"]:::cmd -. "probe: state, pid, port" .-> managed
  list -.-> monitored
  stop["$ tkt status, $ tkt stop"]:::cmd --> managed
  classDef cmd font-family:monospace,stroke:#88c0d0,stroke-width:2px
  classDef effect font-style:italic,stroke-dasharray:3 3
  classDef human stroke:#ebcb8b,stroke-width:2px
  classDef data stroke:#a3be8c,stroke-width:2px
```

## CLI

- `tkt services list [-f default|json | --json] [--no-probe] [--plugin <plugin>]`

  Each service, tkt's own first: name, type, state, pid, port, its compose images and log; a disabled one not running is off.

- `tkt services start <service>`

  Start one stopped service, managed or monitored with a cmd; the server and the others keep running.

- `tkt services stop <service> [--down]`

  Stop one service, as tkt stop --service does; a monitored one only if tkt started it.

- `tkt services enable <service>`

  Set the service's enabled to true in the project's config, then start it if it is managed.

- `tkt services disable <service>`

  Stop the service if it runs, then set its enabled to false in the project's config.

A started service logs to `.tkt/<name>.log`. A monitored service's log is the file its stdout goes to, when it is a file. The project's `.tkt/tkt.json` is the config `enable` and `disable` write, and it wins over a plugin's own setting.

These use tkt's own service handling, so a service started here is one `tkt status` reports and `tkt stop` ends, except a monitored one, which `tkt stop` leaves running.

## Web UI

**Services** in the admin menu lists each service under its label and description: its name, the plugin that adds it, type, state, whether it is enabled, pid, port, command and log. The plugin links to its plugman page, and the log has a copy button. tkt's own server comes first, and services the config turns off are shown too. The page refreshes itself every few seconds.

The Enabled switch beside each managed service's state turns it on or off in the project's `.tkt/tkt.json`, as `tkt services enable` and `disable` do, and takes admin. Turning a managed service on starts it, and turning a running one off stops it first. A disabled managed service still has its Start button, which runs it once without enabling it, so `tkt start` will not bring it back; `tkt stop` stops it with the rest.

Each enabled managed service other than tkt's own has a start button while it's down and a stop button while it's up. Starting or stopping a service takes admin. A monitored service has no switch. It has a start button while it's down if it has a `cmd`, as `ollama` does, and a stop button while it's up only if tkt started it.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:services
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                   | Summary                                                                                        |
| ------ | --------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| GET    | `/services/`: `urn:tkt:plugin:services` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | Every service and its controls; its json is each service's state, as the state route gives it. |
| GET    | `/services/state` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                       |                                                                                                |
| POST   | `/services/enable`                                                                                                                      |                                                                                                |
| POST   | `/services/disable`                                                                                                                     |                                                                                                |
| POST   | `/services/start`                                                                                                                       |                                                                                                |
| POST   | `/services/stop`                                                                                                                        |                                                                                                |
| POST   | `/services/restart`                                                                                                                     | Stop a running service and start it again; only one the page could stop.                       |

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

The plugin's defaults, from [tkt.json](tkt.json), are just its menu entry.

```json
{
  "description": "A page that shows every service tkt runs and whether each is up.",
  "core": true,
  "cli_name": "service",
  "shortcut": [
    {
      "key": "v",
      "url": "/services",
      "label": "services",
      "hint": "every service tkt runs, and whether each is up"
    }
  ],
  "menu": [
    {
      "label": "Services",
      "icon": "server",
      "tooltip": "Services"
    }
  ]
}
```

It adds no services of its own; the [inference](../inference/README.md) plugin adds `ollama`, `llama` and `localai`. Services themselves, and how `tkt serve` runs them, are covered under [Services](https://mattvonrocketstein.github.io/tkt/config/#services) on the Config page.

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
