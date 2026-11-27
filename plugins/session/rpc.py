"""session's json-rpc methods, which the jsonrpc plugin publishes as session.<method>. Bare, it lists them."""

import json
import os
import sys

from libtkt.ircd import util as ircd
from libtkt import session
from libtkt.bots import BOTS
from libtkt.urn import Urn


def m_channel(p):
    """The channel of a source, given by its urn or by its kind and id: set up with its source's urn as its topic, its
    text posted where its channel posts it and every invited bot invited, and the gamja address that joins the caller
    to it as a fresh nick. With seed false it only names them, for a page that sets the channel up once it has
    joined."""
    try:
        src = (Urn.parse(str(p["urn"])) if p.get("urn") else Urn(str(p.get("kind") or ""), str(p.get("id") or ""))).typed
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
        "url": session.client(host, [found.channel]),
    }


def m_context(p):
    """What session.ask gives an agent as its source in a channel: its kind (ticket, wiki page, board, prompt, or
    empty), name and line count."""
    return session.context(str(p.get("channel") or ""))


def m_ask(p):
    """One read-only run on a line said to a bot: the line parsed as a command, bound to an instruction with the
    channel's source and history, and executed. The reply is the run's output, its last lines when it is long."""
    bot, text = str(p.get("agent") or ""), str(p.get("text") or "").strip()
    if not ircd.NICK.match(bot) or not text:
        raise ValueError("no bot %r, or nothing to ask" % bot)
    return session.ask(bot, str(p.get("channel") or ""), text, str(p.get("nick") or ""), p.get("history") or [])


METHODS = {"channel": m_channel, "context": m_context, "ask": m_ask}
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
        print(json.dumps(fn(params if isinstance(params, dict) else {})))
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


main(sys.argv[1:])
