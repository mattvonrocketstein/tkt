"""openwiki's command: LangChain's OpenWiki driven by claude, through its own skill and MCP server, in a working copy of
the project at its last commit, so the project itself is never written. All of it lives in the openwiki workspace,
.tkt/openwiki: the wiki cache, the only part a project may commit, and the working copy, OpenWiki's state, the seed and
the visualizer's export, which it never does. The skill reaches claude as a plugin made for each run; the server is a
guest of the mcp gateway. A wiki is provisioned once, by init --provision; update and the configured steps grow it."""

import fcntl
import fnmatch
import json
import logging
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

from libtkt import Plugin, config, die, log, note, tkt

plugin = Plugin(__file__)
stack = plugin.compose
ROOT = os.path.dirname(os.path.abspath(os.environ.get("TKT_DB") or "."))
# the openwiki workspace, which ignores all but the wiki cache
WORKSPACE = os.path.join(ROOT, ".tkt", "openwiki")
# the wiki cache, regenerated on demand, which a project may choose to commit
WIKI = os.path.join(WORKSPACE, "wiki")
# OpenWiki's working copy: a throwaway clone of the project that every run refreshes and OpenWiki works in
WORKING_COPY = os.path.join(WORKSPACE, "checkout")
# the cache's copy in the working copy, taken in before a run and given back after it
WORKING_WIKI = os.path.join(WORKING_COPY, "openwiki")
BRIEF = "INSTRUCTIONS.md"
RUN = ".run.json"
IGNORED = ("/checkout/", "/seed/", "/visualizer/", "/state/", "/claude-plugin/", "/.lock")
# OpenWiki's skill as a Claude Code plugin, written from the image at each prepare, so it follows the image's version
PLUGIN = os.path.join(WORKSPACE, "claude-plugin")
# the seed's own home; each folder in it shows in the working copy under its name, a token that marks tkt's text wherever it turns up
SEED = os.path.join(WORKSPACE, "seed")
WIKI_SEED, TICKET_SEED = "tkt_wiki", "tkt_tickets"
SKILL = "/usr/local/lib/node_modules/openwiki/integrations/openwiki/SKILL.md"
NUDGE = (
    "the wiki is not provisioned yet, so its pages are empty; run tkt openwiki init --provision first, a long first run"
)
VISUALIZER = os.path.join(WORKSPACE, "visualizer")
stack.env = lambda _: {
    "OPENWIKI_VERSION": str(config("plugins.openwiki.version") or die("plugins.openwiki.version is not set")),
    "OPENWIKI_WORKSPACE": WORKSPACE,
    "OPENWIKI_WORKING_COPY": WORKING_COPY,
    "OPENWIKI_UID": str(os.getuid()),
    "OPENWIKI_GID": str(os.getgid()),
    "COMPOSE_PROGRESS": "quiet",
}

USAGE = (
    "usage: tkt openwiki init [--build | --provision [-n]] | tkt openwiki up|down|ps | tkt openwiki status [--json] | tkt openwiki purge | tkt openwiki update [-n] [--focus <area> [--pages <n>]]"
    " | tkt openwiki steps | tkt openwiki step [<name> | repair [--page <page>] | --all [--max-cost <usd>]] [-n] [update options]"
    " | tkt openwiki add <name> | tkt openwiki seed [-n] | tkt openwiki -- <openwiki args>"
)
HELP = {
    "name": "openwiki",
    "summary": "OpenWiki through claude, in a working copy of the project; the wiki cache is .tkt/openwiki/wiki",
    "commands": [
        {
            "name": "init",
            "args": "[--build | --provision [-n]]",
            "summary": "the quick setup: build and pull the images, make the workspace, its working copy and its seed, and the openwiki service's placeholder page; --build only builds; --provision has claude write the wiki from scratch, the long first run every other run needs, once, and resumes one cut short",
        },
        {
            "name": "up",
            "args": "",
            "summary": "the openwiki service in the foreground: the visualizer's export of the wiki, or a page saying what to run before there is one; tkt serve runs this",
        },
        {"name": "down", "args": "", "summary": "stop the openwiki service"},
        {"name": "ps", "args": "", "summary": "the openwiki service's containers"},
        {
            "name": "status",
            "args": "[--json]",
            "summary": "where the index stands: provisioned or not and what to run, pages, claims, openwiki's last update, any open run, the seed and the steps",
        },
        {
            "name": "purge",
            "args": "",
            "summary": "stop openwiki's containers and move .tkt/openwiki whole to the temp folder, so the next run starts from init",
        },
        {
            "name": "update",
            "args": "[-n] [--focus <area> [--pages <n>]]",
            "summary": "claude brings the wiki up to the project's last commit; --focus makes it one bounded pass that plans pages for that area alone, at most --pages of them, new and revised together; -n prints the claude command and runs nothing",
        },
        {
            "name": "steps",
            "args": "",
            "summary": "the configured steps, each done or pending by the pages its done pattern finds and the pages its plan names",
        },
        {
            "name": "step",
            "args": "[<name> | repair [--page <page>] | --all [--max-cost <usd>]] [-n] [update options]",
            "summary": "run one step as a focused update, the options after it passed on: the step named, done or not, else a pending one at random; --all runs each pending step in turn until none is or the cost reaches --max-cost, plugins.openwiki.max_cost unless given; repair does what the openwiki: notes in the wiki's pages say, on every page holding one or the --page given",
        },
        {
            "name": "add",
            "args": "<folder>/<name>",
            "summary": "lay markdown from stdin into .tkt/openwiki/seed as <folder>/<name>.md, such as tkt_wiki/<page>, which the next run shows openwiki; prints its path",
        },
        {
            "name": "seed",
            "args": "[-n]",
            "summary": "draw the seed again into .tkt/openwiki/seed: the picked wiki pages under tkt_wiki, tickets' descriptions under tkt_tickets, keeping those already drawn or cited; every run does this first; -n lists them and writes nothing",
        },
        {"name": "--", "args": "<openwiki args>", "summary": "openwiki with these arguments, in the working copy"},
    ],
}


