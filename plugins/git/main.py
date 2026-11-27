"""git's command, tkt git: cgit from docker-compose.yml over the project's repo, run in the foreground as the git service."""

import json
import shutil
import sys

from libtkt import config, die, note
from libtkt.git import plugin, write_index

stack = plugin.compose

USAGE = "usage: tkt git up | down | ps"
HELP = {
    "name": "git",
    "summary": "cgit over the project's git repo, run under docker and served by the hub under /git/",
    "commands": [
        {"name": "up", "summary": "cgit in the foreground; the git service runs this"},
        {"name": "down", "summary": "stop and remove cgit's container"},
        {"name": "ps", "summary": "cgit's container"},
        {"name": "init", "summary": "build the image, when the git service is enabled; tkt init runs it"},
    ],
}


def main(args):
    verb = args[0] if args else ""
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
        return 0
    if verb == "init":
        if write_index():
            note("path index for xref written")
        if config("services.git.enabled") is not True:
            return 0
        if not shutil.which("docker"):
            note("docker is not on PATH, so the image is not built")
            return 0
        return stack.build("--quiet")
    if verb == "up":
        return stack.up("--no-color", "--force-recreate")
    if verb in ("down", "ps"):
        return stack(verb)
    die(USAGE, 2)


sys.exit(main(sys.argv[1:]))
