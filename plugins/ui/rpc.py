"""ui's json-rpc methods, which the jsonrpc plugin publishes as ui.<method>. Bare, it lists them."""

import json
import re
import sys


def m_urns(p):
    """The urn browser's kinds, ticket and each plugin's whose config sets urn_browser, each with its noun, whether it
    resolves, its routes by view and its list page; with all, every kind that has a class; with kind, the ids of that kind this can list, each with a title. Src's folders are listed by ui's
    socket on the hub, not here."""
    from libtkt import config
    from libtkt.urn import Urn

    from libtkt.urn import KINDS, kinds

    kind = str(p.get("kind") or "")
    if not kind:
        plugins = {n: c for n, c in (config("plugins") or {}).items() if isinstance(c, dict)}
        shown = {"ticket", "src"} | {c.get("kind") or n for n, c in plugins.items() if c.get("urn_browser")}
        if p.get("all"):
            shown |= {k for k in kinds() if Urn(k, "x").held} | set(KINDS.held)
        return [
            {
                "kind": k,
                "noun": Urn(k, "x").noun,
                "resolves": Urn(k, "x").resolves,
                "routes": getattr(Urn(k, "x").held, "routes", None) or {},
                "list": getattr(Urn(k, "x").held, "list_route", ""),
            }
            for k in sorted(shown)
        ]
    under = str(p.get("under") or "")
    limit = int(p.get("limit") or 0) or (1000000 if under == "/*" else 50)
    if under.endswith("/*") and under != "/*":
        return under_listed(Urn(kind, under[:-2].rstrip(":")).typed, int(p.get("limit") or 0) or None)
    held = Urn(kind, "x").held
    try:
        return listed(held, "", limit) if held else []
    except NotImplementedError:
        return []


def under_listed(urn, limit) -> list:
    """The urns under one, as its children() gives them, each as its own kind lists it, with that kind; all of them
    without a limit."""
    kids, rows = list(urn.children())[:limit], {}
    for kind in {c.kind for c in kids}:
        held = next(c.held for c in kids if c.kind == kind)
        try:
            rows[kind] = listed(held, "", 1000000) if held else []
        except NotImplementedError:
            rows[kind] = []
    out = []
    for child in kids:
        want = child.id.lower() if child.kind == "ticket" else child.id
        found = next((r for r in rows[child.kind] if str(r["id"]).startswith(want)), None)
        out.append(dict(found or {"urn": str(child), "id": child.id, "title": ""}, kind=child.kind))
    return out


def listed(held, prefix: str, limit: int) -> list:
    """A kind's ones whose ids start with prefix, newest first where its kind reads a time, each as its urn, id,
    title and any other column its kind reads; NotImplementedError for a kind with no listing."""
    found = held.objects.filter(id__startswith=prefix.lower() if held.held_kind == "ticket" else prefix)
    if "mtime" in (held.columns or {}):
        found = found.order_by("-mtime")
    out = []
    for o in found[:limit]:
        row = o.__dict__.get("_row") or {}
        out.append(dict(row, urn=str(o), id=o.id, title=row.get("title") or getattr(o, "title", "") or ""))
    return out


def m_complete(p):
    """The urns that finish a partial one, as the locbar's composer types it: before a kind's colon, the kinds that
    start with what is typed; after it, that kind's ids that start with the rest. Its items, each with its urn, the
    segment it finishes and a title, and a note saying why there are none."""
    text, limit = str(p.get("urn") or ""), int(p.get("limit") or 20)
    rest = re.sub(r"^(urn:(tkt:?)?)?", "", text)
    if ":" not in rest:
        items = [
            {"urn": "urn:tkt:%s:" % k["kind"], "segment": k["kind"], "title": k["noun"]}
            for k in m_urns({"all": True})
            if k["kind"].startswith(rest)
        ][:limit]
        return {"items": items, "note": "" if items else "no kind starts with %r" % rest}
    from libtkt.urn import Urn

    kind, prefix = rest.split(":", 1)
    # a kind's root id, as its list page's urn ends, completes as no id at all
    prefix = "" if prefix == "/" else prefix
    held = Urn(kind, "x").held
    if not held:
        return {"items": [], "note": "no class holds the kind %r; is its plugin's library there?" % kind}
    try:
        items = [{"urn": it["urn"], "segment": it["id"], "title": it["title"]} for it in listed(held, prefix, limit)]
    except NotImplementedError:
        return {"items": [], "note": "%s has no listing, so its ids cannot be completed" % held.__name__}
    return {"items": items, "note": "" if items or not prefix else "no %s id starts with %r" % (kind, prefix)}


