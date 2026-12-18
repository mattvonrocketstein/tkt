"""Tools: prompts made tools, and the tool urn naming any tool a urn's tool param can."""

import dataclasses
from typing import Any, Callable, Optional

import libtkt
from libtkt import Registry, config, mcp
from libtkt.urn import ResourceUrn, Urn

from .reply import Reply

# each tool, by its name
TOOLS = Registry()


def tools() -> Registry:
    """Every tool the enabled plugins define, their tools modules imported."""
    from libtkt import hub

    for p in hub.found_plugins():
        if p.get("enabled") is not False:
            libtkt.discover(p["name"], "tools")
    return TOOLS


class ToolUrn(Urn, kind="tool"):
    """A tool, urn:tkt:tool:<namespace>:<name>, its namespace saying who resolves the name: empty, the registry of
    every plugin's Tool; a plugin's name, that plugin; self, an activity a urn does on itself, as move; websockets, js
    and python, code on the server, in the page, or a callable. A bare name is in the empty namespace. Tool.resolve
    follows it."""

    noun_given = "tool"
    RESERVED = ("self", "websockets", "js", "python")

    @property
    def namespace(self) -> str:
        return self.id.partition(":")[0] if ":" in self.id else ""

    @property
    def name(self) -> str:
        return self.id.partition(":")[2] if ":" in self.id else self.id

    def owner(self):
        """The plugin's library its namespace names, None for the empty or a reserved one; ValueError for a namespace
        that is neither."""
        if not self.namespace or self.namespace in self.RESERVED:
            return None
        from libtkt import hub

        lib = libtkt.library(self.namespace)
        if lib is None and self.namespace not in {p["name"] for p in hub.found_plugins()}:
            raise ValueError(
                "not a tool: %s; its namespace is no plugin, nor one of %s" % (self, ", ".join(self.RESERVED))
            )
        return lib

    @property
    def href(self) -> str:
        """Its page, as the plugin of its namespace gives it; empty for a tool with none."""
        lib = self.owner() if self.name else None
        made = lib.tool(self.name) if lib is not None and callable(getattr(lib, "tool", None)) else None
        return getattr(made, "href", "") or ""


