## Planner

<a id="mapping"></a>

### Mapping

The wiki's `Mapping` page holds the project's notes from exploring the code. How to map is the mapper
role (`plugins/planner/roles/mapper.md`, or the `mapper` role over MCP); this section is where the map lives.

| Intent | Command |
| --- | --- |
| Read the map | `tkt wiki show Mapping`; stderr gives its version |
| Save a pass | `tkt wiki put Mapping --base <version>` |
| See which phases are still empty | `tkt wiki template-status Mapping` |
| Start the page | `tkt wiki copy templates/Mapping Mapping`; offer it, don't start it unasked |

<a id="subsystems"></a>

### Subsystems

A ticket's `subsystem` field names an area of the project. Areas that the map shows to be stable,
and that tickets keep falling into, are candidates. Keep them few, lowercase and coarse: about one per
area a person would own or review, not one per folder. Check the current choices and their use first:

```bash
tkt config | jq .subsystems
tkt list -f json | jq -r '.[].subsystem // empty' | sort | uniq -c
```

The list in `.tkt/tkt.json` replaces the bundled defaults; it does not add to them. `tkt init` adds any
missing choice to the ticket form and never removes one. Offer the change, don't make it unasked, and
record each subsystem's scope on the `Mapping` page.

```json
{ "subsystems": ["cli", "web", "plugins", "docs", "tests"] }
```

<a id="when-invoked-as-tkt-map"></a>

### When invoked as /tkt map

| Arguments | Do this |
| --- | --- |
| `map [focus]` | One bounded pass on the `Mapping` page, as the mapper role says, saved with `put --base`. |
| `map subsystems` | Propose subsystems from the map; see *Subsystems* above. |
