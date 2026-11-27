"""The base every tkt bot inherits: it joins channels it is invited to, and runs its commands from a mention in a channel,
any line in its home channel, or any line in a query."""

import os
import re
import threading

from sopel import plugin, tools

from libtkt import bots, event, jsonrpc

LOG = tools.get_logger("tktbot")

# the channel a bot answers without a mention, as #agent-<name> is for an agent's bot
HOME = os.environ.get("TKT_BOT_HOME") or ""
KEEP = int(os.environ.get("TKT_BOT_HISTORY") or "40")
# the server's history of a channel, fetched by a bot as gamja does
EVERY = bots.BOTS.values()
BOTS = {b.nick.lower() for b in EVERY}
# the default agent's bot also answers a channel line from a person that mentions no bot
DEFAULT = next((b.nick.lower() for b in EVERY if b.default), "")
# whether a bot answers another bot at all, mention or not: plugins.bots.chatter
CHATTER = jsonrpc.config("plugins.bots.chatter") is True


def from_bot(trigger):
    """Whether a line was said by one of tkt's bots, which no bot answers unless chatter is on."""
    return not CHATTER and str(trigger.nick).lower() in BOTS


def mentions_bot(line):
    """Whether a line names a bot as its addressee: at its start with a colon or comma, or anywhere with an at sign."""
    names = "|".join(re.escape(n) for n in sorted(BOTS, key=len, reverse=True))
    return bool(re.match(r"^@?(%s)[:,]" % names, line, re.I) or re.search(r"(^|\W)@(%s)\b" % names, line, re.I))


# seconds an invited bot waits for the person who opened the room to join it
JOIN_GRACE = float(os.environ.get("TKT_BOT_JOIN_GRACE") or "30")


def command(name):
    """Mark a method of a bot as the command of that name: it gets the sopel bot, the trigger and the rest of the line."""

    def mark(fn):
        fn.tkt_command = name
        return fn

    return mark


