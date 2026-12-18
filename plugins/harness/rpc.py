"""harness's json-rpc methods, which the jsonrpc plugin publishes as harness.<method>: one per tool of tools.py, each
taking an instruction. Bare, it lists them."""

import json
import sys

import libtkt
from libtkt import harness

# a tool's params, an instruction, as a json schema for the jsonrpc plugin's rpc.describe
PARAMS = {
    "type": "object",
    "required": ["request"],
    "properties": {
        "agent": {"type": "string", "description": "the agent of the config that runs it"},
        "request": {"type": "string", "description": "what is asked"},
        "library": {
            "type": "array",
            "items": {"type": "object"},
            "description": "MCP items by ref, a urn or a resource's uri, each with its arguments",
        },
        "source": {
            "type": ["string", "null"],
            "description": "what it is about, by urn: urn:tkt:ticket:<id>, urn:tkt:wiki:<page> or urn:tkt:kanban:<board>",
        },
        "history": {
            "type": "array",
            "items": {"type": "string"},
            "description": "the conversation so far, oldest first",
        },
    },
}


def _call(tool, p):
    instruction = harness.AIL.from_json(p)
    if not instruction.request.strip() and not instruction.source:
        raise ValueError("a tool call needs a request or a source")
    return tool.run(instruction).to_json()


def _methods(plugin: str):
    """A concern's own rpc methods, and their params: the method and params tables of each concern's rpc module."""
    found, params = {}, {}
    for module in libtkt.discover(plugin, "rpc"):
        if module.__name__.count(".") > 2:
            found.update(getattr(module, "METHODS", {}))
            params.update(getattr(module, "PARAMS", {}))
    return found, params


def main(args, plugin="harness"):
    """The rpc entry of a plugin's tools, those its library or its concerns' define, and its concerns' own methods:
    harness's, or another plugin's whose rpc.py calls this with its name."""
    libtkt.discover(plugin, "tools")
    tools = {n: t for n, t in harness.TOOLS.items() if t.plugin.name == plugin}
    own, own_params = _methods(plugin)
    if not args:
        print(json.dumps(sorted(list(tools) + list(own))))
        return
    if args[0] == "--describe":
        # a tool runs an agent, so it is not one a key should start
        print(
            json.dumps(
                [
                    {"method": n, "read": False, "bare": False, "doc": t.description, "params": PARAMS}
                    for n, t in sorted(tools.items())
                ]
                + [
                    {
                        "method": n,
                        "read": False,
                        "bare": False,
                        "doc": " ".join((fn.__doc__ or "").split()),
                        "params": own_params.get(n, {"type": "object"}),
                    }
                    for n, fn in sorted(own.items())
                ]
            )
        )
        return
    tool, fn = tools.get(args[0]), own.get(args[0])
    if not tool and not fn:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        params = params if isinstance(params, dict) else {}
        print(json.dumps(fn(params) if fn else _call(tool, params)))
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
