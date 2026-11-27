"""Tools: prompts made tools."""

import dataclasses
import importlib
from typing import Any, Optional

from libtkt import Registry, mcp

from .reply import Reply

# each tool, by its name
TOOLS = Registry()


class Tool:
    """A prompt made a tool: the prompt, by its urn:tkt:mcp:prompts: urn and bound to arguments, frames the aql query whose
    data the decorated function renders; agent is a preference. The function's docstring describes it."""

    def __init__(self, prompt: str, aql: Any = None, agent: str = "", arguments: Optional[dict] = None, **extra):
        self.prompt, self.aql, self.agent = prompt, aql, agent
        self.arguments, self.extra, self.fn, self.name = dict(arguments or {}), extra, None, ""

    class Reply(Reply):
        """A tool's reply: data what its function made of the query's reply, metadata the query's with the tool's own."""

    def __call__(self, fn):
        self.fn, self.name = fn, fn.__name__
        # the plugin publishing it is the one whose library defines the function
        self.plugin = importlib.import_module(fn.__module__.rsplit(".", 1)[0]).plugin
        self.description = " ".join((fn.__doc__ or "").split()) or "The %s tool" % self.name
        TOOLS[self.name] = self
        return self

    def query(self, instruction, timeout: int = 300):
        """The instruction, framed by this tool's prompt, filled into its aql and run, as the query's reply, before
        the function makes anything of it; its metadata has the tool, prompt and agent added. The query's Exception
        when no valid data came back."""
        agent = instruction.agent or self.agent
        framed = dataclasses.replace(
            instruction, tool=None, agent=agent, frame=mcp.prompt_text(self.prompt, self.arguments)
        )
        got = self.aql.about(framed, timeout).run()
        made = {"name": self.name, "prompt": self.prompt, "arguments": self.arguments, "agent": agent}
        got.metadata["tool"] = made
        return got

    def run(self, instruction, timeout: int = 300) -> "Tool.Reply":
        """The query's reply passed on as what the function makes of it, with the query's metadata."""
        got = self.query(instruction, timeout)
        return Tool.Reply(data=self.fn(got), metadata=dict(got.metadata))

    @property
    def ref(self) -> str:
        """The urn the gateway lists the tool under, by the plugin publishing it."""
        return str(mcp.Primitive.of(self.plugin.name, self.name))
