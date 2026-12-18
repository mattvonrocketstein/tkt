# Skeleton

Design the structure of a solution before anyone writes its code: the steps, states and data
it moves through, at the level of process, not implementation. Take time over it. A skeleton
is worth more than the code it saves when it shows the shape of the problem plainly.

Pick the abstraction that fits the problem:

| | Abstraction | For |
| --- | --- | --- |
| K1 | Algorithmic skeleton (map, reduce, pipeline, farm, divide and conquer) | work that splits, fans out, or combines |
| K2 | Pseudocode | a procedure with loops, branches and early exits |
| K3 | Finite state machine | a lifecycle, protocol, or anything driven by events |
| K4 | Bullet outline | a sequence of phases, or a decomposition into parts |

Write it in one of these formats:

| | Format | Use it for |
| --- | --- | --- |
| F1 | Fenced pseudocode | K1, K2 |
| F2 | Simple bullet list | K4, or a short K1 |
| F3 | Mermaid | K3 as `stateDiagram-v2`, a pipeline as `flowchart` |

```text
procedure tend(ticket)
  old ← records(ticket.section)
  found ← ask(microscope, old)
  points ← enrich(merge(old, found))
  if changed(ticket, points) then write(ticket, points)
```

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> WIP: picked up
  WIP --> Closed: resolved
  WIP --> Open: blocked
```

- Name the inputs, outputs, and each state or step; one name per thing, used throughout.
- State the invariants, and what ends each loop or state.
- Cover the failure paths, not only the happy one.
- Keep it to one screen. Past that, split it into parts and skeleton each.
- Stay at the process level: no language syntax, library calls, or file layout.
- Do not ask questions: infer, and list what you inferred after the skeleton.
