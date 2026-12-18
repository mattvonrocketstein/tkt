"""services' command, tkt services: list every service, or start or stop one. The work is tkt's own: list and start
run tkt's service functions in bash, and stop is tkt stop --service, so this plugin adds no service logic of its own."""

import json
import os
import shutil
import subprocess
import sys
import zlib
from typing import Annotated

try:
    from libtkt import Plugin, die
except ImportError:
    sys.exit(
        "services: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

name = os.environ.get("TKT_PLUGIN_NAME") or "services"
plugin = Plugin(name, "the tracker's services: tkt's own server and those the config defines")
NoProbe = Annotated[bool, "skip each service's state"]

# a row line per service, probed in parallel (name, type, state, pid, port, mine, log; a dash when unknown), then plugins and config
list_sh = "\n".join(
    [
        "row() {",
        "  local name=$1 kind=$2 state pid port log=- mine=-",
        '  read -r state pid port <<<"$(service_state "$name" "$kind")"',
        '  [ "$kind" = tkt ] || [ ! -f "$TKT_DIR/$name.log" ] || log=$TKT_DIR/$name.log',
        '  [ "$kind" != monitored ] || ! service_running "$(monitored_started_file "$name")" >/dev/null || mine=1',
        '  if [ "$kind" = monitored ] && [ "$log" = - ] && [ "$pid" != - ]; then log=$(pid_log "$pid"); log=${log:--}; fi',
        '  [ "$kind" != tkt ] || kind=managed',
        '  printf \'row %s %s %s %s %s %s %s\\n\' "$name" "$kind" "$state" "$pid" "$port" "$mine" "$log"',
        "}",
        "cfg_load",
        "list=$(printf 'tkt tkt\\n'; services_kinds all) || exit 1",
        "out=$(mktemp -d) || exit 1",
        "trap 'rm -rf \"$out\"' EXIT",
        "jobs=() n=0",
        "while read -r name kind; do",
        '  [ -n "$name" ] || continue',
        "  n=$((n + 1))",
        '  if [ "${1:-}" = no-probe ]; then [ "$kind" != tkt ] || kind=managed; printf \'row %s %s - - - - -\\n\' "$name" "$kind" >"$out/$n"',
        '  else row "$name" "$kind" >"$out/$n" & jobs+=($!); fi',
        'done <<<"$list"',
        "{ printf 'plugins '; plugin_json | jq -c .plugins; } >\"$out/plugins\" & jobs+=($!)",
        'for j in "${jobs[@]}"; do wait "$j" || exit 1; done',
        'for ((i = 1; i <= n; i++)); do cat "$out/$i"; done',
        'cat "$out/plugins"',
        "printf 'config %s\\n' \"$(cfg_json services '{}' | jq -c .)\"",
    ]
)

# a subprocess that outlives this is killed, so a child stuck before it runs cannot spin for good
LIMIT = 60

# the service hears the server's port as TKT_PORT, as it does under serve
start_sh = "\n".join(
    [
        "kind=$(services_kinds all | awk -v n=\"$1\" '$1 == n { print $2 }')",
        '[ -n "$kind" ] || die "no service named $1"',
        '[ "$kind" = managed ] || [ "$(cfg_json "services.$1.cmd" null)" != null ] || die "the monitored $1 service has no cmd to start it with"',
        '[ "$(service_state "$1" "$kind" | cut -d\' \' -f1)" = down ] || die "the $1 service is already running"',
        "at=$(port_of)",
        'service_up "$1" "$kind"',
    ]
)


def env():
    # fossil answers as a web server while this is set, as it is when a page runs this
    return {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}


def lib(script, *args, capture=False):
    """Run a bash snippet with tkt's functions loaded and this tracker found; its exit status is the snippet's."""
    source = os.environ.get("TKT_LIB") or "tkt"
    full = 'source "$0" || exit 1\nset -eo pipefail\nlocate\nserver_paths\n' + script
    try:
        return subprocess.run(
            ["bash", "-c", full, source, *args],
            env=env(),
            stdin=subprocess.DEVNULL,
            capture_output=capture,
            text=True,
            timeout=LIMIT,
        )
    except subprocess.TimeoutExpired:
        die("tkt's service functions did not answer within %ds" % LIMIT)


def tkt_out(*args):
    """What the tkt that ran this prints for these arguments."""
    tkt = os.environ.get("TKT_SELF") or "tkt"
    try:
        done = subprocess.run(
            [tkt, *args], env=env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=LIMIT
        )
    except subprocess.TimeoutExpired:
        die("tkt %s did not answer within %ds" % (" ".join(args), LIMIT))
    if done.returncode:
        sys.stderr.write(done.stderr)
        sys.exit(done.returncode)
    return done.stdout


def configured(text=None):
    """Every service the merged config names, disabled ones included, by name."""
    cfgs = json.loads(text if text is not None else (tkt_out("config", "services") or "null")) or {}
    return {k: v for k, v in cfgs.items() if isinstance(v, dict)}


def owners(plugins):
    """The plugin each service belongs to, by the service's name: an enabled plugin of its own name, else the first
    whose own config defines it; tkt's own server belongs to none."""
    named, defined = {}, {}
    for p in plugins:
        if not p.get("enabled") or not p.get("dir"):
            continue
        try:
            with open(os.path.join(p["dir"], "tkt.json")) as f:
                own = (json.load(f) or {}).get("services") or {}
        except (OSError, ValueError):
            own = {}
        named[p["name"]] = p["name"]
        for svc in own if isinstance(own, dict) else ():
            defined.setdefault(svc, p["name"])
    found = dict(defined, **named)
    found.pop("tkt", None)
    return found


def act(r, cfg):
    """What a service's start or stop may do now: a monitored one starts only with a cmd, and stops only if tkt started it."""
    down = r["state"] in ("down", "off")
    if r["name"] == "tkt":
        return ""
    if r["type"] == "managed":
        return "start" if down else "stop"
    if down:
        return "start" if cfg.get("cmd") is not None else ""
    return "stop" if r["started"] else ""


def containers():
    """Every container of a tkt compose project, by project name: its compose service, image, image id and state."""
    if not shutil.which("docker"):
        return {}
    try:
        done = subprocess.run(
            ["docker", "ps", "-a", "--filter", "label=com.docker.compose.project", "--format", "json"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=LIMIT,
        )
    except subprocess.TimeoutExpired:
        return {}
    found = {}
    for line in done.stdout.splitlines() if done.returncode == 0 else ():
        c = json.loads(line)
        labels = dict(kv.partition("=")[::2] for kv in (c.get("Labels") or "").split(","))
        found.setdefault(labels.get("com.docker.compose.project"), []).append(
            {
                "service": labels.get("com.docker.compose.service"),
                "image": c.get("Image"),
                "id": (labels.get("com.docker.compose.image") or "").removeprefix("sha256:")[:12] or None,
                "state": c.get("State"),
            }
        )
    return found


def listing(probe=True):
    """Every service with its state, the services config, and the plugins, from one run of tkt's service functions."""
    done = lib(list_sh, *([] if probe else ["no-probe"]), capture=True)
    sys.stderr.write(done.stderr)
    if done.returncode:
        sys.exit(done.returncode)
    keys = ("name", "type", "state", "pid", "port", "started", "log")
    tagged = {}
    for line in done.stdout.splitlines():
        tag, _, rest = line.partition(" ")
        tagged.setdefault(tag, []).append(rest)
    # the log comes last, so a path with spaces stays whole
    found = [
        dict(zip(keys, (None if f == "-" else f for f in line.split(" ", len(keys) - 1))))
        for line in tagged.get("row", [])
    ]
    cfgs = configured((tagged.get("config") or ["{}"])[0])
    plugs = json.loads((tagged.get("plugins") or ["[]"])[0] or "[]")
    plugins = owners(plugs)
    boxes = containers() if probe else {}
    crc = zlib.crc32((os.environ.get("TKT_DB") or "").encode())
    for r in found:
        r["plugin"] = plugins.get(r["name"])
        r["containers"] = boxes.get("tkt-%s-%d" % (r["plugin"], crc), []) if r["plugin"] else []
        r["images"] = " ".join(sorted({"%s=%s" % (c["service"], c["image"]) for c in r["containers"]})) or None
        r["enabled"] = cfgs.get(r["name"], {}).get("enabled") is not False
        # a disabled service that is not running shows as off, and one started by hand shows its real state
        if not r["enabled"] and r["state"] == "down":
            r["state"] = "off"
        r["started"] = r["started"] == "1"
        r["act"] = act(r, cfgs.get(r["name"], {})) if probe else None
        r["config"] = cfgs.get(r["name"], {})
    # monitored services go last, each group keeping its own order
    found.sort(key=lambda r: r["type"] == "monitored")
    return {
        "services": found,
        "config": cfgs,
        "plugins": [{"name": p["name"], "enabled": p.get("enabled"), "dir": p.get("dir")} for p in plugs],
    }


def rows():
    return listing()["services"]


@plugin.command(aliases=["ls"], fields=["name", "type", "state", "pid", "port", "images", "log"])
def list_(*, no_probe: NoProbe = False, plugin: Annotated[str, "only the services this plugin owns"] = ""):
    """Each service, tkt's own first: name, type, state, pid, port, its compose images and log; a disabled one not
    running is off."""
    found = listing(probe=not no_probe)["services"]
    for r in found:
        r["log"] = short(r["log"])
    return [r for r in found if r["plugin"] == plugin] if plugin else found


def short(path):
    """A path relative to the project's folder, or to the home folder as ~, so no user name shows."""
    if not path:
        return path
    root = os.path.dirname(os.environ.get("TKT_DB") or "") or os.getcwd()
    if os.path.commonpath([root, path]) == root:
        return os.path.relpath(path, root)
    home = os.path.expanduser("~")
    return "~/" + os.path.relpath(path, home) if os.path.commonpath([home, path]) == home else path


@plugin.command(hidden=True)
def state(*, no_probe: NoProbe = False):
    """The services with their state, the services config and the plugins, as json for the services page."""
    return listing(probe=not no_probe)


def config_file():
    done = lib('printf "%s" "$CONFIG_FILE"', capture=True)
    if done.returncode or not done.stdout:
        die("cannot find the project's config file")
    return done.stdout


def set_enabled(svc, on):
    """Write services.<name>.enabled into the project's own config, which wins over what any plugin's config says."""
    path = config_file()
    try:
        with open(path) as f:
            cfg = json.load(f)
    except FileNotFoundError:
        cfg = {}
    except ValueError as e:
        die("%s is not valid json: %s" % (path, e))
    services = cfg.setdefault("services", {})
    entry = services.get(svc) if isinstance(services.get(svc), dict) else {}
    entry["enabled"] = on
    services[svc] = entry
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d" % (path, os.getpid())
    with open(tmp, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def turn(svc, on):
    if svc == "tkt":
        die("tkt's own server cannot be turned off")
    cfgs = configured()
    if svc not in cfgs:
        die("no service named %s" % svc)
    kind = cfgs[svc].get("type") or ("managed" if cfgs[svc].get("cmd") is not None else "monitored")
    if kind != "managed":
        die("%s is a %s service; only a managed one is turned on or off" % (svc, kind))
    if not on:
        # once off, tkt no longer lists it, so a running one is stopped first or nothing would stop it later
        r = next((r for r in rows() if r["name"] == svc), None)
        if r and r["type"] == "managed" and r["state"] == "up":
            do_stop(svc)
    set_enabled(svc, on)
    sys.stderr.write("%s: %s is %s in %s\n" % (name, svc, "enabled" if on else "disabled", config_file()))
    if on:
        # turning a managed service on starts it, as its start button does; a failed start leaves it enabled
        r = next((r for r in rows() if r["name"] == svc), None)
        if r and r["type"] == "managed" and r["state"] == "down":
            do_start(svc)


def do_start(svc):
    return lib(start_sh, svc).returncode


def do_stop(svc, down=False):
    tkt = os.environ.get("TKT_SELF") or "tkt"
    try:
        return subprocess.run(
            [tkt, "stop", "--service", svc, *(["--down"] if down else [])],
            env=env(),
            stdin=subprocess.DEVNULL,
            timeout=LIMIT,
        ).returncode
    except subprocess.TimeoutExpired:
        die("stopping %s did not finish within %ds" % (svc, LIMIT))


@plugin.command(writes=True)
def start(service: str):
    """Start one stopped service, managed or monitored with a cmd; the server and the others keep running."""
    sys.exit(do_start(service))


@plugin.command(writes=True)
def stop(service: str, *, down: Annotated[bool, "also remove its containers"] = False):
    """Stop one service, as tkt stop --service does; a monitored one only if tkt started it."""
    sys.exit(do_stop(service, down))


@plugin.command(writes=True)
def enable(service: str):
    """Set the service's enabled to true in the project's config, then start it if it is managed."""
    turn(service, True)


@plugin.command(writes=True)
def disable(service: str):
    """Stop the service if it runs, then set its enabled to false in the project's config."""
    turn(service, False)


if __name__ == "__main__":
    plugin.main()
