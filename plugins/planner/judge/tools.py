"""The judge concern's tool: the judge role made a tool, its verdict held to the schema by aql."""

from libtkt import harness, mcp
from libtkt.harness import AQL

from . import AXES, verdict_schema


@harness.Tool.declare(
    prompt=str(mcp.Urn.make("prompts", "roles/planner/judge")),
    aql=AQL(retries=2, schema=verdict_schema()),
)
def judge(reply):
    """A relevance verdict on a piece of markdown advice: whether it is correct, applicable, timely and superseded,
    each a boolean with a one-line why."""
    out = {k: bool(reply.data.get(k)) for k in AXES}
    out["why"] = {k: v for k, v in (reply.data.get("why") or {}).items() if k in AXES and v}
    return out
