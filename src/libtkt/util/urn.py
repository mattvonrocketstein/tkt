"""The urn algebra, pure: urn:tkt:<kind>:<id>[#<section>][;<key>=<value>]... parsed, printed, and moved about by its
operators, with nothing read or written. It knows no kind; each kind registers what its urns spell differently in
grammar, and libtkt.urn builds what urns name and do on Address."""

import dataclasses
import re
from typing import Union as Either
from urllib.parse import unquote

KIND = re.compile(r"[a-z][a-z0-9-]*")
# a parameter's value, as ;<key>=<value> after an id gives it, its case kept, any other character percent-encoded
VALUE = re.compile(r"(?:[A-Za-z0-9]|%[0-9A-Fa-f]{2})(?:[A-Za-z0-9_./-]|%[0-9A-Fa-f]{2})*")
# a parameter's value may also be a negative number, as ;n=-1 gives it, its minus kept as it is, and holds colons after its first character, as ;tool=self:move
PARAM_VALUE = re.compile(r"(?:-(?=[0-9]))?(?:[A-Za-z0-9]|%[0-9A-Fa-f]{2})(?:[A-Za-z0-9_./:-]|%[0-9A-Fa-f]{2})*")
PLAIN = re.compile(r"[A-Za-z0-9_./-]")
# the tracker itself, urn:tkt:/, which has no kind
ROOT = "/"
# a field a write-back may name: a column's name
FIELD = re.compile(r"[a-z][a-z0-9_]*")
# a comment by the number of the change that added it, or by its place, -1 the last
COMMENT = re.compile(r"-?[1-9][0-9]*")
PARAMS = re.compile(r"(;[^;=]*=[^;]*)+\Z")
# what an id percent-encodes anywhere, and what it encodes as its last character, so free text can carry it
ENCODED = set(" \t\n\r\f\v%;\"'<>`")
TRAILING = ",.;:!?)]"
STOP = re.compile(r"[ \t\n\r\f\v\"'<>`]+")
OPENING = "(["
BAD_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")
# where a lift lands at each level: a new note below, the text above with its sections merged by name
LANDINGS: dict[int, dict] = {-1: {"note": "new"}, 0: {"replace": "sections"}}


@dataclasses.dataclass
class Grammar:
    """What kinds register about how their urns are spelled: each short form's kind and id prefix; the kinds whose
    ids may name a field after an at sign; for a kind whose ids keep a #, the test for one that does; for a kind with
    a canonical id, the function making it, ValueError for one that is no id; and the params that make a urn an
    action. A fielded kind names a field as the segment after its id and a child after :/, as in
    urn:tkt:ticket:abc:description:/plan."""

    short: dict = dataclasses.field(default_factory=dict)
    fielded: set = dataclasses.field(default_factory=set)
    # for a fielded kind, the field its sections are children of; the kinds whose own children are comments
    sections: dict = dataclasses.field(default_factory=dict)
    commented: set = dataclasses.field(default_factory=set)
    hashed: dict = dataclasses.field(default_factory=dict)
    canonical: dict = dataclasses.field(default_factory=dict)
    acting: set = dataclasses.field(default_factory=set)


grammar = Grammar()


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


def encode_value(value: str, signed: bool = False, colon: bool = False) -> str:
    """A value as a urn carries it: percent-encoded but for letters, digits, and a dot, dash, underscore or slash after
    its first character; with signed, a minus before a digit kept as it is; with colon, a parameter's, its colons too."""
    if signed and re.match(r"-[0-9]", str(value)):
        return "-" + encode_value(str(value)[1:], colon=colon)
    out = [
        c if PLAIN.fullmatch(c) or (colon and c == ":") else "".join("%%%02X" % b for b in c.encode())
        for c in str(value)
    ]
    if out and out[0] in "_./-:":
        out[0] = "%%%02X" % ord(out[0])
    return "".join(out)


def slug(title: str) -> str:
    """A title as an id or an anchor names it: lowercased, each run of other characters a dash."""
    return re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")


def patterned(pattern: str) -> "re.Pattern":
    """A urn pattern as a regex: its kind may be alternatives, as urn:tkt:(ticket|wiki):*, and each * matches within
    one segment, never across a :, a # or a ;, and each ** matches anything. A * a value encodes, %2A, as
    Ticket["*"]["*"] gives it, is one too."""
    pattern = re.sub("%2[Aa]", "*", pattern)
    m = re.fullmatch(r"(urn:tkt:)\(([\w|-]+)\)(:.*)?", pattern)
    head, kinds_, tail = (m.group(1), m.group(2).split("|"), m.group(3) or "") if m else ("", [""], pattern)
    glob = lambda s: "".join(
        ".*" if p == "**" else "[^:#;]*" if p == "*" else re.escape(p) for p in re.split(r"(\*\*|\*)", s)
    )
    return re.compile("(?:%s)" % "|".join(glob(head + k + tail) for k in kinds_))


