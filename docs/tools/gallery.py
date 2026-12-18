#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright"]
# ///
"""Regenerate the README's screenshot gallery, docs/img/shots/*.png.

Usage: docs/tools/gallery.py [--only=PREFIX] [--repo=URL] [OUT_DIR]. Seeds a throwaway tracker in a temp dir with demo
tickets, project actions, and a few finished jobs, serves it with the omnibus tkt on PATH and this checkout's plugins,
and shoots each page at 1280x860 in the theme it names. A second tracker, made with `tkt init --demo`, gives the kanban
shots. The dashboard shot is of the repo's own running server at --repo, default http://localhost:3333, which it only
reads. --only shoots just the names with that prefix.
Needs a playwright chromium (`uvx playwright install chromium`) and jq. Nothing outside the temp dir and OUT_DIR is
touched.
"""

import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# the omnibus is an actually portable executable, which a shell starts but a bare exec refuses
OMNI = ["sh", shutil.which("tkt")] if shutil.which("tkt") else None
# Python plugins (actions, kanban) need the omnibus's python and libtkt
TKT = OMNI or [str(ROOT / "tkt")]
ONLY = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), "")
REPO = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--repo=")), "http://localhost:3333").rstrip("/")
ARGS = [a for a in sys.argv[1:] if not a.startswith(("--only=", "--repo="))]
OUT = Path(ARGS[0]) if ARGS else ROOT / "docs/img/shots"
SIZE = {"width": 1280, "height": 860}
CARDS = {"console": "run(help)", "notebook": "say(fences)"}


def log(msg):
    print(f"gallery: {msg}", file=sys.stderr, flush=True)


PIKCHR = """Both the cli and the web ui write the same fossil ticket tables. Worth a picture in the README:

```pikchr
C: box "tkt cli" rad 8px fit
arrow
D: cylinder "ticket" "ticketchng" fit
arrow
W: box "web ui" "(tkt serve)" rad 8px fit
line from W.s down 0.4 then left until even with D.s then to D.s ->
text "edit / comment" at (D.x + 0.9, W.s.y - 0.25)
```

The description is mutable; comments in `ticketchng` are append-only.
"""

MINDMAP = """Where the release work stands, by area:

```mermaid
mindmap
  root((1.0))
    cli
      todo --mine
      stale pid after kill -9
    web ui
      keyboard shortcut
      dark code fences
    ci
      fossil 2.24
      fossil trunk
    docs
      TKT_PORT precedence
```
"""

STATES = """The life of a ticket, as the default report colors it:

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> Review: fix proposed
  Review --> Open: changes asked
  Review --> Fixed: merged
  Fixed --> Tested: test pins it
  Tested --> Closed
  Open --> Deferred
  Deferred --> Open
  Closed --> Open: reopened
```
"""

POINTS = [
    (
        "change",
        "confirmed",
        "plugin:planner:tools/microscope.py",
        "tend finds, checks, enriches and renders the points",
    ),
    ("change", "likely", "plugin:planner:__init__.py", "the records are rendered into the microscope_data field"),
    ("caller", "likely", "plugin:planner:web/microscope.js", "draws the field as this card"),
    ("contract", "confirmed", "plugin:planner:web/microscope.schema.json", "the shape every point is checked against"),
    ("deploy", "guess", "plugin:planner:tkt.json", "the ticket-microscope action that runs it"),
    ("doc", "guess", "plugin:planner:README.md", "where the planner plugin is described"),
]


def microscope(id):
    """A microscope_data value as planner writes one, its sources pointing back at the ticket."""
    points = [
        {
            "source": {"ref": f"urn:tkt:ticket:{id}", "span": note},
            "at": f"urn:tkt:src:{at}",
            "kind": kind,
            "confidence": conf,
            "note": note,
        }
        for kind, conf, at, note in POINTS
    ]
    return json.dumps(points, indent=2)


