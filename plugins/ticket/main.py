"""tkt panic [-n]: stop every tkt container and process on this machine, for every tracker, not just this one, along
with plugins' uvx scripts, pytest runs in a tkt checkout, and what tkt's tests left running."""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

import libtkt

TKT_COMMAND = re.compile(r"/libtkt/tkt( |$)|fossil server \S*\.tkt\.fossil|--extroot \S*/\.tkt/ext|/share/tkt/plugins/")
BUNDLED_TOOL = re.compile(r"/cache/amk/\S*/bin/(python3|bash|fossil|jq) ")
TKT_ENV = re.compile(r" TKT_(LIB|PLUGIN_DIR)=")
# uv running one of a plugin's uvx scripts, in place or from the cache libtkt.uvx_path copies it to
UVX_SCRIPT = re.compile(r"(^|/)uv run .*--script \S*(/\.cache/tkt/uvx/|/plugins/[\w-]+/uvx(\.py|/[\w-]+\.py))")
PYTEST = re.compile(r"(^|[/ ])(py\.test|pytest)( |$)|-m pytest( |$)")
TEST_ENV = re.compile(r" PYTEST_CURRENT_TEST=")
ANY_TKT_ENV = re.compile(r" TKT_[A-Z_]+=")
TRACKER_NET = re.compile(r"^tkt-[0-9]+$")
# the docker states docker ps lists, so panic stops a crash-looping container too
UP = ("running", "restarting", "paused")
PS_ROW = re.compile(r"^\s*(\d+)\s+(\d+)\s+(.*)$")
DOCKER_INFO_TIMEOUT = 10
DOCKER_STOP_GRACE = 5
TERM_GRACE = 5

HELP = {
    "name": "panic",
    "summary": "stop everything tkt is running on this machine, for every tracker",
    "commands": [
        {
            "name": "",
            "args": "[-n | --dry-run]",
            "summary": "Stop tkt's processes, TERM then KILL after %ds, then take down its docker containers."
            " With -n, only list what would be stopped." % TERM_GRACE,
        }
    ],
    "notes": [
        "Containers, from tkt status --all --json: each tracker's taken down by its tkt stop --down, then any"
        " left removed; any that still runs is stopped, given %ds to exit." % DOCKER_STOP_GRACE,
        "Processes it stops:",
        "- tkt: the tkt script, a fossil server on a .tkt.fossil, or a shipped plugin",
        "- bundled tool: python, bash, fossil or jq from tkt's cache, run with tkt's environment",
        "- uvx: uv running a plugin's uvx script",
        "- pytest: a pytest run whose folder is inside a tkt dev checkout, wherever panic runs from",
        "- test leftover: a process a test started with tkt's environment and left running",
        "- child: anything those started",
        "Never stopped: panic itself, what started it, and other projects' uv, pytest and test processes.",
        "Logs go to stderr; stdout gets the stats as json. Exits 1 if anything was left running.",
    ],
}

START = time.monotonic()
log = libtkt.log("panic")
dim = libtkt.dim


def elapsed():
    return round(time.monotonic() - START, 2)


def say(msg, data=None):
    log.info(msg, extra={"data": data} if data is not None else None)


def warn(msg):
    log.warning(msg)


class Timeout:
    returncode = -1
    stdout = ""
    stderr = "timed out"


def run(argv, timeout=30):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        warn("%s: no answer after %ds, gave up" % (" ".join(argv[:2]), timeout))
        return Timeout()


def every_container():
    """Every tkt container of every tracker, in any state, as tkt status --all --json finds them."""
    done = libtkt.run_tkt("status", "--all", "--json")
    try:
        found = json.loads(done.stdout)
    except ValueError:
        warn("docker: tkt status --all --json gave no json: %s" % (done.stderr.strip() or "exit %d" % done.returncode))
        return []
    return found.get("containers", []) + [c for other in found.get("others", []) for c in other["containers"]]


def containers():
    """Running tkt containers of every tracker, as (id, name, project, folder)."""
    return sorted(
        (
            (c["id"], c["name"], c.get("project") or "tkt.bin", c.get("folder"))
            for c in every_container()
            if c.get("state") in UP
        ),
        key=lambda c: c[1],
    )


def tracker_of(c):
    """The tracker a container belongs to, its db from the tkt.db label or the folder's .tkt.fossil, when it still exists."""
    db = c.get("db") or (os.path.join(c["folder"], ".tkt.fossil") if c.get("folder") else None)
    return db if db and os.path.isfile(db) else None


