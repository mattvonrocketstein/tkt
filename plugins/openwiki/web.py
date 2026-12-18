"""The openwiki plugin's page, urn:tkt:plugin:openwiki: where the index stands, what to run next, and the visualizer."""

import json
import os
import re
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt import config, tkt, ui
from libtkt.views import home, serve

app = Microdot()
HTML = {"Content-Type": "text/html; charset=utf-8"}


UPSTREAM = "https://github.com/langchain-ai/openwiki"
DOCS = "https://docs.langchain.com/oss/openwiki/overview"
OUT_ICON = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-1px;margin-left:2px"><path d="M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6"/><path d="M11 13l9 -9"/><path d="M15 4h5v5"/></svg>'


def row(label, value, where=()):
    """A fact of the index: its name, what it is now, and where to ask for it, each a command, a file or an address."""
    return "<tr><th>%s</th><td>%s</td><td class='tkt-card-meta'>%s</td></tr>" % (esc(label), value, "<br>".join(where))


def cli(text):
    return "<code>%s</code>" % esc(text)


def out(href, text):
    """A link that leaves tkt, marked with the external-link icon."""
    return '<a href="%s" target="_blank" rel="noopener">%s%s</a>' % (esc(href), esc(text), OUT_ICON)


def when(stamp):
    return '<time class="tkt-ago" datetime="%s">%s</time>' % (esc(stamp), esc(stamp)) if stamp else ""


BLOCKED = {
    "repo": "OpenWiki needs the tracker at a git repository's root",
    "docker": "OpenWiki runs in docker, which is not on PATH",
    "image": "OpenWiki's image is not built; run tkt openwiki init",
    "clone": "OpenWiki's working copy of the project is not made; run tkt openwiki init",
    "provisioning": "Provisioning was cut short; <b>Provision</b> above resumes it",
    "empty": "The wiki is not provisioned yet; <b>Provision</b> above writes it in one long first run, its log in a console toast",
    "pull": "The wiki is not here, but git has it; git pull brings it, with no run needed",
}
SHARE = {
    "untracked": "The wiki changed; commit .tkt/openwiki/wiki to share it, and keep to one person running steps, since the cache does not merge",
    "modified": "The wiki changed; commit .tkt/openwiki/wiki to share it, and keep to one person running steps, since the cache does not merge",
    "ignored": "To share the wiki so others need not run it, commit .tkt/openwiki/wiki: in the project's .gitignore, put .tkt/* and !.tkt/openwiki/ in place of .tkt/",
}


def nudge(got):
    """What to run next, said from the blocker and the wiki's place in git."""
    say = lambda text: "<p class='tkt-openwiki-nudge'>%s.</p>" % text
    git = got["metadata"]["git"]
    if got["metadata"]["provisioned"]:
        left = [s["name"] for s in pending(got)]
        grow = (
            "<p>The index is a partial load. Grow it with <b>Step</b>, which runs %s.</p>" % esc(", ".join(left))
            if left
            else ""
        )
        return grow + (say(esc(SHARE[git["state"]])) if git["state"] in SHARE else "")
    why = got["metadata"]["blocked"]
    if why == "empty" and (git["state"] == "committed" or git["upstream"]):
        why = "pull"
    return say(BLOCKED.get(why, esc(why)))


ICONS = "https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline"
MCP_FILES = re.sub(r"/openwiki$", "/mcp", os.environ.get("SCRIPT_NAME") or "")
FOLLOW = (
    '<script defer src="%s/ui.js"></script>\n<script defer src="%s/mcp-browser.js"></script>\n<script defer src="%s/openwiki.js"></script>\n'
    % (esc(MCP_FILES), esc(MCP_FILES), esc(os.environ.get("SCRIPT_NAME") or ""))
)


def step_tip(got):
    """What Step runs: one of the pending steps, each listed with its focus and how many pages it may plan."""
    left = pending(got)
    if not left:
        return "Step: every configured step is done; add steps under plugins.openwiki.steps to grow the wiki further"
    short = lambda f: f if len(f) <= 60 else f[:57].rstrip(" ,:") + "…"
    lines = [
        "%s: up to %d pages, new and revised, on %s" % (s["name"], budget(s), short(" ".join(s["instructions"])))
        for s in left
    ]
    return "Step runs one of the %d pending steps, picked at random:\n%s" % (len(left), "\n".join(lines))


