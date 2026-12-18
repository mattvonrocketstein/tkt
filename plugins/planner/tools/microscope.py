"""The microscope tool, framed by planner's microscope prompt, its output held to the microscope schema by aql and given
back as data, and the ticket-microscope action, which checks, enriches and renders what it finds."""

import json
import os
import re

from libtkt import harness, log, tkt
from libtkt.harness import AIL, AQL, PrimarySource
from libtkt.urn import Urn

from .. import ENRICH, FIELD, LINE, loads, merged, microscope_schema, present, records, render, with_hints
from . import drop_nulls

__all__ = ["canonical", "microscope", "tend"]

LOG = log("planner.microscope")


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


def _prompt() -> str:
    """The text of planner's prompts/microscope.md."""
    folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")
    with open(os.path.join(folder, "microscope.md"), encoding="utf-8") as f:
        return f.read()


@harness.ReaderTool.declare(
    prompt=_prompt(),
    aql=AQL(retries=2, schema=microscope_schema()),
)
def microscope(reply):
    """The points of a ticket, plan or change: where its text meets files, config, pages and other tickets,
    each by urn, as json records, and the passages elsewhere in it that only record one."""
    return {
        "points": [canonical(drop_nulls(p)) for p in reply.data.get("points") or []],
        "moved": [drop_nulls(m) for m in reply.data.get("moved") or [] if isinstance(m, dict)],
    }


_REQUEST = """Find the points of this ticket. Its microscope_data field already holds these, each of
which fits the schema; keep each one that is still true, correcting it or adding detail where the ticket or the code
supports it, and add the ones missing:

%s

In moved, quote exactly each line or list item of the description that only records a point you
list, and nothing that says more than that."""


def sound(point: dict) -> bool:
    """Whether a point's urns load and what it is at is there."""
    return loads(point) and present(point)


def _valid(points: list):
    """The points that fit the schema and whose urns load, and those that do not; each checked against the schema
    alone only when the whole list fails it."""
    check, dropped = AQL(schema=microscope_schema()), [p for p in points if not sound(p)]
    points = [p for p in points if sound(p)]
    if not points:
        return [], dropped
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


def _enriched(points: list) -> list:
    """The points through each enrichment step in turn."""
    for step in ENRICH:
        points = [step(p) for p in points]
    return points


def _ticket(id: str):
    """A ticket's full id, description and microscope_data; ValueError for an id that names none."""
    if not re.fullmatch(r"[0-9a-f]{4,40}", id or ""):
        raise ValueError("not a ticket id: %r" % id)
    query = "select tkt_uuid, description, %s from ticket where tkt_uuid like '%s%%'" % (FIELD, id)
    rows = json.loads(tkt("sql", "--json", query))
    if len(rows) != 1:
        raise ValueError("no one ticket %s" % id)
    return rows[0]["tkt_uuid"], rows[0]["description"] or "", rows[0].get(FIELD) or ""


def tend(id: str, agent: str = "", write: bool = True) -> dict:
    """The ticket-microscope action on one ticket. Find: the tool asked for its points, given the records its
    microscope_data field holds. Check: the old and new records that fit the schema and whose urns load kept. Enrich:
    each kept point through the enrichment steps. Render: the field written with them, and each passage of the
    description that only records one replaced by a hint pointing to its card."""
    full, description, data = _ticket(id)
    held = records(data)
    LOG.info("read the ticket", extra={"data": {"description_chars": len(description), "records": len(held)}})
    old, dropped = _valid([canonical(p) for p in held])
    LOG.info("asks for its points", extra={"data": {"kept": len(old), "dropped": len(dropped)}})
    found = microscope.run(
        AIL(agent=agent, request=_REQUEST % json.dumps(old, indent=2), source=PrimarySource(kind="ticket", id=full))
    ).data
    LOG.info("found", extra={"data": {"points": len(found["points"]), "moved": len(found["moved"])}})
    new = [p for p in found["points"] if sound(p)]
    points = _enriched(merged([canonical(p) for p in old], new))
    made, left = with_hints(description, found["moved"], points)
    rendered = render(points)
    if write and made != description:
        tkt("edit", full, stdin=made)
    if write and rendered != data:
        tkt("set", full, FIELD, stdin=rendered)
    out = {
        "ticket": full[:10],
        "points": len(points),
        "kept": len(old),
        "dropped": dropped + [p for p in found["points"] if not sound(p)],
        "moved": len(found["moved"]) - len(left),
        "left": left,
        "changed": made != description or rendered != data,
    }
    if not write:
        out["description"], out[FIELD] = made, rendered
    return out
