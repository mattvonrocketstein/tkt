"""Tracker references as urns, imported as from libtkt import urn: urn:tkt:<kind>:<id>[;view=<view>], parsed and
made by Urn. The examples in tests/fixtures/urn.json are the grammar; plugins/ui/web/urn.js reads the same. Each kind
that resolves is a subclass of Urn registered under its kind, defined here or in the library of the plugin that owns
it, which is imported when one of its urns is first resolved."""

import os
import re
from typing import Callable, Optional
from urllib.parse import quote

from . import Json, Registry, config, library
from .util.urn import COMMENT, FIELD, TRAILING, Address, Lens, Union, anycase, encode_value, fits, grammar, slug  # noqa: F401

# a urn as its text, as it travels in json, config, job records and the wire; Urn.parse makes it a Urn
UrnStr = str
from .objects import Manager, Query, Topology

# an id fossil takes as a path, segments of letters, digits and _.~-, none starting with a dot or a dash
IN_PATH = re.compile(r"[A-Za-z0-9_~][A-Za-z0-9_.~-]*(/[A-Za-z0-9_~][A-Za-z0-9_.~-]*)*")
# each param naming a write-back's helper by its bare name, and the kind and id prefix of the urn it stands for
HELPERS = {"bot": ("bot", ""), "tool": ("tool", ""), "prompt": ("mcp", "prompts:")}
grammar.acting.update(HELPERS)
# a ticket's and a wiki page's text has fields, which a urn may name one of as the segment after its id, known before either loads
grammar.fielded.update({"ticket", "wiki"})
grammar.sections.update(ticket="description", wiki="body")
grammar.commented.add("ticket")
# markdown text as its tree and back, the lens a field's text is read and written through
MD = Lens("markdown.to_json", "markdown.from_json")


def transform(name: str) -> Callable:
    """A pre or post param's function by its name, a module of libtkt and a function in it; ValueError for another."""
    import importlib

    module, _, fn = name.rpartition(".")
    found = getattr(importlib.import_module("libtkt." + module), fn, None) if module in ("markdown",) else None
    if not callable(found):
        raise ValueError("not a transform: %s" % name)
    return found


# how a helper makes a field's new value, by its helper's kind, as the hub registers its prompt and tool makers
MAKERS: dict[str, Callable[["Urn"], str]] = {}
# the kinds of libtkt.dataclass classes, each added as its class is made
CLASSES = set()


def kinds() -> set:
    """The kinds a bare <kind>:<id> may name: ticket, src and its short forms, each plugin's kind, its name unless its
    config gives one, and each libtkt.dataclass's."""
    found = {"ticket", "src"} | set(grammar.short) | CLASSES
    for name, conf in (config("plugins") or {}).items():
        if isinstance(conf, dict):
            found.add(conf.get("kind") or name)
            if isinstance(conf.get("kinds"), dict):
                found.update(conf["kinds"])
    return found


def class_kind(cls) -> str:
    """A class's kind: its urn_kind, else its name with CamelCase parts joined by dashes and lowercased."""
    given = cls.__dict__.get("urn_kind")
    if given:
        return given
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", cls.__name__)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


