"""cpydemo's command, tkt cpydemo: a tkt plugin written for CPython. Its page is web.py.

It needs a python3 on the path and nothing else: it learns about tkt from its environment, and asks tkt for tickets as json.
"""

import json
import os
import sys

from cpydemo import NAME, TOLD, by_severity, die, interpreter, open_tickets

USAGE = "usage: tkt %s [summary | env]" % NAME
HELP = {
    "name": NAME,
    "summary": "a demo plugin written for CPython",
    "commands": [
        {"name": "summary", "summary": "the open tickets, counted by severity; the default"},
        {"name": "env", "summary": "the interpreter, and what tkt told the plugin through its environment"},
    ],
}


def summary():
    tickets = open_tickets()
    print("%d open ticket(s)" % len(tickets))
    rows = by_severity(tickets)
    if not rows:
        return
    width = max(len(s) for s, _ in rows)
    top = max(n for _, n in rows)
    for severity, n in rows:
        print("%s  %s %d" % (severity.ljust(width), "#" * max(1, n * 30 // top), n))


def env():
    print("interpreter  %s" % interpreter())
    for name in TOLD:
        print("%s  %s" % (name, os.environ.get(name) or "-"))


def main(args):
    verb = args[0] if args else "summary"
    if len(args) > 1:
        die(USAGE, 2)
    if verb == "init":
        return
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
    elif verb == "summary":
        summary()
    elif verb == "env":
        env()
    else:
        die(USAGE, 2)


main(sys.argv[1:])
