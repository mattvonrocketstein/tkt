"""session's library, imported as from libtkt import session: where the context of a conversation about a source
comes together. A source is a ticket, wiki page, board or prompt, and its session is carried in its irc channel: what
is posted there when it is set up, who is invited, and what an agent asked there reads. Its urns, each a Channel:
urn:tkt:irc:<channel> names a channel, and urn:tkt:irc:<bot>@<channel> a bot in one; a channel is the path behind a #.
A source's channel is its irc view, named for its source by the letter of its kind."""

import os
import re

from libtkt import Plugin
from libtkt.urn import Urn

plugin = Plugin("session")

SOURCED = re.compile(r"(?P<prefix>[twbpos])-(?P<id>[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*)")
# a ticket's section has a channel of its own, by the ticket's short id and the section's slug
SECTIONED = re.compile(r"ts-(?P<id>[0-9a-f]{10})-(?P<at>[a-z0-9][a-z0-9-]*)")
# Ergo caps a channel name at 64
NAMED = re.compile(r"(?:(?P<bot>[A-Za-z][A-Za-z0-9_-]{0,31})@)?(?P<chan>[^\s,#@\x07][^\s,@\x07]{0,62})")
# by the channel's letter: its source's kind, the id prefix it drops, how much id it keeps, and whether tkt posts the text
VIEWS = {
    "t": ("ticket", "", 10, False),
    "w": ("wiki", "", None, False),
    "b": ("kanban", "", None, False),
    "p": ("mcp", "prompts:", None, True),
    "o": ("mcp", "tools:", None, False),
    "s": ("src", "git::", None, False),
}


