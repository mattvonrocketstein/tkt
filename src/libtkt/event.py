"""libtkt.event: notices that something happened, for sinks to pass on. event.<sink> names a sink, as event.irc does;
called with a message it sends a note, and as a decorator it sends start, finish or fail around each call. Keyword
arguments add to the context, which always names the plugin, module and function, and the job when there is one.
A sink is a pluggy hookimpl of tkt_event in a plugin's events.py; events only observe, so what a sink returns is ignored."""

import functools
import importlib.util
import json
import os
import subprocess
import sys
import time

try:
    import pluggy
except ImportError:
    pluggy = None

PROJECT = "tkt"
hookspec = pluggy.HookspecMarker(PROJECT) if pluggy else (lambda fn: fn)
hookimpl = pluggy.HookimplMarker(PROJECT) if pluggy else (lambda fn=None, **_: fn or (lambda f: f))
JOB_VARS = {"job": "TKT_JOB", "action": "TKT_ACTION", "ticket": "TKT_TICKET"}
_manager = None


class Spec:
    @hookspec
    def tkt_event(self, sink, kind, message, context):
        """One event for the named sink: kind is start, finish, fail or note, and context a dict of strings."""


def _tkt(*args):
    # through bash, which runs an ape binary that a host's own python cannot exec
    me = os.environ.get("TKT_BIN") or os.environ.get("TKT_SELF") or "tkt"
    return subprocess.run(["bash", "-c", '"$@"', "_", me, *args], capture_output=True, text=True).stdout


def sink_files():
    """Each enabled plugin's events.py, in the order tkt finds the plugins: from TKT_EVENT_SINKS, one path per line,
    when tkt set it for the plugin it runs, else from tkt config --plugins."""
    given = os.environ.get("TKT_EVENT_SINKS")
    if given is not None:
        paths = [p for p in given.split("\n") if p and os.path.isfile(p)]
        return [(os.path.basename(os.path.dirname(p)), p) for p in paths]
    try:
        found = json.loads(_tkt("config", "--plugins") or "null") or {}
    except ValueError:
        return []
    return [
        (p["name"], os.path.join(p["dir"], "events.py"))
        for p in found.get("plugins") or []
        if p.get("enabled") is not False and p.get("dir") and os.path.isfile(os.path.join(p["dir"], "events.py"))
    ]


def manager():
    """The plugin manager with every sink registered, made once per process; None without pluggy."""
    global _manager
    if _manager is None and pluggy:
        pm = pluggy.PluginManager(PROJECT)
        pm.add_hookspecs(Spec)
        for name, path in sink_files():
            try:
                spec = importlib.util.spec_from_file_location("tkt_events_%s" % name.replace("-", "_"), path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                pm.register(module, name)
            except Exception as e:
                sys.stderr.write("tkt: %s's events.py did not load: %s\n" % (name, e))
        _manager = pm
    return _manager


def emit(sink, kind, message, **context):
    """Send one event to every sink; a sink that fails is reported on stderr and never fails the caller.
    TKT_EVENTS=0 sends none, as tkt init sets for plugin inits."""
    if os.environ.get("TKT_EVENTS") == "0":
        return
    pm = manager()
    if pm is None:
        return
    ctx = {k: os.environ[v] for k, v in JOB_VARS.items() if os.environ.get(v)}
    ctx.update({k: str(v) for k, v in context.items() if v is not None})
    try:
        pm.hook.tkt_event(sink=sink, kind=kind, message=message, context=ctx)
    except Exception as e:
        sys.stderr.write("tkt: %s event not sent: %s\n" % (sink, e))


def _plugin():
    return os.environ.get("TKT_PLUGIN_NAME") or getattr(sys.modules.get("libtkt"), "PROG", "") or "tkt"


class Sink:
    def __init__(self, name):
        self.name = name

    def __call__(self, message=None, **context):
        if callable(message):
            return self.wrap(message, {})
        if message is None:
            return lambda fn: self.wrap(fn, context)
        caller = sys._getframe(1)
        origin = {
            "plugin": _plugin(),
            "module": caller.f_globals.get("__name__", ""),
            "function": caller.f_code.co_name,
        }
        emit(self.name, "note", message, **dict(origin, **context))

    def wrap(self, fn, context):
        """fn with start, finish and fail events around each call; a libtkt command or rpc it already is now runs this."""
        origin = {"plugin": _plugin(), "module": fn.__module__, "function": fn.__qualname__}
        sink = self.name

        @functools.wraps(fn)
        def run(*args, **kwargs):
            ctx, began = dict(origin, **context), time.time()
            emit(sink, "start", "%s started" % origin["function"], **ctx)
            try:
                out = fn(*args, **kwargs)
            except BaseException as e:
                emit(sink, "fail", "%s failed: %s" % (origin["function"], e or type(e).__name__), **ctx)
                raise
            emit(sink, "finish", "%s finished in %ds" % (origin["function"], time.time() - began), **ctx)
            return out

        entry = getattr(fn, "_tkt_entry", None)
        if entry is not None:
            entry.fn = run
        return run


def __getattr__(name):
    if name.startswith("_"):
        raise AttributeError(name)
    return Sink(name)
