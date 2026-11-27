"""session's library, imported as from libtkt import session: where the context of a conversation about a source
comes together. A source is a ticket, wiki page, board or prompt, and its session is carried in its irc channel: what
is posted there when it is set up, who is invited, and what an agent asked there reads. Its urns, each a Channel:
urn:tkt:irc:<channel> names a channel, and urn:tkt:irc:<bot>@<channel> a bot in one; a channel is the path behind a #.
A source's channel is its irc view, named for its source by the letter of its kind."""

import re

from libtkt import Plugin
from libtkt.urn import Urn

plugin = Plugin("session")

SOURCED = re.compile(r"(?P<prefix>[twbps])-(?P<id>[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*)")
# Ergo caps a channel name at 64
NAMED = re.compile(r"(?:(?P<bot>[A-Za-z][A-Za-z0-9_-]{0,31})@)?(?P<chan>[^\s,#@\x07][^\s,@\x07]{0,62})")
# by source kind: the channel's letter, the id prefix it drops, how much id it keeps, and whether tkt posts the text
VIEWS = {
    "ticket": ("t", "", 10, False),
    "wiki": ("w", "", None, False),
    "kanban": ("b", "", None, False),
    "mcp": ("p", "prompts:", None, True),
    "src": ("s", "git::", None, False),
}
LETTERS = {v[0]: kind for kind, v in VIEWS.items()}


class Channel(Urn, kind="irc"):
    """One of session's urns, each naming a channel: a source's, or any other, with or without a bot in it."""

    noun_given = "irc channel"
    json_fields = ("bot", "channel")

    @classmethod
    def parse(cls, text: str, known=None) -> "Channel":
        """One of session's urns; ValueError for one that names no channel, or a source's channel that names no
        source."""
        found = super().parse(text, known)
        m = NAMED.fullmatch(found.id)
        chan = m["chan"] if m else ""
        if not m or (re.match(r"[twbps]-", chan) and not (SOURCED.fullmatch(chan) and 3 <= len(chan) <= 63)):
            raise ValueError("not a irc urn: %s" % text)
        return found

    @classmethod
    def make(cls, chan: str, bot: str = "") -> "Channel":
        """A channel, with a bot in it when one is named; ValueError for a name that is no channel."""
        name = chan.lstrip("#")
        return cls.parse(str(cls("irc", "%s@%s" % (bot, name) if bot else name)))

    @classmethod
    def named(cls, name: str):
        """A source's channel, by the channel's name, or None for a channel with no source."""
        if not (name or "").startswith("#") or not SOURCED.fullmatch(name[1:]):
            return None
        try:
            return cls.make(name)
        except ValueError:
            return None

    @classmethod
    def of(cls, src: Urn) -> "Channel":
        """The channel of a ticket, wiki page, board or prompt, its irc view; ValueError for one no channel can carry."""
        view = VIEWS.get(src.kind)
        rest = src.id[len(view[1]) :] if view and src.id.startswith(view[1]) else ""
        try:
            if not rest:
                raise ValueError
            return cls.make("%s-%s" % (view[0], rest[: view[2]]))
        except ValueError:
            raise ValueError("no irc channel for %s" % src.identity) from None

    @property
    def bot(self) -> str:
        return NAMED.fullmatch(self.id)["bot"] or ""

    @property
    def chan(self) -> str:
        return NAMED.fullmatch(self.id)["chan"]

    @property
    def channel(self) -> str:
        """The channel's name."""
        return "#" + self.chan

    @property
    def source(self) -> Urn:
        """What the channel is about, the ticket, wiki page, board or prompt, by its own urn; ValueError for a channel
        with no source."""
        m = SOURCED.fullmatch(self.chan)
        if not m:
            raise ValueError("%s has no source" % self)
        kind = LETTERS[m["prefix"]]
        return Urn(kind, VIEWS[kind][1] + m["id"]).typed

    @property
    def posts(self) -> bool:
        """Whether tkt posts its source's text in it."""
        m = SOURCED.fullmatch(self.chan)
        return bool(m) and VIEWS[LETTERS[m["prefix"]]][3]

    @property
    def primary(self):
        """Its source by reference, as an instruction takes it."""
        from libtkt import harness

        return harness.PrimarySource(ref=str(self.source))

    def exists(self) -> bool:
        return self.source.exists()

    def topic(self) -> tuple:
        """The channel's topic, its source's urn, and the text tkt posts in it, if any."""
        src = self.primary
        return src.ref, src.text if self.posts else None


def client(host: str, channels=(), singleton: bool = False) -> str:
    """gamja on this host as the user, joining these channels, else the autojoin ones; a widget's own client gets a
    nick with a random suffix, and the singleton keeps its nick and channels in the browser."""
    from libtkt import bots, ui
    from libtkt.ircd import util as ircd

    return ui.gamja(
        ircd.websocket(host), ircd.nick(suffix=not singleton), channels, bots.autojoin(), "local" if singleton else ""
    )

FRAME = """You are {agent}, answering on IRC in {channel} for {nick}.
Answer briefly in markdown, which the channel renders: code, diagrams and any other source go in a fenced block named
for its language, such as ```mermaid for a diagram. This is read-only: change nothing, neither files nor tickets."""
# how many lines of a channel's history an agent reads, and how much of a long reply is kept
HISTORY, REPLY = 40, 4000


def seed(found):
    """Each source's channel set up, unregistered: its topic, every invited bot invited, and its source's text posted
    where its class posts it."""
    from libtkt.bots import BOTS
    from libtkt.ircd import util as ircd

    topics, said = {}, {}
    for u in found:
        topics[u.channel], text = u.topic()
        if text:
            said[u.channel] = text
    if topics:
        ircd.seed(topics, invite=[b.nick for b in BOTS.filter(invited=True)], register=False, say=said)


def context(channel: str) -> dict:
    """What an agent asked in a channel reads as its source: its kind (ticket, wiki page, board, prompt, or empty),
    name and line count."""
    found = Channel.named(channel)
    source = found and found.primary
    if not source:
        return {"kind": "", "name": "", "lines": 0}
    return {"kind": source.noun, "name": source.id, "urn": source.ref, "lines": len(source.text.splitlines())}


def ask(bot: str, channel: str, text: str, nick: str = "", history=()) -> dict:
    """One read-only run on a line said to a bot: the line parsed as a command, bound to an instruction with the
    channel's source and history, and executed. The reply is the run's output, its last part when it is long."""
    import json

    from libtkt import harness
    from libtkt.bots import BOTS
    from libtkt.harness.aql import AQL

    said = [str(line) for line in history if str(line).strip()][-HISTORY:]
    frame = FRAME.format(agent=bot, channel=channel or "a query", nick=nick or "someone")
    found = Channel.named(channel)
    try:
        instruction = harness.Command.parse(text, bot=bot).bind(BOTS.values(), found and found.primary, said, frame)
    except harness.Command.Exception as e:
        return {"code": 1, "reply": str(e)}
    try:
        reply = instruction.run()
    except (harness.AIL.Exception, harness.Agent.Exception, AQL.Exception) as e:
        return {"code": 1, "reply": str(e), "tags": instruction.tags}
    out = reply.data if isinstance(reply.data, str) else json.dumps(reply.data, indent=2)
    return {"code": 0, "reply": out[-REPLY:], "tags": instruction.tags}
