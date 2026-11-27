<!-- generated from docs/plugins/tet.md.j2 by make docs; edit that file instead -->
# tet


Proposals: any tkt write can be proposed instead of made, then accepted or rejected by a human on a review page.


## CLI

| Command | Effect |
| --- | --- |
| `tet init` | Create or migrate the proposals table; the review page is served at /ext/tkt/plugin/tet while tkt serve runs |
| `tet propose [--run R] [--why W] [--group G] <tkt verb> [args...]` | Run a tkt write verb, recording its changes instead of making them; prints "proposed <id>". stdin goes to tkt as usual. run defaults to $TET_RUN, else manual. proposable: new edit comment tag block parent set close wiki |
| `tet list [-f default\|md\|json \| --json]` | Pending proposals: id, verb, target, command, why and run |
| `tet accept <id>...` | Accept and apply pending proposals |
| `tet reject <id>...` | Reject pending proposals |

The tracker is $TKT_DB, else the nearest .tkt.fossil here or above.

tet is its own command, `tet`; tkt itself never runs it.

## Web UI

**Proposals** in the menu opens the review page at `/ext/tkt/plugin/tet`, where pending proposals are accepted or rejected.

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
  "menu": [
    {
      "label": "Proposals",
      "icon": "checklist",
      "group": "coordination"
    }
  ],
  "actions": [
    {
      "name": "groom",
      "label": "Groom",
      "icon": "wand",
      "skill": [
        "groom"
      ]
    },
    {
      "name": "review",
      "label": "Review",
      "icon": "eye-check",
      "skill": [
        "review"
      ]
    }
  ]
}
```

<a id="schema"></a>
## Schema

This plugin does not have a config schema.