def git(*args):
    """git with these arguments, quiet; an exit when it fails."""
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    if done.returncode:
        die("git %s failed: %s" % (" ".join(args), (done.stderr or done.stdout).strip()))
    return done.stdout


def prepare():
    """The workspace laid out: its ignore file, its state folder, the wiki cache's folder, and the working copy cloned
    when missing and moved to the project's last commit, with the seed drawn again. Only a run copies the cache."""
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        die("openwiki needs the tracker at a git repository's root, which %s is not" % ROOT)
    # every folder the cli container mounts, made here as the host's user, since on linux docker makes a missing one as root
    for folder in (os.path.join(WORKSPACE, "state"), VISUALIZER):
        os.makedirs(folder, exist_ok=True)
    with open(os.path.join(WORKSPACE, ".gitignore"), "w") as f:
        f.write(
            "# written by tkt openwiki init: all but wiki/, the cache a project may choose to commit\n%s\n"
            % "\n".join(IGNORED)
        )
    os.makedirs(WIKI, exist_ok=True)
    if not os.path.isdir(os.path.join(WORKING_COPY, ".git")):
        git("clone", "--quiet", "--local", "--no-checkout", ROOT, WORKING_COPY)
    git("-C", WORKING_COPY, "fetch", "--quiet", ROOT, "HEAD")
    git("-C", WORKING_COPY, "checkout", "--quiet", "--force", "--detach", "FETCH_HEAD")
    seed(False)
    mirror()
    claude_plugin()
    if os.path.islink(WORKING_WIKI):
        shutil.move(
            WORKING_WIKI, os.path.join(tempfile.gettempdir(), "tkt-openwiki-link-%s" % time.strftime("%Y%m%d-%H%M%S"))
        )


def take_in():
    """The wiki cache copied into the working copy for a run, over what was there, and the configured brief beside it;
    an open run's copy is left as it is, so the run resumes on its own work."""
    if not os.path.isfile(os.path.join(WORKING_WIKI, RUN)):
        if os.path.isdir(WORKING_WIKI):
            shutil.rmtree(WORKING_WIKI)
        shutil.copytree(WIKI, WORKING_WIKI)
    brief = config("plugins.openwiki.instructions")
    if brief:
        with open(os.path.join(WORKING_WIKI, BRIEF), "w") as f:
            f.write(str(brief).rstrip() + "\n")


def give_back():
    """The working copy's wiki, after a run however it ended, copied back over the cache, all but an open run's file and the
    brief, which config holds."""
    if not os.path.isdir(WORKING_WIKI) or not os.listdir(WORKING_WIKI):
        return
    shutil.rmtree(WIKI)
    shutil.copytree(WORKING_WIKI, WIKI, ignore=shutil.ignore_patterns(RUN, BRIEF))


def tracking():
    """How the project's git treats the wiki: ignored, untracked, modified or committed; empty outside a git repo."""
    rel = os.path.relpath(WIKI, ROOT)
    say = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        return ""
    if say("check-ignore", "-q", rel + "/.last-update.json").returncode == 0:
        return "ignored"
    if not say("ls-files", rel).stdout.strip():
        return "untracked"
    return "modified" if say("status", "--porcelain", "--", rel).stdout.strip() else "committed"


def upstream_has_wiki():
    """Whether the branch's upstream, as last fetched, holds the wiki: then a pull brings it."""
    done = subprocess.run(
        [
            "git",
            "-C",
            ROOT,
            "ls-tree",
            "-r",
            "--name-only",
            "@{upstream}",
            "--",
            os.path.relpath(WIKI, ROOT) + "/.last-update.json",
        ],
        capture_output=True,
        text=True,
    )
    return done.returncode == 0 and bool(done.stdout.strip())


def share():
    """For the one who runs steps, what sharing the wiki takes: commit it when git tracks it and it changed, or how
    to opt in when git ignores it; empty when there is nothing to say."""
    if not provisioned():
        return ""
    kept = tracking()
    if kept in ("untracked", "modified"):
        return "the wiki changed; commit .tkt/openwiki/wiki to share it, and keep to one person running steps, since the cache does not merge"
    if kept == "ignored":
        return OPT_IN
    return ""


def behind():
    """How many commits the wiki's newest page trails the project's checked out commit, by the commits the manifest
    records; None when git knows none of them."""
    heads = {
        p.get("gitHead") for p in (loaded(".page-manifest.json").get("pages") or {}).values() if isinstance(p, dict)
    }
    counts = []
    for h in filter(None, heads):
        done = subprocess.run(
            ["git", "-C", ROOT, "rev-list", "--count", "%s..HEAD" % h], capture_output=True, text=True
        )
        if done.returncode == 0:
            counts.append(int(done.stdout.strip()))
    return min(counts) if counts else None


OPT_IN = "to share the wiki so others need not run it, commit .tkt/openwiki/wiki: in the project's .gitignore, put .tkt/* and !.tkt/openwiki/ in place of .tkt/"


