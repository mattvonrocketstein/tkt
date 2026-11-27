"""ui: shared page pieces, loaded by the skin. It has no commands of its own; its init adds demo tickets on init --demo."""

import json
import os
import re
import subprocess
import sys
from html import escape as esc

try:
    from libtkt import Plugin, note
except ImportError:
    sys.exit("ui: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)")

HERE = os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__))
NAME = os.environ.get("TKT_PLUGIN_NAME") or "ui"

plugin = Plugin(__file__, "no commands; it holds page pieces the skin loads")

# demo tickets that show how the ticket page renders diagrams, and one to try Split on; their statuses spread them over kanban's Demo board
DEMO = [
    (
        "DEMO: example ticket with a pikchr diagram",
        "Documentation",
        "Cosmetic",
        "WIP",
        "docs",
        "demo example",
        "demo-pikchr.md",
    ),
    ("DEMO: mermaid mindmap of scientific fields", "Feature_Request", "Important", "", "ui", "demo", "demo-mermaid.md"),
    ("DEMO: a state diagram in pikchr", "Documentation", "Minor", "Review", "docs", "demo example", "demo-state.md"),
    (
        "DEMO: kettle app settings page with a temperature unit choice",
        "Feature_Request",
        "Minor",
        "",
        "ux",
        "demo split",
        "demo-split.md",
    ),
]


def tkt(*args, stdin=None):
    """What the tkt that ran this plugin prints for these arguments."""
    # fossil answers as a web server while this is set, as it is when a page runs this
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", *args], env=env, input=stdin, capture_output=True, text=True
    )
    if done.returncode:
        raise RuntimeError("tkt %s failed: %s" % (" ".join(args[:1]), done.stderr.strip()))
    return done.stdout


ICON = re.compile(r"^[a-z0-9-]+$")
GROUP = re.compile(r"^[A-Za-z0-9 _-]+$")


def shortcuts(plugins):
    """Every plugin's shortcuts as key to its url, call or group, label and hint. An entry is an object with a key,
    exactly one of url (a link on the page to click), call (a function's name) or group (a main menu group to open), and
    an optional label and hint; the first claim on a key wins, and an entry not of that shape is left out with a note."""
    keys = {}
    for name, cfg in plugins.items():
        for entry in cfg.get("shortcut") if isinstance(cfg, dict) and isinstance(cfg.get("shortcut"), list) else []:
            shown = {k: entry.get(k) for k in ("url", "call", "group", "label", "hint")} if isinstance(entry, dict) else {}
            shown = {k: v for k, v in shown.items() if isinstance(v, str) and v}
            key = entry.get("key") if isinstance(entry, dict) else None
            if not (isinstance(key, str) and key) or sum(k in shown for k in ("url", "call", "group")) != 1:
                note(
                    "shortcut in plugin %s skipped: it needs a key and exactly one of url, call or group: %s"
                    % (name, json.dumps(entry))
                )
                continue
            keys.setdefault(key, shown)
    return keys


def irc_info():
    """What a page needs to open gamja on the irc server with no request of its own: the hub port its websocket is on,
    and the user's nick without its suffix; empty when the ircd plugin is not there."""
    try:
        from libtkt import config
        from libtkt.ircd import util as ircd

        return {"port": int(config("services.hub.port") or 18096), "nick": ircd.nick(suffix=False)}
    except Exception:
        return {}


