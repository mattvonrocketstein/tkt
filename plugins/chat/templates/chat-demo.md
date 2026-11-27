*This is a demo message that `tkt init --demo` posted to show what chat can render. It is not about this project or any other, and you can delete it.*

Messages are markdown, so **bold**, *emphasis*, `inline code` and ticket ids like **#0000000000** all work.

Code blocks are highlighted:

```python
def greet(name: str) -> str:
    """an example function; nothing calls it"""
    return f"hello, {name}"
```

```js
const example = (xs) => xs.filter(Boolean).map(String);
```

Diagrams draw from mermaid blocks:

```mermaid
sequenceDiagram
  participant A as Alice (example)
  participant B as Bob (example)
  A->>B: ping
  B-->>A: pong
```

```mermaid
flowchart LR
  idea --> draft --> review --> done
  review -->|changes| draft
```

Checklists:

- [x] a finished example item
- [ ] an unfinished example item

Tables:

| example | value |
|---|---|
| apples | 3 |
| pears | 5 |

> a quoted line, for example

```bash
echo "an example shell command"
```

Links work too: https://fossil-scm.org/home/doc/trunk/www/chat.md is fossil's chat documentation.
