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
        "%s changed since version %s (now %s); read it again with tkt wiki show %s, or lex, and redo the edit"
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


def seed_tags(root):
    """Each page <root>/tags.json names gets its tags there, when the page exists and has no tags yet."""
    import json

    path = os.path.join(root, "tags.json")
    if not os.path.isfile(path) or not rows("select 1 from sqlite_master where name='fx_wiki_metadata';"):
        return
    with open(path) as f:
        wanted = json.load(f)
    for page, words in wanted.items():
        if exists(page) and not meta_of(page).get("tags"):
            meta_upsert(page, "json_set(meta, '$.tags', json(%s))" % lit(json.dumps(words)))


def seed_meta(root):
    """Each page <root>/meta.json names gets each key there that its metadata lacks, when the page exists."""
    import json

    path = os.path.join(root, "meta.json")
    if not os.path.isfile(path) or not rows("select 1 from sqlite_master where name='fx_wiki_metadata';"):
        return
    with open(path) as f:
        wanted = json.load(f)
    for page, keys in wanted.items():
        if not exists(page):
            continue
        have = meta_of(page)
        sets = ["%s, json(%s)" % (meta_path(k), lit(json.dumps(v))) for k, v in keys.items() if k not in have]
        if sets:
            meta_upsert(page, "json_set(meta, %s)" % ", ".join(sets))


def subsystems():
    """The subsystems the config names and the tickets use, each once."""
    import json

    done = tkt("config", "subsystems")
    named = json.loads(done.stdout or "[]") if done.returncode == 0 else []
    used = [
        r["s"] for r in rows("select distinct trim(subsystem) as s from ticket where trim(coalesce(subsystem,''))<>'';")
    ]
    return sorted({s for s in [*(named or []), *used] if isinstance(s, str) and s.strip()})


def seed_subsystems():
    """A System/<name> page from templates/System for each subsystem that has none."""
    if not exists("templates/System"):
        return
    known = subsystems()
    for name in known:
        page = "System/" + name
        if "/" in name or versions(page):
            continue
        template_new("System", page, "name=" + name, force=True)
    for r in list_("System"):
        if r["page"].startswith("System/") and r["page"][len("System/") :] not in known:
            note("%s names no subsystem the config or any ticket uses" % r["page"])


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Seed the agent home and template pages."""
    if not REPO or not os.path.isfile(REPO):
        die("no tracker at %s; run tkt init first" % (REPO or "TKT_DB"))
    try:
        seed_from(DATA)
    except OSError:
        note("agent home and template pages: seeding them failed")
    with open(os.path.join(os.path.dirname(DATA), "sql", "schema.sql")) as f:
        schema = f.read()
    # as text: a file inside the omnibus build has no descriptor a child process can inherit
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", "run", "sql"], env=env(), input=schema, capture_output=True, text=True
    )
    if done.returncode or sql_errors(done.stderr):
        die("wiki schema: %s" % sql_errors(done.stderr))
    seed_tags(DATA)
    seed_meta(DATA)
    seed_subsystems()
    note("ready at %s" % os.path.relpath(REPO))


@plugin.command(hidden=True, writes=True)
def seed(folder: str):
    """Create the pages a plugin's wiki folder holds that the wiki lacks; tkt init runs it for each plugin that has one."""
    try:
        seed_from(folder)
    except OSError as e:
        die("seeding %s failed at page %s" % (folder, e))
    seed_tags(folder)
    seed_meta(folder)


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


@plugin.command(fields=["page", "tags"])
def tags(page: str = ""):
    """Each tagged page's tags, or one page's, from the tags list in its metadata."""
    where = " and page=%s" % lit(page) if page else ""
    return rows(
        "select page, (select group_concat(value, ' ') from json_each(meta, '$.tags')) as tags from fx_wiki_metadata"
        " where json_array_length(meta, '$.tags')>0%s order by page collate nocase;" % where
    )


