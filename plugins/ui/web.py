"""ui's page: a showcase of the components the skin loads on every page, each one live, plus the in-page RPC console."""

import json
import os
import re
from html import escape as esc

# Microdot comes with the python the tkt binary carries; a host's own python3 has it only if someone installed it there
from microdot.wsgi import Microdot, Response

from libtkt import tkt
from libtkt.ircd import util as ircd
from libtkt.ui import card
from libtkt.views import BaseView, answers_json, serve

NAME = os.environ.get("TKT_PLUGIN_NAME") or "ui"
app = Microdot()
# where tkt serves this plugin's files, and where it serves the app's own paths
FILES = os.environ.get("SCRIPT_NAME") or ""
HOME = FILES.removesuffix("/ext/tkt/plugin/" + NAME)


class Showcase(BaseView):
    """A demo page, at the plugin's urn and its path; one of the subviews leads with their links and showcase.js. The
    urn browser marks the urn it shows itself."""

    marked = False

    def __init__(self, path, title, draw, sub):
        self.at, self.title, self.draw, self.sub = "urn:tkt:plugin:%s%s" % (NAME, path.rstrip("/")), title, draw, sub

    def page_html(self, request):
        lead = (
            submenu(self.sub)
            + '<link rel="stylesheet" href="%s/showcase.css">\n<script defer src="%s/showcase.js"></script>\n'
            % (esc(FILES), esc(FILES))
            if self.sub is not None
            else ""
        )
        return lead + self.draw()


def page(path, title, sub=None):
    """Serve the html a function draws as a demo page at path."""
    return lambda draw: app.get(path)(Showcase(path, title, draw, sub).respond)


def buttons(*pairs):
    return '<div class="tkt-ui-actions">%s</div>' % "".join(
        '<button type="button" data-demo="%s">%s</button>' % (esc(k), esc(v)) for k, v in pairs
    )


def rows(*pairs):
    """A card body of several demos, each its markup and a note under it."""
    return "".join('%s<p class="tkt-card-meta">%s</p>' % (html, note) for html, note in pairs)


def tabs():
    """The navigation card: tabs, which need only markup since ui.js wires every one on the page, with the breadcrumbs in one panel."""
    names = (("crumbs", "Breadcrumbs"), ("tabs", "Tabs"))
    bodies = {
        "crumbs": '<div id="tkt-ui-crumbs"></div><p class="tkt-card-meta"><code>tkt.ui.crumbs(tree, opts)</code> over a mock tree, its line cut with '
        "ellipses; <code>tkt.ui.cardToc()</code> draws the cards line atop this page</p>",
        "tabs": "<p>These tabs: a card label of <code>.tkt-tab</code> links over <code>.tkt-tab-panel</code>s. The shown tab is in the address.</p>",
    }
    panels = "".join(
        '<div class="tkt-tab-panel" data-tab="%s"%s>%s</div>' % (n, "" if i == 0 else " hidden", bodies[n])
        for i, (n, _) in enumerate(names)
    )
    return card("", panels, tabs=names)


def base_console():
    """The card showcase.js puts an #echo console in, with the user's nick for it and buttons for the console's calls."""
    nick = ircd.nick(suffix=False)
    return card(
        "Console",
        buttons(("console-run", "run(help)"), ("console-say", "say(...)"), ("console-modal", "console.modal()")),
        kind="tkt-card-frame tkt-ui-console",
        attrs={"data-nick": nick},
        meta="gamja with no irc server: <code>tkt.irc.console</code> joins it to #echo, which this page answers.",
    )


