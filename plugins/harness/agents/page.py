"""The agents concern's views, shared by its page, the classifiers concern's page and the harness card's default tab:
the agents or the classifiers the config names, each drawn from its json."""

import json
from html import escape as esc

from libtkt.harness.data import OWN, data
from libtkt.harness.util import html
from libtkt.ui import card
from libtkt.util import person


def _chip(kind, row):
    """An agent's name as the ui plugin's agent chip, the same one the actions page shows; a classifier's as code."""
    if kind != "agents":
        return "<code>%s</code>" % esc(row["name"])
    data = {k: v for k, v in row.items() if k != "config"}
    return '<span class="tkt-agent-chip" data-agent="%s"><code>%s</code></span>' % (
        esc(json.dumps(data)),
        esc(row["name"]),
    )


def names(kind):
    """The names under plugins.harness.<kind>, each an anchored item agents.js draws with Jedison from its json, and
    the whole of them as json for the card's toggle."""
    rows = data(kind)[kind]
    if not rows:
        return '<p class="tkt-card-meta">None configured.</p>'
    items = "".join(
        '<div class="tkt-harness-item" id="%s-%s" data-harness-anchor="%s"><div class="tkt-harness-name">%s</div>'
        '<div class="tkt-harness-form" data-json="%s"></div></div>'
        % (esc(kind[:-1]), esc(r["name"]), esc(r["name"]), _chip(kind, r), esc(json.dumps(r["config"])))
        for r in rows
    )
    return '<div class="tkt-harness-view">%s</div><pre class="tkt-harness-json" hidden>%s</pre>' % (
        items,
        esc(json.dumps({r["name"]: r["config"] for r in rows}, indent=2)),
    )


def page(kind: str):
    """The kind's names as the page's whole view, drawn by the harness card's script."""
    label = kind.capitalize()
    body = card(label, names(kind), kind="tkt-card-harness", controls=True)
    text = (
        "<div class='fossil-doc' data-title='%s' data-nick='%s'>\n%s<script src=\"%s/anchor.js\"></script>\n"
        '<script src="%s/agents.js"></script>\n<script src="%s/mchat/mchat.js"></script>\n</div>\n'
        % (esc(label), esc(person()), body, esc(OWN), esc(OWN), esc(OWN))
    )
    return html(text)
