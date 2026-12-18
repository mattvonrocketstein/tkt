"""Sections of markdown, as from libtkt import markdown: each found by its anchor or its heading's slug, and a block
placed in one by a key of its own, so placing it again replaces it."""

import re

from libtkt.urn import slug

ANCHOR = re.compile(r'^<a id="([^"]+)"></a>[ \t]*$')
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
FENCE = re.compile(r"^[ \t]*(```|~~~)")
# the end of a section, as the name of a last child it always has and never shows: x/__eof__, or the text's own
EOF = "__eof__"


def eof_of(name: str):
    """The section whose end name marks: empty for the text's own end, None when name is no end marker."""
    name = str(name or "")
    if name == EOF:
        return ""
    return name[: -len(EOF) - 1] if name.endswith("/" + EOF) and len(name) > len(EOF) + 1 else None


def headings(text: str) -> list:
    """Each heading outside a fence, as (line, level, title, anchor): its line's index, its level, its title, and the
    anchor on the line before it, else empty."""
    lines, out, fenced = text.split("\n"), [], None
    for i, line in enumerate(lines):
        f = FENCE.match(line)
        if f:
            fenced = None if fenced == f.group(1) else fenced or f.group(1)
            continue
        h = not fenced and HEADING.match(line)
        if h:
            a = ANCHOR.match(lines[i - 1]) if i else None
            out.append((i, len(h.group(1)), h.group(2), a.group(1) if a else ""))
    return out


def rendered_id(title: str) -> str:
    """A heading's id as the page's markdown renders it: lowercased, its punctuation dropped, each run of spaces a dash."""
    return re.sub(r"[\s-]+", "-", re.sub(r"[^a-z0-9\s-]", "", str(title).lower())).strip("-")


def section(text: str, at: str):
    """The section at names, by its anchor, else by its heading's slug, as (start, end, own, name): its anchor's or
    heading's line; the line of the next heading at its level or above, else the end; that of the next heading of
    any level, where its own text ends; and its anchor, else its heading's slug. None when there is none. An end
    marker is an empty span where its section, else the text, ends."""
    end_of = eof_of(at)
    if end_of is not None:
        home = section(text, end_of) if end_of else None
        if end_of and home is None:
            return None
        end = home[1] if home else len(text.rstrip("\n").split("\n"))
        return end, end, end, at
    found, want, last = headings(text), slug(at), len(text.split("\n"))
    for n, (i, level, title, anchor) in enumerate(found):
        if not want or want not in (slug(anchor), slug(title), slug(rendered_id(title))):
            continue
        after = [(j - (1 if a else 0), lv) for j, lv, _, a in found[n + 1 :]]
        end = next((j for j, lv in after if lv <= level), last)
        own = after[0][0] if after else last
        return (i - 1 if anchor else i), end, min(own, end), anchor or slug(title)
    return None


def body(text: str, at: str) -> str:
    """The section at names, its heading included; ValueError when there is none."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    return "\n".join(text.split("\n")[span[0] : span[1]]).strip("\n")


def own(text: str, at: str) -> str:
    """The own text of the section at names: after its heading, before its first subsection; ValueError when there is
    none."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    head = span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)
    return "\n".join(lines[head + 1 : span[2]]).strip("\n")


def rewrite(text: str, at: str, value: str) -> str:
    """The text with the own text of the section at names replaced by value, its heading and subsections as they
    were; ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    head = span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)
    tail = [""] + lines[span[2] :] if span[2] < len(lines) else []
    return "\n".join(lines[: head + 1] + [""] + value.strip("\n").split("\n") + tail)


def title(text: str, at: str) -> str:
    """The title of the heading of the section at names; ValueError when there is none."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    return HEADING.match(lines[span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)]).group(2)