def trackers_down(dry, stats):
    """Each tracker with containers taken down by its own tkt stop --down, then every tkt container left removed."""
    every = every_container()
    dbs = sorted({tracker_of(c) for c in every} - {None})
    stats["trackers"] = dbs
    verb = "would take down" if dry else "taking down"
    for db in dbs:
        say("docker: %s %s %s" % (verb, os.path.dirname(db), dim("(tkt stop --down)")))
        if not dry:
            done = run(["env", "TKT_DB=" + db, os.environ.get("TKT_SELF") or "tkt", "stop", "--down"], timeout=180)
            for line in done.stderr.splitlines():
                say(dim("  " + line.strip()))
            if done.returncode:
                warn("docker: tkt stop --down failed for %s: %s" % (db, done.stderr.strip()[-300:]))
    if dry:
        left = sorted({c["name"] for c in every if not tracker_of(c)})
    else:
        left = sorted({c["name"] for c in every_container()})
    stats["removed"] = left
    if left:
        what = "whose tracker is gone" if dry else "left after the trackers' own down"
        say(
            "docker: %s %d container(s) %s %s"
            % ("would remove" if dry else "removing", len(left), what, dim(" ".join(left)))
        )
        if not dry:
            run(["docker", "rm", "-f", *left], timeout=120)
    nets = [n for n in run(["docker", "network", "ls", "--format", "{{.Name}}"]).stdout.split() if TRACKER_NET.match(n)]
    stats["networks"] = nets
    if nets:
        say(
            "docker: %s %d tracker network(s) %s"
            % ("would remove" if dry else "removing", len(nets), dim(" ".join(nets)))
        )
        if not dry:
            run(["docker", "network", "rm", *nets], timeout=60)


def stop_containers(dry, stats):
    t0 = time.monotonic()
    try:
        _stop_containers(dry, stats)
    finally:
        stats["seconds"] = round(time.monotonic() - t0, 2)


def _stop_containers(dry, stats):
    if not shutil.which("docker"):
        stats["status"] = "no docker"
        return warn("docker: not on PATH; containers were not checked, any running are left as they are")
    say("docker: asking the daemon whether it is up " + dim("(waits up to %ds)" % DOCKER_INFO_TIMEOUT))
    if run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=DOCKER_INFO_TIMEOUT).returncode != 0:
        stats["status"] = "daemon down"
        return warn("docker: the daemon did not answer; containers were not checked, any running are left as they are")
    trackers_down(dry, stats)
    say("docker: looking for tkt containers still running " + dim("(tkt status --all --json)"))
    found = containers()
    stats["found"] = len(found)
    if not found:
        stats["status"] = "none"
        return say("docker: no tkt containers running; nothing to stop")
    verb = "would stop" if dry else "will stop"
    for _, name, project, folder in found:
        say("docker: %s %s %s" % (verb, name, dim("(%s%s)" % (project, ", " + folder if folder else ""))))
    if dry:
        stats["status"] = "dry run"
        return say("docker: %d container(s) would be stopped; dry run, left running" % len(found))
    say(
        "docker: stopping %d container(s) %s"
        % (len(found), dim("(each gets %ds to exit cleanly, then docker kills it)" % DOCKER_STOP_GRACE))
    )
    run(["docker", "stop", "-t", str(DOCKER_STOP_GRACE), *[c[0] for c in found]], timeout=120)
    say("docker: checking that they are gone")
    left = {c[0] for c in containers()} & {c[0] for c in found}
    stats["stopped"] = len(found) - len(left)
    stats["still_running"] = sorted(c[1] for c in found if c[0] in left)
    stats["status"] = "partial" if left else "stopped"
    if left:
        warn("docker: %d still running: %s" % (len(left), " ".join(stats["still_running"])))
    say("docker: stopped %d of %d" % (stats["stopped"], len(found)))


def ps(*flags):
    """Rows of ps as pid to (ppid, command); the e flag appends each process's environment, on macOS and procps alike."""
    rows = {}
    for line in run(["ps", *flags, "-o", "pid=,ppid=,command="]).stdout.splitlines():
        m = PS_ROW.match(line)
        if m:
            rows[int(m.group(1))] = (int(m.group(2)), m.group(3))
    return rows


def cwd(pid):
    """A process's working folder, or empty when it cannot be read."""
    try:
        return os.readlink("/proc/%d/cwd" % pid)
    except OSError:
        pass
    for line in run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], timeout=10).stdout.splitlines():
        if line.startswith("n"):
            return line[1:]
    return ""


def is_checkout(folder):
    return bool(folder) and os.path.isfile(os.path.join(folder, "src", "libtkt", "tkt"))


def checkout_of(folder):
    """The tkt dev checkout holding the folder, the nearest one up that holds the tkt source, or None."""
    folder = os.path.realpath(folder) if folder else ""
    while folder and folder != os.path.dirname(folder):
        if is_checkout(folder):
            return folder
        folder = os.path.dirname(folder)
    return None


def why(cmd, env, pid):
    """Why a process is tkt's, or None: its command, a bundled tool or test process carrying tkt's environment, a
    plugin's uvx script, or a pytest run inside any tkt dev checkout."""
    if TKT_COMMAND.search(cmd):
        return "tkt"
    if BUNDLED_TOOL.search(cmd + " ") and TKT_ENV.search(env):
        return "bundled tool"
    if UVX_SCRIPT.search(cmd):
        return "uvx"
    if TEST_ENV.search(env) and ANY_TKT_ENV.search(env):
        return "test leftover"
    if PYTEST.search(cmd) and checkout_of(cwd(pid)):
        return "pytest"
    return None