def m_resolve(p):
    """What a urn names, read as ~ reads it, a section whole, with the urn in its canonical form; TypeError for
    an action, which is run, not read."""
    from libtkt.urn import Urn

    urn = Urn.parse(str(p.get("urn") or ""))
    if urn.helper is not None:
        raise TypeError("%s names an action, which is run, not read" % urn)
    text = ~urn
    return {"urn": str(urn), "text": str(text) if isinstance(text, str) else text}


def named(p):
    """The urn a call names, which must be there."""
    from libtkt.urn import Urn

    urn = Urn.parse(str(p.get("urn") or ""))
    if not urn.exists():
        raise LookupError("no %s %s" % (urn.noun, urn.id))
    return urn


def m_run(p):
    """Run an action urn, ~urn called, on something that must be there; the urn it ran, where its kind's list is, and
    for an action that lands somewhere, that urn, its section and its page."""
    from libtkt.urn import Urn

    urn = Urn.parse(str(p.get("urn") or ""))
    named({"urn": str(Urn(urn.kind, urn.id))})
    if urn.helper is None:
        raise TypeError("%s names no action, so there is nothing to run" % urn)
    went = (~urn)()
    out = {"urn": str(urn), "list": getattr(urn.held, "list_route", "")}
    if isinstance(went, Urn):
        out.update(made=str(went), at=went.at, href=Urn(went.kind, went.id).href)
    return out


# any urn: a resource, a section of one, or one with params, as a field or a comment
ANY = ["urn:tkt:**"]
# a urn with a body: a resource, its sections and comments, but not a bare field; a src's id holds colons of its own
BODIED = [
    "urn:tkt:*:*",
    "urn:tkt:src:**",
    "urn:tkt:*:*;**",
    "urn:tkt:*:*#**",
    "urn:tkt:*:*:*:/**",
    "urn:tkt:ticket:*:/**",
]
# a kind's listing, as the wiki index
LISTING = ["urn:tkt:*"]
# a urn whose text has sections to edit: a resource or a section of one, but not a field or a comment
SECTIONED = ["urn:tkt:*:*", "urn:tkt:src:**", "urn:tkt:*:*:*:/**"]
# actions the page does itself, by the ui plugin's action-manager its ui names, rather than as a run
PAGE_ACTIONS = [
    {"name": "clip-urn", "label": "Clip: URN", "icon": "clipboard", "ui": "ui.clip", "urn": ANY, "tags": ["clip"]},
    {
        "name": "clip-body",
        "label": "Clip: Body",
        "icon": "clipboard",
        "ui": "ui.body",
        "urn": BODIED,
        "tags": ["clip", "content"],
    },
    {
        "name": "outline",
        "label": "View Mode: Outline",
        "icon": "skull",
        "ui": "ui.outline",
        "urn": BODIED + LISTING,
        "tags": ["mode"],
    },
    {
        "name": "wysiwyg",
        "label": "View Mode: WYSIWYG",
        "icon": "swipe",
        "ui": "ui.wysiwyg",
        "urn": SECTIONED,
        "tags": ["mode"],
    },
    {
        "name": "tufte",
        "label": "View Mode: Tufte (2 column)",
        "icon": "layout-2",
        "ui": "ui.tufte",
        "urn": BODIED,
        "tags": ["mode"],
    },
    {
        "name": "clone",
        "label": "Clone",
        "icon": "file-stack",
        "ui": "ui.clone",
        "urn": ["urn:tkt:wiki:*"],
        "tags": ["structure"],
    },
    {
        "name": "archive",
        "label": "Archive",
        "icon": "stack-2",
        "ui": "ui.run",
        "urn": ["urn:tkt:(ticket|wiki):*", "urn:tkt:ticket:*:/*"],
        "tags": ["resource"],
    },
    {
        "name": "history",
        "label": "History",
        "icon": "history",
        "ui": "ui.history",
        "urn": ["urn:tkt:(ticket|wiki):*"],
        "tags": ["resource"],
    },
    {
        "name": "delete",
        "label": "Delete",
        "icon": "trash",
        "ui": "ui.run",
        "urn": ["urn:tkt:(ticket|wiki):*", "urn:tkt:(ticket|wiki):*:*:/*", "urn:tkt:ticket:*:/*"],
        "tags": ["resource", "structure", "content"],
    },
]