def cut(text: str, at: str, left: str = "") -> tuple:
    """The text with all under the heading of the section at names, its subsections included, replaced by left, and
    what was under it; ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    head = span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)
    under = "\n".join(lines[head + 1 : span[1]]).strip("\n")
    kept = ["", left.strip("\n")] if left.strip() else []
    tail = [""] + lines[span[1] :] if span[1] < len(lines) else []
    return "\n".join(lines[: head + 1] + kept + tail), under


def drop(text: str, at: str) -> tuple:
    """The text without the section at names, its heading, anchor and subsections included, and that section as it
    was; ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    before, after = "\n".join(lines[: span[0]]).rstrip("\n"), "\n".join(lines[span[1] :]).strip("\n")
    gone = "\n".join(lines[span[0] : span[1]]).strip("\n")
    return "\n\n".join(p for p in (before, after) if p) + ("\n" if text.endswith("\n") else ""), gone


def retitle(text: str, at: str, title: str) -> tuple:
    """The text with the heading of the section at names given a new title at its own level, its anchor kept, and
    the name the section is then found by; ValueError when there is no such section or the title is blank."""
    title = " ".join(str(title).split())
    if not title:
        raise ValueError("a section's title cannot be blank")
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    head = span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)
    lines[head] = HEADING.match(lines[head]).group(1) + " " + title
    return "\n".join(lines), span[3] if head != span[0] else slug(title)


def reorder(text: str, order: list) -> str:
    """The text with the sections order names, sibling sections that run on from one another, put in that order,
    each with its heading, anchor and subsections; ValueError for a name with no section, one named twice, or
    sections that are not one unbroken run."""
    spans = []
    for name in order:
        span = section(text, name)
        if span is None:
            raise ValueError("no section %s" % name)
        spans.append(span)
    if len({s[0] for s in spans}) != len(spans):
        raise ValueError("a section is named twice")
    ranked = sorted(spans)
    if any(a[1] != b[0] for a, b in zip(ranked, ranked[1:])):
        raise ValueError("those sections are not one unbroken run of siblings")
    lines = text.split("\n")
    blocks = ["\n".join(lines[s[0] : s[1]]).strip("\n") for s in spans]
    before, after = "\n".join(lines[: ranked[0][0]]).rstrip("\n"), "\n".join(lines[ranked[-1][1] :]).strip("\n")
    return "\n\n".join(p for p in [before] + blocks + [after] if p) + ("\n" if text.endswith("\n") else "")


def move(text: str, at: str, parent: str, before: str = "", top: int = 0) -> str:
    """The text with the section at names moved, its subsections with it, under the section parent names, else to
    the top level, ahead of its sibling before names, else last; its headings leveled one below parent's, else to
    top, else to the text's shallowest. ValueError for a name with no section, or a parent inside the section moved."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    if parent and parent in names("\n".join(text.split("\n")[span[0] : span[1]])):
        raise ValueError("a section cannot go inside itself")
    rest, block = drop(text, at)
    return put(rest, block, parent, before, top)[0]


def put(text: str, block: str, parent: str = "", before: str = "", top: int = 0, after: str = "") -> tuple:
    """The text with block put under the section parent names, else at the top level, ahead of its sibling before
    names, else last, as joined gives it; its headings leveled one below parent's, else to top, else to the text's
    shallowest, or with before and no parent, to before's. With after, right after the section it names and its
    subsections instead, at that section's level, whatever parent says. Ahead of an end marker is last in its section,
    else last at the top level. ValueError for a parent, before or after with no section."""
    if eof_of(before) is not None:
        parent, before = eof_of(before), ""
    lines = text.split("\n")

    def level_of(span):
        return len(HEADING.match(lines[span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)]).group(1))

    if after:
        sib = section(text, after)
        if sib is None:
            raise ValueError("no section %s" % after)
        return joined(text, block, level_of(sib), sib[1])
    found = headings(text)
    if parent:
        home = section(text, parent)
        if home is None:
            raise ValueError("no section %s" % parent)
        level, end = level_of(home) + 1, home[1]
    else:
        level = (
            top
            or min((lv for _, lv, _, _ in found), default=0)
            or min((lv for _, lv, _, _ in headings(block)), default=0)
        )
        end = len(text.rstrip("\n").split("\n"))
    if before:
        sib = section(text, before)
        if sib is None:
            raise ValueError("no section %s" % before)
        level, end = level if parent else level_of(sib), sib[0]
    return joined(text, block, level, end)


def names(text: str) -> list:
    """The name each section of the text is found by: its anchor, else its heading's slug."""
    return [a or slug(t) for _, _, t, a in headings(text)]