class Urn(Address, Json):
    """A tracker reference, an Address that is read and acted on: ~x dereferences it, its kind's class reads and
    writes what it names, and an action urn runs. A bare kind parses for a kind in kinds(). It travels as its string,
    and loads from that or from its json."""

    # what one of the kind is called, when its class gives more than its kind
    noun_given = ""
    # the properties its json gives after its kind, id and view; the shape of its id, by its kind or a short form
    json_fields, id_patterns = (), {}

    def __init_subclass__(cls, kind: str = "", **options):
        super().__init_subclass__(**options)
        if kind:
            cls.held_kind = kind
            KINDS[kind] = cls

    @classmethod
    def known_kinds(cls) -> set:
        return kinds()

    def __invert__(self) -> Union[str, Callable[[], "Urn"]]:
        """What it names, dereferenced: ~x is the !x of a urn's text, the action to run for a urn with a helper, else
        what it names read: for a urn naming a section, the whole of it, heading and subsections, as a move carries
        it; else what its kind shows."""
        if self.helper is not None:
            return self.run
        own = (
            self.view
            and self.params.get("format")
            and getattr(self.typed, "render_%s_%s" % (self.params["format"], self.view), None)
        )
        if own:
            from .paging import WINDOW

            return own(**{k: v for k, v in self.params.items() if k in WINDOW or k in ("zoom", "of", "hops")})
        viewed = self.made_view()
        if viewed is not None:
            return ~viewed(**self.params)
        if self.params.get("pre"):
            read = type(self)(
                self.kind, self.id, self.view, {k: v for k, v in self.params.items() if k not in ("pre", "post")}
            )
            return transform(self.params["pre"])(str(~read))
        if self.params.get("field") and not self.params.get("format"):
            text = self.typed.read_field(self.params["field"]) or ""
            if not self.at:
                return text
            from . import markdown

            return markdown.body(text, self.at)
        if self.params.get("format"):
            from .paging import WINDOW

            paged = {k: v for k, v in self.params.items() if k in WINDOW}
            bare = type(self)(
                self.kind,
                self.id,
                self.view,
                {k: v for k, v in self.params.items() if k != "format" and k not in WINDOW},
            )
            if bare.at and self.params["format"] == "json":
                from . import markdown

                return markdown.to_json(urn=bare)
            return View(bare, "")(format=self.params["format"], **paged)
        if self.at and not self.comment:
            from . import markdown

            return markdown.body(self.section_of("is read")[1], self.at)
        got = self.typed.resolve()
        return View(self, got) if isinstance(got, str) else got

    def run(self) -> "Urn":
        """The action it names done: a tool done here, as move, lift, extract and delete are, else its field written
        with the value its helper makes. The urn of where the action landed. TypeError for a urn that names no
        action, NotImplementedError for a helper nothing here can make a value with."""
        helper = self.helper
        if helper is None:
            raise TypeError("%s names no action" % self)
        name = self.acted
        if name:
            done = getattr(self, "acted_%s" % name, None)
            if done is None:
                raise ValueError("a %s has no activity %s: %s" % (self.noun, name, self))
            return done()
        anchor = self.update(self.make_value())
        return Urn(
            self.kind,
            self.id,
            "",
            dict({"field": self.field} if self.field else {}, **({"at": anchor} if anchor else {})),
        )

    def make_value(self) -> str:
        """The value its helper makes for its field, by the maker registered for the helper's kind;
        NotImplementedError for a kind with none."""
        helper = self.helper
        maker = MAKERS.get(helper.kind) if helper is not None else None
        if maker is None:
            raise NotImplementedError(
                "a %s cannot make a value here yet" % (helper.kind if helper is not None else "urn")
            )
        return maker(self)

    def acted_move(self) -> "Urn":
        """Its section or comment moved to the urn its to param names, else out as a new one below it; with an n
        param, its section moved n places along its siblings, as a shift beside the sibling it passes."""
        if self.params.get("n"):
            return self.stepped(int(self.params["n"]))
        to = self.params.get("to") or ""
        return self.bare("to").move(Urn.parse(to) if to else None)

    def stepped(self, n: int) -> "Urn":
        """Its section moved n places along its siblings, after the one it passes going later, ahead of it going
        earlier; the urn of where it lands. ValueError for a step past the first or last."""
        src = self.bare("n")
        up = src.parent()
        names = [c.at for c in (up.children() if up.at else up.typed.sections())]
        i = names.index(src.at)
        if not 0 <= i + n < len(names):
            raise ValueError("%s is already %s among its siblings" % (src.at, "last" if n > 0 else "first"))
        passed = src.bare("at")[names[i + n]]
        return (~(passed << src if n > 0 else src >> passed))()

    def acted_lift(self) -> "Urn":
        """Its section or comment moved n levels, its n param, to where its own urn**n names, its replace param, when
        given, in place of the landing's own."""
        src = self.bare("n", "replace")
        to = src ** int(self.params.get("n") or 1)
        replace = self.params.get("replace")
        return src.move(to(replace=replace) if replace else to)

    def acted_extract(self) -> "Urn":
        return self.extract()

    def acted_delete(self) -> "Urn":
        """Its section removed, the urn of the field it was cut from; a field named with no section emptied, and its
        urn; without either, what it names removed, as its kind removes one, and its own urn; a comment shunned, and
        the urn of what it was on."""
        if self.comment:
            if self.at:
                raise ValueError("a section of a comment is not deleted on its own: %s" % self)
            self.typed.shun_comment(self.typed.comment_change(), "deleted")
            return Urn(self.kind, self.id)
        if not self.at and self.params.get("field"):
            self.typed.write_field(self.field, "")
            return Urn(self.kind, self.id, "", {"field": self.field})
        if not self.at:
            gone = self.bare()
            gone.delete()
            return gone
        from . import markdown

        typed, text = self.section_of("is deleted")
        typed.write_field(self.field, markdown.drop(text, self.at)[0])
        return Urn(self.kind, self.id, "", {"field": self.field})

    def acted_archive(self) -> "Urn":
        """What it names put away, as its kind does that; the urn it then has. A comment is archived by deleting it."""
        return self.acted_delete() if self.comment else self.bare().archive()

    def acted_retitle(self) -> "Urn":
        """Its section given the title its title param gives; the section's urn by the name it is then found by."""
        from . import markdown

        typed, text = self.section_of("is retitled")
        text, name = markdown.retitle(text, self.at, self.params.get("title") or "")
        typed.write_field(self.field, text)
        return Urn(self.kind, self.id, "", dict(self.bare("title").params, at=name))

    def acted_rewrite(self) -> "Urn":
        """Its section's own text replaced by its text param, its heading and subsections kept; the section's urn."""
        from . import markdown

        typed, text = self.section_of("is rewritten")
        typed.write_field(self.field, markdown.rewrite(text, self.at, self.params.get("text") or ""))
        return self.bare("text")

    def acted_reorder(self) -> "Urn":
        """Its sibling sections put in the order its order param names, comma separated, in one write; its own urn.
        ValueError for a kind whose text has none, or as markdown.reorder raises it."""
        from . import markdown

        typed = self.typed
        if not typed.section_field:
            raise ValueError("a %s has no sections to reorder" % self.noun)
        field = self.field or typed.section_field
        typed.write_field(
            field,
            markdown.reorder(typed.read_field(field), [n for n in (self.params.get("order") or "").split(",") if n]),
        )
        return self.bare("order")

    @property
    def typed(self) -> "Urn":
        """The same urn as its kind's class, or as itself for a kind with none."""
        held = self.held
        return self if held is None or isinstance(self, held) else held(self.kind, self.id, self.view, self.params)

    @property
    def plugin(self):
        """The name of the plugin whose kind this is: the one whose config gives it as its kind or among its kinds,
        else the one of its name that gives no other; None for ticket or a kind no plugin has."""
        plugins = {n: c for n, c in (config("plugins") or {}).items() if isinstance(c, dict)}
        named = [n for n, c in plugins.items() if c.get("kind") == self.kind or self.kind in (c.get("kinds") or {})]
        if named:
            return named[0]
        return self.kind if self.kind in plugins and plugins[self.kind].get("kind") in (None, self.kind) else None

    @property
    def held(self):
        """The class of its kind, or None for a kind with none, as the tracker's root has."""
        return KINDS.get(self.kind) if self.kind else None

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

    @property
    def annotatable(self) -> bool:
        """Whether what it names takes notes."""
        held = self.held
        return held is not None and held.annotate is not Urn.annotate

    def annotate(self, text: str, by: str = "", actor: str = "") -> str:
        """A note added to what it names, as its kind keeps one, a ticket's comment or a wiki page's appended section,
        written by by when given, as bot:diagrammer, made by the tool, bot or role actor names by urn; the anchor its
        page gives the note, else empty. With an at param, the note is placed in that section of its text instead, as
        markdown.place puts it. NotImplementedError for a kind that takes none."""
        held = self.held
        if held is None or held.annotate is Urn.annotate:
            raise NotImplementedError("a %s takes no notes" % self.noun)
        return held.annotate(self.typed, text, by, actor)

    @staticmethod
    def note_key(by: str) -> str:
        """The key a note placed in a section is held by: its author's name, as diagrammer for bot:diagrammer."""
        return slug(by.rpartition(":")[2]) or "note"

    # the field a section without a field param is in, for a kind whose text has sections
    section_field = ""

    # each view's address under the site by view name, the empty name its own page; and the kind's list page
    routes, list_route = {}, ""

    @property
    def href(self) -> str:
        """Its view's address under the site, from its kind's routes, the id filled in whole or by path; empty for a
        view its kind does not route."""
        route = (getattr(self.held, "routes", None) or {}).get(self.view or "")
        if route:
            return route.format(id=quote(self.id, safe=""), path=quote(self.path_of(self.id), safe="/"))
        viewed = self.made_view()
        return viewed.href if viewed is not None else ""

    def made_view(self) -> Optional["Urn"]:
        """The urn its view names, for a view its kind makes by a view_ method rather than a route; else None."""
        make = getattr(self.typed, "view_%s" % self.view, None) if self.view else None
        return make() if make is not None else None

    @classmethod
    def own(cls, id: str = "") -> str:
        """The address its plugin serves the kind's list, or one urn's detail, at, under the site the request came to:
        the id as the path when fossil takes it there, else as the list's id field."""
        site = os.environ.get("SCRIPT_NAME", "").split("/ext/tkt/plugin/")[0]
        base = "%s/ext/tkt/plugin/%s" % (site, Urn(cls.held_kind, "x").plugin or cls.held_kind)
        if not id:
            return base + "/"
        at = cls.path_of(id)
        return base + "/" + at if IN_PATH.fullmatch(at) else base + "/?id=" + quote(id, safe="/:@")

    @classmethod
    def path_of(cls, id: str) -> str:
        """An id as its detail's path; a kind whose ids fossil refuses in a path gives its own form here."""
        return id

    @classmethod
    def id_of(cls, path: str) -> str:
        """The id a detail's path names, as path_of gives it."""
        return path

    def body(self) -> str:
        """Its text: the field its sections are in, else what it resolves to."""
        return self.read_field(self.section_field) if self.section_field else self.resolve()

    def brief(self) -> dict:
        """It in a listing: its urn's json and its address on its plugin's pages."""
        return dict(self.to_json(), href=self.own(self.id))

    def render_json(self) -> dict:
        """Its json view, (~x)(format="json"): its brief, its label, its body, and those around it, for a kind that
        has a lineage."""
        out = dict(self.brief(), label=self.label, body=self.body())
        # its kind's lineage is read once here and held, for the reads below; a kind that walks its own has none
        if "_tree" not in self.__dict__:
            try:
                object.__setattr__(self, "_tree", type(self.typed).lineage())
            except NotImplementedError:
                pass
        try:
            up = self.parent()
            out.update(
                parent=self.titled(up) if up else None,
                children=[self.titled(o) for o in self.children()],
                siblings=[o.brief() for o in self.siblings()],
                sequence=self.sequence(up),
            )
        except NotImplementedError:
            pass
        return out

    def sequence(self, up) -> Optional[dict]:
        """Where it sits among its parent's children, in its kind's order: the one before it and the one after, each
        titled, None at either end; None for one with no parent or not among them."""
        if up is None:
            return None
        kin = list(up.children())
        mine = [i for i, o in enumerate(kin) if o.id == self.id or o.id.startswith(self.id) or self.id.startswith(o.id)]
        if not mine:
            return None
        i = mine[0]
        return {
            "prev": self.titled(kin[i - 1]) if i else None,
            "next": self.titled(kin[i + 1]) if i + 1 < len(kin) else None,
        }

    @staticmethod
    def titled(o: "Urn") -> dict:
        """Its brief, with its title where its kind keeps a title field."""
        out = o.brief()
        try:
            out["title"] = o.typed.read_field("title")
        except Exception:
            pass
        return out

    @property
    def field(self) -> str:
        """The field a write-back replaces, its field param, else with a section or a tool its kind's section_field,
        which a tool on the bare urn replaces whole; empty when the write-back is its kind's note. ValueError for a
        param that is not a field's name, and for a comment, which fossil keeps as it was written."""
        if self.comment:
            raise ValueError("a comment is not written back: %s" % self)
        sectioned = self.at or self.params.get("tool")
        name = self.params.get("field", "") or (self.typed.section_field if sectioned else "")
        if name and not FIELD.fullmatch(name):
            raise ValueError("not a field: %s" % name)
        return name

    @property
    def comment(self) -> str:
        """The comment on it that it names, its comment param, with at a section of that comment; empty for none. A
        negative param names one by its place, -1 the last, and gives that one's change number. ValueError for one
        that is no change's number or place, or a place it has no comment at."""
        rid = self.params.get("comment", "")
        if rid and not COMMENT.fullmatch(rid):
            raise ValueError("not a comment: %s" % rid)
        if rid.startswith("-"):
            found = type(self)(self.kind, self.id).typed.comments()
            if int(rid) < -len(found):
                raise ValueError("%s has no comment %s" % (self.identity, rid))
            return found[int(rid)].params["comment"]
        return rid

    @property
    def helper(self) -> Optional["Urn"]:
        """Who makes the value written back, as a urn: the bot, tool or prompt its param of that name gives, as
        urn:tkt:bot:<nick>, urn:tkt:tool:<namespace>:<name>, a bare tool name meaning the empty namespace, or
        urn:tkt:mcp:prompts:<name>; else None. ValueError when it gives more than one."""
        given = [(key, self.params[key]) for key in HELPERS if self.params.get(key)]
        if len(given) > 1:
            raise ValueError("more than one of %s in %s" % (", ".join(k for k, _ in given), self))
        if not given:
            return None
        key, name = given[0]
        kind, prefix = HELPERS[key]
        if key == "tool" and ":" not in name:
            prefix = ":"
        return Urn(kind, prefix + name)

    @property
    def acted(self) -> str:
        """The name of the activity on itself its tool names, as self:move names move; empty for any other tool."""
        helper = self.helper
        return (
            helper.id[len("self:") :]
            if helper is not None and helper.kind == "tool" and helper.id.startswith("self:")
            else ""
        )

    @staticmethod
    def written(old: str, value: str, at: str = "", by: str = "", replace: bool = False) -> tuple:
        """A field's new text and the anchor its page gives the write: value placed in the section of old that at
        names, as markdown.place puts it, held by note_key(by), or with replace as that section's own text; else
        value as the whole, with no anchor. ValueError when old has no such section."""
        if not at:
            return value, ""
        from . import markdown

        if replace:
            return markdown.rewrite(old, at, value), at
        return markdown.place(old, at, value, Urn.note_key(by))

    @property
    def updatable(self) -> bool:
        """Whether a write-back to the address its params give can be made: its kind's fields with a field param,
        else its kind's note."""
        if not self.field:
            return self.annotatable
        held = self.held
        return held is not None and held.write_field is not Urn.write_field

    def update(self, value: str, by: str = "") -> str:
        """Value written back to what it names, at the address its params give: its field param's field, in the
        section its at param names when given; without a field, its kind's note, as annotate makes it. by is who
        wrote it, else its helper as kind:id, as bot:diagrammer. The anchor its page gives the write, else empty. NotImplementedError for a
        kind with no such field or note."""
        helper = self.helper
        if not by and helper is not None:
            by = "%s:%s" % (helper.kind, helper.id)
        tool = helper is not None and helper.kind in ("tool", "mcp")
        # a bot's note at a section with no field named stays its kind's note there, as before sections had a field
        if not self.field or (not self.params.get("field") and not tool):
            return self.annotate(value, by)
        if not self.updatable:
            raise NotImplementedError("a %s has no fields to write" % self.noun)
        typed = self.typed
        # a tool's value is made from the section itself, so it replaces that section's text; a bot's is its note there
        new, mark = self.written(typed.read_field(self.field) if self.at else "", value, self.at, by, tool)
        typed.write_field(self.field, new)
        return mark

    def extract(self) -> "Urn":
        """The section its at param names pulled out as a new one of its kind, below it as child makes one: all under
        the section's heading is the new one's text, and the new one's urn is left there in its place. The new one's
        urn. NotImplementedError for a kind that makes no child, ValueError without a section, or for one with
        nothing under its heading."""
        held = self.held
        if held is None or held.child is Urn.child:
            raise NotImplementedError("nothing is extracted from a %s" % self.noun)
        from . import markdown

        typed, old = self.section_of("is extracted")
        under = markdown.cut(old, self.at)[1]
        if not under.strip():
            raise ValueError("%s has nothing under its heading to extract" % self.at)
        made = typed.child(markdown.title(old, self.at), under)
        typed.write_field(self.field, markdown.cut(old, self.at, str(made))[0])
        return made

    def move(self, to: Optional["Urn"] = None) -> "Urn":
        """The section its at param names moved to where to names, as receive takes it in there, its heading and
        subsections with it, and removed from where it was with nothing left in its place; with no to, moved out as
        a new one of its kind below it, as child makes one. A move within one field is one write. The urn of where
        it now is. ValueError without a section, for one with nothing under its heading to make a child of, or for
        a to inside the section moved; NotImplementedError with no to for a kind that makes no child."""
        typed = self.typed
        if type(typed) is not type(self):
            return typed.move(to)
        from . import markdown

        typed, old = self.section_of("is moved")
        left, block = markdown.drop(old, self.at)
        if to is None:
            if type(typed).child is Urn.child:
                raise NotImplementedError("nothing is moved out of a %s" % self.noun)
            under = markdown.cut(old, self.at)[1]
            if not under.strip():
                raise ValueError("%s has nothing under its heading to move" % self.at)
            made = typed.child(markdown.title(old, self.at), under)
            typed.write_field(self.field, left)
            return made
        if to == self and to.level == 0:
            if to.at and markdown.section(left, to.at) is None:
                raise ValueError("no section %s outside the one moved" % to.at)
            return to.receive(block, left)
        made = to.receive(block)
        # read again, since a note on the same one may have been written into this field
        typed.write_field(self.field, markdown.drop(typed.read_field(self.field), self.at)[0])
        return made

    def receive(self, block: str, text: str = None) -> "Urn":
        """A block of markdown taken in at the address its params give: with note=new, as its kind's note; with
        after, before or top, as markdown.put places it, under its section else at the top level; with a section, last
        in it, leveled below it; else at the end of its kind's section_field, with replace=all in place of all of it,
        or with any other replace merged by section name.
        text, when given, is written in place of the field as read. The urn of where the block now is. ValueError for
        a kind whose text has no sections, a comment, or a block with a section named as one already there."""
        if self.level < 0 and not self.comment:
            anchor = self.annotate(block)
            numbered = re.fullmatch(r"comment-(\d+)", anchor or "")
            return Urn(
                self.kind, self.id, "", {"comment": numbered.group(1)} if numbered else {"at": anchor} if anchor else {}
            )
        typed = self.typed
        name = typed.section_field
        if not name or self.comment or self.params.get("field", name) != name:
            raise ValueError("nothing is moved into %s" % self)
        from . import markdown

        old = typed.read_field(name) if text is None else text
        before, top, after = (
            self.params.get("before") or "",
            int(self.params.get("top") or 0),
            self.params.get("after") or "",
        )
        if before or top or after:
            new, made = markdown.put(old, block, self.at, before, top, after)
        elif self.at:
            new, made = markdown.nest(old, self.at, block)
        elif self.params.get("replace") == "all":
            new, made = block.strip("\n"), ""
        else:
            new, made = markdown.append(old, block, bool(self.params.get("replace")))
        typed.write_field(name, new)
        at = made or self.at
        return Urn(self.kind, self.id, "", {"at": at} if at else {})

    def section_of(self, done: str) -> tuple:
        """Its kind's class and the text of its section_field, for what is done to the section its at param names;
        ValueError without a section, or for a kind whose text has none, done saying what was asked."""
        typed = self.typed
        if not typed.section_field or not self.at or self.field != typed.section_field:
            raise ValueError("only a section of a %s's %s %s" % (self.noun, typed.section_field or "text", done))
        return typed, typed.read_field(self.field)

    def child(self, title: str, text: str) -> "Urn":
        """A new one of its kind with that title and text, below it in its kind's hierarchy, as its urn;
        NotImplementedError for a kind with none."""
        raise NotImplementedError("a %s has nothing below it" % self.noun)

    def read_field(self, name: str) -> str:
        """One of its fields' text, for a kind with fields; NotImplementedError for any other."""
        raise NotImplementedError("a %s has no fields" % self.noun)

    def write_field(self, name: str, value: str) -> None:
        """One of its fields replaced by value, for a kind with fields; NotImplementedError for any other."""
        raise NotImplementedError("a %s has no fields" % self.noun)

    def metadata_schema(self) -> dict:
        """Its metadata as an object schema, each property constraining what its field may hold; NotImplementedError
        for a kind with none."""
        held = self.held
        if held is None or held.metadata_schema is Urn.metadata_schema:
            raise NotImplementedError("a %s has no metadata" % self.noun)
        return held.metadata_schema(self.typed)

    def metadata_values(self) -> dict:
        """Every metadata field's value, by name, as its kind holds it."""
        held = self.held
        if held is None or held.metadata_values is Urn.metadata_values:
            raise NotImplementedError("a %s has no metadata" % self.noun)
        return held.metadata_values(self.typed)

    def metadata(self, fields=None) -> dict:
        """Its metadata's values by name, each field its schema has or only those given; KeyError for a name its
        schema lacks. A name may be given as its @field address."""
        known = self.metadata_schema()["properties"]
        names = [n.removeprefix("@") for n in fields] if fields else list(known)
        unknown = [n for n in names if n not in known]
        if unknown:
            raise KeyError("no such %s metadata: %s" % (self.noun, ", ".join(unknown)))
        have = self.metadata_values()
        return {n: have.get(n) for n in names}

    def empties(self, fields=None, values=None) -> list:
        """The metadata fields, of all or of those given, that hold nothing: no value, or an empty or false one; its
        kind's lineage fields, which are linked, and its unguessed fields, which are a person's choice, left out.
        With values, its metadata as already read, they are not read again."""
        skip = set(getattr(self.held, "lineage_fields", ())) | set(getattr(self.held, "unguessed_fields", ()))
        values = self.metadata(fields) if values is None else values
        return [n for n, v in values.items() if not v and n not in skip]

    def write_metadata(self, values: dict) -> None:
        """Each metadata field given set to its value, a list written as its words."""
        for name, value in values.items():
            self.typed.write_field(name, " ".join(map(str, value)) if isinstance(value, list) else str(value))

    def delete(self) -> None:
        """What it names removed, as its kind removes one; NotImplementedError for a kind that cannot."""
        held = self.held
        if held is None or held.delete is Urn.delete:
            raise NotImplementedError("a %s cannot be deleted" % self.noun)
        return held.delete(self.typed)

    def archive(self) -> "Urn":
        """What it names put away, as its kind does that, as the urn it then has; NotImplementedError for a kind
        that cannot."""
        held = self.held
        if held is None or held.archive is Urn.archive:
            raise NotImplementedError("a %s cannot be archived" % self.noun)
        return held.archive(self.typed)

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

    # its kind's urns as a collection, after django's managers
    objects = Manager()
    # where the tracker keeps the kind as sql: a table or subquery, each field's expression in it by name, id among them, and its order
    table, columns, order = "", {}, ""

    @classmethod
    def lineage(cls) -> dict:
        """Every one of the kind's ids in its order, each to its parent's id, None at the top; NotImplementedError
        for a kind with no listing."""
        raise NotImplementedError("a %s has no listing" % (cls.held_kind or "urn"))

    @classmethod
    def ordered(cls, up, ids: list) -> list:
        """The children of up, or the top's for None, in the order a kind shows them; its lineage's by default."""
        return ids

    @classmethod
    def made(cls, id: str, tree: dict = None) -> "Urn":
        """One of the kind by its id, holding the lineage it was read with."""
        obj = cls(cls.held_kind, id)
        if tree is not None:
            object.__setattr__(obj, "_tree", tree)
        return obj

    def urn(self, view: str = "", **params) -> "Urn":
        """The plain urn of what it names, with the view and params given."""
        return Urn(self.kind, self.id, view, params)

    def keyed(self, tree: dict) -> str:
        """Its id as its kind's lineage keys it."""
        return self.id

    def as_typed(self) -> "Urn":
        typed = self.typed
        if typed is not self and "_tree" in self.__dict__:
            object.__setattr__(typed, "_tree", self.__dict__["_tree"])
        return typed

    def tree(self) -> dict:
        return self.__dict__["_tree"] if "_tree" in self.__dict__ else type(self).lineage()

    def outlined(self) -> list:
        """Its kind's section_field as outline gives its sections, each with its name and its parent's; empty for a
        kind whose text has none."""
        typed = self.typed
        if not typed.section_field:
            return []
        from . import markdown

        return markdown.outline(typed.read_field(typed.section_field) or "")[1]

    def section_name(self) -> str:
        """The name its section goes by in its kind's outline, as its at param finds it; empty for none."""
        from . import markdown

        found = self.at and markdown.section(self.typed.read_field(self.typed.section_field) or "", self.at)
        return found[3] if found else ""

    def sections(self) -> list["Urn"]:
        """The sections directly under it in its kind's section_field: under its section, else the top ones."""
        under = self.section_name() if self.at else ""
        return [Urn(self.kind, self.id, "", {"at": s["name"]}) for s in self.outlined() if s["parent"] == under]

    def parent(self) -> Optional["Urn"]:
        """The one it is under, None at the top: a section's is the section it is under, else what it is a section
        of; a comment's is what it is on; anything else's, as its kind's lineage gives it."""
        if self.comment:
            return Urn(self.kind, self.id).typed
        if self.at and self.typed.section_field:
            name = self.section_name()
            up = next((s["parent"] for s in self.outlined() if s["name"] == name), "")
            return Urn(self.kind, self.id, "", {"at": up}) if up else Urn(self.kind, self.id).typed
        typed = self.as_typed()
        if typed is not self:
            return typed.parent()
        tree = self.tree()
        up = tree.get(self.keyed(tree))
        return self.made(up, tree) if up else None

    def children(self) -> Union[Query, list["Urn"]]:
        """Those under it, in its kind's order; a section's are its subsections, a comment has none."""
        if self.comment:
            return []
        if self.at and self.typed.section_field:
            return self.sections()
        typed = self.as_typed()
        if typed is not self:
            return typed.children()
        tree = self.tree()
        key = self.keyed(tree)
        return Query(type(self), self.ordered(key, [i for i, up in tree.items() if up == key]), tree)

    def siblings(self) -> Query:
        """The others under its parent, or at the top with it, in its kind's order."""
        typed = self.as_typed()
        if typed is not self:
            return typed.siblings()
        tree = self.tree()
        key = self.keyed(tree)
        up = tree.get(key)
        return Query(type(self), self.ordered(up, [i for i, p in tree.items() if p == up and i != key]), tree)

    @classmethod
    def parse(cls, text: UrnStr, known=None) -> "Urn":
        """A urn from the whole of a text in any of its forms, a bare kind checked against known, else kinds();
        ValueError for text that is not one. On a kind's class, one of that kind, of that class."""
        if cls.held_kind:
            found = Urn.parse(text, None if known is None else set(known) | {cls.held_kind})
            if found.kind != cls.held_kind:
                raise ValueError("not a %s urn: %s" % (cls.held_kind, text))
            return cls(found.kind, found.id, found.view, found.params)
        return super().parse(text, known)

    @classmethod
    def load(cls, value: Union["Urn", UrnStr, dict], known=None) -> "Urn":
        """A urn as its kind's class from any of its forms: a urn, its text, or its json, by its urn or its kind, id
        and view. On a kind's class, one of that kind; ValueError for a value that is not one."""
        if isinstance(value, Urn):
            text = str(value)
        elif isinstance(value, str):
            text = value
        elif isinstance(value, dict):
            given = [str(value.get(k) or "") for k in ("kind", "id", "view")]
            text = value.get("urn") or str(Urn(*given, dict(value.get("params") or {})))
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
            names = [kind] + [s for s, (k, _) in grammar.short.items() if k == kind]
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
        if not kind:
            ours = "(%s|%s):" % (anycase("urn:tkt"), anycase("tkt"))
            text["pattern"] = r"^(%s(%s)|%s/(;\S*)?|%s[a-z][a-z0-9-]*:?(;\S*)?)$" % (prefix, ids, ours, ours)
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
        if self.params:
            out["params"] = dict(self.params)
        out.update((name, getattr(typed, name)) for name in typed.json_fields)
        return out


