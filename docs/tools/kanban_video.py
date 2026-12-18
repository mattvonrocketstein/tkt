#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.63.0"]
# ///
"""Record the kanban Groom Board demo as a video.

Usage: docs/tools/kanban_video.py [--theme=dark|light] [URL] [OUT]. URL is a Demo board on a tracker made with
tkt init --demo and given a classifier, default http://localhost:9150/ext/tkt/plugin/kanban/demo; OUT defaults to
kanban-demo-<theme>.mp4 here. It runs Groom Board once, which moves cards for good, so each take needs a fresh tracker.
Needs a playwright chromium (uvx playwright install chromium); ffmpeg turns the webm into mp4 when it is on PATH.
"""

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

THEME = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--theme=")), "dark")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
URL = ARGS[0] if ARGS else "http://localhost:9150/ext/tkt/plugin/kanban/demo"
OUT = Path(ARGS[1] if len(ARGS) > 1 else "kanban-demo-%s.mp4" % THEME).resolve()
SIZE = {"width": 1280, "height": 720}
TOASTS = "[...document.querySelectorAll('[class*=toast]')].map(t => t.textContent).join(' | ')"
# the batch's bar reads n / n once every check is in, just before the cards move
DONE = "(m => !!m && m[1] === m[2] && m[1] !== '0')((document.querySelector('.tkt-kanban-batch-bar') || {}).textContent?.match(/(\\d+)\\s*\\/\\s*(\\d+)/))"
# how many times over the wait for the checks plays, and the wait for the job to start
FAST = 3
# the band cut adds below each video, and its color, the dark skin's page
BAND = 48
BAND_COLOR = "0x1d1f25"
STARTING = 4


def main():
    tmp = Path(tempfile.mkdtemp(prefix="kanban-video-"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        # the pages forbid eval, which playwright's waits on a page expression need
        ctx = browser.new_context(
            viewport=SIZE, color_scheme=THEME, bypass_csp=True, record_video_dir=str(tmp), record_video_size=SIZE
        )
        ctx.add_init_script(
            "try { localStorage.setItem('tkt-theme', '%s'); localStorage.setItem('tkt-reload', 'off'); } catch (e) {}"
            % THEME
        )
        page = ctx.new_page()
        start = time.monotonic()
        page.goto(URL)
        page.wait_for_selector(".tkt-kanban:not(.tkt-kanban-pending)")
        shown = time.monotonic() - start
        page.wait_for_timeout(1200)
        groom = page.get_by_role("button", name="Groom Board")
        groom.hover()
        page.wait_for_timeout(500)
        groom.click()
        clicked = time.monotonic() - start
        page.wait_for_function("document.querySelector('.tkt-kanban-batch-bar')", timeout=30000)
        started = time.monotonic() - start
        page.wait_for_function("document.querySelector('.tkt-agent-focus')", timeout=120000, polling=100)
        focused = time.monotonic() - start
        page.wait_for_function(DONE, timeout=300000, polling=250)
        done = time.monotonic() - start
        page.wait_for_function("(%s).includes('checked')" % TOASTS, timeout=180000, polling=250)
        print(page.evaluate(TOASTS).split(" | ")[-1])
        page.wait_for_timeout(4000)
        video = page.video.path()
        ctx.close()
        browser.close()
    if not (shutil.which("ffmpeg") and OUT.suffix == ".mp4"):
        shutil.copy(video, OUT.with_suffix(".webm"))
        print(OUT.with_suffix(".webm"))
        return
    cut(
        video,
        OUT,
        [
            (shown - 0.3, clicked + 0.2, 1),
            (clicked + 0.2, focused, STARTING),
            (focused, focused + 1.5, 1),
            (focused + 1.5, done - 0.3, FAST),
            (done - 0.3, None, 1),
        ],
    )
    print(OUT)


def cut(src, out, parts):
    """The video as (start, end, speed) parts, each played that many times over; an end of None runs to the end."""
    parts = [p for p in parts if p[1] is None or p[1] - p[0] > 0.05]
    chains, names = [], []
    for i, (a, b, speed) in enumerate(parts):
        end = ":end=%.2f" % b if b is not None else ""
        chains.append("[0:v]trim=start=%.2f%s,setpts=(PTS-STARTPTS)/%d[v%d]" % (a, end, speed, i))
        names.append("[v%d]" % i)
    # a band below the picture, in the page's dark, for a player's controls to cover instead of the take
    graph = ";".join(chains) + ";%sconcat=n=%d:v=1,pad=iw:ih+%d:0:0:color=%s[out]" % (
        "".join(names),
        len(parts),
        BAND,
        BAND_COLOR,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src),
            "-filter_complex",
            graph,
            "-map",
            "[out]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
