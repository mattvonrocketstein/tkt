> **Demo ticket.** This is sample content showing a state diagram in a ticket. It is not real work; don't pick it up.

An imaginary kettle has three states, and a diagram makes the transitions easier to follow than prose.

```pikchr
S0: circle "idle" fit
    arrow right 200% "switch on" above
S1: circle "heating" fit
    arrow right 200% "boils" above
S2: circle "boiling" fit
    arrow from S1.s down 0.4in then left until even with S0 then to S0.s
    text "switch off" below at (S1.s.x - 0.7in, S1.s.y - 0.4in)
    arrow from S2.n up 0.4in then left until even with S0 then to S0.n
    text "switches itself off" above at (S1.n.x, S2.n.y + 0.4in)
```
