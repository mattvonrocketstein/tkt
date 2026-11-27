"""planner's library, imported as from libtkt import planner: the schema of the touch-points role's output, which aql
checks by shape; see roles/touch-points.md."""

import json
import re

from libtkt import Plugin
from libtkt.urn import Src, Urn

plugin = Plugin("planner")

# each kind of contact by its keyword, in the role's order, with what it covers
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


def touch_point() -> dict:
    """One touch point: its source and where it meets the world are urns, and its kind is one the role names; the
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


def touch_points_schema() -> dict:
    """The role's output as an aql schema: its touch points, and the passages elsewhere in the source that only record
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
        "title": "TouchPoints",
        "properties": {
            "points": {"type": "array", "items": touch_point(), "description": "the touch points"},
            "moved": {
                "type": "array",
                "items": moved,
                "description": "passages outside the Touch Points section that only record a touch point now listed",
            },
        },
        "required": ["points"],
    }


def display_schema() -> dict:
    """The schema the page draws the records by, read-only: the touch points, each urn a plain string. The web
    folder's touch-points.schema.json is this, written out."""
    item = touch_point()
    plain = lambda s: {"type": "string", "description": s.get("description", "")}  # noqa: E731
    item["properties"]["at"] = plain(item["properties"]["at"])
    ref = item["properties"]["source"]["properties"]["ref"]
    item["properties"]["source"]["properties"]["ref"] = plain(ref)
    return {"type": "array", "title": HEADING, "items": item}


HEADING = "Touch Points"
ANCHOR = "touch-points"
HINT = "See [Touch Points](#%s) for details." % ANCHOR
SECTION = re.compile(
    r'(?:^<a id="%s"></a>\n)?^## %s[ \t]*\n.*?(?=^(?:<a id="[^"]*"></a>\n)?## |\Z)' % (ANCHOR, HEADING), re.M | re.S
)
RECORDS = re.compile(r"^```json\n(.*?)^```", re.M | re.S)


def section(description: str) -> str:
    """The Touch Points section of a description, its anchor and heading included; empty when it has none."""
    m = SECTION.search(description)
    return m.group(0) if m else ""


def records(description: str) -> list:
    """The records the Touch Points section holds in its json block, each an object; none when it has none."""
    m = RECORDS.search(section(description))
    try:
        found = json.loads(m.group(1)) if m else []
    except ValueError:
        return []
    found = [r for r in found if isinstance(r, dict)] if isinstance(found, list) else []
    return [dict(r, kind=LEGACY[r["kind"]]) if r.get("kind") in LEGACY else r for r in found]


def with_section(description: str, body: str) -> str:
    """The description with its Touch Points section holding body, in place, or added at its end."""
    made = '<a id="%s"></a>\n## %s\n\n%s\n\n' % (ANCHOR, HEADING, body.strip())
    if SECTION.search(description):
        return SECTION.sub(lambda _: made, description, count=1).rstrip() + "\n"
    return description.rstrip() + "\n\n" + made.rstrip() + "\n"


def with_hints(description: str, moved: list):
    """The description with each moved passage outside the Touch Points section replaced by the hint, and the passages
    left in place: those not found exactly once as whole lines, or found only in that section."""
    own = section(description)
    head, _, tail = description.partition(own) if own else (description, "", "")
    left = []
    for m in moved:
        passage = str(m.get("text") or "").strip()
        rest = head + "\0" + tail
        whole = re.compile(r"^[ \t]*%s[ \t]*$" % re.escape(passage), re.M)
        if not passage or HINT in passage or len(whole.findall(rest)) != 1:
            left.append(m)
            continue
        rest = whole.sub(lambda _: HINT, rest, count=1)
        head, _, tail = rest.partition("\0")
    return (head + own + tail if own else head), left


def loads(point: dict) -> bool:
    """Whether a point's urns, its at and its source's ref, each load by the grammar; by shape, nothing resolved."""
    try:
        Urn.load(point.get("at"))
        Urn.load((point.get("source") or {}).get("ref"))
    except ValueError:
        return False
    return True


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
    """The Touch Points section's body, the last step: the json records alone, by kind in the role's order; the
    plugin's page script draws them."""
    order = {k: i for i, k in enumerate(KINDS)}
    ranked = sorted(points, key=lambda p: order.get(p.get("kind"), len(order)))
    return "```json\n%s\n```" % json.dumps(ranked, indent=2)


def merged(old: list, new: list) -> list:
    """The new points, then each old one no new one is the same point as."""
    seen = {same_point(p) for p in new}
    return list(new) + [p for p in old if same_point(p) not in seen]
