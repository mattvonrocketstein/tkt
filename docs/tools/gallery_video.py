#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.63.0"]
# ///
"""Record the gallery's videos, docs/img/video/*.mp4, in the dark theme.

Usage: docs/tools/gallery_video.py [--only=PREFIX] [--repo=URL] [OUT_DIR]. Seeds the same throwaway trackers as
gallery.py, serves them with the omnibus tkt on PATH and this checkout's plugins, and records one take per video at
1280x720. --only records just the names with that prefix. The openwiki take needs a generated wiki, the callgraph
take the whole repo, and the irc take the repo's agents, so they play on the repo's own running server at --repo, default http://localhost:3333, and only read
it. The kanban Groom Board video needs a classifier, so kanban_video.py makes it.
Needs a playwright chromium (uvx playwright install chromium), jq and ffmpeg. Nothing outside the temp dir and OUT_DIR
is written.
"""

import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import gallery
from kanban_video import cut

REPO = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--repo=")), "http://localhost:3333").rstrip("/")
ARGS = [a for a in gallery.ARGS if not a.startswith("--")]
OUT = Path(ARGS[0]) if ARGS else gallery.ROOT / "docs/img/video"
SIZE = {"width": 1280, "height": 720}
REPLY = "Stale pid fix is up: `kill -0` before trusting the pid file. **Review?**"
SYMBOL = "compose"
# the wiki pages the openwiki take reads, the second by its node in the graph
WIKI = ["Tickets", "Kanban, planner, and symbolist"]
# the callgraph take's first center, and the callees its trace walks through
CALLGRAPH = "/graph/symbolist/callgraph.json?path=plugins/planner/symbolist/xref.py&symbol=scope"
WALK = ["spans", "ctags"]
# where a graph's node is drawn in the window, by its title, the center last
NODE = """title => { const box = document.querySelector('.tkt-graph'), g = box.tktGraph, named = g.graph.nodes.filter(n => n.title === title);
const n = named.find(n => n.type !== 'center') || named[0], at = g.G.graph2ScreenCoords(n.x, n.y);
const r = document.querySelector('.tkt-graph-canvas canvas').getBoundingClientRect(); return [r.left + at.x, r.top + at.y]; }"""
# the mcp take's ticket
TICKET = "0311ffdfc3"
# the irc take's ticket, a question on its context for the default agent, then a request of the diagrammer
CHANNELED = "af85500b6d"
ASK = [
    "why does a file's neighborhood take 7s when a ticket's takes 1s?",
    "@diagrammer draw the calls from a src topo.json request down to the git subprocesses each node starts",
]
# the topology take's ticket, one with a parent, siblings and many related, and its hops, widened from the one it opens with
NEIGHBORLY = "fc7d8b0d6b"
TOPOLOGY = 2
# the file topology take's file, one with a folder, siblings and symbols
SOURCE = "plugins/planner/symbolist/xref.py"
# the mcp take's lines: a leaf of the tools branch clicked, then commands typed
MCP = [None, "help tkt/tkt/show", f'call tkt/tkt/show {{"id": "{TICKET}"}}']
# the instruct take's ticket, by its title in gallery.py's seed, and what it is told
PIRATED = "serve leaves a stale pid file after kill -9"
INSTRUCTION = "rephrase as if you were a pirate"
# the job-trace take's job, a heal of a ticket whose trace reaches the files it read, and the nodes it selects
JOB = "20261215-041420-28900"
STEPS = [
    "jobs: record the model used and token usage, show them in the job chip",
    "jobs/util.py",
    "agent.py",
    "ui-streams.js",
    "heal",
]
# the microscope take's ticket, the kinds its tabs walk, and the symbol whose call graph it ends on
SCOPED = "44a84feea6"
KINDS = ["change", "caller", "test"]
SCOPED_SYMBOL = "Bot"
# the chat-any take's resources, each a dashboard chip, its channel's prefix, and what is asked once it opens
RESOURCES = [
    (".tkt-ticket-chip", "%23t-", "what is left to do here?"),
    (".tkt-wiki-chip", "%23w-", "summarize this page in two sentences"),
    (".tkt-src-chip", "%23s-", "what does this file do?"),
]
IDLE ="!document.querySelector('.tkt-callgraph-panel.tkt-busy') && !!document.querySelector('.tkt-graph-ready')"
# a recording shows no mouse, so the page draws a dot where it is
SETUP = """try { localStorage.setItem('tkt-theme', 'dark'); localStorage.setItem('tkt-reload', 'off'); } catch (e) {}addEventListener('DOMContentLoaded', () => {
  const dot = document.createElement('div');
  dot.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;left:-40px;top:-40px;width:18px;height:18px;'
    + 'margin:-9px 0 0 -9px;border-radius:50%;background:rgba(235,203,139,.5);border:2px solid rgba(235,203,139,.95);'
    + 'transition:transform .12s';
  document.documentElement.append(dot);
  addEventListener('mousemove', e => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; }, true);
  addEventListener('mouseover', e => { if (e.target.tagName === 'IFRAME') dot.style.left = '-40px'; }, true);
  addEventListener('mouseout', e => { if (!e.relatedTarget) dot.style.left = '-40px'; }, true);
  addEventListener('mousedown', () => { dot.style.transform = 'scale(.55)'; }, true);
  addEventListener('mouseup', () => { dot.style.transform = ''; }, true);
});
"""
SEND = """async msgs => { for (const m of msgs) { const f = new FormData(); f.append('msg', m);
await fetch('chat-send', {method: 'POST', body: f}); await new Promise(r => setTimeout(r, 150)); } }"""