PLACEHOLDER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>OpenWiki</title>
<style>body{font:16px/1.5 system-ui,sans-serif;max-width:40em;margin:4em auto;padding:0 1em;color:#ddd;background:#111}code{background:#222;padding:.1em .3em}</style>
</head><body>
<h1>OpenWiki</h1>
<p>%s</p>
<pre><code>tkt openwiki init --provision</code></pre>
<p>Then grow it with <code>tkt openwiki step</code>.</p>
</body></html>
"""


def show(rc=0):
    """The openwiki service's pages made current: the visualizer's export of the wiki once it is provisioned, else a
    page that says what to run. rc passes through, for a run's exit code."""
    os.makedirs(VISUALIZER, exist_ok=True)
    if not provisioned():
        with open(os.path.join(VISUALIZER, "index.html"), "w") as f:
            f.write(PLACEHOLDER % (unready() or NUDGE))
        return rc
    # the cache mounted over the working copy's wiki, so the export reads the cache as it is now, never a run's copy
    done = openwiki(
        "visualize",
        "openwiki",
        "--export",
        VISUALIZER,
        mounts=["%s:%s:ro" % (WIKI, WORKING_WIKI)],
        capture_output=True,
        text=True,
    )
    if done.returncode:
        note("could not export the visualizer: %s" % (done.stderr or done.stdout).strip())
    else:
        title_export()
    return rc


def title_export():
    """The export's graph with each page's type in title case, so a type written both ways is one type, and each
    folder's section named for its folder in title case, or as plugins.openwiki.titles names that folder."""
    path = os.path.join(VISUALIZER, "graph.json")
    with open(path) as f:
        graph = json.load(f)
    titled = lambda t: " ".join(w[:1].upper() + w[1:] for w in re.split(r"[ _-]+", t))
    named = config("plugins.openwiki.titles") or {}
    for node in graph["nodes"]:
        node["type"] = titled(node["type"])
        folder, _, leaf = node["id"].rpartition("/")
        if folder and leaf == "index" and node["type"] == "Section":
            name = folder.rsplit("/", 1)[-1]
            node["title"] = named.get(name) or titled(name)
    graph["types"] = sorted({titled(t) for t in graph["types"]})
    with open(path, "w") as f:
        json.dump(graph, f)


def purge():
    """.tkt/openwiki moved whole to the temp folder, its service and containers stopped first, so the next run starts
    from init; where it went."""
    stack.down("--remove-orphans", capture_output=True)
    for c in subprocess.run(
        ["docker", "ps", "-q", "--filter", "label=com.docker.compose.project=" + stack.project],
        capture_output=True,
        text=True,
    ).stdout.split():
        subprocess.run(["docker", "stop", "-t", "5", c], capture_output=True)
    if not os.path.isdir(WORKSPACE):
        return ""
    dest = os.path.join(tempfile.gettempdir(), "tkt-openwiki-%s" % time.strftime("%Y%m%d-%H%M%S"))
    shutil.move(WORKSPACE, dest)
    return dest


def provisioned():
    """Whether the first run has finished: openwiki's last-update file is in the wiki, which it writes as that run
    begins, it does not record that run cut short, and no run that provisions is still open in the working copy."""
    last = loaded(".last-update.json")
    return (
        bool(last)
        and not (last.get("command") == "init" and last.get("status") == "interrupted")
        and not provisioning()
    )


def provisioning():
    """Whether a run that provisions the wiki is open in the working copy, begun and not yet finished."""
    try:
        with open(os.path.join(WORKING_WIKI, RUN)) as f:
            return json.load(f).get("mode") == "init"
    except (OSError, ValueError):
        return False


def blocker():
    """The first thing that stands before a run that grows the wiki, as a word: repo, docker, image, clone,
    provisioning or empty; empty text when nothing does."""
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        return "repo"
    if not shutil.which("docker"):
        return "docker"
    if subprocess.run(
        ["docker", "image", "inspect", "tkt-openwiki/cli:%s" % config("plugins.openwiki.version")], capture_output=True
    ).returncode:
        return "image"
    if not os.path.isdir(os.path.join(WORKING_COPY, ".git")):
        return "clone"
    if provisioning():
        return "provisioning"
    return "" if provisioned() else "empty"


def unready():
    """The blocker said for the command line, with what fixes it; empty when nothing blocks."""
    why = blocker()
    if why == "empty" and (tracking() == "committed" or upstream_has_wiki()):
        return "the wiki is not here, but git has it; git pull (or git checkout -- .tkt/openwiki/wiki) brings it, with no run needed"
    return {
        "repo": "openwiki needs the tracker at a git repository's root, which %s is not" % ROOT,
        "docker": "openwiki runs in docker, which is not on PATH",
        "image": "openwiki's image tkt-openwiki/cli:%s is not built; run tkt openwiki init"
        % config("plugins.openwiki.version"),
        "clone": "openwiki's working copy of the project is not made; run tkt openwiki init",
        "provisioning": "provisioning was cut short; run tkt openwiki init --provision to resume it",
        "empty": NUDGE,
    }.get(why, "")


def ready():
    """An exit, its reason on stderr, when a run that grows the wiki cannot start yet."""
    why = unready()
    if why:
        die(why, 3)


def openwiki(*args, mounts=(), **kw):
    """openwiki with these arguments in a fresh container, with any extra mounts; with keywords, captured as
    subprocess.run takes them."""
    tty = not kw and sys.stdin.isatty() and sys.stdout.isatty()
    log("openwiki").info("openwiki %s" % " ".join(args))
    return stack.run(
        "--rm", "--quiet-pull", *([] if tty else ["-T"]), *[x for m in mounts for x in ("-v", m)], "cli", *args, **kw
    )


def claude_plugin(folder=None):
    """A Claude Code plugin in folder, by default .tkt/openwiki/claude-plugin: OpenWiki's skill as the image has it."""
    folder = folder or PLUGIN
    done = stack.run("--rm", "--quiet-pull", "-T", "--entrypoint", "cat", "cli", SKILL, capture_output=True, text=True)
    if done.returncode:
        die("could not read OpenWiki's skill from its image: %s" % (done.stderr or done.stdout).strip())
    files = {
        ".claude-plugin/plugin.json": json.dumps(
            {
                "name": "openwiki",
                "version": str(config("plugins.openwiki.version")),
                "description": "OpenWiki's skill, for tkt openwiki",
            },
            indent=2,
        ),
        "skills/openwiki/SKILL.md": done.stdout,
    }
    for rel, text in files.items():
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text.rstrip() + "\n")


