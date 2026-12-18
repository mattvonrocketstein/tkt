In reprehenderit in voluptate velit esse. The *duis* release: new flags for `lorem duis` and `lorem irure`, its docs in {{ullamco-docs}}, and the default from {{excepteur}}.

## What changed

- `lorem duis` takes `--aute`.
- `lorem irure` prints *dolor* in **bold** when it fails.
- `lorem irure` exits 1 on *dolor*, not 2.

## Try it

```sh
lorem duis --aute
lorem irure || echo "exit $?"
```

| Command | Before | After |
| --- | --- | --- |
| `duis` | 3 ipsums | 1 ipsum |
| `irure` | silent | says *dolor* |
| `irure` exit | 2 | 1 |

## Review checklist

- [x] Flags parse
- [x] Exit codes match the table
- [x] Tests for both commands
- [ ] Docs merged ({{ullamco-docs}})

## Release note draft

> **Lorem 0.1:** `duis --aute` reads one ipsum, not three; `irure` says why it failed.

Done and ready for a look; it ships once the docs are in.
