"""ui's page: a showcase of the components the skin loads on every page, each one live, plus the in-page RPC console."""

import os
import re
from html import escape as esc
from wsgiref.handlers import CGIHandler

# Microdot comes with the python the tkt binary carries; a host's own python3 has it only if someone installed it there
from microdot.wsgi import Microdot, Response

from libtkt import tkt
from libtkt.ircd import util as ircd
from libtkt.ui import card

NAME = os.environ.get("TKT_PLUGIN_NAME") or "ui"
app = Microdot()
# where tkt serves this plugin's files, and where it serves the app's own paths
FILES = os.environ.get("SCRIPT_NAME") or ""
HOME = FILES.removesuffix("/ext/tkt/plugin/" + NAME)


def skinned(title, body):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    html = "<div class='fossil-doc' data-title='%s'>\n%s</div>\n" % (esc(title), body)
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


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
    """The card urn-browser.js puts a #urn notebook in: the urn kinds and their ids as a tree."""
    return card(
        "URN browser",
        "",
        kind="tkt-card-frame tkt-ui-urn",
        attrs={"data-nick": ircd.nick(suffix=False)},
        spa={"footer": False},
        meta="<code>tkt.urn.browser</code>: the cursor's urn so far fills the message box; send it to resolve.",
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
    attrs = 'data-irc="%s" data-nick="%s"' % (esc(irc), esc(nick))
    return (
        '<div class="tkt-ui-actions" id="tkt-ui-svcs" %s></div><div class="tkt-ui-actions" id="tkt-ui-models" %s></div>'
        % (attrs, attrs)
        + '<div class="tkt-ui-actions" id="tkt-ui-tickets"></div><div class="tkt-ui-actions" id="tkt-ui-jobs"></div><div class="tkt-ui-actions" id="tkt-ui-wikis"></div>'
    )


@app.get("/")
def index(request):
    body = "<div class='submenu'><a class='label' href='%s/console'>Console</a></div>\n" % esc(FILES)
    body += '<script defer src="%s/showcase.js"></script>\n' % esc(FILES)
    body += '<p class="tkt-card-meta">The pieces ui.js and ui.css give every page. Each button calls <code>tkt.ui</code> on this page.</p>\n'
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
                '<div id="tkt-ui-pulse">%s</div>' % buttons(("thinking", "Toggle thinking"), ("pulse", "Toggle pulse")),
                "<code>tkt.ui.thinking()</code> swaps the site logo; <code>tkt.ui.pulse(id)</code> pulses these buttons",
            ),
        ),
    )
    body += card(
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
    body += card(
        "Icons",
        rows(
            (
                '<div class="tkt-ui-actions" id="tkt-ui-icons"></div>',
                "<code>tkt.ui.icon(name)</code>, <code>tkt.ui.iconButton()</code> and <code>tkt.ui.copyButton(text)</code>",
            ),
            (
                '<div class="tkt-ui-actions" id="tkt-ui-stars"></div>',
                "<code>tkt.ui.sprite(steps, size, secsPerStep)</code> cross-fades a cycle of icons; <code>tkt.ui.stack()</code> shuffles a stack's height",
            ),
        ),
    )
    body += card(
        "Chips",
        chips(),
        note="Mock data: <code>tkt.ui.svc(obj)</code>, <code>tkt.ui.model(obj)</code>, <code>tkt.ui.ticket(obj)</code>, <code>tkt.ui.job(obj)</code> and <code>tkt.ui.chip(kind, obj)</code>",
    )
    body += tabs()
    return skinned("UI Components", body)


@app.get("/console")
def console(request):
    """The console demos: the base console, the notebook and the minimal console, each live on this page."""
    body = '<script defer src="%s/showcase.js"></script>\n' % esc(FILES)
    body += base_console()
    body += base_notebook()
    body += base_console_min()
    return skinned("UI Console", body)


@app.get("/console/urn")
def console_urn(request):
    """The urn browser on its own page."""
    return skinned("URN Browser", base_urn())


@app.get("/spa")
def spa(request):
    """A demo of tkt.ui.spa: spa.js repaints the main display with a notebook, a console or a plain view."""
    nick = ircd.nick(suffix=False)
    body = '<script defer src="%s/spa.js"></script>\n<div data-nick="%s"></div>\n' % (esc(FILES), esc(nick))
    return skinned("UI SPA", body)


RELATED = re.compile(
    r"(\n\n## (Parent|Subtasks|Blocked by|Blocks|Referenced by)\n\n(- [0-9a-f]{10} \| [^\n]*(\n|$))+)+$"
)


@app.get("/ticket/<ticket>")
def ticket(request, ticket):
    """One ticket for the ticket preview, as tkt show prints it: its title, its line of fields, then the rest."""
    if not re.fullmatch("[0-9a-f]{4,40}", ticket):
        return {"error": "bad ticket id: %s" % ticket}, 400
    try:
        lines = tkt("show", ticket).split("\n")
    except RuntimeError as e:
        return {"error": str(e)}, 404
    title = lines.pop(0)[2:] if lines and lines[0].startswith("# ") else ""
    while lines and not lines[0].strip():
        lines.pop(0)
    meta = lines.pop(0) if lines and " | " in lines[0] else ""
    body = "\n".join(lines).strip()
    # the related-ticket lists tkt show appends belong to the ticket's details, not its description
    body = RELATED.sub("", body).strip()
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


@app.get("/rich")
def rich(request):
    """Answers only where this page runs, as on the omnibus; report.js leaves a report plain without it."""
    return {"rich": True}


def serve(app):
    """Run a Microdot app for the one request fossil handed tkt: mounted at this plugin's address, since Microdot matches whole paths."""
    env = os.environ
    root = Microdot()
    root.mount(app, url_prefix=env.get("SCRIPT_NAME") or "")
    # the page's bare address carries no path of its own, and fossil leaves out two things the adapter reads
    if not env.get("PATH_INFO"):
        env["PATH_INFO"] = "/"
    env.setdefault("REMOTE_ADDR", "127.0.0.1")
    env.setdefault("SERVER_PROTOCOL", "HTTP/1.1")
    CGIHandler().run(root)


serve(app)
