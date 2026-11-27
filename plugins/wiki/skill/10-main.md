## Wiki

The tracker's wiki holds the project pages agents keep current. Start every wiki task at
`agents/Home`: it lists the pages and the rules for them.

| Intent | Command |
| --- | --- |
| List pages | `tkt wiki list`, or `tkt wiki list templates` |
| Read a page | `tkt wiki show <page>`; stderr gives its version |
| Write a page | `tkt wiki put <page> --base <version> <<'EOF'` ... |
| Start a page from a template | `tkt wiki copy templates/<Name> <Name>` |
| Retire a page | `tkt wiki rm <page> --base <version>` |
| See a page's versions | `tkt wiki history <page>`; `tkt wiki show <page> --version <v>` reads one |
| Revert the latest write | `tkt wiki undo <page> --base <version>`; the undone version stays in the history |

- Always `show` before `put`, and pass the version it printed as `--base`, so a human's edit made
  in between is never overwritten. When `put` reports the page changed, `show` it again and redo
  the edit on the new text.
- `put` replaces the whole page. Carry forward everything that still holds, including the
  page's *Conventions* section.
- Never write `agents/` pages, which humans own. `--force` exists for when the human asks.
- Use `copy` only from `templates/`. Fill the copy in; leave the template as it is.