def opening(block: str) -> str:
    """The name of the section a block opens with, when its first line is a heading or a heading's anchor; else
    empty."""
    found = headings(block.strip("\n"))
    if not found or found[0][0] != (1 if found[0][3] else 0):
        return ""
    return found[0][3] or slug(found[0][2])


def leveled(block: str, level: int) -> str:
    """The block with its headings moved so its shallowest is at level, the rest by as much; ValueError when one
    would go deeper than six."""
    found = headings(block)
    if not found:
        return block
    by = level - min(lv for _, lv, _, _ in found)
    if max(lv for _, lv, _, _ in found) + by > 6:
        raise ValueError("its headings would go deeper than six levels")
    lines = block.split("\n")
    for i, lv, _, _ in found:
        lines[i] = "#" * (lv + by) + lines[i][lv:]
    return "\n".join(lines)


def joined(text: str, block: str, level: int, line: int) -> tuple:
    """The text with block put in before that line, its headings leveled to level when one is given, and the name
    of the section block opens with, else empty; ValueError when block has a section named as one of the text's."""
    made = block.strip("\n")
    made = leveled(made, level) if level else made
    clash = sorted(n for n in set(names(made)) & set(names(text)) if n)
    if clash:
        raise ValueError("there is already a section %s there" % ", ".join(clash))
    lines = text.split("\n")
    before, after = "\n".join(lines[:line]).rstrip("\n"), "\n".join(lines[line:]).strip("\n")
    return "\n\n".join(p for p in (before, made, after) if p) + ("\n" if text.endswith("\n") else ""), opening(made)


def nest(text: str, at: str, block: str) -> tuple:
    """The text with block as the last part of the section at names, its headings leveled below that section's, as
    joined gives it: a block that opens with a heading goes after the section's subsections, any other at the end of
    its own text. ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    head = span[0] + (1 if ANCHOR.match(lines[span[0]]) else 0)
    level = len(HEADING.match(lines[head]).group(1))
    return joined(text, block, level + 1, section(text, at + "/" + EOF)[0] if opening(block) else span[2])


def append(text: str, block: str, replace: bool = False) -> tuple:
    """The text with block at its end, as joined gives it, its headings leveled with the text's shallowest, or below
    a level-one heading that opens the text and is the only one at that level, its title; as they were for a text with no heading.
    With replace, as merged gives it instead."""
    found = headings(text)
    levels = [lv for _, lv, _, _ in found]
    level = 2 if levels.count(1) == 1 and found[0][1] == 1 else min(levels, default=0)
    if replace:
        return merged(text, block, level)
    return joined(text, block, level, section(text, EOF)[0])


def merged(text: str, block: str, level: int) -> tuple:
    """The text with each top section of block, its headings leveled to level when one is given, in place of the
    text's section of that name, and the rest of block at the end as joined puts it; and the name of the first
    section replaced or put in, else empty. ValueError as joined gives it for the rest."""
    made = block.strip("\n")
    made = leveled(made, level) if level else made
    found = headings(made)
    if not found:
        return joined(text, made, 0, section(text, EOF)[0])
    top = min(lv for _, lv, _, _ in found)
    lines = made.split("\n")
    starts = [i - (1 if a else 0) for i, lv, _, a in found if lv == top]
    pieces = ["\n".join(lines[s:e]).strip("\n") for s, e in zip(starts, starts[1:] + [len(lines)])]
    rest, first = ["\n".join(lines[: starts[0]]).strip("\n")], ""
    for piece in pieces:
        name = opening(piece)
        span = section(text, name) if name else None
        if span is None:
            rest.append(piece)
            continue
        old = text.split("\n")
        tail = [""] + old[span[1] :] if span[1] < len(old) else []
        text = "\n".join(old[: span[0]] + piece.split("\n") + tail)
        first = first or name
    left = "\n\n".join(p for p in rest if p.strip())
    if not left:
        return text, first
    text, opened = joined(text, left, 0, section(text, EOF)[0])
    return text, first or opened


ROW = re.compile(r"^[ \t]*\|.*\|[ \t]*$")
RULE = re.compile(r"^[ \t]*\|([ \t]*:?-+:?[ \t]*\|)+[ \t]*$")


def cells(line: str) -> list:
    """A table row's cells, split on bars that are not escaped, each trimmed, with its escaped bars kept as bars."""
    inner = line.strip()[1:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", inner)]


def row(values) -> str:
    return "| %s |" % " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in values)


def tables(text: str) -> list:
    """Each table outside a fence, as (start, end, header, rows): its header's line, the line after its last row, its
    header cells, and its rows' cells."""
    lines, out, fenced, i = text.split("\n"), [], None, 0
    while i < len(lines):
        f = FENCE.match(lines[i])
        if f:
            fenced = None if fenced == f.group(1) else fenced or f.group(1)
        elif not fenced and ROW.match(lines[i]) and i + 1 < len(lines) and RULE.match(lines[i + 1]):
            j = i + 2
            while j < len(lines) and ROW.match(lines[j]):
                j += 1
            out.append((i, j, cells(lines[i]), [cells(r) for r in lines[i + 2 : j]]))
            i = j
            continue
        i += 1
    return out


def table(text: str, at: str):
    """The first table in the own text of the section at names, as (header, rows); None when it has no table, and
    ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    found = [t for t in tables(text) if span[0] <= t[0] < span[2]]
    return (found[0][2], found[0][3]) if found else None


def set_table(text: str, at: str, header: list, rows: list) -> str:
    """The text with the first table in the own text of the section at names replaced by header and rows, or, when it
    has none, with that table added at the end of its own text; ValueError when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    lines = text.split("\n")
    made = [row(header), row(["---"] * len(header))] + [row(r) for r in rows]
    found = [t for t in tables(text) if span[0] <= t[0] < span[2]]
    if found:
        start, end = found[0][0], found[0][1]
        return "\n".join(lines[:start] + made + lines[end:])
    end = span[2]
    while end > span[0] + 1 and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[:end] + [""] + made + lines[end:])


