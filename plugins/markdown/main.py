"""markdown: markdown as data, over libtkt.markdown: a text's sections as json, the delta between two texts, and that
delta replayed on a third. Each text is a file, - for stdin, or a urn whose markdown is read."""

import json as jsonlib
import sys
from typing import Annotated

try:
    from libtkt import Plugin, die, markdown, note
except ImportError as e:
    sys.exit("markdown: needs libtkt (%s, under %s); use the omnibus tkt" % (e, sys.executable))

plugin = Plugin(
    __file__,
    "markdown as data: sections as json, the delta between two texts, and that delta replayed on a third",
    notes=[
        "Each text is a file, - for stdin, or a urn, whose markdown is read: a ticket's description, a wiki page's body, or one section of either by #name."
    ],
)
Json = Annotated[bool, "print json"]


def read(source: str) -> str:
    """The text a source names: stdin for -, a urn's markdown for a urn, else the file at that path."""
    if source == "-":
        return sys.stdin.read()
    if source.startswith("urn:"):
        try:
            return markdown.text_of(source)
        except (ValueError, NotImplementedError) as e:
            die("%s: %s" % (source, e))
    try:
        with open(source, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        die("%s: %s" % (source, e.strerror))


def said(op: dict) -> str:
    """One edit of a delta as a line."""
    key = op.get("key") or "(top)"
    where = " under %s" % op["parent"] if op.get("parent") else ""
    where += " before %s" % op["before"] if op.get("before") else ""
    return {
        "rename": "rename %s -> %s" % (key, op.get("to")),
        "add": "add %s%s" % (key, where),
        "move": "move %s%s" % (key, where),
        "set": "set %s %s" % (key, op.get("name")),
        "remove": "remove %s" % key,
    }.get(op.get("op"), jsonlib.dumps(op))


@plugin.command
def json_(source: str, *, urn_base: Annotated[str, "key each section by its urn under this one"] = ""):
    """A text's sections as json: each one's title, level, own text and subsections, or keyed by urn under urn_base."""
    return markdown.to_json(read(source), urn_base=urn_base or None)


@plugin.command
def diff(src: str, dest: str, *, json: Json = False):
    """The edits that take src's sections to dest's: retitle, add, move, body and remove, in the order reconcile
    replays them."""
    ops = markdown.diff(read(src), read(dest))
    return ops if json else "\n".join(said(op) for op in ops)


@plugin.command
def reconcile(delta: str, text: str, *, json: Json = False):
    """The text with delta, as diff --json gives it, replayed on it; each edit it could not make, and why, on stderr.
    Exit 1 when there was one; the text is printed either way, and none of it is lost."""
    try:
        ops = jsonlib.loads(read(delta))
    except ValueError as e:
        die("%s is not a delta: %s" % (delta, e))
    made, conflicts = markdown.reconcile(ops, read(text))
    if json:
        print(jsonlib.dumps({"text": made, "conflicts": conflicts}))
    else:
        sys.stdout.write(made if made.endswith("\n") or not made else made + "\n")
        for c in conflicts:
            note("%s: %s" % (said(c), c["why"]))
    if conflicts:
        sys.exit(1)


if __name__ == "__main__":
    plugin.main()
