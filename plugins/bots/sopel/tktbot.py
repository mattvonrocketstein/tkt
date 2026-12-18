"""The base every tkt bot inherits: it joins channels it is invited to, and runs its commands from a mention in a channel,
any line in its home channel, or any line in a query."""

import os
import re
import threading

from sopel import plugin, tools

from libtkt import bots, event, jsonrpc
from libtkt.session import Channel
from libtkt.urn import Urn

LOG = tools.get_logger("tktbot")

# the channel a bot answers without a mention, as #agent-<name> is for an agent's bot and #tool-<name> for a tool's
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
    """Whether a line names a bot as its addressee: at its start, as that bot reads its own mention, anywhere with an
    at sign, or as a urn's bot param."""
    names = "|".join(re.escape(n) for n in sorted(BOTS, key=len, reverse=True))
    if re.match(r"^@?(%s)([:,]|\s|$)" % names, line, re.I) or re.search(r"(^|\W)@(%s)\b" % names, line, re.I):
        return True
    return any(said_to(n, line) for n in BOTS)


# the kinds a bare urn may name, from the config as a bot reads it, since a bot's container has no tkt to ask
KINDS = {"ticket", "src"} | {
    c.get("kind") or n for n, c in (jsonrpc.config("plugins") or {}).items() if isinstance(c, dict)
}


def said_to(nick, line):
    """The urns in a line said to a bot by a bot param, as urn:tkt:ticket:abc;bot=<nick> is."""
    return [u for u in Urn.find(line, KINDS) if u.params.get("bot") == str(nick).lower()]


# the kinds that are resources: in the channel of one, a bare mention asks a bot about it
RESOURCES = ("ticket", "wiki", "src")


def resourced(channel):
    """Whether a channel is a resource's: a ticket's, one of its sections', a wiki page's or a file's."""
    found = Channel.named(str(channel))
    return bool(found and found.source.kind in RESOURCES)