def fits(patterns, urn) -> bool:
    """Whether a urn, or its text, is one that any of the patterns names; one pattern may be given bare."""
    text = str(urn)
    return any(
        patterned(str(p)).fullmatch(text) for p in ([patterns] if isinstance(patterns, (str, Address)) else patterns)
    )


def unpathed(kind: str, rest: str, params: dict, text: str) -> tuple:
    """A fielded kind's id and params from what follows its kind: a field as the segment after the id, then its
    children after :/, the first a comment for a kind whose children are comments, the last a section, which stands
    for its kind's section field. ValueError for a child that is no comment or section, or one params already
    names otherwise."""
    head, *kids = rest.split(":/")
    found = {}
    if FIELD.fullmatch(head.rpartition(":")[2]) and head.rpartition(":")[0]:
        head, _, found["field"] = head.rpartition(":")
    if kids and kind in grammar.commented and not found:
        found["comment"] = kids.pop(0)
        if not COMMENT.fullmatch(found["comment"]):
            raise ValueError("not a comment in %s" % text)
    if kids:
        if not all(VALUE.fullmatch(k) for k in kids):
            raise ValueError("not a section in %s" % text)
        found["at"] = unquote(kids[-1]).lower()
        if len(kids) > 1:
            found["under"] = "/".join(unquote(k).lower() for k in kids[:-1])
    if any(params.get(k, v) != v for k, v in found.items()) or (kids and not head):
        raise ValueError("not a urn: %s" % text)
    merged = dict(found, **{k: v for k, v in params.items() if k not in found})
    if merged.get("at") and merged.get("field") == grammar.sections.get(kind):
        del merged["field"]
    return head, merged


def arguments(args) -> dict:
    """A tool's args as a slice's step gives them: a dict, or params as a urn spells them, k=v;k=v; none for empty."""
    if isinstance(args, dict):
        return {str(k): str(v) for k, v in args.items()}
    pairs = [p.partition("=") for p in str(args or "").split(";") if p]
    return {k: unquote(v) for k, _, v in pairs}


@dataclasses.dataclass(frozen=True)
class Lens:
    """A pair of named transforms on what a urn names: pre, what reading it is passed through, and post, what a value
    written to it is passed through first, as x[Lens("markdown.to_json", "markdown.from_json")] gives it."""

    pre: str
    post: str = ""

    @property
    def params(self) -> dict:
        return {k: v for k, v in (("pre", self.pre), ("post", self.post)) if v}


class Union(tuple):
    """Urns or patterns joined by |, the urns any of them names: u in (a | b), and (a | b)[k] is a[k] | b[k]."""

    def __or__(self, other):
        return Union(self + (tuple(other) if isinstance(other, Union) else (other,)))

    __ror__ = lambda self, other: Union((other,)) | self

    def __contains__(self, urn) -> bool:
        return fits(self, urn)

    def __getitem__(self, key):
        return Union(u[key] for u in self)

    def __str__(self) -> str:
        return " | ".join(map(str, self))


