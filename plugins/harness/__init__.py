"""harness's library, imported as from libtkt import harness: the agents this plugin's config names, under
plugins.harness.agents, and the languages of a run, each its own module: acl, a line said to a bot; ail, the
instruction it binds to; aql, a query checked against a schema; with the agent that runs one, the source an
instruction is about, the reply a run makes, and the tools and bots that wrap prompts."""

from libtkt import Plugin

plugin = Plugin(__file__)


def brief(text, n: int = 40) -> str:
    """Text cut to one short quoted line, for a repr."""
    s = " ".join(str(text or "").split())
    return repr(s if len(s) <= n else s[: n - 1] + "…")


def shown(name: str, *parts, **named) -> str:
    """A repr: the name, then the parts and the named values that are not empty."""
    out = [str(p) for p in parts if p not in (None, "", [], {})]
    out += ["%s=%s" % (k, v) for k, v in named.items() if v not in (None, "", [], {}, 0)]
    return "%s(%s)" % (name, ", ".join(out))


from .reply import Reply  # noqa: E402,F401
from .source import PrimarySource  # noqa: E402,F401
from .tool import TOOLS, Tool  # noqa: E402,F401
from .agent import Agent  # noqa: E402,F401
from .ail import AIL, Pieces  # noqa: E402,F401
from .acl import Command  # noqa: E402,F401
from .aql import AQL  # noqa: E402

plugin.runners["aql"] = AQL

from . import bots  # noqa: E402,F401