def press(page, target, pause=350, twice=False):
    """The mouse moved to the target, an element's middle or a point, at a watchable pace, then a click or two there."""
    if isinstance(target, (list, tuple)):
        x, y = target
    else:
        target.scroll_into_view_if_needed()
        box = target.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y, steps=30)
    page.wait_for_timeout(pause)
    for _ in range(2 if twice else 1):
        page.mouse.down()
        page.wait_for_timeout(90)
        page.mouse.up()
        page.wait_for_timeout(90)


def openwiki(page, clock):
    """The openwiki visualizer: a page picked from the list and read, then another picked by its node in the graph."""
    page.wait_for_selector(".tkt-graph.tkt-graph-ready", timeout=30000)
    shown = clock()
    page.wait_for_timeout(2500)
    press(page, page.locator(f'.tkt-graph-pages a.tkt-graph-page[title^="Select {WIKI[0]} in"]').first)
    page.wait_for_timeout(3000)
    reader = page.locator(".tkt-graph-reader")
    reader.hover()
    page.mouse.wheel(0, 400)
    page.wait_for_timeout(1800)
    press(page, page.evaluate(NODE, WIKI[1]))
    page.wait_for_timeout(3000)
    reader.hover()
    page.mouse.wheel(0, 400)
    page.wait_for_timeout(2200)
    return shown


def callgraph(page, clock):
    """The callgraph, toured: filters and the resolve mode thin it, the layout puts the code beside it, a callee is
    read from the reader's list, two double clicks walk a trace, hops and sides redraw it, and the trace steps back."""
    panel, reader = page.locator(".tkt-callgraph-panel"), page.locator(".tkt-graph-reader")

    def settled(pause=2500):
        page.wait_for_timeout(300)
        page.wait_for_function(IDLE, timeout=60000)
        page.wait_for_timeout(pause)

    def mode(arg, value):
        pick = panel.locator(f"select[data-arg='{arg}']")
        press(page, pick)
        pick.select_option(value)
        settled()

    settled()
    shown = clock() - 2.5
    press(page, panel.locator(".tkt-callgraph-filtermenu summary"))
    page.wait_for_timeout(900)
    press(page, panel.locator("label[data-filter='merge']"))
    settled(1500)
    page.keyboard.press("Escape")
    mode("resolve", "syntax")
    press(page, page.locator(".tkt-callgraph-lamp[data-layout='vertical']"))
    settled()
    press(page, reader.locator(".tkt-graph-group[data-type='calls:out'] .tkt-graph-more"))
    page.wait_for_timeout(1500)
    press(
        page,
        reader.locator(
            f".tkt-graph-group[data-type='calls:out'] a.tkt-graph-chip .tkt-callgraph-name:text-is('{WALK[0]}')"
        ).first,
    )
    page.wait_for_timeout(2000)
    reader.locator(".tkt-graph-body").hover()
    page.mouse.wheel(0, 260)
    page.wait_for_timeout(2000)
    for step, name in enumerate(WALK):
        press(page, page.evaluate(NODE, name), twice=True)
        page.wait_for_function(
            f"document.querySelectorAll('.tkt-callgraph-crumb').length === {step + 2}", timeout=60000
        )
        settled()
    mode("hops", "2")
    press(page, page.locator(".tkt-callgraph-center-side[data-side='up'] input.tkt-callgraph-side"))
    settled()
    press(page, page.locator(".tkt-callgraph-crumb").first)
    settled()
    press(page, page.locator(".tkt-callgraph-step[data-step='1']"))
    settled(3000)
    # back to rows, where the reader under the graph is sized by its grip
    press(page, page.locator(".tkt-callgraph-lamp[data-layout='horizontal']"))
    settled(1500)
    split = page.locator(".tkt-graph-split >> visible=true").last
    at = split.bounding_box()
    drag(page, split, (at["x"] + at["width"] / 2, at["y"] - 170))
    page.wait_for_timeout(1500)
    callers = reader.locator(".tkt-graph-group:has(> .tkt-graph-group-head:has-text('Callers'))").first
    press(page, callers.locator(".tkt-graph-more"))
    page.wait_for_timeout(1500)
    press(page, callers.locator("a.tkt-graph-chip").first)
    page.wait_for_timeout(2500)
    at = split.bounding_box()
    drag(page, split, (at["x"] + at["width"] / 2, at["y"] + 120))
    page.wait_for_timeout(2000)
    return shown