def pending(got):
    """The configs of the steps that found no page."""
    return [s["config"] for s in got["steps"] if not s["done"]]


def budget(step):
    """How many pages a step may plan: its own, else the plugin's default."""
    return int(step.get("pages") or config("plugins.openwiki.focus_pages"))


GOING = "A run is going; one runs at a time, so this waits for it to end"
DIM = (
    "<style>\n.tkt-openwiki-run:disabled { opacity: 0.15; cursor: default; animation: none; }\n"
    ".tkt-openwiki-going { display: inline-flex; align-items: center; gap: 6px; color: var(--tkt-logo-lamp); animation: tkt-busy-lamp 1.8s ease-in-out infinite; }\n"
    ".tkt-openwiki-going svg { width: 16px; height: 16px; animation: tkt-openwiki-spin 1.1s linear infinite; }\n"
    "@keyframes tkt-openwiki-spin { to { transform: rotate(360deg); } }\n"
    ".tkt-openwiki-held { display: flex; align-items: center; gap: 8px; margin: 10px 0; padding: 8px 12px; border: 1px solid var(--tkt-status-bad, #bf616a); border-radius: 6px; font-weight: 600; }\n"
    ".tkt-openwiki-held > svg { flex: none; color: var(--tkt-status-bad, #bf616a); }\n"
    ".tkt-openwiki-sum { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin: 4px 0 10px; }\n"
    ".tkt-openwiki-sum progress { width: 120px; height: 6px; accent-color: var(--tkt-status-ok, #a3be8c); }\n"
    ".tkt-openwiki-steps :is(td, th) { vertical-align: top; padding-top: 8px; padding-bottom: 8px; text-align: left; }\n"
    ".tkt-openwiki-steps tbody th { white-space: nowrap; }\n"
    ".tkt-openwiki-steps tbody th .tkt-card-meta { font-weight: 400; }\n"
    ".tkt-openwiki-steps tbody tr:hover { background: color-mix(in srgb, currentColor 4%, transparent); }\n"
    ".tkt-openwiki-pages { display: flex; flex-wrap: wrap; gap: 2px 10px; margin-top: 4px; font-size: .92em; }\n"
    ".tkt-openwiki-asof { margin-left: auto; }\n"
    ".tkt-openwiki-asof.is-stale { color: var(--tkt-status-bad, #bf616a); font-weight: 600; }\n"
    ".tkt-card.tkt-card-openwiki-viz { margin: 0; }\n"
    ".tkt-card.tkt-card-openwiki-viz > .tkt-card-body { padding: 0; }\n"
    ".tkt-openwiki-viz { height: max(480px, calc(100vh - 156px)); }\n"
    ".tkt-spa .tkt-openwiki-viz { height: 100%; }\n"
    ".tkt-spa .tkt-tab-panel[data-tab='viz'] { overflow: hidden; }\n"
    ".tkt-spa .tkt-tab-panel:not([data-tab='viz']) { padding: 0 8px; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc { --tkt-newspaper-w: 15rem; --tkt-newspaper-gap: 28px; }\n"
    ".tkt-openwiki-toc-chapter { margin: 0 0 10px; }\n"
    ".tkt-openwiki-toc-chapter .tkt-openwiki-toc-chapter { margin: 2px 0 0 1rem; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-graph-page { display: block; padding: 0 0 0 1rem; max-width: none; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-openwiki-toc-head { display: block; padding-left: 0; font-weight: 700; color: var(--tkt-graph-heading); }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-graph-page.is-on { color: var(--tkt-graph-select); }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc.tkt-newspaper .tkt-graph-page:not(#tkt-none) { display: inline-flex; align-items: center; max-width: 100%; box-sizing: border-box; padding: 0; margin-right: .8em; white-space: nowrap; overflow: hidden; line-height: 1.5; vertical-align: top; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc.tkt-newspaper .tkt-graph-page.tkt-openwiki-toc-head:not(#tkt-none) { display: flex; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-graph-page .tkt-graph-swatch { flex: none; align-self: center; width: 8px; height: 8px; margin-right: 5px; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-graph-page > .tkt-ref-chip { min-width: 0; overflow: hidden; }\n"
    ".tkt-openwiki-viz .tkt-openwiki-toc .tkt-graph-page > .tkt-ref-chip > .tkt-ref-leaf { min-width: 0; overflow: hidden; text-overflow: ellipsis; }\n"
    ".tkt-openwiki-config { white-space: nowrap; }\n"
    ".tkt-openwiki-promptbtn[aria-expanded=true] { color: var(--tkt-accent, currentColor); }\n"
    ".tkt-openwiki-steps tr.tkt-openwiki-prompt td { padding-top: 0; white-space: pre-wrap; }\n"
    ".tkt-openwiki-steps tr.tkt-openwiki-prompt[hidden] { display: none; }\n"
    ".tkt-openwiki-mapped-head { display: flex; align-items: center; gap: 4px; white-space: nowrap; }\n"
    ".tkt-openwiki-listbtn[aria-expanded=true] { color: var(--tkt-accent, currentColor); }\n"
    ".tkt-openwiki-mapped .tkt-openwiki-pages { flex-direction: column; }\n"
    ".tkt-openwiki-mapped .tkt-openwiki-pages[hidden] { display: none; }\n"
    ".tkt-openwiki-gap { opacity: .55; font-style: italic; }\n"
    "</style>\n"
)
ALERT = '<path d="M12 9v4"/><path d="M10.363 3.591l-8.106 13.534a1.914 1.914 0 0 0 1.636 2.871h16.214a1.914 1.914 0 0 0 1.636 -2.87l-8.106 -13.536a1.914 1.914 0 0 0 -3.274 0z"/><path d="M12 16h.01"/>'
HELD = (
    '<p class="tkt-openwiki-held" role="status">%s>%s</svg><span>Steps are disabled until <span class="tkt-openwiki-held-who">%%s</span> is done.</span></p>\n'
    % (ui.SVG, ALERT)
)


