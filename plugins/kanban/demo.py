"""kanban's demo tickets, which fill every lane of the Demo board: what they are, and adding them to a tracker. Each
body is in demo/<key>.md."""

import json
import os
import re

from libtkt import note, tkt

HERE = os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__))

# title, status, type, severity, subsystem and key; in Open, half show work under way, so Groom Board moves those to WIP
TICKETS = [
    ("DEMO: lorem ipsum toggle", "Open", "Feature_Request", "Minor", "ui", "lorem-toggle"),
    ("DEMO: consectetur adipiscing wraps badly", "Open", "Code_Defect", "Severe", "ui", "adipiscing-wraps"),
    ("DEMO: let sed do eiusmod tempor", "Open", "Feature_Request", "Important", "cli", "sed-eiusmod"),
    ("DEMO: lorem ipsum dolor sit amet", "Open", "Feature_Request", "Minor", "devx", "dolor-sit-amet"),
    ("DEMO: ut labore et dolore scroll away", "Open", "Code_Defect", "Important", "ux", "labore-scroll"),
    ("DEMO: magna aliqua by its severity", "Open", "Feature_Request", "Minor", "ui", "magna-severity"),
    ("DEMO: ut enim ad minim veniam", "WIP", "Feature_Request", "Important", "automation", "enim-veniam"),
    ("DEMO: quis nostrud lags after a drop", "WIP", "Code_Defect", "Critical", "ux", "nostrud-lags"),
    ("DEMO: document the ullamco laboris", "Review", "Documentation", "Minor", "docs", "ullamco-docs"),
    ("DEMO: duis aute irure dolor", "Review", "Feature_Request", "Important", "cli", "duis-aute"),
    ("DEMO: cillum dolore in config order", "Closed", "Code_Defect", "Severe", "tests", "cillum-order"),
    ("DEMO: excepteur sint occaecat", "Closed", "Feature_Request", "Important", "devx", "excepteur"),
]
# links and comments name a ticket by its key; a subtask and its parent
PARENTS = [
    ("ullamco-docs", "duis-aute"),
    ("excepteur", "duis-aute"),
    ("sed-eiusmod", "enim-veniam"),
    ("lorem-toggle", "enim-veniam"),
    ("dolor-sit-amet", "enim-veniam"),
    ("cillum-order", "magna-severity"),
    ("adipiscing-wraps", "magna-severity"),
    ("labore-scroll", "nostrud-lags"),
]
# a ticket and what it waits on
BLOCKS = [
    ("nostrud-lags", ["labore-scroll"]),
    ("magna-severity", ["adipiscing-wraps", "cillum-order"]),
    ("lorem-toggle", ["adipiscing-wraps"]),
    ("sed-eiusmod", ["dolor-sit-amet"]),
    ("ullamco-docs", ["sed-eiusmod"]),
    ("duis-aute", ["ullamco-docs"]),
    ("enim-veniam", ["excepteur"]),
]
# a ticket, the bot that comments on it or none for the tracker's user, and the text, keys in double braces
COMMENTS = [
    ("sed-eiusmod", "", "Veniam half merged. `--dry-run` turned out handy for the docs, so it stays."),
    ("sed-eiusmod", "scout", "Waits on {{dolor-sit-amet}}: the eiusmod half runs in whichever order that settles."),
    (
        "sed-eiusmod",
        "reviewer",
        "- `--tempor=0` loops forever; clamp it to 1.\n- The exit-code table matches the code.",
    ),
    ("enim-veniam", "", "Steps 1 and 2 ran clean three nights in a row."),
    (
        "enim-veniam",
        "scout",
        "Three subtasks: {{sed-eiusmod}}, {{lorem-toggle}} and {{dolor-sit-amet}}. Only the last has no owner.",
    ),
    ("dolor-sit-amet", "", "Timed option B on last night's data: 1 min 40 s extra. Going with **B**."),
    (
        "dolor-sit-amet",
        "reviewer",
        "B is fine. Write the order into {{sed-eiusmod}}'s help so nobody has to find this ticket.",
    ),
    ("adipiscing-wraps", "", "`overflow-wrap: anywhere` fixes Chrome and Firefox; Safari still hyphenates."),
    ("adipiscing-wraps", "scout", "Two tickets wait on this: {{lorem-toggle}} and {{magna-severity}}."),
    ("labore-scroll", "", "Confirmed: `bind()` runs on every redraw. One listener per lane from now on."),
    ("labore-scroll", "reviewer", "The `passive: true` is a nice touch. Does the header fix go in the same change?"),
    ("excepteur", "", "Shipped in 0.0.0; no complaints about the new default so far."),
    ("ullamco-docs", "", "Added the `--aliquip` example to 2.2."),
    ("magna-severity", "", "Went with Important as its own rank, between Severe and Minor."),
    ("nostrud-lags", "", "Profiled a drop: 940 ms in `redraw`, 11 lanes drawn for 2 that changed."),
    (
        "nostrud-lags",
        "scout",
        "Same listener as {{labore-scroll}}, which fires twice. Fixing that one first may halve this.",
    ),
    (
        "duis-aute",
        "reviewer",
        "- `--aute` reads well.\n- `irure` should exit 1, not 2, when it says *dolor*.\n\nApprove once that's in.",
    ),
    ("duis-aute", "", "Exit code fixed. The docs are {{ullamco-docs}}."),
    ("ullamco-docs", "reviewer", "Step 2.2 needs an example of `--aliquip`."),
    ("cillum-order", "", "Closing: the value-order test passes on every config in the fixtures."),
    (
        "magna-severity",
        "scout",
        "Waits on {{cillum-order}} for the sort, now closed, and on {{adipiscing-wraps}} for the label width.",
    ),
    ("lorem-toggle", "", "Started on the toggle; <kbd>Alt</kbd>+<kbd>L</kbd> is free in every browser I tried."),
]
NOTE = "\n\n(A demo ticket for the kanban Demo board, added by tkt init --demo; delete it when you like.)\n"


