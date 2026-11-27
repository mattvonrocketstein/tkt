"""What pydemo's command and its page share: asking tkt for tickets, and counting them."""

import json
import os
import sys

NAME = os.getenv("TKT_PLUGIN_NAME") or "pydemo"
# what tkt tells every plugin it runs, whatever language the plugin is written in
TOLD = ("TKT_SELF", "TKT_DB", "TKT_PLUGIN_NAME", "TKT_PLUGIN_DIR", "TKT_PLUGIN_URL")
RANK = ("Critical", "Severe", "Important", "Minor")


def die(message, code=1):
    sys.stderr.write("%s: %s\n" % (NAME, message))
    sys.exit(code)


def quote(word):
    return "'" + word.replace("'", "'\\''") + "'"


def tkt(*args):
    """What the tkt that ran this plugin prints for these arguments. MicroPython has no pipes, so the output goes by way of a file."""
    out = "%s/%s-%s" % (os.getenv("TMPDIR") or "/tmp", NAME, "".join("%02x" % b for b in os.urandom(6)))
    words = (os.getenv("TKT_SELF") or "tkt",) + args
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    os.unsetenv("GATEWAY_INTERFACE")
    status = os.system("%s >%s" % (" ".join(quote(w) for w in words), quote(out)))
    try:
        with open(out) as f:
            text = f.read()
        os.remove(out)
    except OSError:
        text = ""
    if status:
        die("tkt %s failed" % " ".join(args))
    return text


def open_tickets():
    return json.loads(tkt("todo", "200", "-f", "json"))


def plugin_actions():
    """This plugin's own actions, from its tkt.json by way of tkt config, so the tracker's layers apply."""
    found = json.loads(tkt("config", "plugins.%s.actions" % NAME) or "null") or []
    return [
        a
        for a in found
        if isinstance(a, dict) and a.get("scope") == "plugin" and a.get("enabled", True) and a.get("name")
    ]


def by_severity(tickets):
    """Pairs of a severity and how many tickets have it, the known severities first and in rank order."""
    counts = {}
    for t in tickets:
        counts[t["severity"]] = counts.get(t["severity"], 0) + 1
    known = [s for s in RANK if s in counts]
    return [(s, counts[s]) for s in known + sorted(s for s in counts if s not in RANK)]


def interpreter():
    return "%s %s" % (sys.implementation.name, ".".join(str(n) for n in sys.implementation.version[:3]))