def job_chip(job, home, state="running"):
    """A job as ui's job chip, which ui.js builds from the json; the link inside shows where it is missing."""
    href = "%s/jobs/job/%s" % (home, job)
    data = {
        "id": job,
        "state": state,
        "href": href,
        "action": "openwiki-step",
        "plugin": "openwiki",
        "kind": "command",
        "label": True,
    }
    return '<span class="tkt-job-chip" data-job="%s"><a href="%s">%s</a></span>' % (
        esc(json.dumps(data)),
        esc(href),
        esc(job),
    )


def held_notice(got, home):
    """The notice over the page while a run holds the lock, naming its step and its job where the run said them; and
    the same notice unfilled, for the script to show when a run starts from this page."""
    meta = got["metadata"]
    blank = '<template class="tkt-openwiki-held-mark" data-tkt-spa-keep>%s</template>\n' % (HELD % "")
    return blank + '<div class="tkt-openwiki-held-slot" data-tkt-spa-keep>%s</div>\n' % held_now(meta, home)


def held_now(meta, home):
    """The notice itself, empty when no run holds the lock."""
    if not meta["running"]:
        return ""
    step = "step <b>%s</b>" % esc(meta["step"]) if meta["step"] else "the run going now"
    return HELD % (step + (" " + job_chip(meta["job"], home) if meta["job"] else ""))


GOING_MARK = '<span class="tkt-openwiki-going">%s><path d="M12 3a9 9 0 1 0 9 9"/></svg>running</span>' % ui.SVG


def off(got):
    """The attribute that disables a run button while a run holds the lock."""
    return " disabled" if got["metadata"]["running"] else ""


def held(got, tip):
    """A run button's tip, or why it is disabled while a run holds the lock."""
    return GOING if got["metadata"]["running"] else tip


def buttons(got, home):
    """The submenu: Provision until the index is provisioned, Step after, each a job followed in a console toast."""
    if got["metadata"]["provisioned"]:
        shown = [("openwiki-step", "Step", "refresh", step_tip(got))]
    else:
        shown = [
            (
                "openwiki-provision",
                "Provision",
                "player-play",
                "Provision: one long first run that writes the wiki from scratch, its log in a console toast",
            )
        ]
    made = "".join(
        '<button type="button" class="label tkt-subicon tkt-openwiki-run" data-action="%s" data-home="%s" data-label="%s" title="%s"%s>'
        '<img class="tkt-action-icon" src="%s/%s.svg" alt="" width="16" height="16"><span>%s</span></button>'
        % (a, esc(home), l, esc(held(got, tip)), off(got), ICONS, i, l)
        for a, l, i, tip in shown
    )
    back = (
        '<a class="label tkt-subicon" href="%s/ext/tkt/plugin/project" title="Project: the project as a whole">'
        '<img class="tkt-action-icon" src="%s/folder.svg" alt="" width="16" height="16"><span>Project</span></a>'
        % (esc(home), ICONS)
    )
    return '<div class="submenu">%s%s</div>\n' % (back, made)


