"""planner's library, imported as from libtkt import planner: the schema of the microscope tool's output, which aql
checks by shape; see prompts/microscope.md."""

import json
import re

from libtkt import Plugin
from libtkt.urn import Src, Urn, folder_of

plugin = Plugin("planner")

# each kind of contact by its keyword, in the prompt's order, with what it covers
KINDS = {
    "change": "what the text is about",
    "caller": "what uses what changes",
    "contract": "what others depend on",
    "deploy": "what the change needs to show up",
    "test": "what pins the behavior",
    "doc": "what shows the behavior",
    "reference": "what the text leans on",
}
# the role's first kinds, by index, as records written before the keywords hold them
LEGACY = dict(zip(("K%d" % n for n in range(1, 8)), KINDS))
CONFIDENCE = ("confirmed", "likely", "guess")


# a point's line: one line, or a range of them
LINE = re.compile(r"^[1-9][0-9]*(-[1-9][0-9]*)?$")


def text(description: str) -> dict:
    return {"type": "string", "description": description}


def point_schema() -> dict:
    """One point: its source and where it meets the world are urns, and its kind is one the role names; the
    rest may be left out, so a file with no line, or a point with no lineage, still fits."""
    return {
        "type": "object",
        "properties": {
            "source": {
                "type": "object",
                "properties": {
                    "ref": dict(Urn.json_schema(), description="the primary source's urn"),
                    "span": text("the span of its text this point answers"),
                },
                "required": ["ref"],
            },
            "at": dict(Urn.json_schema(), description="where it meets the world"),
            "line": dict(text("a line, or a range of lines, within at: 12 or 12-20"), pattern=LINE.pattern),
            "site": text("a looser hint within at: a class, function or module name"),
            "kind": {
                "type": "string",
                "enum": list(KINDS),
                "description": "; ".join("%s (%s)" % kv for kv in KINDS.items()),
            },
            "via": text("the command, query or role output that found it, as run"),
            "as_of": text("the version it was read at"),
            "confidence": {"type": "string", "enum": list(CONFIDENCE)},
            "note": text("what touches and why it matters"),
        },
        "required": ["source", "at", "kind"],
    }


def microscope_schema() -> dict:
    """The role's output as an aql schema: its points, and the passages elsewhere in the source that only record
    one, each quoted exactly so it can be moved."""
    moved = {
        "type": "object",
        "properties": {
            "section": text("the heading of the section it is in"),
            "text": text("the passage, quoted exactly as the source has it, a whole line or list item"),
        },
        "required": ["text"],
    }
    return {
        "type": "object",
        "title": "Microscope",
        "properties": {
            "points": {"type": "array", "items": point_schema(), "description": "the points"},
            "moved": {
                "type": "array",
                "items": moved,
                "description": "passages in the source that only record a point now listed",
            },
        },
        "required": ["points"],
    }


def display_schema() -> dict:
    """The schema the page draws the records by, read-only: the points, each urn a plain string. The web
    folder's microscope.schema.json is this, written out."""
    item = point_schema()
    plain = lambda s: {"type": "string", "description": s.get("description", "")}  # noqa: E731
    item["properties"]["at"] = plain(item["properties"]["at"])
    ref = item["properties"]["source"]["properties"]["ref"]
    item["properties"]["source"]["properties"]["ref"] = plain(ref)
    return {"type": "array", "title": HEADING, "items": item}


HEADING = "Microscope"
# the ticket field planner owns, declared in its tkt.json
FIELD = "microscope_data"
HINT = "See [Microscope](#microscope) for details."


def records(data: str) -> list:
    """The records a microscope_data value holds, each an object; none when it is empty or not a json list."""
    try:
        found = json.loads(data) if data else []
    except ValueError:
        return []
    found = [r for r in found if isinstance(r, dict)] if isinstance(found, list) else []
    return [dict(r, kind=LEGACY[r["kind"]]) if r.get("kind") in LEGACY else r for r in found]


