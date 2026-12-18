"""session's json-rpc methods, which the jsonrpc plugin publishes as session.<method>. Bare, it lists them."""

import json
import logging
import os
import sys

from libtkt.ircd import util as ircd
from libtkt import log, session
from libtkt.bots import BOTS, SELF
from libtkt.urn import Urn

LOG = log("session.rpc")


def source(p) -> Urn:
    """The resource params name: by urn, else by kind and id, else as a ticket's id or a wiki page, as an action
    fills them in; ValueError for none."""
    if p.get("urn"):
        return Urn.parse(str(p["urn"])).typed
    for kind, key in (("ticket", "ticket"), ("wiki", "wiki_page")):
        if p.get(key):
            return Urn(kind, str(p[key])).typed
    return Urn(str(p.get("kind") or ""), str(p.get("id") or "")).typed


def m_channel(p):
    """The channel of a source, given by its urn or by its kind and id: set up with its source's urn as its topic, its
    text posted where its channel posts it and every invited bot invited, and the gamja address that joins the caller
    to it as a fresh nick. With seed false it only names them, for a page that sets the channel up once it has
    joined."""
    try:
        src = source(p)
        found = session.Channel.of(src)
    except ValueError as e:
        raise ValueError("no channel for that source: %s" % e) from None
    try:
        if not src.exists():
            raise RuntimeError("no %s %s" % (src.noun, src.id))
    except NotImplementedError:
        pass
    if p.get("seed", True) is not False:
        session.seed([found])
    host = os.environ.get("HTTP_HOST") or "127.0.0.1"
    return {
        "channel": found.channel,
        "agents": [b.nick for b in BOTS.filter(invited=True)],
        "account": SELF,
        "url": session.client(host, [found.channel]),
    }


def m_context(p):
    """What session.ask gives an agent as its source in a channel: its kind (ticket, wiki page, board, prompt, or
    empty), name and line count."""
    return session.context(str(p.get("channel") or ""))


def asked(p) -> tuple:
    """The bot, channel and text an ask's params name; ValueError for no bot, or nothing to ask."""
    bot, text, channel = str(p.get("agent") or ""), str(p.get("text") or "").strip(), str(p.get("channel") or "")
    # a bare mention in a source's channel asks about the source itself
    if not ircd.NICK.match(bot) or not (text or session.Channel.named(channel)):
        raise ValueError("no bot %r, or nothing to ask" % bot)
    return bot, channel, text


def m_begin(p):
    """The job of an ask, started before its run and named to session.ask as its job, so the one asking can show the
    job's log while the run goes on."""
    return {"job": session.begin(*asked(p)).id}


def m_ask(p):
    """One read-only run on a line said to a bot: the line parsed as a command, bound to an instruction with the
    channel's source and history, and executed, as a job: the one session.begin gave when job names it, else its
    own. The reply is the run's output, its last lines when it is long, with the job's id."""
    bot, channel, text = asked(p)
    return session.ask(bot, channel, text, str(p.get("nick") or ""), p.get("history") or [], str(p.get("job") or ""))


def m_note(p):
    """A bot's reply in a source's channel, its whole text, added as a note on that source: a ticket's comment, a wiki
    page's appended section, which keeps the tool, bot or role that made it."""
    return session.note(
        str(p.get("channel") or ""), str(p.get("text") or ""), str(p.get("bot") or ""), str(p.get("actor") or "")
    )


def m_bot_note(p):
    """A bot run on a resource, given by its urn, a ticket's id or a wiki page, and its reply delivered to the sink:
    said in its channel, saved as the bot's note there, or written in-situ; what an action such as ticket-diagram or
    wiki-diagram calls."""
    try:
        src = source(p)
    except ValueError as e:
        raise ValueError("no resource: %s" % e) from None
    bot = str(p.get("bot") or "")
    if not ircd.NICK.match(bot) or not src.id:
        raise ValueError("bot_note needs a bot and a resource")
    return session.bot_note(
        src,
        bot,
        str(p.get("at") or ""),
        str(p.get("sink") or "note"),
        str(p.get("prompt") or ""),
        str(p.get("request") or ""),
    )