MICROSCOPE = """Show where a ticket meets the code, so an agent picking it up starts in the right files.

See [Microscope](#microscope) for details.
"""

FENCE = "`" * 3
CHAT = [
    "Morning! Picking up the stale pid ticket today. `tkt serve` after a `kill -9` still trusts the old pid file.",
    f'The check I have in mind:\n\n{FENCE}bash\nif [ -f "$PID_FILE" ] && ! kill -0 "$(cut -d\' \' -f1 "$PID_FILE")" 2>/dev/null; then\n  rm -f "$PID_FILE"   # dead server, stale file\nfi\n{FENCE}',
    f"and the test that pins it:\n\n{FENCE}python\ndef test_serve_after_kill(tkt):\n    pid = tkt.serve()\n    os.kill(pid, signal.SIGKILL)\n    assert tkt.serve() != pid  # no 'already serving'\n{FENCE}",
    f"How a button press reaches a job, for the README:\n\n{FENCE}mermaid\nsequenceDiagram\n  participant B as Browser\n  participant F as fossil server\n  participant T as tkt (CGI)\n  B->>F: POST /ext/tkt/plugin/jobs/run/test\n  F->>T: run extroot/tkt\n  T-->>B: job started\n{FENCE}",
    "Before 1.0:\n\n- [x] stale pid file\n- [x] TKT_PORT precedence\n- [ ] ci matrix for fossil 2.24\n- [ ] keyboard shortcut for new ticket",
    "> the description is mutable; comments are append-only\n\nexactly the split we want for agents. :shipit:",
]

AGENT = [
    "claude",
    "-p",
    "{prompt}",
    "--permission-mode",
    "dontAsk",
    "--allowedTools",
    "Bash(tkt:*)",
    "Bash(git diff:*)",
    "Bash(git log:*)",
    "Read",
    "Grep",
    "Glob",
]
CONFIG = {
    "agent": AGENT,
    "actions": [
        {"name": "test", "label": "Run tests", "icon": "player-play", "comment": True, "command": ["make", "test"]},
        {"name": "lint", "label": "Lint", "icon": "checks", "command": ["make", "lint"]},
        {"name": "groom", "label": "Groom", "icon": "wand", "skill": ["groom"]},
        {"name": "review", "label": "Review", "icon": "eye-check", "skill": ["review"]},
    ],
}
MAKEFILE = """test:
\t@echo 'pytest -q tests/'
\t@for i in 1 2 3 4 5 6; do printf '........................................................................ [%3d%%]\\n' $$((i * 16)); sleep 0.2; done
\t@echo '199 passed, 1 skipped in 49.50s'
lint:
\t@echo 'shellcheck tkt'
\t@echo 'In tkt line 2981:'
\t@echo '  for w in "$${fields[@]:5}"; do'
\t@echo '           ^-- SC2034 (warning): w appears unused.'
\t@exit 1
"""


def tkt(*args, input="", env):
    return subprocess.run(
        [*TKT, *args], input=input, capture_output=True, text=True, env=env, check=True
    ).stdout.strip()


