"""Cards as tkt's pages draw them, and the address of the gamja client the ui plugin serves. A card's options also go
on it as json in data-tkt-card, for ui.js to read."""

import json
import os
from html import escape as esc
from urllib.parse import urlencode

# the options every gamja client of tkt's starts with, beside its server and channels
GAMJA = {"auth": "disabled", "nick": "tkt-*", "autoconnect": True}


def gamja_config(server: str, autojoin=()) -> dict:
    """What gamja reads at start: the websocket of its server, the channels it joins, and tkt's fixed options."""
    return {"server": dict(GAMJA, url=server, autojoin=list(autojoin))}


def gamja(server: str, nick: str, channels=(), autojoin=(), store: str = "") -> str:
    """The address of the ui plugin's gamja, as a nick, joining these channels, or the autojoin ones when there are
    none; store=local keeps its nick and open channels in the browser. Its config rides along, so it need not fetch one."""
    params = {"nick": nick, "config": json.dumps(gamja_config(server, autojoin), separators=(",", ":"))}
    if channels:
        params["channels"] = ",".join(channels)
    if store:
        params["store"] = store
    base = os.path.dirname(os.environ.get("SCRIPT_NAME") or "/ext/tkt/plugin/session") + "/ui"
    return "%s/vendor/gamja/index.html?%s" % (base, urlencode(params))


SVG = (
    '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
)
CLIP = (
    '<path d="M9 5h-2a2 2 0 0 0 -2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-12a2 2 0 0 0 -2 -2h-2"/>'
    '<path d="M9 3m0 2a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v0a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/>'
)
CONTROLS = (
    '<a href="#" class="tkt-fold" aria-label="Collapse">%s class="tkt-fold-up"><path d="M6 15l6 -6l6 6"/></svg>'
    '%s class="tkt-fold-down"><path d="M6 9l6 6l6 -6"/></svg></a>'
    '<a href="#" class="tkt-copy" aria-label="Copy contents">%s class="tkt-clip">%s</svg>'
    '%s class="tkt-clipped">%s<path d="M9 14l2 2l4 -4"/></svg></a>' % (SVG, SVG, SVG, CLIP, SVG, CLIP)
)


def _tab(t):
    """A tab as a dict of key, label, count and tip, its tooltip, from a dict, a key alone, or a tuple of key, label,
    count and tip."""
    if isinstance(t, dict):
        return {"key": t["key"], "label": t.get("label") or t["key"], "count": t.get("count"), "tip": t.get("tip")}
    if isinstance(t, str):
        return {"key": t, "label": t, "count": None, "tip": None}
    return {
        "key": t[0],
        "label": t[1] if len(t) > 1 else t[0],
        "count": t[2] if len(t) > 2 else None,
        "tip": t[3] if len(t) > 3 else None,
    }


def tabs_html(tabs, active=None):
    """A card's tab row; the first tab is the default, active names the one shown, else the first."""
    tabs = [_tab(t) for t in tabs]
    active = active if active in [t["key"] for t in tabs] else (tabs[0]["key"] if tabs else None)
    out = []
    for i, t in enumerate(tabs):
        on = t["key"] == active
        count = ' <span class="tkt-card-meta">%d</span>' % t["count"] if t["count"] is not None else ""
        out.append(
            '<a href="#%s" class="tkt-tab%s" role="tab" data-tab="%s"%s%s%s>%s%s</a>'
            % (
                esc(t["key"]),
                " tkt-tab-active" if on else "",
                esc(t["key"]),
                ' title="%s"' % esc(t["tip"]) if t.get("tip") else "",
                " data-tab-default" if i == 0 else "",
                ' aria-selected="true"' if on else ' aria-selected="false" tabindex="-1"',
                esc(str(t["label"])),
                count,
            )
        )
    return '<span class="tkt-tabs" role="tablist">%s</span>' % "".join(out)


def card_label(handle, *, lhs="", rhs="", frhs=""):
    """A card's label row, a bar: the handle is its icon and title, then what sits left, right, and far right, its controls; all html."""
    return (
        '<div class="tkt-card-label tkt-bar"><span class="tkt-bar-handle">%s</span>'
        '<span class="tkt-bar-lhs"><span class="tkt-bar-flhs"></span>%s</span>'
        '<span class="tkt-bar-rhs">%s<span class="tkt-bar-frhs tkt-card-ctl">%s</span></span></div>'
    ) % (handle, lhs, rhs, frhs)


def card_open(
    label, *, kind="", tabs=(), active=None, tail="", rhs="", meta="", controls=False, attrs=None, body=True, spa=None
):
    """A card's opening html, through the start of its body; card_close ends it. label, tail, rhs and meta are html, tab
    labels text; tail follows the tabs on the bar's left, rhs sits on its right before the controls; spa holds options
    ui.spa reads when it takes this card, such as footer=False."""
    tabs = [_tab(t) for t in tabs]
    spec = {"label": label, "kind": kind, "tabs": tabs, "active": active, "meta": meta, "controls": controls}
    if spa:
        spec["spa"] = spa
    attrs = dict(attrs or {}, **{"data-tkt-card": json.dumps(spec, separators=(",", ":"))})
    extra = "".join(' %s="%s"' % (k, esc(str(v))) for k, v in attrs.items() if v is not None)
    lhs = (tabs_html(tabs, active) if tabs else "") + tail
    lhs += '<span class="tkt-card-meta">%s</span>' % meta if meta else ""
    # a card that starts folded offers to expand
    folded = "tkt-collapsed" in kind.split()
    ctl = CONTROLS.replace('aria-label="Collapse"', 'aria-label="Expand"') if folded else CONTROLS
    return '<div class="tkt-card%s"%s>%s\n%s' % (
        " " + kind if kind else "",
        extra,
        card_label(label, lhs=lhs, rhs=rhs, frhs=ctl if controls else ""),
        '<div class="tkt-card-body">' if body else "",
    )


def card_close(body=True):
    return "</div></div>\n" if body else "</div>\n"


def card(label, body="", *, note="", **opts):
    """A whole card: body is html, or None for a card with no body; note is a meta line under it; opts go to card_open."""
    if body is None:
        return card_open(label, body=False, **opts) + card_close(False)
    note = '<p class="tkt-card-meta">%s</p>' % note if note else ""
    return card_open(label, **opts) + body + note + card_close()
