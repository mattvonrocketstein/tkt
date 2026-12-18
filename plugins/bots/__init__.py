"""bots' library, imported as from libtkt import bots: every bot tkt runs on the ircd service, an agent's or a tool's,
each one Bot, and the channels they sit in: one per inference engine, and every channel the bots service seeds, each
with its topic. Each is worked out afresh on each use, and away from the tracker, as in the bot container, read through
its jsonrpc."""

import dataclasses
import os
import re
from typing import Optional

import libtkt
from libtkt import Plugin, Registry
from libtkt.ircd.util import NICK

# its sopel folder holds the bots the bots service runs: tkt's own, and the one every agent's and tool's bot runs
plugin = Plugin("bots")

AGENT, TOOL, ACCOUNT = "agent", "tool", "account"
ALL, MODELS, TOOLS = "#all", "#models", "#tools"
# the tkt account: always on in Ergo, seeding and speaking for tkt, its bot at home in #tkt
SELF, SELF_HOME = "tkt", "#tkt"
# the channels every bot shares, which tkt stays in once it has seeded them
SHARED = (ALL, MODELS, TOOLS, SELF_HOME)
# the kinds whose bare urns the tkt account's bot owns
OWNED = ("ticket", "wiki")


def owned(line: str, kinds=None) -> list:
    """The urns in a line that the tkt account's bot owns: a ticket's or a wiki page's said bare, with no view and no
    param, so never one said to a bot; each once, in order."""
    from libtkt.urn import Urn

    return list(dict.fromkeys(u for u in Urn.find(line, kinds) if u.kind in OWNED and not u.view and not u.params))


def _local() -> bool:
    """Whether the tracker is here, else it is reached through its jsonrpc."""
    return os.path.exists(os.environ.get("TKT_DB") or "")


def _config(path: str):
    from libtkt import config, jsonrpc

    return config(path) if _local() else jsonrpc.config(path)


def _engine_channel(engine) -> Optional[str]:
    """The channel for one inference engine, #<engine>, or None for an engine name a channel cannot carry."""
    channel = "#%s" % engine
    return channel if isinstance(engine, str) and re.fullmatch(r"#[A-Za-z0-9_.\-]{1,63}", channel) else None


def _engine_of(spec, services) -> Optional[str]:
    """An inference agent's engine channel, one whose backend is an inference service, else None."""
    if not isinstance(spec, dict) or not isinstance(services, dict) or not isinstance(spec.get("backend"), str):
        return None
    svc = services.get(spec["backend"])
    return _engine_channel(svc.get("engine")) if isinstance(svc, dict) and svc.get("kind") == "inference" else None


@libtkt.dataclass(frozen=True)
class Bot:
    """A bot: its nick, its kind, an agent's bot running its agent, a tool's bot running its tool by urn, or the tkt
    account's own, always on; whether it answers lines that mention no bot, and the channels it joins, its home first
    after #all."""

    nick: str = ""
    kind: str = AGENT
    tool: str = ""
    default: bool = False
    joins: list = dataclasses.field(default_factory=list)

    id = property(lambda self: self.nick)

    @property
    def home(self) -> str:
        """The channel it is at home in, where every line is said to it: #tkt for the tkt account, #tool-<nick> for a
        tool's bot, else #agent-<nick>."""
        if self.kind == ACCOUNT:
            return SELF_HOME
        return "#%s-%s" % (TOOL if self.kind == TOOL else AGENT, self.nick)

    @property
    def invited(self) -> bool:
        """Whether a source's channel invites it: every bot but the tkt account's, which sets the channel up itself."""
        return self.kind != ACCOUNT

    def at(self, channel: str = ""):
        """The bot in a channel, its home unless given, as urn:tkt:irc:<nick>@<channel>."""
        from libtkt.session import Channel

        return Channel.make(channel or self.home, bot=self.nick)

    @classmethod
    def declare(cls, nick: str, tool: str) -> "Bot":
        """A tool's bot, declared once in a plugin's bots module, which importing it adds to every bot there is."""
        bot = cls(nick=nick, kind=TOOL, tool=tool, joins=[ALL, "#tool-%s" % nick, TOOLS])
        _DECLARED.append(bot)
        return bot


_DECLARED: list = []


def _declare_all():
    """Each configured plugin's bots module and each of its concerns', imported, so the tool bots they declare are among
    the declared."""
    import libtkt

    for name in _config("plugins") or {}:
        libtkt.discover(name, "bots")