def bare_mention(nick, channel, line):
    """Whether a line is only a bot's mention, said in a resource-backed channel."""
    return bool(re.fullmatch(r"@?%s[:,]?" % re.escape(nick), line.strip(), re.I) and resourced(channel))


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
        self.turns = {}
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
        word, rest = (line.split(None, 1) + ["", ""])[:2]
        fn = self.commands.get(word.lower())
        if fn is None:
            return self.fallback(bot, trigger, line.strip())
        fn(bot, trigger, rest.strip())

    def addressed(self, bot, trigger, urns):
        """Urns said to this bot by their bot param: one asking for a new note is handed to session, which runs this bot
        on the resource and saves its reply as the resource's own kind of note; any other is only acknowledged."""
        for u in urns:
            if u.params.get("note") != "new":
                bot.say("%s: got %s" % (trigger.nick, u.identity), trigger.sender)
                continue
            try:
                done = jsonrpc.call("session.bot_note", {"urn": str(u.identity), "bot": bot.nick}, timeout=360)
            except Exception as e:
                bot.say("%s: %s: %s" % (trigger.nick, u.identity, e), trigger.sender)
                continue
            bot.say("%s: noted on %s#%s" % (trigger.nick, done.get("urn"), done.get("anchor")), trigger.sender)

    def receipt(self, bot, trigger, urns):
        """Bare ticket and wiki urns, which the tkt account's bot owns: each is only acknowledged."""
        for u in urns:
            bot.say("%s: got %s" % (trigger.nick, u), trigger.sender)

    def fallback(self, bot, trigger, line):
        """A line that names no command."""
        word = line.partition(" ")[0]
        bot.say("unknown command %r; try: %s" % (word, ", ".join(sorted(self.commands))))

    def sopel_callables(self):
        """The sopel plugin callables for this bot, to put in the namespace of the module sopel loads."""

        @plugin.event("INVITE")
        @plugin.rule(".*")
        def tkt_invite(bot, trigger):
            bot.join(trigger.args[1])

        @plugin.event("433")
        @plugin.rule(".*")
        @plugin.thread(False)
        def tkt_nick_taken(bot, trigger):
            # under any other nick no bot would know it for a bot, so it quits, and the bots service starts it again
            LOG.error("the nick %s is taken; quitting rather than run under another", bot.config.core.nick)
            bot.quit("nick taken")

        def only_agents_left(bot, channel, gone):
            """Whether this bot is in channel, one its config does not name, and has only bots for company once gone
            leaves."""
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
            who, channel = str(trigger.nick), str(trigger.sender)
            # a channel whose people left before this bot got there, or never came, is left once its names are in
            if who.lower() == str(bot.nick).lower():
                threading.Timer(JOIN_GRACE, leave_if_alone, (bot, [channel], "")).start()
            # only the tkt account's bot tells of a person joining, so each join is one event however many bots see it
            if str(bot.nick).lower() != bots.SELF or who.lower() in BOTS:
                return
            event.emit(
                "irc",
                "note",
                "%s joined %s" % (who, channel),
                plugin="bots",
                function="tkt_join",
                nick=who,
                joined=channel,
            )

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
        @plugin.rule(r"(?s)(.+)")
        def tkt_channel(bot, trigger):
            if from_bot(trigger):
                return
            line = trigger.group(1)
            urns = said_to(bot.nick, line)
            if urns:
                return self.addressed(bot, trigger, urns)
            mention = re.match(r"^@?%s[:,]?\s+(.+)" % re.escape(bot.nick), line, re.I | re.S)
            owned = bots.owned(line, KINDS) if str(bot.nick).lower() == bots.SELF else []
            if mention:
                self.dispatch(bot, trigger, mention.group(1))
            elif bare_mention(bot.nick, trigger.sender, line):
                self.fallback(bot, trigger, "")
            elif owned:
                self.receipt(bot, trigger, owned)
            elif HOME and trigger.sender.lower() == HOME.lower():
                self.dispatch(bot, trigger, line)
            elif DEFAULT == str(bot.nick).lower() and str(trigger.nick).lower() not in BOTS and not mentions_bot(line):
                self.dispatch(bot, trigger, line)

        @plugin.require_privmsg
        @plugin.rule(r"(?s)^(?:@?$nickname[:,]?\s+)?(.+)")
        def tkt_query(bot, trigger):
            if from_bot(trigger):
                return
            urns = said_to(bot.nick, trigger.group(1))
            if urns:
                return self.addressed(bot, trigger, urns)
            self.dispatch(bot, trigger, trigger.group(1))

        def whole(said):
            """A multiline turn's text from its lines, each a text and whether it is glued to the line before."""
            return "".join(("" if glued or not i else "\n") + text for i, (text, glued) in enumerate(said))

        def turn_ended(ref):
            """A multiline turn whose batch ended, as its first line holding the whole text; None for an empty one,
            or one inside a history fetch, which keeps it as one line."""
            outer, lines = self.turns.pop(ref)
            if not lines:
                return None
            first, text = lines[0][0], whole([l[1:] for l in lines])
            if outer in self.batches:
                waiting = self.history.get(self.batches[outer])
                if waiting:
                    waiting[1].append((str(first.nick), text))
                return None
            first.args[-1] = first.text = first.plain = text
            first.tags.pop("batch", None)
            return first

        def replayed(pre):
            """What sopel is to dispatch for a raw line: the line itself, a multiline turn as one message once its
            batch ends, or None for a line kept for a turn or a history fetch; sopel drops lines older than its join."""
            args, outer = list(pre.args or []), pre.tags.get("batch") or ""
            if pre.event == "BATCH" and args:
                ref, kind = args[0][1:], args[1:2]
                if ref in self.turns:
                    return turn_ended(ref)
                if ref in self.batches:
                    waiting = self.history.get(self.batches.pop(ref))
                    if waiting:
                        waiting[0].set()
                    return None
                if args[0].startswith("+") and kind == ["chathistory"]:
                    self.batches[ref] = str(args[2]).lower()
                    return None
                if args[0].startswith("+") and kind == ["draft/multiline"]:
                    self.turns[ref] = (outer, [])
                    return None
                return pre
            if outer in self.turns:
                if pre.event == "PRIVMSG":
                    self.turns[outer][1].append((pre, str(args[-1]), "draft/multiline-concat" in pre.tags))
                return None
            if outer not in self.batches:
                return pre
            waiting = self.history.get(self.batches[outer])
            if waiting and pre.event == "PRIVMSG":
                waiting[1].append((str(pre.nick), str(args[-1])))
            return None

        def setup(bot):
            dispatch = bot.dispatch

            def one(pre):
                pre = replayed(pre)
                return None if pre is None else dispatch(pre)

            bot.dispatch = one

        cap_history = plugin.capability("draft/chathistory")
        cap_batch = plugin.capability("batch")
        cap_multiline = plugin.capability("draft/multiline")
        callables = {
            f.__name__: f
            for f in (tkt_invite, tkt_nick_taken, tkt_join, tkt_part, tkt_kick, tkt_quit, tkt_channel, tkt_query)
        }
        return dict(
            callables,
            setup=setup,
            tkt_cap_history=cap_history,
            tkt_cap_batch=cap_batch,
            tkt_cap_multiline=cap_multiline,
        )