def seed(dir):
    env = {
        **os.environ,
        "TKT_DB": str(dir / ".tkt.fossil"),
        "TKT_USER": "human",
        "USER": "human",
        "TKT_OPEN": "0",
        "TKT_PLUGINS": str(ROOT / "plugins"),
    }
    env.pop("TKT_JOB", None)
    tkt("init", env=env)

    def new(title, body, **fields):
        args = [f"{k}={v}" for k, v in fields.items()]
        return tkt("new", f"title={title}", *args, input=body, env=env).split()[-1][:10]

    ids = {}
    ids["mine"] = new(
        "tkt todo: add --mine filter",
        "## Todo\n\n`tkt todo --mine` lists only tickets I filed.\n",
        type="Feature_Request",
        subsystem="cli",
        tags="cli",
    )
    ids["version"] = new(
        "decide the minimum supported fossil version",
        "## Todo\n\nPick one and test against it in ci.\n",
        type="Feature_Request",
        subsystem="devx",
        severity="Important",
    )
    ids["shortcut"] = new(
        "web ui: keyboard shortcut to file a new ticket",
        "## Todo\n\n`n` opens the new ticket form.\n",
        type="Feature_Request",
        subsystem="ux",
        tags="web",
    )
    ids["ci"] = new(
        "CI: run the suite against fossil 2.24 and trunk",
        "## Todo\n\nA matrix job per fossil version.\n",
        type="Build_Problem",
        subsystem="automation",
        tags="ci",
    )
    ids["pid"] = new(
        "serve leaves a stale pid file after kill -9",
        """## Symptom

`tkt serve` after a `kill -9` of the old server prints `already serving as pid 4242`, and that pid is gone.

## Repro

```bash
tkt serve & kill -9 $!; tkt serve
```

## Cause

`serve` trusts the pid file without checking the process is alive.

## Todo

Check with `kill -0` and drop a dead pid file.
""",
        type="Code_Defect",
        subsystem="cli",
        severity="Severe",
        tags="serve",
    )
    ids["flaky"] = new(
        "flaky: test_serve_replaces_old_server on macOS",
        "## Symptom\n\nFails about one run in twenty.\n",
        type="Code_Defect",
        subsystem="tests",
        tags="ci serve",
    )
    ids["port"] = new("README: document TKT_PORT precedence", "Done.\n", type="Documentation", subsystem="docs")
    ids["fences"] = new(
        "dark theme: code fences lose contrast",
        "## Symptom\n\nInline code is grey on grey.\n",
        type="Code_Defect",
        subsystem="ui",
        status="Review",
        tags="web",
    )
    ids["pikchr"] = new(
        "Sketch the ticket data flow from cli to web ui",
        PIKCHR,
        type="Documentation",
        subsystem="docs",
        severity="Minor",
        tags="docs web",
    )
    ids["mindmap"] = new("1.0 release checklist", MINDMAP, type="Feature_Request", subsystem="devx", tags="release")
    ids["states"] = new("Document the ticket lifecycle", STATES, type="Documentation", subsystem="docs", tags="docs")

    ids["microscope"] = new(
        "planner: put a ticket under the microscope",
        MICROSCOPE,
        type="Feature_Request",
        subsystem="devx",
        tags="planner",
    )
    tkt("set", ids["microscope"], "microscope_data", input=microscope(ids["microscope"]), env=env)

    tkt("close", ids["port"], input="Fixed in 2f1c0aa, pinned by test_port_precedence.\n", env=env)
    tkt(
        "comment",
        ids["pid"],
        input="Also happens after a reboot, when the pid is reused by another process.\n",
        env=env,
    )
    tkt("block", ids["flaky"], ids["pid"], env=env)
    tkt("parent", ids["ci"], ids["mindmap"], env=env)
    tkt("parent", ids["version"], ids["mindmap"], env=env)

    rows = ",\n    ".join(json.dumps(a) for a in CONFIG["actions"])
    (dir / ".tkt/tkt.json").write_text(
        f'{{\n  "agent": {json.dumps(CONFIG["agent"])},\n  "actions": [\n    {rows}\n  ]\n}}\n'
    )
    (dir / "Makefile").write_text(MAKEFILE)
    subprocess.run([*TKT, "jobs", "run", "lint"], env=env, capture_output=True)
    run = subprocess.run([*TKT, "jobs", "run", "test", ids["pid"]], env=env, capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"gallery: seeding a finished job, tkt jobs run failed:\n{run.stdout}{run.stderr}")
    jobs = sorted((dir / ".tkt/jobs").iterdir())
    return env, ids, jobs[-1].name


