"""mcp's library, imported as from libtkt import mcp: a client of the MCP gateway behind the hub, its urns,
urn:tkt:mcp:prompts:<name> and urn:tkt:mcp:tools:<name>, each a primitive and its name, any other ref being a
resource's own uri, as MCP names it, and the items they name, read from the gateway by harness.Library."""

import dataclasses
import json
from typing import Optional

import libtkt
from libtkt import Plugin, config
from libtkt.mcp.client import Client
from libtkt.urn import Urn as BaseUrn


def _mounts(stack) -> dict:
    """Host folders mounted in the gateway at the same path, read-only: the plugin folders tkt searches, and any the
    config adds under plugins.mcp.mounts."""
    import os

    dirs = (os.environ.get("TKT_PLUGINS") or "").split(":") + list(config("plugins.mcp.mounts") or [])
    found = ["%s:%s:ro" % (d, d) for d in dirs if d and not d.startswith("/zip") and os.path.isdir(d)]
    return {"services": {"gateway": {"volumes": found}}}


def rpc_server() -> str:
    """The gateway's name for the server that bridges tkt's json-rpc, publishing each plugin's tools: the one under
    plugins.mcp.servers run with --rpc and without --wiki."""
    servers = config("plugins.mcp.servers") or {}
    found = [
        name
        for name, s in servers.items()
        if "--rpc" in (s.get("args") or []) and "--wiki" not in (s.get("args") or [])
    ]
    if not found:
        raise LookupError("no server under plugins.mcp.servers bridges tkt's json-rpc")
    return found[0]


class Urn(BaseUrn, kind="mcp"):
    """A prompt or a tool on the gateway, urn:tkt:mcp:prompts:<name> or urn:tkt:mcp:tools:<name>."""

    noun_given = "MCP prompt"
    json_fields = ("primitive", "name")
    PRIMITIVES = ("prompts", "tools")
    list_route = "/ext/tkt/plugin/mcp"
    # names onto its own address space, each a prefix of its ids, the longest first, as a chip shows them
    shorthands = {
        "role": {"prefix": "prompts:roles/", "icon": "user"},
        "prompt": {"prefix": "prompts:", "icon": "message-chatbot"},
        "tool": {"prefix": "tools:", "icon": "wand"},
    }

    @classmethod
    def parse(cls, text: str, known=None) -> "Urn":
        """One of mcp's urns; ValueError for any other, or a primitive but a prompt or a tool."""
        found = super().parse(text, known)
        if found.primitive not in cls.PRIMITIVES or not found.name:
            raise ValueError("not a mcp urn: %s" % text)
        return found

    @classmethod
    def make(cls, primitive: str, name: str) -> "Urn":
        return cls.parse(str(cls("mcp", "%s:%s" % (primitive, name))))

    @classmethod
    def of(cls, plugin: str, tool: str) -> "Urn":
        """A plugin's tool as the gateway lists it: urn:tkt:mcp:tools:<rpc server>/<plugin>/<tool>."""
        return cls.make("tools", "/".join([rpc_server(), plugin, tool]))

    @classmethod
    def lineage(cls) -> dict:
        """Every prompt and tool the gateway lists, as prompts:<name> and tools:<name>, all at the top."""
        client = Client()
        return {"%s:%s" % (kind, it["name"]): None for kind in cls.PRIMITIVES for it in client.list(kind)}

    @property
    def primitive(self) -> str:
        return self.id.partition(":")[0]

    @property
    def name(self) -> str:
        return self.id.partition(":")[2]

    @property
    def label(self) -> str:
        return "%s %s" % (self.noun, self.name)

    @property
    def href(self) -> str:
        """Its page on the mcp plugin, its primitive and name as the path."""
        from urllib.parse import quote

        return "%s/%s/%s" % (self.list_route, self.primitive, quote(self.name, safe="/"))

    @property
    def file(self) -> Optional[BaseUrn]:
        """The plugin's file a prompt's name stands for, as the gateway names them: roles/<plugin>[/<name>] for
        its roles/<name>.md or roles/__main__.md, <rpc server>/<plugin>/<name> for its prompts/<name>.md; the wiki
        page Prompts/<name> for prompts/<name>; None for any other."""
        if self.name.startswith("prompts/") and len(self.name) > len("prompts/"):
            return BaseUrn("wiki", "Prompts/" + self.name[len("prompts/") :])
        parts = self.name.split("/")
        if parts[0] == "roles" and len(parts) in (2, 3):
            return BaseUrn("src", "plugin:%s:roles/%s.md" % (parts[1], parts[2] if len(parts) == 3 else "__main__"))
        try:
            server = rpc_server()
        except LookupError:
            return None
        if len(parts) == 3 and parts[0] == server:
            return BaseUrn("src", "plugin:%s:prompts/%s.md" % tuple(parts[1:]))
        return None

    def resolve(self) -> str:
        """A prompt's text as the gateway gives it, else as its plugin's file holds it; RuntimeError for one neither
        gives, ValueError for a tool."""
        if self.primitive != "prompts":
            raise ValueError("a %s has no text: %s" % (self.primitive, self))
        prompt = Prompt.of(str(self))
        if prompt.given:
            return prompt.text
        file = self.file
        if file is not None and file.typed.exists():
            return file.typed.resolve()
        raise RuntimeError("mcp: %s could not be read (%s), and no plugin file holds it" % (self.name, prompt.why))