def job_trace(page, clock):
    """A job's page: its log with the trace docked beside it, and each node picked lights its line in the log."""
    console = page.frame_locator("iframe.tkt-log-frame")
    trace = console.frame_locator("iframe.tkt-side-trace")
    trace.locator(".tkt-graph-ready").wait_for(timeout=60000)
    count = "box => box.closest('.tkt-graph').tktGraph.graph.nodes.length"
    seen = None
    while seen != (seen := trace.locator(".tkt-graph-canvas").evaluate(count)):
        page.wait_for_timeout(2500)
    shown = clock() - 2.5
    where = (
        "(box, title) => { const g = box.closest('.tkt-graph').tktGraph, n = g.graph.nodes.find(n => n.title === title);"
        " const at = g.G.graph2ScreenCoords(n.x, n.y), r = box.querySelector('canvas').getBoundingClientRect();"
        " return [Math.round(r.left + at.x), Math.round(r.top + at.y)]; }"
    )
    canvas = trace.locator(".tkt-graph-canvas")
    for title in STEPS:
        # the graph eases after each pick, so its node is read until it holds still, and picked as a click on it would
        seen = []
        while len(seen) < 3 or len(set(seen[-3:])) > 1:
            seen.append(tuple(canvas.evaluate(where, title)))
            page.wait_for_timeout(400)
        inner = console.locator("iframe.tkt-side-trace").bounding_box()
        page.mouse.move(inner["x"] + seen[-1][0], inner["y"] + seen[-1][1], steps=30)
        page.wait_for_timeout(350)
        canvas.evaluate(
            "(box, title) => { const g = box.closest('.tkt-graph').tktGraph; g.click(g.graph.nodes.find(n => n.title === title)); }",
            title,
        )
        page.wait_for_timeout(2600)
    tour_trace(page, console, trace)
    return shown


def tour_trace(page, console, trace):
    """The docked trace handled: the reader folded by a click on the ground, a file read from the drawer, the trace
    widened by its grip, and the log scrolled."""
    ground = trace.locator(".tkt-graph-canvas").bounding_box()
    press(page, (ground["x"] + 14, ground["y"] + ground["height"] - 14))
    page.wait_for_timeout(1800)
    trace.locator(".tkt-graph-pages").hover()
    page.wait_for_timeout(900)
    press(page, trace.locator(".tkt-graph-group[data-type='file'] .tkt-topo-toggle").first)
    page.wait_for_timeout(1200)
    # pressed on its name, since the mark beside it opens the file's own page
    read = trace.locator(".tkt-graph-pages a.tkt-graph-page >> visible=true", has_text="aql.py").first.bounding_box()
    press(page, (read["x"] + 30, read["y"] + read["height"] / 2))
    page.wait_for_timeout(2400)
    page.evaluate("scrollTo({top: 0, behavior: 'smooth'})")
    page.wait_for_timeout(800)
    side = console.locator("iframe.tkt-side-trace").bounding_box()
    drag(page, console.locator("#tkt-lhs-grip"), (side["x"] + side["width"] + 140, side["y"] + side["height"] / 2))
    page.wait_for_timeout(2000)
    console.locator("#buffer").hover()
    page.mouse.wheel(0, 500)
    page.wait_for_timeout(1500)
    page.mouse.wheel(0, -250)
    page.wait_for_timeout(2000)