def seed_demo(dir):
    """A tracker made with init --demo, for the kanban Demo board over the ui plugin's demo tickets."""
    env = {
        **os.environ,
        "TKT_DB": str(dir / ".tkt.fossil"),
        "TKT_USER": "human",
        "USER": "human",
        "TKT_OPEN": "0",
        "TKT_PLUGINS": str(ROOT / "plugins"),
    }
    env.pop("TKT_JOB", None)
    subprocess.run([*OMNI, "init", "--demo"], env=env, capture_output=True, text=True)
    return env


def seed_code(dir):
    """A tracker at the root of a git repo holding one committed source file, for the symbolist's code browser."""
    env = {
        **os.environ,
        "TKT_DB": str(dir / ".tkt.fossil"),
        "TKT_USER": "human",
        "USER": "human",
        "TKT_OPEN": "0",
        "TKT_PLUGINS": str(ROOT / "plugins"),
        "GIT_AUTHOR_NAME": "human",
        "GIT_AUTHOR_EMAIL": "human@example.com",
        "GIT_COMMITTER_NAME": "human",
        "GIT_COMMITTER_EMAIL": "human@example.com",
    }
    env.pop("TKT_JOB", None)
    shutil.copy(ROOT / "plugins/planner/symbolist/xref.py", dir / "xref.py")
    for args in (["init", "-q"], ["add", "xref.py"], ["commit", "-q", "-m", "xref"]):
        subprocess.run(["git", "-C", str(dir), *args], env=env, check=True)
    subprocess.run([*OMNI, "init"], env=env, capture_output=True, text=True)
    return env


