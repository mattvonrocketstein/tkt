"""The harness's bots, each declared as a Bot wrapping a tool of tools.py; importing this module declares them."""

from libtkt.bots import Bot

from .tools import diagrammer

Bot.declare(diagrammer.name, tool=diagrammer.ref)
