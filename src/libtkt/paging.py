"""A list as the data api gives it, a page at a time: {source, items, limit, offset, next, total}, the same for any
collection sliced as x[a:b], whether a kind's objects, a report's rows or a plain list. Each collection takes the slice
the cheapest way it can, as sql's limit and offset where it has sql."""

from urllib.parse import urlencode

# how many a page holds when none is asked, and the most it holds when more is
LIMIT, MOST = 50, 500

# the params that pick a page, kept apart from those that filter
WINDOW = ("offset", "limit")


def window(args) -> tuple:
    """The offset and limit a mapping asks for, as numbers, the limit defaulted and capped."""

    def number(name, default):
        got = str(args.get(name) or "")
        return int(got) if got.isdigit() else default

    return number("offset", 0), min(number("limit", LIMIT), MOST)


def item(found):
    """One of a page's items as json: a urn as its brief, with any row it was read with; anything else as it is."""
    from .urn import Urn

    if isinstance(found, Urn):
        return dict(found.__dict__.get("_row") or {}, **found.brief())
    return found


class Mapped:
    """A sliceable collection seen through made, which turns each batch it yields into rows; a slice of it is a slice
    of the collection, so the window still reaches the sql underneath."""

    def __init__(self, source, made):
        self.source, self.made = source, made

    def __getitem__(self, i):
        if isinstance(i, slice):
            return Mapped(self.source[i], self.made)
        return list(self)[i]

    def __iter__(self):
        return iter(self.made(list(self.source)))


def page(found, offset: int = 0, limit: int = LIMIT, source="", path: str = "", args=None) -> dict:
    """The page of found at offset, of at most limit; next is path asked for the page after, null at the end; total
    only for a collection that counts itself cheaply, by a total method."""
    got = list(found[offset : offset + limit + 1])
    out = dict(source=str(source), items=[item(x) for x in got[:limit]], limit=limit, offset=offset, next=None)
    if len(got) > limit and path:
        rest = {k: v for k, v in dict(args or {}).items() if k not in WINDOW}
        out["next"] = "%s?%s" % (path, urlencode(dict(rest, offset=offset + limit, limit=limit)))
    total = getattr(found, "total", None)
    if callable(total):
        out["total"] = total()
    return out