METHODS = {"channel": m_channel, "context": m_context, "ask": m_ask, "note": m_note, "bot_note": m_bot_note}
METHODS.update(begin=m_begin)
# comment is a ticket's word for note
METHODS.update(comment=m_note, bot_comment=m_bot_note)
# the methods that change nothing; ask runs an agent, so it is not one a key should start
READ = {"context"}


def schema(required=(), **props):
    """A method's params as a json schema object, each prop a (type, description) pair, a type being a name or a schema."""
    return {
        "type": "object",
        "required": list(required),
        "properties": {
            k: dict(t if isinstance(t, dict) else {"type": t}, description=d) for k, (t, d) in props.items()
        },
    }


SEED = ("boolean", "false only names the channel, leaving it to the page to set up")
CHANNEL = ("string", "the channel, such as #t-<id>")
PARAMS = {
    "channel": schema(
        [],
        urn=("string", "the source's urn"),
        kind=("string", "the source's kind, as ticket or wiki"),
        id=("string", "its id, as its urn gives it"),
        seed=SEED,
    ),
    "context": schema(["channel"], channel=CHANNEL),
    "ask": schema(
        ["agent", "text"],
        agent=("string", "the agent's nick"),
        channel=CHANNEL,
        text=("string", "what is asked"),
        nick=("string", "who asks"),
        history=({"type": "array", "items": {"type": "string"}}, "the conversation so far, oldest first"),
        job=("string", "the job session.begin gave for this ask"),
    ),
    "begin": schema(
        ["agent", "text"],
        agent=("string", "the agent's nick"),
        channel=CHANNEL,
        text=("string", "what is asked"),
    ),
    "note": schema(
        ["channel", "text"],
        channel=CHANNEL,
        text=("string", "the note, all its lines"),
        bot=("string", "the bot whose reply it is, which the note names as its author"),
        actor=("string", "the tool, bot or role that made it, by urn"),
    ),
    "bot_note": schema(
        ["bot"],
        bot=("string", "the bot to run, which the note names as its author"),
        urn=("string", "the resource, by urn"),
        ticket=("string", "the resource as a ticket's id, when no urn is given"),
        wiki_page=("string", "the resource as a wiki page, when no urn or ticket is given"),
        at=("string", "the section the bot reads and its note is placed in, by anchor or heading slug"),
        sink=({"type": "string", "enum": list(session.SINKS)}, "where the reply goes; note when not given"),
        prompt=("string", "a prompt's urn the bot runs on the resource, for the account's bot"),
        request=("string", "what the bot is asked to do with the resource, as said after its prompt"),
    ),
}


def main(args):
    if not args:
        print(json.dumps(sorted(METHODS)))
        return
    if args[0] == "--describe":
        print(
            json.dumps(
                [
                    {
                        "method": m,
                        "read": m in READ,
                        "bare": False,
                        "doc": " ".join((fn.__doc__ or "").split()),
                        "params": PARAMS[m],
                    }
                    for m, fn in sorted(METHODS.items())
                ]
            )
        )
        return
    fn = METHODS.get(args[0])
    if not fn:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        LOG.info("calls %s", args[0], extra={"data": {"python": sys.executable, "version": sys.version.split()[0]}})
        LOG.debug("params of %s", args[0], extra={"data": params})
        print(json.dumps(fn(params if isinstance(params, dict) else {})))
    except Exception as e:
        # the traceback only at debug: it can carry paths and config
        LOG.error(
            "%s: %s",
            type(e).__name__,
            str(e).splitlines()[0] if str(e) else "no detail",
            exc_info=LOG.isEnabledFor(logging.DEBUG),
        )
        sys.exit(1)


main(sys.argv[1:])
