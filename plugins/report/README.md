<!-- generated from docs/plugins/report.md.j2 by make docs; edit that file instead -->

# report

The tracker's reports, as urns of the form `urn:tkt:report:<name>`.

Not to be confused with [dboard](../dboard/README.md) dashboards, which it links to. See also [ticket](../ticket/README.md).

## CLI

This plugin does not contribute a CLI.

## Web UI

`/report` lists the reports, and each one is served at its own address under it.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:report
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                 | Summary |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| GET    | `/report/`: of kind `report` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          |         |
| GET    | `/report/<path:id>`: of kind `report` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |         |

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
  "description": "The tracker's reports, as pages and as urns.",
  "core": true,
  "main": "/ext/tkt/plugin/report",
  "urn_actions": [
    {
      "name": "related",
      "label": "Related Resources",
      "icon": "star",
      "ui": "ui.related",
      "urn": [
        "urn:tkt:ticket:*",
        "urn:tkt:wiki:*"
      ],
      "tags": [
        "topology"
      ]
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
