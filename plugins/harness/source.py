"""What an instruction is about: a primary source, by its urn."""

import functools

import libtkt
from libtkt import Plugin
from libtkt.urn import Urn


@libtkt.dataclass(frozen=True)
class PrimarySource:
    """What an instruction is about, by reference: its ref, a urn, or its kind and id, each filling in the other; its
    text is what the urn's kind shows of it, or of the comment it names, or only the section at names, by the ref's at param or its own. ValueError
    for a urn that names nothing with a text."""

    ref: str = ""
    kind: str = ""
    id: str = ""
    at: str = ""

    def __post_init__(self):
        given = Urn.parse(self.ref) if self.ref else Urn(self.kind, self.id)
        note = {"comment": given.comment} if given.comment else {}
        found, at = Urn(given.kind, given.id, "", note).typed, self.at or given.params.get("at") or ""
        if not found.resolves:
            raise ValueError("no such source: %s" % found)
        ref = str(Urn(found.kind, found.id, "", dict(note, at=at)) if at else found)
        for name, value in (("ref", ref), ("kind", found.kind), ("id", found.id), ("at", at)):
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
        """Its urn's label; a section's names its heading and the resource it is of, with its own urn to read more by."""
        if not self.at:
            return self._urn.label
        heading = (self.text.splitlines() or [""])[0].lstrip("# ").strip() or self.at
        return "section %s of %s, %s" % (heading, self._urn.label, self.ref)

    @property
    def title(self) -> str:
        """A ticket's title, the heading its text starts with; any other source's name."""
        if self.kind != "ticket":
            return self.id
        first = (self.text.splitlines() or [""])[0]
        return first.lstrip("# ").strip()

    @functools.cached_property
    def text(self) -> str:
        """The source as its kind shows it, or its section at alone, read once; ValueError when it has no such section."""
        from libtkt import markdown

        whole = self._urn.resolve()
        n, cap = whole.count("\n") + 1, int(Plugin("harness").config("source_lines") or 0)
        if self.kind == "src" and not self._urn.lines and cap and n > cap:
            raise ValueError(
                "%s is %d lines, over %d: name the lines, as %s#L1-L%d" % (self.ref, n, cap, self.ref, cap)
            )
        return markdown.body(whole, self.at) if self.at else whole