def place(text: str, at: str, block: str, key: str) -> tuple:
    """The text with block after the own text of the section at names, before its subsections, between the anchors
    <name>-<key> and <name>-<key>-end, replacing what they held there before, and that first anchor; ValueError
    when there is no such section."""
    span = section(text, at)
    if span is None:
        raise ValueError("no section %s" % at)
    start, _, end, name = span
    lines, mark = text.split("\n"), "%s-%s" % (name, key)
    held = '<a id="%s"></a>' % mark, '<a id="%s-end"></a>' % mark
    made = [held[0], "", block.strip("\n"), "", held[1]]
    inside = lines[start:end]
    if held[0] in inside and held[1] in inside:
        a, b = inside.index(held[0]), inside.index(held[1])
        inside[a : b + 1] = made
    else:
        while inside and not inside[-1].strip():
            inside.pop()
        inside += [""] + made + [""]
    return "\n".join(lines[:start] + inside + lines[end:]), mark


def text_of(urn) -> str:
    """The markdown a urn names: its kind's section_field, narrowed to the section its at param names."""
    from libtkt.urn import Urn

    u = urn if isinstance(urn, Urn) else Urn.parse(str(urn))
    typed = u.typed
    if not typed.section_field:
        raise ValueError("a %s has no markdown text" % u.noun)
    text = typed.read_field(typed.section_field)
    return body(text, u.at) if u.at else text


def to_json(text: str = None, urn=None, urn_base=None) -> dict:
    """Markdown as json: {body, sections: {name: {title, level, body, sections}}}, body each one's own text and name
    its anchor, else its heading's slug, a repeat suffixed -2, -3. The text is given, else read from urn. With
    urn_base, flat instead and keyed by urn: the base's own text, then each section at urn_base#name, with its
    title, level, body, parent and children."""
    if text is None:
        if urn is None:
            raise ValueError("to_json needs a text or a urn")
        text = text_of(urn)
    lead, flat = outline(text)
    root, nodes, order = dict(lead, sections={}), {}, []
    for s in flat:
        node = {k: v for k, v in s.items() if k not in ("name", "parent") and (v or k == "body")}
        node["sections"] = {}
        nodes[s["name"]] = node
        (nodes[s["parent"]] if s["parent"] else root)["sections"][s["name"]] = node
        order.append((s["name"], node, s["parent"]))
    if urn_base is None:
        return root
    from libtkt.urn import Urn

    base = urn_base if isinstance(urn_base, Urn) else Urn.parse(str(urn_base))
    params = {k: v for k, v in base.params.items() if k != "at"}

    def at(name):
        return str(base.urn(base.view, **dict(params, at=name) if name else params))

    flat = {at(""): {"body": root["body"], "children": [at(k) for k in root["sections"]]}}
    for name, node, parent in order:
        flat[at(name)] = {
            "title": node["title"],
            "level": node["level"],
            "body": node["body"],
            "parent": at(parent),
            "children": [at(k) for k in node["sections"]],
        }
    return flat


