"""wiki: the tracker's project wiki, as a tkt plugin. tkt runs it for `tkt wiki ...`; its init seeds the pages agents
start from, agents/Home and the templates, from its data folder. Its commands are read from the functions below by tkt's Plugin."""

import os
import re
import subprocess
import sys
import tempfile
from typing import Annotated, Literal

try:
    from libtkt import Plugin, die, note
except ImportError:
    sys.exit("wiki: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)")

MIME = ("--mimetype", "text/x-markdown")
REPO = os.environ.get("TKT_DB") or ""
DATA = os.path.join(os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__)), "data")
Base = Annotated[str, "refuse the write when the page changed since this version"]
File = Annotated[str, "read the page's text from this file instead of stdin"]
Force = Annotated[bool, "allow writing agents/ pages, or copying a page that is not a template"]

plugin = Plugin(
    __file__,
    "the project wiki: markdown pages agents keep current",
    notes=[
        "--base refuses the write when the page changed since that version. agents/ pages steer agents and need --force,"
        " as does copying a page that is not a template."
    ],
)


def env():
    # fossil answers as a web server while this is set, as it is when a page runs this
    return {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}


def tkt(*args):
    """The tkt that ran this plugin, run with these arguments; it finds the tracker and the fossil to use."""
    return subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", *args],
        env=env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


def fossil(*args):
    return tkt("run", *args)


def fx(*args):
    """fossil's output for these arguments, failing the command when fossil fails."""
    done = fossil(*args)
    if done.returncode:
        die("fossil %s failed: %s" % (args[0] + " " + args[1], done.stderr.strip()))
    return done.stdout


def lit(s):
    return "'%s'" % s.replace("'", "''")


def rows(query):
    import json

    done = tkt("sql", "--json", query)
    if done.returncode:
        die("query failed: %s" % done.stderr.strip())
    return json.loads(done.stdout or "[]")


def check_name(page):
    if not page:
        die("a page name is required")
    if page.startswith("/") or page.endswith("/") or "//" in page:
        die("bad page name: %s" % page)
    if page.split("/", 1)[0] in ("branch", "tag", "checkin") and "/" in page:
        die("fossil reserves the %s/ prefix for its own notes; pick another name" % page.split("/", 1)[0])


def versions(page):
    """Every version of a page, newest first: its uuid, its mark (- for an emptied one), when, and by whom."""
    return rows(
        "select b.uuid as uuid, substr(e.comment,1,1) as mark, datetime(e.mtime) as updated, e.user as user"
        " from event e join blob b on b.rid=e.objid where e.type='w' and substr(e.comment,1,1) in ('+',':','-')"
        " and substr(e.comment,2)=%s order by e.mtime desc, e.objid desc;" % lit(page)
    )


def exists(page):
    found = versions(page)
    return bool(found) and found[0]["mark"] != "-"


def current(page):
    found = versions(page)
    return found[0]["uuid"][:10] if found else ""


def pick_version(page, given):
    """The one version of a page whose uuid starts with what was given."""
    if not re.fullmatch(r"[0-9a-f]{4,64}", given):
        die("not a version: %s; tkt wiki history %s lists them" % (given, page))
    hits = [v for v in versions(page) if v["uuid"].startswith(given)]
    if len(hits) != 1:
        die("%s matches no single version of %s; tkt wiki history %s lists them" % (given, page, page))
    return hits[0]


def version_text(uuid):
    """A version's text, from the W card of its artifact, which counts the text in bytes."""
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", "run", "artifact", uuid],
        env=env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
    )
    if done.returncode:
        die("could not read version %s: %s" % (uuid[:10], done.stderr.decode(errors="replace").strip()))
    m = re.search(rb"^W (\d+)\n", done.stdout, re.M)
    if not m:
        die("version %s has no text card" % uuid[:10])
    return done.stdout[m.end() : m.end() + int(m.group(1))].decode(errors="replace").rstrip("\n")


def guard(page, base, force):
    """A write needs --force for agents/ pages, which agents are told not to edit, and --base must match the latest version."""
    if page.startswith("agents/") and not force:
        die("%s steers agents and is edited by humans; pass --force if you were asked to change it" % page)
    if not base:
        return
    cur = current(page)
    if cur and cur.startswith(base):
        return
    die(
        "%s changed since version %s (now %s); run tkt wiki show %s and redo the edit"
        % (page, base, cur or "absent", page)
    )


def write(page, body):
    """A new version of the page; an empty body empties it, which is how fossil removes a page."""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write(body + "\n" if body else "")
    try:
        fx("wiki", "commit" if versions(page) else "create", page, f.name, *MIME)
    finally:
        os.unlink(f.name)


def xref(text):
    """A bracketed hash renders flat under markdown; link format 8 makes the url the display text."""
    return re.sub(r"\[([0-9a-f]{6,40})\]", r"[](\1)", text)


def editor():
    """The page from the user's editor, when stdin is a terminal and an editor is set; else nothing."""
    ed = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if not ed:
        return ""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        name = f.name
    try:
        with open("/dev/tty") as tin, open("/dev/tty", "w") as tout:
            subprocess.run(["sh", "-c", '%s "$1"' % ed, ed, name], stdin=tin, stdout=tout)
        with open(name) as f:
            return f.read()
    finally:
        os.unlink(name)


def export(page):
    return fx("wiki", "export", page).rstrip("\n")


def missing(page):
    die("no wiki page %s; tkt wiki list shows them" % page)


