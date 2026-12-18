"""The project plugin's pages, urn:tkt:plugin:project: its dboard, drawn from its config's board, and the same content in full as one card's tabs."""

import json
from html import escape as esc

from microdot.wsgi import Microdot

import libtkt
from libtkt import ui
from libtkt.jobs import Action
from libtkt.views import BaseView, files, home, serve

app = Microdot()


def submenu():
    """The submenu: a link to the openwiki plugin's home."""
    return (
        '<div class="submenu"><a class="label tkt-subicon" href="%s/ext/tkt/plugin/openwiki" title="OpenWiki: the project\'s generated docs">'
        '<img class="tkt-action-icon" src="%s/uv/plugin/openwiki/icons/openwiki.svg" alt="" width="16" height="16"><span>OpenWiki</span></a></div>\n'
    ) % (esc(home()), esc(home()))


# the plugin's views, each its path under the plugin's address and its tab's label
VIEWS = (("", "Dashboard"), ("/tabs", "Tabs"))


def views(shown):
    """The mark ui makes the page's panes chip from, as a pane plugin's is: each view's tab, the one shown marked."""
    tab = '<a href="%s%s" class="tkt-tab%s"%s>%s</a>'
    tabs = "".join(
        tab
        % (
            esc(files()),
            path,
            " tkt-tab-active" if path == shown else "",
            ' aria-current="page"' if path == shown else "",
            label,
        )
        for path, label in VIEWS
    )
    return '<span hidden data-tkt-panes="project"><span class="tkt-tabs">%s</span></span>\n' % tabs


def action_chip(row):
    """The action as ui's action chip, which ui.js builds from the row; its label is the fallback."""
    data = dict(row, home=home())
    return '<span class="tkt-action-chip" data-action="%s">%s</span>' % (esc(json.dumps(data)), esc(row["label"]))


def actions_panel():
    """The actions this project's own config gives, each as its chip."""
    rows = Action.rows(origin="project config")
    if not rows:
        return (
            '<p>This project configures no actions of its own. <a href="%s/ext/tkt/plugin/jobs#config">Add one</a>.</p>\n'
            % esc(home())
        )
    body = "".join('<div class="tkt-mk-target tkt-newspaper-item">%s</div>\n' % action_chip(r) for r in rows)
    return '<div class="tkt-mk-targets tkt-project-actions">\n%s</div>\n' % body


def tools_panel(urn):
    """The tools that fit the page's urn, as its Tools dropdown has them; tools.js fills the list."""
    return (
        '<div class="tkt-mk-targets tkt-tools-list" data-urn="%s"></div>\n<p class="tkt-tools-none" hidden>No tools fit this page.</p>\n'
        % esc(urn)
    )


def jobs_tab():
    """A tab-like link off the card to the jobs page, where every action and the jobs it ran are listed."""
    return (
        '<a class="tkt-tab tkt-tab-out" href="%s/ext/tkt/plugin/jobs" title="Every action, and the jobs they ran">Actions List'
        '<span class="tkt-ui-icon" aria-hidden="true" style="--tkt-icon: url(&quot;%s/uv/plugin/ui/icons/external-link.svg&quot;)"></span></a>'
    ) % (esc(home()), esc(home()))


class Project(BaseView):
    """The project as a whole, as a dboard: its json is the board from the plugin's config, which the dboard plugin's script draws."""

    at, title = "urn:tkt:plugin:project", "Project"
    styles, scripts = ("mk.css",), ("mk.js", "tools.js", "board.js")

    def page_json(self, request):
        return libtkt.config("plugins.project.board") or {}

    def page_html(self, request):
        board = "%s/ext/tkt/plugin/dboard" % esc(home())
        head = '<link rel="stylesheet" href="%s/dboard.css">\n<script defer src="%s/ui.js"></script>\n' % (board, board)
        body = '<div data-tkt-dboard data-api="%s?format=json"></div>\n' % esc(files())
        card = ui.card(
            "Project",
            body,
            kind="tkt-card-rsrc tkt-card-report",
            controls=True,
            spa={"auto": True},
            attrs={"data-urn": self.at},
        )
        return views("") + head + card


class Tabs(BaseView):
    """The project's content in full: one card, a tab each for its own actions, its Makefile's targets and its tools."""

    at, title = "urn:tkt:plugin:project", "Project"
    # the card's tabs, panels of this one page
    panes = (("actions", "Actions"), ("makefile", "Project Makefile"), ("tools", "Tools"))
    styles, scripts = ("mk.css",), ("mk.js", "tools.js")

    def page_html(self, request):
        body = (
            '<div class="tkt-tab-panel" data-tab="actions" role="tabpanel">\n%s</div>\n'
            '<div class="tkt-tab-panel" data-tab="makefile" data-src="%s/ext/tkt/plugin/project/makefiles" role="tabpanel" hidden></div>\n'
            '<div class="tkt-tab-panel" data-tab="tools" role="tabpanel" hidden>\n%s</div>\n'
        ) % (actions_panel(), esc(home()), tools_panel(self.at))
        return (
            views("/tabs")
            + submenu()
            + ui.card("Project", body, tabs=self.panes, tail=jobs_tab(), kind="tkt-card-actions")
        )


Project.route(app)
Tabs.route(app, "/tabs")
serve(app)
