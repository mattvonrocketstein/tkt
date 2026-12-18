"""harness's library, imported as from libtkt import harness: the agents this plugin's config names, under
plugins.harness.agents, and the languages of a run, each its own module: acl, a line said to a bot; ail, the
instruction it binds to; aql, a query checked against a schema; with the agent that runs one, the source an
instruction is about, the reply a run makes, and the tools and bots that wrap prompts."""

import os

from libtkt import Plugin, config

plugin = Plugin(__file__)


def brief(text, n: int = 40) -> str:
    """Text cut to one short quoted line, for a repr."""
    s = " ".join(str(text or "").split())
    return repr(s if len(s) <= n else s[: n - 1] + "…")


def told(text, n: int = 800) -> dict:
    """A prompt as a log line holds it: its length, and its text cut to n characters."""
    s = str(text or "")
    return {"chars": len(s), "text": s if len(s) <= n else s[: n - 1] + "…"}


def anon(path):
    """A path as a log line holds it: relative to the working folder when under it, else with the home folder as ~."""
    if not path:
        return path
    full, here, home = os.path.abspath(path), os.getcwd(), os.path.expanduser("~")
    if full == here or full.startswith(here + os.sep):
        return os.path.relpath(full, here)
    return "~" + full[len(home) :] if full == home or full.startswith(home + os.sep) else full


def inference(every: bool = False) -> dict:
    """Each service whose kind is inference, by name, in config order; disabled ones too when every is set."""
    found = config("services") or {}
    return {
        k: v
        for k, v in found.items()
        if isinstance(v, dict) and v.get("kind") == "inference" and (every or v.get("enabled") is not False)
    }


def inference_url(cfg: dict) -> str:
    """Where an inference service's /v1 api is: its base_url, else its port on this host."""
    return (cfg.get("base_url") or "http://127.0.0.1:%s/v1" % cfg.get("port")).rstrip("/")


def shown(name: str, *parts, **named) -> str:
    """A repr: the name, then the parts and the named values that are not empty."""
    out = [str(p) for p in parts if p not in (None, "", [], {})]
    out += ["%s=%s" % (k, v) for k, v in named.items() if v not in (None, "", [], {}, 0)]
    return "%s(%s)" % (name, ", ".join(out))


from .reply import Reply  # noqa: E402,F401
from .source import PrimarySource  # noqa: E402,F401
from . import grant  # noqa: E402,F401
from .grant import Capability, Grant  # noqa: E402,F401
from .tool import TOOLS, ReaderTool, Tool  # noqa: E402,F401
from .agent import Agent, AgentUrn  # noqa: E402,F401
from .library import Library, Ref, Trace  # noqa: E402,F401
from .ail import AIL, Pieces  # noqa: E402,F401
from .acl import Command  # noqa: E402,F401
from .aql import AQL  # noqa: E402
from .edit import SectionEdit  # noqa: E402,F401
from .mchat import Model  # noqa: E402,F401

plugin.runners["aql"] = AQL
