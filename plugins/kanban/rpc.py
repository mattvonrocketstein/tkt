"""kanban's json-rpc methods, which the jsonrpc plugin publishes as kanban.<method>. Bare, it lists them."""

import json
import sys

from libtkt import kanban as lib


def m_where(p):
    """Which lane of a board a ticket belongs in now, by the board's own lane rules."""
    return lib.where(str(p.get("board") or ""), str(p.get("ticket") or ""))


METHODS = {"where": m_where}
# each method's params as a json schema, for the jsonrpc plugin's rpc.describe
PARAMS = {
    "where": {
        "type": "object",
        "required": ["board", "ticket"],
        "properties": {
            "board": {"type": "string", "description": "the board's name"},
            "ticket": {"type": "string", "description": "the ticket's id"},
        },
    }
}


def main(args):
    if not args:
        print(json.dumps(sorted(METHODS)))
        return
    if args[0] == "--describe":
        print(
            json.dumps(
                [
                    {
                        "method": m,
                        "read": True,
                        "bare": False,
                        "doc": " ".join((fn.__doc__ or "").split()),
                        "params": PARAMS[m],
                    }
                    for m, fn in sorted(METHODS.items())
                ]
            )
        )
        return
    fn = METHODS.get(args[0])
    if not fn:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(fn(params if isinstance(params, dict) else {})))
    except (LookupError, ValueError, RuntimeError) as e:
        sys.stderr.write("%s\n" % e)
        sys.exit(1)


main(sys.argv[1:])
