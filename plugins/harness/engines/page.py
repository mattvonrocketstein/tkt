"""The engines concern's view: each service of kind inference, with its running state and a link to its api."""

from html import escape as esc

from libtkt.harness.data import data
from libtkt.harness.util import HOME, html
from libtkt.ui import card


def _table() -> str:
    """Each service of kind inference as ui's engine chip: its service chip and a link to its api."""
    found = data("engines")["engines"]
    if not found:
        return '<p class="tkt-card-meta">No service in the config has kind inference.</p>'
    rows = "".join(
        '<tr data-harness-anchor="%s"><td><span class="tkt-engine-chip" data-api="%s">%s</span></td></tr>'
        % (esc(r["name"]), esc(r["base_url"]), _service_chip(r))
        for r in found
    )
    more = (
        '<p class="tkt-card-meta"><a href="%s/ext/tkt/plugin/inference">each one\'s models, in Inference</a></p>'
        % esc(HOME)
    )
    return '<table class="tkt-harness-table"><tr><th>Engine</th></tr>%s</table>%s' % (rows, more)


def _service_chip(row):
    """A service as ui's tkt-service chip, with its running state and its plugin as the services plugin knows them."""
    name = row["name"]
    attrs = {"name": name, "href": row["href"], "enabled": "on" if row["enabled"] else "off"}
    if row.get("state"):
        attrs["state"] = row["state"]
    if "plugin" in row:
        p = row["plugin"]
        attrs["plugin"] = p
        if p == name:
            attrs["plugin-own"] = ""
        if p:
            attrs["plugin-href"] = "%s/ext/tkt/plugin/plugman/%s" % (HOME, p)
    data = "".join(' data-%s="%s"' % (k, esc(v)) for k, v in attrs.items())
    return '<span class="tkt-service"%s>%s</span>' % (data, esc(name))


def page():
    """The table as the page's whole view, styled by the harness card's stylesheet."""
    style = '<link rel="stylesheet" href="%s/ext/tkt/plugin/harness/agents.css">\n' % esc(HOME)
    script = '<script src="%s/ext/tkt/plugin/harness/anchor.js"></script>\n' % esc(HOME)
    return html(
        "<div class='fossil-doc' data-title='Engines'>\n%s%s%s</div>\n" % (style, card("Engines", _table()), script)
    )