def base_notebook():
    """The card showcase.js puts a #nb notebook in: a console with a tree for its channel list, replies drawn as markdown."""
    nick = ircd.nick(suffix=False)
    return card(
        "Notebook",
        buttons(
            ("nb-md", "say(markdown)"),
            ("nb-code", "say(fences)"),
            ("nb-table", "say(table)"),
            ("nb-run", "run(show markdown)"),
            ("nb-modal", "notebook.modal()"),
            ("nb-pick", "notebook.pick()"),
            ("nb-own", "notebook.modal(own channel)"),
        ),
        kind="tkt-card-frame tkt-ui-notebook",
        attrs={"data-nick": nick},
        meta="<code>tkt.ui.notebook</code>: a console with a tree for its channel list; replies render as markdown, with fences highlighted.",
    )


def base_urn():
    """The card urn-browser.js puts its reader in: the urn kinds, a kind's ids, and the picked one read in place."""
    return card(
        "URN browser",
        "",
        kind="tkt-card-frame tkt-ui-urn",
        attrs={"data-nick": ircd.nick(suffix=False)},
        spa={"footer": False},
        meta="<code>tkt.urn.reader</code>: pick a urn to read it here; enter opens its page.",
    )


def base_console_min():
    """A card with a button that opens a #nb-min console.min modal."""
    return card(
        "Minimal console",
        buttons(("min-open", "console.min()"), ("min-quake", "console.quake()")),
        kind="tkt-ui-console-min",
        meta="<code>tkt.ui.console.min</code>: a notebook modal in small type, its tree a thin edge that drags open; <kbd>Esc</kbd> or <kbd>\</kbd> in an empty composer closes it. <kbd>\</kbd> on any page opens <code>tkt.ui.console.quake</code>.",
    )


def chips():
    """Rows showcase.js fills with mock chips; the page fetches no real status. Chat buttons need the irc address and a nick."""
    irc = "%s/ext/tkt/plugin/session" % HOME
    nick = ircd.nick(suffix=False)
    attrs = ' data-irc="%s" data-nick="%s"' % (esc(irc), esc(nick))
    row = '<div class="tkt-ui-actions" id="tkt-ui-%s"%s></div>'
    return rows(
        (row % ("svcs", attrs), "<code>tkt.ui.svc(obj)</code>, and a plugin from <code>tkt.ui.chip(kind, obj)</code>"),
        (row % ("models", attrs), "<code>tkt.ui.model(obj)</code>"),
        (row % ("tickets", ""), "<code>tkt.ui.ticket(obj)</code>"),
        (row % ("jobs", ""), "<code>tkt.ui.job(obj)</code>"),
        (row % ("wikis", ""), "<code>tkt.ui.wiki(obj)</code> and <code>tkt.ui.forum(obj)</code>"),
    )


SUBVIEWS = (
    ("views", "Views"),
    ("chips", "Chips"),
    ("rails", "Rails"),
    ("console", "Console"),
    ("pipeliner", "Pipeliner"),
    ("tufte", "Tufte"),
)


def submenu(here=""):
    """The links to this page's subviews, the one shown marked; the plugin's own chip in the bar leads back to the first page."""
    return "<div class='submenu'>%s</div>\n" % " ".join(
        "<a class='label%s' href='%s/%s'>%s</a>"
        % (" tkt-submenu-active" if path == here else "", esc(FILES), path, label)
        for path, label in SUBVIEWS
    )


