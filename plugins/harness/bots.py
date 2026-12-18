"""harness's tool bots: one per task, each running its task."""

from libtkt.bots import Bot

from .tools import dispatch, heal, instruct

Bot.declare(dispatch.name, tool=dispatch.ref)
Bot.declare(instruct.name, tool=instruct.ref)
Bot.declare(heal.name, tool=heal.ref)
