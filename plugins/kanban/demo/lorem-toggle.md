Lorem ipsum dolor sit amet, consectetur adipiscing elit. The *lorem* toggle should flip between **ipsum** and **dolor** without a reload. Part of {{enim-veniam}}.

## Wanted

- A toggle in the `lorem` toolbar, off by default.
- Its state survives a reload.
- Keyboard: <kbd>Alt</kbd>+<kbd>L</kbd> flips it.
- Screen readers hear *ipsum on* or *ipsum off*.

## Sketch

```text
┌ lorem ───────────────────────────────┐
│ [≡]  ipsum ◉━━○ dolor      [?] [⚙]   │
└──────────────────────────────────────┘
```

## Plan

1. Ipsum half: draw the toggle.
2. Dolor half: remember the choice.

```js
const key = "lorem.toggle";
toggle.checked = localStorage.getItem(key) === "dolor";
toggle.onchange = () => localStorage.setItem(key, toggle.checked ? "dolor" : "ipsum");
```

## Blocked

The toggle's label wraps on narrow screens, the same bug as {{adipiscing-wraps}}; waiting on that fix before styling it.

Update: I've started on this. It's wired up on branch `demo/lorem`, and the first half works already; the dolor part is still to do.

| Half | State |
| --- | --- |
| ipsum | done |
| dolor | to do |
