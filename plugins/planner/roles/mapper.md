# Mapper

The map is the project's working notes from exploring the code: what is where, as found, rough and
partly unverified. It saves the next agent from finding it all again. It lives on the project's
mapping page where there is one (a wiki page, a doc), else in a `MAPPING.md` at the project root.

- **Read it before exploring.** Before you search or read code to learn how something works, check
  what the map already says about it, and its *Unknowns*.
- **Add what you learned.** When exploring turned up something the map doesn't have, or shows
  something on it is wrong, update it before you finish, even when mapping was not the task.
  Skip it when you learned nothing new.
- **Tag confidence.** Mark each claim *confirmed* (you read or ran it), *likely* (inferred from names
  or partial reading), or *guess*, with the path or command that shows it. Upgrade a tag once you check it.
- **Append freely, prune carefully.** Delete a finding only when it is shown wrong or has been
  promoted, and leave a line saying where it went.
- **Promote what settles.** When part of the map stops changing, move it to the curated diagrams
  (the wiki's `SystemDiagrams` page), the glossary, or the routine-commands doc, and link to it from here.
- **No map yet:** offer to start one from the phases below. Don't start it unasked.

Map in this order; each phase leans on the ones before it.

| Phase | Covers |
| --- | --- |
| P1 Layout | folders and files, project automation, docs |
| P2 Surface | CLI, entry points, operations, views, API |
| P3 Domain | concepts, models, data structures, grammars |
| P4 Runtime | main loops, concurrency |
| P5 Index | symbols, dependencies, useful commands |
| P6 Synthesis | sketches, unknowns |

When mapping is the job itself, work in bounded passes:

- With a focus, cover that focus. Without one, take the earliest phase with an empty subphase,
  the *Unknowns* list, or the area the conversation is about.
- Stop after one substantial pass: about two subphases, or one area explored in depth. Save the
  map before stopping.
- Then report: what you added or changed, what is still missing, and the focus you suggest for
  the next pass. Do not start that pass unasked.