def prompt(step, focus, budget, path="", plan=None, pages=None):
    """The step's prompt, with the focus prompt after it when a focus is given, the path prompt when its new pages
    have a path, the plan prompt when there are plan-page fields to hand openwiki as written, then the named prompt
    when the step names its pages."""
    fields = {
        "root": WORKING_COPY,
        "focus": focus,
        "pages": budget,
        "path": path,
        "plan": json.dumps(plan or {}),
        "named": json.dumps(pages or []),
    }
    fields["seeding"] = str(config("plugins.openwiki.prompts.seeding") or "").format(**fields)
    text = str(
        config("plugins.openwiki.prompts.%s" % step) or die("plugins.openwiki.prompts.%s is not set" % step)
    ).format(**fields)
    for key, on in (("focus", focus), ("path", path), ("plan", plan), ("named", pages)):
        if on:
            text += " " + str(
                config("plugins.openwiki.prompts.%s" % key) or die("plugins.openwiki.prompts.%s is not set" % key)
            ).format(**fields)
    return text


# what of claude's json result the usage log keeps
KEPT = ("total_cost_usd", "duration_ms", "num_turns", "usage", "is_error", "subtype")


class Narrator:
    """Called with each line of claude's stream-json, it logs a line per tool call: openwiki's own steps as
    milestones, the rest as a heartbeat; result holds the closing result event once it comes."""

    ID_KEYS = ("pageId", "page", "path", "id", "slug", "title")

    def __init__(self):
        self.result, self.calls, self.pages, self.done, self.paths, self.writing = None, {}, 0, 0, {}, ""
        self.log = log("openwiki")

    def say(self, *words):
        self.log.info(" ".join(w for w in words if w))

    def __call__(self, line):
        try:
            event = json.loads(line)
        except ValueError:
            return self.log.debug(line)
        kind = event.get("type")
        if kind == "result":
            self.result = event
        elif kind in ("assistant", "user"):
            for part in (event.get("message") or {}).get("content") or []:
                if isinstance(part, dict) and part.get("type") == "tool_use":
                    self.calls[part.get("id")] = part.get("name", "")
                    self.called(part.get("name", ""), part.get("input") or {})
                elif isinstance(part, dict) and part.get("type") == "tool_result":
                    name = self.calls.get(part.get("tool_use_id"), "a tool")
                    if part.get("is_error"):
                        self.say(
                            "  refused:",
                            name.rsplit("__", 1)[-1].lower(),
                            str(part.get("content"))[:160].replace("\n", " "),
                        )
                    elif name.endswith("openwiki_next_page"):
                        found = re.search(r"/openwiki/[^\"'\s]+\.md", str(part.get("content")))
                        # once every planned page is in, next_page answers with no page job, which is no page to write
                        if found or not self.pages or self.done < self.pages:
                            self.writing = found.group(0) if found else ""
                            self.say(
                                "openwiki: writing page %d of %s" % (self.done + 1, self.pages or "?"), self.writing
                            )

    def called(self, name, given):
        short = name.rsplit("__", 1)[-1].replace("openwiki_", "")
        if short.lower() == "toolsearch":
            return self.log.debug("toolsearch %s" % self.what(given))
        if not name.startswith("mcp__openwiki__"):
            return self.say("  " + short.lower(), self.what(given))
        if short == "submit_plan":
            pages = [p for p in given.get("pages") or [] if isinstance(p, dict)]
            self.pages = len(pages)
            self.paths = {str(p.get("id")): p.get("path", "") for p in pages}
            return self.say("openwiki: plan of %d pages:" % self.pages, ", ".join(filter(None, self.paths.values())))
        if short == "submit_page":
            self.done += 1
            path = next((self.paths[str(v)] for v in given.values() if str(v) in self.paths), "") or self.writing
            return self.say("openwiki: page %d of %s submitted" % (self.done, self.pages or "?"), path)
        if short == "next_page":
            return
        self.say("openwiki: " + short.replace("_", " "), self.what(given))

    def what(self, given):
        """The few words that say what a tool call was about, paths shown from the working copy."""
        for key in ("file_path", "command", "pattern", "skill", "query") + self.ID_KEYS:
            if isinstance(given.get(key), str):
                text = given[key].replace(WORKING_COPY + "/", "")
                return (
                    text
                    + (
                        " in " + given["path"].replace(WORKING_COPY + "/", "")
                        if key == "pattern" and given.get("path")
                        else ""
                    )
                )[:160]
        return ""


