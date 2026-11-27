"""hub's library, imported as from libtkt import hub: the sockets plugins contribute with a websocket.js, and where they go in the
hub's container."""

import functools
import json
import os
import subprocess

import libtkt
from libtkt import Plugin

REPO = os.environ.get("TKT_DB") or ""
STATE_DIR = os.path.join(os.path.dirname(REPO), ".tkt", "hub")
PORT = 18096
PLUGINS_AT = "/opt/plugins"
PROJECT_AT = "/opt/project"


def tkt(*args):
    # through bash, which runs an ape binary that a host's own python cannot exec
    done = subprocess.run(
        ["bash", "-c", '"$@"', "_", os.environ.get("TKT_SELF") or "tkt", *args], capture_output=True, text=True
    )
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or "tkt %s failed" % " ".join(args))
    return done.stdout


def port():
    return int(os.environ.get("TKT_SERVICE_PORT") or libtkt.config("services.hub.port") or PORT)


@functools.lru_cache(maxsize=None)
def found_plugins():
    """Every plugin tkt finds, asked once a process: the listing is the slowest thing a page here waits on."""
    return json.loads(tkt("config", "--plugins") or "{}").get("plugins") or []


def contributions():
    """Each enabled plugin with a websocket.js: its name, host folder, the script's path in the container, and whether
    that folder needs a mount, which one inside the tkt binary does not."""
    found = found_plugins()
    every = libtkt.config("plugins") or {}
    out = []
    for p in found:
        script = (p.get("entries") or {}).get("websocket")
        if not script or p.get("enabled") is False:
            continue
        shipped = script.startswith("/zip/")
        out.append(
            {
                "name": p["name"],
                "dir": p["dir"],
                "mount": not shipped,
                "config": (every.get(p["name"]) or {}).get("websocket") or {},
                "path": script if shipped else "%s/%s/websocket.js" % (PLUGINS_AT, p["name"]),
            }
        )
    return out


def registry():
    """The registry hub.js reads, the mounts of each contributing plugin's folder, and hub.js's folder."""
    found = contributions()
    hub_dir = next((os.path.dirname(c["path"]) for c in found if c["name"] == "hub"), None)
    sockets = {c["name"]: {"plugin": c["name"], "path": c["path"], "config": c["config"]} for c in found}
    mounts = ["%s:%s/%s:ro" % (c["dir"], PLUGINS_AT, c["name"]) for c in found if c["mount"]]
    # the project folder, read-only, for sockets that serve its files: logs under .tkt, a built site
    mounts.append("%s:%s:ro" % (os.path.dirname(os.path.dirname(STATE_DIR)), PROJECT_AT))
    return sockets, mounts, hub_dir


@functools.lru_cache(maxsize=None)
def state():
    """The registry written into the hub's folder for hub.js, once a process; the mounts and hub.js's folder."""
    sockets, mounts, hub_dir = registry()
    if not hub_dir:
        libtkt.die("the hub plugin has no websocket.js, so hub.js has no folder to run from")
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, "sockets.json"), "w") as f:
        json.dump(sockets, f, indent=2)
    return mounts, hub_dir


plugin = Plugin(__file__)
plugin.compose.overlays.append(lambda stack: {"services": {"hub": {"volumes": state()[0]}}})
plugin.compose.env = lambda stack: {"HUB_STATE": STATE_DIR, "HUB_DIR": state()[1]}
