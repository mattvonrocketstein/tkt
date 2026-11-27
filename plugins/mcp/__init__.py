"""mcp's library, imported as from libtkt import mcp: a client of the MCP gateway behind the hub, its urns,
urn:tkt:mcp:prompts:<name> and urn:tkt:mcp:tools:<name>, each a primitive and its name, any other ref being a
resource's own uri, as MCP names it, and the items they name, read from the gateway."""

import dataclasses
import json
from typing import Optional

import libtkt
from libtkt import Plugin, config
from libtkt.urn import Urn


def mounts(stack) -> dict:
    """Host folders mounted in the gateway at the same path, read-only: the plugin folders tkt searches, and any the
    config adds under plugins.mcp.mounts."""
    import os

    dirs = (os.environ.get("TKT_PLUGINS") or "").split(":") + list(config("plugins.mcp.mounts") or [])
    found = ["%s:%s:ro" % (d, d) for d in dirs if d and not d.startswith("/zip") and os.path.isdir(d)]
    return {"services": {"gateway": {"volumes": found}}}


def rpc_server() -> str:
    """The gateway's name for the server that bridges tkt's json-rpc, publishing each plugin's tools: the one under
    plugins.mcp.servers run with --rpc."""
    servers = config("plugins.mcp.servers") or {}
    found = [name for name, s in servers.items() if "--rpc" in (s.get("args") or [])]
    if not found:
        raise LookupError("no server under plugins.mcp.servers bridges tkt's json-rpc")
    return found[0]


class Primitive(Urn, kind="mcp"):
    """A prompt or a tool on the gateway, urn:tkt:mcp:prompts:<name> or urn:tkt:mcp:tools:<name>."""

    noun_given = "MCP prompt"
    json_fields = ("primitive", "name")
    PRIMITIVES = ("prompts", "tools")

    @classmethod
    def parse(cls, text: str, known=None) -> "Primitive":
        """One of mcp's urns; ValueError for any other, or a primitive but a prompt or a tool."""
        found = super().parse(text, known)
        if found.primitive not in cls.PRIMITIVES or not found.name:
            raise ValueError("not a mcp urn: %s" % text)
        return found

    @classmethod
    def make(cls, primitive: str, name: str) -> "Primitive":
        return cls.parse(str(cls("mcp", "%s:%s" % (primitive, name))))

    @classmethod
    def of(cls, plugin: str, tool: str) -> "Primitive":
        """A plugin's tool as the gateway lists it: urn:tkt:mcp:tools:<rpc server>/<plugin>/<tool>."""
        return cls.make("tools", "/".join([rpc_server(), plugin, tool]))

    @property
    def primitive(self) -> str:
        return self.id.partition(":")[0]

    @property
    def name(self) -> str:
        return self.id.partition(":")[2]

    @property
    def label(self) -> str:
        return "%s %s" % (self.noun, self.name)

    def resolve(self) -> str:
        """A prompt's text as the gateway gives it; RuntimeError for one it could not give, ValueError for a tool."""
        if self.primitive != "prompts":
            raise ValueError("a %s has no text: %s" % (self.primitive, self))
        prompt = Prompt.of(str(self))
        if not prompt.given:
            raise RuntimeError("mcp: %s could not be read (%s)" % (self.name, prompt.why))
        return prompt.text


plugin = Plugin("mcp")
plugin.compose.overlays.append(mounts)
plugin.compose.env = lambda stack: {"MCPJ_STATE": stack.folder}


def texts(result: dict) -> str:
    """The text parts of a prompt's messages or a resource's contents, joined; else the json."""
    parts = [m.get("content") for m in result.get("messages") or []] + list(result.get("contents") or [])
    if parts and all(isinstance(p, dict) and isinstance(p.get("text"), str) for p in parts):
        return "\n".join(p["text"] for p in parts)
    return json.dumps(result, indent=2)


