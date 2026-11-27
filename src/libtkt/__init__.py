"""libtkt: the tkt plugin model in python. A plugin starts with plugin = Plugin(__file__), then decorates plain functions:
command puts one on the command line, rpc publishes it to the jsonrpc plugin, and both may stack. Each is read by
reflection: parameters before the bare star are positional, keyword-only ones flags; bool is a switch, Literal lists
choices, Annotated adds short flags or a description, Stdin takes piped text, and the docstring gives the summary. A
function returns its result: the command line prints text as it is and anything else as json, and an rpc returns it."""

import collections.abc
import dataclasses
import difflib
import functools
import importlib
import importlib.abc
import importlib.util
import inspect
import json
import os
import re
import sys
import typing

from . import event  # noqa: F401

HELP_FLAGS = ("help", "-h", "--help")
Stdin = typing.NewType("Stdin", str)
PROG = os.environ.get("TKT_PLUGIN_NAME") or "tkt"
# the parameter names that carry ticket ids, as the all sink's tkt_id
TICKET_PARAMS = ("tkt_id", "ticket", "tickets")
# the tkt script this package ships, which its tkt command runs
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tkt")


def _colorful():
    return (
        not (os.environ.get("NO_COLOR") or os.environ.get("NOCOLOR"))
        and os.environ.get("TERM") != "dumb"
        and sys.stderr.isatty()
    )


def _say(color, msg):
    on, off = (color, "\033[0m") if _colorful() else ("", "")
    sys.stderr.write("%s%s:%s %s\n" % (on, PROG, off, msg))
    sys.stderr.flush()


def note(msg):
    _say("\033[2m", msg)


def die(msg, code=1):
    _say("\033[31m", msg)
    sys.exit(code)


def misuse(msg):
    die(msg, 2)


_config = None


def host_env():
    """The environment without GATEWAY_INTERFACE, which makes fossil answer as a web server, as it is when tkt runs a page."""
    return {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}


def run_tkt(*args, stdin=None):
    """One run of the tkt that ran this, else the one on the path, as a finished process with its output as text."""
    import subprocess

    # bash runs a tkt on the path that has no shebang, as the omnibus launcher may not
    argv = [os.environ["TKT_SELF"]] if os.environ.get("TKT_SELF") else ["bash", "-c", '"$@"', "_", "tkt"]
    # the omnibus python spends about 100ms closing fds per spawn otherwise
    return subprocess.run(
        argv + [str(a) for a in args],
        env=host_env(),
        input=stdin,
        stdin=None if stdin is not None else subprocess.DEVNULL,
        capture_output=True,
        text=True,
        close_fds=False,
    )


# variables of the python inside tkt's binary, which would point the host's python at the wrong packages
UVX_ENV_DROP = ("PYTHONPATH", "PYTHONHOME", "PYTHONSAFEPATH", "VIRTUAL_ENV")


UVX_SCRIPT = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")


def uvx_path(plugin_file, script=None):
    """Where uv finds one of a plugin's uvx scripts, given any file of the plugin: its uvx.py, or uvx/<script>.py for
    a named one; in place, or a copy in the cache when the plugin is inside tkt's binary, where the host cannot look;
    each version gets a folder of its own."""
    import hashlib

    if script is not None and not UVX_SCRIPT.match(script):
        raise FileNotFoundError("not a uvx script name: %r" % script)
    here = os.path.dirname(os.path.abspath(plugin_file))
    path = os.path.join(here, "uvx.py") if script is None else os.path.join(here, "uvx", script + ".py")
    script = script or "uvx"
    if not here.startswith("/zip/"):
        return path
    with open(path, "rb") as f:
        blob = f.read()
    cache = os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
        "tkt",
        "uvx",
        os.path.basename(here),
        script,
        hashlib.sha256(blob).hexdigest()[:16],
    )
    os.makedirs(cache, exist_ok=True)
    copy = os.path.join(cache, script + ".py")
    if not os.path.isfile(copy):
        with open(copy + ".part", "wb") as f:
            f.write(blob)
        os.replace(copy + ".part", copy)
    return copy


