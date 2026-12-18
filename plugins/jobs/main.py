"""tkt jobs: list the actions, run one as its button does, and retire old jobs. The pages are in web.py."""

import json
import os
import re
import sys
import time
from typing import Annotated

from libtkt import Plugin
from libtkt.jobs import util as lib

plugin = Plugin(
    "jobs",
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
    return [a.brief() for a in trk.actions()]


@plugin.command(writes=True)
def run(name: str, *target: str):
    """Run one as its button does, streaming the job's log, and exit with its code.

    The target is a ticket id, a wiki page or, for a src action, a path in the tree, then key=value pairs."""
    need_jq()
    trk = lib.Tracker()
    args = list(target)
    tid = page = ""
    src = None
    try:
        trk.warn_config()
        a = trk.action(name)
        if not a:
            lib.die("no action named %s in %s; tkt jobs list shows them" % (name, trk.config_file))
        if args and "=" not in args[0]:
            given, kinds = args[0], a.kinds()
            kind = kinds[0]
            for k, prefix in (("ticket", lib.TICKET_URN), ("wiki", lib.WIKI_URN)):
                if given.startswith(prefix):
                    kind, given = k, given[len(prefix) :]
            # a ticket-or-wiki action takes a name that is no ticket id as a page
            if kind == "ticket" and "wiki" in kinds and not args[0].startswith(lib.TICKET_URN):
                hex_id = re.fullmatch("[0-9a-f]+", given)
                kind = "ticket" if hex_id and trk.ticket_ids(given) else "wiki"
            if kind == "wiki":
                page = given
            elif kind == "src":
                src = given
            else:
                tid = trk.resolve(given)[:10]
            args = args[1:]
        job = trk.job_start(name, tid, args, page, src)
    except lib.Fail as e:
        lib.die(str(e))
    d = trk.job_dir(job)
    lib.note("job %s: %s" % (job, lib.read(d, "cmd")))
    off, head = 0, None
    # an agent job's log is its stream, so it goes to stderr and the reply, once it ends, to stdout
    agent = bool(json.loads(lib.read(d, "job.json") or "{}").get("agent_kind"))
    out = sys.stderr.buffer if agent else sys.stdout.buffer
    while True:
        state = lib.job_state(d)
        try:
            with open(os.path.join(d, "log"), "rb") as f:
                f.seek(off)
                chunk = f.read()
        except OSError:
            chunk = b""
        if chunk:
            # the jobs layer's header goes to stderr with its other notes, and what the command says to stdout
            if head is None:
                head = len((lib.read(d, "header") or "").encode())
            cut = max(0, min(len(chunk), head - off))
            sys.stderr.buffer.write(chunk[:cut])
            sys.stderr.flush()
            out.write(chunk[cut:])
            out.flush()
            off += len(chunk)
        if state != "running":
            break
        time.sleep(0.2)
    if agent:
        sys.stdout.write(lib.read(d, "reply") or "")
        sys.stdout.flush()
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
