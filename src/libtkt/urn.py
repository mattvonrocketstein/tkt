"""Tracker references as urns, imported as from libtkt import urn: urn:tkt:<kind>:<id>[;view=<view>], parsed and
made by Urn. The examples in tests/fixtures/urn.json are the grammar; plugins/ui/web/urn.js reads the same. Each kind
that resolves is a subclass of Urn registered under its kind, defined here or in the library of the plugin that owns
it, which is imported when one of its urns is first resolved."""

import dataclasses
import os
import re
import subprocess
import urllib.error
import urllib.request
from urllib.parse import quote, unquote

from . import Json, Registry, config, library

KIND = re.compile(r"[a-z][a-z0-9-]*")
# what an id percent-encodes anywhere, and what it encodes as its last character, so free text can carry it
ENCODED = set(" \t\n\r\f\v%;\"'<>`")
TRAILING = ",.;:!?)]"
STOP = re.compile(r"[ \t\n\r\f\v\"'<>`]+")
OPENING = "(["
BAD_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")
# the kinds of libtkt.dataclass classes, each added as its class is made
CLASSES = set()
# each short form's kind, and the kind and id prefix it stands for
SHORT = {"github": ("src", "github:")}


def kinds() -> set:
    """The kinds a bare <kind>:<id> may name: ticket, src and its short forms, each plugin's kind, its name unless its
    config gives one, and each libtkt.dataclass's."""
    found = {"ticket", "src"} | set(SHORT) | CLASSES
    for name, conf in (config("plugins") or {}).items():
        if isinstance(conf, dict):
            found.add(conf.get("kind") or name)
    return found


def class_kind(cls) -> str:
    """A class's kind: its urn_kind, else its name with CamelCase parts joined by dashes and lowercased."""
    given = cls.__dict__.get("urn_kind")
    if given:
        return given
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", cls.__name__)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


def anycase(word: str) -> str:
    """A regex for a word in any case, since a json schema's pattern takes no flags."""
    return "".join("[%s%s]" % (c.lower(), c.upper()) if c.isalpha() else re.escape(c) for c in word)


def encode(id: str) -> str:
    """An id as a urn carries it: percent-encoded where free text would cut it, or read a view or a uri in it."""
    out = "".join("".join("%%%02X" % b for b in c.encode()) if c in ENCODED else c for c in id)
    if out.startswith("//"):
        out = "%2F" + out[1:]
    if out and out[-1] in TRAILING:
        out = out[:-1] + "%%%02X" % ord(out[-1])
    return out


