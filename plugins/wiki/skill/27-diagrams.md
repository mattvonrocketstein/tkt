### System diagrams

The wiki's `SystemDiagrams` page is the curated picture of how the system is built: its parts, control
flow, data flow, and lifecycles.

```bash
tkt wiki show SystemDiagrams
```

- **Read it before changing how parts connect.** It is the quickest way to see what a change touches.
- **Keep it current.** A change that alters what a diagram draws updates that diagram in the same
  piece of work. The page draws the system as it is, not as planned.
- **Draw from what is confirmed.** Check the code for any part or arrow before drawing it.
- **Follow the page's *Conventions*** for dialect, size, names, and syntax.
- **Open questions get tickets.** Anything unclear or contradictory found while drawing goes under
  *Open questions*, linked to a ticket; file one for any that has none.
- **No page yet:** offer to start one with `tkt wiki copy templates/SystemDiagrams SystemDiagrams`.
  Don't start it unasked.

When the job is drawing itself (`/tkt diagram`), work in bounded passes: cover the
focus or the most useful gap (a section `tkt wiki template-status SystemDiagrams` lists as left; `tkt wiki template SystemDiagrams --guide`
says what goes there), stop after one or two
diagrams and save, then report what changed, what is missing, and the next focus you suggest.