def m_actions(p):
    """The urn actions a page offers: those tools declare, those hub's config defines, and those the page does
    itself, each with the urn patterns it is for, its menu item, and its steps or the js that does it."""
    from libtkt.hub import runner

    return PAGE_ACTIONS + list(runner.step_actions().values())


def m_section(p):
    """The markdown of the section a urn's at param names, after its heading and before its first subsection; with
    text, that markdown replaced by it first, its heading and subsections kept."""
    from libtkt import markdown

    urn, text = named(p), p.get("text")
    if text is not None:
        urn = (~urn[:"self:rewrite"](text=str(text)))()
    return {"urn": str(urn), "text": markdown.own(urn.section_of("is read")[1], urn.at)}


def m_metadata(p):
    """A resource's metadata, each field its kind has or only those named, and which of them hold nothing and can
    be guessed; values is null for a kind that has none."""
    from libtkt.urn import Urn

    urn, fields = Urn.parse(str(p.get("urn") or "")), [str(f) for f in p.get("fields") or []]
    try:
        urn = named(p)
        values = urn.metadata(fields or None)
        return {"urn": str(urn), "values": values, "empty": urn.empties(values=values)}
    except NotImplementedError:
        return {"urn": str(urn), "values": None, "empty": []}


METHODS = {
    "urns": m_urns,
    "complete": m_complete,
    "resolve": m_resolve,
    "actions": m_actions,
    "run": m_run,
    "section": m_section,
    "metadata": m_metadata,
}
READ = {"urns", "complete", "resolve", "actions", "metadata"}
URN = {
    "type": "object",
    "required": ["urn"],
    "properties": {"urn": {"type": "string", "description": "a urn in any of its forms"}},
}
PARAMS = {
    "actions": {"type": "object", "properties": {}},
    "run": {
        "type": "object",
        "required": ["urn"],
        "properties": {
            "urn": {"type": "string", "description": "an action urn, as urn:tkt:ticket:abc#a;tool=self:move;after=b"}
        },
    },
    "section": {
        "type": "object",
        "required": ["urn"],
        "properties": {
            "urn": {"type": "string", "description": "a section's urn, with its at param"},
            "text": {
                "type": "string",
                "description": "the section's new markdown, its heading and subsections kept; left out, it is only read",
            },
        },
    },
    "metadata": {
        "type": "object",
        "required": ["urn"],
        "properties": {
            "urn": {"type": "string", "description": "a ticket's or wiki page's urn"},
            "fields": {
                "type": "array",
                "items": {"type": "string"},
                "description": "the fields to read; left out, every one its kind has",
            },
        },
    },
    "urns": {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "description": "a kind, to list its ids"},
            "under": {
                "type": "string",
                "description": "an id ending /* lists the urns under it; /* alone, every one of the kind",
            },
            "limit": {"type": "integer", "description": "the most to return"},
            "all": {"type": "boolean", "description": "every kind with a class, not only the browser's"},
        },
    },
    "complete": {
        "type": "object",
        "required": ["urn"],
        "properties": {
            "urn": {"type": "string", "description": "a partial urn, as urn:tkt:tic or urn:tkt:ticket:3f"},
            "limit": {"type": "integer", "description": "the most to return; left out, 20"},
        },
    },
    "resolve": {
        "type": "object",
        "required": ["urn"],
        "properties": {"urn": {"type": "string", "description": "a urn in any of its forms"}},
    },
}


def main(args):
    if not args:
        print(json.dumps(sorted(METHODS)))
        return
    if args[0] == "--describe":
        print(
            json.dumps(
                [
                    {
                        "method": m,
                        "read": m in READ,
                        "bare": False,
                        "doc": " ".join((fn.__doc__ or "").split()),
                        "params": PARAMS[m],
                    }
                    for m, fn in sorted(METHODS.items())
                ]
            )
        )
        return
    fn = METHODS.get(args[0])
    if not fn:
        sys.exit(2)
    try:
        params = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(fn(params if isinstance(params, dict) else {})))
    except Exception as e:
        # one line, the exception's type and message: a traceback can carry paths and config, and goes to no one
        sys.stderr.write("%s: %s\n" % (type(e).__name__, str(e).splitlines()[0] if str(e) else "no detail"))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
