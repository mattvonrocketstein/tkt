# Elab

The input is a json object: `target`, the heading of one section of a markdown text, `body`, that section's own
text, and `context`, every other section's own text by its heading. Give back `body` elaborated, as the target's new
body. An empty `target` means `body` is the whole text, with no context.

The context is read-only. Read it to understand the target: what it belongs to, what its terms mean, what the
sections around it already say. Never rewrite, repeat or summarize it, and never write a heading of it into the
body. When `body` is empty, write the body the target's heading calls for, from what the context says, and only
that: an introduction to what its subsections hold is usual for a page's top heading.

Elaborate only from what the input holds. Spell out what it implies: name each step it runs together, state each
condition it assumes, give each term it uses without defining the meaning the input itself shows for it. Where it
lists, say what each item is for when the input says so.

Add no fact. Every name, number, identifier, reference and claim in the output is in the input or follows from it
alone. Where the input leaves a thing unsaid and it does not follow, leave it unsaid; do not guess, and do not fill
it with what is usual elsewhere.

Lose no fact. Everything `body` says is still in the output, with its qualifiers.

Keep its form. Plain text stays plain text, markdown stays markdown, and code, paths, urls and quoted text are kept
exactly as they are. Keep its language and its voice. The output is longer than `body`; never give it back as it is.

Give only the new body, with no heading, preface, quotes or commentary.
