"""kanban's library, imported as from libtkt import kanban: the boards the merged config gives and the tickets their
lanes find."""

import os
import re

from libtkt import Plugin, config, tkt  # noqa: F401
from libtkt.schema import sql  # noqa: F401
from libtkt.urn import Urn

NAME = os.environ.get("TKT_PLUGIN_NAME") or "kanban"
plugin = Plugin("kanban")
TICKET = "[0-9a-f]{4,40}"


class Board(Urn, kind="kanban"):
    """A board, urn:tkt:kanban:<board>."""

    noun_given = "kanban board"

    @property
    def board(self) -> str:
        return self.id

    def resolve(self) -> str:
        return tkt("kanban", "show", self.board, "--fmt", "json")


def boards():
    """The merged config's boards, by name; tkt does the merging. A board with a when query shows only while it finds a row."""
    found = config("plugins.%s.boards" % NAME) or {}
    return {name: board for name, board in found.items() if isinstance(board, dict) and board_live(board)}


def board_live(board):
    """Whether a board shows: always without a when query, else only while that query finds a row, and not when it fails."""
    when = board.get("when")
    if not when:
        return True
    try:
        return bool(sql(str(when)))
    except (RuntimeError, ValueError):
        return False


def lane_query(lane):
    """The sql that finds a lane's tickets: its own query, else one for its statuses, newest first; None for neither."""
    if lane.get("query"):
        return lane["query"]
    if lane.get("status"):
        names = ", ".join("'%s'" % str(s).replace("'", "''") for s in lane["status"])
        return "select tkt_uuid, title, tags from ticket where status in (%s) order by tkt_mtime desc limit 50" % names
    return None


def lane_rows(lane):
    """A lane's tickets, one row each with a tkt_uuid, and what went wrong when its query failed; tkt runs the query read-only."""
    query = lane_query(lane)
    if not query:
        return [], None
    try:
        rows = sql(query)
    except (RuntimeError, ValueError) as e:
        return [], str(e)
    return [r for r in rows if isinstance(r, dict) and r.get("tkt_uuid")], None


def card_fields(uuids):
    """Each ticket's severity and status by its uuid, in one query, since a lane's own query need not select them."""
    ids = sorted({u for u in uuids if u and all(c in "0123456789abcdef" for c in u)})
    if not ids:
        return {}
    try:
        rows = sql(
            "select tkt_uuid, severity, status from ticket where tkt_uuid in (%s)" % ", ".join("'%s'" % u for u in ids)
        )
    except (RuntimeError, ValueError):
        return {}
    return {
        r["tkt_uuid"]: {"severity": r.get("severity") or "", "status": r.get("status") or ""}
        for r in rows
        if isinstance(r, dict)
    }


def card_title(row):
    """The words on a card: its title, else the first other thing the query selected."""
    others = [
        str(v) for k, v in row.items() if k not in ("tkt_uuid", "tags", "severity", "kanban_at") and v not in (None, "")
    ]
    return str(row.get("title") or (others[0] if others else "(untitled)"))


def card_tags(row):
    """A card's tags as one line of words, when its lane's query selected them."""
    return " ".join(str(row.get("tags") or "").split())


def where(board_name, ticket):
    """The first lane of the board whose own rule finds the ticket, with the card's place in it and what it shows; lane is
    None when no lane finds it. Each lane's query runs whole, its order and limit included, so this matches a reload."""
    board = boards().get(board_name) if re.fullmatch("[a-z0-9-]+", board_name) else None
    if board is None:
        raise LookupError("no board %s" % board_name)
    if not re.fullmatch(TICKET, ticket):
        raise ValueError("bad ticket id: %s" % ticket)
    for lane in board.get("lanes") or []:
        query = lane_query(lane)
        if not query:
            continue
        wrapped = (
            "select * from (select row_number() over () - 1 as kanban_at, * from (%s)) where tkt_uuid like '%s%%' limit 1"
            % (query.strip().rstrip(";"), ticket)
        )
        try:
            rows = sql(wrapped)
        except (RuntimeError, ValueError):
            continue
        if rows:
            row = rows[0]
            return {
                "lane": str(lane.get("name") or ""),
                "index": row["kanban_at"],
                "card": {"code": row["tkt_uuid"][:10], "title": card_title(row), "tags": card_tags(row)},
            }
    return {"lane": None}