def places(points: list) -> set:
    """What a passage may name to record a point: each point's at, and the last segment of its path."""
    out = set()
    for p in points:
        at = p.get("at")
        at = str((at or {}).get("urn") if isinstance(at, dict) else at or "")
        out |= {at, re.split(r"[:/]", at.split("#")[0])[-1]} if at else set()
    return {n for n in out if len(n) >= 3}


def fenced(text: str) -> set:
    """The indexes of the lines inside a code fence, its own fence lines among them."""
    from libtkt import markdown

    out, fence = set(), None
    for i, line in enumerate(text.split("\n")):
        f = markdown.FENCE.match(line)
        if f or fence:
            out.add(i)
        if f:
            fence = None if fence == f.group(1) else fence or f.group(1)
    return out


def hinted(text: str, at: int) -> bool:
    """Whether the hint is already in the section that line at is in, from its heading to the next of any level."""
    from libtkt import markdown

    heads = [h[0] for h in markdown.headings(text)]
    start = max((i for i in heads if i <= at), default=0)
    end = min((i for i in heads if i > at), default=None)
    skip = fenced(text)
    return any(line.strip() == HINT and i not in skip for i, line in enumerate(text.split("\n")[:end]) if i >= start)


def without(text: str, at: int, count: int) -> str:
    """The text less count lines from line at, and less one of the blank lines that then meet."""
    lines = text.split("\n")
    before, after = lines[:at], lines[at + count :]
    if before and after and not before[-1].strip() and not after[0].strip():
        after = after[1:]
    return "\n".join(before + after)


def with_hints(description: str, moved: list, points: list = ()):
    """The description with each moved passage replaced by the hint, or taken out when its section has the hint, and
    the passages left in place: those not found exactly once as whole lines, those in a code fence, and those that
    name no point's place."""
    left, named = [], places(points)
    for m in moved:
        passage = str(m.get("text") or "").strip()
        whole = re.compile(r"^[ \t]*%s[ \t]*$" % re.escape(passage), re.M)
        found = whole.findall(description) if passage and HINT not in passage else []
        at = len(found) == 1 and description[: whole.search(description).start()].count("\n")
        if len(found) != 1 or at in fenced(description) or not any(n in passage for n in named):
            left.append(m)
            continue
        if hinted(description, at):
            description = without(description, at, passage.count("\n") + 1)
        else:
            description = whole.sub(lambda _: HINT, description, count=1)
    return description, left


def loads(point: dict) -> bool:
    """Whether a point's urns, its at and its source's ref, each load by the grammar; by shape, nothing resolved."""
    try:
        Urn.load(point.get("at"))
        Urn.load((point.get("source") or {}).get("ref"))
    except ValueError:
        return False
    return True


def present(point: dict) -> bool:
    """Whether what a point is at is there: for a file, its provider reads it or lists it as a folder; anything
    else counts as there."""
    u = Urn.load(point.get("at"))
    if not isinstance(u, Src):
        return True
    provider, meta, path = u.parts()
    return u.exists() or folder_of(provider, meta, path.rstrip("/"))


def same_point(point: dict) -> tuple:
    """Which point a record is, as the role says: its at less any ref, its line and its site."""
    at = point.get("at")
    try:
        u = Urn.load(at)
        if isinstance(u, Src):
            u = Src.of(u.provider, u.meta.partition("@")[0], u.path)
        at = str(u.identity)
    except ValueError:
        at = json.dumps(at, sort_keys=True)
    return at, str(point.get("line") or ""), str(point.get("site") or "")


# the action's enrichment steps, each a point to a point, run in turn between the check and the render
ENRICH: list = []


def render(points: list) -> str:
    """The microscope_data value, the last step: the json records, by kind in the prompt's order; the plugin's page
    script draws them."""
    order = {k: i for i, k in enumerate(KINDS)}
    ranked = sorted(points, key=lambda p: order.get(p.get("kind"), len(order)))
    return json.dumps(ranked, indent=2)


def merged(old: list, new: list) -> list:
    """The new points, then each old one no new one is the same point as."""
    seen = {same_point(p) for p in new}
    return list(new) + [p for p in old if same_point(p) not in seen]
