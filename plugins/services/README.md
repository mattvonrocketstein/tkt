<!-- generated from docs/plugins/services.md.j2 by make docs; edit that file instead -->
# services


A page that shows every service tkt runs and whether each is up.


## CLI

| Command | Effect |
| --- | --- |
| `tkt services list [-f default\|json \| --json] [--no-probe]` | Each service, tkt's own first: name, type, state, pid, port and log; a disabled one not running is off. |
| `tkt services start <service>` | Start one stopped service, managed or monitored with a cmd; the server and the others keep running. |
| `tkt services stop <service>` | Stop one service, as tkt stop --service does; a monitored one only if tkt started it. |
| `tkt services enable <service>` | Set the service's enabled to true in the project's config, then start it if it is managed. |
| `tkt services disable <service>` | Stop the service if it runs, then set its enabled to false in the project's config. |

A started service logs to `.tkt/<name>.log`. A monitored service's log is the file its stdout goes to, when it is a file. The project's `.tkt/tkt.json` is the config `enable` and `disable` write, and it wins over a plugin's own setting.

These use tkt's own service handling, so a service started here is one `tkt status` reports and `tkt stop` ends, except a monitored one, which `tkt stop` leaves running.

## Web UI

**Services** in the admin menu lists each service under its label and description: its name, the plugin that adds it, type, state, whether it is enabled, pid, port, command and log. The plugin links to its plugman page, and the log has a copy button. tkt's own server comes first, and services the config turns off are shown too. The page refreshes itself every few seconds.

The Enabled switch beside each managed service's state turns it on or off in the project's `.tkt/tkt.json`, as `tkt services enable` and `disable` do, and takes admin. Turning a managed service on starts it, and turning a running one off stops it first. A disabled managed service still has its Start button, which runs it once without enabling it, so `tkt start` will not bring it back; `tkt stop` stops it with the rest.

Each enabled managed service other than tkt's own has a start button while it's down and a stop button while it's up. Starting or stopping a service takes admin. A monitored service has no switch. It has a start button while it's down if it has a `cmd`, as `ollama` does, and a stop button while it's up only if tkt started it.

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json), are just its menu entry.

```json
{
  "shortcut": [
    {
      "key": "v",
      "url": "/ext/tkt/plugin/services",
      "label": "services"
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

It adds no services of its own; the [inference](inference.md) plugin adds `ollama`, `llama` and `localai`. Services themselves, and how `tkt serve` runs them, are covered under [Services](https://mattvonrocketstein.github.io/tkt/config/#services) on the Config page.


<a id="schema"></a>
## Schema

This plugin does not have a config schema.




