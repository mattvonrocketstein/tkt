"""An MCP server over stdio with one prompt per skill component given, named <plugin>.<component>, and with --rpc, one
tool per method the tracker's jsonrpc endpoint describes, each call posted to it."""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from zeromcp import McpServer
from zeromcp.jsonrpc import JsonRpcException


def roles_tier(path):
    """The roles/ folder a role file is under, the nearest one whose parent is a plugin or concern; None for a non-role."""
    return next((d for d in path.parents if d.name == "roles" and (d.parent / "tkt.json").is_file()), None)


def prompt_name(path):
    """A written prompts/<plugin>/<name>.md is named by its path; a lone skill.md is the plugin's main component; a
    skill/ or prompts/ file drops its sort number. A role, roles/<path>.md, is its plugin and path, and a plugin's
    roles/__main__.md is the plugin alone, with no component; a concern's roles are its plugin's."""
    tier = roles_tier(path)
    if tier:
        home = tier.parent
        if (home.parent / "tkt.json").is_file():
            home = home.parent
        role = path.relative_to(tier).with_suffix("").as_posix()
        return home.name, None if role == "__main__" else role
    if path.suffix == ".md" and path.parent.parent.name == "prompts":
        return path.parent.name, path.stem
    if path.name == "skill.md":
        return path.parent.name, "main"
    return path.parent.parent.name, re.sub(r"^\d+-", "", path.stem)


def gist(path, cap=200):
    """What the prompt says it is: its front matter's description, else its first sentence, cut at cap."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    front = re.match(r"---\n(.*?)\n---\n", text, re.S)
    said = front and re.search(r"^description:\s*(.+)$", front.group(1), re.M)
    if said:
        line = said.group(1).strip().strip("\"'")
    else:
        body = text[front.end() :] if front else text
        para = next((p for p in re.split(r"\n\s*\n", body) if p.strip() and not p.lstrip().startswith("#")), "")
        line = re.split(r"(?<=[.?!])\s", " ".join(para.split()), maxsplit=1)[0]
    return line if len(line) <= cap else line[: cap - 1].rstrip() + "…"


class Rpc:
    """The tracker's jsonrpc endpoint; it takes a call only from a page on its own server, so each says it is one."""

    def __init__(self, url):
        self.url, self.next = url, 0
        u = urllib.parse.urlsplit(url)
        self.referer = "%s://%s/" % (u.scheme, u.netloc)

    def call(self, method, params=None, who=None):
        """who, the bot and job a call is made for, goes in the query, so the tracker signs what it writes as the bot."""
        self.next += 1
        body = json.dumps({"jsonrpc": "2.0", "id": self.next, "method": method, "params": params or {}}).encode()
        query = urllib.parse.urlencode({k: v for k, v in (who or {}).items() if v})
        url = self.url + ("?" + query if query else "")
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Referer": self.referer})
        with urllib.request.urlopen(req, timeout=300) as r:
            reply = json.loads(r.read() or b"null")
        if not isinstance(reply, dict):
            raise RuntimeError("%s: the endpoint gave no reply" % method)
        if reply.get("error"):
            e = reply["error"]
            raise RuntimeError(" ".join(str(x) for x in (e.get("message"), e.get("data")) if x))
        return reply.get("result")

    def describe(self, tries=5):
        """What rpc.describe lists, waiting a while for the tracker's server; nothing when it never answers."""
        for _ in range(tries):
            try:
                return self.call("rpc.describe") or []
            except OSError as e:
                gave = e
                time.sleep(1)
        print("tkt mcp: no tools, since %s did not answer: %s" % (self.url, gave), file=sys.stderr)
        return []