def seed():
    """Add the demo tickets this tracker lacks, by title, with their links and comments; say how many."""
    try:
        titles = ", ".join("'%s'" % t[0].replace("'", "''") for t in TICKETS)
        have = {
            r["title"]: r["id"]
            for r in json.loads(
                tkt(
                    "sql", "--json", "select title, substr(tkt_uuid, 1, 10) id from ticket where title in (%s)" % titles
                )
                or "[]"
            )
        }
        ids, fresh, bodies = {}, set(), {}
        for title, status, kind, severity, subsystem, key in TICKETS:
            if title in have:
                ids[key] = have[title]
                continue
            with open(os.path.join(HERE, "demo", key + ".md")) as f:
                bodies[key] = f.read().rstrip() + NOTE
            out = tkt(
                "new",
                "title=" + title,
                "status=" + status,
                "type=" + kind,
                "severity=" + severity,
                "subsystem=" + subsystem,
                "tags=demo kanban",
                stdin=bodies[key],
            )
            ids[key] = out.split()[-1][:10]
            fresh.add(key)
        # a body that names other tickets is written again once every id is known
        for key in fresh:
            if "{{" in bodies[key]:
                tkt("edit", ids[key], stdin=urns(bodies[key], ids))
        for child, parent in PARENTS:
            if child in fresh:
                tkt("parent", ids[child], ids[parent])
        for key, waits in BLOCKS:
            if key in fresh:
                tkt("block", ids[key], *(ids[w] for w in waits))
        for key, who, text in COMMENTS:
            if key in fresh:
                tkt("comment", ids[key], *(["as=bot:" + who] if who else []), stdin=urns(text, ids))
        note("demo tickets: added %d, %d were already there" % (len(fresh), len(TICKETS) - len(fresh)))
    except (RuntimeError, ValueError) as e:
        note("demo tickets: adding them failed: %s" % e)


def urns(text, ids):
    """The text with each {{key}} of a demo ticket made its urn."""
    return re.sub(r"\{\{([\w-]+)\}\}", lambda m: "urn:tkt:ticket:" + ids[m.group(1)], text)
