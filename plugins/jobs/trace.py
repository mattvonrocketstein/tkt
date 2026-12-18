"""A log as a trace, imported as from libtkt.jobs import trace: the urns it names in the order read, found by the
console's own urn.js, run under the omnibus's js engine so the two never read a log differently."""

import json
import os
import re
import shutil
import subprocess

import libtkt
from libtkt.harness import Trace

SCAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scan.js")


def engine() -> list:
    """The js engine a scan runs under: the omnibus's, an ape a shell starts, else qjs on the path; empty with neither."""
    if os.environ.get("TKT_OMNIBUS"):
        return ["sh", os.environ["TKT_OMNIBUS"], "--js"]
    qjs = shutil.which("qjs")
    return [qjs, "--std"] if qjs else []


def tree() -> dict:
    """The listing the git plugin's xref resolves paths against, as its paths.json serves it; empty with no git."""
    try:
        found = libtkt.library("git").path_index()
    except (ImportError, AttributeError, OSError):
        return {}
    return found if found and found.get("enabled") else {}


def scanned(text: str) -> list:
    """Each urn the text names as the console finds it, a source path as its src urn, with its line counted from 1, in
    order. RuntimeError with no js engine, or when the scan fails."""
    run = engine()
    if not run:
        raise RuntimeError("no js engine to scan with: run tkt as the omnibus")
    web = lambda plugin, name: os.path.join(libtkt.Plugin(plugin).dir or "", "web", name)
    xref = web("git", "xref.js")
    paths = tree() if os.path.isfile(xref) else {}
    given = json.dumps({"text": text, "tree": paths})
    scripts = [web("ui", "urn.js")] + ([xref] if paths else [])
    done = subprocess.run([*run, SCAN, *scripts], input=given, capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise RuntimeError("the scan failed: %s" % (done.stderr.strip() or "exit %d" % done.returncode))
    return json.loads(done.stdout)


def of(text: str) -> Trace:
    """The trace a text reads as: its urns in the order named, standing at the last."""
    return Trace(tuple(hit["urn"] for hit in scanned(text)))


def drawn(trace: Trace, root: str) -> dict:
    """A trace as any topo.json: root the center, each urn of the trace a node once, its hops the step that first
    reached it, and an edge for each move, root to the first urn and each to the next, typed by what it reaches."""
    from libtkt.objects import Graph
    from libtkt.urn import Urn

    typed = lambda text: Urn.parse(text).typed
    graph = Graph(typed(root))
    for ref in trace:
        graph.add(typed(ref.ref), len(graph.urns))
    first = [(root, trace.refs[0].ref)] if trace.refs and trace.refs[0].ref != root else []
    for a, b in first + trace.moves:
        graph.link(typed(a), typed(b), move(b))
    return graph.drawn().json()


# a move's relation by the kind of urn it reaches, trace for any other
MOVES = {"mcp": "tool", "src": "file"}


def move(to: str) -> str:
    """What a move to a urn is: a tool used, a file read, else a step of the trace."""
    m = re.match(r"urn:tkt:([^:;]+):", to)
    return MOVES.get(m.group(1), "trace") if m else "trace"