def uvx_trace(name, stderr):
    """What a uvx script said on stderr, passed on to this process's stderr and kept in the tracker's .tkt/uvx.log,
    each line with when and which script."""
    import sys
    import time

    lines = [line for line in (stderr or "").splitlines() if line.strip()]
    if not lines:
        return
    for line in lines:
        print(line, file=sys.stderr)
    db = os.environ.get("TKT_DB")
    folder = os.path.join(os.path.dirname(os.path.abspath(db)), ".tkt") if db else ""
    if not folder or not os.path.isdir(folder):
        return
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        with open(os.path.join(folder, "uvx.log"), "a", encoding="utf-8") as f:
            f.writelines("%s %s %s\n" % (stamp, name, line) for line in lines)
    except OSError:
        pass


def run_uvx(plugin_file, *args, script=None, stdin=None):
    """One of a plugin's uvx scripts, whose header pins its own packages, run by uv on the host's python, as a finished
    process with its output as text; FileNotFoundError when uv is not on PATH or there is no such script."""
    import shutil
    import subprocess

    if not shutil.which("uv"):
        raise FileNotFoundError("uv is not on PATH; a plugin's uvx scripts run on the host's python through it")
    path = uvx_path(plugin_file, script)
    if not os.path.isfile(path):
        raise FileNotFoundError("no uvx script %s" % path)
    env = {k: v for k, v in host_env().items() if k not in UVX_ENV_DROP}
    return subprocess.run(
        ["uv", "run", "--quiet", "--script", path] + [str(a) for a in args],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        close_fds=False,
    )


def as_json(value):
    """A value as json holds it: a urn as its string, anything with to_json as that gives it, a dataclass's fields,
    lists and dicts item by item, and the rest as it is."""
    from .urn import Urn

    if isinstance(value, Urn):
        return str(value)
    if hasattr(value, "to_json") and not isinstance(value, type):
        return value.to_json()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: as_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, (list, tuple)):
        return [as_json(v) for v in value]
    if isinstance(value, dict):
        return {k: as_json(v) for k, v in value.items()}
    return value


class Json:
    """to_json and from_json for a dataclass: the instance as json, each field as as_json gives it, and an instance
    from json with any key that is not a field left out."""

    def to_json(self):
        return {f.name: as_json(getattr(self, f.name)) for f in dataclasses.fields(self)}

    @classmethod
    def from_json(cls, data):
        return cls(**{f.name: data[f.name] for f in dataclasses.fields(cls) if f.name in (data or {})})


def dataclass(cls=None, **options):
    """dataclasses.dataclass, taking the same options, with Json's to_json and from_json, and urn, its class's kind
    and its id, whose kind joins urn.kinds(). A class's own to_json, from_json or urn is kept."""

    def made(c):
        from . import urn

        c = dataclasses.dataclass(c, **options)
        if not hasattr(c, "urn"):
            c.urn = urn.default
        urn.CLASSES.add(urn.class_kind(c))
        if not hasattr(c, "to_json"):
            c.to_json = Json.to_json
        if not hasattr(c, "from_json"):
            c.from_json = Json.__dict__["from_json"]
        return c

    return made(cls) if cls else made


def tkt(*args, stdin=None):
    """What tkt prints for these arguments; RuntimeError when it fails."""
    done = run_tkt(*args, stdin=stdin)
    if done.returncode:
        raise RuntimeError("tkt %s failed: %s" % (" ".join(map(str, args)), done.stderr.strip()))
    return done.stdout


def config(path="", fresh=False):
    """The merged config at a dotted path, None when it is not there. It is read once a process, the first time it is
    asked for; a process that runs on, as a service does, passes fresh to read it again."""
    global _config
    if _config is None or fresh:
        _config = json.loads(tkt("config") or "null") or {}
    whole = _config
    for key in [k for k in path.split(".") if k]:
        if not isinstance(whole, dict):
            return None
        whole = whole.get(key)
    return whole


def user():
    """Who is asking: the fossil user a page or command runs as, else guest."""
    return os.environ.get("FOSSIL_USER") or os.environ.get("REMOTE_USER") or "guest"


def bin():
    """The host's tkt binary, which the omnibus launcher in TKT_SELF runs; None for any other tkt."""
    try:
        with open(os.environ.get("TKT_SELF") or "", errors="replace") as f:
            found = re.search(r"^exec '(.*)' \"\$@\"$", f.read(), re.M)
    except OSError:
        found = None
    return found.group(1) if found else None