def padded(lines: list, usual: list) -> dict:
    """Lines as {body} and, when the empty lines before and after it are not the usual [before, after], pad."""
    lead = next((n for n, line in enumerate(lines) if line), len(lines))
    tail = next((n for n, line in enumerate(reversed(lines)) if line), 0) if lead < len(lines) else 0
    out = {"body": "\n".join(lines[lead : len(lines) - tail])}
    return out if [lead, tail] == usual else dict(out, pad=[lead, tail])


def unpadded(part: dict, usual: list) -> list:
    """The lines padded gave part from."""
    lead, tail = part.get("pad", usual)
    return [""] * lead + (part["body"].split("\n") if part["body"] else []) + [""] * tail


ROOT_PAD, SECTION_PAD = [0, 1], [1, 1]


def outline(text: str) -> tuple:
    """The text before its first heading as {body}, and each section in order as {name, title, level, anchor, body,
    parent}: body its own text, name as to_json names it, parent the name of the section it is under, else empty;
    with pad, heading and anchor_line where the text's spacing, heading or anchor line is not as from_json would
    write it, so that from_json gives the text back."""
    lines, found = text.split("\n"), headings(text)
    starts = [i - (1 if a else 0) for i, _, _, a in found] + [len(lines)]
    out, seen, stack = [], set(), [(0, "")]
    for n, (i, level, title, anchor) in enumerate(found):
        key = name = anchor or slug(title)
        c = 2
        while name in seen:
            name, c = "%s-%d" % (key, c), c + 1
        seen.add(name)
        while stack[-1][0] >= level:
            stack.pop()
        s = {"name": name, "title": title, "level": level, "anchor": anchor, "parent": stack[-1][1]}
        s.update(padded(lines[i + 1 : starts[n + 1]], SECTION_PAD))
        if lines[i] != "#" * level + " " + title:
            s["heading"] = lines[i]
        if anchor and lines[i - 1] != '<a id="%s"></a>' % anchor:
            s["anchor_line"] = lines[i - 1]
        out.append(s)
        stack.append((level, name))
    return padded(lines[: starts[0]], ROOT_PAD), out


def section_lines(node: dict) -> list:
    """A to_json section's own lines: its anchor, heading and own text, as outline read them."""
    anchor = node.get("anchor_line") or ('<a id="%s"></a>' % node["anchor"] if node.get("anchor") else None)
    head = node.get("heading") or "#" * node["level"] + " " + node["title"]
    return ([anchor] if anchor else []) + [head] + unpadded(node, SECTION_PAD)


def from_json(tree: dict) -> str:
    """The markdown a to_json tree was read from: from_json(to_json(text)) == text for any text."""
    lines = unpadded(tree, ROOT_PAD) if "body" in tree else []

    def walk(sections):
        for node in sections.values():
            lines.extend(section_lines(node))
            walk(node.get("sections", {}))

    walk(tree.get("sections", {}))
    return "\n".join(lines)


def diff(src: str, dest: str) -> list:
    """The json delta between two texts' to_json trees, as libtkt.delta.diff gives it."""
    from libtkt import delta

    return delta.diff(to_json(src), to_json(dest))


def reconcile(edits: list, text: str) -> tuple:
    """The text with a delta replayed on its to_json tree, as libtkt.delta.reconcile does it, and written back with
    from_json; and the edits it could not make, each with why."""
    from libtkt import delta

    tree, conflicts = delta.reconcile(edits, to_json(text))
    return from_json(tree), conflicts