@page("/", "UI Components", "")
def index():
    body = '<p class="tkt-card-meta">The pieces ui.js and ui.css give every page. Each button calls <code>tkt.ui</code> on this page.</p>\n'
    body += card(
        "Feedback",
        rows(
            (
                buttons(
                    ("toast-info", "Info"),
                    ("toast-success", "Success"),
                    ("toast-warning", "Warning"),
                    ("toast-danger", "Danger"),
                    ("toast-sticky", "Until closed"),
                ),
                "<code>tkt.ui.toast(msg, variant, duration)</code>",
            ),
            (buttons(("progress", "Count to ten")), "<code>tkt.ui.progress(value, max)</code>, here inside a toast"),
            (
                buttons(("thinking", "Toggle thinking")),
                "<code>tkt.ui.thinking()</code> loops the site logo and sweeps the loading bar",
            ),
            (
                '<div id="tkt-ui-pulse">%s</div>' % buttons(("pulse", "Toggle pulse")),
                "<code>tkt.ui.pulse(id)</code> breathes an element, here this button",
            ),
        ),
    )
    body += card(
        "Icons",
        rows(
            (
                '<div class="tkt-ui-actions" id="tkt-ui-icons"></div>',
                "<code>tkt.ui.icon(name)</code>, <code>tkt.ui.iconButton()</code> and <code>tkt.ui.copyButton(text)</code>",
            ),
            (
                '<div class="tkt-ui-actions" id="tkt-ui-poly-fx"></div>'
                '<div id="tkt-ui-poly-zoo"><div class="tkt-ui-actions" id="tkt-ui-poly"></div><div class="tkt-ui-actions" id="tkt-ui-poly-big"></div></div>',
                "<code>poly-*</code> icons, hidden edges faint; "
                "click one to copy its call; the buttons above try theme colors and lamps",
            ),
            (
                '<div class="tkt-ui-actions" id="tkt-ui-stars"></div>',
                "<code>tkt.ui.sprite(steps, size, secsPerStep)</code> cross-fades a cycle of icons; <code>tkt.ui.stack()</code> shuffles a stack's height",
            ),
        ),
    )
    return body


@page("/views", "UI Views", "views")
def views():
    """The view demos: modals, the spa, and the card of tabs and breadcrumbs the spa button moves."""
    body = card(
        "Views",
        rows(
            (
                buttons(("modal", "Bare modal"), ("modal-spec", "modal(spec)")),
                "<code>tkt.ui.modal(spec)</code> takes the card spec of <code>tkt.ui.card(spec)</code> and python's <code>libtkt.ui.card</code>; "
                "a class name alone gives a bare dialog for <code>tkt.ui.modalHeader()</code>",
            ),
            (
                buttons(("spa-card", "spa(the Breadcrumbs card)"))
                + '<div class="tkt-ui-actions"><a href="%s/spa">Open the spa demo</a></div>' % esc(FILES),
                "<code>tkt.ui.spa(spec)</code> repaints the main display with that card, or moves a card from the page, tabs and all; "
                "<code>tkt.ui.notebook.spa()</code> and <code>tkt.irc.console.spa()</code> take the same spec",
            ),
        ),
    )
    return body + tabs()


@page("/chips", "UI Chips", "chips")
def chips_page():
    """The chip demos, a row for each kind, all from mock data."""
    return card("Chips", chips(), note="Mock data; <code>tkt.ui.chip(kind, obj)</code> draws any kind by its name.")


# each heading names its section by the page's own urn, which makes it a section chip with a run
RAILS_TEXT = (
    "<h2 id='%(m)s-plan' data-urn='%(u)s#%(m)s-plan'>Plan</h2>\n<p>Each section hangs off its own run, and a click on a run's node folds it.</p>\n"
    "<h3 id='%(m)s-steps' data-urn='%(u)s#%(m)s-steps'>Steps</h3>\n<ul><li>draw the states</li><li>place the labels</li></ul>\n"
    "<pre><code>tkt.ui.rails.mode('%(m)s')</code></pre>\n"
    "<h3 id='%(m)s-risks' data-urn='%(u)s#%(m)s-risks'>Risks</h3>\n<p>A deeper section's run is lighter and stands a step in.</p>\n"
    "<h2 id='%(m)s-notes' data-urn='%(u)s#%(m)s-notes'>Notes</h2>\n<p>The last section.</p>\n"
)


@page("/rails", "UI Rails", "rails")
def rails():
    """The three rail modes side by side, each card's body set to its own mode by data-tkt-rails."""
    notes = {
        "brackets": "a curly bracket per section, with nodes at its ends and middle",
        "minimal": "no run; a chevron before each heading folds its section",
        "accent": "a plain left border that thins and fades with depth",
    }
    return "".join(
        card(
            m.capitalize(),
            '<div class="markdown" data-tkt-rails="%s">%s</div>'
            % (m, RAILS_TEXT % {"m": m, "u": "urn:tkt:plugin:%s/rails" % NAME}),
            note='<code>data-tkt-rails="%s"</code>: %s' % (m, notes[m]),
        )
        for m in ("brackets", "minimal", "accent")
    )


