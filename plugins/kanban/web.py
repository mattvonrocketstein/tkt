"""kanban's pages: the board index, and one page per board, as a Microdot app run once for each request. A lane's cards are the tickets its query finds."""

import json
import os
import re
from html import escape as esc
from wsgiref.handlers import CGIHandler

# Microdot comes with the python the tkt binary carries; a host's own python3 has it only if someone installed it there
from microdot.wsgi import Microdot, Response, redirect

from libtkt import config, ui
from libtkt.kanban import NAME, Board, boards, card_fields, card_tags, card_title, lane_rows

HERE = os.path.dirname(os.path.abspath(__file__))

app = Microdot()
# where tkt serves this plugin's files, and where it serves the app's own paths
FILES = BASE = os.environ.get("SCRIPT_NAME") or ""
HOME = FILES.removesuffix("/ext/tkt/plugin/" + NAME)

# the same icon set and version tkt draws action buttons from
TABLER_ICONS = "https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline"


def lane_set(lane):
    """The fields a card dropped in a lane takes: what the lane says, else the first of its statuses; nothing means it refuses drops."""
    fields = lane.get("set")
    if isinstance(fields, dict):
        return {str(k): str(v) for k, v in fields.items() if re.fullmatch("[a-z_]+", str(k)) and str(v)}
    if lane.get("status"):
        return {"status": str(lane["status"][0])}
    return {}


TAG = "[A-Za-z0-9_.-]+"


def lane_tags(lane):
    """The tags a card dropped in a lane gains and loses, for a board whose lanes are tags; the tags it gains come first."""
    change = lane.get("tags")
    if not isinstance(change, dict):
        return [], []
    add = [str(t) for t in change.get("add") or [] if re.fullmatch(TAG, str(t))]
    remove = [str(t) for t in change.get("remove") or [] if re.fullmatch(TAG, str(t)) and str(t) not in add]
    return add, remove


def lane_move(lane):
    """What a card dropped in a lane changes, as json for the board's script, which writes it through the jsonrpc plugin."""
    add, remove = lane_tags(lane)
    return json.dumps({"set": lane_set(lane), "add": add, "remove": remove})


def board_actions(board, tickets):
    """This plugin's plugin-scoped actions as buttons, each posting the board as its context to the actions plugin. A
    batch action names the lane whose tickets it takes, and shows only on a board with that lane; its moves map a
    verdict to the lane the board moves those cards to."""
    found = config("plugins.%s.actions" % NAME) or []
    found = [a for a in found if not (isinstance(a, dict) and a.get("each") and a.get("lane") not in tickets)]
    run = HOME + "/ext/tkt/plugin/actions/run/"

    def icon(a):
        name = str(a.get("icon") or "")
        return (
            '<img class="tkt-action-icon" src="%s/%s.svg" alt="" width="16" height="16">' % (TABLER_ICONS, esc(name))
            if re.fullmatch("[a-z0-9-]+", name)
            else ""
        )

    def opening(a):
        if "command" not in a and isinstance(a.get("script"), str):
            return '<form class="tkt-action-script" data-script="%s">' % esc(a["script"])
        if a.get("each"):
            moves = a.get("moves") if isinstance(a.get("moves"), dict) else {}
            return (
                '<form method="post" action="%s%s" class="tkt-action-batch" data-action="%s" data-moves="%s">'
                '<input type="hidden" name="ctx_tickets" value="%s">'
                % (esc(run), esc(a["name"]), esc(a["name"]), esc(json.dumps(moves)), esc(" ".join(tickets[a["lane"]])))
            )
        return '<form method="post" action="%s%s">' % (esc(run), esc(a["name"]))

    forms = "".join(
        '%s<input type="hidden" name="ctx_board" value="%s"><button title="%s">%s%s</button></form>'
        % (
            opening(a),
            esc(board),
            esc(str(a.get("label") or a["name"])),
            icon(a),
            esc(str(a.get("label") or a["name"])),
        )
        for a in found
        if isinstance(a, dict)
        and a.get("scope") == "plugin"
        and a.get("enabled", True)
        and re.fullmatch("[a-z0-9-]+", str(a.get("name") or ""))
    )
    return '<div class="submenu">%s</div>\n' % forms if forms else ""


def card(kind, label, body, spa=None):
    """A card as tkt's own pages draw one, with its fold and copy controls; spa makes it the page's whole view."""
    return ui.card(label, body, kind=kind, controls=True, spa=spa)


def skinned(title, body, status=200):
    """A page fossil wraps in the site's skin, which it does for html that opens with this div."""
    return Response(
        "<div class='fossil-doc' data-title='%s'>\n%s</div>\n" % (esc(title), body),
        status,
        {"Content-Type": "text/html; charset=utf-8"},
    )


def fail(status, message):
    return skinned(str(status), "<p>%s</p>\n" % esc(message), status)