class TktBot:
    def __init__(self):
        self.history = {}
        self.batches = {}
        self.commands = {}
        for attr in dir(self):
            fn = getattr(self, attr)
            if callable(fn) and hasattr(fn, "tkt_command"):
                self.commands[fn.tkt_command] = fn

    def channel_history(self, bot, target, wait=10):
        """The server's latest lines for a channel or query, oldest first, as (nick, text); empty when it keeps none."""
        key = str(target).lower()
        done, lines = threading.Event(), []
        self.history[key] = (done, lines)
        try:
            bot.write(["CHATHISTORY", "LATEST", str(target), "*", str(KEEP * 5)])
            done.wait(wait)
        finally:
            self.history.pop(key, None)
        said = [l for l in lines if l[0].lower() != "histserv"][-KEEP:]
        LOG.info("history of %s: %d lines, %d said", target, len(lines), len(said))
        return said

    def dispatch(self, bot, trigger, line):
        word, _, rest = line.strip().partition(" ")
        fn = self.commands.get(word.lower())
        if fn is None:
            return self.fallback(bot, trigger, line.strip())
        fn(bot, trigger, rest.strip())

    def fallback(self, bot, trigger, line):
        """A line that names no command."""
        word = line.partition(" ")[0]
        bot.say("unknown command %r; try: %s" % (word, ", ".join(sorted(self.commands))))

    def sopel_callables(self):
        """The sopel plugin callables for this bot, to put in the namespace of the module sopel loads."""

        @plugin.event("INVITE")
        @plugin.rule(".*")
        def tkt_invite(bot, trigger):
            channel = trigger.args[1]
            bot.join(channel)
            # a channel whose people left before this bot got there, or never came, is left once its names are in
            threading.Timer(JOIN_GRACE, leave_if_alone, (bot, [channel], "")).start()

        def only_agents_left(bot, channel, gone):
            """Whether this bot is in channel, joined it by invite, and has only agents' bots for company once gone leaves."""
            joined = [c.strip().lower() for c in bot.config.core.channels]
            if channel.lower() in joined or channel not in bot.channels:
                return False
            left = {str(u).lower() for u in bot.channels[channel].users} - {gone.lower()}
            return bool(left) and left <= BOTS

        def leave_if_alone(bot, channels, gone):
            # a bot leaving, as the seeder does right after inviting, says nothing about whether people are coming
            if gone.lower() in BOTS:
                return
            for channel in channels:
                if only_agents_left(bot, channel, gone):
                    bot.part(channel, "no one left but agents")

        @plugin.event("JOIN")
        @plugin.rule(".*")
        def tkt_join(bot, trigger):
            # only the tkt account's bot tells of a person joining, so each join is one event however many bots see it
            who, channel = str(trigger.nick), str(trigger.sender)
            if str(bot.nick).lower() != bots.SELF or who.lower() in BOTS:
                return
            event.emit("irc", "note", "%s joined %s" % (who, channel), plugin="bots", function="tkt_join", nick=who, joined=channel)

        @plugin.event("PART")
        @plugin.rule(".*")
        def tkt_part(bot, trigger):
            leave_if_alone(bot, [str(trigger.sender)], str(trigger.nick))

        @plugin.event("KICK")
        @plugin.rule(".*")
        def tkt_kick(bot, trigger):
            leave_if_alone(bot, [str(trigger.args[0])], str(trigger.args[1]))

        @plugin.event("QUIT")
        @plugin.rule(".*")
        def tkt_quit(bot, trigger):
            leave_if_alone(bot, [str(c) for c in list(bot.channels)], str(trigger.nick))

        @plugin.require_chanmsg
        @plugin.rule(r"(.+)")
        def tkt_channel(bot, trigger):
            if from_bot(trigger):
                return
            line = trigger.group(1)
            mention = re.match(r"^@?%s[:,]?\s+(.+)" % re.escape(bot.nick), line, re.I)
            if mention:
                self.dispatch(bot, trigger, mention.group(1))
            elif HOME and trigger.sender.lower() == HOME.lower():
                self.dispatch(bot, trigger, line)
            elif DEFAULT == str(bot.nick).lower() and str(trigger.nick).lower() not in BOTS and not mentions_bot(line):
                self.dispatch(bot, trigger, line)

        @plugin.require_privmsg
        @plugin.rule(r"^(?:@?$nickname[:,]?\s+)?(.+)")
        def tkt_query(bot, trigger):
            if from_bot(trigger):
                return
            self.dispatch(bot, trigger, trigger.group(1))

        def replayed(pre):
            """Whether a raw line belongs to a history fetch, kept for it if so; sopel drops lines older than its join."""
            args = list(pre.args or [])
            if pre.event == "BATCH" and args:
                ref = args[0]
                if ref.startswith("+") and args[1:2] == ["chathistory"]:
                    self.batches[ref[1:]] = str(args[2]).lower()
                    return True
                if ref[1:] in self.batches:
                    waiting = self.history.get(self.batches.pop(ref[1:]))
                    if waiting:
                        waiting[0].set()
                    return True
                return False
            waiting = self.history.get(self.batches.get(pre.tags.get("batch") or ""))
            if waiting is None:
                return bool(pre.tags.get("batch") in self.batches)
            if pre.event == "PRIVMSG":
                waiting[1].append((str(pre.nick), str(args[-1])))
            return True

        def setup(bot):
            dispatch = bot.dispatch
            bot.dispatch = lambda pre: None if replayed(pre) else dispatch(pre)

        cap_history = plugin.capability("draft/chathistory")
        cap_batch = plugin.capability("batch")
        cap_multiline = plugin.capability("draft/multiline")
        callables = {f.__name__: f for f in (tkt_invite, tkt_join, tkt_part, tkt_kick, tkt_quit, tkt_channel, tkt_query)}
        return dict(
            callables,
            setup=setup,
            tkt_cap_history=cap_history,
            tkt_cap_batch=cap_batch,
            tkt_cap_multiline=cap_multiline,
        )
