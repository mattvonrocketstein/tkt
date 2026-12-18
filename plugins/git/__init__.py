"""git's library, imported as from libtkt import git: its plugin, whose compose project is cgit over the project's repo."""

import os
import subprocess

from libtkt import Plugin, config, die


def find_git_dir():
    """The common git folder of the repo the tracker sits in, so a worktree shows its main repo's history; None when
    the project is not in a git repo."""
    root = os.path.dirname(os.environ.get("TKT_DB") or "") or "."
    try:
        done = subprocess.run(
            ["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return None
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


def page_for(src) -> str:
    """The git page's address under the site for a git src it can show: its path, its lines as line and its ref as
    branch; empty for a src of another provider. A path with a segment fossil refuses goes as the path field."""
    from urllib.parse import quote, urlencode

    if src.provider != "git":
        return ""
    path, fields = src.path, []
    if any(s[:1] in (".", "-") for s in path.split("/")):
        fields.append(("path", path))
    if src.lines:
        fields.append(("line", src.lines.replace("L", "")))
    if src.ref:
        fields.append(("branch", src.ref))
    at = "" if fields and fields[0][0] == "path" else quote(path, safe="/")
    return "/ext/tkt/plugin/git/%s%s" % (at, "?" + urlencode(fields) if fields else "")


def cgit_for(src) -> str:
    """Cgit's tree page address under the site for a git src, through the git page's redirect: its ref as the branch
    and its first line as the anchor; empty for a src of another provider. A path with a segment fossil refuses goes
    as the p field."""
    from urllib.parse import quote, urlencode

    if src.provider != "git":
        return ""
    rest, fields = "tree/" + src.path, []
    if src.ref:
        fields.append(("h", src.ref))
    if any(s[:1] in (".", "-") for s in rest.split("/")):
        fields.append(("p", rest))
        rest = ""
    line = src.lines.replace("L", "").split("-")[0]
    return "/ext/tkt/plugin/git/cgit/%s%s%s" % (
        quote(rest, safe="/"),
        "?" + urlencode(fields) if fields else "",
        "#n" + line if line else "",
    )


def shows(src) -> bool:
    """Whether the git page can show a src: git's, there in its repo, the plugin enabled and the hub that serves cgit
    answering."""
    import socket

    from libtkt import hub

    if src.provider != "git" or "git" not in (config("plugins") or {}) or not src.exists():
        return False
    try:
        socket.create_connection(("127.0.0.1", hub.port()), timeout=0.3).close()
    except (OSError, TypeError, ValueError):
        return False
    return True


def path_index():
    """The hints xref links paths by, read from git and the config when asked: the project's root, its folder's name,
    its tracked folders and, up to INDEX_LIMIT of them, its tracked files. None for a project with no repo."""
    found = find_git_dir()
    if not found:
        return None
    root = os.path.dirname(found)
    done = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True)
    files = [f for f in done.stdout.split("\0") if f] if done.returncode == 0 else []
    dirs = sorted({"/".join(f.split("/")[:i]) for f in files for i in range(1, f.count("/") + 1)})
    return {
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


plugin = Plugin(__file__)
plugin.compose.env = lambda stack: {
    "TKT_GIT_DIR": git_dir(),
    "TKT_GIT_TITLE": repo_name(),
    "TKT_GIT_IMAGE": plugin.config("image") or "",
}
