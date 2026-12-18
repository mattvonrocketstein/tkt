"""jobs' library, imported as from libtkt import jobs: helpers over an action's record, as a plugin's tkt.json
gives it."""

import os

from libtkt.schema import TicketSchema
from libtkt.urn import Urn


class Action(Urn, kind="action"):
    """A configured action, urn:tkt:action:<name>, as the merged config gives it."""

    routes = {"": "/ext/tkt/plugin/jobs/actions/{id}"}
    list_route = "/ext/tkt/plugin/jobs/actions/"

    @classmethod
    def found(cls) -> list:
        """Every valid action, in the order they run."""
        from . import util

        return util.Tracker().actions()

    @classmethod
    def own(cls, id: str = "") -> str:
        site = os.environ.get("SCRIPT_NAME", "").split("/ext/tkt/plugin/")[0]
        return site + cls.list_route + id

    @classmethod
    def row(cls, a) -> dict:
        """One action in a listing: what the command line lists of it, its own urn in place of the patterns it
        attaches to, which are its urns, the plugin that gives it, empty for a top-level one, and its origin."""
        own = Urn.brief(cls(cls.held_kind, a.name))
        return dict(a.brief(), **own, urns=a.urns, plugin=a.plugin or "", origin=a.origin)

    @classmethod
    def rows(cls, **asked) -> list:
        """Every action's row, in order, narrowed to those whose fields are as asked."""
        return [r for r in (cls.row(a) for a in cls.found()) if all(r[k] == v for k, v in asked.items())]

    @property
    def record(self):
        """The action it names, or None."""
        return next((a for a in self.found() if a.name == self.id), None)

    @property
    def label(self) -> str:
        a = self.record
        return a.label if a else super().label

    def exists(self) -> bool:
        return self.record is not None

    def resolve(self) -> str:
        """Its command, as a listing shows it."""
        return self.record.shown()

    def brief(self) -> dict:
        return self.row(self.record)


class Job(Urn, kind="job"):
    """A job, urn:tkt:job:<id>, by its folder under the tracker's jobs; its topo view is the trace its log reads as."""

    routes = {"": "/ext/tkt/plugin/jobs/job/{id}", "topo": "/ext/tkt/plugin/jobs/job/{id}/topo"}
    views = ("topo",)

    @classmethod
    def own(cls, id: str = "") -> str:
        site = os.environ.get("SCRIPT_NAME", "").split("/ext/tkt/plugin/")[0]
        return site + ("/ext/tkt/plugin/jobs/job/" + id if id else "/ext/tkt/plugin/jobs/")

    @property
    def dir(self) -> str:
        from .ledger import jobs_dir

        return os.path.join(jobs_dir(), self.id)

    def exists(self) -> bool:
        return bool(self.id) and "/" not in self.id and not self.id.startswith(".") and os.path.isdir(self.dir)

    def target(self) -> str:
        """The urn it ran on: its context's urn, else its ticket's or its wiki page's; empty for a project job."""
        read = lambda name: (
            open(os.path.join(self.dir, name), errors="replace").read()
            if os.path.isfile(os.path.join(self.dir, name))
            else ""
        )
        said = dict(line.split("=", 1) for line in read("context").splitlines() if "=" in line)
        ticket, page = read("ticket").strip(), read("wiki_page").strip()
        return said.get("urn") or (ticket and "urn:tkt:ticket:" + ticket) or (page and "urn:tkt:wiki:" + page) or ""

    def render_json_topo(self, **asked) -> dict:
        """Its topo view: the trace of what it ran on, then of the urns its log names, from it, as the graph page's json."""
        from . import trace

        log = os.path.join(self.dir, "log")
        text = open(log, errors="replace").read() if os.path.isfile(log) else ""
        read, on = trace.of(text), self.target()
        if on and (not read.refs or read.refs[0].ref != on):
            read = trace.Trace((on,) + read.refs)
        return trace.drawn(read, str(type(self)(self.kind, self.id)))


class Record(dict):
    """An action's record, as a plugin's tkt.json gives it."""

    @property
    def steps(self) -> dict:
        """Its steps by name: its steps list, each with fields and a prompt, else the action itself as one step."""
        steps = self.get("steps")
        if isinstance(steps, list) and steps:
            return {s.get("name"): s for s in steps if isinstance(s, dict) and isinstance(s.get("name"), str)}
        return {None: self}

    def step_names(self, only=None) -> list:
        """Its steps, in order; only, when given, keeps those it names."""
        names = list(self.steps)
        if only:
            names = [n for n in names if n in only]
        if not names:
            raise ValueError("none of the steps %s is a step of %s" % (", ".join(only), self.get("name")))
        return names


def action_schema(fields):
    """A ticket schema for an action's fields: a list narrows a field to those of its choices, a string adds a field
    of text it describes, and anything else takes the field as the tracker has it."""
    ts = TicketSchema.load()
    known = [f for f, spec in fields.items() if not isinstance(spec, str)]
    schema = ts.json_schema(known)
    for f, spec in fields.items():
        if isinstance(spec, str):
            schema["properties"][f] = {"type": "string", "description": spec}
        elif isinstance(spec, list):
            prop = schema["properties"][f]
            prop["enum"] = [s for s in prop.get("enum", spec) if s in spec]
            if prop.get("default") not in prop["enum"]:
                prop.pop("default", None)
    return schema
