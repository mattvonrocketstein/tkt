Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua? A decision for {{enim-veniam}}: which pass runs first.

## Questions

1. Should *sit* come before *amet*?
   - If so, which *amet*?
   - If not, does `dolor` still need a default?
2. Is ***consectetur*** still a word?
3. Who else reads the order? {{sed-eiusmod}} does, and waits on this.

## Options

| Option | Ipsum | Dolor | Effort |
| --- | :---: | :---: | ---: |
| A: sit first | yes | no | 2 |
| B: amet first | no | yes | 3 |
| C: neither | no | no | 0 |

### A: sit first

```ini
[order]
first = sit
then = amet
```

Cheap, but *amet* runs on stale data for one pass.

### B: amet first

```ini
[order]
first = amet
then = sit
```

One more pass, and no stale data.

## Leaning

**B**, unless the extra pass costs more than ~2 minutes a night.