Urn.base = Urn


def default(self):
    """A libtkt.dataclass's urn: its class's kind and its id; None when it has no id."""
    id = getattr(self, "id", None)
    return Urn(class_kind(type(self)), str(id)) if id not in (None, "") else None


_swept = []


def owner(kind: str):
    """The library of the plugin whose kind this is, imported, so its kind's class is registered; failing that, every
    plugin's library, once a process, for a kind a plugin defines beside its own, as wiki's template. None for none."""
    library(Urn(kind, "x").plugin or kind)
    if kind in KINDS.held or _swept:
        return None
    from . import found_plugins

    _swept.append(True)
    for p in found_plugins():
        library(p.get("name"))
    return None


# each kind's class, by its kind; a kind not held is looked for in the library of the plugin that owns it
KINDS = Registry(find=owner)


class ResourceUrn(Topology, Urn):
    """A urn of a tagged resource, a ticket or a wiki page, with a related view: its kind's tagged report filtered
    to its tags, whose json is its graph's related edges; and a topo view, its neighborhood."""

    related_report = ""
    views = ("related", "topo")

    def related_tags(self):
        """Its tags, as its metadata gives them, for its related view."""
        return self.metadata(["tags"])["tags"]

    def view_related(self) -> Urn:
        tags = self.related_tags() or ""
        words = " ".join(tags) if isinstance(tags, list) else str(tags)
        return Urn("report", self.related_report, "", {"tags": " ".join(words.split())}).typed


