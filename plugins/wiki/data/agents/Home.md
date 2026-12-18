# Agent Home

Start here. This page is maintained by `tkt` and rewritten by `tkt init`, so do not edit it: put project
knowledge in the pages it links to.

## Pages

| Page | Template | What it holds | Kept current by |
| --- | --- | --- | --- |
| [System Diagrams](/wiki?name=SystemDiagrams) | [template](/wiki?name=templates/SystemDiagrams) | how the system is built: parts, control flow, data flow, lifecycles | whoever changes what it draws |
| [Lexicon](/wiki?name=Lexicon) | [template](/wiki?name=templates/Lexicon) | the project's vocabulary: domain and system terms, abbreviations, words to avoid | whoever introduces or renames a term |
| [Style](/wiki?name=Style) | [template](/wiki?name=templates/Style) | how code, tests, commits, and prose are written here | whoever changes the practice or its tools |
| [Workflows](/wiki?name=Workflows) | [template](/wiki?name=templates/Workflows) | the commands for setup, build, run, test, release, and recovery | whoever changes a command |
| [Formatting Help](/uv/help/formatting.md) | | markdown, links, highlighting, and diagrams on this tracker | `tkt`; read only |
| [Wiki Pages](/w) | | every wiki page, filterable by prefix: [agents](/w#prefix=agents), [templates](/w#prefix=templates) | |

The Page link is the project's own page; the Template link is what it starts from. A page that does not
exist has not been created from its template yet:

```bash
tkt wiki template-clone Lexicon
```

## Standing rules

- **Read before you change.** Read the pages above that touch your task before starting it.
- **Keep pages current.** Update a page in the same change that makes it wrong. A stale page is worse
  than none.
- **Sources, in order of trust:** the code, then the docs and these pages, then tickets. Where they
  disagree, follow the code and file a ticket about the mismatch.
- **Describe what exists.** Planned work lives in tickets, not in these pages.
- **Link, don't repeat.** Link tickets as `[](<hash>)` and other pages by name instead of copying them.
  Name code paths in backticks.
- **Keep the headings.** A page's section headings are its structure; keep them even when a section is
  short.

## Template pages

`tkt wiki template-status` lists the sections not filled in yet: those still empty or as the template left
them. Fill each following the template's guide. Keep everything else, including *Conventions*: those rules
hold for every later edit.

```bash
tkt wiki template-status Lexicon
tkt wiki template Lexicon --guide
```
