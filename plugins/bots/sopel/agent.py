"""The bot for one agent of the config, nick the agent's name: bot's commands, and any other line is a prompt it runs
once, read-only, through the tracker's session.ask; in a ticket channel the agent reads that ticket."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot import Bot  # noqa: E402


class AgentBot(Bot):
    def fallback(self, bot, trigger, line):
        self.ask(bot, trigger, line)


globals().update(AgentBot().sopel_callables())
