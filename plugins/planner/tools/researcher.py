"""Research as tools: the schema parts every research answer is built from, the run that reads in each urn its source
names, and two tools on them, research_concept, mostly from the web, and research_topic, mostly from the project. Each
embeds its prompt; the critic builds on the same parts."""

import dataclasses

from libtkt import harness
from libtkt.harness import AIL, AQL, Command, PrimarySource

from . import drop_nulls, line

__all__ = [
    "ANSWER",
    "CONCEPT",
    "EVIDENCE",
    "OPTIONS",
    "QUESTIONS",
    "RESEARCH",
    "TOPIC",
    "refs_in",
    "research",
    "research_concept",
    "research_markdown",
    "research_topic",
    "schema",
    "with_refs",
]

CONFIDENCE = ["confirmed", "likely", "guess"]

ANSWER = {"type": "string", "minLength": 1, "description": "the answer to the question, first and in brief"}

EVIDENCE = {
    "type": "array",
    "minItems": 1,
    "description": "every claim the answer rests on, each cited",
    "items": {
        "type": "object",
        "required": ["claim", "cite", "confidence"],
        "properties": {
            "claim": line("what is claimed"),
            "cite": line("the heading of the given text that shows it, or the URL, path or command you read"),
            "confidence": {"enum": CONFIDENCE},
        },
    },
}

QUESTIONS = {
    "type": "array",
    "description": "what is still open",
    "items": {
        "type": "object",
        "required": ["id", "question"],
        "properties": {
            "id": {"type": "string", "pattern": "^Q[0-9]+$", "description": "Q1, Q2, ..."},
            "question": line("the open question"),
            "guess": line("the best guess at its answer"),
        },
    },
}

OPTIONS = {
    "type": "array",
    "description": "the alternatives that do the same, each indexed",
    "items": {
        "type": "object",
        "required": ["id", "name", "fit", "size", "license", "upkeep"],
        "properties": {
            "id": {"type": "string", "pattern": "^A[0-9]+$", "description": "A1, A2, ..."},
            "name": line("the choice's name"),
            "fit": line("how it fits this project"),
            "size": line("its weight: pure, compiled, a service, none"),
            "license": line("its license"),
            "upkeep": line("whether it is maintained"),
        },
    },
}

WHERE = {
    "type": "array",
    "minItems": 1,
    "description": "each place in the project the topic lives, most central first",
    "items": {
        "type": "object",
        "required": ["at", "role"],
        "properties": {
            "at": line("the path with its lines, the urn or the ticket id"),
            "role": line("what part it plays in the topic"),
        },
    },
}


def schema(title: str, required: list, **properties) -> dict:
    """A research schema from its parts: an object titled, with those properties, the required ones named."""
    return {"type": "object", "title": title, "required": list(required), "properties": properties}


RESEARCH = schema("Research", ["answer", "evidence"], answer=ANSWER, evidence=EVIDENCE, questions=QUESTIONS)

CONCEPT = schema(
    "Concept",
    ["what", "answer", "evidence"],
    what=line("what it is, in a sentence"),
    answer=ANSWER,
    evidence=EVIDENCE,
    options=OPTIONS,
    questions=QUESTIONS,
)

TOPIC = schema(
    "Topic", ["answer", "where", "evidence"], answer=ANSWER, where=WHERE, evidence=EVIDENCE, questions=QUESTIONS
)

_CITE = (
    "Cite each claim: a text you were given by its heading, a file by its path and lines, a page by its URL. A claim "
    "with no cite you read is a guess. A lookup that finds nothing is evidence too. Report; make no changes."
)

_CONCEPT_PROMPT = (
    "Research a concept: a library, a tool, a technique, a standard or a term. Say what it is, how it is used and "
    "what else does the same, from its own docs, code and spec on the web before any summary of it. Compare the "
    "alternatives as options when there are any. " + _CITE
)

_TOPIC_PROMPT = (
    "Research a topic of this project: find where it lives in the project's files, tickets and pages, and answer "
    "from what they say. List each place the topic lives, most central first, and what part it plays. When the given "
    "text and the files disagree, the files are what is. " + _CITE
)


def research_markdown(r: dict) -> str:
    """A research answer as markdown: what it is when it says, the answer, where it lives, the options compared, the
    evidence and the open questions."""
    out = (["*%s*" % r["what"], ""] if r.get("what") else []) + [r["answer"]]
    if r.get("where"):
        out += ["", "#### Where:"] + ["- W%d: %s (%s)" % (i, w["at"], w["role"]) for i, w in enumerate(r["where"], 1)]
    if r.get("options"):
        out += ["", "|    | Option | Fit | Size | License | Upkeep |", "|----|----|----|----|----|----|"]
        out += ["| %(id)s | %(name)s | %(fit)s | %(size)s | %(license)s | %(upkeep)s |" % o for o in r["options"]]
    out += ["", "#### Evidence:"]
    out += ["- E%d: %s (%s: %s)" % (i, e["claim"], e["confidence"], e["cite"]) for i, e in enumerate(r["evidence"], 1)]
    if r.get("questions"):
        out += ["", "#### Open questions:"]
        out += [
            "- %s: %s" % (q["id"], q["question"]) + (" (guess: %s)" % q["guess"] if q.get("guess") else "")
            for q in r["questions"]
        ]
    return "\n".join(out)


def refs_in(text: str) -> list:
    """The refs a text names, each !<urn> or bare urn: word once, in order, as a bot line's are read."""
    found = {}
    for word in (text or "").split():
        ref = Command.ref(word)
        if ref is not None:
            found.setdefault(ref.ref, ref)
    return list(found.values())


def with_refs(ail: AIL, ask: str = "Answer the question this asks, with evidence.") -> AIL:
    """The instruction with each urn its source's text names added to its library, and ask when it asks nothing; a
    source the tracker cannot show adds nothing."""
    try:
        text = ail.source.text if ail.source else ""
    except (RuntimeError, ValueError):
        text = ""
    return dataclasses.replace(ail, request=ail.request or ask, library=ail.library + refs_in(text))


def _asking(ask: str):
    return lambda ail: with_refs(ail, ask)


@harness.Tool.declare(
    prompt=_CONCEPT_PROMPT,
    aql=AQL(retries=2, schema=CONCEPT),
    needs=["harness/web"],
    prepare=_asking("Say what the concept this names is, how it is used, and what else does the same."),
)
def research_concept(reply):
    """What a concept is, a library, tool, technique, standard or term, how it is used and what else does the same,
    from the web, each claim cited."""
    return research_markdown(drop_nulls(reply.data))


@harness.Tool.declare(
    prompt=_TOPIC_PROMPT,
    aql=AQL(retries=2, schema=TOPIC),
    needs=["project/read"],
    prepare=_asking("Say where this topic lives in the project and what is known of it."),
)
def research_topic(reply):
    """Where a topic lives in the project, its files, tickets and pages, and what they say of it, each claim
    cited."""
    return research_markdown(drop_nulls(reply.data))


def research(target: str, ask: str = "", agent: str = "", tool: harness.Tool = None) -> dict:
    """A research tool's data, research_topic's by default, for anything a urn names: the urn is the source, a
    section of it by its at, and each urn its text names is read into the library, so the run gets what it points at.
    ValueError for a urn that names nothing."""
    tool = tool or research_topic
    ail = tool.prepare(AIL(agent=agent, request=ask, source=PrimarySource(ref=target)))
    got = tool.query(ail)
    return {"source": ail.source.ref, "refs": [r.ref for r in ail.library], "data": drop_nulls(got.data)}
