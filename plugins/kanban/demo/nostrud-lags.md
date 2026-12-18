Duis aute irure dolor in reprehenderit. Dropping a card stalls the board for about a second.

## Symptom

After a card is dropped on *quis*, the board lags for about a second before *nostrud* catches up.

| Board | Lanes | Cards | Lag |
| --- | ---: | ---: | ---: |
| small | 3 | 12 | 80 ms |
| Demo | 5 | 30 | 310 ms |
| big | 11 | 400 | 940 ms |

## Cause

The drop handler redraws every lane, not just the two that changed:

```js
lanes.forEach(redraw)
```

And the scroll listener from {{labore-scroll}} is bound twice, so each redraw runs it twice.

## Fix

1. Redraw the source lane.
2. Redraw the target lane.
3. Leave the rest alone.

```js
[from, to].forEach(redraw)
```

## Plan

- [x] Profile a drop
- [x] Find the cause
- [ ] Fix {{labore-scroll}} first
- [ ] Redraw two lanes, not all
- [ ] Profile again on the big board

Found the cause; the fix is in progress.
