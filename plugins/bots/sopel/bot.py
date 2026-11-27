"""tkt's own bot, nick tkt as the tkt account, and the base of every agent's bot: echo, and ticket, which shows a ticket through the tracker's jsonrpc."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tktbot import TktBot, command  # noqa: E402

from libtkt.jsonrpc import call as rpc  # noqa: E402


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


globals().update(Bot().sopel_callables())
