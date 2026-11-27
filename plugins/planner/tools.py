"""planner's tools: the touch-points role made a tool, its output held to the touch-points schema by aql and given back
as data, and the ticket-touch-points action, which checks, enriches and renders what it finds."""

import json
import re

from libtkt import mcp, tkt
from libtkt.harness import AIL, AQL, PrimarySource, Tool
from libtkt.urn import Urn

from . import ENRICH, LINE, loads, merged, records, render, touch_points_schema, with_hints, with_section


def drop_nulls(value):
    """The value with every field aql left null taken out, at any depth."""
    if isinstance(value, dict):
        return {k: drop_nulls(v) for k, v in value.items() if v is not None}
    return value


def canonical(point: dict) -> dict:
    """A point with its at and its source's ref each as its urn's canonical text, where it loads; as it is elsewhere.
    A line that is not a line or a range of them becomes its site, when it has none."""
    out = dict(point)
    line = re.sub(r"[Ll](?=\d)", "", str(out.get("line") or "")).replace(" ", "")
    if line and LINE.match(line):
        out["line"] = line
    elif out.get("line") is not None and not out.get("site"):
        out["site"] = out.pop("line")
    try:
        out["at"] = str(Urn.load(out.get("at")))
    except ValueError:
        pass
    source = dict(out.get("source") or {})
    try:
        source["ref"] = str(Urn.load(source.get("ref")))
        out["source"] = source
    except ValueError:
        pass
    return out


@Tool(
    prompt=str(mcp.Primitive.make("prompts", "roles/planner/touch-points")),
    aql=AQL(retries=2, schema=touch_points_schema()),
)
def touch_points(reply):
    """The touch points of a ticket, plan or change: where its text meets files, config, pages and other tickets,
    each by urn, as json records, and the passages elsewhere in it that only record one."""
    return {
        "points": [canonical(drop_nulls(p)) for p in reply.data.get("points") or []],
        "moved": [drop_nulls(m) for m in reply.data.get("moved") or [] if isinstance(m, dict)],
    }


REQUEST = """Find the touch points of this ticket. The ticket's Touch Points section already holds these, each of
which fits the schema; keep each one that is still true, correcting it or adding detail where the ticket or the code
supports it, and add the ones missing:

%s

In moved, quote exactly each line or list item outside the Touch Points section that only records a touch point you
list, and nothing that says more than that."""


def valid(points: list):
    """The points that fit the schema and whose urns load, and those that do not; each checked against the schema
    alone only when the whole list fails it."""
    check, dropped = AQL(schema=touch_points_schema()), [p for p in points if not loads(p)]
    points = [p for p in points if loads(p)]
    try:
        check.run(data={"points": points})
        return list(points), dropped
    except AQL.Exception:
        pass
    kept = []
    for p in points:
        try:
            check.run(data={"points": [p]})
            kept.append(p)
        except AQL.Exception:
            dropped.append(p)
    return kept, dropped


def enriched(points: list) -> list:
    """The points through each enrichment step in turn."""
    for step in ENRICH:
        points = [step(p) for p in points]
    return points


def ticket(id: str):
    """A ticket's full id and description; ValueError for an id that names none."""
    if not re.fullmatch(r"[0-9a-f]{4,40}", id or ""):
        raise ValueError("not a ticket id: %r" % id)
    rows = json.loads(tkt("sql", "--json", "select tkt_uuid, description from ticket where tkt_uuid like '%s%%'" % id))
    if len(rows) != 1:
        raise ValueError("no one ticket %s" % id)
    return rows[0]["tkt_uuid"], rows[0]["description"] or ""


def tend(id: str, agent: str = "", write: bool = True) -> dict:
    """The ticket-touch-points action on one ticket. Find: the tool asked for its touch points, given the records its
    Touch Points section holds. Check: the old and new records that fit the schema and whose urns load kept. Enrich:
    each kept point through the enrichment steps. Render: the section written with them, made at the end when there
    is none, and each passage elsewhere that only records one replaced by a hint pointing there."""
    full, description = ticket(id)
    old, dropped = valid([canonical(p) for p in records(description)])
    found = touch_points.run(
        AIL(agent=agent, request=REQUEST % json.dumps(old, indent=2), source=PrimarySource(kind="ticket", id=full))
    ).data
    new = [p for p in found["points"] if loads(p)]
    points = enriched(merged([canonical(p) for p in old], new))
    made, left = with_hints(description, found["moved"])
    made = with_section(made, render(points))
    if write and made != description:
        tkt("edit", full, stdin=made)
    out = {
        "ticket": full[:10],
        "points": len(points),
        "kept": len(old),
        "dropped": dropped + [p for p in found["points"] if not loads(p)],
        "moved": len(found["moved"]) - len(left),
        "left": left,
        "changed": made != description,
    }
    if not write:
        out["description"] = made
    return out
