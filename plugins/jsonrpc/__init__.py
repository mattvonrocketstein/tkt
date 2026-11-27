"""jsonrpc's library, imported as from libtkt import jsonrpc: a client of the tracker's json-rpc endpoint, for code that
has no tracker of its own, as a bot in its container: call a method, or read the config through tkt.config."""

import json
import os
import socket
import urllib.parse
import urllib.request

URL = os.environ.get("TKT_URL") or "http://127.0.0.1:9080"


def call(method: str, params: dict, timeout: int = 10, url: str = URL):
    """One call to the tracker at url, its result; RuntimeError with the error's one line when it fails. The Referer
    must be a page on the same server."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    # the bundled python cannot connect to an IPv6 address, so the host is looked up as IPv4
    parts = urllib.parse.urlsplit(url)
    at = parts._replace(netloc="%s:%d" % (socket.gethostbyname(parts.hostname), parts.port or 80)).geturl()
    req = urllib.request.Request(
        at + "/ext/tkt/plugin/jsonrpc",
        data=body,
        headers={"Content-Type": "application/json", "Host": parts.netloc, "Referer": url + "/ticket"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        reply = json.load(r)
    if "error" in reply:
        raise RuntimeError(error(reply["error"]))
    return reply["result"]


def error(err) -> str:
    """A json-rpc error as one line: its own last line of detail, the method's stderr, else its message."""
    if not isinstance(err, dict):
        return str(err)
    data = str(err.get("data") or "").strip()
    return data.splitlines()[-1] if data else str(err.get("message") or "the call failed")


def config(path: str):
    """The tracker's merged config at a dotted path, through tkt.config; None when it is not there."""
    return call("tkt.config", {"path": path})
