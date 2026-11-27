"""hub's command, tkt hub: websocketd in a container, carrying each plugin's websocket.js as a named socket on one
websocket per page. up writes the socket registry and the mounts, then runs the container in the foreground."""

import json
import re
import sys

from libtkt import die, hub as hublib

USAGE = "usage: tkt hub up | down | ps | sockets | version"
HELP = {
    "name": "hub",
    "summary": "websocketd, carrying each plugin's websocket.js as a named socket",
    "commands": [
        {"name": "up", "summary": "the hub in the foreground; the hub service runs this"},
        {"name": "down", "summary": "stop and remove the hub's container"},
        {"name": "ps", "summary": "the hub's container"},
        {"name": "sockets", "summary": "the sockets the hub would serve, as json"},
        {"name": "version", "summary": "the running hub's websocketd and nginx versions, as json"},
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


def main(args):
    verb = args[0] if args else ""
    if verb == "init" or (verb and len(args) > 1):
        return None if verb == "init" else die(USAGE, 2)
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
    elif verb == "up":
        sys.exit(stack.up("--no-color", "--force-recreate"))
    elif verb in ("down", "ps"):
        sys.exit(stack(verb))
    elif verb == "version":
        version()
    elif verb == "sockets":
        print(json.dumps(hublib.registry()[0], indent=2))
    else:
        die(USAGE, 2)


main(sys.argv[1:])
