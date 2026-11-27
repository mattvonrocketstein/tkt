# Touch Points

A ticket, a plan or a change is text. A touch point is a place where that text meets something
real: a file and line, a config key, a wiki page, another ticket, a command and its output. Each
one is recorded as structured data with its provenance, so a reader, or a later agent, can tell
what the claim rests on, check it again, and see when it has gone stale.

This is retrieval in miniature. The primary source is what the work is about, usually the ticket
(`PrimarySource` in `plugins/harness/source.py`: a urn such as `urn:tkt:ticket:<id>`, resolved to
its text once). Touch points are what was retrieved against it, and each one keeps its lineage
back to that source.

```bash
tkt show <id>
tkt wiki show Mapping
```

Start from the mapper's notes (`plugins/planner/roles/mapper.md`) and the symbolist's index
(`plugins/planner/roles/symbolist.md`); search the code only for what they don't cover.

<a id="record"></a>
## The record

One row per touch point:

| | Field | What it holds |
| --- | --- | --- |
| F1 | `source` | the primary source's urn, and the span of its text this point answers (a quoted phrase, or a heading) |
| F2 | `at` | where it meets the world, as a urn in its canonical form: `urn:tkt:<kind>:<id>` for the tracker, `urn:tkt:src:<provider>:<meta>:<path>` for a file |
| F3 | `line` | within F2, a line or a range of lines, `12` or `12-20`; empty for the whole thing |
| F3a | `site` | within F2, a looser hint: a class, function or module name |
| F4 | `kind` | which kind of contact: one keyword from the table below |
| F5 | `via` | how it was found: the command, query or role output, exactly as run |
| F6 | `as_of` | the version it was read at: a checkin hash for code, the page version for a wiki page, the ticket's last change |
| F7 | `confidence` | *confirmed*, *likely* or *guess*, as the mapper tags them |
| F8 | `note` | one line on what touches and why it matters |

F5 and F6 are the lineage. Without them a touch point can't be checked again and can't be told
apart from a guess. Give a file's F2 an `@<ref>` in its meta, so it reads the same later; F6 is
then that ref.

A file's urn names who provides it, then what that provider needs to find it, then the path:

| | Provider | Urn |
| --- | --- | --- |
| S1 | this repo | `urn:tkt:src:git:@0ecb637:src/libtkt/urn.py` |
| S2 | a public git host | `urn:tkt:src:github:owner/repo@<ref>:prompts/user-story.md` |
| S3 | a plugin | `urn:tkt:src:plugin:harness:source.py` |

`github:owner/repo@<ref>:<path>` is the short form of S2, and parses to the same urn.

| `kind` | Examples |
| --- | --- |
| `change` | the function, route or file the text is about |
| `caller` | every call site, import or page that uses what a `change` changes |
| `contract` | schemas, `tkt.json` keys, CLI flags, urns, file formats others depend on |
| `deploy` | what the change needs to show up: `tkt init`, a restart, a rebuild (see `AGENTS.md`) |
| `test` | tests that pin the current behavior, and the ones that will need adding |
| `doc` | templates in `docs/`, wiki pages that show the old behavior |
| `reference` | another ticket, a wiki page or an outside doc that the text leans on |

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
  a place, gets at least one touch point. If you found nothing for a claim, record that with
  *guess* and the search that came up empty. That is the main gap to report.
- **Every F2 is a urn.** A tracker kind for a ticket, wiki page, board or prompt; `src` for a
  file. Use a plain URL only when no provider covers it, and tag that point *guess*.
- **Record what you ran, not what you meant.** F5 is the literal command. A summary of a search
  can't be rerun.
- **Follow each `contract` outward.** A contract reaches past this repo, into other plugins, trackers that are
  already initialized, and scripts that parse the output. Name them, or say you could not tell.
- **Stop at one hop.** List the callers of what changes, not their callers, unless the contract
  itself changes.
- **Flag the surprises.** Put first the touch points the text doesn't anticipate, and the claims
  in the text that the world contradicts.
- **Where, not how.** Don't plan the fix. If the touch points spread across several areas,
  suggest a split and point to the `story-split` prompt.
- **Stale is a state.** When F6 is older than the thing F2 names, check the point again before you
  rely on it. Update the tag and F6 rather than adding a duplicate row. Two rows are the same
  point when F2, less its `@<ref>`, and F3 match.

Put the rows on the ticket as a comment: a table grouped by `kind`, in the order above, with the JSON
records in a fenced block under it. Then report: the primary source, the count per kind, the
surprises, the spans that got no answer, and what you could not trace (dynamic dispatch,
names built from strings, other repos).
