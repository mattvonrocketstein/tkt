"""project: the project as a whole. Its pages are in web.py; this sets up its table."""

import os
import sys

try:
    from libtkt import Plugin, die, note, tkt
except ImportError:
    sys.exit(
        "project: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

HERE = os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__))
plugin = Plugin(__file__, "the project as a whole: its automation and other views")


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Make the table the project's own config is kept in."""
    with open(os.path.join(HERE, "sql", "schema.sql")) as f:
        schema = f.read()
    try:
        tkt("run", "sql", stdin=schema)
    except RuntimeError as e:
        die("project schema: %s" % e)
    note("project config table ready")


if __name__ == "__main__":
    plugin.main()
