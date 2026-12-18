Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Split out of {{nostrud-lags}}: the same listener misbehaves on scroll.

## What happens

Scrolling the *labore* list to the end jumps back to the top, and the *dolore* header scrolls away with it.

## Steps to reproduce

1. Open a board with 40 or more cards in one lane.
2. Scroll that lane to the bottom.
3. It jumps to the top; the header is gone.

## Log

```text
12:00:01 labore: scroll end=1
12:00:01 labore: reset top=0
12:00:01 labore: reset top=0
12:00:02 dolore: header detached
```

The reset logs twice: the listener is bound twice.

## Suspects

| Suspect | Evidence | Verdict |
| --- | --- | --- |
| the `et` listener | logs twice | likely |
| the sticky header | `position: static` | also broken |
| velit | none | on general principle |

## Fix

```js
lane.removeEventListener("scroll", onScroll);
lane.addEventListener("scroll", onScroll, { passive: true });
```

Fixing this first unblocks {{nostrud-lags}}.