@plugin.command(writes=True)
def tag(page: str, *words: str, clear: Annotated[bool, "empty the page's tags"] = False):
    """Set a page's tags, replacing what it had: the tags list in its metadata, which edits to the page keep."""
    import json

    check_name(page)
    if not exists(page):
        missing(page)
    value = " ".join(words).split()
    if not value and not clear:
        die("no tags given; use --clear to empty the set")
    if value:
        meta_upsert(page, "json_set(meta, '$.tags', json(%s))" % lit(json.dumps(value)))
    else:
        meta_rm(page, "tags")


KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")


def sql_errors(stderr):
    """Stderr of a tkt run sql call without tkt's own info notes, which are not errors."""
    return "\n".join(ln for ln in stderr.strip().splitlines() if not re.search(r"\sINFO\s+tkt:", ln))


def sql_write(stmt):
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", "run", "sql"], env=env(), input=stmt, capture_output=True, text=True
    )
    if done.returncode or sql_errors(done.stderr):
        die("metadata write failed: %s" % sql_errors(done.stderr))


def meta_path(key):
    if not KEY.fullmatch(key):
        die("not a metadata key: %s" % key)
    return lit('$."%s"' % key)


def meta_value(raw):
    """A value as json when it parses as json, else as a string."""
    import json

    try:
        return "json(%s)" % lit(json.dumps(json.loads(raw)))
    except ValueError:
        return lit(raw)


def meta_of(page):
    import json

    found = rows("select meta from fx_wiki_metadata where page=%s;" % lit(page))
    return json.loads(found[0]["meta"]) if found else {}


def meta_upsert(page, expr):
    """The page's metadata set to expr, which reads the old object as meta; one statement either way."""
    sql_write(
        "insert or ignore into fx_wiki_metadata(page) values(%s);"
        " update fx_wiki_metadata set meta=%s, mtime=datetime('now') where page=%s;" % (lit(page), expr, lit(page))
    )


def meta_started_from(page, src):
    """The new page's metadata naming src as its template, with src's tags as they stand now."""
    import json

    expr = "json_set(meta, '$.template', %s)" % lit(src)
    got = meta_of(src).get("tags")
    if isinstance(got, list) and got:
        expr = "json_set(%s, '$.tags', json(%s))" % (expr, lit(json.dumps(got)))
    meta_upsert(page, expr)


@plugin.command()
def meta(page: str, key: str = ""):
    """A page's metadata as a json object, empty when it has none; or one key's value. It belongs to the page's name,
    not a version, so edits keep it."""
    check_name(page)
    if not key:
        return meta_of(page)
    import json

    found = rows(
        "select json_extract(meta, %s) as v, json_type(meta, %s) as t from fx_wiki_metadata where page=%s"
        " and json_type(meta, %s) is not null;" % (meta_path(key), meta_path(key), lit(page), meta_path(key))
    )
    if not found:
        die("%s has no metadata key %s" % (page, key))
    v, t = found[0]["v"], found[0]["t"]
    return {"true": True, "false": False, "null": None}.get(t, json.loads(v) if t in ("object", "array") else v)


@plugin.command(writes=True)
def meta_set(page: str, *pairs: Annotated[str, "key=value; a value that parses as json is kept as json, else as text"]):
    """Set keys of a page's metadata, keeping the others; with no pairs, replace it all with a json object from
    stdin. Prints the metadata after."""
    import json

    check_name(page)
    if not exists(page):
        missing(page)
    if pairs:
        sets = []
        for p in pairs:
            key, eq, val = p.partition("=")
            if not eq:
                die("not a key=value: %s" % p)
            if key == "singleton" and not page.startswith("templates/"):
                die("%s is not a template; only a templates/ page is a singleton" % page)
            sets.append("%s, %s" % (meta_path(key), meta_value(val)))
        meta_upsert(page, "json_set(meta, %s)" % ", ".join(sets))
    else:
        raw = "" if sys.stdin.isatty() else sys.stdin.read()
        try:
            obj = json.loads(raw)
        except ValueError:
            die("no key=value given, and stdin is not a json object")
        if not isinstance(obj, dict):
            die("metadata is a json object, not %s" % type(obj).__name__)
        if "singleton" in obj and not page.startswith("templates/"):
            die("%s is not a template; only a templates/ page is a singleton" % page)
        meta_upsert(page, "json(%s)" % lit(json.dumps(obj)))
    return meta_of(page)