def chromium():
    """A headless chromium already in playwright's cache, newest first, so a playwright upgrade needs no download."""
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", Path.home() / "Library/Caches/ms-playwright"))
    found = sorted(cache.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"), reverse=True)
    return str(found[0]) if found else None


def free(port):
    """Whether nothing listens on the port here."""
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def serve(env, tkt=TKT):
    """The tracker served in the background, and its address: the hub's when it fronts fossil, so read back, not chosen."""
    # the hub's services take ports above this one, so it is chosen low enough to leave them room
    port = random.randrange(20000, 40000)
    while not free(port):
        port = random.randrange(20000, 40000)
    log(f"serving {env.get('TKT_DB', 'the tracker')} on port {port}; its plugin services start docker compose stacks")
    run = subprocess.run([*tkt, "serve", f"port={port}"], env=env, capture_output=True, text=True)
    try:
        url = json.loads(run.stdout)["url"]
    except (ValueError, KeyError):
        raise SystemExit(f"gallery: tkt serve never came up on port {port}:\n{run.stdout}{run.stderr}")
    base = url.rsplit("/ticket", 1)[0]
    log(f"up at {base}")
    return base


def main():
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    # a short path, since the actions page shows it
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="tkt-") as tmp:
        dir = Path(tmp) / "tkt"
        dir.mkdir()
        log(f"seeding a throwaway tracker in {dir}")
        env, ids, job = seed(dir)
        base = serve(env)
        shots = [
            ("index-light", "/report/all-tickets", "light"),
            ("index-dark", "/report/all-tickets", "dark"),
            ("report-activity", "/report/recent-activity", "dark"),
            ("report-open", "/report/open-tickets", "dark"),
            ("report-tags", "/report/by-tag", "dark"),
            ("detail-dark", f"/t/{ids['pid']}", "dark"),
            ("detail-blocked", f"/t/{ids['flaky']}", "dark"),
            ("new-ticket", "/tktnew", "dark"),
            ("detail-pikchr-dark", f"/t/{ids['pikchr']}", "dark"),
            ("detail-mermaid-dark", f"/t/{ids['mindmap']}#diagram", "dark"),
            ("detail-mermaid-state-dark", f"/t/{ids['states']}#diagram", "dark"),
            ("microscope-dark", f"/t/{ids['microscope']}#microscope", "dark"),
            ("actions-dark", f"/jobs?ticket={ids['pid']}", "dark"),
            ("job-log", f"/jobs/job/{job}", "dark"),
            ("chat-dark", "/chat", "dark"),
            ("console-dark", "/ui/console#console", "dark"),
            ("notebook-dark", "/ui/console#notebook", "dark"),
        ]
        shots = [s for s in shots if s[0].startswith(ONLY)]
        demo_shots = [s for s in [("kanban-demo-dark", "/kanban/demo", "dark")] if s[0].startswith(ONLY)]
        code_shots = [s for s in [("symbolist-dark", "/gitfs/xref.py#symbolist", "dark")] if s[0].startswith(ONLY)]
        repo_shots = [s for s in [("dboard-dark", "/dboard/default", "dark")] if s[0].startswith(ONLY)]
        demo_dir = Path(tmp) / "demo"
        demo_dir.mkdir()
        code_dir = Path(tmp) / "code"
        code_dir.mkdir()
        demo_env = code_env = None
        total = len(shots) + len(demo_shots) + len(code_shots) + len(repo_shots)
        log(f"{total} shots into {OUT}" + (f", names starting {ONLY!r}" if ONLY else ""))
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium())
                if shots:
                    # chat messages go in through the page's own send endpoint, since only the server writes them
                    page = browser.new_page()
                    page.goto(base + "/chat", wait_until="load")
                    page.evaluate(
                        """async msgs => { for (const m of msgs) { const f = new FormData(); f.append('msg', m);
                        await fetch('chat-send', {method: 'POST', body: f}); await new Promise(r => setTimeout(r, 150)); } }""",
                        CHAT,
                    )
                    page.close()
                    shoot(browser, base, shots)
                if demo_shots:
                    if not OMNI:
                        raise SystemExit("gallery: the kanban shots need the omnibus tkt on PATH")
                    log(f"seeding the kanban demo tracker in {demo_dir}")
                    demo_env = seed_demo(demo_dir)
                    demo_base = serve(demo_env, OMNI)
                    shoot(browser, demo_base, demo_shots)
                if code_shots:
                    if not OMNI:
                        raise SystemExit("gallery: the symbolist shot needs the omnibus tkt on PATH")
                    log(f"seeding the symbolist code tracker in {code_dir}")
                    code_env = seed_code(code_dir)
                    shoot(browser, serve(code_env, OMNI), code_shots)
                # a dashboard wants a tracker with history, so it is shot on the repo's own running server
                shoot(browser, REPO, repo_shots)
                browser.close()
        finally:
            log("stopping the throwaway servers")
            subprocess.run([*TKT, "stop"], env=env, capture_output=True)
            for other in (demo_env, code_env):
                if other:
                    subprocess.run([*OMNI, "stop"], env=other, capture_output=True)
            take_down(tmp)
    log(f"done, {len(list(OUT.glob('*.png')))} pngs in {OUT}")


def take_down(folder):
    """Every compose stack and tracker network of a tracker under the folder; tkt stop keeps them, and the folder goes."""
    if not shutil.which("docker"):
        log("no docker on PATH, so no compose stacks to take down")
        return
    base = os.path.realpath(folder) + os.sep

    def docker(*args):
        done = subprocess.run(["docker", *args], capture_output=True, text=True)
        return done.stdout.splitlines() if done.returncode == 0 else []

    fmt = '{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.project.working_dir"}}'
    projects = sorted(
        {
            project
            for project, _, at in (
                line.partition("\t")
                for line in docker("ps", "-a", "--filter", "label=com.docker.compose.project", "--format", fmt)
            )
            if os.path.realpath(at).startswith(base)
        }
    )
    for project in projects:
        log(f"compose down {project}")
        docker("compose", "-p", project, "down", "--remove-orphans", "--timeout", "5")
    networks = []
    for line in docker("network", "ls", "--filter", "label=tkt.db", "--format", '{{.Name}}\t{{.Label "tkt.db"}}'):
        name, _, db = line.partition("\t")
        if os.path.realpath(db).startswith(base):
            networks.append(name)
            docker("network", "rm", name)
    log(f"took down {len(projects)} compose stacks and {len(networks)} networks")


