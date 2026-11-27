# Mapping

> **Not filled in yet.** As `templates/Mapping`, this is the template for the project's
> [Mapping](/wiki?name=Mapping) page: don't fill it in, start the page with
> `tkt wiki copy templates/Mapping Mapping`. On that copy, agents follow the tkt skill's *Mapping*
> section: replace each *Instructions* block with its section, delete this note once none are left, and
> keep *Conventions*.

## Conventions

- **Working notes, not a reference.** The raw map of what has been found while exploring the code; it may be
  messy, partial, and wrong. [System Diagrams](/wiki?name=templates/SystemDiagrams) is the curated picture.
- **Discovered, not designed.** What the code actually contains, as found, with the path or command that shows it.
- **Confidence tags:** *confirmed* (read or ran it), *likely* (inferred), *guess*.
- **Crude diagrams are fine.** A rough mermaid sketch beats none.

## Folders and files

*Instructions:* the directory tree as explored, one line per folder or notable file, noting generated, vendored,
and dead-looking code.

## Entry points

*Instructions:* every way execution starts (binaries, scripts, `main` functions, routes, jobs, hooks, tests).

## Symbols

*Instructions:* the types, functions, tables, config keys, and constants that keep coming up.

| Symbol | Kind | Defined at | What it seems to do |
| --- | --- | --- | --- |
| `example` | function | `src/example.py:42` | *likely:* one line |

## Useful commands

*Instructions:* commands that helped explore (searches, debug flags, state dumps), each with what it shows.

## Dependencies

*Instructions:* external services, design-shaping libraries, and internal modules everything imports.

## Sketches

*Instructions:* rough diagrams made while exploring, newest first, each with a date and its question.

## Unknowns

*Instructions:* what is still unexplored or unexplained, and contradictions between findings.