def scrub(text):
    """The text with the user's home folder and login put as a stand-in's."""
    home = os.environ["HOME"]
    text = text.replace(home, "/home/dev").replace(home.replace("/", "-"), "-home-dev")
    return re.sub(rf"\b{re.escape(os.environ['USER'])}\b", "dev", text)


def scrubbed(route):
    """A repo page's response sent on scrubbed, so a log read from the real tracker names no one."""
    response = route.fetch()
    kind = response.headers.get("content-type", "")
    if not re.search(r"text|json|javascript", kind):
        return route.fulfill(response=response)
    heads = {k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-encoding")}
    route.fulfill(status=response.status, headers=heads, body=scrub(response.text()))


def scrubbed_socket(ws):
    """The hub's socket passed through, its messages to the page scrubbed."""
    server = ws.connect_to_server()
    ws.on_message(lambda m: server.send(m))
    server.on_message(lambda m: ws.send(scrub(m) if isinstance(m, str) else m))


def irc(page, clock):
    """A ticket's channel: joined from the ticket, a question on its context answered by the default agent, and a
    diagram asked of the diagrammer; the waits on the agents play sped up."""
    page.wait_for_selector(".tkt-urn-action-chat", timeout=30000)
    shown = clock()
    page.wait_for_timeout(1500)
    press(page, page.locator(".tkt-urn-action-chat").first)
    frame = page.frame_locator(f"iframe.tkt-frame[src*='channels=%23t-{CHANNELED}']")
    composer = frame.locator("#composer input, #composer textarea").first
    composer.wait_for(timeout=30000)
    page.wait_for_timeout(2500)
    parts, mark = [], shown - 0.3
    for line in ASK:
        count = frame.locator("#buffer .logline.tkt-turn[data-tkt-md='rendered']").count()
        for shut in [b for b in page.get_by_role("button", name="Dismiss").all() if b.is_visible()]:
            press(page, shut)
            page.wait_for_timeout(600)
        press(page, composer)
        composer.focus()
        page.keyboard.type(line, delay=38)
        page.wait_for_timeout(400)
        page.keyboard.press("Enter")
        page.wait_for_timeout(1500)
        asked = clock()
        frame.locator("#buffer .logline.tkt-turn[data-tkt-md='rendered']").nth(count).wait_for(timeout=300000)
        page.wait_for_timeout(1200)
        answered = clock()
        parts += [(mark, asked, 1), (asked, answered, 8)]
        for shut in [b for b in page.get_by_role("button", name="Dismiss").all() if b.is_visible()]:
            press(page, shut)
            page.wait_for_timeout(600)
        frame.locator("#buffer .logline.tkt-turn .tkt-turn-md").last.evaluate(
            "e => e.scrollIntoView({block: 'center', behavior: 'smooth'})"
        )
        page.wait_for_timeout(6000)
        mark = answered
    return parts + [(mark, None, 1)]


def microscope_tour(page, clock):
    """A ticket under the microscope: the submenu's Microscope brings its card up, the kind tabs filter its points, the
    json is shown and hidden, and a point's symbol opens its call graph."""
    go = page.locator(".tkt-submenu-job.tkt-job-ticket-microscope").first
    go.wait_for(timeout=30000)
    card = page.locator("#microscope")
    card.locator(".tkt-microscope-point-chip").first.wait_for(timeout=30000)
    page.wait_for_timeout(800)
    shown = clock()
    page.wait_for_timeout(1800)
    press(page, go)
    page.wait_for_timeout(2200)
    for kind in KINDS:
        press(page, card.locator(f"[data-tab='microscope-{kind}']").first)
        page.wait_for_timeout(2200)
    press(page, card.locator("[data-tab='microscope-all']").first)
    page.wait_for_timeout(1500)
    toggle = card.locator(".tkt-microscope-toggle").first
    press(page, toggle)
    page.wait_for_timeout(2500)
    press(page, toggle)
    page.wait_for_timeout(1500)
    press(page, card.locator(".tkt-microscope-point-site", has_text=re.compile(f"^{SCOPED_SYMBOL}$")).first)
    page.wait_for_function(IDLE, timeout=60000)
    page.wait_for_timeout(3500)
    return shown


def chat_any(page, clock):
    """Chat with any resource: a ticket, a wiki page and a file dragged from the dashboard onto the main menu's session
    zone, each opening its channel beside the dashboard, where a question is answered; the waits play sped up."""
    zone = page.locator("header .mainmenu li.tkt-sessionli")
    zone.wait_for(timeout=30000)
    page.add_style_tag(content=".tkt-log-toast { display: none !important; }")
    # the take starts once every pane is drawn, so its first frame is the whole dashboard
    for chip in (".tkt-ticket-chip", ".tkt-wiki-chip", ".tkt-src-chip", ".tkt-job-chip"):
        page.wait_for_selector(chip, timeout=30000)
    try:
        page.wait_for_load_state("networkidle", timeout=10000)
    except Exception:
        pass
    page.wait_for_timeout(1000)
    shown = clock()
    page.wait_for_timeout(2000)
    parts, mark = [], shown - 0.3
    for chip, channel, question in RESOURCES:
        for shut in [b for b in page.get_by_role("button", name="Dismiss").all() if b.is_visible()]:
            press(page, shut)
            page.wait_for_timeout(400)
        at = zone.bounding_box()
        grip = page.locator(chip).first
        grip.scroll_into_view_if_needed()
        drag(page, grip, (at["x"] + at["width"] / 2, at["y"] + at["height"] / 2))
        frame = page.frame_locator(f"iframe.tkt-frame[src*='channels={channel}']")
        composer = frame.locator("#composer input, #composer textarea").first
        composer.wait_for(timeout=90000)
        page.wait_for_timeout(2500)
        count = frame.locator("#buffer .logline.tkt-turn[data-tkt-md='rendered']").count()
        press(page, composer)
        composer.focus()
        page.keyboard.type(question, delay=38)
        page.wait_for_timeout(400)
        page.keyboard.press("Enter")
        page.wait_for_timeout(1500)
        asked = clock()
        frame.locator("#buffer .logline.tkt-turn[data-tkt-md='rendered']").nth(count).wait_for(timeout=300000)
        page.wait_for_timeout(1200)
        answered = clock()
        parts += [(mark, asked, 1), (asked, answered, 8)]
        frame.locator("#buffer .logline.tkt-turn .tkt-turn-md").last.evaluate(
            "e => e.scrollIntoView({block: 'center', behavior: 'smooth'})"
        )
        page.wait_for_timeout(5000)
        mark = answered
    return parts + [(mark, None, 1)]


def topology(page, clock):
    """A ticket's topology: its neighbors opened as a window of groups beside their graph, both grown by their grips,
    the walk widened a hop, then the graph zoomed and two of its nodes read; the reader's loads play sped up."""
    chip = page.locator("button.tkt-topology-open:not(.tkt-topology-depth)").first
    chip.wait_for(timeout=30000)
    shown = clock() - 0.3
    page.wait_for_timeout(1800)
    press(page, chip)
    page.wait_for_selector(".tkt-topo-window.tkt-graph-ready", timeout=30000)
    page.wait_for_timeout(2500)
    drag(page, page.locator(".tkt-toolbox-grip.is-nw").first, (60, 96))
    page.wait_for_timeout(1500)
    drag(page, page.locator(".tkt-graph-minimap .tkt-toolbox-grip.is-nw"), (560, 250))
    page.wait_for_timeout(2500)
    hops = page.locator(".tkt-topo-modes label[data-mode='hops'] select")
    press(page, hops)
    hops.select_option(str(TOPOLOGY))
    page.wait_for_timeout(1000)
    page.wait_for_selector(".tkt-topo-window.tkt-graph-ready", timeout=60000)
    page.wait_for_timeout(3500)
    canvas = page.locator(".tkt-graph-canvas canvas")
    canvas.hover()
    page.mouse.wheel(0, -100)
    page.wait_for_timeout(2000)
    parts, mark = [], shown
    for kind in ("parent", "sibling"):
        title = page.evaluate(
            f"() => document.querySelector('.tkt-graph').tktGraph.graph.nodes.find(n => n.type === '{kind}').title"
        )
        before = page.locator(".tkt-graph-reader").inner_text()
        press(page, page.evaluate(NODE, title))
        page.wait_for_timeout(600)
        asked = clock()
        page.wait_for_function(
            "b => { const r = document.querySelector('.tkt-graph-reader'); return r && r.innerText !== b && r.innerText.length > 300 && !/Loading/.test(r.innerText); }",
            arg=before,
            timeout=60000,
        )
        loaded = clock()
        parts += [(mark, asked, 1), (asked, loaded, 6)]
        mark = loaded
        page.wait_for_timeout(3500)
    return parts + [(mark, None, 1)]


def file_topology(page, clock):
    """A file's topology: its folder, siblings and symbols opened as a window of groups beside their graph, both
    grown by their grips until the graph fills the window, then the layouts tried, a node of each kind picked, and
    the graph zoomed and panned."""
    chip = page.locator("button.tkt-topology-open[title*='neighbors']:not(.tkt-topology-depth)").first
    chip.wait_for(timeout=30000)
    shown = clock() - 0.3
    page.wait_for_timeout(1800)
    # a press that lands before the page has bound the chip opens nothing, so it is made again
    for attempt in range(3):
        press(page, chip)
        try:
            page.wait_for_selector(".tkt-topo-window.tkt-graph-ready", timeout=12000)
            break
        except Exception:
            if attempt == 2:
                raise
    page.wait_for_timeout(2500)
    drag(page, page.locator(".tkt-toolbox-grip.is-nw").first, (60, 96))
    page.wait_for_timeout(1500)
    drag(page, page.locator(".tkt-graph-minimap .tkt-toolbox-grip.is-nw"), (70, 132))
    page.wait_for_timeout(3000)
    for layout in ("lr", "radialout", "auto"):
        press(page, page.locator(f".tkt-graph-minimap .tkt-mode-lamp[data-layout='{layout}']"))
        page.wait_for_timeout(3500)
    for kind in ("parent", "sibling", "symbol"):
        title = page.evaluate(
            f"() => document.querySelector('.tkt-graph').tktGraph.graph.nodes.find(n => n.type === '{kind}').title"
        )
        at = page.evaluate(NODE, title)
        page.mouse.move(*at, steps=25)
        page.wait_for_timeout(1200)
        page.mouse.click(*at)
        page.wait_for_timeout(2200)
    box = page.locator(".tkt-graph-canvas canvas").bounding_box()
    middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.move(*middle, steps=20)
    page.mouse.wheel(0, -300)
    page.wait_for_timeout(1800)
    page.mouse.down()
    page.mouse.move(middle[0] - 260, middle[1] - 90, steps=40)
    page.mouse.up()
    page.wait_for_timeout(2500)
    return shown


def drag(page, grip, to):
    """A grip dragged to a point at a watchable pace."""
    box = grip.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=20)
    page.wait_for_timeout(300)
    page.mouse.down()
    page.mouse.move(*to, steps=35)
    page.wait_for_timeout(200)
    page.mouse.up()


