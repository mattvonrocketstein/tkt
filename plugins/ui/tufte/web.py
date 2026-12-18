"""The tufte concern's page, urn:tkt:plugin:ui/tufte: a demo of tkt.ui.tufte, the vendored tufte.css laid over any
element on demand, and of its lamp, the Tufte (2 column) mode."""

import os
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt import ui
from libtkt.views import serve

app = Microdot()
FILES = os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/ui/tufte"

TEXT = (
    "<h2>On the measure</h2>\n"
    "<p>A line of text reads best at a measure of some sixty characters, and a wide card holds two such lines side by side. "
    "Each section is set as a paper's page is, in two balanced columns under its heading, and falls back to one where the card is narrow.</p>\n"
    "<blockquote><p>A blockquote stays a blockquote, in its column.</p></blockquote>\n"
    "<p>Turning the mode on loads tufte.css and its fonts once, then sets the element in one frame, so it "
    "repaints without a jump. Turning it off takes the class away and leaves the loaded css in place.</p>\n"
    "<ul><li>The mode is local: it reaches the elements its lamp is over and nothing else.</li>"
    "<li>A lamp over a page or a card sets the lamps inside it.</li></ul>\n"
)


@app.get("/")
def index(request):
    body = '<script defer src="%s/demo.js"></script>\n' % esc(FILES)
    body += '<p class="tkt-card-meta">Each lamp sets the text of its own card. The page lamp in the location bar sets every card.</p>\n'
    for key, label, note in (
        ("lamp", "A lamp", "<code>tkt.ui.tufteLamp</code>: off from the start, over this card's text"),
        ("on", "Two columns on load", "<code>tkt.ui.tufte.two(nodes)</code>, as openspec does its comments"),
        ("section", "One section", "a lamp over the heading and what runs under it, the rest of the card left alone"),
    ):
        body += ui.card(
            label,
            '<div class="markdown tkt-tufte-demo" data-demo="%s">%s%s</div>'
            % (key, TEXT, TEXT.replace("On the measure", "Beyond it")),
            note=note,
        )
    html = "<div class='fossil-doc' data-title='UI Tufte'>\n%s</div>\n" % body
    return Response(html, 200, {"Content-Type": "text/html; charset=utf-8"})


serve(app)
