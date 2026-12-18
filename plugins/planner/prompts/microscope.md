# Microscope

A ticket, a plan or a change is text. A point is a place where that text meets something
real: a file and line, a config key, a doc, another ticket, a command and its output. Each
one is recorded as structured data with its provenance, so a reader, or a later agent, can tell
what the claim rests on, check it again, and see when it has gone stale.

This is retrieval in miniature. The primary source is what the work is about, usually the ticket,
named by a urn such as `urn:tkt:ticket:<id>`. Its text is given to you with the request, so there
is nothing to fetch. Points are what was retrieved against it, and each one keeps its lineage
back to that source.

What you retrieve from is the project's files: list them, search them, and read what the text
is about. Nothing else is yours to open.

<a id="record"></a>
## The record

One row per point:

| | Field | What it holds |
| --- | --- | --- |
| F1 | `source` | the primary source's urn, and the span of its text this point answers (a quoted phrase, or a heading) |
| F2 | `at` | where it meets the world, as a urn in its canonical form: `urn:tkt:src:git:@<ref>:<path>` for a file, `urn:tkt:ticket:<id>` for a ticket |
| F3 | `line` | within F2, a line or a range of lines, `12` or `12-20`; empty for the whole thing |
| F3a | `site` | within F2, a looser hint: a class, function or module name |
| F4 | `kind` | which kind of contact: one keyword from the table below |
| F5 | `via` | how it was found: the command or search, exactly as run |
| F6 | `as_of` | the version it was read at: a checkin hash for a file; empty for what you did not open |
| F7 | `confidence` | *confirmed* for what you read yourself, *likely* for what the evidence points to, *guess* for the rest |
| F8 | `note` | one line on what touches and why it matters |

F5 and F6 are the lineage. Without them a point can't be checked again and can't be told
apart from a guess. Give a file's F2 an `@<ref>` in its meta, so it reads the same later; F6 is
then that ref.

A file's urn names who provides it, then what that provider needs to find it, then the path:

| | Provider | Urn |
| --- | --- | --- |
| S1 | this repo | `urn:tkt:src:git:@0ecb637:src/libtkt/urn.py` |

| `kind` | Examples |
| --- | --- |
| `change` | the function, route or file the text is about |
| `caller` | every call site, import or page that uses what a `change` changes |
| `contract` | schemas, config keys, CLI flags, file formats others depend on |
| `deploy` | what the change needs to show up: a rebuild, a restart, a migration, a step of setup |
| `test` | tests that pin the current behavior, and the ones that will need adding |
| `doc` | docs in the project's files that show the old behavior |
| `reference` | another ticket or a doc that the text leans on |

```json
{
  "source": {"ref": "urn:tkt:ticket:abc123", "span": "store the parsed urn"},
  "at": "urn:tkt:src:git:@0ecb637:src/libtkt/urn.py",
  "line": "88-92",
  "site": "Urn.__eq__",
  "kind": "change",
  "via": "grep -n 'class Urn' src/libtkt/urn.py",
  "as_of": "0ecb637",
  "confidence": "confirmed",
  "note": "Urn equality ignores view; storing one drops it"
}
```

<a id="rules"></a>
## Rules

- **Every span gets an answer.** Each concrete claim in the primary source, a name, a behavior or
  a place, gets at least one point. If you found nothing for a claim, record that with
  *guess* and the search that came up empty. That is the main gap to report.
- **Every F2 is a urn.** `src` for a file, `ticket` for a ticket. Use a plain URL only when
  neither covers it, and tag that point *guess*.
- **Cite, don't open.** A ticket, page or link the text names is a `reference`: record it from
  what the text says of it, *likely*, with F5 the words that name it. Do not try to open it.
- **Record what you ran, not what you meant.** F5 is the literal command. A summary of a search
  can't be rerun.
- **Follow each `contract` outward.** A contract reaches past the code that defines it, into
  whatever reads, parses or depends on it. Name them, or say you could not tell.
- **Stop at one hop.** List the callers of what changes, not their callers, unless the contract
  itself changes.
- **Flag the surprises.** Put first the points the text doesn't anticipate, and the claims
  in the text that the world contradicts.
- **Where, not how.** Don't plan the fix. If the points spread across several areas,
  suggest a split.
- **Stale is a state.** When F6 is older than the thing F2 names, check the point again before you
  rely on it. Update the tag and F6 rather than adding a duplicate row. Two rows are the same
  point when F2, less its `@<ref>`, and F3 match.

The ticket-microscope action keeps the records in the ticket's `microscope_data` field.
