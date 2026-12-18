"""An instruction's library: the refs it is given, each a urn and a prompt's arguments, and their reading into the MCP
items the gateway gives."""

import dataclasses
from typing import Iterable, Iterator, Optional, Union

from libtkt import mcp
from libtkt.mcp.client import Client
from libtkt.urn import Address, Urn


@dataclasses.dataclass(frozen=True)
class Ref:
    """One ref of a library: a urn by its identity, and the arguments a prompt is filled with."""

    ref: str = ""
    arguments: dict = dataclasses.field(default_factory=dict)

    @classmethod
    def of(cls, given) -> "Ref":
        """A ref as given: itself, a urn or its text, or as json, {ref, arguments}."""
        if isinstance(given, Ref):
            return given
        if isinstance(given, (str, Address)):
            return cls(ref=str(given))
        return cls(ref=given["ref"], arguments=dict(given.get("arguments") or {}))

    @property
    def urn(self) -> Urn:
        return Urn.parse(self.ref)

    @property
    def prompt(self) -> bool:
        """Whether it names an MCP prompt, which instructs the agent rather than being named in the request."""
        p = mcp.primitive(self.ref)
        return bool(p and p.primitive == "prompts")


Given = Union["Library", Ref, dict, str, Address, Iterable[Union[Ref, dict, str, Address]], None]


@dataclasses.dataclass(frozen=True)
class Library:
    """The refs an instruction is given, in order: Library[urn, ...], each a urn, its text, a Ref or its json. A + b is a
    with each ref of b whose ref a lacks; x in a asks for a ref by its urn text or as a Ref."""

    refs: tuple[Ref, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "refs", tuple(Ref.of(r) for r in self.refs))

    def __class_getitem__(cls, refs) -> "Library":
        return cls(refs if isinstance(refs, tuple) else (refs,))

    @classmethod
    def of(cls, given: Given) -> "Library":
        """A library as given: itself, none, one ref, or refs, each a urn, its text, a Ref or its json."""
        if isinstance(given, Library):
            return given
        if given is None:
            return cls()
        if isinstance(given, (Ref, dict, str, Address)):
            return cls((given,))
        return cls(tuple(given))

    def __iter__(self) -> Iterator[Ref]:
        return iter(self.refs)

    def __len__(self) -> int:
        return len(self.refs)

    def __contains__(self, ref: Union[str, Ref]) -> bool:
        text = ref.ref if isinstance(ref, Ref) else ref
        return any(r.ref == text for r in self.refs)

    def __add__(self, other: Given) -> "Library":
        out = list(self.refs)
        for r in Library.of(other):
            if not any(o.ref == r.ref for o in out):
                out.append(r)
        return Library(tuple(out))

    def __str__(self) -> str:
        return "[%s]" % ", ".join(r.ref for r in self.refs)

    @property
    def prompts(self) -> "Library":
        """Its refs that name an MCP prompt."""
        return Library(tuple(r for r in self.refs if r.prompt))

    @property
    def first_prompt(self) -> str:
        """The urn of its first prompt, which names what ran an instruction with no tool; empty for none."""
        prompts = self.prompts
        return prompts.refs[0].ref if prompts else ""

    def unprompted(self, request: str) -> str:
        """The request less the words that name one of its prompts, since a prompt instructs rather than being asked."""
        prompts = self.prompts
        return " ".join(w for w in request.split() if w not in prompts) if prompts else request

    def to_json(self) -> list:
        return [dataclasses.asdict(r) for r in self.refs]

    def read(self) -> list:
        """Each ref as the mcp.Item it names, read over one session with the gateway; every one failed when the gateway
        cannot be reached."""
        if not self.refs:
            return []
        try:
            client = Client()
        except Exception as e:
            why = "the MCP gateway is not reachable (%s)" % e
            return [mcp.Item.of(r.ref, r.arguments, why=why) for r in self.refs]
        listed: dict = {}
        return [mcp.Item.of(r.ref, r.arguments, client, listed) for r in self.refs]


@dataclasses.dataclass(frozen=True)
class Trace(Library):
    """A library that is a path along a graph: its urns in the order reached, a urn again where the path came back to
    it, and at, the step it stands on, by default the last. T + urn steps on to the urn, dropping the steps ahead of at;
    adding the urn it stands on is no step."""

    at: int = -1

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "at", self.at + len(self.refs) if self.at < 0 and self.refs else max(self.at, 0))

    @property
    def here(self) -> Optional[Ref]:
        return self.refs[self.at] if self.refs else None

    @property
    def behind(self) -> int:
        return self.at

    @property
    def ahead(self) -> int:
        return len(self.refs) - 1 - self.at if self.refs else 0

    def step(self, by: int) -> "Trace":
        """The trace standing by steps back or forward; itself when there is no such step."""
        to = self.at + by
        return dataclasses.replace(self, at=to) if by and 0 <= to < len(self.refs) else self

    def __add__(self, other: Given) -> "Trace":
        out = list(self.refs[: self.at + 1])
        for r in Library.of(other):
            if not out or out[-1].ref != r.ref:
                out.append(r)
        return Trace(tuple(out))

    @property
    def moves(self) -> list:
        """Each move along it, a pair of consecutive urns that differ."""
        return [(a.ref, b.ref) for a, b in zip(self.refs, self.refs[1:]) if a.ref != b.ref]
