<a id="mapping"></a>

# Mapping

> **Not filled in yet.** As `templates/Mapping`, this is the template for the project's
> [Mapping](/wiki?name=Mapping) page: don't fill it in, start the page with
> `tkt wiki copy templates/Mapping Mapping`. On that copy, agents follow the tkt skill's *Mapping*
> section: replace each *Instructions* block with its section, delete this note once none are left, and
> keep *Conventions*.

<a id="conventions"></a>

## Conventions

- **Working notes, not a reference.** The raw map of what has been found while exploring the code; it may be
  messy, partial, and wrong. [System Diagrams](/wiki?name=templates/SystemDiagrams) is the curated picture.
- **Discovered, not designed.** What the code actually contains, as found, with the path or command that shows it.
- **Confidence tags:** *confirmed* (read or ran it), *likely* (inferred), *guess*.
- **Crude diagrams are fine.** A rough mermaid sketch beats none.
- **Phases in order.** Work P1 to P6; each phase leans on the ones before it. A pass may stop mid-phase.

<a id="p1"></a><a id="p1-layout"></a>

## Layout

**P1.** Where things are and how the project is built.

<a id="p1-1"></a><a id="p1-1-folders-and-files"></a>

### Folders and files

**P1.1** *Instructions:* the directory tree as explored, one line per folder or notable file, noting generated,
vendored, and dead-looking code.

<a id="p1-2"></a><a id="p1-2-project-automation"></a>

### Project automation

**P1.2** *Instructions:* build, test, lint, release and CI: Makefile targets, scripts, workflows, hooks. One line each.

<a id="p1-3"></a><a id="p1-3-docs"></a>

### Docs

**P1.3** *Instructions:* where docs live, which are generated and from what, and which look stale.

<a id="p2"></a><a id="p2-surface"></a>

## Surface

**P2.** How users and other programs reach the code.

<a id="p2-1"></a><a id="p2-1-cli"></a>

### CLI

**P2.1** *Instructions:* commands and subcommands, with flags that change behavior and where each is dispatched.

<a id="p2-2"></a><a id="p2-2-entry-points"></a>

### Entry points

**P2.2** *Instructions:* every other way execution starts (binaries, `main` functions, routes, jobs, hooks, tests).

<a id="p2-3"></a><a id="p2-3-operations"></a>

### Operations

**P2.3** *Instructions:* the user-level things the system does, each traced from its entry point to the code that does it.

<a id="p2-4"></a><a id="p2-4-views"></a>

### Views

**P2.4** *Instructions:* pages, templates and UI components, with the route or command that renders each.

<a id="p2-5"></a><a id="p2-5-api"></a>

### API

**P2.5** *Instructions:* what other programs call: HTTP endpoints, RPC methods, library exports. For each, its
handler, request and response shapes, auth, and whether it is public or internal.

<a id="p3"></a><a id="p3-domain"></a>

## Domain

**P3.** What the code is about and the shapes it works with.

<a id="p3-1"></a><a id="p3-1-concepts"></a>

### Concepts

**P3.1** *Instructions:* the project's own terms and what each means in code; link to the Lexicon once settled.

<a id="p3-2"></a><a id="p3-2-models"></a>

### Models

**P3.2** *Instructions:* persisted entities: tables, schemas, files on disk, and their key fields and relations.

<a id="p3-3"></a><a id="p3-3-data-structures"></a>

### Data structures

**P3.3** *Instructions:* in-memory shapes that carry state between parts: classes, dicts, JSON payloads, configs.

<a id="p3-4"></a><a id="p3-4-grammars"></a>

### Grammars

**P3.4** *Instructions:* formats the code parses or emits: query syntaxes, markup, protocols, file formats, with the parser.

<a id="p4"></a><a id="p4-runtime"></a>

## Runtime

**P4.** What runs, for how long, and alongside what.

<a id="p4-1"></a><a id="p4-1-main-loops"></a>

### Main loops

**P4.1** *Instructions:* long-running loops (servers, watchers, event loops, pollers): what drives each and how it exits.

<a id="p4-2"></a><a id="p4-2-concurrency"></a>

### Concurrency

**P4.2** *Instructions:* processes, threads, async tasks, locks, queues, and shared state; where races could occur.

<a id="p5"></a><a id="p5-index"></a>

## Index

**P5.** Lookups gathered along the way.

<a id="p5-1"></a><a id="p5-1-symbols"></a>

### Symbols

**P5.1** *Instructions:* the types, functions, tables, config keys, and constants that keep coming up.

| Symbol | Kind | Defined at | What it seems to do |
| --- | --- | --- | --- |
| `example` | function | `src/example.py:42` | *likely:* one line |

<a id="p5-2"></a><a id="p5-2-dependencies"></a>

### Dependencies

**P5.2** *Instructions:* external services, design-shaping libraries, and internal modules everything imports.

<a id="p5-3"></a><a id="p5-3-useful-commands"></a>

### Useful commands

**P5.3** *Instructions:* commands that helped explore (searches, debug flags, state dumps), each with what it shows.

<a id="p6"></a><a id="p6-synthesis"></a>

## Synthesis

**P6.** Pictures and open questions.

<a id="p6-1"></a><a id="p6-1-sketches"></a>

### Sketches

**P6.1** *Instructions:* rough diagrams made while exploring, newest first, each with a date and its question.

<a id="p6-2"></a><a id="p6-2-unknowns"></a>

### Unknowns

**P6.2** *Instructions:* what is still unexplored or unexplained, and contradictions between findings.
