"""ircd's command, tkt ircd: Ergo from docker-compose.yml, run in the foreground as the ircd service.

init builds the image when the config enables the ircd service; up runs the stack, down and ps manage it.
"""

import json
import os
import shutil
import sys

from libtkt import config, die, note
from libtkt.ircd import plugin, util

stack = plugin.compose

USAGE = "usage: tkt ircd up | down | ps | version; tkt ircd --help says more"
HELP = {
    "name": "ircd",
    "summary": "the Ergo IRC server for the tracker, run under docker",
    "commands": [
        {"name": "up", "summary": "the server in the foreground; the ircd service runs this"},
        {"name": "down", "summary": "stop and remove the server's container"},
        {"name": "ps", "summary": "the server's container"},
        {"name": "version", "summary": "the running ircd's server name and version, as json"},
        {"name": "init", "summary": "build the image, when the ircd service is enabled; tkt init runs it"},
    ],
}
REPO = os.environ.get("TKT_DB") or ""


def main(args):
    verb = args[0] if args else ""
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
        return 0
    if verb == "version":
        try:
            print(json.dumps(util.server_version()))
        except OSError as e:
            die("no ircd: %s" % e)
        return 0
    if not REPO:
        die("no tracker: run this as tkt ircd")
    if verb == "init":
        if config("services.ircd.enabled") is not True:
            return 0
        if not shutil.which("docker"):
            note("docker is not on PATH, so the image is not built")
            return 0
        note("building the image for compose project %s" % stack.project)
        return stack.build("--quiet")
    if verb == "up":
        return stack.up("--no-color", "--force-recreate")
    if verb == "down":
        return stack.down()
    if verb == "ps":
        return stack.ps()
    die(USAGE, 2)


sys.exit(main(sys.argv[1:]))
