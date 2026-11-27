"""The agent command language: one line as said to a bot, and the instruction it binds to under the config."""

import dataclasses
import re
from typing import Optional

from urllib.parse import parse_qsl

import libtkt
from libtkt.urn import TRAILING, Urn

from . import brief, shown
from .agent import Agent
from .ail import AIL
from .source import PrimarySource

COMMAND_AGENT = re.compile(r"^:([A-Za-z][A-Za-z0-9_-]{0,31})$")


@libtkt.dataclass
class Command:
    """One line of the agent command language, as said to a bot: its addressee, the agent it names after a colon, its
    refs by urn, and the request. It knows nothing of the config; bind does."""

    bot: str = ""
    agent: Optional[str] = None
    refs: list = dataclasses.field(default_factory=list)
    request: str = ""

    class Exception(RuntimeError):
        """A command no agent can run under the config, said in one line fit to show a user."""

    def __repr__(self) -> str:
        return shown(
            "Command",
            "@" + self.bot if self.bot else None,
            ":" + self.agent if self.agent else None,
            brief(self.request),
            refs="[%s]" % ", ".join(r["ref"] for r in self.refs) if self.refs else "",
        )

    @classmethod
    def parse(cls, text: str, bot: str = "") -> "Command":
        """The line less its mention: a leading :<agent>; each !<urn> once, as a ref whose query string after a ? is
        its arguments; and the rest as the request, with any ref but a prompt named in place."""
        from libtkt import mcp

        words, refs, rest = (text or "").split(), [], []
        agent = COMMAND_AGENT.match(words[0]).group(1) if words and COMMAND_AGENT.match(words[0]) else None
        for w in words[1:] if agent else words:
            said, _, query = w[1:].rstrip(TRAILING).partition("?")
            try:
                ref = str(Urn.parse(said).identity) if w.startswith("!") else None
            except ValueError:
                ref = None
            if not ref:
                rest.append(w)
                continue
            if all(r["ref"] != ref for r in refs):
                refs.append({"ref": ref, "arguments": dict(parse_qsl(query))})
            found = mcp.primitive(ref)
            if not (found and found.primitive == "prompts"):
                rest.append(ref)
        return cls(bot=bot, agent=agent, refs=refs, request=" ".join(rest))

    def bind(self, bots: list, source: Optional[PrimarySource] = None, history: tuple = (), frame: str = "") -> AIL:
        """The instruction this command makes under the config: an agent's bot runs its agent, and :<agent> to it is an
        error; a tool bot, one of bots whose kind is tool, runs its tool on the agent named, else the default agent.
        This class's Exception when no agent can run it."""
        named = Agent.configs()
        tools = {b.nick: b.tool for b in bots if b.kind == "tool"}
        if self.bot in tools:
            agent = self.agent or Agent.default_name()
            if not agent:
                raise Command.Exception(
                    "%s runs on an agent and the config names no default; name one, as @%s :<agent> %s"
                    % (self.bot, self.bot, self.request)
                )
            tool = tools[self.bot]
        else:
            if self.agent:
                raise Command.Exception(
                    "%s is an agent; :%s names the agent a tool bot runs on" % (self.bot, self.agent)
                )
            agent, tool = self.bot, None
        if agent not in named:
            raise Command.Exception("no agent %s in the config" % agent)
        return AIL(
            agent=agent,
            request=self.request,
            library=list(self.refs),
            source=source,
            history=list(history),
            frame="" if tool else frame,
            tool=tool,
            defaulted=bool(tool and not self.agent),
        )
