"""bots' json-rpc methods, which the jsonrpc plugin publishes as bots.<method>. Bare, it lists them."""

import json
import sys

from libtkt.bots import BOTS


def m_list(p):
    """Every bot, as json: the tkt account's, each agent's and each tool's, with its kind, tool, whether it is the
    default and the channels it joins."""
    return [b.to_json() for b in BOTS.values()]


METHODS = {"list": m_list}
# each method's params as a json schema, for the jsonrpc plugin's rpc.describe
PARAMS = {"list": {"type": "object", "required": [], "properties": {}}}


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
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


main(sys.argv[1:])