@plugin.command(writes=True)
def meta_rm(page: str, *keys: str):
    """Remove keys from a page's metadata, or all of it when none are given. Prints the metadata after."""
    check_name(page)
    if keys:
        sql_write(
            "update fx_wiki_metadata set meta=json_remove(meta, %s), mtime=datetime('now') where page=%s;"
            " delete from fx_wiki_metadata where page=%s and meta='{}';"
            % (", ".join(meta_path(k) for k in keys), lit(page), lit(page))
        )
    else:
        sql_write("delete from fx_wiki_metadata where page=%s;" % lit(page))
    return meta_of(page)


def drop_child(child):
    """The child taken out of every children list that holds it, as statements."""
    return (
        "update fx_wiki_metadata set meta=json_set(meta, '$.children', json((select json_group_array(value)"
        " from json_each(meta, '$.children') where value<>%s))), mtime=datetime('now')"
        " where exists(select 1 from json_each(meta, '$.children') where value=%s);" % (lit(child), lit(child))
    )


@plugin.command(writes=True)
def link(parent: str, child: str):
    """Make a page another's child: the child's parent is set, replacing any it had, and the parent's children
    list it once. Prints the parent's metadata after."""
    for p in (parent, child):
        check_name(p)
        if not exists(p):
            missing(p)
    if parent == child:
        die("a page cannot be its own child")
    sql_write(
        "insert or ignore into fx_wiki_metadata(page) values(%s), (%s);" % (lit(parent), lit(child))
        + drop_child(child)
        + " update fx_wiki_metadata set meta=json_set(meta, '$.parent', %s), mtime=datetime('now') where page=%s;"
        % (lit(parent), lit(child))
        + " update fx_wiki_metadata set meta=json_set(meta, '$.children', json(json_insert(coalesce("
        "json_extract(meta, '$.children'), '[]'), '$[#]', %s))), mtime=datetime('now') where page=%s;"
        % (lit(child), lit(parent))
    )
    return meta_of(parent)


@plugin.command(writes=True)
def unlink(child: str):
    """Take a page from under its parent: its parent unset, and it gone from the parent's children."""
    check_name(child)
    sql_write(
        drop_child(child)
        + " update fx_wiki_metadata set meta=json_remove(meta, '$.parent'), mtime=datetime('now') where page=%s;"
        % lit(child)
    )
    return meta_of(child)


@plugin.command(hidden=True, writes=True)
def meta_migrate():
    """Move each page's first-line template comment into its metadata and drop the comment, and link a page with no
    parent under the page its name is below, as notes/Plan/next under notes/Plan; the pages it changed."""
    done = []
    names = {p["page"] for p in list_()}
    for page in sorted(names):
        text = export(page)
        m = MARK.match(text)
        if m:
            if not meta_of(page).get("template"):
                meta_upsert(page, "json_set(meta, '$.template', %s)" % lit(m.group(1)))
            write(page, text[m.end() :])
        up = page.rsplit("/", 1)[0] if "/" in page else ""
        linked = up in names and "parent" not in meta_of(page)
        if linked:
            link(up, page)
        if m or linked:
            done.append(page)
    note("moved template comments into metadata and linked children: %d pages changed" % len(done))
    return done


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
    put_text(page, editor() if body is None else body)


def put_text(page, body):
    """Write a page's new text, unless it is empty or unchanged; its version after. The caller guards it first."""
    body = xref(body).rstrip("\n")
    if not body.strip():
        die("nothing on stdin; to retire a page use tkt wiki rm")
    there = exists(page)
    if there and export(page) == body:
        note("%s is unchanged" % page)
        return current(page)
    write(page, body)
    if not there:
        implied_links(page)
    note("%s %s, now at version %s" % ("updated" if there else "created", page, current(page)))
    return current(page)


