"""The symbolist concern's json-rpc methods, published as planner.<method>: symbolist.xref, which the symbolist-xref
action runs as a job, and symbolist.define, which the page asks directly."""

import json
import sys

POINT = {"type": ["object", "string"], "description": "the microscope point, or its json"}


def given_point(p) -> dict:
    """The point a call names, as an object."""
    point = p.get("point")
    if isinstance(point, str):
        point = json.loads(point)
    if not isinstance(point, dict):
        raise ValueError("point is not a json object")
    return point


def m_symbolist_xref(p):
    """The other files that mention a microscope point's symbol: effort 1 by git grep at the point's ref, 2 by ast-grep and
    ctags over the working tree. Each step is said on stderr as it runs, which a job keeps as its log."""
    from libtkt.planner.symbolist import xref

    effort = int(p.get("effort") or 1)
    return xref.search(given_point(p), effort, say=lambda line: print(line, file=sys.stderr, flush=True))


def m_symbolist_define(p):
    """Where a microscope point's symbol is defined, and by which rule: same-file, imported, external, included, only,
    ranked or none; or definition, with its usages, when the point is at the definition itself."""
    from libtkt.planner.symbolist import xref

    return xref.resolve(given_point(p))


METHODS = {"symbolist.xref": m_symbolist_xref, "symbolist.define": m_symbolist_define}
PARAMS = {
    "symbolist.define": {"type": "object", "required": ["point"], "properties": {"point": POINT}},
    "symbolist.xref": {
        "type": "object",
        "required": ["point"],
        "properties": {
            "point": POINT,
            "effort": {"type": ["integer", "string"], "description": "1 for git grep, 2 for ast-grep and ctags"},
        },
    },
}
