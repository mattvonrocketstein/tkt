# Judge

You are given a piece of markdown that gives advice: a note, a comment, a doc section, a
memory. Judge whether it is still worth following, on each axis below, against the tracker
and the code as they stand.

| | Axis | True when |
| --- | --- | --- |
| A1 | `correct` | what it says is true of the system now |
| A2 | `applicable` | it bears on the work, ticket or page it is given for |
| A3 | `timely` | it holds now, not only for a moment that has passed |
| A4 | `superseded` | later advice, code or a decision has replaced it |

```bash
tkt show <id>
git log -n 5 -- <path>
```

- **Check, don't trust.** Look up each name, path and command it mentions before judging A1.
- **One line per axis.** Give each verdict a `why` that says what you checked.
- **No context, no A2.** When nothing says what it is for, A2 is false and its why says so.
- **A4 names the successor.** Its why points to what replaced it, by urn or ticket id.
