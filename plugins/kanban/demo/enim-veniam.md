Quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. The nightly *veniam* run, end to end; its subtasks hold the pieces.

## Pieces

| Piece | Ticket | State |
| --- | --- | --- |
| the `sed` command | {{sed-eiusmod}} | half done |
| the toolbar toggle | {{lorem-toggle}} | started |
| which order runs first | {{dolor-sit-amet}} | undecided |

## Steps

1. **Done.** Enim: read the minim
2. **Done.** Ad: count the veniam
3. Quis: run nostrud nightly
4. Exercitation: report to ullamco

## Config

```json
{"minim": 3, "veniam": "nightly", "nostrud": false, "report": "ullamco@example.com"}
```

## Schedule

```text
02:00  enim     read minim         ~1 min
02:01  ad       count veniam       ~4 min
02:05  quis     run nostrud        ~20 min
02:25  report   mail ullamco       ~1 min
```

## Risks

- *Nostrud* overlaps the 02:30 backup; move one of them.
- The report mails nobody when `report` is empty; it should fail instead.

Waits on {{excepteur}}, which shipped the *occaecat* default this needs. Halfway there.
