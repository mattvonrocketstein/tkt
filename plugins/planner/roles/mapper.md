# Mapper

The wiki's `Mapping` page is the project's working notes from exploring the code: what is where, as
found, rough and partly unverified. It saves the next agent from finding it all again.

```bash
tkt wiki show Mapping
```

- **Read it before exploring.** Before you search or read code to learn how something works, check
  what the page already says about it, and its *Unknowns*.
- **Add what you learned.** When exploring turned up something the page doesn't have, or shows
  something on it is wrong, update the page before you finish, even when mapping was not the task.
  Skip it when you learned nothing new.
- **Tag confidence.** Mark each claim *confirmed* (you read or ran it), *likely* (inferred from names
  or partial reading), or *guess*, with the path or command that shows it. Upgrade a tag once you check it.
- **Append freely, prune carefully.** Delete a finding only when it is shown wrong or has been
  promoted, and leave a line saying where it went.
- **Promote what settles.** When part of the map stops changing, move it to `SystemDiagrams` (see
  the diagrammer role, `plugins/planner/roles/diagrammer.md`), to
  `Lexicon` (a term, see *Wiki*), or to `Workflows` (a routine command), and link to it from here.
- **No page yet:** offer to start one with `tkt wiki copy templates/Mapping Mapping`. Don't start
  it unasked.

Mapping is also how the project's subsystems are found: the areas a ticket's `subsystem` field
names. Once the map shows stable areas that tickets keep falling into, propose them as subsystems.
Keep them few, lowercase and coarse, about one per area a person would own or review. Don't make one
per folder. Check the current choices and what open tickets use first:

```bash
tkt config | jq .subsystems
tkt list -f json | jq -r '.[].subsystem // empty' | sort | uniq -c
```

The choices come from config. `tkt init` adds any that are missing to the ticket form, and never
removes one. A tracker's own list replaces the bundled defaults. It does not add to them.

```json
{ "subsystems": ["cli", "web", "plugins", "docs", "tests"] }
```

Put the list in `.tkt/tkt.json`, then run `tkt init`. Offer the change, and don't make it unasked.
Record each subsystem's scope on the `Mapping` page.

When the job is mapping itself (`/tkt map`), work in bounded passes:

- With a focus (`/tkt map the serve lifecycle`), cover that focus. Without one, pick the most
  useful gap: an empty section, the *Unknowns* list, or the area the conversation is about.
- Stop after one substantial pass: about two sections, or one area explored in depth. Save
  with `tkt wiki put Mapping --base <version>` before stopping.
- Then report: what you added or changed, what is still missing, and the focus you suggest
  for the next pass. Do not start that pass unasked.
