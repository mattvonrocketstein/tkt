"""The models concern's view, shared by its page and the harness card's tab: each model the agents run, by its urn,
with the agents that run it, as a model chip with its session and mchat buttons."""

import json
from html import escape as esc

from libtkt.harness.data import data
from libtkt.harness.util import HOME, html
from libtkt.ui import card


def _table() -> str:
    found = data("models")["models"]
    if not found:
        return '<p class="tkt-card-meta">No agent runs a model an mchat can reach.</p>'
    row = '<tr data-harness-anchor="%s"><td>%s</td><td>%s</td></tr>'
    rows = "".join(row % (esc(r["id"]), _chip(r), esc(", ".join(r["agents"]))) for r in found)
    return '<table class="tkt-harness-table"><tr><th>Model</th><th>Agents</th></tr>%s</table>' % rows


def _chip(row: dict) -> str:
    """A model as the ui plugin's model chip, with its session and mchat buttons."""
    data = {"id": row["id"], "urn": row["urn"], "mchat": row["urn"]}
    return '<span class="tkt-model-chip" data-model="%s"><code>%s</code></span>' % (
        esc(json.dumps(data)),
        esc(row["urn"]),
    )


def page():
    """The table as the page's whole view, styled by the harness card's stylesheet."""
    style = '<link rel="stylesheet" href="%s/ext/tkt/plugin/harness/agents.css">\n' % esc(HOME)
    script = '<script src="%s/ext/tkt/plugin/harness/anchor.js"></script>\n' % esc(HOME)
    return html(
        "<div class='fossil-doc' data-title='Models'>\n%s%s%s</div>\n" % (style, card("Models", _table()), script)
    )