GRAPH = '<path d="M6 18m-2 0a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M18 6m-2 0a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M18 18m-2 0a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M8 18h8"/><path d="M18 8v8"/><path d="M7.5 16.5l9 -9"/>'
OUT = '<path d="M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6"/><path d="M11 13l9 -9"/><path d="M15 4h5v5"/>'


TABS = [
    {
        "key": "viz",
        "label": "Visualizer",
        "tip": "The wiki as a graph of its pages beside a reader; click a node or a page in the list to read it",
    },
    {
        "key": "steps",
        "label": "Steps",
        "tip": "The configured steps, each with its pages so far and its latest run, kept current with the backend, and a button that runs that one step",
    },
    {
        "key": "meta",
        "label": "Metadata",
        "tip": "Where the index stands: its pages and claims, the last update, any open run, the seed and the steps",
    },
    {
        "key": "mcp",
        "label": "MCP",
        "tip": "OpenWiki's MCP tools as the project's gateway serves them; Right on a tool shows its schema",
    },
]


PLAY = '<path d="M7 4v16l13 -8z"/>'
LIST = '<path d="M9 6l11 0"/><path d="M9 12l11 0"/><path d="M9 18l11 0"/><path d="M5 6l0 .01"/><path d="M5 12l0 .01"/><path d="M5 18l0 .01"/>'


PROMPT_ICON = '<path d="M5 7l5 5l-5 5"/><path d="M12 19l7 0"/>'
GEARS = (
    '<path d="M10.325 4.317c.426 -1.756 2.924 -1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543 -.94 3.31 .826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572'
    "c1.756 .426 1.756 2.924 0 3.35a1.724 1.724 0 0 0 -1.066 2.573c.94 1.543 -.826 3.31 -2.37 2.37a1.724 1.724 0 0 0 -2.572 1.065"
    "c-.426 1.756 -2.924 1.756 -3.35 0a1.724 1.724 0 0 0 -2.573 -1.066c-1.543 .94 -3.31 -.826 -2.37 -2.37a1.724 1.724 0 0 0 -1.065 -2.572"
    'c-1.756 -.426 -1.756 -2.924 0 -3.35a1.724 1.724 0 0 0 1.066 -2.573c-.94 -1.543 .826 -3.31 2.37 -2.37c1 .608 2.296 .07 2.572 -1.065z"/>'
    '<path d="M9 12a3 3 0 1 0 6 0a3 3 0 0 0 -6 0"/>'
)
ROOT = os.path.dirname(os.path.abspath(os.environ.get("TKT_DB") or "."))
DEFAULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tkt.json")


def focus_at(name):
    """Where a step's focus is written: the project's file when it sets the steps, else the plugin's own, as a path from
    the tracker's folder and the line of the step's instructions; empty when neither is under that folder."""
    project = os.path.join(ROOT, ".tkt", "tkt.json")
    try:
        with open(project) as f:
            own = ((json.load(f).get("plugins") or {}).get("openwiki") or {}).get("steps")
    except (OSError, ValueError):
        own = None
    path = project if own else DEFAULTS
    try:
        with open(path) as f:
            lines = f.read().split("\n")
    except OSError:
        return "", 0
    named = '"name": "%s"' % name
    at = next((i for i, t in enumerate(lines) if named in t), -1)
    if at < 0:
        return "", 0
    told = next((i for i in range(at, min(at + 8, len(lines))) if '"instructions"' in lines[i]), at)
    rel = os.path.relpath(path, ROOT)
    return ("", 0) if rel.startswith("..") else (rel, told + 2 if told != at else at + 1)


def badge(kind, text, tip=""):
    return '<span class="tkt-badge is-%s"%s>%s</span>' % (kind, ' title="%s"' % esc(tip) if tip else "", esc(text))


