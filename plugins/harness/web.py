"""harness's page: a tab per concern. The agents are drawn with the page; each other concern's tab takes its own
page's view when first shown."""

import os
from html import escape as esc

from microdot.wsgi import Microdot

from libtkt.harness.agents.page import names
from libtkt.harness.data import AT, data
from libtkt.harness.data import TABS as _TABS
from libtkt.harness.prompts import page as prompts
from libtkt.ui import card
from libtkt.util import person
from libtkt import config
from libtkt.views import BaseView, answers_json, as_json, serve

app = Microdot()
BASE = os.environ.get("SCRIPT_NAME") or ""
HOME = BASE.removesuffix("/ext/tkt/plugin/" + (os.environ.get("TKT_PLUGIN_NAME") or "harness"))

_CARD = [("dashboard", "Dashboard")] + _TABS


def _board():
    """Where the dboard plugin's script draws the board the config gives."""
    return '<div data-tkt-dboard data-api="%s/board?format=json"></div>\n' % esc(BASE)


# the tabs drawn with the page; every other tab's panel names its concern's page, for ui's tabs to fetch
_DRAWN = {
    "dashboard": _board,
    "agents": lambda: names("agents"),
    "roles": lambda: prompts.slot("Roles"),
    "prompts": lambda: prompts.slot("Prompts"),
}


def _panel(key, first):
    """A tab's panel: its view when it is drawn with the page, else empty with its concern's address."""
    shown = "" if first else " hidden"
    if key in _DRAWN:
        return '<div class="tkt-tab-panel" data-tab="%s"%s>%s</div>' % (key, shown, _DRAWN[key]())
    return '<div class="tkt-tab-panel" data-tab="%s" data-src="%s/%s"%s></div>' % (key, esc(BASE), key, shown)


class Harness(BaseView):
    """The tabbed page; its card carries its marks, since the card becomes the whole page."""

    at, title, tabs, scripts, marked = AT, "Harness", _CARD, ("agents.js", "mchat/mchat.js", "board.js"), False

    def page_html(self, request):
        panels = "".join(_panel(key, i == 0) for i, (key, _) in enumerate(_CARD))
        tail = '<span class="tkt-tabs"><a href="%s/ext/tkt/plugin/hub" class="tkt-tab">Hub</a></span>' % esc(HOME)
        attrs = {"data-nick": person(), "data-tkt-subtitle-urn": self.at}
        board = "%s/ext/tkt/plugin/dboard" % esc(HOME)
        head = '<link rel="stylesheet" href="%s/dboard.css">\n<script defer src="%s/ui.js"></script>\n' % (board, board)
        return (
            head
            + card(
                "",
                panels,
                tabs=_CARD,
                tail=tail,
                kind="tkt-card-harness",
                controls=True,
                spa={"auto": True},
                attrs=attrs,
            )
            + prompts.scripts()
        )

    def page_json(self, request):
        return data(request.args.get("filter") or "")


@app.get("/board")
@answers_json
def board(request):
    """The board from the plugin's config, which the dboard plugin's script draws."""
    return as_json(config("plugins.harness.board") or {})


Harness.route(app)
serve(app)
