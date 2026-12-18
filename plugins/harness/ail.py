"""The agent instruction language: an instruction by reference, the pieces it resolves to by value, and its run by the
agent it names."""

import dataclasses
import json
import os
from typing import Any, Optional

import libtkt
from libtkt import config, harness, log, mcp
from libtkt.mcp.client import Client
from . import brief, shown, told
from .agent import DEFAULT_TIMEOUT, Agent
from .library import Library
from .reply import Reply
from .source import PrimarySource

LOG = log("harness.ail")


@libtkt.dataclass
class Pieces:
    """A run's live context, already resolved: the prompt, the request; the source; the items, each ref of the library
    as the MCP item the gateway gave, given or not; the conversation so far; notes on what the agent does not get; and
    metadata, what the callers say about the run, shown to the agent as it is. Of the items, given prompts instruct,
    given resources inform, and given tools are the ones the agent may call."""

    prompt: str = ""
    source: Optional[PrimarySource] = None
    items: list[mcp.Item] = dataclasses.field(default_factory=list)
    history: list = dataclasses.field(default_factory=list)
    notes: list = dataclasses.field(default_factory=list)
    metadata: dict[str, Any] = dataclasses.field(default_factory=dict)

    def __repr__(self) -> str:
        counts = {}
        for i in self.items:
            counts[i.status] = counts.get(i.status, 0) + 1
        items = "[%s]" % ", ".join("%d %s" % (n, s) for s, n in counts.items()) if counts else ""
        return shown(
            "Pieces",
            brief(self.prompt),
            source=self.source and self.source.ref,
            items=items,
            history=len(self.history),
            notes=len(self.notes),
            metadata="[%s]" % ", ".join(self.metadata) if self.metadata else "",
        )

    def given(self, kind: type) -> list:
        return [i for i in self.items if isinstance(i, kind) and i.given]

    @property
    def prompts(self) -> list:
        return self.given(mcp.Prompt)

    @property
    def resources(self) -> list:
        return self.given(mcp.Resource)

    @property
    def tools(self) -> list:
        return self.given(mcp.Tool)

    @property
    def used(self) -> list:
        """What became of each item, which the agent is not shown."""
        return [i.used for i in self.items]

    @property
    def instructions(self) -> str:
        """Its metadata and notes as lines of key and value, each item of a list on its own, then each prompt."""
        told = dict(self.metadata, notes=self.notes) if self.notes else self.metadata
        meta = [
            "%s: %s" % (k, item)
            for k, v in told.items()
            for item in (v if isinstance(v, list) else [v])
            if str(item).strip()
        ]
        out = ["\n".join(meta)] + ["%s:\n%s" % (p.label, p.text) for p in self.prompts]
        return "\n\n".join(x for x in out if x)

    def request(self, listings: bool) -> str:
        """The request, after what it reads: the conversation, the resources, any tool listings, and last the prompt."""
        out = ["The conversation so far, oldest first:\n" + "\n".join(self.history)] if self.history else []
        out += ["%s:\n%s" % (p.label, p.text) for p in self.resources]
        if listings:
            out += ["MCP tool %s, which needs the gateway to call:\n%s" % (p.label, p.text) for p in self.tools]
        out.append("Request: " + (self.prompt or "none was said; follow the instructions above"))
        return "\n\n".join(out)

    def with_source(self, text: str) -> str:
        """The text with the source after it, when the source has any."""
        s = self.source
        return text + ("\n\n%s:\n%s" % (s.label, s.text) if s and s.text.strip() else "")