def network():
    """The tracker's one docker network, which every service's stack joins; made here when the first of them starts."""
    import subprocess
    import zlib

    name = "tkt-%d" % zlib.crc32((os.environ.get("TKT_DB") or "").encode())
    if subprocess.run(["docker", "network", "inspect", name], capture_output=True).returncode:
        made = subprocess.run(["docker", "network", "create", name], capture_output=True, text=True)
        if made.returncode:
            why = (made.stderr or made.stdout).strip() or "exit status %d" % made.returncode
            hint = "; docker network prune frees the address space" if "subnetted" in why else ""
            die("could not make the docker network %s: %s%s" % (name, why, hint))
    return name


def compose_env(service, binary=True, **extra):
    """The environment a service's compose stack runs with: the tracker's network, the host's tkt binary for a stack
    that mounts it, and these extra variables."""
    env = dict(os.environ, TKT_NETWORK=network(), **extra)
    if binary:
        env["TKT_BIN"] = bin() or die("the %s service needs the omnibus tkt, whose binary its container runs" % service)
    return env


def _dashed(name):
    return name.replace("_", "-")


FORMATS = ("default", "json")


def format_args(argv, formats=FORMATS, usage=""):
    """The output format from -f, --format or --json, default when none is given, and the words left over."""
    fmt, rest, argv = None, [], list(argv)
    while argv:
        a = argv.pop(0)
        if a == "--":
            rest += [a] + argv
            break
        if a == "--json":
            given = "json"
        elif a in ("-f", "--format"):
            if not argv:
                misuse("%s needs a value%s" % (a, "; " + usage if usage else ""))
            given = argv.pop(0)
        elif a.startswith("--format="):
            given = a.partition("=")[2]
        else:
            rest.append(a)
            continue
        if given not in formats:
            misuse("unknown format: %s (known: %s)%s" % (given, " ".join(formats), "; " + usage if usage else ""))
        if fmt not in (None, given):
            misuse("two output formats given, %s and %s%s" % (fmt, given, "; " + usage if usage else ""))
        fmt = given
    return fmt or "default", rest


def _cell(field, v):
    if isinstance(v, bool):
        return field if v else "-"
    if isinstance(v, (list, tuple)):
        v = ", ".join(str(x) for x in v)
    return "-" if v is None or v == "" else str(v)


def render(records, fields, fmt="default"):
    """Records as the CLI contract prints a listing: one row per item, the fields joined by a bar, a true flag as its
    field's name and an empty value as a dash; or, for json, the records as an array."""
    if fmt == "json":
        return json.dumps(list(records), separators=(",", ":")) + "\n"
    return "".join(" | ".join(_cell(f, r.get(f)) for f in fields) + "\n" for r in records)


class Param:
    def __init__(self, p, hint):
        self.name = p.name
        self.many = p.kind is p.VAR_POSITIONAL
        self.required = p.default is inspect.Parameter.empty and not self.many
        self.default = None if self.required or self.many else p.default
        self.flags, self.summary = [], ""
        if typing.get_origin(hint) is typing.Annotated:
            hint, *meta = typing.get_args(hint)
            self.flags = [m for m in meta if isinstance(m, str) and m.startswith("-")]
            self.summary = " ".join(m for m in meta if isinstance(m, str) and not m.startswith("-"))
        if typing.get_origin(hint) is typing.Union:
            hint = next(a for a in typing.get_args(hint) if a is not type(None))
        self.choices = list(typing.get_args(hint)) if typing.get_origin(hint) is typing.Literal else None
        self.type = "boolean" if hint is bool else "integer" if hint is int else "string"
        if hint is Stdin:
            self.cli = "stdin"
        elif p.kind is p.KEYWORD_ONLY:
            self.cli = "flag"
            self.flags = ["--" + _dashed(p.name)] + self.flags
        else:
            self.cli = "positional"

    def shown(self):
        """The parameter as a usage line shows it."""
        if self.cli == "positional":
            return (
                "[%s...]" % _dashed(self.name)
                if self.many
                else ("<%s>" if self.required else "[%s]") % _dashed(self.name)
            )
        flag = min(self.flags, key=len)
        if self.type == "boolean":
            return "[%s]" % flag
        return "[%s %s]" % (flag, "|".join(map(str, self.choices)) if self.choices else "<%s>" % _dashed(self.name))

    def value(self, given, where):
        """A value from the command line, checked against the parameter's type."""
        if self.choices is not None and given not in self.choices:
            misuse("%s takes one of %s, not %s" % (where, ", ".join(map(str, self.choices)), given))
        if self.type == "integer":
            try:
                return int(given)
            except ValueError:
                misuse("%s takes a whole number, not %s" % (where, given))
        return given

    def described(self):
        d = {"name": self.name, "type": self.type, "required": self.required, "cli": self.cli}
        if self.flags:
            d["flags"] = self.flags
        if self.choices is not None:
            d["choices"] = self.choices
        if self.default not in (None, "", False):
            d["default"] = self.default
        if self.summary:
            d["summary"] = self.summary
        return d


