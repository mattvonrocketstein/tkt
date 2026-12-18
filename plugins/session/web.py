"""The session plugin's page: gamja in a card, signed in as the fossil user with a random suffix."""

import json
import os
import re
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt.ircd import util as ircd
from libtkt import bots, session, ui
from libtkt.bots import BOTS
from libtkt.urn import Urn
from libtkt.views import BaseView, answers_json, serve

app = Microdot()
SUBMENU = "<div class='submenu tkt-submenu-group'></div>\n"


def channel_list(raw):
    """Channel names from a comma list, each given its # when it lacks one."""
    names = [c.strip() for c in (raw or "").split(",") if c.strip()]
    return [c if c[0] in "#&" else "#" + c for c in names if re.fullmatch(r"[#&]?[^\s,\x07]{1,63}", c)]


def source_channel(kind, id):
    """The channel of the source of this kind and id; ValueError for one no channel can carry, RuntimeError for one
    the tracker lacks."""
    src = Urn(kind, id).typed
    found = session.Channel.of(src).channel
    try:
        if not src.exists():
            raise RuntimeError("no %s %s" % (src.noun, src.id))
    except NotImplementedError:
        pass
    return found


def tab_channels():
    """Each tab's channels: Agents is the channel of every bot, Models that of the agents' bots and one per inference
    engine, Tools that of the tools' bots."""
    return [
        ("agents", "Agents", [bots.ALL]),
        ("models", "Models", [bots.MODELS] + list(bots.ENGINES)),
        ("tools", "Tools", [bots.TOOLS]),
    ]


def tabs_label(tabs):
    """The tabs, each carrying the gamja address it switches the card's frame to; the first is the default. Roles, last,
    is a plain link to the harness plugin's page of roles."""
    row = "".join(
        '<a href="#" class="tkt-tab" role="tab" data-tab="%s" data-src="%s"%s>%s</a>'
        % (key, esc(src), "" if i else " data-tab-default", name)
        for i, (key, name, src) in enumerate(tabs)
    )
    roles = os.path.dirname(os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/session") + "/harness/roles"
    row += '<a href="%s" class="tkt-tab">Roles</a>' % esc(roles)
    return 'Session: <span class="tkt-tabs" role="tablist">%s</span>' % row


class Session(BaseView):
    """gamja in a card. channels=a,b joins just those, else the configured autojoin; with init=1 the page sets up each
    ticket or wiki channel among them once gamja has joined it; say=text then sends text as the user. store=local is the
    singleton client, which keeps its nick and open channels in the browser, where every other client keeps nothing.
    kind=kanban with id=board joins that source's own channel and sets it up, as session.channel names a source. A name
    is the one channel of a path link, joined and set up in place of any of those. Its frame carries its urn."""

    title, marked = "Session", False

    def __init__(self, name=None):
        self.name = name

    def channels(self, request):
        kind = None if self.name else request.args.get("kind")
        return (
            [source_channel(kind, request.args.get("id") or "")]
            if kind
            else channel_list(self.name or request.args.get("channels"))
        )

    def page_urn(self, request):
        """Its one channel's urn, else the plugin's own."""
        try:
            one = self.channels(request)
            return session.Channel.make(one[0]) if len(one) == 1 else Urn("plugin", "session")
        except (ValueError, RuntimeError):
            return Urn("plugin", "session")

    def page_html(self, request):
        try:
            channels = self.channels(request)
        except (ValueError, RuntimeError) as e:
            return Response("no channel for that source: %s" % e, 404, {"Content-Type": "text/plain; charset=utf-8"})
        setup = channels and (self.name or request.args.get("kind") or request.args.get("init") == "1")
        init = ' data-init="%s"' % esc(",".join(channels)) if setup else ""
        host, store, said = (
            request.headers.get("Host") or "",
            request.args.get("store") == "local",
            request.args.get("say") or "",
        )
        if said and channels:
            # the first message, said as the user once gamja is in the channels, after any agent it names has joined
            agents = [b.nick for b in BOTS.filter(invited=True) if re.search(r"(^|@)%s\b" % re.escape(b.nick), said)]
            init += ' data-join="%s" data-say="%s" data-agents="%s"' % (
                esc(",".join(channels)),
                esc(said),
                esc(",".join(agents)),
            )
        src = session.client(host, channels, store)
        tabs = (
            []
            if channels
            else [("default", "Default", src)]
            + [(k, n, session.client(host, c, store)) for k, n, c in tab_channels() if c]
        )
        frame = '<iframe class="tkt-frame" data-ready="message" src="%s" title="IRC" allow="clipboard-write" data-tkt-subtitle-urn="%s"%s></iframe>'
        label = tabs_label(tabs) if tabs else esc(" ".join(channels))
        base = esc(os.path.dirname(os.environ.get("SCRIPT_NAME", "")) + "/ui")
        card = ui.card(
            label,
            frame % (esc(src), esc(str(self.page_urn(request))), init),
            kind="tkt-card-frame",
            spa={"auto": True, "footer": False},
        )
        return SUBMENU + card + '<script src="%s/frame.js" data-css="%s/gamja.css"></script>\n' % (base, base)


Session.route(app)


@app.post("/init")
def init(request):
    """Sets up the ticket and wiki channels in channels=a,b; the page calls it once gamja has joined them."""
    channels = channel_list(request.args.get("channels"))
    try:
        session.seed([u for u in map(session.Channel.named, channels) if u])
    except Exception as e:
        return Response(json.dumps({"error": str(e)}), 500, {"Content-Type": "application/json"})
    return Response(json.dumps({"channels": channels}), 200, {"Content-Type": "application/json"})


@app.get("/config.json")
def gamja_config(request):
    body = json.dumps(ui.gamja_config(ircd.websocket(request.headers.get("Host") or ""), bots.autojoin()))
    return Response(body, 200, {"Content-Type": "application/json"})


@app.get("/<path:name>")
@answers_json
def route_channel(request, name):
    """One channel, which the page joins and sets up: a source's, named in the path by its kind and id, as
    kanban/default, else the one the path names without its #."""
    kind, _, id = name.partition("/")
    try:
        name = source_channel(kind, id) if id else name
    except RuntimeError as e:
        return Response("no channel for that source: %s" % e, 404, {"Content-Type": "text/plain; charset=utf-8"})
    except ValueError:
        pass
    if len(channel_list(name)) != 1:
        return Response("no channel %s" % name, 404, {"Content-Type": "text/plain; charset=utf-8"})
    return Session(name).respond(request)


serve(app)
