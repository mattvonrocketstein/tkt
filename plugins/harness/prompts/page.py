"""The prompts concern's views, shared by its page, the roles concern's page and the harness card's tabs: one branch of
the mcp tree's prompts in tkt.mcp.selector, a pick opening that prompt's channel in irc's page."""

from html import escape as esc

from libtkt.harness.util import HOME, html
from libtkt.ui import card

OWN = HOME + "/ext/tkt/plugin/harness/prompts"


def slot(branch: str) -> str:
    """Where prompts.js puts the selector on the named branch: Prompts or Roles."""
    return '<div class="tkt-harness-prompts" data-branch="%s" data-irc="%s"></div>' % (
        esc(branch),
        esc(HOME + "/ext/tkt/plugin/session"),
    )


def scripts() -> str:
    """The mcp plugin's client and tree, then the script that fills each slot."""
    mcp = esc(HOME + "/ext/tkt/plugin/mcp")
    return (
        '<script src="%s/ui.js"></script>\n<script src="%s/mcp-browser.js"></script>\n<script src="%s/prompts.js"></script>\n'
        % (
            mcp,
            mcp,
            esc(OWN),
        )
    )


def page(branch: str):
    """The branch's selector as the page's whole view."""
    body = card(branch, slot(branch), kind="tkt-harness-prompts-card", spa={"auto": True, "footer": False})
    return html("<div class='fossil-doc' data-title='%s'>\n%s%s</div>\n" % (esc(branch), body, scripts()))