@libtkt.dataclass
class AIL:
    """An instruction, by reference: the request, its library of refs, the source it is about, the conversation, and a
    frame for the run. With a tool, an urn:tkt:mcp:tools: urn, the tool runs it, and the tool's arguments are this one.
    needs names the grants the agent must be given, such as project/read, which its config's grants must list."""

    agent: str = ""
    request: str = ""
    library: Library = dataclasses.field(default_factory=Library)
    source: Optional[PrimarySource] = None
    history: list = dataclasses.field(default_factory=list)
    frame: str = ""
    tool: Optional[str] = None
    defaulted: bool = False
    needs: list = dataclasses.field(default_factory=list)

    def __post_init__(self):
        # a source and refs given as json, as they come over rpc or MCP
        self.library = Library.of(self.library)
        if isinstance(self.source, str):
            self.source = PrimarySource(ref=self.source) if self.source else None
        elif isinstance(self.source, dict):
            self.source = PrimarySource.from_json(self.source)

    def __repr__(self) -> str:
        who = (self.agent or "default") + (" (defaulted)" if self.defaulted else "")
        return shown(
            "AIL",
            who,
            brief(self.request),
            source=self.source and self.source.ref,
            library=str(self.library) if self.library else "",
            history=len(self.history),
            frame=brief(self.frame, 24) if self.frame else "",
            tool=self.tool,
            needs="[%s]" % ", ".join(self.needs) if self.needs else "",
        )

    def to_json(self) -> dict:
        """As json, the source by its urn."""
        return dict(
            dataclasses.asdict(self), library=self.library.to_json(), source=self.source.ref if self.source else None
        )

    @property
    def actor(self) -> str:
        """What ran it, by urn: its tool, else the first prompt of its library; empty for neither."""
        return self.tool or self.library.first_prompt

    @property
    def tags(self) -> dict:
        """The tags a reply carries for what ran it: the agent and the tool, by name, or without a tool the first prompt
        of its library, by urn; the agent's model when its config names one, and whether the agent was the default.
        None with neither a tool nor a prompt."""
        if not self.actor:
            return {}
        ran = {"tool": mcp.Urn.parse(self.tool).name} if self.tool else {"prompt": self.library.first_prompt}
        tags = dict({"agent": self.agent}, **ran)
        try:
            model = Agent.named(self.agent).model
        except Agent.Exception:
            model = None
        if model:
            tags["model"] = str(model)
        if self.defaulted:
            tags["agent-default"] = "1"
        return tags

    class Exception(RuntimeError):
        """A tool that failed or did not answer, or an instruction with nothing to ask, said in one line fit to show a
        user."""

    class Reply(Reply):
        """An agent's reply: data its text, metadata the ail as run and what became of each ref."""

        @property
        def used(self) -> list:
            return list(self.metadata.get("used") or [])

    def resolve(self) -> Pieces:
        """The pieces by value: the source as the tracker shows it, each ref of the library as the MCP item the gateway
        gives, and notes on any the agent does not get. The prompt is the request less its prompt refs, so each urn it
        names is the ref, and the label, of an item of the library."""
        items = self.library.read()
        notes, source = [], self.source
        if source:
            # read now, so a source the tracker cannot show is a note here and never a failure later
            try:
                source.text
            except (RuntimeError, ValueError) as e:
                notes.append("The %s could not be shown (%s)." % (source.label, e))
                source = None
        return Pieces(
            prompt=self.library.unprompted(self.request),
            source=source,
            items=items,
            history=list(self.history),
            notes=notes + [i.note for i in items if i.note],
        )

    def task(self):
        """The task its tool names: a tool of the registry whose reply is the agent's own text, which runs as well
        here as behind the gateway; None for any other tool."""
        owner, _, name = mcp.Urn.parse(self.tool).name.removeprefix("tkt/").rpartition("/")
        found = harness.Tool.registered(name)
        return found if found is not None and not found.HELD and found.plugin.name == owner else None

    def run(self, timeout: Optional[int] = None, cwd: Optional[str] = None) -> Reply:
        """This instruction run: by its tool when it has one, else resolved and run by its agent, by default the one
        the top-level agent key names, within timeout seconds, by default that agent's. A task runs in this process,
        so what its agent says as it works reaches this run's log; any other tool is called on the gateway. This
        class's Exception when the tool fails or there is nothing to ask; the agent's when it cannot be run or
        fails."""
        if self.tool:
            try:
                timeout = timeout or Agent.named(self.agent or config("agent") or "").timeout
            except Agent.Exception:
                timeout = DEFAULT_TIMEOUT
            task = self.task()
            if task is not None:
                LOG.info("runs task %s", self.tool, extra={"data": {"tags": self.tags, "timeout": timeout}})
                return task.run(self, timeout)
            # the tool's arguments are this instruction itself, less its tool; a harness tool sends its reply as json
            LOG.info("calls tool %s", self.tool, extra={"data": {"tags": self.tags, "timeout": timeout}})
            LOG.debug("arguments to %s", self.tool, extra={"data": dict(self.to_json(), tool=None)})
            out = Client(timeout=timeout + 20).request(
                "tools/call", {"name": mcp.Urn.parse(self.tool).name, "arguments": dict(self.to_json(), tool=None)}
            )
            text = "\n".join(c.get("text", "") for c in out.get("content") or [] if isinstance(c, dict))
            if out.get("isError"):
                raise AIL.Exception(text.strip() or "the tool failed")
            return harness.Tool.Reply.from_json(json.loads(text))
        if not self.request.strip() and not self.library and not self.source:
            raise AIL.Exception("an instruction needs a request, a ref or a source")
        ran = dataclasses.replace(self, agent=self.agent or config("agent") or "")
        agent = Agent.named(ran.agent)
        agent.check(self.needs)
        pieces = self.resolve()
        if self.frame:
            pieces.metadata = dict({"frame": self.frame}, **pieces.metadata)
        LOG.info(
            "resolved for agent %s",
            ran.agent,
            extra={
                "data": {
                    "source": self.source.ref if self.source else None,
                    "library": [r.ref for r in self.library.refs],
                    "history": len(pieces.history),
                    "notes": pieces.notes,
                    "metadata": pieces.metadata,
                    "prompt_chars": len(pieces.prompt),
                }
            },
        )
        LOG.debug("prompt for agent %s", ran.agent, extra={"data": told(pieces.prompt)})
        text = agent.run(
            pieces,
            timeout=timeout,
            cwd=cwd or os.path.dirname(os.environ.get("TKT_DB") or "") or None,
            needs=self.needs,
        )
        return AIL.Reply(data=text, metadata={"ail": ran.to_json(), "used": pieces.used})