def span(s):
    """Seconds as 40s, 8m or 1h 3m."""
    return "%ds" % s if s < 60 else "%dm" % (s // 60) if s < 3600 else "%dh %dm" % (s // 3600, s % 3600 // 60)


def where(s):
    """A step's done pattern: its own, else every page under its path."""
    return s.get("done") or s["path"].strip("/") + "/*"


def page_link(path, folder):
    """A wiki page as a link that reads it in the visualizer, named by its path under its step's folder."""
    from libtkt.openwiki import Page

    at = path[:-3] if path.endswith(".md") else path
    short = at[len(folder) + 1 :] if folder and at.startswith(folder + "/") else at
    return (
        '<a class="tkt-openwiki-page" href="#viz" data-id="%s" data-urn="%s" title="Read %s in the visualizer">%s</a>'
        % (esc(at), esc(str(Page("openwiki", at))), esc(path), esc(short))
    )


def last_run(s, home, meta):
    """A step's latest run: its job, how it ended and what it cost."""
    last = s.get("last")
    if not last:
        return '<span class="tkt-card-meta">no run in the jobs kept</span>'
    going = meta["running"] and meta["job"] == last["job"]
    state = "exit %d" % last["exit"] if last["exit"] is not None else "running" if going else "died"
    said = [job_chip(last["job"], home, state)]
    if last["exit"] or last.get("error"):
        said.append(badge("bad", "failed", "The run ended with an error; its job's log says why"))
    elif state == "died":
        said.append(badge("bad", "died", "The job left no exit code and no run holds the lock"))
    if "cost" in last:
        said.append(
            '<span class="tkt-card-meta">$%.2f · %d turns · %s · %d page%s submitted</span>'
            % (
                last["cost"],
                last["turns"],
                span(last["seconds"]),
                last["submitted"],
                "" if last["submitted"] == 1 else "s",
            )
        )
    return "<br>".join(said)


def mapped(pages, missing, folder, badged=True):
    """A step's pages as a drop-down: its count, with the plan's missing pages beside it, opening onto links that read each
    in the visualizer."""
    count = "%d page%s" % (len(pages), "" if len(pages) == 1 else "s")
    head = badge("ok" if not missing else "idle", count) if badged else '<span class="tkt-card-meta">%s</span>' % count
    gaps = (
        '<span class="tkt-card-meta" title="Pages the plan names that the wiki does not have yet: %s"> · %d missing</span>'
        % (esc(", ".join(missing)), len(missing))
        if missing
        else ""
    )
    links = "".join(page_link(p, folder) for p in pages) + "".join(
        '<span class="tkt-openwiki-gap" data-id="%s" title="Named by the plan, not written yet">%s</span>'
        % (esc(p[:-3] if p.endswith(".md") else p), esc(p[len(folder) + 1 : -3] if folder and p.startswith(folder + "/") else p))
        for p in missing
    )
    toggle = (
        '<button type="button" class="tkt-ui-iconbtn tkt-openwiki-listbtn" title="Show Page-List" aria-expanded="false">%s>%s</svg></button>'
        % (ui.SVG, LIST)
    )
    return (
        "<div class='tkt-openwiki-mapped'><div class='tkt-openwiki-mapped-head'>%s%s%s</div><div class='tkt-openwiki-pages' hidden>%s</div></div>"
        % (
            head,
            gaps,
            toggle,
            links,
        )
    )


def steps_table(got, home):
    """The configured steps as a table: each with a button that runs it alone, where its pages go, its pages so far,
    its latest run and its focus, under a line that counts them and says where else to ask."""
    meta = got["metadata"]

    def line(s):
        name, conf, pages, last = s["name"], s["config"], s["pages"], s.get("last") or {}
        tip = "Run the %s step as a job: up to %d pages, new and revised. From a shell: tkt openwiki step %s" % (
            name,
            budget(conf),
            name,
        )
        play = (
            '<button type="button" class="tkt-ui-iconbtn tkt-openwiki-run" data-action="openwiki-step" data-step="%s" data-home="%s" data-label="Step %s" title="%s"%s>%s>%s</svg></button>'
            % (esc(name), esc(home), esc(name), esc(held(got, tip)), off(got), ui.SVG, PLAY)
        )
        folder = (conf.get("path") or "").strip("/")
        if pages:
            state = mapped(pages, s["missing"], folder)
        elif last.get("submitted"):
            state = badge(
                "bad",
                "no pages match",
                "Its latest run submitted %d pages, but none of the wiki's pages matches %s"
                % (last["submitted"], where(conf)),
            ) + '<div class="tkt-card-meta">%d submitted, none under %s</div>' % (last["submitted"], cli(where(conf)))
        else:
            state = badge("idle", "no pages yet")
        if meta["running"] and meta["step"] == name:
            state = GOING_MARK + (mapped(pages, s["missing"], folder, badged=False) if pages else "")
        text = "\n\n".join(conf["instructions"])
        view = (
            '<button type="button" class="tkt-ui-iconbtn tkt-openwiki-promptbtn" title="View Prompt" aria-expanded="false">%s>%s</svg></button>'
            % (ui.SVG, PROMPT_ICON)
        )
        rel, at = focus_at(name)
        edit = (
            '<a class="tkt-ui-iconbtn tkt-openwiki-edit" href="%s/symbolist/%s#L%d" title="Edit the focus: %s line %d">%s>%s</svg></a>'
            % (esc(home), esc(rel), at, esc(rel), at, ui.SVG, GEARS)
            if rel
            else ""
        )
        into = (
            '<div class="tkt-card-meta" title="The pages counted as this step\'s, and how many one run may plan">%s · up to %d a run</div>'
            % (cli(where(conf)), budget(conf))
        )
        return (
            "<tr data-step='%s'><td>%s</td><th>%s%s</th><td class='tkt-openwiki-now'>%s</td><td>%s</td><td class='tkt-openwiki-config'>%s%s</td></tr>"
            "<tr class='tkt-openwiki-prompt' data-for='%s' hidden><td></td><td colspan='4' class='tkt-card-meta'>%s</td></tr>"
            % (esc(name), play, esc(name), into, state, last_run(s, home, meta), view, edit, esc(name), esc(text))
        )

    def repair_line(r):
        notes, last = r["notes"], r.get("last") or {}
        tip = (
            "Run the repair step as a job: revise the %d pages holding openwiki's notes as they say. From a shell: tkt openwiki step repair"
            % len(notes)
        )
        play = (
            '<button type="button" class="tkt-ui-iconbtn tkt-openwiki-run" data-action="openwiki-step" data-step="repair" data-home="%s" data-label="Step repair" title="%s"%s>%s>%s</svg></button>'
            % (esc(home), esc(held(got, tip)), off(got) if notes else " disabled", ui.SVG, PLAY)
        )
        fix = lambda p: (
            '<span class="tkt-openwiki-fix">%s<button type="button" class="tkt-ui-iconbtn tkt-openwiki-run" data-action="openwiki-step" data-step="repair" data-page="%s" data-home="%s" data-label="Repair %s" title="%s"%s>%s>%s</svg></button></span>'
            % (
                page_link(p, ""),
                esc(p),
                esc(home),
                esc(p),
                esc(
                    held(
                        got,
                        "Repair this page alone: %s. From a shell: tkt openwiki step repair --page %s"
                        % (" | ".join(notes[p]), p),
                    )
                ),
                off(got),
                ui.SVG,
                PLAY,
            )
        )
        count = "%d page%s noted" % (len(notes), "" if len(notes) == 1 else "s")
        toggle = (
            '<button type="button" class="tkt-ui-iconbtn tkt-openwiki-listbtn" title="Show Page-List" aria-expanded="false">%s>%s</svg></button>'
            % (ui.SVG, LIST)
        )
        state = (
            "<div class='tkt-openwiki-mapped'><div class='tkt-openwiki-mapped-head'>%s%s</div><div class='tkt-openwiki-pages' hidden>%s</div></div>"
            % (badge("bad", count), toggle, "".join(fix(p) for p in notes))
            if notes
            else badge("ok", "no notes")
        )
        if meta["running"] and meta["step"] == "repair":
            state = GOING_MARK
        into = (
            '<div class="tkt-card-meta" title="Pages holding an HTML comment that begins openwiki:; each page\'s own button repairs it alone">%s</div>'
            % cli("<!-- openwiki: … -->")
        )
        return (
            "<tr data-step='repair'><td>%s</td><th>repair%s</th><td class='tkt-openwiki-now'>%s</td><td>%s</td><td class='tkt-openwiki-config'></td></tr>"
            % (
                play,
                into,
                state,
                last_run({"last": last}, home, meta),
            )
        )

    steps = got["steps"]
    have = sum(1 for s in steps if s["done"])
    spent = sum((s.get("last") or {}).get("cost", 0) for s in steps)
    count = "<b>%d of %d</b> steps have pages" % (have, len(steps))
    going = (
        ", a run going" + (" on <b>%s</b>" % esc(meta["step"]) if meta["step"] else "")
        if meta["running"]
        else ", no run going"
    )
    asks = [
        "%d pages so far" % sum(len(s["pages"]) for s in steps),
        "$%.2f over each step's latest run" % spent,
        cli("tkt openwiki steps"),
        cli("plugins.openwiki.steps"),
        '<a href="%s/jobs">jobs</a>' % esc(home),
        '<a href="%s/live.json">live.json</a>' % esc(os.environ.get("SCRIPT_NAME") or ""),
    ]
    summary = (
        '<p class="tkt-openwiki-sum"><progress max="%d" value="%d" title="%d of %d steps have pages"></progress><span>%s%s</span><span class="tkt-card-meta">%s</span>'
        '<span class="tkt-card-meta tkt-openwiki-asof" title="When the backend last answered; it is asked every few seconds"></span></p>'
        % (len(steps) or 1, have, have, len(steps), count, going, " · ".join(asks))
    )
    head = "<tr><th></th><th>Step</th><th>Mapped</th><th>Latest Run</th><th>Config</th></tr>"
    mark = '<template class="tkt-openwiki-going-mark">%s</template>' % GOING_MARK
    return '%s<table class="tkt-openwiki-status tkt-openwiki-steps"><thead>%s</thead><tbody>%s</tbody></table>%s' % (
        summary,
        head,
        "".join(line(s) for s in steps) + repair_line(got.get("repair") or {"notes": {}}),
        mark,
    )


def viz_card(viz, index, steps, at=""):
    """The wiki's graph, its steps and the index's status as a card's tabs, the graph first, drawn by the graph plugin
    from the export's graph.json, reading the page at when given; on the card bar's right, the graph shown or hidden,
    and the graph on a page of its own."""
    src = viz + "graph.json"
    graph = (
        '<button type="button" class="tkt-ui-iconbtn tkt-mode-lamp tkt-on tkt-openwiki-graph" aria-pressed="true" title="Show or hide the graph">%s style="color:var(--tkt-logo-lamp)">%s</svg></button>'
        % (ui.SVG, GRAPH)
    )
    out = (
        '<a href="%s" target="_blank" class="tkt-ui-iconbtn tkt-openwiki-out" title="Open on a page of its own">%s>%s</svg></a>'
        % (esc("/graph" + src), ui.SVG, OUT)
    )
    ctl = '<span class="tkt-card-ctl tkt-openwiki-ctl">%s%s</span>' % (graph, out)
    from libtkt.openwiki import Page

    # the page read names the subtitle's urn, and the visualizer keeps it to what it reads
    named = " data-tkt-subtitle-urn='%s'" % esc(str(Page("openwiki", at))) if at else ""
    frame = "<div class='tkt-openwiki-viz' data-src='%s' data-page='%s'%s></div>\n" % (esc(src), esc(at), named)
    mcp = '<div class="tkt-openwiki-mcp" data-prefix="openwiki/" data-nav="tools"></div>'
    panels = (
        '<div class="tkt-tab-panel" data-tab="viz">%s</div><div class="tkt-tab-panel" data-tab="steps" hidden>%s</div>'
        '<div class="tkt-tab-panel" data-tab="meta" hidden>%s</div><div class="tkt-tab-panel" data-tab="mcp" hidden>%s</div>'
        % (frame, steps, index, mcp)
    )
    return ui.card("", panels, tabs=TABS, rhs=ctl, kind="tkt-card-openwiki-viz", controls=True)


WIKI_DIR = ".tkt/openwiki/wiki"


def status():
    return json.loads(tkt("openwiki", "status", "--json") or "{}")


def metadata(got, viz):
    """The index's facts as a table: each with what it is now and the command, file or address that answers it."""
    meta = got["metadata"]
    run, last, seed = meta["openwiki"]["run"], meta["openwiki"]["last_update"] or {}, got["seed"]
    plan = [p for p in ((run or {}).get("plan") or {}).get("pages") or [] if isinstance(p, dict)]
    api = (os.environ.get("SCRIPT_NAME") or "") + "/status.json"
    steps = got["steps"]
    rows = [
        row(
            "State",
            ("provisioned" if meta["provisioned"] else "not provisioned")
            + (": blocked by " + esc(meta["blocked"]) if meta["blocked"] else ""),
            [cli("tkt openwiki status"), '<a href="%s">status.json</a>' % esc(api)],
        ),
        row(
            "Pages",
            "%d pages, with %d claim files that hold the evidence behind them" % (got["pages"], got["claim_files"]),
            [cli(WIKI_DIR + "/"), cli(WIKI_DIR + "/.claims/"), '<a href="%sgraph.json">graph.json</a>' % esc(viz)],
        ),
        row(
            "Last update",
            "%s, %s, %s" % (esc(last.get("command", "")), esc(last.get("status", "")), when(last.get("updatedAt")))
            if last
            else "none yet",
            [cli(WIKI_DIR + "/.last-update.json")],
        ),
    ]
    if run:
        rows.append(
            row(
                "Open run",
                "%s, %s since %s: %d of %d planned pages complete; the same command resumes it"
                % (
                    esc(run.get("mode") or ""),
                    esc(run.get("phase") or ""),
                    when(run.get("startedAt")),
                    sum(1 for p in plan if p.get("status") == "complete"),
                    len(plan),
                ),
                [cli(".tkt/openwiki/checkout/openwiki/.run.json")],
            )
        )
    rows += [
        row(
            "Seed",
            "%d wiki pages and %d tickets of this tracker, drawn again before every run"
            % (seed.get("wiki", 0), seed.get("tickets", 0)),
            [cli(".tkt/openwiki/seed/"), cli("tkt openwiki seed -n")],
        ),
        row(
            "Steps",
            "<br>".join(
                "%s: %s"
                % (
                    esc(s["name"]),
                    "done, " + esc(", ".join(s["pages"]))
                    if s["done"]
                    else "pending, up to %d pages, new and revised" % budget(s["config"]),
                )
                for s in steps
            )
            or "none configured",
            [
                cli("tkt openwiki steps"),
                cli("plugins.openwiki.steps"),
                "cost cap $%.2f a Step" % float(config("plugins.openwiki.max_cost")),
            ],
        ),
        row(
            "OpenWiki",
            "%s, written by the openwiki agent on %s"
            % (esc(str(config("plugins.openwiki.version"))), esc(str(config("plugins.harness.agents.openwiki.model")))),
            [
                out(UPSTREAM, "upstream"),
                out(DOCS, "docs"),
                cli("plugins.openwiki.version"),
                cli("plugins.harness.agents.openwiki"),
            ],
        ),
        row(
            "Visualizer",
            '<a href="%s" target="_blank">%s</a>, OpenWiki\'s static export with tkt\'s skin, served by the openwiki service'
            % (esc(viz), esc(viz)),
            [cli("tkt services list"), cli(".tkt/openwiki.log"), cli("plugins.openwiki.visualizer")],
        ),
        row(
            "Usage",
            "each run's cost, turns, time and tokens, noted at the end of its job's log",
            ['<a href="%s/jobs">jobs</a>' % esc(home()), cli("tkt jobs list")],
        ),
    ]
    head = "<tr><th></th><th>Now</th><th>Ask</th></tr>"
    return '<table class="tkt-openwiki-status"><thead>%s</thead><tbody>%s</tbody></table>' % (head, "".join(rows))


@app.get("/status.json")
def status_json(request):
    return Response(json.dumps(status()), 200, {"Content-Type": "application/json"})


@app.get("/live.json")
def live_json(request):
    """What the page draws again as the backend changes: whether a run holds the lock, the steps tab and the notice."""
    got = status()
    meta = got["metadata"]
    said = {
        "running": meta["running"],
        "step": meta["step"],
        "job": meta["job"],
        "steps": steps_table(got, home()),
        "held": held_now(meta, home()),
    }
    return Response(json.dumps(said), 200, {"Content-Type": "application/json"})


@app.get("/")
def page(request):
    return drawn()


@app.get("/page/<path:at>")
def wiki_page(request, at):
    """A page of the wiki, its urn's own address: the visualizer reading it, the page's subtitle its urn. A json file
    asked for under it, as a page's topo.json, is none of its."""
    if at.endswith(".json"):
        return Response("", 404)
    return drawn(at.strip("/"))


def drawn(at=""):
    """The plugin's page, reading the wiki page at in the visualizer when given."""
    got = status()
    viz = got["metadata"]["proxy"]["viz"]
    body = nudge(got) + metadata(got, viz)
    shown = (
        viz_card(viz, body, '<div class="tkt-openwiki-live">%s</div>' % steps_table(got, home()), at)
        if got["metadata"]["provisioned"]
        else ui.card("Metadata", body)
    )
    page = "<div class='fossil-doc' data-title='OpenWiki'>\n%s%s%s%s</div>\n%s" % (
        DIM,
        buttons(got, home()),
        held_notice(got, home()),
        shown,
        FOLLOW,
    )
    return Response(page, 200, HTML)


serve(app)
