"""A grant: a name for a set of capabilities, defined once by the plugin its name starts with, under grants in that
plugin's config, in no backend's words. A tool needs grants and an agent lists the ones it may be given, each by name
alone. A capability is one of five kinds, and a backend's owner writes each kind its own way: a command template's
plugin as the words of its command, and this module as the capabilities pydantic-ai takes."""

import dataclasses
import os
import re

from libtkt import Plugin, config

KINDS = ("files", "commands", "mcp", "web", "skills")
ALSO = {"files": {"write"}, "mcp": {"tools"}}
GATEWAY = "*"
OPERATORS = [";", "&", "|", ">", "<", "`", "$(", "\n"]


@dataclasses.dataclass(frozen=True)
class Capability:
    """One thing a grant lets a run do. Files are a folder under the project, read and, when it says, written.
    Commands are the ones that may be run, by name, or any with a star alone, less any named with a leading !. An mcp
    one is a server of the gateway, or the whole gateway for a star, and the tools of it that may be called, all of
    them when it names none. Web is reading the web. Skills are the place they come from: the project, or a folder."""

    kind: str
    files: str = ""
    write: bool = False
    commands: tuple = ()
    mcp: str = ""
    tools: tuple = ()
    url: str = ""
    skills: str = ""

    @classmethod
    def of(cls, spec) -> "Capability":
        """A capability from its config form; Grant's Exception for any other form."""
        kinds = [k for k in KINDS if isinstance(spec, dict) and k in spec]
        kind = kinds[0] if len(kinds) == 1 else ""
        if not kind or set(spec) - {kind} - ALSO.get(kind, set()):
            raise Grant.Exception("a capability is one of %s, not %r" % (", ".join(KINDS), spec))
        value = spec[kind]
        if kind == "files":
            return cls(kind, files=str(value), write=spec.get("write") is True)
        if kind == "commands":
            return cls(kind, commands=tuple(value))
        if kind == "mcp":
            return cls(kind, mcp=str(value), tools=tuple(spec.get("tools") or ()))
        return cls(kind, skills=str(value)) if kind == "skills" else cls(kind)

    def resolved(self) -> "Capability":
        """This capability as a backend's owner takes it: an mcp one with its address on the gateway, the server's
        name the gateway's own for the whole of it, and its tools named as the gateway names them."""
        if self.kind != "mcp" or self.url:
            return self
        mcp = Plugin["mcp"]
        if self.mcp == GATEWAY:
            return dataclasses.replace(self, mcp="tkt", url=mcp.gateway, tools=list(self.tools))
        tools = ["%s__%s" % (self.mcp, t) for t in self.tools]
        return dataclasses.replace(self, url=mcp.group(self.mcp), tools=tools)


@dataclasses.dataclass(frozen=True)
class Grant:
    """A grant as its plugin defines it: its name, what it is for, what a model is told of how to use it, and its
    capabilities."""

    name: str
    description: str = ""
    instructions: str = ""
    capabilities: tuple = ()

    class Exception(RuntimeError):
        """A grant that is missing or malformed, or a capability a backend cannot write, said in one line."""

    @classmethod
    def of(cls, name: str, spec) -> "Grant":
        if not (isinstance(spec, dict) and isinstance(spec.get("capabilities"), list)):
            raise Grant.Exception("grant %r is an object with a list of capabilities" % name)
        return cls(
            name=name,
            description=str(spec.get("description") or ""),
            instructions=str(spec.get("instructions") or ""),
            capabilities=tuple(Capability.of(c) for c in spec["capabilities"]),
        )

    @classmethod
    def named(cls, name: str) -> "Grant":
        """The grant of that name, from the plugin its name starts with; this class's Exception when that plugin
        defines none of that name."""
        owner = str(name).partition("/")[0]
        found = config("plugins.%s.grants" % owner) if re.fullmatch(r"[A-Za-z0-9_-]+", owner) else None
        if not (isinstance(found, dict) and name in found):
            raise Grant.Exception("no grant %r: the %s plugin defines none of that name" % (name, owner))
        return cls.of(name, found[name])

    @classmethod
    def all(cls) -> dict:
        """Every grant by name; this class's Exception for one a plugin defines under another plugin's name."""
        out = {}
        for owner, own in (config("plugins") or {}).items():
            found = own.get("grants") if isinstance(own, dict) else None
            for name, spec in (found if isinstance(found, dict) else {}).items():
                if not name.startswith(owner + "/"):
                    raise Grant.Exception(
                        "grant %r is defined by the %s plugin, which defines only grants named %s/..."
                        % (name, owner, owner)
                    )
                out[name] = cls.of(name, spec)
        return out

    @classmethod
    def capabilities_of(cls, names) -> list:
        """The capabilities of the grants named, in order, each resolved."""
        return [c.resolved() for n in names for c in cls.named(n).capabilities]


def pydantic(capabilities, root: str) -> list:
    """Capabilities as pydantic-ai takes them, each a class name and its arguments, with the project at root; Grant's
    Exception for one pydantic-ai cannot be given."""
    out = []
    for c in capabilities:
        if c.kind == "files":
            at = os.path.normpath(os.path.join(root, os.path.expandvars(c.files)))
            out += [
                {"class": "LocalWorkspace", "working_dir": at, "read_only": not c.write},
                {"class": "pydantic_ai_harness.FileSystem", "root_dir": at, "read_only": not c.write},
            ]
        elif c.kind == "commands" and GATEWAY not in c.commands:
            out += [
                {"class": "LocalWorkspace", "working_dir": root, "read_only": False},
                {
                    "class": "pydantic_ai_harness.Shell",
                    "allowed_commands": [w for w in c.commands if not w.startswith("!")],
                    "denied_operators": OPERATORS,
                    "default_timeout": 600,
                },
            ]
        elif c.kind == "mcp" and not c.tools:
            out.append({"class": "MCP", "url": c.url, "local": True, "id": c.mcp})
        elif c.kind == "web":
            out.append({"class": "WebFetch", "local": True})
        else:
            what = {"commands": "any command", "mcp": "some of an mcp server's tools"}.get(c.kind, c.kind)
            raise Grant.Exception("pydantic-ai cannot grant %s" % what)
    return out
