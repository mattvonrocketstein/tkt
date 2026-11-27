"""The irc and all sinks for libtkt.event: each event is one line of minified json, said by the always-on tkt account
in the shape the page's tkt.events uses. The irc sink is opt-in and goes to the events channel; the all sink, which
libtkt sends from every command and rpc on its own, goes to the events-all channel."""

import json
import time
import uuid

from libtkt.event import hookimpl
from libtkt.ircd import plugin, util

ORIGIN = "py-%s" % uuid.uuid4().hex[:8]


def line(sink, kind, message, context):
    """The event as one line of minified json."""
    event = {
        "id": "%s-%s" % (ORIGIN, uuid.uuid4().hex[:8]),
        "origin": ORIGIN,
        "time": int(time.time() * 1000),
        "sink": sink,
        "kind": kind,
        "message": message,
        "context": context,
    }
    return json.dumps(event, separators=(",", ":"))


@hookimpl
def tkt_event(sink, kind, message, context):
    if sink == "irc":
        channel = context.get("channel") or plugin.config("events.channel") or "#events"
    elif sink == "all":
        channel = plugin.config("events.all") or "#events-all"
    else:
        return
    util.say(channel, line(sink, kind, message, context))
