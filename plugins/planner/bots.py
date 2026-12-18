"""planner's bots, each declared as a Bot wrapping a tool of tools/; importing this module declares them."""

from libtkt.bots import Bot

from .tools import critic, diagrammer, skeleton, user_story

Bot.declare(critic.name, tool=critic.ref)
Bot.declare(diagrammer.name, tool=diagrammer.ref)
Bot.declare(skeleton.name, tool=skeleton.ref)
Bot.declare(user_story.name, tool=user_story.ref)
