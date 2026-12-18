Ut enim ad minim veniam, quis nostrud exercitation ullamco. A `sed` command for the *eiusmod* pass, one of the pieces of {{enim-veniam}}.

## Usage

```sh
lorem sed --eiusmod --tempor=7
lorem sed --veniam
lorem sed --eiusmod --dry-run | less
```

## Options

| Option | Does | Default |
| --- | --- | ---: |
| `--eiusmod` | the eiusmod part first | off |
| `--tempor=N` | waits N ipsums between passes | 3 |
| `--veniam` | only the veniam half | off |
| `--dry-run` | prints the passes, runs none | off |

## Design

### Passes

1. Read the *minim* list.
2. For each entry, run *eiusmod*, then wait `tempor` ipsums.
3. Hand what is left to *veniam*.

### Exit codes

| Code | Means |
| ---: | --- |
| 0 | every pass ran |
| 1 | a pass said *dolor* |
| 2 | bad arguments |

### Open question

Does *ullamco* need a `--laboris` flag? {{dolor-sit-amet}} decides which order the passes take, so this waits on it.

## Plan

- [x] Parse the options
- [x] Veniam half, with tests
- [ ] Eiusmod half
- [ ] Help text, for {{ullamco-docs}}

Progress: the veniam part is done and working; the ullamco part isn't yet. Picking this back up tomorrow.
