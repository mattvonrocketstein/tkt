Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum? Sort each lane by severity, most severe on top.

## Sort order

| Severity | Magna | Aliqua |
| --- | --- | --- |
| Critical | first | first |
| Severe | second | second |
| Important | third | third |
| Minor | last | wherever |

## Depends on

| Ticket | Gives us | State |
| --- | --- | --- |
| {{cillum-order}} | a stable value sort | closed |
| {{adipiscing-wraps}} | labels that fit the column | open |

## Sketch

```python
RANK = {"Critical": 0, "Severe": 1, "Important": 2, "Minor": 3}
cards.sort(key=lambda c: (RANK.get(c.severity, 9), c.cupidatat, c.proident))
```

## Open points

- Ties sort by *cupidatat*, then by *proident*.
- Does `culpa` count as a severity? Probably not.
- Should a lane remember a drag that breaks the order? Leaning no.

---

*Officia deserunt mollit anim.*
