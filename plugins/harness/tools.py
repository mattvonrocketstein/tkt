"""The harness's tools: each a prompt bound by harness.Tool, its function rendering the data the agent gives."""

from libtkt import mcp

from .aql import AQL
from .tool import Tool

MERMAID = (
    "^\\s*(graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(-v2)?|erDiagram|gantt|pie|mindmap|journey"
    "|gitGraph|timeline|quadrantChart|requirementDiagram|C4\\w+|block-beta|architecture-beta)\\b"
)


@Tool(
    prompt=str(mcp.Primitive.make("prompts", "roles/planner/diagrammer")),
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
