"""The judge concern's bot, @judge, wrapping the judge tool."""

from libtkt.bots import Bot

from .tools import judge

Bot.declare(judge.name, tool=judge.ref)
