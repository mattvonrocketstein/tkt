"""anthropic's library, imported as from libtkt import anthropic: how a grant's capabilities are written for the
claude command, which this plugin's command templates run."""

import json


def compile(capabilities) -> list:
    """The words that grant capabilities to the claude command: its allowed tools flag and the tools' names, then
    any other flags; no words for no capabilities. A folder below the project is granted by path, every mcp server
    goes in one config, and a command denied by a leading ! goes under the disallowed tools flag."""
    names, flags, servers, denied = [], [], {}, []
    for c in capabilities:
        if c.kind == "files":
            below = c.files.strip("/") not in ("", ".")
            at = "(./%s/**)" % c.files.strip("/").removeprefix("./") if below else ""
            names += ["Read" + at] if below else ["Read", "Grep", "Glob"]
            names += (["Edit" + at] if below else ["Edit", "Write"]) if c.write else []
        elif c.kind == "commands":
            for w in c.commands:
                if w.startswith("!"):
                    denied.append("Bash(%s:*)" % w[1:])
                else:
                    names.append("Bash" if w == "*" else "Bash(%s)" % w if "*" in w else "Bash(%s:*)" % w)
        elif c.kind == "mcp":
            names += ["mcp__%s__%s" % (c.mcp, t) for t in c.tools] or ["mcp__%s" % c.mcp]
            # the shell fills in the bot and job an agent runs for, so what the tracker writes for it is signed by the bot
            who = {"X-Tkt-Bot": "$TKT_BOT", "X-Tkt-Job": "$TKT_JOB"}
            servers[c.mcp] = {"type": "http", "url": c.url, "headers": who}
        elif c.kind == "web":
            names += ["WebFetch", "WebSearch"]
        elif c.kind == "skills":
            names.append("Skill")
            flags.append("--setting-sources=project" if c.skills == "project" else "--plugin-dir=%s" % c.skills)
    if servers:
        flags.append("--mcp-config=%s" % json.dumps({"mcpServers": servers}, separators=(",", ":")))
    words = (["--allowedTools"] + names if names else []) + (["--disallowedTools"] + denied if denied else [])
    return list(dict.fromkeys(words + flags))
