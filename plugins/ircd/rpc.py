"""ircd's json-rpc methods, which the jsonrpc plugin publishes as ircd.<method>. Bare, it lists them."""

import json
import sys

from libtkt.ircd import util


def m_clear(p):
    """Wipe a channel's history on the server, for everyone; seeded or not, the channel ends up registered to tkt."""
    channel = str(p.get("channel") or "")
    return {"channel": channel, "chanserv": util.clear(channel)}


METHODS = {"clear": m_clear}
# each method's params as a json schema, for the jsonrpc plugin's rpc.describe
PARAMS = {
    "clear": {
        "type": "object",
        "required": ["channel"],
        "properties": {"channel": {"type": "string", "description": "the channel, such as #t-<id>"}},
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
                        "read": False,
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
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


main(sys.argv[1:])
