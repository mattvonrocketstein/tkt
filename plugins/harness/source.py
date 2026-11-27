"""What an instruction is about: a primary source, by its urn."""

import functools

import libtkt
from libtkt.urn import Urn


@libtkt.dataclass(frozen=True)
class PrimarySource:
    """What an instruction is about, by reference: its ref, a urn, or its kind and id, each filling in the other; its
    text is what the urn's kind shows of it. ValueError for a urn that names nothing with a text."""

    ref: str = ""
    kind: str = ""
    id: str = ""

    def __post_init__(self):
        found = (Urn.parse(self.ref) if self.ref else Urn(self.kind, self.id)).identity.typed
        if not found.resolves:
            raise ValueError("no such source: %s" % found)
        for name, value in (("ref", str(found)), ("kind", found.kind), ("id", found.id)):
            object.__setattr__(self, name, value)
        object.__setattr__(self, "_urn", found)

    def __repr__(self) -> str:
        return "PrimarySource(%s)" % self.ref

    def urn(self) -> Urn:
        """The urn of what it is about."""
        return self._urn

    @property
    def noun(self) -> str:
        return self._urn.noun

    @property
    def label(self) -> str:
        return self._urn.label

    @property
    def title(self) -> str:
        """A ticket's title, the heading its text starts with; any other source's name."""
        if self.kind != "ticket":
            return self.id
        first = (self.text.splitlines() or [""])[0]
        return first.lstrip("# ").strip()

    @functools.cached_property
    def text(self) -> str:
        """The source as its kind shows it, read once."""
        return self._urn.resolve()
