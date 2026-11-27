"""kanban: boards of tickets, as many as the config defines. Its pages are in web.py; these are its commands."""

import json
import sys
from typing import Annotated, Literal

try:
    from libtkt import Plugin, die, note
except ImportError:
    sys.exit(
        "kanban: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

from libtkt import kanban as lib  # noqa: E402

Fmt = Annotated[Literal["default", "json"], "output format"]

plugin = Plugin(__file__, "boards of tickets, as many as the config defines")

# demo tickets that fill every lane of the Demo board; in Open, half show work under way, so Groom Board moves those to WIP
DEMO = [
    (
        "DEMO: lorem ipsum toggle",
        "Open",
        "Feature_Request",
        "Minor",
        "ui",
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit.\n\nUpdate: I've started on this. It's wired up on branch demo/lorem,"
        " and the first half works already; the dolor part is still to do.",
    ),
    (
        "DEMO: consectetur adipiscing wraps badly",
        "Open",
        "Code_Defect",
        "Severe",
        "ui",
        "Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.\n\nUpdate: working on it now. Commit 3f2a91c"
        " fixes the tempor half; the labore half still needs doing.",
    ),
    (
        "DEMO: let sed do eiusmod tempor",
        "Open",
        "Feature_Request",
        "Important",
        "cli",
        "Ut enim ad minim veniam, quis nostrud exercitation ullamco.\n\nProgress: the veniam part is done and working;"
        " the ullamco part isn't yet. Picking this back up tomorrow.",
    ),
    (
        "DEMO: lorem ipsum dolor sit amet",
        "Open",
        "Feature_Request",
        "Minor",
        "devx",
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua?",
    ),
    (
        "DEMO: ut labore et dolore scroll away",
        "Open",
        "Code_Defect",
        "Important",
        "ux",
        "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur.",
    ),
    (
        "DEMO: magna aliqua by its severity",
        "Open",
        "Feature_Request",
        "Minor",
        "ui",
        "Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum?",
    ),
    (
        "DEMO: ut enim ad minim veniam",
        "WIP",
        "Feature_Request",
        "Important",
        "automation",
        "Quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Halfway there.",
    ),
    (
        "DEMO: quis nostrud lags after a drop",
        "WIP",
        "Code_Defect",
        "Critical",
        "ux",
        "Duis aute irure dolor in reprehenderit. Found the cause; the fix is in progress.",
    ),
    (
        "DEMO: document the ullamco laboris",
        "Review",
        "Documentation",
        "Minor",
        "docs",
        "Nisi ut aliquip ex ea commodo consequat. Draft is written and up for review.",
    ),
    (
        "DEMO: duis aute irure dolor",
        "Review",
        "Feature_Request",
        "Important",
        "cli",
        "In reprehenderit in voluptate velit esse. Done and ready for a look.",
    ),
    (
        "DEMO: cillum dolore in config order",
        "Closed",
        "Code_Defect",
        "Severe",
        "tests",
        "Eu fugiat nulla pariatur came out wrong. Fixed now.",
    ),
    (
        "DEMO: excepteur sint occaecat",
        "Closed",
        "Feature_Request",
        "Important",
        "devx",
        "Cupidatat non proident, sunt in culpa qui officia. Shipped.",
    ),
]
NOTE = "\n\n(A demo ticket for the kanban Demo board, added by tkt init --demo; delete it when you like.)\n"


def board(name):
    found = lib.boards().get(name)
    if found is None:
        die("no board %s; tkt kanban list shows them" % name)
    return found


@plugin.command()
def init(*, demo: Annotated[bool, "add the demo tickets that fill every lane of the Demo board"] = False):
    """Set kanban up on this tracker; tkt init runs it, with --demo when given."""
    if not demo:
        return
    try:
        titles = ", ".join("'%s'" % d[0].replace("'", "''") for d in DEMO)
        have = {
            r["title"]
            for r in json.loads(
                lib.tkt("sql", "--json", "select title from ticket where title in (%s)" % titles) or "[]"
            )
        }
        added = 0
        for title, status, kind, severity, subsystem, body in DEMO:
            if title in have:
                continue
            lib.tkt(
                "new",
                "title=" + title,
                "status=" + status,
                "type=" + kind,
                "severity=" + severity,
                "subsystem=" + subsystem,
                "tags=demo kanban",
                stdin=body + NOTE,
            )
            added += 1
        note("demo tickets: added %d, %d were already there" % (added, len(DEMO) - added))
    except (RuntimeError, ValueError) as e:
        note("demo tickets: adding them failed: %s" % e)


@plugin.command(aliases=["ls"], fields=["name", "title", "lanes"])
def list_():
    """The boards showing now: name, title and lanes."""
    return [
        {"name": n, "title": b.get("title") or n, "lanes": [str(l.get("name") or "") for l in b.get("lanes") or []]}
        for n, b in lib.boards().items()
    ]


@plugin.command()
def show(name: str, *, fmt: Fmt = "default"):
    """A board's lanes and the cards each holds, as its page shows them."""
    lanes = []
    for lane in board(name).get("lanes") or []:
        rows, err = lib.lane_rows(lane)
        cards = [{"code": r["tkt_uuid"][:10], "title": lib.card_title(r), "tags": lib.card_tags(r)} for r in rows]
        lanes.append({"name": str(lane.get("name") or ""), "cards": cards, **({"error": err} if err else {})})
    if fmt == "json":
        return {"name": name, "lanes": lanes}
    out = []
    for lane in lanes:
        out.append("%s (%d)%s" % (lane["name"], len(lane["cards"]), ": " + lane["error"] if lane.get("error") else ""))
        out += ["  %s %s%s" % (c["code"], c["title"], "  [%s]" % c["tags"] if c["tags"] else "") for c in lane["cards"]]
    return "\n".join(out) + "\n"


@plugin.command()
def where(name: str, ticket: str):
    """Which lane of a board a ticket belongs in now, by the board's own lane rules."""
    board(name)
    try:
        found = lib.where(name, ticket)
    except (LookupError, ValueError) as e:
        die(str(e))
    return found["lane"] or die("no lane of %s finds %s" % (name, ticket))


if __name__ == "__main__":
    plugin.main()