def mcp(page, clock):
    """The MCP browser: the gateway's tools as a channel list, one picked for its help, then a tool called on a ticket."""
    frame = page.frame_locator(".tkt-mcp-browser iframe.tkt-frame")
    leaves = frame.locator("li.type-channel > a.tkt-irc-chan-chip")
    leaves.nth(7).wait_for(timeout=30000)
    shown = clock()
    page.wait_for_timeout(1500)
    for line in MCP:
        said = frame.locator("#buffer .logline").count()
        if line is None:
            press(page, leaves.nth(7))
        else:
            box = frame.locator("#composer input, #composer textarea").first
            press(page, box)
            box.focus()
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.type(line, delay=38)
            page.wait_for_timeout(400)
            page.keyboard.press("Enter")
        page.wait_for_function(
            "n => [...document.querySelectorAll('.tkt-mcp-browser iframe')].some(f => f.contentDocument.querySelectorAll('#buffer .logline').length > n + 1)",
            arg=said,
            timeout=60000,
        )
        page.wait_for_timeout(3500)
    return shown


def symbolist(page, clock):
    """The code browser: a definition's usages listed, one of them visited, and its call followed back."""
    page.wait_for_selector("pre.tkt-src-text .tkt-sym", timeout=30000)
    shown = clock()
    page.wait_for_timeout(1000)
    line = page.evaluate(
        "name => document.querySelector('pre.tkt-src-text > code').textContent.split('\\n').findIndex(l => l.startsWith('def ' + name + '(')) + 1",
        SYMBOL,
    )
    page.evaluate(
        f"history.replaceState(null, '', location.pathname + '#L{line}'); dispatchEvent(new HashChangeEvent('hashchange'))"
    )
    page.wait_for_timeout(1500)
    press(page, named(page, line))
    page.wait_for_selector(".tkt-sym-pick.tkt-float-show", timeout=20000)
    page.wait_for_timeout(1800)
    press(page, page.locator(".tkt-sym-pick li a.tkt-symbol-at").last)
    page.wait_for_function(f"location.hash !== '#L{line}'")
    page.wait_for_timeout(1800)
    press(page, named(page, int(page.evaluate("location.hash").lstrip("#L"))))
    page.wait_for_function(f"location.hash === '#L{line}'", timeout=20000)
    page.wait_for_timeout(2200)
    return shown