def implied_links(page):
    """A new page linked as its name implies: under the page its name is below, and over the pages directly below
    it that have no parent yet."""
    up = page.rsplit("/", 1)[0] if "/" in page else ""
    if up and exists(up) and "parent" not in meta_of(page):
        link(up, page)
    for p in list_(page):
        below = p["page"]
        if below != page and "/" not in below[len(page) + 1 :] and "parent" not in meta_of(below):
            link(page, below)


@plugin.command(writes=True, aliases=("note",))
def annotate(
    page: str,
    *,
    by: Annotated[str, "who wrote it, as <kind>:<name>, such as bot:diagrammer"] = "",
    actor: Annotated[str, "the tool, bot or role that made it, by urn"] = "",
    at: Annotated[str, "the section to place it in instead, by its anchor or its heading's slug"] = "",
    force: Force = False,
):
    """Annotate a page: append a section from stdin, headed by who wrote it, what it ran and when, with an anchor of
    its own; or, given --at, place it after that section's own text, replacing what the same author placed there
    before. Prints the anchor."""
    import datetime

    check_name(page)
    guard(page, "", force)
    if not exists(page):
        missing(page)
    if by and not re.fullmatch(r"[a-z][a-z0-9-]*:[A-Za-z0-9_-]+", by):
        die("not an author: %s (expected <kind>:<name>, as bot:diagrammer)" % by)
    if actor and not re.fullmatch(r"urn:tkt:[a-z][a-z0-9-]*:[A-Za-z0-9:_/.-]+", actor):
        die("not an actor urn: %s (expected urn:tkt:<kind>:<id>, as urn:tkt:tool:openspec:propose)" % actor)
    body = ("" if sys.stdin.isatty() else sys.stdin.read()).strip("\n")
    if not body.strip():
        die("nothing on stdin")
    if at:
        from libtkt import markdown
        from libtkt.urn import Urn

        try:
            made, anchor = markdown.place(export(page), at, body, Urn.note_key(by))
        except ValueError as e:
            die("%s: %s" % (page, e))
        write(page, made)
        print(anchor)
        return
    now = datetime.datetime.now(datetime.timezone.utc)
    anchor = "note-" + now.strftime("%Y%m%dT%H%M%SZ")
    head = " · ".join(["Note"] + [x for x in (by, actor) if x] + [now.strftime("%Y-%m-%d %H:%M UTC")])
    write(page, '%s\n\n<a id="%s"></a>\n## %s\n\n%s' % (export(page), anchor, head, body))
    print(anchor)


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
    """Retire a page and drop its metadata, and its place in a parent's children; its history stays in fossil."""
    check_name(page)
    if not exists(page):
        missing(page)
    guard(page, base, force)
    write(page, "")
    sql_write("delete from fx_wiki_metadata where page=%s; %s" % (lit(page), drop_child(page)))
    note("removed %s and its metadata; its history stays in fossil" % page)


ARCHIVE = "Archive/"


@plugin.command(writes=True, fields=["page", "size", "updated"])
def archive(verb: Literal["ls", "clean"] = "ls"):
    """The pages under Archive/, where a retired page is moved: ls lists them; clean retires each, as rm does, and
    lists what it retired."""
    found = [r for r in list_(ARCHIVE) if r["page"].startswith(ARCHIVE)]
    if verb == "clean":
        for r in found:
            rm(r["page"])
    return found


@plugin.command(aliases=["cp"], writes=True)
def copy(page: str, new_page: str, *, force: Force = False):
    """Start a page from a templates/ page, as template-new does; any other page copies only with --force."""
    check_name(page)
    check_name(new_page)
    if not exists(page):
        missing(page)
    if page.startswith("templates/"):
        return template_new(page, new_page, force=force)
    # copying is for starting a page from a template; any other copy is usually a rename gone wrong
    if not page.startswith("templates/") and not force:
        die("%s is not a template; copying it duplicates its content, so pass --force if that is what you want" % page)
    if exists(new_page):
        die("%s already exists; use tkt wiki put %s to replace it" % (new_page, new_page))
    if new_page.startswith("agents/") and not force:
        die("%s steers agents and is edited by humans; pass --force if you were asked to create it" % new_page)
    write(new_page, export(page))
    note("copied %s to %s, now at version %s" % (page, new_page, current(new_page)))