class View(str):
    """What ~x gives for a resource: its text, as its kind shows it, and called, the view of it its args pick, as
    (~x)(format="json"), which x[:] and x;format=json spell. A kind renders a format by a render_<format> method.
    ValueError for a format nothing renders."""

    def __new__(cls, urn: "Urn", text: str):
        made = super().__new__(cls, text)
        made.urn = urn
        return made

    def __call__(self, format: str = "", **args):
        if not format:
            return str(self)
        render = getattr(self.urn.typed, "render_%s" % format, None)
        if render is not None:
            return render(**args)
        raise ValueError("a %s has no %s view" % (self.urn.noun, format))


def route_table(plugins: Optional[dict] = None) -> dict:
    """Each urn kind's routes by view and its list page, for ticket and every plugin kind whose class gives any, with
    the views plugins declare on any kind in their routes config, a kind's own winning."""
    if plugins is None:
        plugins = config("plugins") or {}
    out = {}
    named = {c.get("kind") or n for n, c in plugins.items() if isinstance(c, dict)}
    owned = {
        k for c in plugins.values() if isinstance(c, dict) and isinstance(c.get("kinds"), dict) for k in c["kinds"]
    }
    for kind in sorted({"ticket"} | named | owned):
        try:
            held = Urn(kind, "x").held
        except Exception:
            continue
        routes, listed = dict(getattr(held, "routes", None) or {}), getattr(held, "list_route", "")
        # a view its kind makes rather than routes is served under the kind's own plugin page
        own = "/ext/tkt/plugin/%s/{path}/" % (Urn(kind, "x").plugin or kind)
        routes.update({v: own + v for v in getattr(held, "views", ()) if v not in routes})
        if routes or listed:
            out[kind] = {"routes": routes, "list": listed}
        if getattr(held, "noun_given", ""):
            out.setdefault(kind, {"routes": {}, "list": ""})["noun"] = held.noun_given
        if getattr(held, "shorthands", None):
            out.setdefault(kind, {"routes": {}, "list": ""})["shorthands"] = held.shorthands
    for c in plugins.values():
        for kind, views in ((c.get("routes") or {}) if isinstance(c, dict) else {}).items():
            if isinstance(views, dict):
                at = out.setdefault(kind, {"routes": {}, "list": ""})["routes"]
                at.update({v: t for v, t in views.items() if isinstance(t, str) and v not in at})
    return out