@page("/console", "UI Console", "console")
def console():
    """The console demos: the base console, the notebook and the minimal console, each live on this page."""
    return base_console() + base_notebook() + base_console_min()


page("/console/urn", "URN Browser")(base_urn)


@page("/spa", "UI SPA")
def spa():
    """A demo of tkt.ui.spa: spa.js repaints the main display with a notebook, a console or a plain view."""
    return '<script defer src="%s/spa.js"></script>\n<div data-nick="%s"></div>\n' % (
        esc(FILES),
        esc(ircd.nick(suffix=False)),
    )


@app.get("/ticket/<ticket>")
def ticket(request, ticket):
    """One ticket for the ticket preview, from tkt show's json: its title, its status, severity and tags, and its body."""
    if not re.fullmatch("[0-9a-f]{4,40}", ticket):
        return {"error": "bad ticket id: %s" % ticket}, 400
    try:
        t = json.loads(tkt("show", ticket, "-f", "json"))
    except RuntimeError as e:
        return {"error": str(e)}, 404
    title, body = t.get("title") or "", (t.get("body") or "").strip()
    meta = [v for v in (t.get("status"), t.get("severity"), t.get("tags")) if v]
    # fossil draws the markdown, as it does on the ticket's own page, keeping only html that is safe to show
    try:
        html = tkt("run", "test-markdown-render", "--safe", "-", stdin=body) if body else ""
    except RuntimeError:
        html = ""
    return {"id": ticket, "title": title, "meta": meta, "body": body, "html": html}


@app.post("/md")
def md(request):
    """Markdown in the request body as fossil draws it, keeping only html that is safe to show; a notebook's replies use it."""
    body = (request.body or b"").decode("utf-8", "replace")
    try:
        html = tkt("run", "test-markdown-render", "--safe", "-", stdin=body) if body.strip() else ""
    except RuntimeError as e:
        return {"error": str(e)}, 500
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


# each group the recent api gives, and the listing it is read from; files come a provider at a time
RECENT = {
    "ticket": "ticket/?",
    "wiki": "wiki/?",
    "git": "src/?provider=git&",
    "fs": "src/?provider=fs&",
    "jobs": "jobs/?",
}


@app.get("/recent")
@answers_json
def recent(request):
    """What changed last, as json: each group's listing, newest first, at most limit of each, by group; kinds, a comma
    list of ticket, wiki, git, fs and jobs, picks them."""
    from concurrent.futures import ThreadPoolExecutor

    from libtkt.views import fetched

    kinds = [k for k in (request.args.get("kinds") or ",".join(RECENT)).split(",") if k in RECENT]
    got = request.args.get("limit") or ""
    limit = int(got) if got.isdigit() else 10

    def listing(kind):
        status, _, body = fetched("/ext/tkt/plugin/%sformat=json&sort=-mtime&limit=%d" % (RECENT[kind], limit))
        got = json.loads(body) if status == 200 else []
        return got.get("jobs", got.get("items", [])) if isinstance(got, dict) else got

    with ThreadPoolExecutor(len(kinds) or 1) as pool:
        found = dict(zip(kinds, pool.map(listing, kinds)))
    return {"limit": limit, "kinds": found}


@app.get("/rich")
@answers_json
def rich(request):
    """Answers only where this page runs, as on the omnibus; report.js leaves a report plain without it."""
    return {"rich": True}


@app.get("/search")
@answers_json
def search_json(request):
    """The search page's results as json, for /search with format=json, which the hub's ingress sends here."""
    import search

    return search.results({k: request.args.get(k) for k in request.args})


serve(app)