def _both(agent: Bot, tool: Optional[Bot]) -> Bot:
    """The one bot of a nick that names an agent and a tool: the tool's, at home where the tool's is, in the agent's
    other channels too, answering unmentioned lines when the agent's does; the agent's own for a nick with no tool."""
    if tool is None:
        return agent
    joins = list(dict.fromkeys(tool.joins + [c for c in agent.joins if c != agent.home]))
    return dataclasses.replace(tool, default=agent.default, joins=joins)


def _bots() -> dict:
    """The tkt account's bot, then each agent's the config names, then each declared one, those whose name is a nick,
    by nick. A nick that names an agent and a declared tool is one bot, the tool's, which runs its tool on that agent
    unless a line names another."""
    if not _local():
        from libtkt import jsonrpc

        return {b["nick"]: Bot.from_json(b) for b in jsonrpc.call("bots.list", {}) or []}
    from libtkt import harness

    _declare_all()
    agents, services = harness.Agent.configs(), _config("services") or {}
    default = harness.Agent.default_name()
    out = [Bot(nick=SELF, kind=ACCOUNT, joins=[ALL, SELF_HOME])]
    declared = {b.nick.lower(): b for b in reversed(_DECLARED)}
    made = [
        _both(
            Bot(
                nick=n,
                default=n == default,
                joins=[ALL, "#agent-%s" % n, MODELS] + [c for c in [_engine_of(s, services)] if c],
            ),
            declared.get(n.lower()),
        )
        for n, s in agents.items()
    ] + _DECLARED
    for b in made:
        if NICK.match(b.nick) and all(b.nick.lower() != o.nick.lower() for o in out):
            out.append(b)
    return {b.nick: b for b in out}


# every bot, by nick
BOTS = Registry(read=_bots)


def _engines() -> dict:
    """One channel per inference engine the services name, deduped, in config order, each with its topic."""
    out = {}
    services = _config("services") or {}
    for cfg in services.values() if isinstance(services, dict) else ():
        channel = (
            _engine_channel(cfg.get("engine")) if isinstance(cfg, dict) and cfg.get("kind") == "inference" else None
        )
        if channel:
            out.setdefault(channel, "the %s inference servers and the agents they back" % cfg["engine"])
    return out


def _channels() -> dict:
    """Those the config names under plugins.bots.channels, then each agent's and tool's bot's home, then each engine's.
    A bot's home the config gives no topic has its bot's urn as one, a tool's bot's that of its tool, and any other
    it names without one, as those the bots share and the events channels, has its own on the server."""
    from libtkt.session import Channel

    listed = _config("plugins.bots.channels") or {}
    out = {c: (v or {}).get("topic", "") for c, v in listed.items()} if isinstance(listed, dict) else {}
    for b in BOTS.values():
        if b.invited or b.home in out:
            out[b.home] = out.get(b.home) or b.tool or str(b.at())
    for c in out:
        out[c] = out[c] or str(Channel.make(c))
    for c, topic in _engines().items():
        out.setdefault(c, topic)
    return out


# each inference engine's channel, and every channel the bots service seeds, each with its topic
ENGINES = Registry(read=_engines)
CHANNELS = Registry(read=_channels)


def autojoin() -> list:
    """The channels a web client joins when it is given none: those plugins.bots.channels names, then each agent's home."""
    listed = plugin.config("channels")
    return (list(listed) if isinstance(listed, dict) else []) + [b.home for b in BOTS.filter(kind=AGENT)]


def dev_mount(stack) -> dict:
    """With the plugin in a host folder, as TKT_PLUGINS gives it, the bot container runs the plugins from there, so an
    edit needs only a restart."""
    here = stack.plugin.dir or ""
    if here.startswith("/zip") or not os.path.isdir(here):
        return {}
    plugins = os.path.dirname(here)
    return {
        "services": {"bot": {"environment": {"TKT_PLUGINS": plugins}, "volumes": ["%s:%s:ro" % (plugins, plugins)]}}
    }


plugin.compose.overlays.append(dev_mount)


def sopel_dir() -> str:
    """The sopel bots' folder, this plugin's sopel folder unless TKT_IRC_BOTS names another."""
    return os.environ.get("TKT_IRC_BOTS") or os.path.join(plugin.dir, "sopel")
