"""The src kind: a file, urn:tkt:src:<provider>:<meta>:<path>, and each provider's reader, writer and listing."""

import functools
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode

from ..objects import Query, Topology
from ..urn import Urn
from ..util.urn import KIND, grammar

GITHUB = re.compile(r"(?P<owner>[^/@]+)/(?P<repo>[^/@]+)(?:@(?P<ref>[^/@]+))?")
RAW = "https://raw.githubusercontent.com/%s/%s/%s/%s"
# a git ref as a src's meta may give it: a name or hash, never one git could read as an option
REF = re.compile(r"[\w][\w./-]*")
# a src path's lines, at its end: github's fragment, #L10 or #L10-L20, the L optional and any case
LINES = re.compile(r"#[Ll]?(?P<start>\d+)(?:-[Ll]?(?P<end>\d+))?\Z")
# the most a provider reads of one remote file, in bytes
LIMIT = 1 << 20


class Src(Topology, Urn, kind="src"):
    """A file, urn:tkt:src:<provider>:<meta>:<path>: who provides it, what that provider needs to find it, and its
    path there. A version rides in meta as @<ref>. The providers: git, this repo, meta @<ref> or empty for the
    working tree; github, a public repository, meta <owner>/<repo>[@<ref>]; plugin, an enabled plugin's folder, meta
    its name; fs, the disk below the tracker's folder, meta empty. A path may end in the lines it names, as github's fragment gives them: #L10 or #L10-L20."""

    noun_given = "file"
    json_fields = ("provider", "meta", "path", "ref", "lines")
    id_patterns = {"src": r"[A-Za-z][A-Za-z0-9-]*:(?!@[^:\s]*$)\S+"}
    section_field = "text"
    views = ("topo",)
    # the fields its Metadata card shows: where it is, then what it is
    metadata_fields = ("provider", "meta", "ref", "path", "lines", "folder", "size")

    @classmethod
    def path_of(cls, id: str) -> str:
        """A src with no meta as its provider and path, as git/docs/a.md, since fossil refuses a colon in a path; any
        other keeps its id."""
        provider, meta, path = Src.split(id) or ("", "x", "")
        return id if meta else "%s/%s" % (provider, path)

    @classmethod
    def id_of(cls, path: str) -> str:
        """The src a path names: its id as given, or its provider then its path, as path_of gives it."""
        if ":" in path:
            return path
        provider, _, rest = path.partition("/")
        return "%s::%s" % (provider, rest)

    @property
    def symbol(self) -> str:
        """The definition a code file's section names, as its urn's section gives it, lowercase; empty for none."""
        return self.params.get("at", "")

    def urn(self, view: str = "", **params) -> "Urn":
        """Its plain urn, its symbol kept, so a file's definitions are each their own."""
        return Urn(self.kind, self.id, view, dict({"at": self.symbol} if self.symbol else {}, **params))

    def points(self) -> list:
        """A code file's definitions, a class's members among them, each as symbol and its src at that symbol, as the
        callgraph view opens it; none for a folder, a file ctags reads nothing in, or without the planner."""
        provider, meta, path = self.parts()
        if self.symbol or self.folder or provider not in ("git", "fs"):
            return []
        try:
            from libtkt.planner.symbolist import callgraph

            rows = callgraph.ctags_rows(repo() if provider == "git" else fs_root(), [path])
        except (ImportError, OSError, subprocess.CalledProcessError):
            return []
        classes = {t["name"] for t in rows if t.get("kind") == "class" and not t.get("scope")}
        out = []
        for t in sorted(rows, key=lambda t: t.get("line", 0)):
            scope = t.get("scope", "")
            if t.get("kind") not in callgraph.CALLABLE or (scope and scope not in classes):
                continue
            name = "%s.%s" % (scope, t["name"]) if scope else t["name"]
            at = type(self)("src", self.id, "callgraph", {"at": name})
            at.point = {
                "kind": "symbol",
                "name": name,
                "symbol_kind": t.get("kind"),
                "line": t.get("line"),
                "end": t.get("end"),
            }
            out.append(("symbol", at))
        return out

    @property
    def href(self) -> str:
        """Its address, as any urn's; for its callgraph view the call graph around it on the graph page: the file's,
        or its symbol's, at file zoom unless its params say otherwise, its other params the graph's."""
        if self.view != "callgraph":
            return super().href
        asked = {k: v for k, v in self.params.items() if k != "at"}
        query = dict({"path": self.path, "symbol": self.symbol, "zoom": "file"}, **asked)
        return "/graph/symbolist/callgraph.json?" + urlencode({k: v for k, v in query.items() if v})

    @property
    def name(self) -> str:
        """Its path's last part, the provider for its top."""
        return self.path.rpartition("/")[2] or self.provider

    def metadata_schema(self) -> dict:
        text = {"type": "string"}
        return {
            "type": "object",
            "properties": {
                "provider": {"type": "string", "enum": list(PROVIDERS)},
                "meta": text,
                "ref": text,
                "path": text,
                "lines": text,
                "folder": {"type": "boolean"},
                "size": {
                    "type": ["integer", "null"],
                    "description": "its text's length, in characters; none for a folder",
                },
            },
        }

    def metadata_values(self) -> dict:
        provider, meta, path = self.parts()
        folder = self.folder
        try:
            size = None if folder else len(self.resolve())
        except (OSError, ValueError, RuntimeError):
            size = None
        return {
            "provider": provider,
            "meta": meta,
            "ref": self.ref,
            "path": path,
            "lines": self.lines,
            "folder": folder,
            "size": size,
        }

    def centered(self) -> "Src":
        """It, whole and bare of view and params, since its folders are its lineage rather than a tree its kind keeps."""
        return type(self).of(*self.parts())

    def render_json(self) -> dict:
        """Its json view, as any urn's, with its metadata."""
        return dict(super().render_json(), metadata=self.metadata())

    def read_field(self, name: str) -> str:
        """Its text, the one field it has; NotImplementedError for any other."""
        if name != self.section_field:
            raise NotImplementedError("a file has no field %s" % name)
        return self.resolve()

    def write_field(self, name: str, value: str, was: str = None) -> None:
        """Its text replaced by value, through its provider's writer; a git src of the working tree is written as the
        fs src of the same file. A src naming lines has only those lines replaced, the rest of the file kept; given
        was, the text they held when read, ValueError when they hold something else now. NotImplementedError for a
        provider with no writer, or for any field but its text."""
        provider, meta, path = self.parts()
        if name != self.section_field:
            raise NotImplementedError("a file has no field %s" % name)
        if provider == "git" and not meta:
            provider, path = "fs", os.path.relpath(os.path.join(repo(), path), fs_root())
        write = WRITERS.get(provider)
        if write is None:
            raise NotImplementedError("a %s src at %s cannot be written" % (provider, meta or "its default"))
        span = self.span()
        if span:
            whole = self.whole().splitlines(keepends=True)
            start, end = span
            if end > len(whole):
                raise ValueError("%s has %d lines, not %d" % (path, len(whole), end))
            now = "".join(whole[start - 1 : end])
            if was is not None and now != was:
                raise ValueError("lines %d-%d of %s changed since they were read" % (start, end, path))
            if value and now.endswith("\n") and not value.endswith("\n"):
                value += "\n"
            value = "".join(whole[: start - 1]) + value + "".join(whole[end:])
        elif was is not None and self.whole() != was:
            raise ValueError("%s changed since it was read" % path)
        write(meta, path, value)

    @staticmethod
    def split(id: str):
        """An id's provider, meta and path, meta empty when the id leaves it out; None for an id that is not a src's."""
        provider, colon, rest = id.partition(":")
        meta, inner, path = rest.partition(":")
        if not inner:
            meta, path = "", rest
        if not (KIND.fullmatch(provider) and colon and path) or (not inner and path.startswith("@")):
            return None
        m = LINES.search(path)
        if m:
            start, end = int(m["start"]), int(m["end"] or m["start"])
            if not 0 < start <= end or m.start() == 0:
                return None
            path = path[: m.start()] + ("#L%d" % start if end == start else "#L%d-L%d" % (start, end))
        return provider, meta, path

    @classmethod
    def of(cls, provider: str, meta: str, path: str) -> "Src":
        return cls("src", "%s:%s:%s" % (provider, meta, path))

    @classmethod
    def json_schema(cls) -> dict:
        out = super().json_schema()
        out["anyOf"][1]["properties"]["provider"] = {"type": "string", "enum": list(PROVIDERS)}
        return out

    @classmethod
    def random_one(cls):
        """A file git tracks in this repo's working tree, picked at random; None for none."""
        import random

        top = repo()
        done = subprocess.run(["git", "-C", top, "ls-files", "-z"], capture_output=True, text=True)
        paths = [p for p in done.stdout.split("\0") if p]
        random.shuffle(paths)
        found = next((p for p in paths if os.path.isfile(os.path.join(top, p))), None)
        return cls.of("git", "", found) if found else None

    def parts(self):
        """Its provider, meta and path, the path without its lines; ValueError for an id that is not a src's."""
        found = Src.split(self.id)
        if found is None:
            raise ValueError("not a src id: %s" % self.id)
        provider, meta, path = found
        m = LINES.search(path)
        return provider, meta, path[: m.start()] if m else path

    provider = property(lambda self: self.parts()[0])
    meta = property(lambda self: self.parts()[1])
    path = property(lambda self: self.parts()[2])

    @property
    def lines(self) -> str:
        """The lines it names, as github's fragment gives them, L10 or L10-L20; empty for the whole file."""
        m = LINES.search(Src.split(self.id)[2] if Src.split(self.id) else "")
        return m.group(0)[1:] if m else ""

    def span(self):
        """The first and last line it names, counted from one; None for the whole file."""
        m = LINES.search(Src.split(self.id)[2] if Src.split(self.id) else "")
        return (int(m["start"]), int(m["end"] or m["start"])) if m else None

    @property
    def ref(self) -> str:
        """The version its meta gives, after an @; empty for none."""
        return self.meta.partition("@")[2]

    def parent(self):
        """The folder it is in, None for one at the provider's top."""
        provider, meta, path = self.parts()
        folder = path.rpartition("/")[0]
        return type(self).of(provider, meta, folder) if folder else None

    def listed(self, folder: str) -> Query:
        provider, meta, _ = self.parts()
        listing = LISTINGS.get(provider)
        if listing is None:
            raise NotImplementedError("a %s src has no listing" % provider)
        tree = {p.rstrip("/"): p.endswith("/") for p in listing(meta, folder)}
        return Query(type(self), ["%s:%s:%s" % (provider, meta, p) for p in tree], tree=tree)

    @property
    def folder(self) -> bool:
        """Whether it is a folder: never at a symbol, else as the listing it was read from says, else as its provider lists it."""
        provider, meta, path = self.parts()
        if self.symbol:
            return False
        known = self.__dict__.get("_tree")
        if isinstance(known, dict) and path in known:
            return known[path]
        return folder_of(provider, meta, path)

    def children(self) -> Query:
        """What is in it, a folder, by name; none for a file."""
        return self.listed(self.path) if self.folder else Query(type(self), [])

    def siblings(self) -> Query:
        """The others in its folder, by name."""
        provider, meta, path = self.parts()
        known = self.__dict__.get("_tree")
        if isinstance(known, dict) and path in known:
            return Query(type(self), ["%s:%s:%s" % (provider, meta, p) for p in known], tree=known).exclude(path=path)
        return self.listed(path.rpartition("/")[0]).exclude(path=path)

    def exists(self) -> bool:
        try:
            self.resolve()
        except (OSError, ValueError, RuntimeError):
            return False
        return True

    def resolve(self) -> str:
        """The file's text, from its provider, or only the lines it names; ValueError for a provider or path not
        known, OSError when it cannot be read."""
        span = self.span()
        if not span:
            return self.whole()
        return "".join(self.whole().splitlines(keepends=True)[span[0] - 1 : span[1]])

    def whole(self) -> str:
        """The whole file's text, whatever lines it names; as resolve, for the errors it raises."""
        provider, meta, path = self.parts()
        if path.startswith("/") or any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError("the path %s is not a plain path" % path)
        read = PROVIDERS.get(provider)
        if read is None:
            raise ValueError("no src provider %s" % provider)
        return read(meta, path)


