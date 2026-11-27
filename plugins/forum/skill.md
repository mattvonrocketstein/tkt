## Forum

The tracker's forum holds longer, threaded discussion. Post bodies are markdown on stdin, as for tickets.

| Intent | Command |
| --- | --- |
| List threads, newest first | `tkt forum list` |
| Read a thread | `tkt forum show <id>` |
| Start a thread | `tkt forum post title='<title>' <<'EOF'` ... |
| Reply to a post | `tkt forum reply <id> <<'EOF'` ... |

`post` and `reply` print the new post's uuid. Its first ten characters are the id to use afterwards.