PLACE = re.compile(r"\{(id|path|src|line)\}")


def unroute(path: str, query: Optional[dict] = None, table: Optional[dict] = None) -> Optional[Urn]:
    """The urn a page's path and query name by the routes, a route read backwards, as href fills one: its id where
    the route puts it, in its path or a query pair; a src file's path and lines where a src route puts them. None for
    an address no route names."""
    from urllib.parse import unquote

    query = query or {}
    for kind, entry in (route_table() if table is None else table).items():
        for view, route in (entry.get("routes") or {}).items():
            head, _, tail = route.partition("?")
            names, parts, i = [], [], 0
            for m in PLACE.finditer(head):
                parts.append(re.escape(head[i : m.start()]))
                parts.append("(?P<%s>[^/]+)" % m[1] if m[1] == "id" else "(?P<%s>.+?)" % m[1])
                names.append(m[1])
                i = m.end()
            parts.append(re.escape(head[i:]))
            got = re.fullmatch("".join(parts), path)
            if not got:
                continue
            found = {k: unquote(v) for k, v in got.groupdict().items()}
            for pair in tail.split("&") if tail else ():
                key, _, value = pair.partition("=")
                m = PLACE.fullmatch(value)
                if m and query.get(key):
                    found[m[1]] = query[key]
            if "src" in found:
                lines = (found.get("line") or "").split("-")
                at = "#" + "-".join("L" + n for n in lines) if lines[0] else ""
                found["id"] = "fs::" + found["src"] + at
            id = found.get("id") or found.get("path")
            if id:
                return Urn(kind, id, view)
    return None


def here(environ: Optional[dict] = None) -> Optional[Urn]:
    """The urn the page a request is for names, by the routes read backwards from its address under the site; None
    for a page no route names."""
    from urllib.parse import parse_qsl

    env = os.environ if environ is None else environ
    at = (env.get("SCRIPT_NAME") or "") + (env.get("PATH_INFO") or "")
    i = at.find("/ext/tkt/plugin/")
    return unroute(at[i:] if i >= 0 else at, dict(parse_qsl(env.get("QUERY_STRING") or "")))


# libtkt's own kinds, registered as they load; the names here are theirs, for those who import them from urn
from .kinds.config import Config  # noqa: E402, F401
from .kinds.src import LISTINGS, PROVIDERS, Src, folder_of, fs_recent, git_recent  # noqa: E402, F401
from .kinds.ticket import Ticket  # noqa: E402, F401
