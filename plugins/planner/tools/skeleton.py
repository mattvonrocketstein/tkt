"""The skeleton role made a tool, which renders one structured design."""

from libtkt import harness, mcp
from libtkt.harness import AQL

from . import line

__all__ = ["FENCE", "skeleton"]

FENCE = {"pseudocode": "text", "mermaid": "mermaid"}


@harness.Tool.declare(
    prompt=str(mcp.Urn.make("prompts", "roles/planner/skeleton")),
    aql=AQL(
        retries=2,
        schema={
            "type": "object",
            "required": ["format", "skeleton"],
            "properties": {
                "format": {"enum": ["pseudocode", "bullets", "mermaid"]},
                "skeleton": {
                    "type": "string",
                    "minLength": 1,
                    "description": "The skeleton's source alone, in the format named, with no fence.",
                },
                "assumptions": {
                    "type": "array",
                    "items": line("an inferred detail"),
                    "description": "what was inferred",
                },
            },
        },
    ),
)
def skeleton(reply):
    """One structured design of what is asked: an algorithmic skeleton, pseudocode, state machine or outline, as
    fenced pseudocode, a bullet list, or mermaid."""
    d = reply.data
    body = d["skeleton"].strip()
    out = [body] if d["format"] == "bullets" else ["```%s" % FENCE[d["format"]], body, "```"]
    if d.get("assumptions"):
        out += ["", "#### Assumptions:"] + ["- %s" % a for a in d["assumptions"]]
    return "\n".join(out)
