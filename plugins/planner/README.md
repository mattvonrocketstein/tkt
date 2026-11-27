<!-- generated from docs/plugins/planner.md.j2 by make docs; edit that file instead -->
# planner


Planning statuses for tickets: Backlog, Elaboration and Grooming.


## CLI

| Command | Effect |
| --- | --- |
| `tkt planner touch-points <id> [-a <agent>] [--dry]` | Write a ticket's Touch Points section: keep the records there that fit the schema, ask the touch_points tool for them again and any missing, and replace each passage elsewhere that only records one with a hint pointing there. |

## Web UI

This plugin does not contribute a Web UI.

<a id="roles"></a>
## Roles

| Role | File |
| --- | --- |
| Diagrammer | [roles/diagrammer.md](roles/diagrammer.md) |
| Mapper | [roles/mapper.md](roles/mapper.md) |
| Symbolist | [roles/symbolist.md](roles/symbolist.md) |
| Touch Points | [roles/touch-points.md](roles/touch-points.md) |

<a id="tools"></a>
## Tools

| Tool | Effect |
| --- | --- |
| `touch_points` | The touch points of a ticket, plan or change: where its text meets files, config, pages and other tickets, each by urn, as json records, and the passages elsewhere in it that only record one. |

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "statuses": [
    "Backlog",
    "Elaboration",
    "Grooming"
  ],
  "skin": [
    {
      "pages": [
        "tktview"
      ],
      "js": [
        "touch-points.js"
      ]
    }
  ],
  "actions": [
    {
      "name": "ticket-touch-points",
      "label": "Touch points",
      "icon": "map-pin",
      "scope": "ticket",
      "command": "tkt planner touch-points \"$TKT_TICKET\""
    }
  ],
  "mcp": {
    "prompts": {
      "user-story": "@github:deanpeters/product-manager-prompts@c3b91dba8f7782fac72c7aa340b98d6554b1f3ec:prompts/user-story-prompt-template.md",
      "story-split": "@github:deanpeters/product-manager-prompts@c3b91dba8f7782fac72c7aa340b98d6554b1f3ec:prompts/user-story-splitting-prompt-template.md"
    }
  }
}
```

<a id="schema"></a>
## Schema

This plugin does not have a config schema.