def named(page, line):
    """The symbol's name where it stands on a line of the code browser."""
    return page.locator(f".tkt-sym[data-line='{line}']", has_text=re.compile(f"^{SYMBOL}$")).first


def chat(page, clock):
    """Chat: a reply typed and sent, then a diagram and a checklist from the conversation landing as they are sent."""
    page.wait_for_selector(".message-widget")
    shown = clock()
    page.wait_for_timeout(1200)
    press(page, page.locator("#chat-input-field-single"))
    page.keyboard.type(REPLY, delay=38)
    page.wait_for_timeout(500)
    count = page.locator(".message-widget").count()
    page.keyboard.press("Enter")
    page.wait_for_function("n => document.querySelectorAll('.message-widget').length > n", arg=count)
    page.wait_for_timeout(1800)
    page.evaluate(SEND, gallery.CHAT[3:4])
    page.wait_for_selector(".message-widget svg[id^=mermaid]", timeout=20000)
    page.wait_for_timeout(2500)
    page.evaluate(SEND, gallery.CHAT[4:5])
    page.wait_for_timeout(3000)
    return shown


def instruct(page, clock):
    """An instruction on a ticket: r t lands at a ticket, i opens the instruct bar, and the ticket's body pulses while
    the instruct agent rewrites it, then is drawn again in place; the wait on the agent plays sped up. The pick is
    steered to the ticket the take is written for, since a random one may have no body worth rewriting."""

    def steered(route):
        found = route.fetch(url=route.request.url.replace("limit=1", "limit=500")).json()
        found["items"] = [t for t in found["items"] if t["title"] == PIRATED]
        route.fulfill(json=found)

    page.context.route(re.compile(r".*/plugin/ticket/?\?.*sort=(\?|%3F).*"), steered)
    page.wait_for_selector("table.report", timeout=30000)
    shown = clock()
    page.wait_for_timeout(1500)
    page.keyboard.press("r")
    page.wait_for_timeout(500)
    page.keyboard.press("t")
    body = page.locator(".tkt-card-rsrc .tkt-card-body > .markdown").first
    body.wait_for(timeout=30000)
    before = body.inner_text()
    page.wait_for_timeout(2500)
    page.keyboard.press("i")
    page.wait_for_selector("#page-title .tkt-locbar-composer[data-proto=instruct]", timeout=10000)
    page.wait_for_timeout(700)
    page.keyboard.type(INSTRUCTION, delay=55)
    page.wait_for_timeout(600)
    page.keyboard.press("Enter")
    page.wait_for_selector(".tkt-card-rsrc.tkt-agent-aim", timeout=60000)
    asked = clock()
    page.wait_for_function(
        "b => { const m = document.querySelector('.tkt-card-rsrc .tkt-card-body > .markdown'); return !document.querySelector('.tkt-agent-aim') && m.innerText !== b; }",
        arg=before,
        timeout=600000,
    )
    written = clock()
    page.wait_for_timeout(5000)
    # the pulse is seen at its own pace as the wait starts and as it ends
    return [(shown - 0.3, asked + 3, 1), (asked + 3, written - 1.5, 8), (written - 1.5, None, 1)]