def in_git(src: Urn) -> Urn:
    """A file on disk inside this repo as its working tree's git src, so it shares that file's channel; any other urn
    as it is."""
    import os

    from libtkt.kinds.src import fs_root, repo

    if src.kind != "src":
        return src
    provider, meta, path = src.typed.parts()
    rel = os.path.relpath(os.path.join(fs_root(), path), repo()) if provider == "fs" and not meta else ".."
    return src if rel == ".." or rel.startswith("../") else Urn("src", "git::" + rel).typed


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
        if not m or (
            re.match(r"[twbpos]-|ts-", chan)
            and not ((SECTIONED.fullmatch(chan) or SOURCED.fullmatch(chan)) and 3 <= len(chan) <= 63)
        ):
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
        if not (name or "").startswith("#") or not (SECTIONED.fullmatch(name[1:]) or SOURCED.fullmatch(name[1:])):
            return None
        try:
            return cls.make(name)
        except ValueError:
            return None

    @classmethod
    def of(cls, src: Urn) -> "Channel":
        """The channel of a ticket, wiki page, board or prompt, its irc view, or of one section of a ticket; ValueError
        for one no channel can carry."""
        at = src.params.get("at", "")
        src = in_git(src)
        if at and src.kind == "ticket":
            try:
                return cls.make("ts-%s-%s" % (src.id[:10], at))
            except ValueError:
                raise ValueError("no irc channel for %s#%s" % (src.identity, at)) from None
        found = [
            (k, v) for k, v in VIEWS.items() if v[0] == src.kind and src.id.startswith(v[1]) and src.id[len(v[1]) :]
        ]
        try:
            if not found:
                raise ValueError
            letter, view = found[0]
            return cls.make("%s-%s" % (letter, src.id[len(view[1]) :][: view[2]]))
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
        s = SECTIONED.fullmatch(self.chan)
        if s:
            return Urn("ticket", s["id"], "", {"at": s["at"]}).typed
        m = SOURCED.fullmatch(self.chan)
        if not m:
            raise ValueError("%s has no source" % self)
        view = VIEWS[m["prefix"]]
        return Urn(view[0], view[1] + m["id"]).typed

    @property
    def posts(self) -> bool:
        """Whether tkt posts its source's text in it."""
        if SECTIONED.fullmatch(self.chan):
            return True
        m = SOURCED.fullmatch(self.chan)
        return bool(m) and VIEWS[m["prefix"]][3]

    @property
    def primary(self):
        """Its source by reference, as an instruction takes it."""
        from libtkt import harness

        return harness.PrimarySource(ref=str(self.source))

    def exists(self) -> bool:
        return self.source.exists()

    def topic(self) -> tuple:
        """The channel's topic, its source's urn, and the text tkt posts in it, if any: a section's channel gets the
        section's text and a pointer to its ticket's own channel."""
        src = self.primary
        if not self.posts:
            return src.ref, None
        s = SECTIONED.fullmatch(self.chan)
        return src.ref, src.text + ("\n\nThe ticket's channel: #t-%s" % s["id"] if s else "")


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
    where its class posts it. The tkt account stays in it, so its bot hears what is said there, and leaves as the
    other bots do, once no person is left."""
    from libtkt.bots import BOTS
    from libtkt.ircd import util as ircd

    topics, said = {}, {}
    for u in found:
        topics[u.channel], text = u.topic()
        if text:
            said[u.channel] = text
    if topics:
        invite = [b.nick for b in BOTS.filter(invited=True)]
        ircd.seed(topics, invite=invite, register=False, say=said, keep=list(topics))


def context(channel: str) -> dict:
    """What an agent asked in a channel reads as its source: its kind (ticket, wiki page, board, prompt, or empty),
    name and line count."""
    found = Channel.named(channel)
    source = found and found.primary
    if not source:
        return {"kind": "", "name": "", "lines": 0}
    return {"kind": source.noun, "name": source.id, "urn": source.ref, "lines": len(source.text.splitlines())}


# the action an ask's job is named for, and what a job's id looks like
ASK, JOB = "ask", re.compile(r"\d{8}-\d{6}-\d+(-\d+)?")


def begin(bot: str, channel: str = "", text: str = "", root=None):
    """The job of one ask, started before its run, so that whoever asks can name it while the run goes on: for the
    channel's source when it has one, with the bot and channel in its job.json."""
    from libtkt.jobs import ledger

    found = Channel.named(channel)
    src = found.source if found else None
    return ledger.Ledger.start(
        ASK,
        ticket=src.id if src and src.kind == "ticket" else "",
        wiki_page=src.id if src and src.kind == "wiki" else "",
        context={"bot": bot, "channel": channel},
        cmd=("@%s %s" % (bot, text)).strip(),
        plugin="session",
        root=root,
        urn=str(src) if src else "",
        bot=bot,
        channel=channel,
        **asks(bot),
    )


def asks(bot: str) -> dict:
    """The agent and model an agent's bot, or the account's through the default agent, asks; empty for a tool bot or one
    whose agent names no model."""
    from libtkt import harness
    from libtkt.bots import ACCOUNT, BOTS

    found = BOTS.get(bot)
    name = harness.Agent.default_name() if found and found.kind == ACCOUNT else bot
    model = model_of(name or "")
    return {"agent": name, "model": model} if model else {}


def model_of(name: str):
    """The model the agent of that name asks, by its config's model or else its command's --model; the default agent's
    for no name; None when it names none."""
    import re

    from libtkt import harness

    name = name or harness.Agent.default_name() or ""
    spec = harness.Agent.configs().get(name)
    try:
        agent = harness.Agent.of(spec, name) if spec else None
    except harness.Agent.Exception:
        return None
    cmd = " ".join(agent.cmd) if agent and isinstance(agent.cmd, list) else agent and agent.cmd or ""
    return agent and (agent.model or (re.search(r"--model\s+(\S+)", cmd) or [None, None])[1])


def begun(job: str, root=None):
    """An ask's job that begin started and no run has ended; ValueError for any other."""
    import os

    from libtkt.jobs import ledger

    if not JOB.fullmatch(job or ""):
        raise ValueError("not a job id: %r" % job)
    led = ledger.Ledger(os.path.join(root or ledger.jobs_dir(), job), plugin="session")
    if led.job.get("name") != ASK or led.read("exit") is not None:
        raise ValueError("no ask job %s to run" % job)
    return led


