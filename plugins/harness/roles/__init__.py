"""The roles concern: which prompts are roles. A role is an enabled plugin's roles/<name>.md, or one of its concerns',
named roles/<plugin>/<name> by the gateway, roles/<plugin> for its roles/__main__.md."""

import json
import os
import re

from libtkt import found_plugins

PROMPTS = "urn:tkt:mcp:prompts:"


def files():
    """Each enabled plugin's role files, its own roles/**/*.md by path less any README.md, then each of its concerns'."""
    out = []
    for p in found_plugins():
        if not p.get("enabled"):
            continue
        home = p["dir"]
        concerns = [
            os.path.join(home, c)
            for c in sorted(os.listdir(home), key=str.encode)
            if os.path.isfile(os.path.join(home, c, "tkt.json"))
        ]
        for tier in [os.path.join(d, "roles") for d in [home] + concerns]:
            if os.path.isdir(tier):
                found = [
                    os.path.join(d, n)
                    for d, _, names in os.walk(tier)
                    for n in names
                    if n.endswith(".md") and n != "README.md"
                ]
                out += sorted(found, key=lambda f: os.path.relpath(f, tier).encode())
    return out


def _tier(path):
    """The roles/ folder a role file is under: the nearest one whose parent is a plugin or concern; ValueError for a
    file under none."""
    d = os.path.dirname(path)
    while os.path.basename(d) != "roles" or not os.path.isfile(os.path.join(os.path.dirname(d), "tkt.json")):
        if os.path.dirname(d) == d:
            raise ValueError("not under a plugin's roles/: %s" % path)
        d = os.path.dirname(d)
    return d


def _name_of(path):
    """A role file's plugin and role, its path under roles/ without .md, the role None for a plugin's roles/__main__.md;
    a concern's roles are its plugin's."""
    tier = _tier(path)
    home = os.path.dirname(tier)
    if os.path.isfile(os.path.join(os.path.dirname(home), "tkt.json")):
        home = os.path.dirname(home)
    role = os.path.splitext(os.path.relpath(path, tier))[0].replace(os.sep, "/")
    return os.path.basename(home), home, None if role == "__main__" else role


def _description(path, key):
    """What the role says it is: its sources.json entry, else its front matter's description, else its first paragraph."""
    sources = os.path.join(os.path.dirname(_tier(path)), "sources.json")
    if os.path.isfile(sources):
        with open(sources, encoding="utf-8") as f:
            said = json.load(f).get(key)
        if said:
            return said
    with open(path, encoding="utf-8") as f:
        text = f.read()
    front = re.match(r"---\n(.*?)\n---\n", text, re.S)
    said = front and re.search(r"^description:\s*(.+)$", front.group(1), re.M)
    if said:
        return said.group(1).strip().strip("\"'")
    body = re.sub(r"<!--.*?-->", "", text[front.end() :] if front else text, flags=re.S)
    para = next((p for p in re.split(r"\n\s*\n", body) if p.strip() and not p.lstrip().startswith("#")), "")
    return " ".join(para.split())


def _summary(text, cap=120):
    """A description's first sentence, cut at cap."""
    line = re.split(r"(?<=[.?!])\s", text.strip(), maxsplit=1)[0] if text.strip() else ""
    return line if len(line) <= cap else line[: cap - 1].rstrip() + "…"


def bound(tools, bots) -> dict:
    """Each prompt a tool with a bot is framed by, by its urn, with that bot's nick."""
    nicks = {b.tool: b.nick for b in bots if b.tool}
    return {t.prompt: nicks[t.ref] for t in tools if t.ref in nicks}


def listed():
    """Every role, by its gateway name: its prompt and source urns, its plugin, and its description and summary; a role
    a tool is framed by is bound to it, and has the bot that runs that tool."""
    from libtkt.bots import BOTS

    from ..tool import tools

    bots, out = bound(tools().values(), BOTS.values()), []
    for path in files():
        plugin, home, role = _name_of(path)
        key = plugin if role is None else "%s/%s" % (plugin, role)
        said = _description(path, key)
        urn = PROMPTS + "roles/" + key
        out.append(
            {
                "name": key,
                "urn": urn,
                "src": "urn:tkt:src:plugin:%s:%s" % (plugin, os.path.relpath(path, home)),
                "plugin": plugin,
                "description": said,
                "summary": _summary(said),
                **({"bot": bots[urn]} if urn in bots else {}),
            }
        )
    return sorted(out, key=lambda r: r["name"])
