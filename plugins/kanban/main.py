"""kanban: boards of tickets, as many as the config defines. Its pages are in web.py; these are its commands."""

import sys
from typing import Annotated, Literal

try:
    from libtkt import Plugin, die
except ImportError:
    sys.exit(
        "kanban: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

from libtkt import kanban as lib  # noqa: E402

Fmt = Annotated[Literal["default", "json"], "output format"]

plugin = Plugin(__file__, "boards of tickets, as many as the config defines")


def board(name):
    found = lib.boards().get(name)
    if found is None:
        die("no board %s; tkt kanban list shows them" % name)
    return found


@plugin.command()
def init(*, demo: Annotated[bool, "add the demo tickets that fill every lane of the Demo board"] = False):
    """Set kanban up on this tracker; tkt init runs it, with --demo when given."""
    if demo:
        from demo import seed

        seed()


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
