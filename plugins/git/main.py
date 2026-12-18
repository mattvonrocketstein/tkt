"""git's command, tkt git: cgit from docker-compose.yml over the project's repo, run in the foreground as the git service."""

import json
import sys

from libtkt import die, note
from libtkt.git import find_git_dir, plugin

stack = plugin.compose

USAGE = "usage: tkt git up | down | ps"
HELP = {
    "name": "git",
    "summary": "cgit over the project's git repo, run under docker and served by the hub under /_/git/",
    "commands": [
        {"name": "up", "summary": "cgit in the foreground; the git service runs this"},
        {"name": "down", "summary": "stop and remove cgit's container"},
        {"name": "ps", "summary": "cgit's container"},
        {
            "name": "init",
            "args": "[--build]",
            "summary": "build the image, when the git service is enabled; tkt init runs it",
        },
    ],
}


def main(args):
    verb = args[0] if args else ""
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
        return 0
    if verb == "init":
        if args[1:] == ["--build"] and not find_git_dir():
            note("the tracker is not in a git repo, so the git image is not built")
            return 0
        return stack.init(args[1:])
    if verb == "up":
        return stack.up("--no-color")
    if verb in ("down", "ps"):
        return stack(verb)
    die(USAGE, 2)


sys.exit(main(sys.argv[1:]))