@dataclasses.dataclass(frozen=True, eq=False)
class Urn(Json):
    """A tracker reference, urn:tkt:<kind>:<id>[;view=<view>], its canonical form; urn:<kind>:, tkt:<kind>: and
    <kind>: parse too, the first and last only for a kind in kinds(). Two urns are equal by kind and id; the view
    is which view of it is meant. It travels as its string, and loads from that or from its json."""

    kind: str
    id: str
    view: str = ""

    # what one of the kind is called, when its class gives more than its kind; the kind a kind's class holds
    noun_given, held_kind = "", ""
    # the properties its json gives after its kind, id and view; the shape of its id, by its kind or a short form
    json_fields, id_patterns = (), {}

    def __init_subclass__(cls, kind: str = "", **options):
        super().__init_subclass__(**options)
        if kind:
            cls.held_kind = kind
            KINDS[kind] = cls

    def __eq__(self, other):
        return isinstance(other, Urn) and (self.kind, self.id) == (other.kind, other.id)

    def __hash__(self):
        return hash((self.kind, self.id))

    def __str__(self):
        return "urn:tkt:%s:%s%s" % (self.kind, encode(self.id), ";view=" + self.view if self.view else "")

    @property
    def identity(self) -> "Urn":
        """The urn without its view."""
        return Urn(self.kind, self.id)

    @property
    def typed(self) -> "Urn":
        """The same urn as its kind's class, or as itself for a kind with none."""
        held = self.held
        return self if held is None or type(self) is held else held(self.kind, self.id, self.view)

    @property
    def plugin(self):
        """The name of the plugin whose kind this is: the one whose config gives it as its kind, else the one of its
        name that gives no other; None for ticket or a kind no plugin has."""
        plugins = {n: c for n, c in (config("plugins") or {}).items() if isinstance(c, dict)}
        named = [n for n, c in plugins.items() if c.get("kind") == self.kind]
        if named:
            return named[0]
        return self.kind if self.kind in plugins and plugins[self.kind].get("kind") in (None, self.kind) else None

    @property
    def held(self):
        """The class of its kind, or None for a kind with none."""
        return KINDS.get(self.kind)

    @property
    def noun(self) -> str:
        """What it names is called: its kind, unless the kind's class gives a noun."""
        return getattr(self.held, "noun_given", "") or self.kind

    @property
    def label(self) -> str:
        return "%s %s" % (self.noun, self.id)

    @property
    def resolves(self) -> bool:
        """Whether its kind resolves to anything."""
        held = self.held
        return held is not None and held.resolve is not Urn.resolve

    def exists(self) -> bool:
        """Whether what it names is there; NotImplementedError for a kind that cannot tell."""
        held = self.held
        if held is None or held.exists is Urn.exists:
            raise NotImplementedError("no way to tell whether a %s exists" % self.kind)
        return held.exists(self.typed)

    def resolve(self) -> str:
        """What it names, as its kind shows it; NotImplementedError for a kind that resolves to nothing."""
        held = self.held
        if held is None or held.resolve is Urn.resolve:
            raise NotImplementedError("a %s urn resolves to nothing" % self.kind)
        return held.resolve(self.typed)

    @classmethod
    def parse(cls, text: str, known=None) -> "Urn":
        """A urn from the whole of a text in any of its forms, a bare kind checked against known, else kinds();
        ValueError for text that is not one. On a kind's class, one of that kind, of that class."""
        if cls.held_kind:
            found = Urn.parse(text, None if known is None else set(known) | {cls.held_kind})
            if found.kind != cls.held_kind:
                raise ValueError("not a %s urn: %s" % (cls.held_kind, text))
            return cls(found.kind, found.id, found.view)
        s, ours = str(text), False
        if s[:8].lower() == "urn:tkt:":
            s, ours = s[8:], True
        elif s[:4].lower() == "tkt:":
            s, ours = s[4:], True
        elif s[:4].lower() == "urn:":
            s = s[4:]
        kind, colon, rest = s.partition(":")
        kind = kind.lower()
        if not colon or not KIND.fullmatch(kind) or kind in ("urn", "tkt"):
            raise ValueError("not a urn: %s" % text)
        if not ours and kind not in (kinds() if known is None else set(known)):
            raise ValueError("not a urn: %s" % text)
        view = ""
        m = re.search(r";view=([^;]*)\Z", rest)
        if m:
            view, rest = m.group(1).lower(), rest[: m.start()]
            if not KIND.fullmatch(view):
                raise ValueError("not a view in %s" % text)
        if not rest or rest.startswith("//") or STOP.search(rest) or ";" in rest or BAD_ESCAPE.search(rest):
            raise ValueError("not a urn: %s" % text)
        try:
            id = unquote(rest, errors="strict")
        except UnicodeDecodeError:
            raise ValueError("not a urn: %s" % text) from None
        if kind in SHORT:
            kind, id = SHORT[kind][0], SHORT[kind][1] + id
        if kind == "src":
            parts = Src.split(id)
            if not parts:
                raise ValueError("not a src urn: %s" % text)
            id = "%s:%s:%s" % parts
        return cls(kind, id, view)

    @classmethod
    def load(cls, value, known=None) -> "Urn":
        """A urn as its kind's class from any of its forms: a urn, its text, or its json, by its urn or its kind, id
        and view. On a kind's class, one of that kind; ValueError for a value that is not one."""
        if isinstance(value, Urn):
            text = str(value)
        elif isinstance(value, str):
            text = value
        elif isinstance(value, dict):
            text = value.get("urn") or str(Urn(*(str(value.get(k) or "") for k in ("kind", "id", "view"))))
        else:
            raise ValueError("not a urn: %r" % (value,))
        return cls.parse(text, known).typed

    @classmethod
    def from_json(cls, data) -> "Urn":
        return cls.load(data)

    @classmethod
    def json_schema(cls) -> dict:
        """A json schema for a urn in any form load takes, its text or its json, by shape alone: nothing is resolved.
        On a kind's class, only that kind, by its own name or a short form of it."""
        kind = cls.held_kind
        if kind:
            names = [kind] + [s for s, (k, _) in SHORT.items() if k == kind]
            shapes = {n: cls.id_patterns.get(n, r"\S+") for n in names}
            ids = "|".join("%s:%s" % (anycase(n), p) for n, p in shapes.items())
        else:
            # every other kind by any id, and a kind whose class gives its id a shape by that shape
            shapes = {n: p for c in set(KINDS.held.values()) for n, p in c.id_patterns.items()}
            barred = "|".join(map(anycase, list(shapes) + ["urn", "tkt"]))
            ids = "|".join(
                ["%s:%s" % (anycase(n), p) for n, p in shapes.items()]
                + [r"(?!(%s):)[A-Za-z][A-Za-z0-9-]*:\S+" % barred]
            )
        prefix = "((%s|%s|%s):)?" % (anycase("urn:tkt"), anycase("urn"), anycase("tkt"))
        text = {"type": "string", "pattern": r"^%s(%s)$" % (prefix, ids)}
        props = {"urn": text, "kind": {"type": "string"}, "id": {"type": "string"}, "view": {"type": "string"}}
        if kind:
            props["kind"] = {"type": "string", "enum": [kind]}
        props.update((name, {"type": "string"}) for name in cls.json_fields)
        return {
            "description": "a %s urn, as urn:tkt:<kind>:<id> or any shorter form, or its json" % (kind or "tracker"),
            "anyOf": [text, {"type": "object", "properties": props, "required": ["urn"]}],
        }

    def to_json(self) -> dict:
        """Its string as urn, then its kind, id and view, then each property its kind's class lists in json_fields."""
        typed = self.typed
        out = {"urn": str(self), "kind": self.kind, "id": self.id, "view": self.view}
        out.update((name, getattr(typed, name)) for name in typed.json_fields)
        return out

    @classmethod
    def find(cls, text: str, known=None) -> list:
        """The urns in free text, in order: each starts a word, or follows an opening bracket, and ends before any
        trailing punctuation."""
        known = kinds() if known is None else set(known)
        found = []
        for word in STOP.split(str(text)):
            word = word.lstrip(OPENING).rstrip(TRAILING)
            try:
                found.append(cls.parse(word, known))
            except ValueError:
                pass
        return found