class Function:
    """One decorated function: what reflection reads from it, and the surfaces it is published on with their options."""

    def __init__(self, plugin, fn):
        self.plugin, self.fn = plugin, fn
        self.name = fn.__name__.rstrip("_")
        self.cli = self.rpc = None
        hints = typing.get_type_hints(fn, include_extras=True)
        self.params = [Param(p, hints.get(p.name, str)) for p in inspect.signature(fn).parameters.values()]
        doc = inspect.cleandoc(fn.__doc__ or "").split("\n\n")
        self.summary = " ".join(doc[0].split())
        self.notes = [" ".join(d.split()) for d in doc[1:] if d.strip()]

    @property
    def command(self):
        return _dashed(self.name)

    @property
    def method(self):
        return (self.rpc or {}).get("name") or self.name

    @property
    def writes(self):
        return bool((self.cli or {}).get("writes") or (self.rpc or {}).get("writes"))

    @property
    def fields(self):
        return (self.cli or {}).get("fields")

    @property
    def formats(self):
        """The output formats the command takes: the listing ones, or the choices of its own fmt parameter."""
        if self.fields:
            return FORMATS
        p = next((p for p in self.params if p.name == "fmt"), None)
        return tuple(p.choices) if p and p.choices else None

    def args(self):
        shown = [p.shown() for p in self.params if p.cli != "stdin" and p.name != "fmt"]
        return " ".join((["[-f %s | --json]" % "|".join(self.formats)] if self.formats else []) + shown)

    def usage(self):
        return "usage: tkt %s %s %s" % (self.plugin.name, self.command, self.args())

    def described(self):
        d = {
            "name": self.command,
            "args": self.args(),
            "summary": self.summary,
            "params": [p.described() for p in self.params],
        }
        if self.cli.get("aliases"):
            d["aliases"] = list(self.cli["aliases"])
        if self.writes:
            d["writes"] = True
        if self.fields:
            d["fields"] = list(self.fields)
        if self.formats:
            d["formats"] = list(self.formats)
        if self.notes:
            d["notes"] = self.notes
        return d

    def rpc_described(self):
        """The method as the jsonrpc plugin's rpc.describe lists it, its params as a json schema."""
        props = {}
        for p in self.params:
            s = {"type": p.type}
            if p.choices is not None:
                s["enum"] = p.choices
            if p.many:
                s = {"type": "array", "items": s}
            if p.summary:
                s["description"] = p.summary
            props[p.name] = s
        required = [p.name for p in self.params if p.required]
        return {
            "method": self.method,
            "read": not self.writes,
            "bare": not required,
            "doc": self.summary,
            "params": {"type": "object", "properties": props, "required": required},
        }

    def parse(self, argv):
        """Keyword arguments for the function from a command line."""
        flags = {f: p for p in self.params if p.cli == "flag" for f in p.flags}
        positional = [p for p in self.params if p.cli == "positional"]
        kw, words = {}, []
        argv = list(argv)
        while argv:
            a = argv.pop(0)
            if a == "--":
                words += argv
                break
            if not a.startswith("-") or a == "-":
                words.append(a)
                continue
            name, eq, given = a.partition("=")
            p = flags.get(name)
            if not p:
                near = difflib.get_close_matches(name, list(flags), n=1)
                misuse("unknown option %s%s; %s" % (name, "; did you mean %s?" % near[0] if near else "", self.usage()))
            if p.type == "boolean":
                if eq:
                    misuse("%s takes no value; %s" % (name, self.usage()))
                kw[p.name] = True
                continue
            if not eq:
                if not argv:
                    misuse("%s needs a value; %s" % (name, self.usage()))
                given = argv.pop(0)
            kw[p.name] = p.value(given, name)
        many = next((p for p in positional if p.many), None)
        fixed = [p for p in positional if not p.many]
        if len(words) > len(fixed) and not many:
            misuse("too many arguments: %s; %s" % (" ".join(words[len(fixed) :]), self.usage()))
        for p, given in zip(fixed, words):
            kw[p.name] = p.value(given, "<%s>" % _dashed(p.name))
        if many:
            kw[many.name] = [many.value(w, "<%s>" % _dashed(many.name)) for w in words[len(fixed) :]]
        positional = fixed
        missing = [p for p in positional[len(words) :] if p.required]
        if missing:
            misuse("%s needs <%s>; %s" % (self.command, _dashed(missing[0].name), self.usage()))
        for p in self.params:
            if p.cli == "stdin":
                kw[p.name] = None if sys.stdin.isatty() else sys.stdin.read()
        return kw