@plugin.command(writes=True)
def mv(page: str, new_page: str, *, base: Base = "", force: Force = False):
    """Rename a page: its text and tags start the new name, which records the old one as renamed_from in its
    metadata, and the old name is retired with its history."""
    check_name(page)
    check_name(new_page)
    if not exists(page):
        missing(page)
    if exists(new_page):
        die("%s already exists; pick another name, or retire it first with tkt wiki rm %s" % (new_page, new_page))
    guard(page, base, force)
    guard(new_page, "", force)
    write(new_page, export(page))
    old, new = lit(page), lit(new_page)
    sql_write(
        "delete from fx_wiki_metadata where page=%s; update fx_wiki_metadata set page=%s where page=%s;"
        " update fx_wiki_metadata set meta=json_set(meta, '$.parent', %s) where json_extract(meta, '$.parent')=%s;"
        " update fx_wiki_metadata set meta=json_set(meta, '$.template', %s) where json_extract(meta, '$.template')=%s;"
        " update fx_wiki_metadata set meta=json_set(meta, '$.children', json((select json_group_array("
        "case when value=%s then %s else value end) from json_each(meta, '$.children'))))"
        " where exists(select 1 from json_each(meta, '$.children') where value=%s);"
        " insert into fx_wiki_metadata(page, meta) values(%s, json_object('renamed_from', %s))"
        " on conflict(page) do update set meta=json_set(meta, '$.renamed_from', %s);"
        % (new, new, old, new, old, new, old, old, new, old, new, old, old)
    )
    write(page, "")
    relink(page, new_page)
    note(
        "moved %s to %s, now at version %s; the history of %s stays in fossil"
        % (page, new_page, current(new_page), page)
    )


def link_patterns(old):
    """Each way a page or ticket links to the page old: its urn, a wiki url's name, a template mark."""
    from urllib.parse import quote

    end = r"(?=$|[^\w/.\-])"
    names = "|".join(re.escape(n) for n in sorted({old, quote(old, safe="")}, key=len, reverse=True))
    return [
        re.compile(r"(urn:tkt:wiki:)(?:%s)%s" % (re.escape(old), end)),
        re.compile(r"(\bw[a-z]*\?(?:[^\s\"')#]*&)?name=)(?:%s)%s" % (names, end)),
        re.compile(r"(<!-- tkt:template )%s(@)" % re.escape(old)),
    ]


def relinked(text, old, new):
    """The text with each link to old pointed at new, and how many it changed."""
    total = 0
    for i, pat in enumerate(link_patterns(old)):
        text, n = pat.subn(lambda m: m.group(1) + new + (m.group(2) if i == 2 else ""), text)
        total += n
    return text, total


def relink(old, new):
    """Point every wiki page's and ticket description's links to old at new, each rewritten in place."""
    for r in list_():
        page = r["page"]
        text, n = relinked(export(page), old, new)
        if n:
            write(page, text.rstrip("\n"))
            note("%s: %d link%s now name %s" % (page, n, "" if n == 1 else "s", new))
    like = lit("%" + old + "%")
    for t in rows(
        "select tkt_uuid, description, comment from ticket where description like %s or comment like %s;" % (like, like)
    ):
        text, n = relinked(t["description"] or "", old, new)
        if n:
            done = subprocess.run(
                [os.environ.get("TKT_SELF") or "tkt", "edit", t["tkt_uuid"][:10]],
                env=env(),
                input=text,
                capture_output=True,
                text=True,
            )
            if done.returncode:
                note(
                    "ticket %s: its links to %s were left, the edit failed: %s"
                    % (t["tkt_uuid"][:10], old, done.stderr.strip())
                )
            else:
                note("ticket %s: %d link%s now name %s" % (t["tkt_uuid"][:10], n, "" if n == 1 else "s", new))
        elif relinked(t["comment"] or "", old, new)[1]:
            note(
                "ticket %s: a comment links to %s; comments are history and stay as written" % (t["tkt_uuid"][:10], old)
            )