class Client:
    """A session with the MCP gateway behind the hub, over streamable http."""

    def __init__(self, url: Optional[str] = None, timeout: int = 20):
        self.url = url or "http://127.0.0.1:%d/mcp" % int(config("services.hub.port") or 18096)
        self.timeout, self.session, self.next = timeout, None, 1
        self.request(
            "initialize",
            {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "tkt", "version": "1"}},
        )
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, msg):
        from urllib.request import Request, urlopen

        head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session:
            head["Mcp-Session-Id"] = self.session
        with urlopen(Request(self.url, json.dumps(msg).encode(), head), timeout=self.timeout) as r:
            self.session = r.headers.get("Mcp-Session-Id") or self.session
            body = r.read().decode("utf-8", "replace")
            if "event-stream" in (r.headers.get("Content-Type") or ""):
                data = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
                body = data[-1] if data else ""
            return json.loads(body) if body.strip() else None

    def request(self, method: str, params: Optional[dict] = None) -> dict:
        self.next += 1
        reply = self.send({"jsonrpc": "2.0", "id": self.next, "method": method, "params": params or {}}) or {}
        if reply.get("error"):
            raise RuntimeError("mcp %s: %s" % (method, reply["error"].get("message") or reply["error"]))
        return reply.get("result") or {}


def primitive(ref: str):
    """The primitive a ref names, or None for a resource's uri."""
    try:
        return Primitive.parse(ref)
    except ValueError:
        return None


def prompt_text(ref: str, arguments: Optional[dict] = None, client: Optional[Client] = None) -> str:
    """A prompt's text from the gateway, by its urn:tkt:mcp:prompts: urn, with its arguments."""
    p = primitive(ref)
    if not p or p.primitive != "prompts":
        raise ValueError("not a prompt urn: %s" % ref)
    return texts((client or Client()).request("prompts/get", {"name": p.name, "arguments": dict(arguments or {})}))


# how much of one item an agent reads
ITEM_CHARS = 6000


@libtkt.dataclass(frozen=True)
class Item:
    """An MCP item by its ref, with a prompt's arguments, as the gateway gave it: its text, and its status, given,
    withheld or failed, with why. Each is made whole by read; one that could not be read is failed, never missing."""

    ref: str = ""
    arguments: dict = dataclasses.field(default_factory=dict)
    text: str = ""
    status: str = "given"
    why: str = ""
    PRIMITIVE = "resources"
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
    def label(self) -> str:
        return "MCP resource %s" % self.ref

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
        return cls(
            ref=ref, arguments=arguments, text=texts(client.request("resources/read", {"uri": ref}))[:ITEM_CHARS]
        )


@libtkt.dataclass(frozen=True)
class Resource(Item):
    """A resource, by its own uri, as MCP names it."""


@libtkt.dataclass(frozen=True)
class Prompt(Item):
    """A prompt, by its urn:tkt:mcp:prompts: urn; its text is the prompt with its arguments filled in."""

    PRIMITIVE = "prompts"

    @property
    def label(self) -> str:
        return "MCP prompt %s" % self.name

    @classmethod
    def read(cls, ref: str, arguments: dict, client: Client, listed: dict) -> "Prompt":
        return cls(ref=ref, arguments=arguments, text=prompt_text(ref, arguments, client)[:ITEM_CHARS])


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
        name = Primitive.parse(ref).name
        if name not in listed:
            raise LookupError("no tool %s" % name)
        tool = cls(
            ref=ref, arguments=arguments, listing=listed[name], text=json.dumps(listed[name], indent=2)[:ITEM_CHARS]
        )
        return tool if tool.read_only else dataclasses.replace(tool, status="withheld", why="not read-only")


def read(library: list) -> list:
    """Each ref of a library, {ref, arguments}, as the item it names, read over one session with the gateway; every
    one failed when the gateway cannot be reached."""
    if not library:
        return []
    try:
        client = Client()
    except Exception as e:
        why = "the MCP gateway is not reachable (%s)" % e
        return [Item.of(r["ref"], r.get("arguments"), why=why) for r in library]
    listed: dict = {}
    return [Item.of(r["ref"], r.get("arguments"), client, listed) for r in library]