def default(self):
    """A libtkt.dataclass's urn: its class's kind and its id; None when it has no id."""
    id = getattr(self, "id", None)
    return Urn(class_kind(type(self)), str(id)) if id not in (None, "") else None


def owner(kind: str):
    """The library of the plugin whose kind this is, imported, so its kind's class is registered; None for none."""
    library(Urn(kind, "x").plugin or kind)


# each kind's class, by its kind; a kind not held is looked for in the library of the plugin that owns it
KINDS = Registry(find=owner)


class Ticket(Urn, kind="ticket"):
    """A ticket, urn:tkt:ticket:<id>."""

    def exists(self) -> bool:
        from . import tkt

        try:
            tkt("show", self.id)
        except RuntimeError:
            return False
        return True

    def resolve(self) -> str:
        from . import tkt

        return tkt("show", self.id)


GITHUB = re.compile(r"(?P<owner>[^/@]+)/(?P<repo>[^/@]+)(?:@(?P<ref>[^/@]+))?")
RAW = "https://raw.githubusercontent.com/%s/%s/%s/%s"
# a git ref as a src's meta may give it: a name or hash, never one git could read as an option
REF = re.compile(r"[\w][\w./-]*")
# a src path's lines, at its end: github's fragment, #L10 or #L10-L20, the L optional and any case
LINES = re.compile(r"#[Ll]?(?P<start>\d+)(?:-[Ll]?(?P<end>\d+))?\Z")
# the most a provider reads of one remote file, in bytes
LIMIT = 1 << 20


class Src(Urn, kind="src"):
    """A file, urn:tkt:src:<provider>:<meta>:<path>: who provides it, what that provider needs to find it, and its
    path there. A version rides in meta as @<ref>. The providers: git, this repo, meta @<ref> or empty for the
    working tree; github, a public repository, meta <owner>/<repo>[@<ref>]; plugin, an enabled plugin's folder, meta
    its name; fs, the disk below the tracker's folder, meta empty. A path may end in the lines it names, as github's fragment gives them: #L10 or #L10-L20."""

    noun_given = "file"
    json_fields = ("provider", "meta", "path", "ref", "lines")
    id_patterns = {"src": r"[A-Za-z][A-Za-z0-9-]*:(?!@[^:\s]*$)\S+"}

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

    @property
    def ref(self) -> str:
        """The version its meta gives, after an @; empty for none."""
        return self.meta.partition("@")[2]

    def exists(self) -> bool:
        try:
            self.resolve()
        except (OSError, ValueError, RuntimeError):
            return False
        return True

    def resolve(self) -> str:
        """The file's text, from its provider; ValueError for a provider or path not known, OSError when it cannot
        be read."""
        provider, meta, path = self.parts()
        if path.startswith("/") or any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError("the path %s is not a plain path" % path)
        read = PROVIDERS.get(provider)
        if read is None:
            raise ValueError("no src provider %s" % provider)
        return read(meta, path)


def repo() -> str:
    """This repo's top folder: the tracker's, else the working folder's."""
    db = os.environ.get("TKT_DB")
    here = os.path.dirname(os.path.abspath(db)) if db else os.getcwd()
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
    from . import Plugin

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
        return "".join(e.name + ("/" if e.is_dir() else "") + "\n" for e in sorted(os.scandir(full), key=lambda e: e.name))
    with open(full, encoding="utf-8") as f:
        return f.read()


# each src provider's reader, by name: its meta and path to the file's text
PROVIDERS = {"git": from_git, "github": from_github, "plugin": from_plugin, "fs": from_fs}
