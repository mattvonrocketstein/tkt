"""harness's json-rpc methods, which the jsonrpc plugin publishes as harness.<method>: one per tool of tools.py, each
taking an instruction. Bare, it lists them."""

import json
import sys

from libtkt import harness
from libtkt.harness import tools  # noqa: F401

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


def call(tool, p):
    instruction = harness.AIL.from_json(p)
    if not instruction.request.strip():
        raise ValueError("a tool call needs a request")
    return tool.run(instruction).to_json()


def main(args, plugin="harness"):
    """The rpc entry of a plugin's tools, those whose library defines them: harness's own, or another plugin's whose
    rpc.py calls this with its name."""
    tools = {n: t for n, t in harness.TOOLS.items() if t.plugin.name == plugin}
    if not args:
        print(json.dumps(sorted(tools)))
        return
    if args[0] == "--describe":
        # a tool runs an agent, so it is not one a key should start
        print(
            json.dumps(
                [
                    {"method": n, "read": False, "bare": False, "doc": t.description, "params": PARAMS}
                    for n, t in sorted(tools.items())
                ]
            )
        )
        return
    tool = tools.get(args[0])
    if not tool:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(call(tool, params if isinstance(params, dict) else {})))
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