def drive(step, dry, focus="", budget=0, path="", plan=None, pages=None):
    """A step run by the openwiki agent on its prompt, in the working copy unless dry, its answer printed and its usage logged
    and noted. Its exit code and cost."""
    from libtkt.harness.agent import Agent

    try:
        agent = Agent.named("openwiki")
    except Agent.Exception as e:
        die(str(e))
    text, fields = prompt(step, focus, budget, path, plan, pages), {"plugin": PLUGIN}
    if dry:
        print(agent.fill(agent.granted(agent.grants), text, fields=fields))
        return 0, 0.0
    log("openwiki").info(
        "claude starts: openwiki %s by the openwiki agent on %s, at most %ss" % (step, agent.model, agent.timeout)
    )
    events = Narrator()
    # the narrator says each tool call, so the runner's own start and exit records would only repeat it
    quiet = logging.getLogger("tkt.harness.agent")
    was = quiet.level
    quiet.setLevel(logging.WARNING)
    try:
        print(agent.run(text, cwd=WORKING_COPY, needs=agent.grants, fields=fields, heard=events))
        rc = 0
    except Agent.Exception as e:
        log("openwiki").error(str(e))
        rc = 1
    finally:
        quiet.setLevel(was)
    got = events.result
    if not got:
        return rc or 1, 0.0
    usage = dict({k: got.get(k) for k in KEPT}, step=step, focus=focus, model=agent.model)
    log("openwiki").debug("usage", extra={"data": usage})
    tokens, cost = got.get("usage") or {}, float(got.get("total_cost_usd") or 0)
    note(
        "claude ended%s: $%.2f, %d turns, %ds, %d pages submitted, %d in / %d cache read / %d out tokens"
        % (
            " with an error" if got.get("is_error") else "",
            cost,
            got.get("num_turns") or 0,
            (got.get("duration_ms") or 0) // 1000,
            events.done,
            tokens.get("input_tokens") or 0,
            tokens.get("cache_read_input_tokens") or 0,
            tokens.get("output_tokens") or 0,
        )
    )
    return rc or (1 if got.get("is_error") else 0), cost


def reachable():
    """An exit unless openwiki's MCP tool group answers an initialize on the hub, as the run's claude will call it."""
    import urllib.error
    import urllib.request

    url = Plugin["mcp"].group("openwiki")
    asked = urllib.request.Request(
        url,
        data=json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "tkt", "version": "0"},
                },
            }
        ).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
    )
    try:
        with urllib.request.urlopen(asked, timeout=10) as got:
            if b'"result"' in got.read(4096):
                return
            why = "no result in its answer"
    except urllib.error.HTTPError as e:
        why = "%s %s" % (e.code, e.read(200).decode(errors="replace").strip())
    except (urllib.error.URLError, OSError) as e:
        why = str(getattr(e, "reason", e))
    die("openwiki's MCP server is not reachable at %s (%s); tkt start brings it up" % (url, why), 3)


