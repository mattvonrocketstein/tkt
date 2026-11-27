"""The agent query language: answers from agents, checked against a json schema. It never imports pydantic; each
request goes to src:plugin:harness:uvx/aql.py, which uv runs on the host's python. A uvx action naming aql runs each step's query and
takes the verdict from the query class."""

import dataclasses
from typing import Optional

import libtkt
from libtkt import Plugin, config

from . import brief, shown
from .agent import Agent
from .ail import AIL
from .reply import Reply
from .source import PrimarySource

PLUGIN = Plugin("harness")


@libtkt.dataclass
class AQL:
    """A query: a schema whose fields a model fills from a prompt and input. fields narrows it, known is what is
    settled, model a classifier or agent name or a provider name or None for aql's default, and partial lets the model
    leave a field null when the input does not settle it. clean names the cleaners run over each string field before
    the schema checks it, such as strip and unfence."""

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
            prompt=prompt, input=text, known={}, model=ail.agent or None, partial=False, timeout=timeout or self.timeout
        )

    def sent_model(self):
        """The model as src:plugin:harness:uvx/aql.py takes it, the one given or else the configured classifier: a command template as
        a command, a classifier or agent by name as its command, a provider name as it is; None when there is none.
        This class's Exception for a model aql cannot run."""
        want = self.model or PLUGIN.config("classifier") or config("classifier")
        if not want or isinstance(want, dict):
            return want or None
        if isinstance(want, list) or Agent.is_template(want):
            return {"command": want}
        try:
            agent = Agent.named(want, ("classifiers", "agents"))
        except Agent.Exception as e:
            if ":" in want:
                return want
            raise AQL.Exception({"error": str(e)})
        if not agent.cli:
            raise AQL.Exception({"error": "%s has backend %s; aql runs only cli agents so far" % (want, agent.backend)})
        return {"command": agent.cmd}

    def request(self, op: str = "query", **extra) -> dict:
        """The request src:plugin:harness:uvx/aql.py takes for an op of this query: query, validate or schema; a query's with its model
        as sent."""
        req = dict(self.to_json(), op=op, **extra)
        if req["timeout"] is None:
            req.pop("timeout")
        del req["model"]
        model = self.sent_model() if op == "query" else None
        return dict(req, model=model) if model else req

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
        response = PLUGIN.uvx(self.request(op, **extra), "aql")
        if "error" in response:
            raise AQL.Exception(response)
        return response

    @classmethod
    def of_step(cls, action: dict, target: dict, step=None, known: Optional[dict] = None) -> "AQL":
        """One step of an action naming aql, for a ticket: the step's fields as a schema, its prompt, what earlier steps
        resolved, the ticket as shown as the input, and the model the step or action names."""
        from libtkt.actions import Record, action_schema

        s = Record(action).steps[step]
        fields = s.get("fields")
        if not (isinstance(fields, dict) and fields and isinstance(s.get("prompt"), str)):
            raise ValueError("an aql step takes fields, as an object, and a prompt")
        if not target.get("ticket"):
            raise ValueError("an aql action runs on a ticket")
        return cls(
            schema=action_schema(fields),
            prompt=s["prompt"],
            input=PrimarySource(kind="ticket", id=target["ticket"]).text,
            fields=list(fields),
            known=dict(known or {}),
            model=s.get("model") or action.get("model") or None,
        )

    @staticmethod
    def verdict(action: dict, data: dict, asked: list):
        """The verdict an action's steps give, by its verdict rule: the word its map gives the value of its field, else
        its fallback, and why from the field it names; none when no step asked for its field."""
        rule = action.get("verdict") if isinstance(action.get("verdict"), dict) else {}
        if rule.get("field") not in asked:
            return None
        word = (rule.get("map") or {}).get(data.get(rule.get("field")), rule.get("else"))
        return {"word": word, "why": str(data.get(rule.get("why")) or "")} if word else None
