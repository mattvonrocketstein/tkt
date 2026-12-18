# System Diagrams

How to fill each section of the `SystemDiagrams` page, started with
`tkt wiki template-new SystemDiagrams SystemDiagrams`. Follow the tkt skill's *System diagrams* section:
fill each section `tkt wiki template-status SystemDiagrams` lists; keep *Conventions*.

## Overview

One `flowchart LR` of the whole system: its major parts as nodes, arrows labelled with how they talk (call,
http, queue, file, sql), people and outside systems at the edges as `(( ))` circles. Then two or three
sentences on what the system is for and who uses it.

## Components

One row per node in the overview. A component's insides get their own small `flowchart` subsection only
when they matter to someone changing it.

## Control flow

What drives the system and in what order, one diagram per important entry point, most used first: a
`flowchart TD` with decision nodes (`check{"valid?"}`) within one process, or a `sequenceDiagram` for calls
between processes.

## Data flow

How data moves and changes shape in the most important operation, as a `flowchart LR` with stores as
cylinders (`db[("orders")]`) and arrows labelled with what moves. Add an `erDiagram` of the main tables,
keys and relations only, if there is a persistent data model.

## Lifecycle

One `stateDiagram-v2` per thing that has states, with the event on each transition. Delete this section if
nothing has states.

## Open questions

What was unclear, contradictory, or planned, each linked to a ticket.