def tkt_pids():
    """Processes that are tkt's as why decides, with their descendants, and the reason for each."""
    table, envs = ps("axww"), ps("axeww")
    reasons = {}
    for pid, (_, cmd) in table.items():
        reason = why(cmd, envs.get(pid, (0, ""))[1], pid)
        if reason:
            reasons[pid] = reason
    children = {}
    for pid, (ppid, _) in table.items():
        children.setdefault(ppid, []).append(pid)
    found, todo = set(), list(reasons)
    while todo:
        pid = todo.pop()
        if pid not in found:
            found.add(pid)
            for child in children.get(pid, []):
                reasons.setdefault(child, "child of %d" % pid)
                todo.append(child)
    spared, pid = set(), os.getpid()
    while pid > 1 and pid not in spared:
        spared.add(pid)
        pid = table.get(pid, (0, ""))[0]
    todo = [os.getpid()]
    while todo:
        pid = todo.pop()
        spared.add(pid)
        todo.extend(children.get(pid, []))
    return sorted(found - spared), table, reasons, sorted(found & spared)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def signal_all(pids, sig):
    denied = []
    for pid in pids:
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            pass
        except PermissionError:
            denied.append(pid)
            warn("process %d: not permitted to signal it; left running" % pid)
    return denied


def stop_processes(dry, stats):
    t0 = time.monotonic()
    try:
        _stop_processes(dry, stats)
    finally:
        stats["seconds"] = round(time.monotonic() - t0, 2)


def _stop_processes(dry, stats):
    say(
        "processes: looking for tkt's processes "
        + dim("(tkt, bundled tool, uvx, pytest, test leftover, and their children)")
    )
    pids, table, reasons, spared = tkt_pids()
    stats["found"] = len(pids)
    kinds = {}
    for pid in pids:
        kind = "child" if reasons[pid].startswith("child of") else reasons[pid]
        kinds[kind] = kinds.get(kind, 0) + 1
    stats["by_reason"] = kinds
    stats["spared"] = spared
    if spared:
        say("processes: sparing %d that panic runs in or started %s" % (len(spared), dim(" ".join(map(str, spared)))))
    if not pids:
        stats["status"] = "none"
        return say("processes: no tkt processes running; nothing to stop")
    verb = "would stop" if dry else "will stop"
    for pid in pids:
        say("processes: %s %d [%s] %s" % (verb, pid, reasons[pid], dim(table[pid][1][:160])))
    say("processes: %s %d in all" % (verb, len(pids)), kinds)
    if dry:
        stats["status"] = "dry run"
        return say("processes: dry run, left running")
    say("processes: sending TERM to %d %s" % (len(pids), dim("(each gets %ds to exit, then KILL)" % TERM_GRACE)))
    denied = set(signal_all(pids, signal.SIGTERM))
    deadline = time.monotonic() + TERM_GRACE
    left = pids
    while left and time.monotonic() < deadline:
        time.sleep(0.25)
        left = [p for p in left if alive(p)]
    stats["exited_on_term"] = len(pids) - len(left)
    say("processes: %d exited on TERM" % stats["exited_on_term"])
    if left:
        warn("processes: %d ignored TERM; sending KILL: %s" % (len(left), " ".join(map(str, left))))
        denied |= set(signal_all(left, signal.SIGKILL))
        time.sleep(0.25)
        survivors = [p for p in left if alive(p)]
    else:
        survivors = []
    stats["killed"] = len(left) - len(survivors)
    stats["denied"] = sorted(denied)
    stats["survivors"] = survivors
    stats["status"] = "partial" if survivors else "stopped"
    if survivors:
        warn("processes: %d survived KILL and are still running: %s" % (len(survivors), " ".join(map(str, survivors))))
    say("processes: stopped %d of %d" % (len(pids) - len(survivors), len(pids)))


def main(argv):
    if argv[:1] == ["--help"]:
        print(json.dumps(HELP))
        return 0
    if argv not in ([], ["-n"], ["--dry-run"]):
        libtkt.misuse("unknown arguments: %s (only -n)" % " ".join(argv))
    if not os.environ.get("TKT_LIB", "").startswith("/zip/"):
        libtkt.misuse("only the omnibus tkt offers this")
    dry = bool(argv)
    if dry:
        say("dry run: listing what would be stopped; nothing is stopped")
    else:
        say("stopping every tkt container, then every tkt process, for every tracker on this machine")
    stats = {"dry_run": dry, "docker": {}, "processes": {}}
    stop_processes(dry, stats["processes"])
    stop_containers(dry, stats["docker"])
    stats["seconds"] = elapsed()
    d, p = stats["docker"], stats["processes"]
    if dry:
        effect = "would stop %d container(s) and %d process(es)" % (d.get("found", 0), p.get("found", 0))
    else:
        effect = "stopped %d of %d container(s) and %d of %d process(es)" % (
            d.get("stopped", 0),
            d.get("found", 0),
            p.get("found", 0) - len(p.get("survivors", [])),
            p.get("found", 0),
        )
    say("done in %.1fs: %s" % (stats["seconds"], effect), {k: stats[k].get("status") for k in ("docker", "processes")})
    print(json.dumps(stats, indent=2))
    return 0 if all(s.get("status") != "partial" for s in (stats["docker"], stats["processes"])) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
