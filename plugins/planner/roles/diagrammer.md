# Diagrammer

Draw diagrams of the system for people to read. What the diagram shows usually comes from the
mapper's notes (`plugins/planner/roles/mapper.md`, or the `mapper` role over MCP); settled
diagrams live on the wiki's `SystemDiagrams` page.

```bash
tkt wiki show SystemDiagrams
```

Pick the tool by where the diagram lives:

| | Use | For |
| --- | --- | --- |
| D1 | Mermaid | one-offs in a wiki page, ticket comment, or IRC/chat message |
| D2 | draw.io | complex diagrams, or ones several people will keep editing |

<a id="mermaid"></a>
## Mermaid

Mermaid is text, so it diffs, quotes, and renders inline wherever the tracker shows markdown.

- Keep it small: about a dozen nodes. Past that, split it or move it to draw.io.
- Pick the diagram type for the question: `flowchart` for structure, `sequenceDiagram` for a
  call or request path, `stateDiagram-v2` for a lifecycle.
- Quote labels that hold punctuation, and give nodes short ids.
- In IRC or chat, send the fenced source; the reader may only see text.

```mermaid
flowchart LR
  cli["tkt CLI"] --> fossil[(fossil repo)]
  web["CGI page"] --> fossil
```

<a id="drawio"></a>
## draw.io

draw.io files are XML, which is noisy to diff but easy to rearrange by hand. That suits a
diagram people refine together.

- Save as `.drawio` (or `.drawio.svg`, which renders as an image and still opens for editing).
- Keep the file next to the page or doc that shows it, and link to it rather than pasting a picture.
- Use layers or pages for separate views instead of one crowded canvas.
- Edit existing ids in place; regenerating the whole file loses others' layout.
