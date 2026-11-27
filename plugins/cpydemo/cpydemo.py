"""What cpydemo's command and its page share: asking tkt for tickets, and counting them."""

import json
import os
import subprocess
import sys

NAME = os.environ.get("TKT_PLUGIN_NAME") or "cpydemo"
# what tkt tells every plugin it runs, whatever language the plugin is written in
TOLD = ("TKT_SELF", "TKT_DB", "TKT_PLUGIN_NAME", "TKT_PLUGIN_DIR", "TKT_PLUGIN_URL")
RANK = ("Critical", "Severe", "Important", "Minor")


def die(message, code=1):
    sys.stderr.write("%s: %s\n" % (NAME, message))
    sys.exit(code)


def tkt(*args):
    """What the tkt that ran this plugin prints for these arguments."""
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run([os.environ.get("TKT_SELF") or "tkt", *args], env=env, capture_output=True, text=True)
    if done.returncode:
        die("tkt %s failed: %s" % (" ".join(args), done.stderr.strip()))
    return done.stdout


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
    return "%s %s" % (sys.implementation.name, ".".join(str(n) for n in sys.version_info[:3]))
