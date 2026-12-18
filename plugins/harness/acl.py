"""The agent command language: one line as said to a bot, and the instruction it binds to under the config."""

import dataclasses
import re
from typing import Optional

from urllib.parse import parse_qsl

import libtkt
from libtkt import log
from libtkt.urn import TRAILING, Urn

from . import brief, shown
from .agent import SKILLED, Agent
from .ail import AIL
from .library import Ref
from .source import PrimarySource

_COMMAND_BOT = re.compile(r"^@([A-Za-z][A-Za-z0-9_-]{0,31})[:,]?$")
_COMMAND_NICK = re.compile(r"^([A-Za-z][A-Za-z0-9_-]{0,31})[:,]$")
_COMMAND_AGENT = re.compile(r"^:([A-Za-z][A-Za-z0-9_-]{0,31})$")


@libtkt.dataclass
class Command:
    """One line of the agent command language, as said to a bot: its addressee, the agent it names after a colon, its
    refs by urn, and the request. It knows nothing of the config; bind does."""

    bot: str = ""
    agent: Optional[str] = None
    refs: list[Ref] = dataclasses.field(default_factory=list)
    request: str = ""

    def __post_init__(self):
        self.refs = [Ref.of(r) for r in self.refs]

    class Exception(RuntimeError):
        """A command no agent can run under the config, said in one line fit to show a user."""

    def __repr__(self) -> str:
        return shown(
            "Command",
            "@" + self.bot if self.bot else None,
            ":" + self.agent if self.agent else None,
            brief(self.request),
            refs="[%s]" % ", ".join(r.ref for r in self.refs) if self.refs else "",
        )

    @classmethod
    def parse(cls, line: str, bots=()) -> "Command":
        """A line, by its words alone: a leading @<bot>, or <bot>: or <bot>, for a nick in bots; then a leading
        :<agent>; each !<urn> or bare urn: once, as a ref whose query string after a ? is its arguments; and the rest
        as the request, with every ref named in place by its identity."""
        words, refs, rest = (line or "").split(), [], []
        bot = cls.addressee(words[0], bots) if words else ""
        words = words[1:] if bot else words
        agent = _COMMAND_AGENT.match(words[0]).group(1) if words and _COMMAND_AGENT.match(words[0]) else None
        for w in words[1:] if agent else words:
            ref = cls.ref(w)
            if not ref:
                rest.append(w)
                continue
            if all(r.ref != ref.ref for r in refs):
                refs.append(ref)
            rest.append(ref.ref)
        return cls(bot=bot, agent=agent, refs=refs, request=" ".join(rest))

    @staticmethod
    def addressee(word: str, bots=()) -> str:
        """The bot a line's first word names: @<bot> with or without a colon or comma, or <bot>: or <bot>, when bots
        knows the nick, since any word may end in a colon; empty for any other word."""
        said = _COMMAND_BOT.match(word)
        if said:
            return said.group(1)
        named = _COMMAND_NICK.match(word)
        known = {str(b).lower() for b in bots}
        return named.group(1) if named and named.group(1).lower() in known else ""

    @staticmethod
    def ref(word: str) -> Optional[Ref]:
        """The ref a word says, as !<urn> or a bare urn:, less trailing punctuation; None for any other word."""
        body = word[1:] if word.startswith("!") else word if word.startswith("urn:") else None
        said, _, query = (body or "").rstrip(TRAILING).partition("?")
        try:
            return Ref(ref=str(Urn.parse(said).identity), arguments=dict(parse_qsl(query))) if body else None
        except ValueError:
            return None

    def bind(self, bots: list, source: Optional[PrimarySource] = None, history: tuple = (), frame: str = "") -> AIL:
        """The instruction this command makes under the config: an agent's bot runs its agent, and :<agent> to it is an
        error; a tool bot, one of bots whose kind is tool, runs its tool on the agent named, else the agent of its own
        name when there is one, else the default agent; the account's bot, whose kind is account, runs the prompts it
        is given on the agent named, else the default, and refuses a line with none. This class's Exception when no
        agent can run it."""
        named = Agent.configs()
        tools = {b.nick: b.tool for b in bots if b.kind == "tool"}
        accounts = {b.nick for b in bots if b.kind == "account"}
        if self.bot in accounts and not any(r.prompt for r in self.refs):
            raise Command.Exception(
                "%s runs prompts; give one, as @%s !urn:tkt:mcp:prompts:<name>" % (self.bot, self.bot)
            )
        if self.bot in tools or self.bot in accounts:
            own = self.bot if self.bot in tools and self.bot in named else ""
            agent = self.agent or own or Agent.default_name()
            if not agent:
                raise Command.Exception(
                    "%s runs on an agent and the config names no default; name one, as @%s :<agent> %s"
                    % (self.bot, self.bot, self.request)
                )
            tool = tools.get(self.bot)
        else:
            if self.agent:
                raise Command.Exception(
                    "%s is an agent; :%s names the agent a tool bot runs on" % (self.bot, self.agent)
                )
            agent, tool = self.bot, None
        defaulted = (self.bot in tools or self.bot in accounts) and not self.agent
        if agent not in named:
            raise Command.Exception("no agent %s in the config" % agent)
        log("harness.acl").info(
            "bound %s",
            self.bot,
            extra={
                "data": {
                    "agent": agent,
                    "tool": tool,
                    "defaulted": defaulted,
                    "request": self.request,
                    "refs": [r.ref for r in self.refs],
                    "source": source.ref if source else None,
                    "history": len(history),
                }
            },
        )
        return AIL(
            agent=agent,
            request=self.request,
            library=list(self.refs),
            source=source,
            history=list(history),
            frame="" if tool else frame,
            tool=tool,
            defaulted=defaulted,
            needs=[] if tool else Agent.named(agent).able(SKILLED),
        )