@dataclasses.dataclass(frozen=True, eq=False)
class Address:
    """A urn as an address: urn:tkt:<kind>:<id>[;<key>=<value>]..., its canonical form; urn:<kind>:, tkt:<kind>: and
    <kind>: parse too, the first and last only for a kind known_kinds gives. Two are equal by kind and id; the view is
    which view of it is meant, and params its other keys. The tracker itself is urn:tkt:/. Every operator here makes
    another address; none reads or writes."""

    kind: str
    id: str
    view: str = ""
    params: dict = dataclasses.field(default_factory=dict)

    # the class a plain address is made as, its own when unset; the kind a kind's class holds
    base, held_kind = None, ""

    @classmethod
    def plain(cls, kind: str, id: str, view: str = "", params: dict = None) -> "Address":
        return (cls.base or cls)(kind, id, view, dict(params or {}))

    @classmethod
    def known_kinds(cls) -> set:
        """The kinds a bare <kind>:<id> may name; here only the short forms."""
        return set(grammar.short)

    def __eq__(self, other):
        return isinstance(other, Address) and (self.kind, self.id) == (other.kind, other.id)

    def __hash__(self):
        return hash((self.kind, self.id))

    @property
    def root(self) -> bool:
        """Whether it is the tracker itself, or a view of it."""
        return not self.kind and self.id == ROOT

    @property
    def identity(self) -> "Address":
        """The urn without its view."""
        return self.plain(self.kind, self.id)

    @property
    def at(self) -> str:
        """The section a write-back is placed in, its at param; empty for the whole of it."""
        return self.params.get("at", "")

    @property
    def comment(self) -> str:
        """The note on it that it names, its comment param; empty for none."""
        return self.params.get("comment", "")

    @property
    def acting(self) -> bool:
        """Whether it names an action: it has a param an action is named by."""
        return any(self.params.get(k) for k in grammar.acting)

    @property
    def level(self) -> int:
        """Where it sits: -1 for a note, its comment or a new one; 0 for its text or a section of it."""
        return -1 if self.comment or self.params.get("note") == "new" else 0

    def __pow__(self, n: int) -> "Address":
        """The address n levels from it, the landing spot kept for its level plus n: x**0 is x, and x**a**b is
        x**(a+b), so x**n**-n lands at x's own level. ValueError for a level with no landing spot."""
        n = int(n)
        if n == 0:
            return self
        to = LANDINGS.get(self.level + n)
        if to is None:
            raise ValueError("%s has no level %+d from it" % (self, n))
        return self.plain(self.kind, self.id, "", dict(to))

    def __add__(self, n: int) -> "Address":
        """Its move n places along its siblings, later for a positive n, as an action urn: x+0 is x, and
        (~(x + 1))() moves x past its next sibling. TypeError unless it names a section."""
        if not isinstance(n, int) or isinstance(n, bool):
            return NotImplemented
        if not self.at or self.comment or self.acting:
            raise TypeError("only a section moves along its siblings: %s" % self)
        return self if n == 0 else self[:"self:move"](n=str(n))

    def __sub__(self, n: int) -> "Address":
        """Its move n places earlier along its siblings, as x + -n is."""
        return self + -n if isinstance(n, int) and not isinstance(n, bool) else NotImplemented

    def __lshift__(self, other: "Address") -> "Address":
        """The move of other to right after it, its next sibling at its level, as an action urn: (~(x << y))() moves
        y. TypeError unless it names a section."""
        return self.placed(other, "after")

    def __rshift__(self, other: "Address") -> "Address":
        """Its own move to right ahead of other, its sibling just before it, as an action urn: (~(y >> x))() moves
        y. TypeError unless other names a section."""
        return other.placed(self, "before") if isinstance(other, Address) else NotImplemented

    def __or__(self, other) -> Union:
        """It and other as one pattern, the urns either names: Ticket["*"] | Wiki["*"]."""
        return Union((self,)) | other

    def __contains__(self, other) -> bool:
        """Whether other is one it names as a pattern, a * in it matching within one segment."""
        return fits(self, other)

    def placed(self, other: "Address", side: str) -> "Address":
        """The move of other to beside the section it names, on side, after or before, as an action urn."""
        if not isinstance(other, Address):
            return NotImplemented
        if not self.at or self.comment or self.acting:
            raise TypeError("only a section has a place beside it: %s" % self)
        to = self.plain(self.kind, self.id, "", dict(self.bare("at").params, **{side: self.at}))
        return other.bare().action("self:move", to=str(to))

    def __call__(self, **params) -> "Address":
        """The address with params added: x(p=v) is x;p=v, as parse reads it, so a view param is its view. Of its
        own class."""
        given = {k: str(v) for k, v in params.items()}
        view = given.pop("view", self.view).lower()
        if view and not KIND.fullmatch(view):
            raise ValueError("not a view: %s" % view)
        return type(self)(self.kind, self.id, view, dict(self.params, **given))

    def action(self, name: str, **params: str) -> "Address":
        """The urn of the tool name names done on it, with that tool's own params."""
        return self.plain(self.kind, self.id, self.view, dict(self.bare().params, tool=name, **params))

    def bare(self, *keys: str) -> "Address":
        """What an action on it acts on: itself without what names its action, or the action's own params keys names."""
        return self.plain(
            self.kind, self.id, "", {k: v for k, v in self.params.items() if k not in grammar.acting and k not in keys}
        )

    def __getitem__(self, key: Either[str, slice, list, tuple, "Lens"]) -> "Address":
        """The address one step in: on a kind, one of it by id, as urn:tkt:ticket[abc] is urn:tkt:ticket:abc; on one
        of a kind, a section of its text by name, as urn:tkt:ticket:abc[plan] is urn:tkt:ticket:abc#plan, or a field
        by @name, as x @ name; path segments appended, by a key with a colon, as x[":body"] is x:body, or by a list or
        tuple of them; x[:] as json, x;format=json; x[:name], the action name names on it, x;tool=name; x[pre:], what
        reading it is passed through, x;pre=pre; and x[lens], its lens's pre and post. TypeError for the tracker or a
        comment."""
        if not self.kind or self.comment:
            raise TypeError("%s has nothing to index" % self)
        if isinstance(key, Lens):
            return self(**key.params)
        if isinstance(key, slice):
            start, tool, args = key.start, key.stop, key.step
            if (
                not self.id
                or not isinstance(start, (str, Lens, type(None)))
                or not isinstance(tool, (str, type(None)))
                or (args and not tool)
            ):
                raise TypeError("%s takes only [:], [:tool], [pre:], [pre:tool] or [pre:tool:args]" % self)
            if start is None and tool is None:
                return self(format="json")
            read = self[start] if isinstance(start, Lens) else self(pre=start) if start else self
            return read.action(tool, **arguments(args)) if tool else read
        if isinstance(key, (list, tuple)):
            return self[":" + ":".join(str(k) for k in key)] if key else self
        if not self.id:
            return type(self)(self.kind, str(key))
        if ":" in str(key):
            id = encode(self.id).replace("#", "%23").replace(":", "%3A")
            path = type(self).parse("urn:tkt:%s:%s:%s" % (self.kind, id, str(key).lstrip(":")))
            return path(**{k: v for k, v in self.params.items() if k not in path.params})
        if str(key).startswith("@"):
            return self @ str(key)[1:]
        return type(self)(
            self.kind,
            self.id,
            self.view,
            dict({k: v for k, v in self.params.items() if k != "under"}, at=str(key).lower()),
        )

    def __matmul__(self, name: str) -> "Address":
        """One of its fields: x @ title is x:title, its field param, and x[@title] and x[:title] too."""
        if not isinstance(name, str):
            return NotImplemented
        if not FIELD.fullmatch(name) or not self.id or self.comment:
            raise TypeError("%s has no field %s" % (self, name))
        return self(field=name)

    def __truediv__(self, child) -> "Address":
        """One of its children, as :/ names it: on a ticket a comment, by its number or its place, -1 the last, as
        x / 527; on a field, or a comment, a section, as x @ description / plan; on a section, one under it. TypeError
        for a kind with no children."""
        if not isinstance(child, (str, int)) or isinstance(child, bool):
            return NotImplemented
        if self.kind not in grammar.fielded or not self.id:
            raise TypeError("%s has no children" % self)
        keys = ("at", "comment", "field", "under")
        base = self.plain(self.kind, self.id, "", {k: v for k, v in self.params.items() if k in keys})
        found = type(self).parse("%s:/%s" % (base, encode_value(str(child), signed=True)))
        return found(
            **dict(
                {k: v for k, v in self.params.items() if k not in keys}, **({"view": self.view} if self.view else {})
            )
        )

    def __class_getitem__(cls, id: str) -> "Address":
        """On a kind's class, one of that kind by id, as Ticket[abc] is urn:tkt:ticket:abc; on the base, a kind
        itself by name, as Urn[ticket] is urn:tkt:ticket."""
        return cls(cls.held_kind, str(id)) if cls.held_kind else cls(str(id), "")

    # indexing takes ids, not positions, so a urn is not iterated by it
    __iter__ = None

    def sectioned(self, id: str) -> bool:
        """Whether a # in an id of its kind names a section, rather than being the id's own."""
        keeps = grammar.hashed.get(self.kind)
        return not self.root and not (keeps and keeps(id))

    def path(self, params: dict) -> str:
        """The segments after a fielded kind's id, its field, comment and section taken out of params: a comment as
        the child :/n, else its field, its kind's section field for a section; then the section as a child."""
        at, comment, field = params.pop("at", "") or self.at, params.pop("comment", ""), params.pop("field", "")
        under = "".join(":/" + encode_value(s) for s in params.pop("under", "").split("/") if s and at)
        if comment:
            head = ":/" + encode_value(comment, signed=True)
        else:
            field = field or (grammar.sections.get(self.kind, "") if at else "")
            head = ":" + field if field else ""
        return head + under + (":/" + encode_value(at) if at else "")

    def __str__(self):
        params = dict({"view": self.view} if self.view else {}, **self.params)
        sectioned = self.sectioned(self.id)
        section = "#" + encode_value(params.pop("at")) if sectioned and params.get("at") else ""
        tail = "".join(";%s=%s" % (k, encode_value(v, signed=True, colon=True)) for k, v in params.items())
        if self.root:
            return "urn:tkt:%s%s" % (ROOT, tail)
        id = encode(self.id).replace("#", "%23") if sectioned else encode(self.id)
        if self.kind in grammar.fielded and id:
            id, section = id.replace(":", "%3A") + self.path(params), ""
            tail = "".join(";%s=%s" % (k, encode_value(v, signed=True, colon=True)) for k, v in params.items())
        return "urn:tkt:%s%s%s%s" % (self.kind, ":" + id if id else "", section, tail)

    @classmethod
    def parse(cls, text: str, known=None) -> "Address":
        """An address from the whole of a text in any of its forms, a bare kind checked against known, else
        known_kinds(); ValueError for text that is not one."""
        s, ours = str(text), False
        if s[:8].lower() == "urn:tkt:":
            s, ours = s[8:], True
        elif s[:4].lower() == "tkt:":
            s, ours = s[4:], True
        elif s[:4].lower() == "urn:":
            s = s[4:]
        root = ours and s.startswith(ROOT)
        kind, colon, rest = ("", ":", s) if root else s.partition(":")
        # a kind on its own, as urn:tkt:ticket names it, is a urn of ours with no id
        bare = KIND.match(s) if ours and not root else None
        if bare and (not colon or ";" in kind):
            kind, colon, rest = bare.group(0), ":", s[bare.end() :]
        kind = kind.lower()
        if not root and (not colon or not KIND.fullmatch(kind) or kind in ("urn", "tkt")):
            raise ValueError("not a urn: %s" % text)
        if not ours and kind not in (cls.known_kinds() if known is None else set(known)):
            raise ValueError("not a urn: %s" % text)
        params = {}
        m = PARAMS.search(rest)
        if m:
            for pair in m.group(0)[1:].split(";"):
                key, _, value = pair.partition("=")
                key = key.lower()
                if not KIND.fullmatch(key) or not PARAM_VALUE.fullmatch(value) or key in params:
                    raise ValueError("not a parameter %s in %s" % (pair, text))
                try:
                    params[key] = unquote(value, errors="strict")
                except UnicodeDecodeError:
                    raise ValueError("not a parameter %s in %s" % (pair, text)) from None
            rest = rest[: m.start()]
        # a section is named without regard to case, as markdown.section finds it, and a view is a kind's own word
        for name in ("at", "view"):
            if name in params:
                params[name] = params[name].lower()
        view = params.pop("view", "")
        if view and not KIND.fullmatch(view):
            raise ValueError("not a view in %s" % text)
        keeps = grammar.hashed.get(kind)
        # a section after the id, as a link names it, is its at param, unless its kind keeps the # in the id
        if not root and not (keeps and keeps(rest)) and kind not in grammar.short and "#" in rest:
            rest, _, section = rest.partition("#")
            section = section.lower()
            if not section or not VALUE.fullmatch(section) or params.get("at", unquote(section)) != unquote(section):
                raise ValueError("not a section in %s" % text)
            params["at"] = unquote(section)
        if kind in grammar.fielded and not root:
            rest, params = unpathed(kind, rest, params, text)
        if root:
            if rest != ROOT:
                raise ValueError("not a urn: %s" % text)
            return cls("", ROOT, view, params)
        if not rest and ours:
            return cls(kind, "", view, params)
        if kind == "kind" and KIND.fullmatch(rest):
            return cls(rest.lower(), "", view, params)
        if not rest or rest.startswith("//") or STOP.search(rest) or ";" in rest or BAD_ESCAPE.search(rest):
            raise ValueError("not a urn: %s" % text)
        try:
            id = unquote(rest, errors="strict")
        except UnicodeDecodeError:
            raise ValueError("not a urn: %s" % text) from None
        if kind in grammar.short:
            kind, id = grammar.short[kind][0], grammar.short[kind][1] + id
        if kind in grammar.canonical:
            id = grammar.canonical[kind](id)
        return cls(kind, id, view, params)

    @classmethod
    def find(cls, text: str, known=None) -> list:
        """The urns in free text, in order: each starts a word, or follows an opening bracket, and ends before any
        trailing punctuation."""
        known = cls.known_kinds() if known is None else set(known)
        found = []
        for word in STOP.split(str(text)):
            word = word.lstrip(OPENING).rstrip(TRAILING)
            try:
                found.append(cls.parse(word, known))
            except ValueError:
                pass
        return found