def canonical(id: str) -> str:
    """A src id as provider:meta:path, meta empty when left out; ValueError for one that is not a src's."""
    parts = Src.split(id)
    if not parts:
        raise ValueError("not a src urn: %s" % id)
    return "%s:%s:%s" % parts


grammar.short["github"] = ("src", "github:")
grammar.hashed["src"] = LINES.search
grammar.canonical["src"] = canonical


def repo() -> str:
    """This repo's top folder: the tracker's, else the working folder's."""
    db = os.environ.get("TKT_DB")
    return toplevel(os.path.dirname(os.path.abspath(db)) if db else os.getcwd())


@functools.cache
def toplevel(here: str) -> str:
    """The top folder of the git repo a folder is in."""
    done = subprocess.run(["git", "-C", here, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode:
        raise OSError("no git repo at %s" % here)
    return done.stdout.strip()


def from_git(meta: str, path: str) -> str:
    """A file git tracks in this repo, at the ref meta gives, else as it is in the working tree; a folder's text is
    the list of what git tracks in it."""
    ref = meta.partition("@")[2]
    if meta and not (meta.startswith("@") and REF.fullmatch(ref)):
        raise ValueError("a git src's meta is @<ref> or empty: %s" % meta)
    top = repo()
    if not ref:
        tracked = subprocess.run(["git", "-C", top, "ls-files", "--error-unmatch", "--", path], capture_output=True)
        if tracked.returncode:
            raise OSError("git tracks no %s" % path)
        if os.path.isdir(os.path.join(top, path)):
            listed = subprocess.run(["git", "-C", top, "ls-files", "--", path], capture_output=True, text=True)
            return listed.stdout
        with open(os.path.join(top, path), encoding="utf-8") as f:
            return f.read()
    done = subprocess.run(
        ["git", "-C", top, "show", "--end-of-options", "%s:%s" % (ref, path)], capture_output=True, text=True
    )
    if done.returncode:
        raise OSError(done.stderr.strip() or "git show %s:%s failed" % (ref, path))
    return done.stdout


def from_github(meta: str, path: str) -> str:
    """A public file on github; without a ref, from the default branch."""
    m = GITHUB.fullmatch(meta)
    if not m:
        raise ValueError("a github src's meta is <owner>/<repo>[@<ref>]: %s" % meta)
    url = RAW % tuple(quote(p, safe="/") for p in (m["owner"], m["repo"], m["ref"] or "HEAD", path))
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            body = r.read(LIMIT + 1)
    except urllib.error.HTTPError as e:
        raise OSError("github answered %d for %s" % (e.code, url))
    except urllib.error.URLError as e:
        raise OSError("cannot reach github for %s: %s" % (url, e.reason))
    if len(body) > LIMIT:
        raise OSError("%s is over %d bytes" % (url, LIMIT))
    return body.decode("utf-8")


def from_plugin(meta: str, path: str) -> str:
    """A file in an enabled plugin's folder, meta its name."""
    from .. import Plugin

    folder = Plugin(meta).dir
    if not folder:
        raise OSError("no enabled plugin %s" % meta)
    with open(os.path.join(folder, path), encoding="utf-8") as f:
        return f.read()


def fs_root() -> str:
    """The folder fs paths start from: the tracker's, else the working folder."""
    db = os.environ.get("TKT_DB")
    return os.path.realpath(os.path.dirname(os.path.abspath(db)) if db else os.getcwd())


def fs_path(path: str) -> str:
    """A path below fs_root as a real path; ValueError for one that leads out of it, as a link can."""
    root = fs_root()
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(root + os.sep):
        raise ValueError("%s leads out of %s" % (path, root))
    return full


def from_fs(meta: str, path: str) -> str:
    """A file as it is on disk below the tracker's folder, tracked or not; a folder's text is its names, a folder's
    with a slash. Meta is empty."""
    if meta:
        raise ValueError("an fs src has no meta: %s" % meta)
    full = fs_path(path)
    if os.path.isdir(full):
        return "".join(
            e.name + ("/" if e.is_dir() else "") + "\n" for e in sorted(os.scandir(full), key=lambda e: e.name)
        )
    with open(full, encoding="utf-8") as f:
        return f.read()


# each src provider's reader, by name: its meta and path to the file's text
PROVIDERS = {"git": from_git, "github": from_github, "plugin": from_plugin, "fs": from_fs}


def to_fs(meta: str, path: str, text: str) -> None:
    """A file below the tracker's folder replaced by text; OSError for one not there or a folder."""
    if meta:
        raise ValueError("an fs src has no meta: %s" % meta)
    full = fs_path(path)
    if not os.path.isfile(full):
        raise OSError("no file %s to write" % path)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


# each src provider's writer, by name; git's working tree is written through fs
WRITERS = {"fs": to_fs}


def within(folder: str, paths) -> list:
    """The paths of what is directly in a folder, from paths below it at any depth, by name, a folder's ending in /."""
    stem = folder + "/" if folder else ""
    return sorted(
        {
            stem + p[len(stem) :].partition("/")[0] + ("/" if "/" in p[len(stem) :] else "")
            for p in paths
            if p.startswith(stem) and p != stem
        }
    )


def git_listing(meta: str, folder: str) -> list:
    """What git tracks directly in a folder of this repo, at the ref meta gives, else in the working tree."""
    ref = meta.partition("@")[2]
    if meta and not (meta.startswith("@") and REF.fullmatch(ref)):
        raise ValueError("a git src's meta is @<ref> or empty: %s" % meta)
    asked = ["ls-tree", "-r", "--name-only", "--end-of-options", ref] if ref else ["ls-files"]
    done = subprocess.run(["git", "-C", repo(), *asked, "--", folder or "."], capture_output=True, text=True)
    if done.returncode:
        raise OSError(done.stderr.strip() or "git cannot list %s" % folder)
    return within(folder, done.stdout.splitlines())


def git_recent(limit: int) -> list:
    """This repo's files git still tracks, newest commit first, each as its path and that commit's time, as the
    tracker writes times, at most limit of them; read from the log only as far as it takes to find them."""
    top = repo()
    tracked = set(subprocess.run(["git", "-C", top, "ls-files"], capture_output=True, text=True).stdout.splitlines())
    log = subprocess.Popen(
        ["git", "-C", top, "log", "--name-only", "--format=%x00%ct", "HEAD"], stdout=subprocess.PIPE, text=True
    )
    out, seen, when = [], set(), ""
    try:
        for line in log.stdout:
            line = line.rstrip("\n")
            if line.startswith("\0"):
                when = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(int(line[1:])))
            elif line and line in tracked and line not in seen:
                seen.add(line)
                out.append((line, when))
                if len(out) >= limit:
                    break
    finally:
        log.kill()
        log.wait()
    return out


def fs_recent(limit: int) -> list:
    """The files on disk below the tracker's folder that git reports changed or new since the last commit, newest
    first, each as its path from that folder and its mtime as the tracker writes times, at most limit of them; what
    git ignores is left out."""
    top, root = repo(), fs_root()
    done = subprocess.run(["git", "-C", top, "status", "--porcelain=v1", "-uall", "-z"], capture_output=True, text=True)
    out, fields = [], iter(done.stdout.split("\0"))
    for entry in fields:
        if len(entry) < 4:
            continue
        if entry[0] in "RC":
            next(fields, None)
        full = os.path.realpath(os.path.join(top, entry[3:]))
        if not full.startswith(root + os.sep) or not os.path.isfile(full):
            continue
        out.append((os.path.relpath(full, root), os.stat(full).st_mtime))
    out.sort(key=lambda p: -p[1])
    return [(p, time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(m))) for p, m in out[:limit]]


def disk_listing(top: str, folder: str) -> list:
    full = os.path.join(top, folder)
    return sorted(
        (os.path.join(folder, e.name) if folder else e.name) + ("/" if e.is_dir() else "") for e in os.scandir(full)
    )


def fs_listing(meta: str, folder: str) -> list:
    """What is on disk directly in a folder below the tracker's."""
    if meta:
        raise ValueError("an fs src has no meta: %s" % meta)
    fs_path(folder)
    return disk_listing(fs_root(), folder)


def plugin_listing(meta: str, folder: str) -> list:
    """What is directly in a folder of an enabled plugin's."""
    from .. import Plugin

    top = Plugin(meta).dir
    if not top:
        raise OSError("no enabled plugin %s" % meta)
    return disk_listing(top, folder)


# each src provider that lists a folder, by name: its meta and a folder's path to the paths directly in it, a folder's ending in /
LISTINGS = {"git": git_listing, "fs": fs_listing, "plugin": plugin_listing}


def folder_of(provider: str, meta: str, path: str) -> bool:
    """Whether a src's path is a folder its provider lists anything in."""
    listing = LISTINGS.get(provider)
    try:
        return bool(listing and listing(meta, path))
    except (OSError, ValueError):
        return False
