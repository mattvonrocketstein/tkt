"""The diagrammer tool, which renders one mermaid diagram."""

from libtkt import harness
from libtkt.harness import AQL

__all__ = ["MERMAID", "diagrammer"]

MERMAID = (
    "^\\s*(graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(-v2)?|erDiagram|gantt|pie|mindmap|journey"
    "|gitGraph|timeline|quadrantChart|requirementDiagram|C4\\w+|block-beta|architecture-beta)\\b"
)

_PROMPT = (
    "Draw one mermaid diagram of what is asked, from the conversation or the ticket or page it is about. Pick the "
    "diagram type for the question: flowchart for structure, sequenceDiagram for a call or request path, "
    "stateDiagram-v2 for a lifecycle. Keep it small, about a dozen nodes: draw the part that matters most, not "
    "everything. Give nodes short ids, quote labels that hold punctuation, and name things as the text names them."
)


@harness.Tool.declare(
    prompt=_PROMPT,
    aql=AQL(
        retries=2,
        clean=["unfence", "strip"],
        schema={
            "type": "object",
            "required": ["diagram", "caption"],
            "properties": {
                "diagram": {
                    "type": "string",
                    "pattern": MERMAID,
                    "description": "The mermaid source alone: its first line names the diagram type, with no fence and no prose.",
                },
                "caption": {
                    "type": "string",
                    "pattern": '^[^"\\n]+$',
                    "description": "One short line saying what the diagram shows, without double quotes.",
                },
            },
        },
    ),
)
def diagrammer(reply):
    """One mermaid diagram of what is asked, drawn from the conversation or the ticket or page it is about."""
    return '```mermaid\n---\ntitle: "%s"\n---\n%s\n```' % (reply.data["caption"], reply.data["diagram"])
