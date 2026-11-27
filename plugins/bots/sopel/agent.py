"""The bot for one agent of the config, nick the agent's name: bot's commands, and any other line is a prompt it runs
once, read-only, through the tracker's irc.ask; in a ticket channel the agent reads that ticket."""

import itertools
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot import Bot  # noqa: E402
from libtkt.jsonrpc import call as rpc  # noqa: E402

LINES = 12
# a multiline batch's limits, as the irc service's ergo sets them, and the longest piece of a line
MAX_LINES, MAX_BYTES, CHUNK = 200, 16384, 380
SERIAL = itertools.count(1)


def typing(bot, target, stop, lines, ctx):
    """Typing, sent until stop is set and tagged with how many lines of history the run reads, and of the ticket or
    wiki page it gets as context, where the server granted message tags; else one line saying the run began."""
    try:
        tags = bot.capabilities.is_enabled("message-tags")
    except Exception:
        tags = False
    kind = "wiki" if ctx.get("kind") == "wiki page" else ctx.get("kind") or ""
    if not tags:
        extra = " and %d of the %s" % (ctx.get("lines") or 0, ctx["kind"]) if kind else ""
        bot.say("working on it, with %d line(s) of history%s..." % (lines, extra), target)
        return
    # escaped as a reply's tags are: a kind such as an MCP prompt has a space, which would end the tags early
    about = {"history": lines}
    if kind:
        about.update({"context": kind, "context-lines": ctx.get("lines") or 0})
    tag = "@+typing=active;" + tagged(about)
    try:
        while not stop.is_set():
            bot.write([tag, "TAGMSG", target])
            stop.wait(3)
        bot.write(["@+typing=done", "TAGMSG", target])
    except Exception:
        pass


class AgentBot(Bot):
    def fallback(self, bot, trigger, line):
        channel = str(trigger.sender) if str(trigger.sender).startswith("#") else ""
        said = self.channel_history(bot, trigger.sender)
        if said and said[-1] == (str(trigger.nick), str(trigger.args[-1])):
            said = said[:-1]
        history = ["<%s> %s" % s for s in said]
        try:
            ctx = rpc("session.context", {"channel": channel}) if channel else {}
        except Exception:
            ctx = {}
        stop = threading.Event()
        typist = threading.Thread(target=typing, args=(bot, str(trigger.sender), stop, len(history), ctx), daemon=True)
        typist.start()
        try:
            done = rpc(
                "session.ask",
                {"agent": bot.nick, "channel": channel, "nick": str(trigger.nick), "text": line, "history": history},
                timeout=320,
            )
        except Exception as e:
            bot.say("%s: %s" % (trigger.nick, e))
            return
        finally:
            # typing's done goes out before the reply, since ergo drops a multiline batch that any other line interrupts
            stop.set()
            typist.join(5)
        text = (done.get("reply") or "").strip("\n") or "(no answer)"
        if done.get("code"):
            text = "failed (%s): %s" % (done["code"], text)
        reply(bot, str(trigger.sender), text, done.get("tags") or {})


def multiline(bot):
    try:
        return bot.capabilities.is_enabled("draft/multiline")
    except Exception:
        return False


def pieces(line):
    """A line cut into pieces that each fit in one irc message, by their utf-8 size."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > CHUNK:
            out.append(cur)
            cur = ""
        cur += ch
    return out + [cur]


ESCAPES = {"\\": "\\\\", ";": "\\:", " ": "\\s", "\r": "\\r", "\n": "\\n"}


def tagged(tags):
    """The +tkt/<key> client tags of a reply, escaped as message tags are, joined for the front of a line."""
    return ";".join("+tkt/%s=%s" % (k, "".join(ESCAPES.get(c, c) for c in str(v))) for k, v in tags.items())


def reply(bot, target, text, tags=None):
    """A reply as one turn: a multiline batch, kept whole with its blank lines, where the server takes them; else its
    non-blank lines one by one, the first dozen. Its tags go on the batch, else on each line."""
    lines, head = text.splitlines(), tagged(tags or {})
    if not multiline(bot):
        lines = [l for l in lines if l.strip()]
        more = ["... %d more lines" % (len(lines) - LINES)] if len(lines) > LINES else []
        for l in lines[:LINES] + more:
            if head:
                bot.write(["@" + head, "PRIVMSG", target], l)
            else:
                bot.say(l, target)
        return
    # each piece after a line's first is glued to the one before
    parts = [(p, i > 0) for l in lines for i, p in enumerate(pieces(l))]
    kept, size = [], 0
    for p, glued in parts:
        size += len(p.encode()) + 1
        if len(kept) >= MAX_LINES - 1 or size > MAX_BYTES - 64:
            kept.append(("... %d more lines" % (len(parts) - len(kept)), False))
            break
        kept.append((p, glued))
    ref = "t%d" % next(SERIAL)
    bot.write((["@" + head] if head else []) + ["BATCH", "+" + ref, "draft/multiline", target])
    for p, glued in kept:
        bot.write(["@batch=%s%s" % (ref, ";draft/multiline-concat" if glued else ""), "PRIVMSG", target], p)
    bot.write(["BATCH", "-" + ref])


globals().update(AgentBot().sopel_callables())
