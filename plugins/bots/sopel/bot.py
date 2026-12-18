"""tkt's own bot, nick tkt as the tkt account, and the base of every agent's bot: echo, and ticket, which shows a
ticket through the tracker's jsonrpc; a line naming an agent or a ref is run as a command, through the tracker's
session.ask, as an agent's bot runs any line."""

import itertools
import os
import re
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tktbot import TktBot, command  # noqa: E402

from libtkt.bots import BOTS  # noqa: E402
from libtkt.jsonrpc import call as rpc  # noqa: E402

LINES = 12
# a multiline batch's limits, as the irc service's ergo sets them, and the longest piece of a line
MAX_LINES, MAX_BYTES, CHUNK = 200, 16384, 380
SERIAL = itertools.count(1)
# a line the tkt bot runs: one that starts by naming an agent, or has a ref in it
RUNS = re.compile(r"^:\S|(^|\s)(!|urn:)\S")


class Bot(TktBot):
    @command("echo")
    def echo(self, bot, trigger, text):
        bot.say(text or "echo what?")

    @command("ticket")
    def ticket(self, bot, trigger, text):
        if not text:
            bot.say("ticket which id?")
            return
        try:
            shown = rpc("tkt.show", {"id": text.split()[0]})
        except Exception as e:
            bot.say("ticket %s: %s" % (text, e))
            return
        for line in [l for l in shown.splitlines() if l.strip()][:5]:
            bot.say(line)

    def fallback(self, bot, trigger, line):
        if not RUNS.search(line):
            return super().fallback(bot, trigger, line)
        self.ask(bot, trigger, line)

    def ask(self, bot, trigger, line):
        """A line run once, read-only, through the tracker's session.ask, with the channel's history and its ticket or
        wiki page as context, typing shown while it runs; the reply said back as one turn."""
        channel = str(trigger.sender) if str(trigger.sender).startswith("#") else ""
        said = self.channel_history(bot, trigger.sender)
        if said and said[-1] == (str(trigger.nick), str(trigger.args[-1])):
            said = said[:-1]
        history = ["<%s> %s" % s for s in said]
        try:
            ctx = rpc("session.context", {"channel": channel}) if channel else {}
        except Exception:
            ctx = {}
        asked = {"agent": bot.nick, "channel": channel, "text": line}
        # the run's job is begun first, so the typing can name it while the run goes on
        try:
            job = rpc("session.begin", asked)["job"]
        except Exception:
            job = ""
        stop = threading.Event()
        told = (bot, str(trigger.sender), stop, len(history), ctx, job)
        typist = threading.Thread(target=typing, args=told, daemon=True)
        typist.start()
        try:
            done = rpc(
                "session.ask",
                dict(asked, nick=str(trigger.nick), history=history, job=job),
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


def typing(bot, target, stop, lines, ctx, job=""):
    """Typing, sent until stop is set and tagged with the run's job, how many lines of history the run reads, and of
    the ticket or wiki page it gets as context, where the server granted message tags; else one line saying the run
    began."""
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
    about = dict({"history": lines}, **({"job": job} if job else {}))
    me = BOTS.get(str(bot.nick))
    if me and me.tool:
        about["urn"] = me.tool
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


globals().update(Bot().sopel_callables())