def shoot(browser, base, shots):
    for name, path, theme in shots:
        page = browser.new_page(viewport=SIZE, color_scheme=theme)
        page.add_init_script(
            f"try {{ localStorage.setItem('tkt-theme', '{theme}'); localStorage.setItem('tkt-reload', 'off'); }} catch (e) {{}}"
        )
        path, _, anchor = path.partition("#")
        # with the hub on a page load sometimes never answers, so a stuck one is tried again
        for attempt in range(3):
            try:
                page.goto(base + path, wait_until="domcontentloaded", timeout=20000)
                break
            except Exception:
                if attempt == 2:
                    raise
                log(f"{name}: {path} did not load, try {attempt + 2} of 3")
        # chat and the hub's sockets hold requests open, so load and idle are a best effort
        try:
            page.wait_for_load_state("load", timeout=15000)
        except Exception:
            pass
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        page.wait_for_timeout(800)
        # a tall diagram scrolls to its card, so the shot is of the drawing rather than the details
        if anchor == "diagram":
            page.evaluate(
                "var e = document.querySelector('.mermaid, svg[id^=mermaid]'); if (e) window.scrollTo(0, e.closest('.tkt-card').getBoundingClientRect().top + window.scrollY - 16)"
            )
            page.wait_for_timeout(200)
        # chat opens at its newest message; this one shows the start of the conversation instead
        if anchor == "first":
            page.evaluate("var m = document.querySelector('.message-widget'); if (m) m.scrollIntoView()")
            page.wait_for_timeout(200)
        # the microscope card is shot alone, once its rows and their chips are drawn
        if anchor == "microscope":
            page.wait_for_selector(".tkt-card-microscope .tkt-microscope-section", timeout=15000)
            page.wait_for_timeout(1500)
            page.locator(".tkt-card-microscope").screenshot(path=OUT / f"{name}.png")
            page.close()
            log(f"shot {name}.png from {path} ({theme})")
            continue
        # the code browser once its names are marked, with the usages of rank's definition listed
        if anchor == "symbolist":
            page.wait_for_selector("pre.tkt-src-text .tkt-sym", timeout=20000)
            line = page.evaluate(
                "document.querySelector('pre.tkt-src-text > code').textContent.split('\\n').findIndex(l => l.startsWith('def rank(')) + 1"
            )
            page.evaluate(
                f"history.replaceState(null, '', location.pathname + '#L{line}'); dispatchEvent(new HashChangeEvent('hashchange'))"
            )
            page.wait_for_timeout(1000)
            page.locator(f".tkt-sym[data-line='{line}']", has_text="rank").first.click()
            page.wait_for_selector(".tkt-sym-pick", timeout=20000)
            page.wait_for_timeout(600)
            page.screenshot(path=OUT / f"{name}.png")
            page.close()
            log(f"shot {name}.png from {path} ({theme})")
            continue
        # a gamja card on the ui page is shot alone, once its frame is ready and a demo button has put lines in it
        if anchor in CARDS:
            card = page.locator(f".tkt-ui-{anchor}")
            page.wait_for_function(
                f"[...document.querySelectorAll('.tkt-ui-{anchor} iframe')].every(f => f.contentDocument && f.contentDocument.documentElement.hasAttribute('data-tkt-ready'))",
                timeout=15000,
            )
            card.get_by_role("button", name=CARDS[anchor], exact=True).click()
            page.wait_for_timeout(1500)
            card.screenshot(path=OUT / f"{name}.png")
            page.close()
            log(f"shot {name}.png from {path} ({theme})")
            continue
        page.screenshot(path=OUT / f"{name}.png")
        page.close()
        log(f"shot {name}.png from {path} ({theme})")


if __name__ == "__main__":
    main()
