"""git's library, imported as from libtkt import git: its plugin, whose compose project is cgit over the project's repo."""

import json
import os
import subprocess

from libtkt import Plugin, config, die


def find_git_dir():
    """The common git folder of the repo the tracker sits in, so a worktree shows its main repo's history; None when
    the project is not in a git repo."""
    root = os.path.dirname(os.environ.get("TKT_DB") or "") or "."
    done = subprocess.run(
        ["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True
    )
    return done.stdout.strip() if done.returncode == 0 else None


def git_dir():
    """find_git_dir, or an exit when there is no repo."""
    found = find_git_dir()
    if not found:
        die("the tracker at %s is not in a git repo" % (os.path.dirname(os.environ.get("TKT_DB") or "") or "."))
    return found


def repo_name():
    """The repo's name in cgit: its folder's."""
    return os.path.basename(os.path.dirname(git_dir()))


INDEX_LIMIT = 50000


def index_file():
    return os.path.join(os.path.dirname(os.environ.get("TKT_DB") or ""), ".tkt", "git", "paths.json")


def write_index():
    """The hints xref links paths by, written at init: the project's root, its folder's name, its tracked folders and,
    up to INDEX_LIMIT of them, its tracked files. Nothing for a project with no repo."""
    found = find_git_dir()
    if not found:
        return None
    root = os.path.dirname(found)
    done = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True)
    files = [f for f in done.stdout.split("\0") if f] if done.returncode == 0 else []
    dirs = sorted({"/".join(f.split("/")[:i]) for f in files for i in range(1, f.count("/") + 1)})
    out = {
        "root": root,
        "name": os.path.basename(root),
        "dirs": dirs,
        "files": files if len(files) <= INDEX_LIMIT else [],
        "partial": len(files) > INDEX_LIMIT,
        "aliases": [a for a in (config("plugins.git.xref.aliases") or []) if isinstance(a, str)],
        "enabled": config("plugins.git.xref.enabled") is not False,
        "frames": config("plugins.git.xref.frames") is True,
        "bare": config("plugins.git.xref.bare") is True,
    }
    path = index_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    return path


plugin = Plugin(__file__)
plugin.compose.env = lambda stack: {"TKT_GIT_DIR": git_dir(), "TKT_GIT_TITLE": repo_name()}
