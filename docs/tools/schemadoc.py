"""Render a plugin's tkt.schema.json as compact Markdown reference, over json-schema-for-humans' resolved model.

Usage: python3 schemadoc.py PLUGINS_DIR NAME
Each object gets one labelled property table; a definition reached from several places is rendered once and linked.
"""

import html
import json
import os
import shutil
import sys
import tempfile

from json_schema_for_humans.generation_configuration import GenerationConfiguration
from json_schema_for_humans.schema.intermediate_representation import build_intermediate_representation

SCHEMA = "tkt.schema.json"


def resolved(node):
    seen = set()
    while node is not None and node.refers_to is not None and id(node) not in seen:
        seen.add(id(node))
        node = node.refers_to_merged
    return node


def key(node):
    return (node.file, tuple(node.path_to_element))


def options(node):
    """The node's oneOf or anyOf choices."""
    for kw in (node.kw_one_of, node.kw_any_of):
        if kw and kw.array_items:
            return [resolved(item) for item in kw.array_items]
    return []


_files = {}


def source(node):
    """The node's own json, read from its file, since the model drops some keywords of a choice."""
    if node.file not in _files:
        with open(node.file) as handle:
            _files[node.file] = json.load(handle)
    spec = _files[node.file]
    for part in node.path_to_element:
        spec = spec[int(part)] if isinstance(spec, list) else spec.get(part, {})
    return spec


def variant(item):
    """One line for a choice that narrows its parent: its switcher name, the keys it requires, the values it pins."""
    spec = source(item)
    label = spec.get("x-switcherTitle") or item.title or "Option"
    parts = ["requires %s" % ", ".join("`%s`" % k for k in spec["required"])] if spec.get("required") else []
    for name, spec in spec.get("properties", {}).items():
        if isinstance(spec, dict) and "const" in spec:
            pinned = spec["const"]
            parts.append("`%s` is `%s`" % (name, pinned if isinstance(pinned, str) else json.dumps(pinned)))
    return "**%s**%s" % (label, ": " + "; ".join(parts) if parts else "")


def value(node):
    """A keyword's value as it appears in the schema, since the model keeps scalars json-encoded."""
    raw = node.raw
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError:
            return raw
    if isinstance(raw, list):
        return [value(item) for item in node.array_items]
    return raw


def keyword(node, name):
    kw = node.keywords.get(name)
    return None if kw is None or kw.is_a_property_node else value(kw)


def has_properties(node):
    return any(not p.is_additional_properties or p.is_additional_properties_schema for p in node.iterate_properties)


def is_section(node):
    return node is not None and has_properties(node)


def cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def short(value):
    text = json.dumps(value)
    return "`%s`" % text if len(text) <= 40 else "`%s…`" % text[:37]


class Doc:
    def __init__(self):
        self.ids = {}
        self.queue = []
        self.out = []

    def anchor(self, node, hint):
        k = key(node)
        if k not in self.ids:
            base = "schema-" + ("".join(c if c.isalnum() else "-" for c in hint.lower()).strip("-") or "root")
            slug, n = base, 2
            while slug in self.ids.values():
                slug, n = "%s-%d" % (base, n), n + 1
            self.ids[k] = slug
            self.queue.append((node, hint))
        return self.ids[k]

    def link(self, node, hint):
        target = resolved(node)
        if is_section(target):
            return "[%s](#%s)" % (target.title or hint, self.anchor(target, target.title or hint))
        items = target.array_items_def if target is not None else None
        if items is not None and is_section(resolved(items)):
            return "array of " + self.link(items, hint)
        return ""

    def type_of(self, node, hint):
        return " or ".join(dict.fromkeys(self.types(node, hint)))

    def types(self, node, hint):
        link = self.link(node, hint)
        if link:
            return [link]
        target = resolved(node)
        enum = keyword(target, "enum")
        if enum:
            return [" \\| ".join("`%s`" % json.dumps(v) for v in enum)]
        if not target.kw_type and options(target):
            return [t for c in options(target) for t in self.types(c, hint)]
        items = target.array_items_def
        if target.type_name == "array" and items is not None:
            return ["array of " + self.type_of(items, hint)]
        return ["`%s`" % target.type_name]

    def section(self, node, hint):
        self.out += [
            '<p class="schema-def"><a id="%s"></a>%s</p>' % (self.ids[key(node)], html.escape(node.title or hint)),
            "",
        ]
        if node.description:
            self.out += [node.description.strip(), ""]
        choices = options(node)
        if choices:
            self.out += ["One of:", ""] + ["- " + variant(c) for c in choices] + [""]
        rows = []
        required = set(node.required_properties or [])
        for prop in node.iterate_properties:
            if prop.is_additional_properties:
                if not prop.is_additional_properties_schema:
                    continue
                name = "*any name*"
            else:
                name = "`%s`%s" % (prop.property_name, "" if prop.property_name not in required else " *(required)*")
            target = resolved(prop)
            default = keyword(prop, "default")
            if default is None:
                default = keyword(target, "default")
            rows.append(
                "| %s | %s | %s | %s |"
                % (
                    name,
                    self.type_of(prop, prop.property_name or hint),
                    "" if default is None else short(default),
                    cell(target.description or target.title or ""),
                )
            )
        if rows:
            self.out += ["| Property | Type | Default | Description |", "| --- | --- | --- | --- |"] + rows + [""]

    def render(self, root, title):
        self.anchor(root, title)
        while self.queue:
            self.section(*self.queue.pop(0))
        body = "\n".join(self.out).rstrip("\n")
        return '<div class="schema-ref" markdown="1">\n\n%s\n\n</div>\n' % body


def schema_doc(plugins, name):
    """Markdown for a plugin's schema, or empty when it has none; schemas are staged by plugin name so sibling refs resolve."""
    if not os.path.exists(os.path.join(plugins, name, SCHEMA)):
        return ""
    with tempfile.TemporaryDirectory() as stage:
        for plugin in os.listdir(plugins):
            src = os.path.join(plugins, plugin, SCHEMA)
            if os.path.exists(src):
                os.makedirs(os.path.join(stage, plugin))
                shutil.copy(src, os.path.join(stage, plugin, SCHEMA))
        root = build_intermediate_representation(os.path.join(stage, name, SCHEMA), GenerationConfiguration())
        return Doc().render(resolved(root), name)


if __name__ == "__main__":
    sys.stdout.write(schema_doc(sys.argv[1], sys.argv[2]))