class Registry(collections.abc.MutableMapping):
    """Things by name, the one shape every registry takes. What is registered is held. Given find, a name not held is
    looked for once by it, which returns the thing or registers it. Given read, nothing is held: all of it is read
    afresh on each use."""

    def __init__(self, find=None, read=None):
        self.held, self.find, self.read = {}, find, read

    def all(self) -> dict:
        return self.read() if self.read else self.held

    def __getitem__(self, name):
        found = self.all()
        if name not in found and self.find and not self.read:
            made = self.find(name)
            if made is not None:
                self.held.setdefault(name, made)
        return found[name]

    def __setitem__(self, name, thing):
        self.held[name] = thing

    def __delitem__(self, name):
        del self.held[name]

    def __iter__(self):
        return iter(self.all())

    def __len__(self):
        return len(self.all())

    def values(self) -> list:
        return list(self.all().values())

    def items(self) -> list:
        return list(self.all().items())

    def filter(self, **fields) -> list:
        """Those whose attributes equal these."""
        return [v for v in self.values() if all(getattr(v, k) == want for k, want in fields.items())]


def library(name):
    """A plugin's library, libtkt.<name>, imported; None for a plugin with none."""
    if not isinstance(name, str) or not name or "." in name:
        return None
    try:
        return importlib.import_module("%s.%s" % (__name__, name))
    except ImportError:
        return None


# each plugin's library Plugin, by name, its library imported on first use
PLUGINS = Registry(find=lambda name: getattr(library(name), "plugin", None))