def seed_from(root):
    """Each <root>/<page>.md is the wiki page <page>, so a folder mirrors page names (agents/Home.md, templates/Style.md).
    A missing page is created and never touched again: agents/Home steers agents, templates/* are starting points."""
    if not os.path.isdir(root):
        return
    for path in sorted(os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs if f.endswith(".md")):
        page = os.path.relpath(path, root)[: -len(".md")]
        if fossil("wiki", "export", page).returncode == 0:
            continue
        if fossil("wiki", "create", page, path, *MIME).returncode:
            raise OSError(page)


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Seed the agent home and template pages."""
    if not REPO or not os.path.isfile(REPO):
        die("no tracker at %s; run tkt init first" % (REPO or "TKT_DB"))
    try:
        seed_from(DATA)
    except OSError:
        note("agent home and template pages: seeding them failed")
    note("ready at %s" % REPO)


@plugin.command(hidden=True, writes=True)
def seed(folder: str):
    """Create the pages a plugin's wiki folder holds that the wiki lacks; tkt init runs it for each plugin that has one."""
    try:
        seed_from(folder)
    except OSError as e:
        die("seeding %s failed at page %s" % (folder, e))


@plugin.command(aliases=["ls"], fields=["page", "size", "updated"])
def list_(prefix: str = ""):
    """The pages, or those under a prefix: name, size and last update."""
    pre = prefix.rstrip("/")
    where = "and (page=%s or substr(page,1,%d)=%s)" % (lit(pre), len(pre) + 1, lit(pre + "/")) if pre else ""
    return rows(
        "with w as (select substr(comment,2) as page, comment, mtime, objid, row_number() over (partition by substr(comment,2)"
        " order by mtime desc, objid desc) as n from event where type='w' and substr(comment,1,1) in ('+',':','-'))"
        " select page, (select size from blob where rid=w.objid) as size, datetime(mtime) as updated from w"
        " where n=1 and comment not like '-%%' %s order by page collate nocase;" % where
    )


@plugin.command(aliases=["get"])
def show(page: str, *, version: Annotated[str, "an earlier version to show instead"] = ""):
    """A page's text, or an earlier version's; the current version, which put --base wants, goes to stderr."""
    check_name(page)
    if version:
        v = pick_version(page, version)
        note(
            "%s as of version %s, %s; it is now at version %s"
            % (page, v["uuid"][:10], v["updated"], current(page) or "absent")
        )
        return version_text(v["uuid"])
    if not exists(page):
        missing(page)
    cur = current(page)
    note("%s is at version %s; tkt wiki put %s --base %s refuses if it changes first" % (page, cur, page, cur))
    return fx("wiki", "export", page)


@plugin.command(aliases=["log"], fields=["version", "updated", "user", "removed"])
def history(page: str):
    """Every version of a page, newest first: version, time, user, and whether it was a removal."""
    check_name(page)
    found = versions(page)
    if not found:
        missing(page)
    return [
        {"version": v["uuid"][:10], "updated": v["updated"], "user": v["user"], "removed": v["mark"] == "-"}
        for v in found
    ]


@plugin.command(writes=True)
def put(page: str, *, base: Base = "", force: Force = False, file: File = ""):
    """Create or replace a page from a file, else stdin, else the user's editor."""
    check_name(page)
    guard(page, base, force)
    if file:
        try:
            with open(file, encoding="utf-8") as f:
                body = f.read()
        except OSError as e:
            die("cannot read %s: %s" % (file, e.strerror))
    else:
        body = None if sys.stdin.isatty() else sys.stdin.read()
    body = xref(editor() if body is None else body).rstrip("\n")
    if not body.strip():
        die("nothing on stdin; to retire a page use tkt wiki rm")
    there = exists(page)
    if there and export(page) == body:
        note("%s is unchanged" % page)
        return None
    write(page, body)
    note("%s %s, now at version %s" % ("updated" if there else "created", page, current(page)))


@plugin.command(writes=True)
def undo(page: str, *, base: Base = "", force: Force = False):
    """Write the version before the latest back as a new version; nothing is lost, and a second undo redoes."""
    check_name(page)
    found = versions(page)
    if not found:
        missing(page)
    if len(found) < 2:
        die("%s has only one version; there is nothing to undo" % page)
    guard(page, base, force)
    cur, prev = found[0], found[1]
    body = "" if prev["mark"] == "-" else version_text(prev["uuid"])
    write(page, body)
    note(
        "undid version %s of %s: now at version %s, with the text of %s%s; tkt wiki undo %s again redoes it"
        % (cur["uuid"][:10], page, current(page), prev["uuid"][:10], " (removed)" if not body else "", page)
    )


@plugin.command(writes=True)
def rm(page: str, *, base: Base = "", force: Force = False):
    """Retire a page; its history stays in fossil."""
    check_name(page)
    if not exists(page):
        missing(page)
    guard(page, base, force)
    write(page, "")
    note("removed %s; its history stays in fossil" % page)


@plugin.command(aliases=["cp"], writes=True)
def copy(page: str, new_page: str, *, force: Force = False):
    """Start a page from a templates/ page."""
    check_name(page)
    check_name(new_page)
    if not exists(page):
        missing(page)
    # copying is for starting a page from a template; any other copy is usually a rename gone wrong
    if not page.startswith("templates/") and not force:
        die("%s is not a template; copying it duplicates its content, so pass --force if that is what you want" % page)
    if exists(new_page):
        die("%s already exists; use tkt wiki put %s to replace it" % (new_page, new_page))
    if new_page.startswith("agents/") and not force:
        die("%s steers agents and is edited by humans; pass --force if you were asked to create it" % new_page)
    write(new_page, export(page))
    note("copied %s to %s, now at version %s" % (page, new_page, current(new_page)))


if __name__ == "__main__":
    plugin.main()