def site_rows(site, keys=None):
    """The skin header's logo and home-label markup, from the site config, keyed by their fossil config names."""
    logo = site.get("logo") if isinstance(site.get("logo"), dict) else {}
    style = "".join(
        "%s: url(&quot;@HOME@/uv/plugin/%s/icons/%s.svg&quot;);" % (var, esc(NAME), logo[key])
        for key, var in (("icon", "--tkt-logo"), ("thinking", "--tkt-logo-thinking"))
        if isinstance(logo.get(key), str) and ICON.match(logo[key])
    )
    group = logo.get("group")
    groups = [group] if isinstance(group, str) else group if isinstance(group, list) else []
    groups = [g for g in groups if isinstance(g, str) and GROUP.match(g)]
    attrs = ' style="%s"' % style if style else ""
    if groups:
        inner = '<a class="tkt-logo" href="#" aria-label="Site"%s></a>' % attrs
    elif isinstance(logo.get("link"), str):
        link = logo["link"]
        href = ("@HOME@" + link) if link.startswith("/") else link
        inner = '<a class="tkt-logo" href="%s" aria-label="Site"%s></a>' % (esc(href), attrs)
    else:
        inner = '<span class="tkt-logo" aria-hidden="true"%s></span>' % attrs
    wrap = ' data-tkt-logo-group="%s"' % esc("|".join(groups)) if groups else ""
    if keys:
        wrap += ' data-tkt-shortcuts="%s"' % esc(json.dumps(keys))
    irc = irc_info()
    if irc:
        wrap += ' data-tkt-irc="%s"' % esc(json.dumps(irc))
    rows = {"tkt-site-logo": '<span class="tkt-logo-wrap"%s>%s</span>' % (wrap, inner)}
    home = site.get("home") if isinstance(site.get("home"), dict) else {}
    if isinstance(home.get("label"), str):
        rows["tkt-site-home"] = esc(home["label"])
    return rows


def write_site(site, keys=None):
    """Replace the skin header's site rows in the tracker, dropping one the config no longer sets."""
    lit = lambda s: "'%s'" % s.replace("'", "''")
    rows = site_rows(site, keys)
    sql = "delete from config where name in ('tkt-site-logo', 'tkt-site-home');\n" + "".join(
        "replace into config(name, value, mtime) values(%s, %s, strftime('%%s', 'now'));\n" % (lit(k), lit(v))
        for k, v in rows.items()
    )
    subprocess.run(["fossil", "sql", "-R", os.environ["TKT_DB"]], input=sql, text=True, check=True, capture_output=True)


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Write the site logo and home label for the skin header; add the demo tickets on init --demo, skipping any already there."""
    try:
        site = json.loads(tkt("config", "plugins.%s.site" % NAME) or "null")
        plugins = json.loads(tkt("config", "plugins") or "null")
        write_site(site if isinstance(site, dict) else {}, shortcuts(plugins if isinstance(plugins, dict) else {}))
        note("site logo and home label: written")
    except (OSError, KeyError, RuntimeError, ValueError, subprocess.CalledProcessError) as e:
        note("site logo and home label: writing them failed: %s" % e)
    try:
        sql = "".join(
            "replace into config(name, value, mtime) values('%s', '1', strftime('%%s', 'now'));\n" % k
            for k in ("search-tkt", "search-wiki", "search-forum")
        )
        subprocess.run(
            ["fossil", "sql", "-R", os.environ["TKT_DB"]], input=sql, text=True, check=True, capture_output=True
        )
        note("ticket, wiki and forum search: enabled")
    except (OSError, KeyError, subprocess.CalledProcessError) as e:
        note("ticket, wiki and forum search: enabling them failed: %s" % e)
    if not demo:
        return
    try:
        titles = ", ".join("'%s'" % d[0].replace("'", "''") for d in DEMO)
        have = {
            r["title"]
            for r in json.loads(tkt("sql", "--json", "select title from ticket where title in (%s)" % titles) or "[]")
        }
        added = 0
        for title, kind, severity, status, subsystem, tags, body in DEMO:
            if title in have:
                continue
            with open(os.path.join(HERE, "templates", body)) as f:
                text = f.read()
            fields = [
                "title=" + title,
                "type=" + kind,
                "severity=" + severity,
                "subsystem=" + subsystem,
                "tags=" + tags,
            ] + (["status=" + status] if status else [])
            tkt("new", *fields, stdin=text)
            added += 1
        note("demo tickets: added %d, %d were already there" % (added, len(DEMO) - added))
    except (OSError, RuntimeError, ValueError) as e:
        note("demo tickets: adding them failed: %s" % e)


if __name__ == "__main__":
    plugin.main()