MARK = re.compile(r"^<!-- tkt:template (\S+)@([0-9a-f]+) -->\n?")


def template_name(name):
    page = name if name.startswith("templates/") else "templates/" + name
    check_name(page)
    if not exists(page):
        die("no template %s; tkt wiki templates lists them" % name)
    return page


def copies(tpl):
    """The pages started from a template, by their metadata."""
    return [
        r["page"]
        for r in rows("select page from fx_wiki_metadata where json_extract(meta, '$.template')=%s;" % lit(tpl))
    ]


@plugin.command(fields=["name", "size", "updated", "singleton"])
def templates():
    """The templates/ pages a new page can start from: name, size, last update, and whether it is a singleton,
    which starts one page at most, as each is unless its metadata says otherwise."""
    many = {
        r["page"]
        for r in rows(
            "select page from fx_wiki_metadata where json_type(meta, '$.singleton') in ('false', 'integer')"
            " and not json_extract(meta, '$.singleton');"
        )
    }
    return [dict(r, name=r["page"][len("templates/") :], singleton=r["page"] not in many) for r in list_("templates")]


GUIDES = os.path.join(os.path.dirname(DATA), "prompts", "templates")


def guide_text(page):
    path = os.path.join(GUIDES, page[len("templates/") :] + ".md")
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


@plugin.command()
def template(name: str, *, guide: Annotated[bool, "print how to fill each section instead"] = False):
    """A template's text, by its name with or without the templates/ prefix; its version goes to stderr. With
    --guide, how to fill each of its sections, keyed by their headings."""
    page = template_name(name)
    if guide:
        text = guide_text(page)
        if not text:
            die("%s has no guide; fill each section from its heading and the page's Conventions" % page)
        return text
    note("%s is at version %s; tkt wiki template %s --guide says how to fill it" % (page, current(page), name))
    return export(page)


