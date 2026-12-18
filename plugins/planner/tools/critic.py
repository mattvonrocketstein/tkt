"""The critic: research held to a verdict. Its schema is built from the research parts, with a subject judged, a
verdict on it, what would change that verdict and what follows it, each option compared getting a verdict of its own;
it reads the same refs, and needs both the web and the project."""

import copy
import functools

from libtkt import harness, mcp
from libtkt.harness import AQL

from . import drop_nulls, line
from .researcher import ANSWER, EVIDENCE, OPTIONS, QUESTIONS, research_markdown, schema, with_refs

__all__ = ["CRITIQUE", "VERDICTS", "critic", "critique_markdown"]

_ASK = "Judge what this proposes or points at, and give your verdict on it for us, with evidence."

# a candidate dependency or a candidate design takes the same verdicts
VERDICTS = ["adopt", "adopt-interface", "trial", "assess", "hold", "reject"]

_VERDICT = {
    "enum": VERDICTS,
    "description": "adopt, adopt-interface (its interface or idea, not its code), trial, assess, hold or reject",
}


def _critique():
    options = copy.deepcopy(OPTIONS)
    options["description"] = "the alternatives worth naming, each indexed and judged"
    options["items"]["required"] = options["items"]["required"] + ["verdict"]
    options["items"]["properties"]["verdict"] = _VERDICT
    return schema(
        "Critique",
        ["subject", "verdict", "answer", "evidence"],
        subject=line("what is judged: the dependency, design, claim or plan, named in a few words"),
        verdict=_VERDICT,
        answer=dict(ANSWER, description="why this verdict, first and in brief"),
        options=options,
        evidence=EVIDENCE,
        questions=QUESTIONS,
        unless={
            "type": "array",
            "description": "what would change the verdict, each in a line",
            "items": line("a finding that would change the verdict"),
        },
        next={
            "type": "array",
            "description": "for trial, assess or hold: the steps that follow the verdict, in order, each in a line",
            "items": line("a step: where to try it, what counts as passing, when to judge again, how to back out"),
        },
    )


CRITIQUE = _critique()


def critique_markdown(r: dict) -> str:
    """A critique as markdown: the verdict on its subject, then the research under it, the options with their own
    verdicts, what would change it, and the steps that follow it."""
    research = dict(r, options=[dict(o, name="%(name)s (%(verdict)s)" % o) for o in r.get("options") or []])
    out = ["**%s: %s**" % (r["verdict"], r["subject"]), "", research_markdown(research)]
    if r.get("unless"):
        out += ["", "#### Unless:"] + ["- U%d: %s" % (i, u) for i, u in enumerate(r["unless"], 1)]
    if r.get("next"):
        out += ["", "#### Next:"] + ["- N%d: %s" % (i, n) for i, n in enumerate(r["next"], 1)]
    return "\n".join(out)


@harness.Tool.declare(
    prompt=str(mcp.Urn.make("prompts", "roles/planner/critic")),
    aql=AQL(retries=2, schema=CRITIQUE),
    needs=["harness/web", "project/read"],
    prepare=functools.partial(with_refs, ask=_ASK),
)
def critic(reply):
    """A verdict, adopt to reject, on a dependency, design or claim, with the evidence for it from the web and the
    project, each claim cited, the options compared each with a verdict, and what would change it."""
    return critique_markdown(drop_nulls(reply.data))