class Plugin:
    """A tkt plugin: Plugin(__file__) names it for its folder, Plugin(name) any plugin tkt finds. Decorate functions with
    command and rpc, then call main from the plugin's main entry, or rpc_main from its rpc entry."""

    def __init__(self, name=None, summary="", notes=()):
        self.home = None
        # a uvx action naming one of these scripts runs its steps through the runner, else as one request
        self.runners = {}
        if name and os.path.splitext(name)[1]:
            self.home = os.path.dirname(os.path.abspath(name))
            name = os.path.basename(self.home)
        self.name = (
            name or os.environ.get("TKT_PLUGIN_NAME") or os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0])))
        )
        self.summary, self.notes, self.functions = summary, list(notes), []

    @property
    def dir(self):
        """The plugin's folder: the one it was named from, else the one tkt finds for its name; None when there is none."""
        if self.home is None:
            found = json.loads(tkt("config", "--plugins") or "{}").get("plugins") or []
            self.home = next(
                (p["dir"] for p in found if p.get("name") == self.name and p.get("enabled") is not False), ""
            )
        return self.home or None

    @functools.cached_property
    def compose(self):
        """The plugin's docker compose project, from its docker-compose.yml; see libtkt.compose."""
        from .compose import Compose

        return Compose(self)

    def uvx(self, request, script=None):
        """The plugin's uvx.py, or its uvx/<script>.py when named, run on one json request, as its reply: an object,
        with an error when it gave none or failed."""
        from .urn import Src

        name = str(Src.of("plugin", self.name, "uvx/%s.py" % script if script else "uvx.py"))
        out = None
        try:
            if not self.dir:
                raise FileNotFoundError("no enabled plugin %s" % self.name)
            out = run_uvx(os.path.join(self.dir, "main.py"), script=script, stdin=json.dumps(request))
            uvx_trace(name, out.stderr)
            reply = json.loads(out.stdout)
        except (FileNotFoundError, ValueError) as e:
            return {"error": "%s: %s" % (name, (out.stderr.strip()[-400:] or "exit %d" % out.returncode) if out else e)}
        if not isinstance(reply, dict) or (out.returncode and "error" not in reply):
            return {"error": "%s failed (exit %d): %s" % (name, out.returncode, json.dumps(reply)[:400])}
        return reply

    def config(self, path=""):
        """The plugin's own part of the merged config, plugins.<name>, at a dotted path; None when it is not there."""
        return config("plugins.%s.%s" % (self.name, path))

    def prog(self):
        global PROG
        PROG = os.environ.get("TKT_PLUGIN_NAME") or self.name

    def _register(self, surface, fn, opts):
        def register(f):
            entry = next((e for e in self.functions if e.fn is f), None)
            if not entry:
                entry = Function(self, f)
                self.functions.append(entry)
                # an event decorator applied over this one swaps in its wrapper through this
                f._tkt_entry = entry
            setattr(entry, surface, opts)
            return f

        return register(fn) if fn else register

    def command(self, fn=None, *, aliases=(), writes=False, hidden=False, fields=None):
        """Put the function on the plugin's command line, as tkt <plugin> <name>. With fields it is a listing: it returns
        records, and the command line takes -f or --json and prints them through render."""
        return self._register(
            "cli",
            fn,
            {"aliases": aliases, "writes": writes, "hidden": hidden, "fields": list(fields) if fields else None},
        )

    def rpc(self, fn=None, *, name=None, writes=False):
        """Publish the function to the jsonrpc plugin, as <plugin>.<name>."""
        return self._register("rpc", fn, {"name": name, "writes": writes})

    def commands(self):
        return [e for e in self.functions if e.cli is not None]

    def methods(self):
        return [e for e in self.functions if e.rpc is not None]

    def find(self, word):
        return next((e for e in self.commands() if word == e.command or word in e.cli["aliases"]), None)

    def help(self):
        d = {
            "name": self.name,
            "summary": self.summary,
            "commands": [e.described() for e in self.commands() if not e.cli["hidden"]],
        }
        if self.notes:
            d["notes"] = self.notes
        return d

    def usage(self):
        names = [e.command for e in self.commands() if not e.cli["hidden"]]
        if not names:
            return "tkt %s: %s" % (self.name, self.summary or "no commands")
        return "usage: tkt %s %s; tkt %s --help says more" % (self.name, " | ".join(names), self.name)

    def call(self, method, params):
        """An rpc method run by named parameters; the result is the function's return value."""
        entry = next((e for e in self.methods() if e.method == method), None)
        if not entry:
            raise LookupError("no method %s.%s" % (self.name, method))
        extra = set(params) - {p.name for p in entry.params}
        if extra:
            raise ValueError("unknown param %s" % sorted(extra)[0])
        missing = [p.name for p in entry.params if p.required and p.name not in params]
        if missing:
            raise ValueError("param %s is required" % missing[0])
        return self.run(entry, params, "rpc")

    def run(self, entry, kw, surface):
        """The function called with kw, with start, finish and fail events to the all sink around it."""
        ids = next((kw[p] for p in TICKET_PARAMS if kw.get(p)), None)
        name = "%s %s" % (self.name, entry.command if surface == "cli" else entry.method)
        ctx = {
            "plugin": self.name,
            "module": entry.fn.__module__,
            "function": entry.name,
            "surface": surface,
            "writes": "true" if entry.writes else None,
            "tkt_id": ",".join(ids) if isinstance(ids, (list, tuple)) else ids,
        }
        event.emit("all", "start", "%s started" % name, **ctx)
        try:
            names = [p.name for p in entry.params]
            many = next((p.name for p in entry.params if p.many), None)
            if many:
                # params ahead of the varargs can only be passed by position
                lead = names[: names.index(many)]
                args = [kw.get(n) for n in lead] + list(kw.get(many) or [])
                out = entry.fn(*args, **{k: v for k, v in kw.items() if k != many and k not in lead})
            else:
                out = entry.fn(**kw)
        except SystemExit as e:
            event.emit("all", "finish" if not e.code else "fail", "%s exited %s" % (name, e.code or 0), **ctx)
            raise
        except BaseException as e:
            event.emit("all", "fail", "%s failed: %s" % (name, e or type(e).__name__), **ctx)
            raise
        event.emit("all", "finish", "%s finished" % name, **ctx)
        return out

    def main(self, argv=None):
        """The command line: tkt runs the plugin's main entry with the words after tkt <plugin>."""
        self.prog()
        argv = sys.argv[1:] if argv is None else list(argv)
        if not argv:
            misuse(self.usage())
        if argv[0] in HELP_FLAGS:
            print(json.dumps(self.help()))
            return
        entry = self.find(argv[0])
        # tkt init runs every plugin's init, and a plugin with nothing to set up need not define one
        if not entry and argv[0] == "init":
            return
        if not entry:
            names = [n for e in self.commands() if not e.cli["hidden"] for n in [e.command, *e.cli["aliases"]]]
            near = difflib.get_close_matches(argv[0], names, n=1)
            misuse("unknown command %s%s; %s" % (argv[0], "; did you mean %s?" % near[0] if near else "", self.usage()))
        if any(a in ("-h", "--help") for a in argv[1:]):
            print("%s\n  %s" % (entry.usage(), entry.summary))
            return
        words, fmt = argv[1:], None
        if entry.formats:
            fmt, words = format_args(words, entry.formats, entry.usage())
        kw = entry.parse(words)
        if entry.formats and not entry.fields:
            kw["fmt"] = fmt
        out = self.run(entry, kw, "cli")
        if out is None:
            return
        if entry.fields:
            out = render(out, entry.fields, fmt)
        text = out if isinstance(out, str) else json.dumps(out, separators=(",", ":"))
        sys.stdout.write(text if text.endswith("\n") or not text else text + "\n")

    def rpc_main(self, argv=None):
        """The rpc entry, as the jsonrpc plugin runs it: bare, the method names as json; with --describe, each method's
        doc and params as json; with a method, its params as a json object on stdin and its result as json on stdout;
        exit 2 for no such method."""
        self.prog()
        argv = sys.argv[1:] if argv is None else list(argv)
        if not argv:
            print(json.dumps([e.method for e in self.methods()]))
            return
        if argv[0] == "--describe":
            print(json.dumps([e.rpc_described() for e in self.methods()]))
            return
        try:
            params = json.loads(sys.stdin.read() or "{}")
            print(json.dumps(self.call(argv[0], params if isinstance(params, dict) else {})))
        except LookupError as e:
            sys.stderr.write("%s\n" % e)
            sys.exit(2)
        except ValueError as e:
            sys.stderr.write("%s\n" % e)
            sys.exit(1)


