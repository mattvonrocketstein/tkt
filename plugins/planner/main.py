"""planner: the touch points of a ticket, found by the touch_points tool and kept in its Touch Points section."""

import sys
from typing import Annotated

try:
    from libtkt import Plugin, die
    from libtkt.harness import AQL
    from libtkt.planner import tools
except ImportError as e:
    sys.exit("planner: needs libtkt (%s, under %s); use the omnibus tkt" % (e, sys.executable))

plugin = Plugin(__file__, "touch points: where a ticket meets the code, config, pages and other tickets")


@plugin.command
def touch_points(
    id,
    *,
    agent: Annotated[str, "-a", "the agent of the config that runs the tool"] = "",
    dry: Annotated[bool, "say what would change, and change nothing"] = False,
):
    """Write a ticket's Touch Points section: keep the records there that fit the schema, ask the touch_points tool for
    them again and any missing, and replace each passage elsewhere that only records one with a hint pointing there."""
    try:
        return tools.tend(id, agent=agent, write=not dry)
    except AQL.Exception as e:
        die("the touch_points tool gave no valid touch points: %s" % e)
    except (ValueError, RuntimeError) as e:
        die(str(e))


if __name__ == "__main__":
    plugin.main()