class Logged:
    """While it is entered, every tkt log record and uvx trace line of this thread goes to a job's log as well."""

    def __init__(self, led):
        import logging

        import libtkt

        self.led, self.root, self.token = led, libtkt.log("session").parent, None
        self.handler = logging.Handler()
        self.handler.setFormatter(libtkt.LogFormat())
        self.handler.emit = lambda record: led.log(self.handler.format(record) + "\n")

    def __enter__(self):
        import libtkt

        self.root.addHandler(self.handler)
        self.token = libtkt.TRACE_TO.set(lambda line: self.led.log(line + "\n"))
        return self

    def __exit__(self, *exc):
        import libtkt

        libtkt.TRACE_TO.reset(self.token)
        self.root.removeHandler(self.handler)


def ask(bot: str, channel: str, text: str, nick: str = "", history=(), job: str = "", root=None) -> dict:
    """One read-only run on a line said to a bot, as said, with or without its mention: the line parsed as a command
    addressed to bot, bound to an instruction with the channel's source and history, and executed. The run is a job,
    the one begin started when job names it, else one of its own, with the run's log lines as its log. The reply is
    the run's output, its last part when it is long, with the job's id."""
    led = begun(job, root) if job else begin(bot, channel, text, root)
    led.pid()
    with Logged(led):
        try:
            done = answer(bot, channel, text, nick, history)
        except Exception as e:
            led.log("failed: %s: %s\n" % (type(e).__name__, e))
            led.result({"error": str(e)})
            led.finish(1)
            raise
        if done["code"]:
            led.log("failed: %s\n" % done["reply"])
    led.result({"error": done["reply"]} if done["code"] else {"reply": done["reply"], "tags": done.get("tags") or {}})
    led.finish(done["code"])
    return dict(done, job=led.id)


def answer(bot: str, channel: str, text: str, nick: str = "", history=()) -> dict:
    """An ask's reply, its code 1 with the reason in the reply's place when no agent can run it or the run fails."""
    import dataclasses

    from libtkt import harness
    from libtkt.bots import BOTS

    said = [str(line) for line in history if str(line).strip()][-HISTORY:]
    frame = FRAME.format(agent=bot, channel=channel or "a query", nick=nick or "someone")
    found = Channel.named(channel)
    command = dataclasses.replace(harness.Command.parse(text, BOTS), bot=bot)
    try:
        instruction = command.bind(BOTS.values(), found and found.primary, said, frame)
    except harness.Command.Exception as e:
        return {"code": 1, "reply": str(e)}
    try:
        out = run_text(instruction)
    except RuntimeError as e:
        return {"code": 1, "reply": str(e), "tags": instruction.tags}
    return {"code": 0, "reply": out[-REPLY:], "tags": dict(instruction.tags, **offers(found))}


def run_text(instruction) -> str:
    """A bound instruction run, its reply as text: a string as it is, other data as json; RuntimeError when the run
    fails."""
    import json

    from libtkt import harness
    from libtkt.harness.aql import AQL

    try:
        reply = instruction.run()
    except (harness.AIL.Exception, harness.Agent.Exception, AQL.Exception) as e:
        raise RuntimeError(str(e)) from None
    return reply.data if isinstance(reply.data, str) else json.dumps(reply.data, indent=2)


# what a note is called on each kind that takes one, a ticket's being its comment; note is the default
NOTE_WORDS = {"ticket": "comment"}


def offers(channel) -> dict:
    """The tags a bot's reply in a channel carries for what a reader may do with it: note, valued with the word the
    channel's source uses for one, when the source takes notes."""
    if not (channel and channel.source.annotatable):
        return {}
    return {"note": NOTE_WORDS.get(channel.source.kind, "note")}


def note(channel: str, text: str, bot: str = "", actor: str = "") -> dict:
    """A line said in a source's channel added as a note on that source, written by bot:<bot> when a bot said it,
    made by the tool, bot or role actor names; ValueError for a channel with no source, one whose source takes no
    notes, a bot tkt does not run, or an actor that is no urn."""
    found = Channel.named(channel)
    if not found:
        raise ValueError("%s has no source" % (channel or "no channel"))
    return note_on(found.source, text, bot, actor)


