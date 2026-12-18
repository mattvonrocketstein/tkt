"""ticket's library, imported as from libtkt import ticket: its comments, urn:tkt:comment:<hash>, each named by the
hash of the ticket change that added it, or a prefix of that hash; and what a ticket's json view adds to a urn's."""

import json
import re

import libtkt
from libtkt.urn import Ticket, Urn

from .fields import CHOICES, FIELDS

HASH = re.compile(r"[0-9a-f]{4,64}")


def rows(query: str) -> list:
    return json.loads(libtkt.tkt("sql", "--json", query) or "[]")


def tickets(ids: list) -> list:
    """The tickets the ids name, each as its short id, its fields and its open blockers, in the order the ids give."""
    ids = [i for i in ids if HASH.fullmatch(i)]
    if not ids:
        return []
    where = " or ".join("tkt_uuid like '%s%%'" % i for i in ids)
    found = rows(
        "select substr(tkt_uuid,1,10) as id, %s, datetime(tkt_mtime) as mtime, blockers from ticket where %s"
        % (", ".join(FIELDS), where)
    )
    held = sorted({b for r in found for b in (r.get("blockers") or "").split() if HASH.fullmatch(b)})
    open_ = {}
    if held:
        where = " or ".join("tkt_uuid like '%s%%'" % b for b in held)
        open_ = {
            r["id"]: r["title"]
            for r in rows(
                "select substr(tkt_uuid,1,10) as id, title from ticket where status <> 'Closed' and (%s)" % where
            )
        }
    for r in found:
        r["blockers"] = [
            {"id": b[:10], "title": open_[b[:10]]} for b in (r.get("blockers") or "").split() if b[:10] in open_
        ]
    order = {i: n for n, i in enumerate(ids)}
    return sorted(
        found, key=lambda r: min((n for i, n in order.items() if r["id"].startswith(i[:10])), default=len(ids))
    )


def choices(have: dict) -> dict:
    """Each choice field's choices: the tracker's list for it, then any value tickets use that the list lacks, then
    the ticket's own."""
    setup = (rows("select value from config where name = 'ticket-common'") or [{}])[0].get("value") or ""
    out = {}
    for f in CHOICES:
        listed = re.search(r"%s_choices\s*\{([^}]*)\}" % f, setup)
        names = listed.group(1).split() if listed else []
        used = [
            r["v"] for r in rows("select distinct %s as v from ticket where %s is not null and %s <> ''" % (f, f, f))
        ]
        for v in used + ([have[f]] if have.get(f) else []):
            if v not in names:
                names.append(v)
        out[f] = names
    return out


def added() -> list:
    """The ticket fields plugins add, as each one's config names them under fields; those the table has."""
    from libtkt import config

    named = {f for c in (config("plugins") or {}).values() if isinstance(c, dict) for f in (c.get("fields") or {})}
    have = {r["name"] for r in rows("select name from pragma_table_info('ticket')")}
    return sorted(f for f in named if f in have and re.fullmatch(r"\w+", f) and f not in FIELDS)


def extras(id: str) -> dict:
    """What a ticket's json view adds to a urn's: its fields, those plugins add among them, its open blockers, and each
    choice field's choices."""
    got = tickets([id.lower()])
    if not got:
        return {}
    fields = {k: got[0].get(k) for k in FIELDS}
    more = added()
    if more:
        own = rows("select %s from ticket where tkt_uuid like '%s%%'" % (", ".join(more), got[0]["id"]))
        fields.update((own or [{}])[0])
    return {"fields": fields, "blockers": got[0]["blockers"], "choices": choices(got[0])}


class Comment(Urn, kind="comment"):
    """A ticket's comment, urn:tkt:comment:<hash>."""

    routes = {"": "/ext/tkt/plugin/ticket/comment/{id}"}
    # every comment with its change, its ticket and who wrote it, which its row and its kind's listing both read
    table = (
        "(select b.uuid as hash, c.tkt_rid as rid, c.tkt_mtime as mtime, c.icomment as text, coalesce(c.login,'') as login,"
        " coalesce(c.actor,'') as actor, substr(t.tkt_uuid,1,10) as ticket, coalesce(t.title,'') as ticket_title"
        " from ticketchng c join ticket t on t.tkt_id=c.tkt_id join blob b on b.rid=c.tkt_rid"
        " where length(coalesce(c.icomment,''))>0)"
    )
    columns = {
        "id": "substr(hash,1,10)",
        "title": "ticket || ' ' || ticket_title",
        "login": "login",
        "actor": "actor",
        "mtime": "datetime(mtime)",
    }
    order = "mtime desc"

    def row(self) -> dict:
        """The comment: its change's full hash and rid, its ticket's short id, its text, who wrote it and when.
        ValueError for an id that names no single comment."""
        given = self.id.lower()
        if not HASH.fullmatch(given):
            raise ValueError("not a comment: %s" % self.id)
        query = "select hash, rid, ticket, text, login, datetime(mtime) as mtime from %s where hash like '%s%%'"
        found = json.loads(libtkt.tkt("sql", "--json", query % (self.table, given)) or "[]")
        if len(found) != 1:
            raise ValueError("%s names %s comments" % (self.id, len(found) or "no"))
        return found[0]

    def exists(self) -> bool:
        try:
            self.row()
        except (RuntimeError, ValueError):
            return False
        return True

    def resolve(self) -> str:
        """Its text."""
        return self.row()["text"]

    @property
    def ticket(self) -> Ticket:
        return Ticket("ticket", self.row()["ticket"])

    def parent(self):
        """The ticket it is on."""
        return self.ticket
