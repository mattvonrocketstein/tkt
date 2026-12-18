"""hub's command, tkt hub: websocketd in a container, carrying each plugin's websocket.js as a named socket on one
websocket per page. up writes the socket registry and the mounts, then runs the container in the foreground."""

import json
import os
import re
import shutil
import subprocess
import sys

from libtkt import config, die, hub as hublib

USAGE = "usage: tkt hub up | down | ps [--json] | stat [--json] | sockets | version | urn | pages"
HELP = {
    "name": "hub",
    "summary": "websocketd, carrying each plugin's websocket.js as a named socket",
    "commands": [
        {"name": "up", "summary": "the hub in the foreground; the hub service runs this"},
        {"name": "down", "summary": "stop and remove the hub's container"},
        {"name": "ps", "args": "[--json]", "summary": "the hub's containers; --json as json"},
        {"name": "stat", "args": "[--json]", "summary": "the hub's service, containers and sockets; --json as json"},
        {"name": "sockets", "summary": "the sockets the hub would serve, as json"},
        {"name": "version", "summary": "the running hub's websocketd and nginx versions, as json"},
        {"name": "urn", "summary": "the urn runner in the foreground, on the host; the urn service runs this"},
        {"name": "pages", "summary": "plugin pages from one process, in the foreground; the pages service runs this"},
    ],
}

stack = hublib.plugin.compose


def version():
    """The running containers' websocketd and nginx versions: websocketd's from its alpine package, since its own flag
    gives only a dev build marker, and nginx's from its version flag."""
    out = {}
    for key, service, argv, pattern in (
        ("websocketd", "hub", ["apk", "info", "-v"], r"^websocketd-(\S+?)-r\d+$"),
        ("nginx", "ingress", ["nginx", "-v"], r"nginx/(\S+)"),
    ):
        done = stack[service].exec("-T", *argv, capture_output=True, timeout=20)
        found = re.search(pattern, done.stdout + done.stderr, re.M)
        if done.returncode == 0 and found:
            out[key] = found.group(1)
    if not out:
        die("the hub is not running")
    print(json.dumps(out))


def containers():
    """The project's containers, running or not, as compose lists them; none without docker."""
    if not shutil.which("docker"):
        return []
    # asked of docker by the project's label, which needs none of what compose needs to read the stack
    label = "label=com.docker.compose.project=%s" % stack.project
    argv = ["docker", "ps", "--all", "--filter", label, "--format", "{{json .}}"]
    done = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    rows = [json.loads(line) for line in done.stdout.splitlines() if line.strip()] if done.returncode == 0 else []
    out = []
    for c in sorted(rows, key=lambda c: c.get("Names", "")):
        labels = dict(pair.partition("=")[::2] for pair in c.get("Labels", "").split(","))
        out.append(
            {
                "name": c.get("Names", ""),
                "service": labels.get("com.docker.compose.service", ""),
                "image": c.get("Image", ""),
                "state": c.get("State", ""),
                "status": c.get("Status", ""),
                "ports": c.get("Ports", ""),
            }
        )
    return out


def stat(as_json):
    """The hub's service, whether websocketd answers, its containers, and the sockets the plugins contribute."""
    # status exits non-zero with no server running, and still prints its report
    services = json.loads(hublib.tkt("status", "--json", check=False) or "{}").get("services") or []
    service = next((s for s in services if s.get("name") == "hub"), None)
    port = (service or {}).get("port") or hublib.port()
    found = {
        "service": service,
        "websocketd": {"up": hublib.answers(port), "port": port, "url": "ws://127.0.0.1:%d%s" % (port, hublib.MUX)},
        "project": stack.project,
        "docker": bool(shutil.which("docker")),
        "containers": containers(),
        "sockets": [
            {
                "name": c["name"],
                "dir": c["dir"],
                "path": c["path"],
                "mount": c["mount"],
                "description": c["config"].get("description", ""),
                "args": c["config"].get("args") or [],
            }
            for c in hublib.contributions()
        ],
    }
    if as_json:
        return print(json.dumps(found, indent=2))
    if service and service.get("pid"):
        print("hub: the hub service runs as pid %s on port %d" % (service["pid"], port))
    else:
        print("hub: the hub service is %s" % ((service or {}).get("state") or "not configured"))
    print(
        "hub: websocketd %s at %s"
        % ("answers" if found["websocketd"]["up"] else "does not answer", found["websocketd"]["url"])
    )
    if not found["docker"]:
        print("hub: docker is not on PATH")
    for c in found["containers"]:
        print("hub: container %s (%s) is %s" % (c["name"], c["service"], c["status"] or c["state"]))
    for s in found["sockets"]:
        print("hub: socket %s from %s" % (s["name"], s["dir"]))


def main(args):
    verb = args[0] if args else ""
    if verb in ("stat", "status") and args[1:] in ([], ["--json"]):
        return stat(bool(args[1:]))
    if args == ["ps", "--json"]:
        return print(json.dumps(containers(), indent=2))
    if verb == "init":
        sys.exit(stack.init(args[1:]))
    if verb and len(args) > 1:
        die(USAGE, 2)
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
    elif verb == "up":
        sys.exit(stack.up("--no-color"))
    elif verb in ("down", "ps"):
        sys.exit(stack(verb))
    elif verb == "version":
        version()
    elif verb == "urn":
        from libtkt.hub import runner

        port = os.environ.get("TKT_SERVICE_PORT") or config("services.urn.port")
        if not port:
            die("hub: no port for the urn service; run it as the urn service, or give it services.urn.port")
        runner.serve(int(port))
    elif verb == "pages":
        from libtkt import pages

        port = os.environ.get("TKT_SERVICE_PORT") or config("services.pages.port")
        if not port:
            die("hub: no port for the pages service; run it as the pages service, or give it services.pages.port")
        pages.serve(int(port))
    elif verb == "sockets":
        print(json.dumps(hublib.registry()[0], indent=2))
    else:
        die(USAGE, 2)


main(sys.argv[1:])