class Server(McpServer):
    """zeromcp's server with proxy tools beside its own, each with the params schema its method describes."""

    def __init__(self, name, rpc=None, describe=True, wiki=""):
        super().__init__(name)
        self.rpc, self.found, self.describe, self.wiki = rpc, None, describe, wiki

    def pages(self):
        """The wiki prompts by name, each the page under the wiki folder, read from the tracker on every call."""
        if not (self.wiki and self.rpc):
            return {}
        try:
            listed = self.rpc.call("wiki.list", {"prefix": self.wiki}) or []
        except (OSError, RuntimeError, ValueError) as e:
            print("tkt mcp: no wiki prompts, since %s did not answer: %s" % (self.rpc.url, e), file=sys.stderr)
            return {}
        stem = self.wiki + "/"
        return {r["page"][len(stem) :]: r["page"] for r in listed if r["page"].startswith(stem)}

    def _mcp_prompts_list(self, cursor=None, _meta=None):
        listed = super()._mcp_prompts_list(cursor, _meta)
        listed["prompts"] += [
            {"name": name, "description": "The wiki page %s" % page, "arguments": []}
            for name, page in self.pages().items()
        ]
        return listed

    def _mcp_prompts_get(self, name, arguments=None, _meta=None):
        if not self.wiki or name in self.prompts.methods:
            return super()._mcp_prompts_get(name, arguments, _meta)
        page = "%s/%s" % (self.wiki, name)
        try:
            text = self.rpc.call("wiki.show", {"page": page})["text"]
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as e:
            raise JsonRpcException(-32002, "wiki prompt %s cannot be read: %s" % (page, e)) from None
        return {
            "description": "The wiki page %s" % page,
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
        }

    def proxied(self):
        """The proxy tools by name, from the endpoint's rpc.describe once it has answered; asked again until it does.
        A method plugin.verb is the tool plugin/verb."""
        if not self.describe:
            return {}
        if self.found is None and self.rpc:
            found = {}
            for d in self.rpc.describe():
                schema = d.get("params") if isinstance(d.get("params"), dict) else {"type": "object"}
                name = d["method"].replace(".", "/", 1)
                found[name] = {
                    "name": name,
                    "method": d["method"],
                    "description": d.get("doc") or "Call " + d["method"],
                    "inputSchema": schema,
                    "annotations": {"readOnlyHint": d.get("read") is True},
                }
            self.found = found or None
        return dict(self.found or {})

    def _mcp_tools_list(self, cursor=None, _meta=None):
        listed = super()._mcp_tools_list(cursor, _meta)
        listed["tools"] += [{k: v for k, v in t.items() if k != "method"} for t in self.proxied().values()]
        return listed

    def _mcp_tools_call(self, name, arguments=None, _meta=None):
        if name not in self.proxied():
            return super()._mcp_tools_call(name, arguments, _meta)
        tool = self.proxied()[name]
        try:
            meta = _meta if isinstance(_meta, dict) else {}
            who = {k: meta.get("tkt/" + k) for k in ("bot", "job")}
            out = self.rpc.call(tool["method"], arguments, who)
        except (OSError, RuntimeError, ValueError) as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
        text = out if isinstance(out, str) else json.dumps(out, indent=2)
        return {"content": [{"type": "text", "text": text}], "isError": False}


args = sys.argv[1:]


def read_prompt(path):
    """The prompt's text, or a plain error when its file went away after the servers were registered."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError as e:
        raise JsonRpcException(
            -32002,
            "prompt file %s is gone (%s); run tkt mcp bootstrap to list the prompts again" % (path, e.strerror or e),
        ) from None


rpc, name = None, "tkt"
if args[:1] == ["--name"]:
    name, args = args[1], args[2:]
if args[:1] == ["--rpc"]:
    rpc, args = Rpc(args[1]), args[2:]
wiki = ""
if args[:1] == ["--wiki"]:
    wiki, args = args[1].strip("/"), args[2:]
mcp = Server(name, rpc, not wiki, wiki)
for path in map(Path, args):
    plugin, component = prompt_name(path)
    prompt = lambda path=path: read_prompt(path)
    sources, key = (
        (roles_tier(path) or path.parent).parent / "sources.json",
        plugin if component is None else "%s/%s" % (plugin, component),
    )
    sourced = json.loads(sources.read_text()) if sources.is_file() else {}
    if key in sourced:
        prompt.__doc__ = sourced[key]
    else:
        if roles_tier(path):
            prompt.__doc__ = "The %s plugin's role: %s" % (plugin, component or plugin)
        elif path.parent.name == "prompts":
            prompt.__doc__ = "The %s plugin's action prompt: %s" % (plugin, component)
        else:
            prompt.__doc__ = "How to use the %s plugin: %s" % (plugin, component)
        if gist(path):
            prompt.__doc__ += "\n\n" + gist(path)
    mcp.prompts.method(prompt, key)
mcp.stdio()
