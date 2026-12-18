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

# demo tickets, each under a key its links and comments name; their statuses spread them over kanban's Demo board
DEMO = [
    (
        "guide",
        "DEMO: field guide to a ticket body",
        "Feature_Request",
        "Important",
        "WIP",
        "ui",
        "demo example",
        "demo-field-guide.md",
    ),
    (
        "pikchr",
        "DEMO: example ticket with a pikchr diagram",
        "Documentation",
        "Cosmetic",
        "WIP",
        "docs",
        "demo example",
        "demo-pikchr.md",
    ),
    (
        "mermaid",
        "DEMO: mermaid mindmap of scientific fields",
        "Feature_Request",
        "Important",
        "",
        "ui",
        "demo",
        "demo-mermaid.md",
    ),
    (
        "state",
        "DEMO: a state diagram in pikchr",
        "Documentation",
        "Minor",
        "Review",
        "docs",
        "demo example",
        "demo-state.md",
    ),
    (
        "kettle",
        "DEMO: kettle app settings page with a temperature unit choice",
        "Feature_Request",
        "Minor",
        "",
        "ux",
        "demo split",
        "demo-split.md",
    ),
]
# subtask and parent
DEMO_PARENTS = [("pikchr", "guide"), ("state", "guide")]
# a ticket and what it waits on
DEMO_BLOCKS = [("kettle", ["state"]), ("state", ["pikchr"])]
# a ticket, the bot that comments on it or none for the tracker's user, and the text, keys in double braces
DEMO_COMMENTS = [
    ("guide", "", "Dragged *Rollback* under *Partitions*: it is about the slots, so it reads better there."),
    (
        "guide",
        "scout",
        "Two tickets touch this one:\n\n| Ticket | Why |\n| --- | --- |\n| {{state}} | draws the update states |\n"
        "| {{kettle}} | owns the settings page |\n\nThe open task in {{guide}}#plan is the state drawing.",
    ),
    ("guide", "", "Agreed. Waiting on {{pikchr}} for the diagram style, then I'll take the states."),
    (
        "state",
        "reviewer",
        "The *switches itself off* label overlaps the arrow at narrow widths. Otherwise good to merge.",
    ),
    ("state", "", "Moved the label up; looks clean now."),
    (
        "kettle",
        "scout",
        "This holds two pieces of work, the page and the unit choice. **Split** would make each its own ticket, "
        "with the unit choice waiting on the page.",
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
HOME_LINK = re.compile(r"^(/|https?://)\S*$")


def shortcuts(plugins):
    """Every plugin's shortcuts as key to its url, call or group, label and hint. An entry is an object with a key,
    exactly one of url (a link on the page to click), call (a function's name) or group (a main menu group to open), and
    an optional label and hint; the first claim on a key wins, and an entry not of that shape is left out with a note."""
    keys = {}
    for name, cfg in plugins.items():
        for entry in cfg.get("shortcut") if isinstance(cfg, dict) and isinstance(cfg.get("shortcut"), list) else []:
            shown = (
                {k: entry.get(k) for k in ("url", "call", "group", "label", "hint")} if isinstance(entry, dict) else {}
            )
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


def action_authors(plugins, authors):
    """The author rules with each plugin's own authors, its icons held by that plugin, and a rule per bot an action runs,
    by session.bot_note, taking that action's icon and its kind's other settings and the plugin whose icons hold it; a
    rule per bot a tool's own action runs comes last, with that tool's icon; a rule already named wins, and the first
    plugin or action for a name wins over later ones."""
    rules = dict(authors or {})
    for name, cfg in plugins.items():
        own = cfg.get("authors") if isinstance(cfg, dict) and name != NAME else None
        for key, rule in own.items() if isinstance(own, dict) else []:
            if isinstance(rule, dict):
                rules.setdefault(key, dict(rule, icon_plugin=rule.get("icon_plugin", name)))
    base = rules.get("bot") if isinstance(rules.get("bot"), dict) else {}
    for name, cfg in plugins.items():
        for a in cfg.get("actions") if isinstance(cfg, dict) and isinstance(cfg.get("actions"), list) else []:
            if not isinstance(a, dict) or a.get("rpc") != "session.bot_note" or not isinstance(a.get("icon"), str):
                continue
            bot = (a.get("params") or {}).get("bot") if isinstance(a.get("params"), dict) else None
            if isinstance(bot, str) and bot:
                rules.setdefault("bot:" + bot, dict(base, icon=a["icon"], icon_plugin=name))
    for a in tool_actions():
        shown = a.get("ui") if isinstance(a.get("ui"), dict) else {}
        if shown.get("extends") == "ui.bot" and shown.get("bot") and isinstance(a.get("icon"), str):
            rules.setdefault("bot:" + shown["bot"], dict(base, icon=a["icon"]))
    return rules or None


def tool_actions():
    """Each tool's own urn action, as the harness declares them; none where the harness is not there."""
    try:
        from libtkt.harness.tool import tools

        return [t.action for t in tools().values() if t.action]
    except Exception:
        return []


def irc_info():
    """What a page needs to open gamja on the irc server with no request of its own: the hub port its websocket is on,
    and the user's nick without its suffix; empty when the ircd plugin is not there."""
    try:
        from libtkt import Plugin
        from libtkt.ircd import util as ircd

        return {"port": Plugin["hub"].port, "nick": ircd.nick(suffix=False)}
    except Exception:
        return {}


def urn_routes(plugins):
    """Each urn kind's routes, as libtkt's route table gives them."""
    from libtkt.urn import route_table

    return route_table(plugins)


def plugin_concerns(plugins):
    """Each plugin's concerns by name, for the plugins that have any."""
    from libtkt import concerns

    out = {}
    for name in sorted(plugins):
        try:
            found = concerns(name)
        except Exception:
            continue
        if found:
            out[name] = found
    return out


def site_rows(site, keys=None, authors=None, routes=None, concerns=None):
    """The skin header's logo, home label and home link, and the project's name when the site config sets one, keyed
    by their fossil config names."""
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
    shown = logo.get("ui_icon")
    if isinstance(shown, dict) and isinstance(shown.get("name"), str) and ICON.match(shown["name"]):
        attrs += ' data-tkt-logo-icon="%s"' % esc(json.dumps(shown))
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
    if authors:
        wrap += ' data-tkt-authors="%s"' % esc(json.dumps(authors))
    if routes:
        wrap += ' data-tkt-routes="%s"' % esc(json.dumps(routes))
    if concerns:
        wrap += ' data-tkt-concerns="%s"' % esc(json.dumps(concerns))
    irc = irc_info()
    if irc:
        wrap += ' data-tkt-irc="%s"' % esc(json.dumps(irc))
    rows = {"tkt-site-logo": '<span class="tkt-logo-wrap"%s>%s</span>' % (wrap, inner)}
    home = site.get("home") if isinstance(site.get("home"), dict) else {}
    if isinstance(home.get("label"), str):
        rows["tkt-site-home"] = esc(home["label"])
    link = home.get("link")
    if isinstance(link, str) and HOME_LINK.match(link):
        rows["tkt-site-home-link"] = esc(("@HOME@" + link) if link.startswith("/") else link)
    if isinstance(home.get("name"), str) and home["name"].strip():
        rows["project-name"] = home["name"].strip()
    return rows


def write_site(site, keys=None, authors=None, routes=None, concerns=None):
    """Replace the skin header's site rows in the tracker, dropping one the config no longer sets."""
    lit = lambda s: "'%s'" % s.replace("'", "''")
    rows = site_rows(site, keys, authors, routes, concerns)
    sql = "delete from config where name in ('tkt-site-logo', 'tkt-site-home', 'tkt-site-home-link');\n" + "".join(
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
        plugins = plugins if isinstance(plugins, dict) else {}
        authors = (plugins.get(NAME) or {}).get("authors")
        authors = action_authors(plugins, authors if isinstance(authors, dict) else None)
        write_site(
            site if isinstance(site, dict) else {},
            shortcuts(plugins),
            authors,
            urn_routes(plugins),
            plugin_concerns(plugins),
        )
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
        titles = ", ".join("'%s'" % d[1].replace("'", "''") for d in DEMO)
        ids = {
            r["title"]: r["id"]
            for r in json.loads(
                tkt(
                    "sql", "--json", "select title, substr(tkt_uuid, 1, 10) id from ticket where title in (%s)" % titles
                )
                or "[]"
            )
        }
        ids = {d[0]: ids[d[1]] for d in DEMO if d[1] in ids}
        new = []
        for key, title, kind, severity, status, subsystem, tags, body in DEMO:
            if key in ids:
                continue
            fields = [
                "title=" + title,
                "type=" + kind,
                "severity=" + severity,
                "subsystem=" + subsystem,
                "tags=" + tags,
            ] + (["status=" + status] if status else [])
            with open(os.path.join(HERE, "templates", body)) as f:
                text = f.read()
            ids[key] = tkt("new", *fields, stdin=text).split()[-1][:10]
            new.append((key, text))
        # a body that names other tickets is written again once every id is known
        for key, text in new:
            if "{{" in text:
                tkt("edit", ids[key], stdin=urns(text, ids))
        fresh = {k for k, _ in new}
        for child, parent in DEMO_PARENTS:
            if child in fresh:
                tkt("parent", ids[child], ids[parent])
        for key, waits in DEMO_BLOCKS:
            if key in fresh:
                tkt("block", ids[key], *(ids[w] for w in waits))
        for key, who, text in DEMO_COMMENTS:
            if key in fresh:
                tkt("comment", ids[key], *(["as=bot:" + who] if who else []), stdin=urns(text, ids))
        note("demo tickets: added %d, %d were already there" % (len(new), len(DEMO) - len(new)))
    except (OSError, RuntimeError, ValueError) as e:
        note("demo tickets: adding them failed: %s" % e)


def urns(text, ids):
    """The text with each {{key}} of a demo ticket made its urn."""
    return re.sub(r"\{\{(\w+)\}\}", lambda m: "urn:tkt:ticket:" + ids[m.group(1)], text)


if __name__ == "__main__":
    plugin.main()