class Mcp(Plugin):
    """mcp as its siblings ask it: the gateway's address on the hub, and a tool group's, a guest plugin's server alone."""

    @property
    def gateway(self) -> str:
        return Plugin["hub"].url("/_/mcp")

    def group(self, name: str) -> str:
        return "%s/groups/%s/mcp" % (self.gateway, name)


plugin = Mcp("mcp")
plugin.compose.overlays.append(_mounts)
plugin.compose.env = lambda stack: {"MCPJ_STATE": stack.folder}


def _texts(result: dict) -> str:
    """The text parts of a prompt's messages or a resource's contents, joined; else the json."""
    parts = [m.get("content") for m in result.get("messages") or []] + list(result.get("contents") or [])
    if parts and all(isinstance(p, dict) and isinstance(p.get("text"), str) for p in parts):
        return "\n".join(p["text"] for p in parts)
    return json.dumps(result, indent=2)


def primitive(ref: str):
    """The primitive a ref names, or None for a resource's uri."""
    try:
        return Urn.parse(ref)
    except ValueError:
        return None


def tool(path: str) -> Urn:
    """The gateway tool a tool urn in this plugin's namespace names by its path, as urn:tkt:tool:mcp:<path>."""
    return Urn.make("tools", path)


def prompt_text(ref: str, arguments: Optional[dict] = None, client: Optional[Client] = None) -> str:
    """A prompt's text from the gateway, by its urn:tkt:mcp:prompts: urn, with its arguments."""
    p = primitive(ref)
    if not p or p.primitive != "prompts":
        raise ValueError("not a prompt urn: %s" % ref)
    return _texts((client or Client()).request("prompts/get", {"name": p.name, "arguments": dict(arguments or {})}))


# how much of one item an agent reads
_ITEM_CHARS = 6000


