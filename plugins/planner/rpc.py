"""planner's json-rpc methods, which the jsonrpc plugin publishes as planner.<method>: one per tool of tools.py, each
taking an instruction, as harness's are, and symbolist.xref, which the symbolist-xref action runs as a job. Bare, it
lists them."""

import json
import sys

from libtkt.harness import rpc
from libtkt.planner import tools  # noqa: F401


def m_symbolist_xref(p):
    """The other files that mention a touch point's symbol: effort 1 by git grep at the point's ref, 2 by ast-grep and
    ctags over the working tree. Each step is said on stderr as it runs, which a job keeps as its log."""
    from libtkt.planner import xref

    point = p.get("point")
    if isinstance(point, str):
        point = json.loads(point)
    if not isinstance(point, dict):
        raise ValueError("point is not a json object")
    effort = int(p.get("effort") or 1)
    return xref.search(point, effort, say=lambda line: print(line, file=sys.stderr, flush=True))


METHODS = {"symbolist.xref": m_symbolist_xref}
PARAMS = {
    "symbolist.xref": {
        "type": "object",
        "required": ["point"],
        "properties": {
            "point": {"type": ["object", "string"], "description": "the touch point, or its json"},
            "effort": {"type": ["integer", "string"], "description": "1 for git grep, 2 for ast-grep and ctags"},
        },
    }
}


def main(args):
    if args and args[0] in METHODS:
        try:
            params = json.loads(sys.stdin.read() or "{}")
            print(json.dumps(METHODS[args[0]](params if isinstance(params, dict) else {})))
        except Exception as e:
            sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
            sys.exit(1)
        return
    if not args or args[0] == "--describe":
        import contextlib
        import io

        held = io.StringIO()
        with contextlib.redirect_stdout(held):
            rpc.main(args, plugin="planner")
        listed = json.loads(held.getvalue() or "[]")
        if not args:
            print(json.dumps(sorted(listed + list(METHODS))))
        else:
            mine = [
                {"method": m, "read": False, "bare": False, "doc": " ".join((fn.__doc__ or "").split()), "params": PARAMS[m]}
                for m, fn in sorted(METHODS.items())
            ]
            print(json.dumps(listed + mine))
        return
    rpc.main(args, plugin="planner")


if __name__ == "__main__":
    main(sys.argv[1:])
