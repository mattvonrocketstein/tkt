"""The tracker's ticket schema in python: the ticket table's columns as they are, and the choices the ticket form offers,
read from ticket-common, where init and each active plugin's statuses put them. It reads the tracker directly, never
through fossil's cgi, and gives aql a json schema for any of the fields."""

import json
import os
import re
import shutil
import subprocess

# imported once here, since an import inside sql raced in a batch's threads and gave a half-loaded module
try:
    import sqlite3
except ImportError:
    sqlite3 = None

from . import tkt

# fossil's own columns, which no one sets through a ticket change
INTERNAL = ("tkt_id", "tkt_uuid", "tkt_mtime", "tkt_ctime")
CHOICES = re.compile(r"^set\s+(\w+)_choices\s*\{(.*?)^\}", re.M | re.S)
TYPES = {"INTEGER": "integer", "INT": "integer", "REAL": "number", "FLOAT": "number", "NUMERIC": "number"}
# columns left out of the default field set, since a model has no business seeing them
PRIVATE = ("private_contact",)
IDS = r"^([0-9a-f]{4,40}( [0-9a-f]{4,40})*)?$"
# what each of tkt's own columns means, and the defaults tkt new gives; a column a plugin's sql adds has none
MEANING = {
    "type": {"description": "the kind of work the ticket is", "default": "Code_Defect"},
    "status": {"description": "where the ticket is in its life", "default": "Open"},
    "subsystem": {"description": "the part of the project the ticket is about"},
    "priority": {"description": "how soon the work should be done", "default": "Medium"},
    "severity": {"description": "how bad the problem is for those it affects", "default": "Important"},
    "foundin": {"description": "the commit, or the file as a src urn, the problem was found in"},
    "private_contact": {"description": "how to reach the reporter; never shown"},
    "resolution": {"description": "how a closed ticket ended; Open while it is not closed"},
    "title": {"description": "the ticket in one line"},
    "tags": {"description": "words the ticket is filed under, separated by spaces"},
    "blockers": {"description": "ids of the tickets this one waits on, separated by spaces", "pattern": IDS},
    "parent": {"description": "the id of the ticket this one is a subtask of", "pattern": r"^([0-9a-f]{4,40})?$"},
    "description": {"description": "the ticket's body, in markdown", "contentMediaType": "text/markdown"},
    "comment": {
        "description": "a remark added to the ticket's history, in markdown",
        "contentMediaType": "text/markdown",
    },
}


def sql(query, repo=None):
    """The rows a read-only query finds, as dicts: sqlite3 reads the tracker directly when it is named, else tkt sql."""
    repo = repo or os.environ.get("TKT_DB")
    if repo:
        # a python without _sqlite3, as amk's, can leave a half-loaded module in a thread that raced the failed import
        if getattr(sqlite3, "connect", None):
            con = sqlite3.connect("file:%s?mode=ro" % repo, uri=True)
            con.row_factory = sqlite3.Row
            try:
                return [dict(r) for r in con.execute(query)]
            finally:
                con.close()
        if shutil.which("sqlite3"):
            done = subprocess.run(
                ["sqlite3", "-readonly", "-safe", "-bail", "-json", repo],
                input=query,
                capture_output=True,
                text=True,
                close_fds=False,
            )
            if done.returncode or done.stderr.strip():
                raise RuntimeError("sql failed: %s" % done.stderr.strip())
            return json.loads(done.stdout or "[]")
    return json.loads(tkt("sql", "--json", query) or "[]")


def parse_choices(common):
    """The choice lists in a ticket-common script, by field, in the order the form shows them."""
    return {name: body.split() for name, body in CHOICES.findall(common or "")}


class TicketSchema:
    """The ticket table's columns, by name and sqlite type, and the choices of those the form offers a list for."""

    def __init__(self, columns, choices=None):
        self.columns, self.choices = dict(columns), dict(choices or {})

    @classmethod
    def load(cls, repo=None):
        """The schema as the tracker has it now; it is cheap, so nothing caches it, and a caller holds one per job."""
        cols = sql("select name, type from pragma_table_info('ticket') order by cid", repo)
        common = sql("select value from config where name = 'ticket-common'", repo)
        return cls(
            {c["name"]: (c["type"] or "TEXT").upper() for c in cols},
            parse_choices(common[0]["value"] if common else ""),
        )

    def fields(self):
        """The columns a ticket change may set, in table order, but for the private ones."""
        return [c for c in self.columns if c not in INTERNAL and c not in PRIVATE]

    def property(self, field):
        """One field as a json schema property: what it means, then an enum for a field with choices, else its column's
        type; a default the choices no longer offer is dropped."""
        prop = dict(MEANING.get(field, {}))
        if field in self.choices:
            prop.update(type="string", enum=list(self.choices[field]))
            if prop.get("default") not in prop["enum"]:
                prop.pop("default", None)
        else:
            prop["type"] = TYPES.get(self.columns[field], "string")
        return prop

    def json_schema(self, fields=None, title="ticket"):
        """An object schema for the fields named, every settable one by default, as libtkt.aql takes it."""
        fields = list(fields or self.fields())
        unknown = [f for f in fields if f not in self.columns]
        if unknown:
            raise KeyError("no such ticket field: %s" % ", ".join(unknown))
        return {"title": title, "type": "object", "properties": {f: self.property(f) for f in fields}}