class _PluginAlias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """libtkt.<name> as the same module as libtkt.plugins.<name>, for a name none of libtkt's own modules has."""

    def __init__(self):
        self.specs = {}

    def find_spec(self, fullname, path=None, target=None):
        head, _, name = fullname.partition(".")
        if head != __name__ or not name or "." in name or name.startswith("_"):
            return None
        try:
            if importlib.util.find_spec("%s.plugins.%s" % (__name__, name)) is None:
                return None
        except (ImportError, ValueError):
            return None
        return importlib.util.spec_from_loader(fullname, self)

    def create_module(self, spec):
        module = importlib.import_module("%s.plugins.%s" % (__name__, spec.name.partition(".")[2]))
        self.specs[spec.name] = module.__spec__
        return module

    def exec_module(self, module):
        # the import system set the alias's spec on the module it was handed; it keeps its own
        module.__spec__ = self.specs.pop(module.__spec__.name)


if not any(isinstance(f, _PluginAlias) for f in sys.meta_path):
    sys.meta_path.append(_PluginAlias())


def __getattr__(name):
    """libtkt.<name> for a plugin, imported on first use."""
    if name.startswith("_"):
        raise AttributeError(name)
    try:
        return importlib.import_module("%s.%s" % (__name__, name))
    except ModuleNotFoundError as e:
        if e.name != "%s.%s" % (__name__, name):
            raise
        raise AttributeError("module %r has no attribute %r" % (__name__, name)) from None
