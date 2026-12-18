<a id="module"></a>

# Module

> **Not filled in yet.** As `templates/Module`, this is the template for one module's page: don't fill it in,
> start a page with `tkt wiki copy templates/Module <page>`. On that copy, replace each *Instructions* block
> with its section, delete this note once none are left, and keep *Conventions*.

<a id="conventions"></a>

## Conventions

- **One module per page.** A package, plugin, or file group with one job; link out to its neighbours' pages.
- **Discovered, not designed.** What the code contains, with the path or command that shows it.
- **Confidence tags:** *confirmed* (read or ran it), *likely* (inferred), *guess*.
- **Feeds the [Mapping](/wiki?name=Mapping).** Settled findings move there or to the Lexicon.

<a id="m1"></a><a id="m1-purpose"></a>

## Purpose

**M1.** *Instructions:* what the module is for, in two or three lines, and who calls it.

<a id="m2"></a><a id="m2-location"></a>

## Location

**M2.** *Instructions:* its folders and files, one line each, noting generated and vendored code.

<a id="m3"></a><a id="m3-interface"></a>

## Interface

**M3.** *Instructions:* what it exposes: commands, routes, functions, classes, config keys, events.

| Name | Kind | Defined at | What it does |
| --- | --- | --- | --- |
| `example` | function | `src/example.py:42` | *likely:* one line |

<a id="m4"></a><a id="m4-data"></a>

## Data

**M4.** *Instructions:* the tables, files, and in-memory shapes it reads or writes.

<a id="m5"></a><a id="m5-dependencies"></a>

## Dependencies

**M5.** *Instructions:* the modules and external services it uses, and the modules that use it.

<a id="m6"></a><a id="m6-tests"></a>

## Tests

**M6.** *Instructions:* the tests and demos that cover it, with the command that runs them.

<a id="m7"></a><a id="m7-unknowns"></a>

## Unknowns

**M7.** *Instructions:* what is still unexplained, and contradictions between findings.