# name, the tracker it plays on, the page, and the take
TAKES = [
    ("symbolist-jump-dark", "code", "/gitfs/xref.py", symbolist),
    ("chat-live-dark", "tkt", "/chat", chat),
    ("openwiki-read-dark", "repo", "/openwiki", openwiki),
    ("callgraph-trace-dark", "repo", CALLGRAPH, callgraph),
    ("irc-ticket-dark", "repo", f"/t/{CHANNELED}", irc),
    ("chat-with-any-resource-dark", "repo", "/dboard/default", chat_any),
    ("microscope-tour-dark", "repo", f"/t/{SCOPED}", microscope_tour),
    ("job-trace-dark", "repo", f"/jobs/job/{JOB}", job_trace),
    ("topology-ticket-dark", "repo", f"/t/{NEIGHBORLY}", topology),
    ("topology-file-dark", "repo", f"/gitfs/{SOURCE}", file_topology),
    ("mcp-browse-dark", "repo", "/ext/tkt/plugin/mcp/tools", mcp),
    ("instruct-ticket-dark", "agents", "/report/all-tickets", instruct),
]


def record(browser, name, url, take, tmp):
    """One take recorded from the url and cut to start as its page is shown; a failed take leaves a screenshot."""
    warm(browser, url)
    ctx = browser.new_context(
        viewport=SIZE, color_scheme="dark", bypass_csp=True, record_video_dir=str(tmp), record_video_size=SIZE
    )
    ctx.add_init_script(SETUP)
    ctx.route(re.compile(r".*/gamja/index\.html\?.*"), anonymous)
    if take is job_trace:
        ctx.route_web_socket(re.compile(r".*/_/mux$"), scrubbed_socket)
        ctx.route(re.compile(rf".*/job/{JOB}(/trace|/topo\.json)?([?#].*)?$"), scrubbed)
    page = ctx.new_page()
    start = time.monotonic()
    # with the hub on a page load sometimes fails, so it is tried again; the cut drops the wait
    for attempt in range(3):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            break
        except Exception:
            if attempt == 2:
                raise
            gallery.log(f"{name}: {url} did not load, try {attempt + 2} of 3")
    try:
        shown = take(page, lambda: time.monotonic() - start)
    except Exception:
        page.screenshot(path=OUT / f"{name}-failed.png")
        raise
    video = page.video.path()
    ctx.close()
    cut(video, OUT / f"{name}.mp4", shown if isinstance(shown, list) else [(max(0, shown - 0.3), None, 1)])
    gallery.log(f"recorded {name}.mp4 from {url}")