def note_on(src: Urn, text: str, bot: str = "", actor: str = "") -> dict:
    """A note added on a resource, written by bot:<bot> when a bot wrote it, made by the tool, bot or role actor
    names: its urn, kind, id and the anchor of the note on its page. ValueError for a resource that takes no notes, no
    text, a bot tkt does not run, or an actor that is no urn."""
    from libtkt.bots import BOTS

    if bot and bot.lower() not in {n.lower() for n in BOTS}:
        raise ValueError("not a bot: %s" % bot)
    if actor:
        Urn.parse(actor)
    if not src.annotatable:
        raise ValueError("a %s takes no notes" % src.noun)
    if not (text or "").strip():
        raise ValueError("nothing to note")
    anchor = src.annotate(text, "bot:" + bot if bot else "", actor)
    return {"urn": str(src.identity), "kind": src.kind, "id": src.id, "anchor": anchor}


# the host's sinks for a bot's reply; a draft is asked for by the page in the resource's channel instead
SINKS = ("note", "in-situ", "log")


def sink_to(src: Urn, text: str, bot: str, sink: str, at: str = "", before: str = "", actor: str = "") -> dict:
    """A bot's reply on a resource delivered to sink: note adds it as the bot's note there, made by the tool, bot or
    role actor names, in-situ writes it in place of the section at names, else of the whole body field. before is that
    field's text when the bot was asked; in-situ refuses, by RuntimeError, when it changed since."""
    from libtkt import markdown

    if sink not in SINKS or sink == "log":
        raise ValueError("sink is note or in-situ, not %s" % sink)
    if sink == "note":
        return dict(note_on(src, text, bot, actor), sink=sink)
    typed = src.identity.typed
    name = typed.section_field
    if not name:
        raise ValueError("a %s has no field to write in place" % typed.noun)
    now = typed.read_field(name)
    if now != before:
        raise RuntimeError("%s changed while %s worked; run it again" % (typed, bot))
    typed.write_field(name, markdown.cut(now, at, text)[0] if at else text)
    return {"urn": str(typed), "sink": sink, "field": name, "anchor": at}


def bot_note(src: Urn, bot: str, at: str = "", sink: str = "note", prompt: str = "", request: str = "") -> dict:
    """A bot run on a resource, asked nothing but the resource itself or request, or the prompt prompt names, as the account's
    bot runs one, and its reply delivered to sink as sink_to does: a note by default. Given at, by the argument or the urn's at param, the bot reads only that section and its
    reply is placed there. ValueError for a resource that takes no notes, no such section, or a bot that cannot run;
    RuntimeError when the run fails."""
    import sys

    import libtkt

    if sink not in SINKS:
        raise ValueError("sink is %s, not %s" % (" or ".join(SINKS), sink))
    at = at or src.params.get("at") or ""
    src = Urn(src.kind, src.id, "", {"at": at}).typed if at else src
    if sink == "log":
        return logged_run(src, bot, at, prompt, request)
    if not src.annotatable:
        raise ValueError("a %s takes no notes" % src.noun)
    field = src.identity.typed.section_field if sink == "in-situ" else ""
    before = src.identity.typed.read_field(field) if field else ""
    instruction = bound(src, bot, at, sink, prompt, request)
    # what the agent says as it works goes out beside this run's log records, for a caller that streams them
    token = libtkt.TRACE_TO.set(lambda line: print(line, file=sys.stderr, flush=True))
    try:
        text = run_text(instruction)
    except RuntimeError as e:
        raise RuntimeError("%s could not answer: %s" % (bot, e)) from None
    finally:
        libtkt.TRACE_TO.reset(token)
    stage("answered", bot=bot, lines=len(text.splitlines()), chars=len(text))
    stage("writing", bot=bot, source=str(src), sink=sink)
    made = sink_to(src, text, bot, sink, at, before, instruction.actor)
    stage("written", result=made)
    return made


