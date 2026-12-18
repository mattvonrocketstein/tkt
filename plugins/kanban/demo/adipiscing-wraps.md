Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Labels break mid-word on narrow screens; found while sorting for {{magna-severity}}.

## Steps to reproduce

1. Open any *consectetur* page.
2. Narrow the window below 600px.
3. Watch the `adipiscing` label wrap mid-word.

## Expected and actual

| | Expected | Actual |
| --- | --- | --- |
| Wide | one line | one line |
| Narrow | wraps at a space | wraps at `adipis-cing` |
| Print | one line | cut off |

> Tempor incididunt ut labore, says the stylesheet; et dolore, says the browser.

## Cause

```css
.label {
  word-break: break-all;   /* the culprit */
  hyphens: auto;
}
```

## Fix

```css
.label {
  overflow-wrap: anywhere;
  hyphens: manual;
}
```

## Affects

- {{lorem-toggle}}: its toolbar label
- {{magna-severity}}: the severity column

Update: working on it now. Commit `3f2a91c` fixes the tempor half; the labore half still needs doing.
