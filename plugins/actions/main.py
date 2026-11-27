"""tkt actions: list the actions, run one as its button does, and retire old jobs. The pages are in web.py."""

import os
import sys
import time
from typing import Annotated

import util as lib
from libtkt import Plugin

plugin = Plugin(
    "actions",
    "project actions: commands run as jobs from the pages or here",
    [
        "A ticket action takes a ticket id, and a wiki or template action a wiki page; key=value pairs are a plugin action's context."
    ],
)


def need_jq():
    if not lib.have_jq():
        lib.die("actions need jq; see https://jqlang.org")


def old_actions_page(trk):
    """A tracker that still has the old wiki page is told, by a listing and by init, where its actions belong now."""
    if lib.tkt("run", "wiki", "export", lib.OLD_ACTIONS_PAGE, check=False).stdout.strip():
        lib.note(
            "the %s wiki page is no longer read; move its actions into %s, then tkt wiki rm %s"
            % (lib.OLD_ACTIONS_PAGE, trk.config_file, lib.OLD_ACTIONS_PAGE)
        )


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Point a tracker that still has the old actions page at where its actions belong now."""
    old_actions_page(lib.Tracker())


@plugin.command(aliases=["ls"], fields=["name", "label", "icon", "scope", "comment", "command"])
def list_():
    """Every action: name, label, icon, scope and command."""
    need_jq()
    trk = lib.Tracker()
    old_actions_page(trk)
    if os.path.isfile(trk.config_file):
        lib.note("actions from %s, over what tkt and its plugins give" % trk.config_file)
    else:
        lib.note("no %s, so only what tkt and its plugins give; tkt init writes a starting one" % trk.config_file)
    trk.warn_config()
    return [
        {
            "name": a.name,
            "label": a.label,
            "icon": a.icon or "",
            "scope": a.scope,
            "comment": bool(a.comment),
            "command": a.shown(),
        }
        for a in trk.actions()
    ]


@plugin.command(writes=True)
def run(name: str, *target: str):
    """Run one as its button does, streaming the job's log, and exit with its code.

    The target is a ticket id or a wiki page, then key=value pairs."""
    need_jq()
    trk = lib.Tracker()
    args = list(target)
    tid = page = ""
    try:
        trk.warn_config()
        a = trk.action(name)
        if not a:
            lib.die("no action named %s in %s; tkt actions list shows them" % (name, trk.config_file))
        if args and "=" not in args[0]:
            if a.scope in lib.WIKI_SCOPES:
                page = args[0]
            else:
                tid = trk.resolve(args[0])[:10]
            args = args[1:]
        job = trk.job_start(name, tid, args, page)
    except lib.Fail as e:
        lib.die(str(e))
    d = trk.job_dir(job)
    lib.note("job %s: %s" % (job, lib.read(d, "cmd")))
    off = 0
    out = sys.stdout.buffer
    while True:
        state = lib.job_state(d)
        try:
            with open(os.path.join(d, "log"), "rb") as f:
                f.seek(off)
                chunk = f.read()
        except OSError:
            chunk = b""
        if chunk:
            out.write(chunk)
            out.flush()
            off += len(chunk)
        if state != "running":
            break
        time.sleep(0.2)
    if lib.job_posted(d):
        lib.note("job %s: comment %s" % (job, lib.job_posted(d)))
    if state == "died":
        lib.die("job %s died without an exit code" % job)
    if state != "exit 0":
        lib.note("job %s: %s" % (job, state))
        sys.exit(int(state.split()[1]))


@plugin.command(writes=True)
def clean(*, keep: Annotated[str, "how many finished jobs to leave"] = str(lib.JOBS_KEEP)):
    """Move old finished jobs to the temp dir."""
    if not keep.isdigit() or not keep.isascii():
        lib.die("not a count: %s" % keep)
    return lib.Tracker().jobs_clean(int(keep))


if __name__ == "__main__":
    plugin.main()
