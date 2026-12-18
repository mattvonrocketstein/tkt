"""A session with the MCP gateway behind the hub, over streamable http, imported as from libtkt.mcp.client import
Client."""

import json
from typing import Optional

from libtkt import Plugin


def hello(name: str = "tkt") -> dict:
    """An initialize request's params, as the client named name introduces itself."""
    return {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": name, "version": "1"}}


class Client:
    """A session with the gateway, initialized on making: initialized is the gateway's answer to it. OSError when the
    gateway does not answer, RuntimeError when it refuses a request."""

    def __init__(self, url: Optional[str] = None, timeout: int = 20):
        self.url = url or Plugin["mcp"].gateway
        self.timeout, self.session, self.next = timeout, None, 1
        self.initialized = self.request("initialize", hello())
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

    def list(self, kind: str) -> list:
        """Every tool or prompt the gateway serves, following its pages."""
        out, cursor = [], None
        while True:
            got = self.request("%s/list" % kind, {"cursor": cursor} if cursor else {})
            out += got.get(kind) or []
            cursor = got.get("nextCursor")
            if not cursor:
                return out