def anonymous(route):
    """A chat client's page sent on to the same address with a stand-in nick, so no take shows the user's own."""
    parts = urlsplit(route.request.url)
    query = parse_qsl(parts.query, keep_blank_values=True)
    if not any(k == "nick" and not v.startswith("dev-") for k, v in query):
        return route.continue_()
    query = [(k, f"dev-{secrets.token_hex(2)}" if k == "nick" else v) for k, v in query]
    route.fulfill(status=302, headers={"Location": urlunsplit(parts._replace(query=urlencode(query)))})


def warm(browser, url):
    """The page loaded once off camera, so a tracker just started has its services up before the take."""
    page = browser.new_page()
    for state in ("load", "networkidle"):
        try:
            page.goto(url, wait_until=state, timeout=15000)
        except Exception:
            pass
    page.close()


def chat_seed(browser, base):
    """The start of the gallery's conversation, sent through the chat page since only the server writes messages."""
    page = browser.new_page()
    page.goto(base + "/chat", wait_until="load")
    page.evaluate(SEND, gallery.CHAT[:3])
    page.close()


def main():
    from playwright.sync_api import sync_playwright

    if not (gallery.OMNI and shutil.which("ffmpeg")):
        raise SystemExit("gallery_video: needs the omnibus tkt and ffmpeg on PATH")
    takes = [t for t in TAKES if t[0].startswith(gallery.ONLY)]
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="tkt-") as tmp:
        envs, bases, ids = {}, {"repo": REPO}, {}
        try:
            with sync_playwright() as pw:
                # a scrubbed page is fulfilled, not fetched, and chromium would then refuse it the hub's local socket
                browser = pw.chromium.launch(args=["--disable-features=LocalNetworkAccessChecks"])
                for name, tracker, path, take in takes:
                    if tracker not in bases:
                        dir = Path(tmp) / tracker
                        dir.mkdir()
                        gallery.log(f"seeding the {tracker} tracker in {dir}")
                        if tracker == "code":
                            envs[tracker] = gallery.seed_code(dir)
                        else:
                            envs[tracker], ids, _ = gallery.seed(dir)
                        # an agent's command line finds its login by the real user, not the seed's stand-in
                        if tracker == "agents":
                            envs[tracker]["USER"] = os.environ["USER"]
                        bases[tracker] = gallery.serve(envs[tracker], gallery.OMNI)
                        if tracker == "tkt":
                            chat_seed(browser, bases[tracker])
                    record(browser, name, bases[tracker] + path.format(**ids), take, tmp)
                browser.close()
        finally:
            gallery.log("stopping the throwaway servers")
            for env in envs.values():
                subprocess.run([*gallery.OMNI, "stop"], env=env, capture_output=True)
            gallery.take_down(tmp)
    gallery.log(f"done, {len(takes)} videos in {OUT}")


if __name__ == "__main__":
    main()
