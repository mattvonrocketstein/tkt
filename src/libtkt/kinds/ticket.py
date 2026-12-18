"""The ticket kind: a ticket, a section of its description, and one of its comments."""

import json
import os
import re
from typing import Optional

from .. import library
from ..urn import ResourceUrn, Urn
from ..util.urn import FIELD

# the fields a change that only comments sets, login naming who wrote it; shunning such a change undoes nothing else
COMMENT_ONLY = {"icomment", "mimetype", "login", "actor"}


class Ticket(ResourceUrn, kind="ticket"):
    """A ticket, urn:tkt:ticket:<id>; a section of its description, urn:tkt:ticket:<id>:description:/<section>; one of
    its comments, urn:tkt:ticket:<id>:/<n>, or by place, :/-1 the last; and a section of that, :/<n>:/<section>."""

    section_field = "description"
    routes = {
        "": "/tktview/{id}",
        "edit": "/tktedit/{id}",
        "history": "/tkthistory/{id}",
        "timeline": "/tkttimeline/{id}",
    }
    list_route = "/ext/tkt/plugin/ticket"
    related_report = "tagged-tickets"
    table, order = "ticket", "tkt_ctime, tkt_uuid"
    columns = {
        "id": "substr(tkt_uuid,1,10)",
        "title": "coalesce(title,'')",
        "status": "coalesce(status,'')",
        "type": "coalesce(type,'')",
        "mtime": "datetime(tkt_mtime)",
    }

    @classmethod
    def lineage(cls) -> dict:
        """Every ticket by its ten-digit id, oldest first, to its parent's; None for a parent no ticket matches."""
        from .. import tkt

        rows = json.loads(
            tkt("sql", "--json", "select substr(tkt_uuid,1,10) as id, parent from ticket order by tkt_ctime, tkt_uuid")
            or "[]"
        )
        ids = [r["id"] for r in rows]

        def up(given):
            given = (given or "").strip().lower()
            return next((i for i in ids if given and (i.startswith(given) or given.startswith(i))), None)

        return {r["id"]: up(r["parent"]) for r in rows}

    def keyed(self, tree: dict) -> str:
        """Its id as given or as the ten-digit one it is a prefix of, or that is a prefix of it."""
        given = self.id.lower()
        return given if given in tree else next((i for i in tree if i.startswith(given) or given.startswith(i)), given)

    def points(self) -> list:
        """Its microscope's points as kind and urn pairs, each point's at parsed; one it cannot parse is left out, and
        none without the planner or a microscope run."""
        from ..urn import Urn

        try:
            from libtkt import planner

            found = planner.records(self.read_field(planner.FIELD))
        except (ImportError, AttributeError, KeyError, RuntimeError, ValueError):
            return []
        out = []
        for p in found:
            at = p.get("at")
            at = at.get("urn") if isinstance(at, dict) else at
            try:
                typed = Urn.parse(str(at)).typed
            except ValueError:
                continue
            typed.point = p
            out.append((p.get("kind") or "point", typed))
        return out

    def blockers(self) -> list["Ticket"]:
        """The tickets its blockers field names, in the field's order; an id no ticket matches is left out."""
        tree = self.tree()
        keys = [Ticket("ticket", b).keyed(tree) for b in self.read_field("blockers").split()]
        return [self.made(k, tree) for k in dict.fromkeys(keys) if k in tree]

    def exists(self) -> bool:
        from .. import tkt

        try:
            self.read_comment() if self.comment else tkt("show", self.id)
        except (RuntimeError, ValueError):
            return False
        return True

    def resolve(self) -> str:
        """The ticket as tkt show gives it; with a comment param, that comment's text instead."""
        from .. import tkt

        return self.read_comment() if self.comment else tkt("show", self.id)

    def comments(self) -> list["Ticket"]:
        """The comments on it, oldest first, each by its change's number as its comment param."""
        from .. import tkt

        query = (
            "select c.tkt_rid as rid from ticketchng c join ticket t on t.tkt_id=c.tkt_id"
            " where t.tkt_uuid like '%s%%' and coalesce(c.icomment,'')!='' order by c.tkt_mtime, c.tkt_rid"
            % self.id.replace("'", "")
        )
        return [
            Ticket(self.kind, self.id, "", {"comment": str(r["rid"])})
            for r in json.loads(tkt("sql", "--json", query) or "[]")
        ]

    def read_comment(self) -> str:
        """The text of the comment its comment param names, or of the section of it its at param names. ValueError
        for a comment this ticket has none of, or a section that comment has none of."""
        from .. import markdown, tkt

        query = (
            "select c.icomment as value from ticketchng c join ticket t on t.tkt_id=c.tkt_id"
            " where t.tkt_uuid like '%s%%' and c.tkt_rid=%s and coalesce(c.icomment,'')!=''"
            % (self.id.replace("'", ""), self.comment)
        )
        rows = json.loads(tkt("sql", "--json", query) or "[]")
        if len(rows) != 1:
            raise ValueError("no comment %s on ticket %s" % (self.comment, self.id))
        text = rows[0]["value"]
        return markdown.body(text, self.at) if self.at else text

    def comment_change(self) -> str:
        """The hash of the change that added the comment its comment param names, once it is known that shunning it
        takes nothing else with it. PermissionError without an administrator's capability, ValueError for a comment
        this ticket has none of, or a change that set fields as well as the comment."""
        from .. import tkt

        have = os.environ.get("FOSSIL_CAPABILITIES")
        if have is not None and not set("as") & set(have):
            raise PermissionError("removing a comment shuns it, which needs one of the capabilities as")
        query = (
            "select b.uuid as hash from ticketchng c join ticket t on t.tkt_id=c.tkt_id join blob b on b.rid=c.tkt_rid"
            " where t.tkt_uuid like '%s%%' and c.tkt_rid=%s" % (self.id.replace("'", ""), self.comment)
        )
        rows = json.loads(tkt("sql", "--json", query) or "[]")
        if len(rows) != 1:
            raise ValueError("no comment %s on ticket %s" % (self.comment, self.id))
        full = rows[0]["hash"]
        fields = {
            line.split()[1].lstrip("+") for line in tkt("run", "artifact", full).splitlines() if line.startswith("J ")
        }
        if fields - COMMENT_ONLY:
            raise ValueError(
                "comment %s's change also set %s, which would go with it"
                % (self.comment, ", ".join(sorted(fields - COMMENT_ONLY)))
            )
        return full

    def extract(self) -> "Urn":
        """A section of its description pulled out as a subtask, as Urn.extract does; with a comment param, that
        comment, or the section of it its at param names, hoisted into the ticket instead: made its description in
        place of what was there, and the comment then shunned, so its text is the ticket's own. The ticket's urn.
        Nothing is written when the comment cannot be shunned, as comment_change says, or has no text."""
        if not self.comment:
            return super().extract()
        change, text = self.comment_change(), self.read_comment()
        if not text.strip():
            raise ValueError("comment %s has nothing to extract" % self.comment)
        self.write_field("description", text)
        self.shun_comment(change, "extracted into ticket %s" % self.id)
        return Ticket("ticket", self.id)

    def shun_comment(self, change: str, why: str) -> None:
        """The change that added the comment its comment param names shunned, as comment_change gave it, with why
        as the shun's note."""
        from .. import tkt

        tkt(
            "run",
            "sql",
            "insert or ignore into shun(uuid, mtime, scom) values('%s', strftime('%%s','now'), 'comment %s %s');"
            % (change, self.comment, why.replace("'", "")),
        )
        tkt("run", "rebuild")

    def move(self, to: Optional["Urn"] = None) -> "Urn":
        """A section of its description moved, as Urn.move does; with a comment param, that comment moved whole to
        where to names, as receive takes it in there, and then shunned. The urn of where it now is. Nothing is
        written when the comment cannot be shunned, as comment_change says, or has no text; ValueError for a section
        of a comment, or a comment with no to."""
        if not self.comment:
            return super().move(to)
        if self.at:
            raise ValueError("a comment is moved whole, not its section %s" % self.at)
        if to is None:
            raise ValueError("a comment is moved to somewhere, and no target is given")
        change, text = self.comment_change(), self.read_comment()
        if not text.strip():
            raise ValueError("comment %s has nothing to move" % self.comment)
        made = to.receive(text)
        self.shun_comment(change, "moved to %s" % made)
        return made

    def annotate(self, text: str, by: str = "", actor: str = "") -> str:
        """A ticket's note is a comment, which keeps its actor; one placed at a section is an edit of its description."""
        from .. import tkt

        if self.at:
            made, mark = self.written(self.read_field("description"), text, self.at, by)
            self.write_field("description", made)
            return mark
        tkt("comment", self.id, *(["as=" + by] if by else []), *(["actor=" + actor] if actor else []), stdin=text)
        query = (
            "select max(c.tkt_rid) as rid from ticketchng c join ticket t on t.tkt_id=c.tkt_id"
            " where t.tkt_uuid like '%s%%' and coalesce(c.icomment,'')!=''" % self.id.replace("'", "")
        )
        rows = json.loads(tkt("sql", "--json", query) or "[]")
        rid = rows[0].get("rid") if rows else None
        return "comment-%s" % rid if rid else ""

    def related_tags(self) -> str:
        """Its tags field alone, with no schema read to type it."""
        return self.read_field("tags")

    def prefetch(self) -> None:
        """The fields its neighborhood reads of it, its tags, blockers and microscope's records, in one query, read
        from there until it is written; left to be read one at a time where the query fails."""
        from .. import tkt

        names = ["tags", "blockers"]
        try:
            from libtkt import planner

            names.append(planner.FIELD)
        except (ImportError, AttributeError):
            pass
        query = "select %s from ticket where tkt_uuid like '%s%%'" % (", ".join(names), self.id.replace("'", ""))
        try:
            rows = json.loads(tkt("sql", "--json", query) or "[]")
        except (RuntimeError, ValueError):
            return
        if len(rows) == 1:
            object.__setattr__(self, "_read", rows[0])

    def row(self, name: str) -> dict:
        """Its row's uuid and one column of it; ValueError for a name that is not a field, or an id that names no
        one ticket."""
        from .. import tkt

        if not FIELD.fullmatch(name):
            raise ValueError("not a field: %s" % name)
        query = "select tkt_uuid, %s as value from ticket where tkt_uuid like '%s%%'" % (name, self.id.replace("'", ""))
        rows = json.loads(tkt("sql", "--json", query) or "[]")
        if len(rows) != 1:
            raise ValueError("no one ticket %s" % self.id)
        return rows[0]

    @classmethod
    def read_many(cls, ids: list, names: tuple) -> dict:
        """The fields named of each ticket whose id is given, in one query, by its ten-digit id, with its comments'
        count, the time of its last and that one's text; ValueError for a name that is not a field."""
        from .. import tkt

        bad = [n for n in names if not FIELD.fullmatch(n)]
        if bad:
            raise ValueError("not a field: %s" % bad[0])
        keys = sorted({str(i).lower()[:10] for i in ids if re.fullmatch(r"[0-9a-f]{4,}", str(i).lower())})
        if not keys:
            return {}
        said = "from ticketchng c where c.tkt_id = ticket.tkt_id and coalesce(c.icomment, '') != ''"
        query = (
            "select substr(tkt_uuid, 1, 10) as id, %s, (select count(*) %s) as comments, "
            "(select datetime(max(c.tkt_mtime)) %s) as commented, "
            "(select c.icomment %s order by c.tkt_mtime desc limit 1) as last_comment "
            "from ticket where substr(tkt_uuid, 1, 10) in (%s)"
        ) % (", ".join(names), said, said, said, ", ".join("'%s'" % k for k in keys))
        return {r["id"]: r for r in json.loads(tkt("sql", "--json", query) or "[]")}

    def read_field(self, name: str) -> str:
        read = getattr(self, "_read", None) or {}
        value = read[name] if name in read else self.row(name)["value"]
        return "" if value is None else str(value)

    def write_field(self, name: str, value: str) -> None:
        """The description through tkt edit, tags, blockers and parent through their own commands, any other field
        through tkt set, emptied by an empty value."""
        from .. import tkt

        uuid = self.row(name)["tkt_uuid"]
        object.__setattr__(self, "_read", None)
        if name == "description":
            tkt("edit", uuid, stdin=value)
        elif name in ("tags", "blockers", "parent"):
            verb = {"tags": "tag", "blockers": "block", "parent": "parent"}[name]
            tkt(verb, uuid, *(value.split() or ["--clear"]))
        elif not value:
            tkt("set", uuid, name, "--clear")
        else:
            tkt("set", uuid, name, stdin=value)

    # the fields its Metadata card shows, resolution left out since an open ticket rightly has none
    metadata_fields = ("type", "status", "subsystem", "priority", "severity", "tags")

    def metadata_schema(self) -> dict:
        from ..schema import TicketSchema

        ts = TicketSchema.load()
        return ts.json_schema([f for f in self.metadata_fields if f in ts.columns])

    def metadata_values(self) -> dict:
        from .. import tkt

        names = [n for n in self.metadata_schema()["properties"]]
        query = "select %s from ticket where tkt_uuid like '%s%%'" % (", ".join(names), self.id.replace("'", ""))
        rows = json.loads(tkt("sql", "--json", query) or "[]")
        if len(rows) != 1:
            raise ValueError("no one ticket %s" % self.id)
        return rows[0]

    def child(self, title: str, text: str) -> "Ticket":
        """A subtask of it, of its type, the text its description."""
        from .. import tkt

        row = self.row("type")
        kind = ["type=" + row["value"]] if row["value"] else []
        said = tkt("new", "title=" + title, "parent=" + row["tkt_uuid"][:10], *kind, stdin=text)
        made = re.search(r"succeeded for ([0-9a-f]{40})", said)
        if not made:
            raise RuntimeError("tkt new gave no ticket for %s" % title)
        return Ticket("ticket", made.group(1)[:10])

    def delete(self) -> None:
        """Every change of the ticket shunned, so fossil forgets it for good and refuses it from any sync; an
        administrator's, as shunning a comment is. PermissionError without the capability."""
        from .. import tkt

        have = os.environ.get("FOSSIL_CAPABILITIES")
        if have is not None and not set("as") & set(have):
            raise PermissionError("deleting a ticket shuns it, which needs one of the capabilities as")
        uuid = self.row("status")["tkt_uuid"]
        tkt(
            "run",
            "sql",
            "insert or ignore into shun(uuid, mtime, scom) select b.uuid, strftime('%%s','now'), 'ticket %s deleted'"
            " from blob b join ticketchng c on c.tkt_rid=b.rid join ticket t on t.tkt_id=c.tkt_id where t.tkt_uuid='%s';"
            % (uuid[:10], uuid),
        )
        tkt("run", "rebuild")

    def render_json(self) -> dict:
        """Its json view, with what ticket's library adds: its fields, open blockers, and each choice field's choices."""
        lib = library("ticket")
        return dict(super().render_json(), **(lib.extras(self.id) if lib else {}))

    def updated(self) -> float:
        return float(self.row("tkt_mtime")["value"] or 0)

    def repoint(self, old: "Ticket") -> None:
        """Every ticket's parent, blockers and description that name old made to name it, old's own left as they
        are; its own parent, were it old, becomes old's parent, and old leaves its own blockers."""
        from .. import tkt

        was, now = old.row("status")["tkt_uuid"][:10], self.row("status")["tkt_uuid"][:10]
        ref = re.compile(r"\b%s[0-9a-f]*\b" % was)
        query = (
            "select tkt_uuid, coalesce(parent,'') as parent, coalesce(blockers,'') as blockers,"
            " coalesce(description,'') as description from ticket where tkt_uuid not like '{0}%'"
            " and (parent like '{0}%' or blockers like '%{0}%' or description like '%{0}%')".format(was)
        )
        for r in json.loads(tkt("sql", "--json", query) or "[]"):
            mine, uuid = r["tkt_uuid"].startswith(now), r["tkt_uuid"]
            for name in ("parent", "blockers", "description"):
                if not ref.search(r[name]):
                    continue
                if mine and name == "parent":
                    new = old.read_field("parent")
                elif name == "blockers":
                    ids = [b for b in ref.sub(now, r[name]).split() if not (mine and b == now)]
                    new = " ".join(dict.fromkeys(ids))
                else:
                    new = ref.sub(now, r[name])
                Ticket("ticket", uuid[:10]).write_field(name, new)

    def retire(self, into: "Ticket") -> None:
        """Closed as overtaken by events, its closing comment naming into."""
        from .. import tkt

        tkt(
            "close",
            self.row("status")["tkt_uuid"],
            "resolution=OBE",
            stdin="OBE: Compacted neighborhood into %s" % into.urn(),
        )

    def archive(self) -> "Ticket":
        """The ticket tagged archived, then closed if it is not."""
        from .. import tkt

        uuid, status = self.row("status")["tkt_uuid"], self.read_field("status")
        tags = self.read_field("tags").split()
        if "archived" not in tags:
            tkt("tag", uuid, *tags, "archived")
        if status != "Closed":
            tkt("close", uuid, stdin="Archived.")
        return self
