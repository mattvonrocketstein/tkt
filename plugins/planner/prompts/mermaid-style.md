# Mermaid style

When a flowchart shows a process, where people run commands, commands have effects and files
change, draw it in this style so a reader can tell at a glance what to type, what happens, who
acts and what is stored.

## Kinds

Give every node exactly one kind, shown by its shape and class.

| Kind | Node | Label |
| --- | --- | --- |
| Command | `id["$ make build"]:::cmd` | A command as typed, after `$ `, with nothing added |
| Effect | `id(["the image is built"]):::effect` | What happens, in plain words |
| Person | `id[/"a reviewer approves"/]:::human` | What someone does by hand |
| File | `id[("config.json")]:::data` | A path or a store |
| Check | `id{"$ make test<br/>passing?"}:::check` | A command, then the question its result answers |

Never mix kinds in one node: a command with commentary becomes a command node and an effect node
joined by an edge.  Use `$` only for commands that really exist.

## Layout

- Put a short title in the frontmatter.
- Start with a `KEY` subgraph that lists only the kinds the diagram uses, in one row, and
  [pin it](#placement) above every node in the first row, so it sits on top instead of beside
  the diagram.
- Group phases or layers as subgraphs with upper-case labels, such as `SETUP` or `DEPLOY`.
- Run one main path top to bottom, and keep each loop inside its own subgraph.
- Use solid edges for what happens next and dotted edges for reads, probes and mounts.  An input
  that a whole phase reads gets one dotted edge to that subgraph, not one to each node.
- Write `&lt;` and `&gt;` for angle brackets in labels.

<a id="placement"></a>
## Placement

The layout engine places nodes only by their edges, so an invisible link, `a ~~~ b`, moves a node
without drawing anything: `b` goes after `a` in the diagram's direction.  Use it to untangle a
diagram rather than adding or rerouting real edges.

- Pin a node or subgraph above another, as the key is above the first row.  Link it to every node
  in that row; one link leaves the others free to rank beside it.
- Order siblings, such as the nodes in a row or subgraphs side by side, by chaining them:
  `a ~~~ b ~~~ c`.
- Keep a subgraph's own `direction` working: once real edges cross into it, the engine may ignore
  it, and a chain of invisible links inside the subgraph holds the order instead.
- When two edges cross, try reordering the declarations or chaining the nodes they join before
  changing what the diagram says.

## Skeleton

```mermaid
---
title: Build and release
---
flowchart TB
  subgraph legend["KEY"]
    direction LR
    k1["$ command"]:::cmd ~~~ k2(["effect"]):::effect ~~~ k3[/"person"/]:::human ~~~ k4[("file")]:::data ~~~ k5{"check"}:::check
  end
  legend ~~~ build
  subgraph make["BUILD"]
    build["$ make build"]:::cmd --> built(["the image is built"]):::effect
    built --> test{"$ make test<br/>passing?"}:::check
  end
  subgraph ship["RELEASE"]
    approve[/"a reviewer approves"/]:::human --> tag["$ git tag v1.2"]:::cmd
    tag --> log[("CHANGELOG.md")]:::data
  end
  test -- "yes" --> approve
  test -- "no" --> build
  classDef cmd font-family:monospace,stroke:#88c0d0,stroke-width:2px
  classDef effect font-style:italic,stroke-dasharray:3 3
  classDef human stroke:#ebcb8b,stroke-width:2px
  classDef data stroke:#a3be8c,stroke-width:2px
  classDef check font-family:monospace,stroke:#88c0d0
```

Copy the `classDef` lines as they are.  A font list with commas breaks mermaid's style parsing,
so `monospace` stays on its own.