def run(step, dry, focus="", budget=0, path="", name="", plan=None, pages=None):
    """One run, generate or update, in the working copy made current, the wiki cache taken in before it and given back after it
    however it ends, one run at a time, the lock it holds saying which configured step and which job it is, if any; its exit
    code and cost."""
    if dry:
        return drive(step, dry, focus, budget, path, plan, pages)
    reachable()
    os.makedirs(WORKSPACE, exist_ok=True)
    with open(os.path.join(WORKSPACE, ".lock"), "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            die("another openwiki run is going in this project; wait for it to end", 3)
        lock.truncate(0)
        lock.write("%s\n%s" % (name, os.environ.get("TKT_JOB", "")))
        lock.flush()
        prepare()
        take_in()
        try:
            rc, cost = drive(step, dry, focus, budget, path, plan, pages)
        finally:
            give_back()
    if not rc and os.path.exists(os.path.join(WORKING_WIKI, RUN)):
        note("openwiki's run is still open (openwiki/.run.json), so it did not finish; the same command resumes it")
    if not dry:
        show()
    return rc, cost


def update_args(args):
    """The focus, page budget and dry flag update's options give; an exit for any other."""
    rest, focus, budget, dry = list(args), "", int(config("plugins.openwiki.focus_pages")), False
    while rest:
        a = rest.pop(0)
        if a == "-n":
            dry = True
        elif a == "--focus" and rest:
            focus = rest.pop(0)
        elif a == "--pages" and rest and rest[0].isdigit():
            budget = int(rest.pop(0))
        else:
            die(USAGE, 2)
    return focus, budget, dry


def loaded(name):
    """One of openwiki's json files in the wiki, or {} when it is missing or unreadable."""
    try:
        with open(os.path.join(WIKI, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def viz():
    """The visualizer's path on the hub: under the hub's services prefix, then this plugin's route."""
    return "/_%s/viz/" % (config("plugins.openwiki.route") or "/openwiki")


def running():
    """Whether a run holds the workspace's lock now, with the configured step and the job it says it is, each empty
    when it is neither."""
    if not os.path.isdir(WORKSPACE):
        return False, "", ""
    with open(os.path.join(WORKSPACE, ".lock"), "a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.seek(0)
            said = (lock.read().split("\n") + ["", ""])[:2]
            return True, said[0].strip(), said[1].strip()
    return False, "", ""


def status():
    """Where the index stands: the facts tkt derives (provisioned, whether a run is going, the blocker, the wiki's place in git, its pages and
    claims, the seed, each step's config beside the pages it found), and openwiki's own files as written."""
    claims = 0
    for _, _, files in os.walk(os.path.join(WIKI, ".claims")):
        claims += len(files)
    seeded = lambda folder: (
        len(os.listdir(os.path.join(SEED, folder))) if os.path.isdir(os.path.join(SEED, folder)) else 0
    )
    going, name, job = running()
    return {
        "metadata": {
            "provisioned": provisioned(),
            "running": going,
            "step": name,
            "job": job,
            "git": {"state": tracking(), "upstream": upstream_has_wiki(), "behind": behind()},
            "openwiki": {"last_update": loaded(".last-update.json") or None, "run": loaded(".run.json") or None},
            "proxy": {"viz": viz()},
            "blocked": blocker(),
        },
        "pages": len(wiki_pages()) if os.path.isdir(WIKI) else 0,
        "claim_files": claims,
        "seed": {
            "wiki": sum(len(f) for _, _, f in os.walk(os.path.join(SEED, WIKI_SEED))),
            "tickets": seeded(TICKET_SEED),
        },
        "steps": [
            {
                "name": s["name"],
                "config": s,
                "pages": have[s["name"]],
                "missing": missing(s, have[s["name"]]),
                "done": done(s, have[s["name"]]),
                "last": last.get(s["name"]),
            }
            for have, last in [(found(), runs())]
            for s in steps()
        ],
        "repair": {"notes": flagged(), "last": runs().get(REPAIR)},
    }


JOBS = os.path.join(ROOT, ".tkt", "jobs")
STEPPED = re.compile(r"^(\S+) \S+ +tkt\.openwiki: step (\S+), ")
ENDED = re.compile(
    r"tkt\.openwiki: claude ended( with an error)?: \$([\d.]+), (\d+) turns, (\d+)s, (\d+) pages submitted"
)


def runs():
    """Each step's latest run by step name, read from the logs of the jobs that ran Step: its job, when it began, the
    job's exit code or None while it runs, and the cost, turns, seconds and pages submitted its run noted at its end."""
    last = {}
    for job in sorted(os.listdir(JOBS)) if os.path.isdir(JOBS) else []:
        said = lambda name: (
            open(os.path.join(JOBS, job, name)).read() if os.path.isfile(os.path.join(JOBS, job, name)) else ""
        )
        if said("action").strip() != "openwiki-step":
            continue
        code, now = said("exit").strip(), None
        for line in said("log").splitlines():
            began, ended = STEPPED.match(line), ENDED.search(line)
            if began:
                now = last[began.group(2)] = {
                    "job": job,
                    "at": began.group(1),
                    "exit": int(code) if code.lstrip("-").isdigit() else None,
                }
            elif ended and now:
                now.update(
                    error=bool(ended.group(1)),
                    cost=float(ended.group(2)),
                    turns=int(ended.group(3)),
                    seconds=int(ended.group(4)),
                    submitted=int(ended.group(5)),
                )
    return last


def wiki_pages():
    """Each page of the wiki cache by its path under openwiki/, past its dot folders and the brief."""
    found = []
    for folder, dirs, files in os.walk(WIKI):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        found += [
            os.path.relpath(os.path.join(folder, f), WIKI).replace(os.sep, "/")
            for f in sorted(files)
            if f.endswith(".md")
        ]
    return [p for p in found if p != BRIEF]


# a step's own keys; the rest are openwiki's plan-page fields, handed to it as written
OWN = ("name", "path", "done", "pages", "enabled", "plan")


def steps():
    """The configured steps as written, each checked for a name, instructions, and a path or a done pattern."""
    out = config("plugins.openwiki.steps") or []
    for s in out:
        if (
            not isinstance(s, dict)
            or not s.get("name")
            or not s.get("instructions")
            or not isinstance(s["instructions"], list)
            or not (s.get("done") or s.get("path"))
            or (named(s) and not s.get("path"))
        ):
            die(
                "each of plugins.openwiki.steps needs a name, a list of instructions, and a path or a done pattern, and a path for a plan: %s"
                % json.dumps(s)
            )
    return out


def plan(s):
    """A step's openwiki plan-page fields: everything but its own keys."""
    return {k: v for k, v in s.items() if k not in OWN}


def named(s):
    """A step's plan as openwiki's plan pages: each name a page under the step's path, its fields as written. The plan
    may be absent, empty, one object of names or a list of them; an entry that is not one is skipped."""
    folder, given = (s.get("path") or "").strip("/"), s.get("plan") or []
    entries = [given] if isinstance(given, dict) else given if isinstance(given, list) else []
    return [
        dict(fields if isinstance(fields, dict) else {}, path="/openwiki/%s/%s.md" % (folder, name))
        for entry in entries
        if isinstance(entry, dict)
        for name, fields in entry.items()
        if name
    ]


def missing(s, have):
    """The pages a step's plan names that the wiki does not have yet."""
    return [p["path"][len("/openwiki/") :] for p in named(s) if p["path"][len("/openwiki/") :] not in have]


def done(s, have):
    """Whether a step is done: its done pattern finds a page, and every page its plan names is there."""
    return bool(have) and not missing(s, have)


def found():
    """The wiki's pages each step's done pattern finds, by step name."""
    have = wiki_pages() if os.path.isdir(WIKI) else []
    return {s["name"]: [p for p in have if fnmatch.fnmatch(p, pattern(s))] for s in steps()}


def pattern(s):
    """A step's done pattern: its own, else every page under its path."""
    return s.get("done") or s["path"].strip("/") + "/*"


NOTE = re.compile(r"<!--\s*openwiki:\s*(.*?)\s*-->", re.S)
REPAIR = "repair"


def flagged():
    """Each wiki page holding notes openwiki left for a fix, by its path under openwiki/, with the notes."""
    out = {}
    for p in wiki_pages() if os.path.isdir(WIKI) else []:
        with open(os.path.join(WIKI, p), errors="replace") as f:
            said = NOTE.findall(f.read())
        if said:
            out[p] = said
    return out


def repair(page, passed):
    """The repair step: a focused update over the pages holding openwiki's notes, or the one page given, each page a
    revision that does what its notes say; its exit code and cost."""
    notes = flagged()
    if page:
        notes = {page: notes[page]} if page in notes else die("%s holds no openwiki note" % page, 2)
    if not notes:
        note("no page holds an openwiki note")
        return 0, 0.0
    told = "; ".join("/openwiki/%s: %s" % (p, " | ".join(n)) for p, n in notes.items())
    focus = str(config("plugins.openwiki.prompts.repair") or die("plugins.openwiki.prompts.repair is not set"))
    own = ["--focus", focus.format(notes=told), "--pages", str(len(notes))]
    focus, budget, dry = update_args(own + passed)
    note("step %s, %d noted page%s, at most %d pages" % (REPAIR, len(notes), "" if len(notes) == 1 else "s", budget))
    pages = [{"path": "/openwiki/" + p} for p in notes]
    return run("update", dry, focus, budget, "", REPAIR, None, pages)


def step(args):
    """One step run as a focused update, args after the step's own options so they win: the step named, done or not,
    else a pending one at random; with --all, each pending step in turn until none is or the cost reaches --max-cost.
    The repair step, named, fixes what openwiki's notes say, on every page holding one or the one --page names."""
    rest, every, cap, name = list(args), False, float(config("plugins.openwiki.max_cost")), ""
    passed, page = [], os.environ.get("TKT_CTX_page", "")
    while rest:
        a = rest.pop(0)
        if a == "--all":
            every = True
        elif a == "--page" and rest:
            page = rest.pop(0)
        elif a == "--max-cost" and rest:
            try:
                cap = float(rest.pop(0))
            except ValueError:
                die(USAGE, 2)
        elif a in ("--focus", "--pages") and rest:
            passed += [a, rest.pop(0)]
        elif not a.startswith("-") and not name:
            name = a
        else:
            passed.append(a)
    if name and every:
        die(USAGE, 2)
    # a job started from the page names its step in its context
    name = name or ("" if every else os.environ.get("TKT_CTX_step", ""))
    ready()
    if name == REPAIR:
        return repair(page, passed)[0]
    spent, ran = 0.0, set()
    while True:
        if name:
            pending = [s for s in steps() if s["name"] == name and name not in ran] or (
                [] if ran else die("no step named %s; tkt openwiki steps lists them" % name, 2)
            )
        else:
            have = found()
            pending = [s for s in steps() if not done(s, have[s["name"]]) and s["name"] not in ran]
        if not pending:
            note("no step is pending" if not ran else "no step left to run")
            return 0
        if spent >= cap:
            note(
                "stopped at $%.2f of a $%.2f cap, %d step%s pending"
                % (spent, cap, len(pending), "" if len(pending) == 1 else "s")
            )
            return 0
        s = pending[0] if every else random.choice(pending)
        own = ["--focus", " ".join(s["instructions"])] + (["--pages", str(s["pages"])] if s.get("pages") else [])
        focus, budget, dry = update_args(own + passed)
        budget = max(budget, len(named(s)))
        why = (
            "as named"
            if name
            else (
                "next of %d pending, $%.2f of $%.2f spent" % (len(pending), spent, cap)
                if every
                else "picked at random from %d pending" % len(pending)
            )
        )
        note("step %s, %s: %s, at most %d pages" % (s["name"], why, focus, budget))
        rc, cost = run("update", dry, focus, budget, (s.get("path") or "").strip("/"), s["name"], plan(s), named(s))
        spent += cost
        ran.add(s["name"])
        if rc or not every:
            return rc


def chosen(page, picks):
    """Whether a wiki page is among picks: a name, or a prefix ending in a slash."""
    return any(page == p or (p.endswith("/") and page.startswith(p)) for p in picks)


def seed(dry):
    """The tracker's own text drawn into .tkt/openwiki/seed as markdown, for openwiki to read as the project's: the
    wiki pages plugins.openwiki.seed.pages picks under tkt_wiki, and tickets' descriptions under tkt_tickets: those
    the seed or the wiki's claims already hold, topped up at random to plugins.openwiki.seed.tickets. Every run draws it
    again, so it follows the tracker while the tickets it cites stay put; the files written."""
    conf = config("plugins.openwiki.seed") or {}
    names = [p["page"] for p in json.loads(tkt("wiki", "list", "-f", "json") or "[]")]
    files = {}
    for page in names:
        if chosen(page, conf.get("pages") or []):
            files["%s/%s.md" % (WIKI_SEED, page)] = tkt("wiki", "show", page)
    cols = "select tkt_uuid as id, coalesce(title,'') as title, description from ticket where "
    held = kept_tickets()
    rows = (
        json.loads(tkt("sql", "--json", cols + " or ".join("tkt_uuid like '%s%%'" % t for t in held)) or "[]")
        if held
        else []
    )
    more = max(int(conf.get("tickets") or 0) - len(rows), 0)
    if more:
        rows += json.loads(
            tkt(
                "sql",
                "--json",
                cols
                + "length(coalesce(description,'')) >= %d %s order by random() limit %d"
                % (int(conf.get("min_size") or 300), "".join(" and tkt_uuid not like '%s%%'" % t for t in held), more),
            )
            or "[]"
        )
    for row in rows:
        files["%s/%s.md" % (TICKET_SEED, row["id"][:10])] = "# %s\n\n%s" % (row["title"], row["description"])
    if dry:
        return sorted(files)
    for folder in (WIKI_SEED, TICKET_SEED):
        if os.path.isdir(os.path.join(SEED, folder)):
            shutil.rmtree(os.path.join(SEED, folder))
    for rel, text in files.items():
        add(rel, text)
    return sorted(files)


def kept_tickets():
    """The ticket ids the seed holds now or the wiki's claims cite, which a new draw keeps."""
    held = set()
    if os.path.isdir(os.path.join(SEED, TICKET_SEED)):
        held.update(f[:-3] for f in os.listdir(os.path.join(SEED, TICKET_SEED)) if f.endswith(".md"))
    for top, _, found in os.walk(os.path.join(WIKI, ".claims")):
        for name in found:
            with open(os.path.join(top, name), errors="replace") as f:
                held.update(re.findall(TICKET_SEED + r"/([0-9a-f]{10})", f.read()))
    return sorted(t for t in held if re.fullmatch(r"[0-9a-f]{10}", t))


def mirror():
    """Each folder of the seed copied into the working copy under its own name, over what was there."""
    for name in sorted(os.listdir(SEED)) if os.path.isdir(SEED) else []:
        src, dst = os.path.join(SEED, name), os.path.join(WORKING_COPY, name)
        if not os.path.isdir(src):
            continue
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)


def add(name, text):
    """One markdown file laid into the seed under name, .md added when missing; its path from the project root."""
    rel = os.path.normpath(name if name.endswith(".md") else name + ".md")
    if rel.startswith("..") or os.path.isabs(rel) or os.sep not in rel:
        die("not a name in a folder inside the seed, such as %s/<page>: %s" % (WIKI_SEED, name), 2)
    path = os.path.join(SEED, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text.rstrip() + "\n")
    return os.path.relpath(path, ROOT)


def main(args):
    if not args or args[0] in ("help", "-h", "--help"):
        print(json.dumps(HELP) if args else USAGE)
        return 0
    if args[0] == "init":
        if args[1:] not in ([], ["--build"], ["--provision"], ["--provision", "-n"], ["-n", "--provision"]):
            die(USAGE, 2)
        if "--provision" in args:
            dry = "-n" in args
            if not dry:
                if blocker() not in ("", "empty", "provisioning"):
                    die(unready(), 3)
            rc = run("generate", dry)[0]
            if rc or dry:
                return rc
            if provisioned():
                note(
                    "provisioned: a first, partial load of %d pages; grow it with tkt openwiki step (tkt openwiki steps lists what is left), and see it at http://localhost:%s%s"
                    % (len(wiki_pages()), Plugin["hub"].port, viz())
                )
            return rc
        if not shutil.which("docker"):
            note("docker is not on PATH, so openwiki is not set up")
            return 0
        rc = stack.build("--quiet", "cli") or stack.pull("--quiet", "web")
        if rc or args[1:]:
            return rc
        if os.path.isdir(os.path.join(ROOT, ".git")):
            prepare()
        show()
        if unready():
            note(unready())
        elif provisioned():
            late = behind()
            note("the wiki has %d pages%s" % (len(wiki_pages()), ", %d commits behind" % late if late else ""))
        if share():
            note(share())
        return rc
    if args[0] == "purge":
        if args[1:]:
            die(USAGE, 2)
        dest = purge()
        note("moved .tkt/openwiki to %s; run tkt openwiki init to start again" % dest if dest else "nothing to purge")
        return 0
    if args[0] in ("up", "down", "ps"):
        if args[1:]:
            die(USAGE, 2)
        if args[0] == "up":
            show()
            return stack.up("--no-color", "web")
        return stack(args[0])
    if args[0] == "--":
        prepare()
        return openwiki(*args[1:])
    if args[0] == "add":
        if len(args) != 2:
            die(USAGE, 2)
        text = sys.stdin.read()
        if not os.path.isdir(SEED):
            seed(False)
        print(add(args[1], text))
        return 0
    if args[0] == "seed":
        if args[1:] not in ([], ["-n"]):
            die(USAGE, 2)
        print("\n".join(seed(bool(args[1:]))))
        if not args[1:] and os.path.isdir(os.path.join(WORKING_COPY, ".git")):
            mirror()
        return 0
    if args[0] == "status":
        if args[1:] not in ([], ["--json"]):
            die(USAGE, 2)
        got = status()
        if args[1:]:
            print(json.dumps(got))
            return 0
        for key, value in got.items():
            print("%-12s %s" % (key, json.dumps(value) if isinstance(value, (dict, list)) else value))
        return 0
    if args[0] == "steps":
        if args[1:]:
            die(USAGE, 2)
        if unready():
            note(unready())
        have = found()
        for s in steps():
            gaps = missing(s, have[s["name"]])
            print(
                "%-8s %-28s %s%s"
                % (
                    "done" if done(s, have[s["name"]]) else "pending",
                    s["name"],
                    ", ".join(have[s["name"]]) or pattern(s),
                    "; missing " + ", ".join(gaps) if gaps else "",
                )
            )
        notes = flagged()
        print("%-8s %-28s %s" % ("pending" if notes else "done", REPAIR, ", ".join(notes) or "no openwiki notes"))
        return 0
    if args[0] == "step":
        return step(args[1:])
    if args[0] == "update":
        focus, budget, dry = update_args(args[1:])
        ready()
        return run("update", dry, focus, budget)[0]
    die(USAGE, 2)


sys.exit(main(sys.argv[1:]))
