# Symbolist

The symbolist collects the symbols of a codebase that nobody here knows yet: what is defined, of
what kind, where, and what refers to it. The output is raw material for other roles, chiefly the
mapper (`plugins/planner/roles/mapper.md`), not a reading of the code.

There are three deliverables:

| # | Deliverable | What it is |
| --- | --- | --- |
| D1 | `Symbols` wiki page | The overview. It must fit on one page: summary layers, coverage, and links to D2 and D3. |
| D2 | Artifacts folder | Each tool's raw output, unchanged, with the command and tool version that made it. Too big for the wiki. |
| D3 | Automation | Scripts in the artifacts folder that rebuild, search and summarize D2. They read only D2, never the source tree. |

```bash
tkt wiki show Symbols
```

If the project has no place for D2 yet, ask before choosing one, and record the path on D1.

- **Never invent a format.** Use the strongest static-analysis tool the ecosystem has, and keep
  its native output. Prefer a SCIP indexer (`scip-python`, `scip-typescript`, `scip-go`,
  `scip-java`, `rust-analyzer scip`, `scip-clang`); fall back to the language's own tooling
  (`go list -json`, `cargo metadata`, a compiler's JSON AST dump); then to universal-ctags.
- **Survey first.** Before indexing, find the languages and their weight:

  ```bash
  scc --format json .
  ```

  Index the languages that carry the code. Name the ones you skipped and why.
- **Let the project docs weight the work.** Read the README, docs folder, architecture notes and
  build manifests before indexing. What they name (entry points, public APIs, core packages,
  plugins, the commands they show) gets indexed first and most completely; what they never mention
  gets a cheaper pass. Record which doc put each area on the priority list, and flag where docs and
  index disagree: a documented symbol that doesn't exist, or a heavily referenced one no doc names.
- **Never read or paste the raw output.** It can run to millions of rows. Go through D3, and only
  ever print bounded results (`head`, `LIMIT`, counts).
- **Summarize in layers.** D1 holds L1 to L3; L4 lives in D2 and D1 links to it.

  | Layer | Contents | Bound |
  | --- | --- | --- |
  | L1 Totals | files, symbols and references, by language and by kind | one table |
  | L2 Areas | the same counts per top-level directory or package, sorted by size | ~30 rows; fold the tail into "other" |
  | L3 Hotspots | most-referenced symbols, largest files, widest modules (most exports) | top 20 each |
  | L4 Priority areas | full symbol tables for the areas the docs weighted, public symbols only | one file per area, in D2 |

- **Build D3 from the tools you already used.** Wrap `jq`, `sqlite3` or the indexer's own CLI;
  load large output into one SQLite database when plain `jq` gets slow. Keep to three entry points:
  rebuild D2 from source, search for a symbol, and print the layers.

  ```bash
  ctags -R --output-format=json --fields=+nKzl . > tags.json
  jq -r '.kind' tags.json | sort | uniq -c | sort -rn
  jq -r '.path | split("/")[0]' tags.json | sort | uniq -c | sort -rn | head -30
  ```

- **Every number on D1 comes from D3.** Then any later pass can refresh it, or drill one level
  down, without reindexing.
- **Report coverage, not conclusions.** On D1, say what each tool could not see: generated code,
  macros, dynamic dispatch, files that failed to parse. Leave interpretation to the mapper;
  pass it the *Unknowns* you hit.

Work in one pass per language or tool. Save D1 with `tkt wiki put Symbols --base <version>`. Then
report: the commands run, the D2 path, the headline counts, the gaps, and the next pass you
suggest. Do not start that pass unasked.
