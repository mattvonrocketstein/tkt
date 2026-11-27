# System Diagrams

> **Not filled in yet.** As `templates/SystemDiagrams`, this is the template for the project's
> [System Diagrams](/wiki?name=SystemDiagrams) page: don't fill it in, start the page with
> `tkt wiki copy templates/SystemDiagrams SystemDiagrams`. On that copy, agents follow the tkt skill's
> *System diagrams* section: replace each *Instructions* block with its section, delete this note once
> none are left, and keep *Conventions*.

## Conventions

- **Dialect:** mermaid for every diagram. Use pikchr only where exact placement carries meaning
  (a physical, network, or memory layout). Never ascii art. See [Formatting Help](/wiki?name=agents/FormattingHelp).
- **Size:** at most about 12 nodes per diagram. When a picture needs more, draw the coarse version and
  split the detail into its own subsection with its own diagram.
- **Names:** label nodes with the names used in the code (module, binary, table, service), so a reader
  can search for them, and use the same name for the same thing in every diagram on the page.
- **Plain syntax:** a mermaid diagram that fails to parse shows as plain text with no error. Use simple
  ids (`api`, `db`), labels in double quotes (`api["HTTP API"]`), no styling, no `click`, no html in labels.
- **Prose:** one to three sentences under each diagram saying what to notice, not a restatement of every arrow.
- **Current:** the system as it is, not as planned.

## Overview

*Instructions:* one `flowchart LR` of the whole system: its major parts as nodes, arrows labelled with how
they talk (call, http, queue, file, sql), people and outside systems at the edges as `(( ))` circles. Then
two or three sentences on what the system is for and who uses it.

## Components

*Instructions:* one row per node in the overview. A component's insides get their own small `flowchart`
subsection only when they matter to someone changing it.

| Component | Responsibility | Code | Tickets |
| --- | --- | --- | --- |
| `example` | one sentence on what it owns | `src/example/` | [](<hash>) |

## Control flow

*Instructions:* what drives the system and in what order, one diagram per important entry point, most used
first: a `flowchart TD` with decision nodes (`check{"valid?"}`) within one process, or a `sequenceDiagram`
for calls between processes.

## Data flow

*Instructions:* how data moves and changes shape in the most important operation, as a `flowchart LR` with
stores as cylinders (`db[("orders")]`) and arrows labelled with what moves. Add an `erDiagram` of the main
tables, keys and relations only, if there is a persistent data model.

## Lifecycle

*Instructions:* one `stateDiagram-v2` per thing that has states, with the event on each transition. Delete
this section if nothing has states.

## Open questions

*Instructions:* what was unclear, contradictory, or planned, each linked to a ticket.
