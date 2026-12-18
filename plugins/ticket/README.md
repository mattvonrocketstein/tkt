<!-- generated from docs/plugins/ticket.md.j2 by make docs; edit that file instead -->

# ticket

Tickets and their comments as the `ticket` and `comment` kinds, with comments addressed as `urn:tkt:comment:<hash>`.

See also [planner](../planner/README.md) for planning statuses, [kanban](../kanban/README.md) for boards, and [report](../report/README.md) for the tracker's reports.

## CLI

- `tkt panic [-n | --dry-run]`

  Stop tkt's processes, TERM then KILL after 5s, then take down its docker containers. With -n, only list what would be stopped.

Containers, from tkt status --all --json: each tracker's taken down by its tkt stop --down, then any left removed; any that still runs is stopped, given 5s to exit.

Processes it stops:

- tkt: the tkt script, a fossil server on a .tkt.fossil, or a shipped plugin

- bundled tool: python, bash, fossil or jq from tkt's cache, run with tkt's environment

- uvx: uv running a plugin's uvx script

- pytest: a pytest run whose folder is inside a tkt dev checkout, wherever panic runs from

- test leftover: a process a test started with tkt's environment and left running

- child: anything those started

Never stopped: panic itself, what started it, and other projects' uv, pytest and test processes.

Logs go to stderr; stdout gets the stats as json. Exits 1 if anything was left running.

The verbs that file, read, edit and close tickets are tkt's own: see [CLI](https://mattvonrocketstein.github.io/tkt/#cli).

## Web UI

`/t` is the ticket list, and each ticket has its own page, as json on request.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:ticket
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                            | Summary                                                       |
| ------ | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| GET    | `/t/comment/<id>`                                                                                                                | A comment's place on its ticket's page; as json, the comment. |
| GET    | `/t/`: of kind `ticket` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          |                                                               |
| GET    | `/t/<path:id>`: of kind `ticket` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                                               |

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
  "description": "Tickets and their comments as kinds, with a page and json for each.",
  "core": true,
  "cli_name": "panic",
  "route": "/t",
  "main": "/ext/tkt/plugin/ticket",
  "kinds": {
    "ticket": {
      "icon": "grid-scan"
    },
    "comment": {
      "icon": "message-circle"
    }
  }
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="contributions"></a>

## Contributions

A project shapes its tickets from config: more choices for a field, and more fields. A plugin does the same from its own `tkt.json`, as part of the [plugin contract](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-tickets). Both take effect on the next run of init.

```bash
tkt init
```

<a id="choices"></a>

### Choices

Each key is a list of names for one ticket field. A project puts them at the top of its `.tkt/tkt.json`.

```json
{
  "statuses": ["Triage", "Blocked"],
  "subsystems": ["api", "billing", "docs"],
  "types": ["Tech_Debt"]
}
```

| #   | Key           | Field        | tkt's own choices                                                                    |
| --- | ------------- | ------------ | ------------------------------------------------------------------------------------ |
| K1  | `statuses`    | `status`     | Open, Verified, WIP, Review, Deferred, Fixed, Tested, Closed                         |
| K2  | `subsystems`  | `subsystem`  | none                                                                                 |
| K3  | `types`       | `type`       | Code_Defect, Build_Problem, Documentation, Feature_Request, Incident, Needs_Research |
| K4  | `priorities`  | `priority`   | Immediate, High, Medium, Low, Zero                                                   |
| K5  | `severities`  | `severity`   | Critical, Severe, Important, Minor, Cosmetic                                         |
| K6  | `resolutions` | `resolution` | Open, Fixed, Rejected and fossil's others                                            |

| #   | Rule                                                                                                                                                                              |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R1  | A name starts with a letter and holds letters, digits and underscores, so a space is written as an underscore. Any other name is skipped.                                         |
| R2  | New names go to the top of the form's choices: the project's first, then each enabled plugin's.                                                                                   |
| R3  | Init only adds. A name taken out of the config stays on the form until it's removed under Admin > Tickets > Common.                                                               |
| R4  | A key's list in a nearer [config layer](https://mattvonrocketstein.github.io/tkt/config/#layers) replaces a farther one's, from the omnibus's `/zip/tkt.json` to `.tkt/tkt.json`. |

A plugin lists the same keys in its own config, as [planner](../planner/README.md) does for its statuses. A status only shows as a column once a [kanban](../kanban/README.md) board names it.

<a id="fields"></a>

### Fields

A field is a column on the ticket table, and comes from a plugin's `fields`. A project adds one through a plugin of its own in [`.tkt/plugins`](https://mattvonrocketstein.github.io/tkt/config/#plugin-folders), which can be a `tkt.json` alone.

```json
{
  "description": "This project's ticket fields.",
  "fields": {
    "customer": {"type": "TEXT", "description": "the customer who reported it"},
    "estimate": {"type": "INTEGER", "description": "the estimate, in hours"}
  }
}
```

| #   | Rule                                                                 |
| --- | -------------------------------------------------------------------- |
| F1  | A name is lowercase: a letter, then letters, digits and underscores. |
| F2  | `type` is `TEXT`, `INTEGER` or `REAL`, and `TEXT` when left out.     |
| F3  | A name the ticket table already has is left as it is.                |
