#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright"]
# ///
"""Regenerate the README's screenshot gallery, docs/img/shots/*.png.

Usage: docs/tools/gallery.py [--only=PREFIX] [OUT_DIR]. Seeds a throwaway tracker in a temp dir with demo tickets,
project actions, and a few finished jobs, serves it with the omnibus tkt on PATH and this checkout's plugins, and
shoots each page at 1280x860 in the theme it names. A second tracker, made with `tkt init --demo`, gives the kanban
shots. --only shoots just the names with that prefix.
Needs a playwright chromium (`uvx playwright install chromium`) and jq. Nothing outside the temp dir and OUT_DIR is
touched.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# the omnibus is an actually portable executable, which a shell starts but a bare exec refuses
OMNI = ["sh", shutil.which("tkt")] if shutil.which("tkt") else None
# Python plugins (actions, kanban) need the omnibus's python and libtkt
TKT = OMNI or [str(ROOT / "tkt")]
ONLY = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), "")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--only=")]
OUT = Path(ARGS[0]) if ARGS else ROOT / "docs/img/shots"
SIZE = {"width": 1280, "height": 860}
CARDS = {"console": "run(help)", "notebook": "say(fences)"}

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

FENCE = "`" * 3
CHAT = [
    "Morning! Picking up the stale pid ticket today. `tkt serve` after a `kill -9` still trusts the old pid file.",
    f'The check I have in mind:\n\n{FENCE}bash\nif [ -f "$PID_FILE" ] && ! kill -0 "$(cut -d\' \' -f1 "$PID_FILE")" 2>/dev/null; then\n  rm -f "$PID_FILE"   # dead server, stale file\nfi\n{FENCE}',
    f"and the test that pins it:\n\n{FENCE}python\ndef test_serve_after_kill(tkt):\n    pid = tkt.serve()\n    os.kill(pid, signal.SIGKILL)\n    assert tkt.serve() != pid  # no 'already serving'\n{FENCE}",
    f"How a button press reaches a job, for the README:\n\n{FENCE}mermaid\nsequenceDiagram\n  participant B as Browser\n  participant F as fossil server\n  participant T as tkt (CGI)\n  B->>F: POST /ext/tkt/plugin/actions/run/test\n  F->>T: run extroot/tkt\n  T-->>B: job started\n{FENCE}",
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
    subprocess.run([*TKT, "actions", "run", "lint"], env=env, capture_output=True)
    run = subprocess.run([*TKT, "actions", "run", "test", ids["pid"]], env=env, capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"actions run test failed:\n{run.stdout}{run.stderr}")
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


def chromium():
    """A headless chromium already in playwright's cache, newest first, so a playwright upgrade needs no download."""
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", Path.home() / "Library/Caches/ms-playwright"))
    found = sorted(cache.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"), reverse=True)
    return str(found[0]) if found else None


def serve(env, tkt=TKT):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([*tkt, "serve", f"port={port}"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return p, f"http://localhost:{port}"
        time.sleep(0.1)
    raise SystemExit("tkt serve never came up")


def main():
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    # a short path, since the actions page shows it
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="tkt-") as tmp:
        dir = Path(tmp) / "tkt"
        dir.mkdir()
        env, ids, job = seed(dir)
        server, base = serve(env)
        shots = [
            ("index-light", "/rptview?rn=1", "light"),
            ("index-dark", "/rptview?rn=1", "dark"),
            ("report-activity", "/rptview?rn=4", "light"),
            ("report-open", "/rptview?rn=2", "light"),
            ("report-tags", "/rptview?rn=5", "light"),
            ("detail-light", f"/tktview/{ids['pid']}", "light"),
            ("detail-dark", f"/tktview/{ids['pid']}", "dark"),
            ("detail-blocked", f"/tktview/{ids['flaky']}", "light"),
            ("new-ticket", "/tktnew", "light"),
            ("detail-pikchr-light", f"/tktview/{ids['pikchr']}", "light"),
            ("detail-pikchr-dark", f"/tktview/{ids['pikchr']}", "dark"),
            ("detail-mermaid-light", f"/tktview/{ids['mindmap']}#diagram", "light"),
            ("detail-mermaid-dark", f"/tktview/{ids['mindmap']}#diagram", "dark"),
            ("detail-mermaid-state-dark", f"/tktview/{ids['states']}#diagram", "dark"),
            ("actions-light", f"/ext/tkt/plugin/actions?ticket={ids['pid']}", "light"),
            ("actions-dark", f"/ext/tkt/plugin/actions?ticket={ids['pid']}", "dark"),
            ("job-log", f"/ext/tkt/plugin/actions/job/{job}", "light"),
            ("chat-light", "/chat#first", "light"),
            ("chat-dark", "/chat", "dark"),
            ("console-light", "/ext/tkt/plugin/ui#console", "light"),
            ("notebook-dark", "/ext/tkt/plugin/ui#notebook", "dark"),
        ]
        shots = [s for s in shots if s[0].startswith(ONLY)]
        demo_shots = [
            s
            for s in [
                ("kanban-demo-light", "/ext/tkt/plugin/kanban/demo", "light"),
                ("kanban-demo-dark", "/ext/tkt/plugin/kanban/demo", "dark"),
            ]
            if s[0].startswith(ONLY)
        ]
        demo_dir = Path(tmp) / "demo"
        demo_dir.mkdir()
        demo_env = demo_server = None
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
                        raise SystemExit("the kanban shots need the omnibus tkt on PATH")
                    demo_env = seed_demo(demo_dir)
                    demo_server, demo_base = serve(demo_env, OMNI)
                    shoot(browser, demo_base, demo_shots)
                browser.close()
        finally:
            subprocess.run([*TKT, "stop"], env=env, capture_output=True)
            server.terminate()
            if demo_server:
                subprocess.run([*OMNI, "stop"], env=demo_env, capture_output=True)
                demo_server.terminate()


def shoot(browser, base, shots):
    for name, path, theme in shots:
        page = browser.new_page(viewport=SIZE, color_scheme=theme)
        page.add_init_script(
            f"try {{ localStorage.setItem('tkt-theme', '{theme}'); localStorage.setItem('tkt-reload', 'off'); }} catch (e) {{}}"
        )
        path, _, anchor = path.partition("#")
        page.goto(base + path, wait_until="load")
        # chat holds a poll open, so idle is a best effort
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
            print(f"{name}.png  {path}")
            continue
        page.screenshot(path=OUT / f"{name}.png")
        page.close()
        print(f"{name}.png  {path}")


if __name__ == "__main__":
    main()