@plugin.command(writes=True)
def template_new(name: str, page: str, *values: str, force: Force = False):
    """Start a page from a template, each {{var}} in it filled from a var=value given; its metadata names the
    template, which template-status reads."""
    tpl = template_name(name)
    check_name(page)
    if exists(page):
        die("%s already exists; use tkt wiki put %s to replace it" % (page, page))
    if page.startswith("agents/") and not force:
        die("%s steers agents and is edited by humans; pass --force if you were asked to create it" % page)
    started = [p for p in copies(tpl) if exists(p)]
    if started and meta_of(tpl).get("singleton", True) is not False and not force:
        die("%s is a singleton and already started %s; pass --force for another" % (tpl, started[0]))
    fill = {}
    for v in values:
        key, eq, val = v.partition("=")
        if not eq or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            die("not a var=value: %s" % v)
        fill[key] = val
    text = re.sub(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}", lambda m: fill.get(m.group(1), m.group(0)), export(tpl))
    left = sorted(set(re.findall(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}", text)))
    if left:
        note("%s still has unfilled vars: %s" % (page, ", ".join(left)))
    write(page, text)
    meta_started_from(page, tpl)
    implied_links(page)
    note("started %s from %s, now at version %s" % (page, tpl, current(page)))


@plugin.command(writes=True)
def template_clone(name: str, page: Annotated[str, "the new page's name in the template's folder"] = ""):
    """Start a new page from a template, in the folder its metadata names, else at the root; named page, else for the
    template, bare for a singleton, as Lexicon, else with the first free -<n> after it, as Style-1 or Prompts/Prompts-1.
    The new page's name."""
    tpl = template_name(name)
    folder = str(meta_of(tpl).get("folder") or "").strip("/")
    stem = "%s/" % folder if folder else ""
    if page:
        page = stem + page
    elif meta_of(tpl).get("singleton", True) is not False:
        page = stem + tpl.rsplit("/", 1)[1]
    else:
        base, n = stem + tpl.rsplit("/", 1)[1], 1
        while exists("%s-%d" % (base, n)):
            n += 1
        page = "%s-%d" % (base, n)
    template_new(tpl, page, "name=" + page.rsplit("/", 1)[-1])
    return page


def template_at(tpl, page):
    """The template's version when the page began: its newest one no later than the page's first version."""
    began = versions(page)[-1]["updated"]
    return next((v["uuid"][:10] for v in versions(tpl) if v["updated"] <= began), "")


@plugin.command(writes=True)
def clone(page: str, *, force: Force = False):
    """Copy a page beside itself as <page>-<n>, n the first free number: its metadata names the page as its
    template, and it shares the page's parent rather than sitting under it. The new page's name."""
    check_name(page)
    if not exists(page):
        missing(page)
    n = 1
    while versions("%s-%d" % (page, n)):
        n += 1
    made = "%s-%d" % (page, n)
    if made.startswith("agents/") and not force:
        die("%s steers agents and is edited by humans; pass --force if you were asked to create it" % made)
    started = [p for p in copies(page) if exists(p)]
    if started and page.startswith("templates/") and meta_of(page).get("singleton", True) is not False and not force:
        die("%s is a singleton and already started %s; pass --force for another" % (page, started[0]))
    write(made, export(page))
    meta_started_from(made, page)
    up = meta_of(page).get("parent")
    if up and exists(up):
        link(up, made)
    note("cloned %s to %s, now at version %s" % (page, made, current(made)))
    return made


def sections(text):
    """Each level-two-or-deeper heading of a page and the text under it, stripped."""
    found, at = {}, None
    for line in text.splitlines():
        if re.match(r"#{2,6}\s", line):
            at = line.strip()
            found[at] = []
        elif at:
            found[at].append(line)
    return {h: "\n".join(b).strip() for h, b in found.items()}


def asks(body):
    """Whether a template's section is there to be filled: empty, or a table's header alone."""
    lines = [ln for ln in body.splitlines() if ln.strip()]
    return len(lines) <= 2 and all(ln.lstrip().startswith("|") for ln in lines)


@plugin.command(fields=["page", "template", "state", "drifted"])
def template_status(page: str):
    """Where a page started and how far it got: its template and that template's version then and now; state is
    unfilled while no section it asks for is filled, partial while some still are not, else filled; a section is
    unfilled while it is empty or still the template's. Drifted when the template changed since. Json also lists
    the sections left to fill."""
    check_name(page)
    if not exists(page):
        missing(page)
    text = export(page)
    m = MARK.match(text)
    got = meta_of(page)
    if got.get("template"):
        tpl, was, body = got["template"], template_at(got["template"], page), text[m.end() :] if m else text
    elif m:
        tpl, was, body = m.group(1), m.group(2), text[m.end() :]
    else:
        die("%s names no template; only a page started with tkt wiki template-new does" % page)
    now = current(tpl) if exists(tpl) else ""
    then = [v for v in versions(tpl) if v["uuid"].startswith(was)]
    asked = {h: b for h, b in sections(export(tpl) if now else "").items() if asks(b)}
    mine = sections(body)
    left = [h for h, b in asked.items() if h in mine and mine[h] in ("", b)]
    if len(then) == 1 and body.strip() == version_text(then[0]["uuid"]).strip():
        state = "unfilled"
    elif left:
        state = "unfilled" if len(left) == len(asked) else "partial"
    else:
        state = "filled"
    rec = {"page": page, "template": tpl, "version": was, "current": now, "state": state, "drifted": now != was}
    return [dict(rec, left=len(left), sections=left)]


Page = Annotated[str, "the page that holds the terms"]
Section = Annotated[str, "only this section, by its heading or anchor"]


def term_tables(text, only=""):
    """Each section of a page that has a table, as (title, header, rows), or only the one only names."""
    from libtkt import markdown
    from libtkt.urn import slug

    out = []
    for _, _, title, anchor in markdown.headings(text):
        if only and slug(only) not in (slug(title), slug(anchor)):
            continue
        found = markdown.table(text, anchor or title)
        if found:
            out.append((title, found[0], found[1]))
    return out


def term_record(title, header, cells):
    from libtkt.urn import slug

    padded = cells + [""] * (len(header) - len(cells))
    rec = {"section": title, "term": padded[0], "meaning": padded[1] if len(padded) > 1 else ""}
    rec.update({slug(h): v for h, v in zip(header[1:], padded[1:])})
    return rec


def term_page(page):
    check_name(page)
    if not exists(page):
        missing(page)
    return export(page)


LexBase = Annotated[str, "the page's version as lex printed it; the write is refused if the page changed since"]


def term_write(page, before, after, said):
    """Write the page unless unchanged; its version after, which the next write's --base wants."""
    if after != before:
        write(page, after)
    else:
        said = "nothing changed"
    now = current(page)
    note("%s in %s; it is at version %s, the --base for the next write" % (said, page, now))
    return now


def same(a, b):
    return a.strip("`").lower() == b.strip("`").lower()


@plugin.command(fields=["section", "term", "meaning"])
def lex(name: str = "", *, section: Section = "", page: Page = "Lexicon"):
    """The Lexicon's terms, or another page's table rows, or one term's rows, matched without regard to case or
    backticks: section, term, and its second column; json gives every column and the page's version. The version
    goes to stderr too: pass it as --base to lex-set or lex-rm."""
    text = term_page(page)
    found = term_tables(text, section)
    if section and not found:
        die("%s has no table under %s" % (page, section))
    ver = current(page)
    rows = [dict(term_record(t, h, r), version=ver) for t, h, rows in found for r in rows]
    if name:
        rows = [r for r in rows if same(r["term"], name)]
        if not rows:
            die("no term %s in %s; tkt wiki lex lists them" % (name, page))
    note("%s is at version %s; lex-set and lex-rm take it as --base" % (page, ver))
    return rows


@plugin.command(writes=True)
def lex_set(
    section: str,
    name: str,
    *values: str,
    base: LexBase = "",
    force: Force = False,
    page: Page = "Lexicon",
):
    """Add a term to a section's table, or replace its row, with values for the columns after the first; rows are
    kept in alphabetical order. A section with no table yet takes the columns of the table above it. Prints the
    page's new version."""
    from libtkt import markdown

    check_name(page)
    guard(page, base, force)
    text = term_page(page)
    try:
        found = markdown.table(text, section)
    except ValueError:
        die("%s has no section %s" % (page, section))
    if found:
        header, rows = found
    else:
        span = markdown.section(text, section)
        above = [t for t in markdown.tables(text) if t[0] < span[0]]
        if not above:
            die("%s has no table under %s, nor one above it to take columns from" % (page, section))
        header, rows = above[-1][2], []
    if len(values) > len(header) - 1:
        die("%s takes %d values after the term: %s" % (section, len(header) - 1, ", ".join(header[1:])))
    made = [name] + list(values) + [""] * (len(header) - 1 - len(values))
    there = any(r and same(r[0], name) for r in rows)
    rows = [r for r in rows if not r or not same(r[0], name)] + [made]
    rows.sort(key=lambda r: (r[0] if r else "").strip("`").lower())
    said = "%s %s" % ("updated" if there else "added", name)
    return term_write(page, text, markdown.set_table(text, section, header, rows), said)


@plugin.command(writes=True)
def lex_rm(section: str, name: str, *, base: LexBase = "", force: Force = False, page: Page = "Lexicon"):
    """Remove a term's row from a section's table. Prints the page's new version."""
    from libtkt import markdown

    check_name(page)
    guard(page, base, force)
    text = term_page(page)
    try:
        found = markdown.table(text, section)
    except ValueError:
        die("%s has no section %s" % (page, section))
    rows = [r for r in (found[1] if found else []) if not r or not same(r[0], name)]
    if not found or len(rows) == len(found[1]):
        die("no term %s under %s in %s" % (name, section, page))
    return term_write(page, text, markdown.set_table(text, section, found[0], rows), "removed %s" % name)


if __name__ == "__main__":
    plugin.main()