@app.get("/")
def route_home(request):
    """The default board: the board named default, else the first; the board index when there are none."""
    found = boards()
    if not found:
        return route_boards(request)
    return redirect("%s/%s" % (BASE, "default" if "default" in found else next(iter(found))))


@app.get("/boards")
def route_boards(request):
    """Every board as a link."""
    found = boards()
    if not found:
        body = "<p>No boards. Add one under <code>plugins.%s.boards</code> in tkt.json.</p>\n" % esc(NAME)
    else:
        rows = "".join(
            '<li><a href="%s/%s">%s</a> <span class="tkt-card-meta">%s lanes</span></li>\n'
            % (esc(BASE), esc(name), esc(str(board.get("label") or name)), len(board.get("lanes") or []))
            for name, board in found.items()
        )
        body = '<ul class="tkt-kanban-boards">\n%s</ul>\n' % rows
    return skinned("Kanban", card("tkt-card-report", "Kanban", body))


@app.get("/<path:name>")
def route_board(request, name):
    """One board: its lanes from the config, each holding the tickets its query finds."""
    found = boards()
    board = found.get(name) if re.fullmatch("[a-z0-9-]+", name) else None
    if not board:
        return fail(404, "no board %s" % name)
    # every board as a tab; ui hides the ones that overflow behind a More link to the board index
    label = '<span class="tkt-tabs" data-more="%s/boards">%s</span>' % (
        esc(BASE),
        "".join(
            '<a href="%s/%s" class="tkt-tab%s"%s>%s</a>'
            % (
                esc(BASE),
                esc(other),
                " tkt-tab-active" if other == name else "",
                ' aria-current="page"' if other == name else "",
                esc(str(p.get("label") or other)),
            )
            for other, p in found.items()
        ),
    )
    lanes, tickets = "", {}
    found_rows = [(lane,) + lane_rows(lane) for lane in board.get("lanes") or []]
    more = card_fields([row["tkt_uuid"] for _, rows, _ in found_rows for row in rows])
    for lane, rows, error in found_rows:
        rule = "query: %s" % lane["query"] if lane.get("query") else "status: %s" % ", ".join(lane.get("status") or [])
        tickets[str(lane.get("name") or "")] = [row["tkt_uuid"][:10] for row in rows]
        cards = ""
        for row in rows:
            tid, tags, got = row["tkt_uuid"][:10], card_tags(row), more.get(row["tkt_uuid"], {})
            chip = {
                "id": tid,
                "severity": row.get("severity") or got.get("severity", ""),
                "status": got.get("status", ""),
                "tags": tags,
                "mark": False,
            }
            cards += (
                '<div class="tkt-kanban-card tkt-ticket" data-tkt-id="%s" data-tags="%s" data-severity="%s" data-status="%s"><span class="tkt-ticket-chip" data-ticket="%s"><a href="%s/tktview/%s"><code>%s</code></a></span>'
                '<span class="tkt-kanban-title">%s</span><small class="tkt-kanban-tags">%s</small></div>\n'
                % (
                    esc(tid),
                    esc(tags),
                    esc(chip["severity"]),
                    esc(chip["status"]),
                    esc(json.dumps(chip)),
                    esc(HOME),
                    esc(tid),
                    esc(tid),
                    esc(card_title(row)),
                    esc(tags),
                )
            )
        if error:
            cards = '<p class="tkt-card-meta">%s</p>\n' % esc(error)
        lanes += (
            '<section class="tkt-kanban-lane" data-lane="%s" data-move="%s" title="%s"><h3>%s <span class="tkt-kanban-count">%d</span></h3>\n%s</section>\n'
            % (
                esc(str(lane.get("name") or "")),
                esc(lane_move(lane)),
                esc(rule),
                esc(str(lane.get("label") or lane.get("name") or "")),
                len(rows),
                cards,
            )
        )
    style = '<link rel="stylesheet" href="%s/kanban.css">\n' % esc(FILES)
    # the dragology spike, only when make deps.dragology has bundled it; the html board waits hidden for the svg one
    svg = os.path.isfile(os.path.join(HERE, "web", "vendor", "dragology", "dragology.js"))
    if svg:
        style += '<script defer src="%s/kanban.js"></script>\n' % esc(FILES)
        # inline, since kanban.css comes too late to hide the first paint; shown anyway after a while if the svg never comes
        style += (
            "<style>.tkt-kanban-pending { visibility: hidden; animation: tkt-kanban-reveal 0s 3s forwards; }\n"
            "@keyframes tkt-kanban-reveal { to { visibility: visible; } }</style>\n"
        )
    body = board_actions(name, tickets) + '<div class="tkt-kanban%s" data-board="%s" data-tkt-subtitle-urn="%s">\n%s</div>\n' % (
        " tkt-kanban-pending" if svg else "",
        esc(name),
        esc(str(Board("kanban", name))),
        lanes,
    )
    return skinned("Kanban", style + card("tkt-card-report", label, body, spa={"auto": True}))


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
