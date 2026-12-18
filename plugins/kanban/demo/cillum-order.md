Eu fugiat nulla pariatur came out wrong: config values listed in file order, not by value. The sort that {{magna-severity}} builds on.

## Reproduce

```ini
[cillum]
dolore = 2
fugiat = 1
```

```sh
lorem config cillum
```

Expected *fugiat* before *dolore*; got them in file order.

## Cause

```python
items = list(section.items())  # file order
```

## Resolution

```python
items = sorted(section.items(), key=lambda kv: (int(kv[1]), kv[0]))
```

- Sorted by value, then by name.
- Added a test for the value order, not the file order.
- Checked every config in the fixtures:

| Fixture | Keys | Before | After |
| --- | ---: | --- | --- |
| `small.ini` | 2 | wrong | right |
| `ties.ini` | 5 | wrong | right |
| `empty.ini` | 0 | right | right |

Fixed now.
