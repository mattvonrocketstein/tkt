> **Demo ticket.** This is sample content showing how a ticket renders a diagram. It is not real work; don't pick it up.

## Symptom

An imaginary `widget` service drops orders when the `gadget` queue is full.

## Diagram

```pikchr
W: box "widget" rad 6px fit
   arrow right
Q: cylinder "gadget" "queue" fit
   arrow right
S: box "sprocket" "(worker)" rad 6px fit
   arrow from S.s down 0.4in then left until even with Q then to Q.s "ack" below
```

## Todo

Nothing. This ticket exists to demonstrate formatting.