@libtkt.dataclass(frozen=True)
class Item:
    """What the gateway gave for one ref of a library: the ref and a prompt's arguments it answers, and its text and
    status, given, withheld or failed, with why. Item.of reads one, failed rather than missing when the read fails."""

    ref: str = ""
    arguments: dict = dataclasses.field(default_factory=dict)
    text: str = ""
    status: str = "given"
    why: str = ""
    PRIMITIVE = ""
    # each class of item, by its primitive
    PRIMITIVES = {}

    def __init_subclass__(cls, **options):
        super().__init_subclass__(**options)
        Item.PRIMITIVES[cls.PRIMITIVE] = cls

    @property
    def name(self) -> str:
        """Its name on the gateway; a resource's is its uri."""
        p = primitive(self.ref)
        return p.name if p else self.ref

    id = name

    @property
    def given(self) -> bool:
        return self.status == "given"

    @property
    def note(self) -> str:
        """What the agent is told of it when it is not given; empty when it is."""
        if self.status == "withheld":
            return "The tool %s changes things, so this read-only run does not have it." % self.name
        if self.status == "failed":
            return "!%s could not be read from the MCP gateway (%s)." % (self.ref, self.why)
        return ""

    @property
    def used(self) -> dict:
        """What became of it, as the reply's metadata keeps it."""
        return {"ref": self.ref, "kind": self.PRIMITIVE, "status": self.status, "why": self.why}

    @classmethod
    def of(
        cls,
        ref: str,
        arguments: Optional[dict] = None,
        client: Optional[Client] = None,
        listed: Optional[dict] = None,
        why: str = "",
    ) -> "Item":
        """The item a ref names, of the class of its primitive, else a resource, read from the gateway; failed when it
        cannot be, or unread when given why it cannot."""
        p = primitive(ref)
        kind = cls.PRIMITIVES.get(p.primitive, Resource) if p else Resource
        try:
            if why:
                raise RuntimeError(why)
            return kind.read(ref, dict(arguments or {}), client or Client(), {} if listed is None else listed)
        except Exception as e:
            return kind(ref=ref, arguments=dict(arguments or {}), status="failed", why=str(e))

    @classmethod
    def read(cls, ref: str, arguments: dict, client: Client, listed: dict) -> "Item":
        """The item read from the gateway; each primitive's class says how."""
        raise NotImplementedError


@libtkt.dataclass(frozen=True)
class Resource(Item):
    """A resource, by its own uri, as MCP names it."""

    PRIMITIVE = "resources"

    @property
    def label(self) -> str:
        return "MCP resource %s" % self.ref

    @classmethod
    def read(cls, ref: str, arguments: dict, client: Client, listed: dict) -> "Resource":
        return cls(
            ref=ref, arguments=arguments, text=_texts(client.request("resources/read", {"uri": ref}))[:_ITEM_CHARS]
        )


@libtkt.dataclass(frozen=True)
class Prompt(Item):
    """A prompt, by its urn:tkt:mcp:prompts: urn; its text is the prompt with its arguments filled in."""

    PRIMITIVE = "prompts"

    @property
    def label(self) -> str:
        return "MCP prompt %s" % self.name

    @classmethod
    def read(cls, ref: str, arguments: dict, client: Client, listed: dict) -> "Prompt":
        return cls(ref=ref, arguments=arguments, text=prompt_text(ref, arguments, client)[:_ITEM_CHARS])


@libtkt.dataclass(frozen=True)
class Tool(Item):
    """A tool on the gateway, by its urn:tkt:mcp:tools: urn: its listing as the gateway gives it, and that as its text.
    One the gateway does not mark read-only is withheld, since a run is read-only."""

    PRIMITIVE = "tools"
    listing: dict = dataclasses.field(default_factory=dict)

    @property
    def label(self) -> str:
        return self.name

    @property
    def read_only(self) -> bool:
        return bool((self.listing.get("annotations") or {}).get("readOnlyHint"))

    @classmethod
    def read(cls, ref: str, arguments: dict, client: Client, listed: dict) -> "Tool":
        if not listed:
            listed.update({t.get("name"): t for t in client.request("tools/list").get("tools") or []})
        name = Urn.parse(ref).name
        if name not in listed:
            raise LookupError("no tool %s" % name)
        tool = cls(
            ref=ref, arguments=arguments, listing=listed[name], text=json.dumps(listed[name], indent=2)[:_ITEM_CHARS]
        )
        return tool if tool.read_only else dataclasses.replace(tool, status="withheld", why="not read-only")