def stage(what, **data):
    """One step of a bot's run on a resource, as a log record with its data."""
    from libtkt import log

    log("session.bot_note").info(what, extra={"data": data})


def bound(src: Urn, bot: str, at: str, sink: str, prompt: str = "", request: str = ""):
    """The bot's instruction on the resource, or the section at names, with the prompt and request given; its binding and
    asking logged as stages. ValueError for a bot that cannot run."""
    from libtkt import harness
    from libtkt.bots import BOTS

    stage("binding", bot=bot, source=str(src), at=at or None, sink=sink)
    try:
        command = harness.Command.parse(
            "@" + bot + (" !" + prompt if prompt else "") + (" " + request if request else ""), BOTS
        )
        instruction = command.bind(BOTS.values(), harness.PrimarySource(ref=str(src), at=at))
    except harness.Command.Exception as e:
        raise ValueError(str(e)) from None
    agent = instruction.agent or harness.Agent.default_name() or ""
    stage(
        "asking; a model's answer can take a minute",
        bot=bot,
        agent=agent,
        model=None if instruction.tool else model_of(agent),
        tool=instruction.tool,
        prompt=prompt or None,
    )
    return instruction


def logged_run(src: Urn, bot: str, at: str = "", prompt: str = "", request: str = "", root=None) -> dict:
    """A bot run as a job of its own on the resource, its log the run's records and trace from its binding on, its
    reply the job's result and last log line, with the sections of the resource's body it changed; nothing is written
    to the resource but what the agent writes itself.
    ValueError or RuntimeError, after the job ends failed, when the bot cannot run or the run fails."""
    import sys

    import libtkt
    from libtkt.jobs import ledger

    typed = src.identity.typed
    field = typed.section_field
    before = typed.read_field(field) if field else ""
    led = ledger.Ledger.start(
        bot,
        ticket=typed.id if typed.kind == "ticket" else "",
        wiki_page=typed.id if typed.kind == "wiki" else "",
        context={"bot": bot, "urn": str(src)},
        cmd=("@%s%s %s %s" % (bot, " !" + prompt if prompt else "", src, request)).strip(),
        plugin="session",
        root=root,
        urn=str(src),
        bot=bot,
        **asks(bot),
    )
    led.pid()
    stage("job", job=led.id, bot=bot)

    def heard(line):
        print(line, file=sys.stderr, flush=True)
        led.log(line + "\n")

    # the agent and every tkt it runs learn their job and bot, so what it writes is signed by the bot and tied to the job
    marks = {"TKT_JOB": led.id, "TKT_JOB_DIR": led.dir, "TKT_BOT": bot}
    kept = {k: os.environ.get(k) for k in marks}
    os.environ.update(marks)
    with Logged(led):
        token = libtkt.TRACE_TO.set(heard)
        try:
            text = run_text(bound(src, bot, at, "log", prompt, request))
        except (ValueError, RuntimeError) as e:
            led.log("failed: %s\n" % e)
            led.result({"error": str(e)})
            led.finish(1)
            if isinstance(e, ValueError):
                raise
            raise RuntimeError("%s could not answer: %s" % (bot, e)) from None
        finally:
            libtkt.TRACE_TO.reset(token)
            for k, v in kept.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    led.log(text.rstrip("\n") + "\n")
    led.result({"reply": text})
    led.finish(0)
    anchors = changed_sections(before, typed.read_field(field)) if field else []
    return {"urn": str(src), "sink": "log", "job": led.id, "anchors": anchors}


def changed_sections(before: str, after: str) -> list:
    """The sections of after whose heading or own text is not as it was in before, a new one included, each by its
    anchor, else its rendered id, in order."""
    from libtkt import markdown

    was = {}
    for _, _, title, anchor in markdown.headings(before):
        key = anchor or markdown.rendered_id(title)
        was.setdefault(key, (title, markdown.own(before, key)))
    out = []
    for _, _, title, anchor in markdown.headings(after):
        key = anchor or markdown.rendered_id(title)
        if key not in out and was.get(key) != (title, markdown.own(after, key)):
            out.append(key)
    return out
