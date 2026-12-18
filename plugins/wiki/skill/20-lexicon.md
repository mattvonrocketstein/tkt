### Lexicon

The wiki's `Lexicon` page is the project's vocabulary: the terms it uses, what each means, the
identifier the code spells it with, and the words to avoid. Use it, every time.

```bash
tkt wiki lex
tkt wiki lex-set System board 'a kanban board, its lanes the tickets its queries find' '`kanban`' --base <version>
```

- **Read it first.** Read it before you write a ticket, a commit message, a doc, a wiki page, or
  code that names something, and before you report back to the human.
- **Use its terms.** Name things the way the Lexicon does. When a word you want is under *Avoid*,
  use the replacement it gives.
- **Don't invent terms.** A term that isn't on the page is not yet a term here. Describe the thing in
  plain words, or propose the term to the human; add it to the Lexicon before relying on it elsewhere.
- **Keep it current.** A change that introduces or renames a term updates its entry, following the
  page's *Conventions*. Use `lex-set` / `lex-rm`, not `put`, for an entry: `--base` is the version `lex`
  printed, and each write prints the next one.
- **No page yet:** `tkt wiki lex` fails. Say so to the human and offer to start one with
  `tkt wiki copy templates/Lexicon Lexicon`. Don't start it unasked.
