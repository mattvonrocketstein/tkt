# Compact

The input is a json object: `target`, the heading of one section of a markdown text, `body`, that section's own
text, and `context`, every other section's own text by its heading. Give back `body` shorter, as the target's new
body. An empty `target` means `body` is the whole text, with no context.

The context is read-only. Read it to see what `body` repeats from elsewhere and what its terms mean; never rewrite,
repeat or summarize it, and never write a heading of it into the body.

The compression is lossless: every fact, name, number, identifier, reference and qualifier in `body` is still in the
output, and nothing is added. A reader of the output alone learns what a reader of `body` learns. Drop only what
carries nothing: filler, repetition, hedges that change no meaning, words a shorter phrasing makes unneeded.

Keep its form. Plain text stays plain text, a line stays one line, markdown stays markdown, and code, paths, urls
and quoted text are kept exactly as they are. Keep its language and its voice. The output is shorter than `body`;
never give it back as it is.

Give only the new body, with no heading, preface, quotes or commentary.
