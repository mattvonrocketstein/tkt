"""The agent query language: answers from agents, checked against a json schema. It never imports pydantic; each
request goes to src:plugin:harness:uvx/aql.py, which uv runs on the host's python. A uvx action naming aql runs each step's query and
takes the verdict from the query class."""

import dataclasses
import os
import re
from typing import Optional

import libtkt
from libtkt import Plugin, config, log

from . import brief, shown, told
from .agent import DEFAULT_TIMEOUT, Agent
from .ail import AIL
from .grant import Grant, pydantic
from .reply import Reply
from .source import PrimarySource

PLUGIN = Plugin("harness")
LOG = log("harness.aql")


@libtkt.dataclass
class AQL:
    """A query: a schema whose fields a model fills from a prompt and input. fields narrows it, known is what is
    settled, model a classifier or agent name or a provider name or None for aql's default, and partial lets the model
    leave a field null when the input does not settle it. clean names the cleaners run over each string field before
    the schema checks it, such as strip and unfence. needs names the grants the model must be given."""

    schema: dict = dataclasses.field(default_factory=dict)
    prompt: str = ""
    input: str = ""
    fields: Optional[list] = None
    known: dict = dataclasses.field(default_factory=dict)
    model: Optional[object] = None
    partial: bool = True
    retries: int = 2
    timeout: Optional[int] = None
    clean: list = dataclasses.field(default_factory=list)
    needs: list = dataclasses.field(default_factory=list)

    class Exception(RuntimeError):
        """A request aql refused or could not answer; response holds the response, with any validation errors."""

        def __init__(self, response):
            super().__init__(response.get("error") or "aql failed")
            self.response = response

    class Reply(Reply):
        """A query's reply: data the fields resolved, metadata the aql as run, from which each field's status follows."""

        @property
        def aql(self) -> "AQL":
            return AQL.from_json(self.metadata.get("aql") or {})

        @property
        def asked(self) -> list:
            q = self.aql
            props = list((q.schema.get("properties") or {}))
            return (
                [f for f in props if f in q.fields] if q.fields is not None else [f for f in props if f not in q.known]
            )

        @property
        def resolved(self) -> list:
            return [f for f in self.asked if (self.data or {}).get(f) is not None]

        @property
        def unresolved(self) -> list:
            return [f for f in self.asked if (self.data or {}).get(f) is None]

        @property
        def pending(self) -> list:
            q = self.aql
            return [f for f in (q.schema.get("properties") or {}) if f not in self.asked and f not in q.known]

    def __repr__(self) -> str:
        props = list(self.schema.get("properties") or {})
        fields = "[%s]" % ", ".join(self.fields if self.fields is not None else props)
        return shown(
            "AQL",
            fields,
            prompt=brief(self.prompt) if self.prompt else "",
            input="%d chars" % len(self.input) if self.input else "",
            known="[%s]" % ", ".join(self.known) if self.known else "",
            model=self.model,
            whole=not self.partial or None,
            clean="[%s]" % ", ".join(self.clean) if self.clean else "",
        )

    def but(self, **changes) -> "AQL":
        """This query with some of its fields changed."""
        return dataclasses.replace(self, **changes)

    def about(self, ail: AIL, timeout: Optional[int] = None) -> "AQL":
        """This query filled from an instruction, resolved: its frame, notes and library prompts the prompt; its
        conversation, resources, tool listings, request and source the input; its agent the model; every field whole."""
        pieces = ail.resolve()
        prompt = "\n\n".join(x for x in (ail.frame, pieces.instructions) if x)
        text = pieces.with_source(pieces.request(listings=True))
        return self.but(
            prompt=prompt,
            input=text,
            known={},
            model=ail.agent or None,
            partial=False,
            timeout=timeout or self.timeout,
            needs=list(ail.needs),
        )

    def sent_model(self):
        """The model as src:plugin:harness:uvx/aql.py takes it, the one given or else the configured classifier: a command template as
        a command, a classifier or agent by name as its command, a provider name as it is; None when there is none.
        This class's Exception for a model aql cannot run."""
        want = self.model or PLUGIN.config("classifier") or config("classifier")
        if not want or isinstance(want, dict):
            if self.needs and not want:
                raise AQL.Exception({"error": "no model to grant %s" % ", ".join(self.needs)})
            return want or None
        if isinstance(want, list) or Agent.is_template(want):
            if self.needs:
                raise AQL.Exception(
                    {
                        "error": "a command template cannot grant %s; name an agent whose grants do"
                        % ", ".join(self.needs)
                    }
                )
            return {"command": want}
        try:
            agent = Agent.named(want, ("classifiers", "agents"))
        except Agent.Exception as e:
            if ":" in want:
                return want
            raise AQL.Exception({"error": str(e)})
        if agent.cli:
            try:
                command = agent.granted(self.needs)
            except Agent.Exception as e:
                raise AQL.Exception({"error": str(e)})
            return {"command": command or agent.cmd, **({"filter": agent.filter_argv} if agent.filter else {})}
        try:
            return {"model": agent.model, "base_url": agent.base_url}
        except Agent.Exception as e:
            raise AQL.Exception({"error": str(e)})

    def agent_timeout(self) -> int:
        """The seconds the agent or classifier running this query gives a run; the default for any other model."""
        want = self.model or PLUGIN.config("classifier") or config("classifier")
        try:
            return Agent.named(want, ("classifiers", "agents")).timeout if isinstance(want, str) else DEFAULT_TIMEOUT
        except Agent.Exception:
            return DEFAULT_TIMEOUT

    def request(self, op: str = "query", **extra) -> dict:
        """The request src:plugin:harness:uvx/aql.py takes for an op of this query: query, validate or schema; a query's with its model
        as sent."""
        req = dict(self.to_json(), op=op, **extra)
        if req["timeout"] is None:
            req.pop("timeout")
        del req["model"], req["needs"]
        model = self.sent_model() if op == "query" else None
        if model and "timeout" not in req:
            req["timeout"] = self.agent_timeout()
        # a command is granted through its own words, a pydantic-ai model through capabilities; each is told the grants' rules
        if model and self.needs:
            if not (isinstance(model, dict) and model.get("command")):
                req["capabilities"] = self.capabilities()
            told = [t for t in (self.capability_instructions(n) for n in self.needs) if t]
            req["prompt"] = "\n\n".join([req["prompt"]] + told) if req["prompt"] else "\n\n".join(told)
        if model:
            self.record_asked()
        return dict(req, model=model, who=self.who()) if model else req

    def record_asked(self) -> None:
        """The agent or classifier this query asks and its model, recorded in the job it runs in, if any."""
        from libtkt.jobs import ledger

        want = self.model or PLUGIN.config("classifier") or config("classifier")
        if not isinstance(want, str) or Agent.is_template(want):
            return
        try:
            agent = Agent.named(want, ("classifiers", "agents"))
        except Agent.Exception:
            ledger.asked("", want)
            return
        cmd = " ".join(agent.cmd) if isinstance(agent.cmd, list) else agent.cmd or ""
        ledger.asked(want, agent.model or (re.search(r"--model\s+(\S+)", cmd) or [None, ""])[1])

    def capability_instructions(self, need: str) -> str:
        """What a grant tells a model of how to use it, such as how to search with a fetch."""
        try:
            return Grant.named(need).instructions
        except Grant.Exception as e:
            raise AQL.Exception({"error": str(e)})

    def capabilities(self) -> list:
        """The pydantic-ai capabilities that grant this query's needs, for a model pydantic-ai runs, with the project
        at the tracker's folder. This class's Exception for a need that is no grant, or one pydantic-ai cannot be
        given."""
        root = os.path.dirname(os.environ.get("TKT_DB") or "") or os.getcwd()
        try:
            return pydantic(Grant.capabilities_of(self.needs), root)
        except Grant.Exception as e:
            raise AQL.Exception({"error": str(e)})

    def who(self) -> str:
        """Which model a query asks and why, in a line fit for a job's log: its name, its kind, and the setting it came
        from."""
        want = self.model or PLUGIN.config("classifier") or config("classifier")
        origin = (
            "given" if self.model else "plugins.harness.classifier" if PLUGIN.config("classifier") else "classifier"
        )
        if not isinstance(want, str) or Agent.is_template(want):
            return "a command template, %s" % origin
        kind = next((k[:-1] for k in ("classifiers", "agents") if want in (PLUGIN.config(k) or {})), "provider")
        return "%s %s, %s" % (kind, want, origin)

    def run(self, data: Optional[dict] = None) -> "AQL.Reply":
        """This query's reply, only ever whole: the fields a model gives, or with data, that data in the model's place,
        each cleaned and checked against the schema. This class's Exception when no valid reply came of it."""
        r = self.__uvx__("query") if data is None else self.__uvx__("validate", data=data)
        return AQL.Reply(data=r.get("data") or {}, metadata={"aql": self.to_json()})

    def pydantic_schema(self) -> dict:
        """The schema a model is held to for this query's fields, as pydantic writes it, with its fields and source."""
        return self.__uvx__("schema")

    def __uvx__(self, op: str, **extra) -> dict:
        """An op of this query sent across to src:plugin:harness:uvx/aql.py, as its response; this class's Exception when it failed."""
        origin = (
            "the query" if self.model else "plugins.harness.classifier" if PLUGIN.config("classifier") else "classifier"
        )
        req = self.request(op, **extra)
        LOG.info(
            "%s",
            op,
            extra={
                "data": {
                    "fields": self.fields,
                    "known": list(self.known),
                    "model": {"given": self.model, "from": origin, "sent": req.get("model")},
                    "partial": self.partial,
                    "retries": self.retries,
                    "timeout": self.timeout,
                    "clean": self.clean,
                    "prompt_chars": len(self.prompt),
                    "input_chars": len(self.input),
                }
            },
        )
        LOG.debug("%s prompt and input", op, extra={"data": {"prompt": told(self.prompt), "input": told(self.input)}})
        response = PLUGIN.uvx(req, "aql")
        from libtkt.jobs import ledger

        ledger.answered(response.pop("spent", None))
        if "error" in response:
            LOG.warning("%s failed", op, extra={"data": response})
        else:
            LOG.info("%s answered", op, extra={"data": response})
        if "error" in response:
            raise AQL.Exception(response)
        return response

    @classmethod
    def of_step(cls, action: dict, target: dict, step=None, known: Optional[dict] = None) -> "AQL":
        """One step of an action naming aql, for a ticket: the step's fields as a schema, its prompt, what earlier steps
        resolved, the ticket as shown as the input, and the model the step or action names."""
        from libtkt.jobs import Record, action_schema

        s = Record(action).steps[step]
        fields, empties = s.get("fields"), s.get("empties")
        if not isinstance(s.get("prompt"), str):
            raise ValueError("an aql step takes a prompt")
        if empties:
            urn = cls.target_urn(target)
            names = urn.empties(empties if isinstance(empties, list) else None)
            if not names:
                raise ValueError("%s has no empty metadata to guess" % urn)
            schema = urn.metadata_schema()
            schema["properties"] = {n: schema["properties"][n] for n in names}
            known = {**{n: v for n, v in urn.metadata().items() if v}, **(known or {})}
            text, fields = PrimarySource(kind=urn.kind, id=urn.id).text, names
        elif isinstance(fields, dict) and fields:
            if not target.get("ticket"):
                raise ValueError("an aql action with fields runs on a ticket")
            schema, text = action_schema(fields), PrimarySource(kind="ticket", id=target["ticket"]).text
        else:
            raise ValueError("an aql step takes fields, as an object, or empties")
        return cls(
            schema=schema,
            prompt=s["prompt"],
            input=text,
            fields=list(fields),
            known=dict(known or {}),
            model=s.get("model") or action.get("model") or None,
        )

    @staticmethod
    def target_urn(target: dict):
        """The resource a job's target names, its ticket else its wiki page; ValueError for neither."""
        from libtkt.urn import Urn

        if target.get("ticket"):
            return Urn("ticket", target["ticket"]).typed
        if target.get("wiki_page"):
            return Urn("wiki", target["wiki_page"]).typed
        raise ValueError("an aql action runs on a ticket or a wiki page")

    @classmethod
    def apply(cls, action: dict, target: dict, data: dict, asked: list) -> list:
        """With the action's write set, each field the steps asked for and got a value written to its resource; the
        names written."""
        if not action.get("write"):
            return []
        got = {n: data[n] for n in asked if data.get(n)}
        if got:
            cls.target_urn(target).write_metadata(got)
        return sorted(got)

    @staticmethod
    def verdict(action: dict, data: dict, asked: list):
        """The verdict an action's steps give, by its verdict rule: the word its map gives the value of its field, else
        its fallback, and why from the field it names; none when no step asked for its field."""
        rule = action.get("verdict") if isinstance(action.get("verdict"), dict) else {}
        if rule.get("field") not in asked:
            return None
        word = (rule.get("map") or {}).get(data.get(rule.get("field")), rule.get("else"))
        return {"word": word, "why": str(data.get(rule.get("why")) or "")} if word else None