class Tool:
    """A prompt made a tool: the prompt, by its urn:tkt:mcp:prompts: urn and bound to arguments, or given as its text,
    frames the aql query whose data the decorated function renders. agent is a preference, which the harness's tools
    config overrides by the tool's name, and an instruction's own agent overrides in turn; needs
    the capabilities whatever agent runs it must grant. prepare, given, makes each instruction into the one the tool
    runs, such as with more of its library. The function's docstring describes it. A tool's reply is data, held to
    its aql's schema whatever model gave it, so a tool is declared with an aql; a task is the kind that is not."""

    # whether the reply is data held to a schema, which a task's is not
    HELD = True
    # whether a step running it writes its reply into the urn's field; one that does not makes its result itself
    WRITES = True

    def __init__(
        self,
        prompt: str,
        aql: Any = None,
        agent: str = "",
        arguments: Optional[dict] = None,
        needs=(),
        prepare: Optional[Callable] = None,
        **extra,
    ):
        self.prompt, self.aql, self.agent, self.needs, self.prepare = prompt, aql, agent, list(needs), prepare
        self.arguments, self.extra, self.fn, self.name = dict(arguments or {}), extra, None, ""

    class Reply(Reply):
        """A tool's reply: data what its function made of the query's reply, metadata the query's with the tool's own."""

    @classmethod
    def declare(cls, *args, **kwargs) -> Callable[[Callable], "Tool"]:
        """A decorator making the function a tool of this class, made of these arguments, and registering it by the
        function's name. ValueError for a tool with no aql, and for a task with one."""

        def declared(fn) -> "Tool":
            made = cls(*args, **kwargs)
            if cls.HELD and made.aql is None:
                raise ValueError("%s is a tool, its reply data held to a schema: it needs an aql" % fn.__name__)
            if not cls.HELD and made.aql is not None:
                raise ValueError("%s is a task, its reply the agent's own text: it takes no aql" % fn.__name__)
            made.fn, made.name = fn, fn.__name__
            # the plugin publishing it is the one whose library defines the function, in a concern of it or not
            made.plugin = libtkt.library(libtkt.owner(fn.__module__)).plugin
            made.description = " ".join((fn.__doc__ or "").split()) or "The %s tool" % made.name
            TOOLS[made.name] = made
            return made

        return declared

    @classmethod
    def resolve(cls, urn) -> Any:
        """What a tool urn leads to: a Tool of the registry, a plugin's own answer for its namespace, the acted_ method
        for self, the urn itself for a tool that runs in the page, a callable or over websockets. ValueError for a
        urn that leads nowhere, naming where a tool of its name is."""
        urn = ToolUrn.load(urn)
        if not urn.name:
            raise ValueError("not a tool: %s; a tool is <namespace>:<name>" % urn)
        if urn.namespace == "self":
            acted = getattr(ResourceUrn, "acted_%s" % urn.name, None)
            if acted is None:
                raise ValueError("no self tool %s%s" % (urn.name, cls.elsewhere(urn)))
            return acted
        if urn.namespace in ToolUrn.RESERVED:
            return urn
        lib = urn.owner()
        # a plugin answers for its own namespace, else its tools in the registry are its namespace
        if lib is not None and callable(getattr(lib, "tool", None)):
            made = lib.tool(urn.name)
            if made is None:
                raise ValueError("no %s tool %s%s" % (urn.namespace, urn.name, cls.elsewhere(urn)))
            return made
        got = cls.registered(urn.name)
        if got is None or (urn.namespace and got.plugin.name != urn.namespace):
            raise ValueError("no %s tool %s%s" % (urn.namespace or "registered", urn.name, cls.elsewhere(urn)))
        return got

    @staticmethod
    def registered(name: str) -> Optional["Tool"]:
        """The Tool of the name in the harness library's registry, every enabled plugin's tools imported; None for none."""
        lib = libtkt.library("harness")
        return lib.TOOLS.get(name) or lib.tool.tools().get(name)

    @classmethod
    def elsewhere(cls, urn: ToolUrn) -> str:
        """Where a tool of the urn's name is, as a did-you-mean; empty for nowhere."""
        got = cls.registered(urn.name)
        there = []
        if got is not None and urn.namespace:
            there.append("%s:%s" % (got.plugin.name, urn.name))
        if urn.namespace != "self" and hasattr(ResourceUrn, "acted_%s" % urn.name):
            there.append("self:%s" % urn.name)
        return "; did you mean %s?" % " or ".join(there) if there else ""

    def query(self, instruction, timeout: int = 300):
        """The instruction, framed by this tool's prompt, filled into its aql and run, as the query's reply, before
        the function makes anything of it; its metadata has the tool, prompt and agent added. The query's Exception
        when no valid data came back."""
        instruction = self.prepare(instruction) if self.prepare else instruction
        agent = self.agent_for(instruction)
        needs = list(dict.fromkeys(list(self.needs) + list(instruction.needs)))
        framed = dataclasses.replace(instruction, tool=None, agent=agent, needs=needs, frame=self.frame())
        # an aql given as a function is built for each instruction, so its schema can check against the request
        query = self.aql(instruction) if callable(self.aql) else self.aql
        # an aql that comes with its input keeps it, for a tool whose input is a value rather than a request
        asked = query.about(framed, timeout)
        got = (asked.but(input=query.input) if query.input else asked).run()
        made = {"name": self.name, "prompt": self.prompt, "arguments": self.arguments, "agent": agent, "needs": needs}
        got.metadata["tool"] = made
        return got

    def agent_for(self, instruction) -> str:
        """The agent it runs the instruction on: one named for the instruction, then the harness config's for this tool,
        then its own preference; an agent the instruction was only defaulted to comes last."""
        if instruction.agent and not instruction.defaulted:
            return instruction.agent
        return self.configured_agent() or self.agent or instruction.agent

    def configured_agent(self) -> str:
        """The agent the harness's tools config names for it by the tool's name, as any plugin may contribute it;
        empty when none does."""
        found = config("plugins.harness.tools.%s.agent" % self.name)
        return found if isinstance(found, str) else ""

    def frame(self) -> str:
        """Its prompt's text: fetched from the gateway for a prompt urn, bound to its arguments; as it is otherwise."""
        if self.prompt.startswith("urn:"):
            return mcp.prompt_text(self.prompt, self.arguments)
        return self.prompt

    def run(self, instruction, timeout: int = 300) -> "Tool.Reply":
        """The query's reply passed on as what the function makes of it, with the query's metadata."""
        got = self.query(instruction, timeout)
        return Tool.Reply(data=self.fn(got), metadata=dict(got.metadata))

    @property
    def action(self) -> Optional[dict]:
        """Its one-step urn action, written as hub's urn_actions are, when its urn extra names the urns it is for: a
        Urn, a Union of them, or pattern text; with icon, label, tags and hint for its menu item, and its ask inside its
        ui. None without one."""
        urn = self.extra.get("urn")
        if urn is None:
            return None
        shown = {k: v for k, v in self.extra.items() if k in ("icon", "label", "tags", "hint", "confirm", "go")}
        if "ask" in self.extra:
            shown["ui"] = {"ask": self.extra["ask"]}
        patterns = [str(p) for p in (urn if isinstance(urn, (tuple, list)) else [urn])]
        return dict(
            shown, name=self.name, urn=patterns, steps=[{"name": self.name, "urn": "{urn};tool=%s" % self.name}]
        )

    @property
    def ref(self) -> str:
        """The urn the gateway lists the tool under, by the plugin publishing it."""
        return str(mcp.Urn.of(self.plugin.name, self.name))


class ReaderTool(Tool):
    """A tool that reads, its reply held to a schema as any tool's is: its prompt sends whatever model runs it to the project's files for what its answer rests on,
    so it needs them to read, and a model that cannot be granted that is refused before it runs. That grant is all
    its prompt may count on: not tkt, the gateway or the web, unless its own needs name them."""

    NEEDS = ("project/read",)

    def __init__(self, prompt: str, needs=(), **extra):
        super().__init__(prompt, needs=list(dict.fromkeys(list(self.NEEDS) + list(needs))), **extra)
