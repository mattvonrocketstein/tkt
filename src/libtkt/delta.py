"""The delta between two json trees, and that delta replayed on a third, as from libtkt import delta. A tree is a
dict whose dict-valued entries are its nodes, each found by its key, which is unique in the tree; a node's other
values are its fields. Nothing here knows what the tree stands for."""

import copy

ROOT_KEY = ""


def fields(node: dict) -> dict:
    """A node's fields: its values that are not nodes, so not dicts."""
    return {k: v for k, v in node.items() if not isinstance(v, dict)}


def emptied(node: dict) -> dict:
    """A node as it stands once its children have all gone: its fields, each container of nodes empty."""
    return {k: ({} if isinstance(v, dict) else v) for k, v in node.items()}


def index(tree: dict) -> dict:
    """Each node by its key, as {node, parent, field, at}: the key of the node it is under, ROOT_KEY for the tree,
    the container it is in there, and its place in that; ValueError when a key is used twice."""
    out = {}

    def walk(node, key):
        for field, box in node.items():
            if not isinstance(box, dict):
                continue
            for at, (k, child) in enumerate(box.items()):
                if not isinstance(child, dict):
                    continue
                if k in out:
                    raise ValueError("the key %s is used twice" % k)
                out[k] = {"node": child, "parent": key, "field": field, "at": at}
                walk(child, k)

    walk(tree, ROOT_KEY)
    return out


def twins(a: dict, b: dict) -> bool:
    """Whether two nodes under different keys are one renamed: their fields all equal but at most one, and an equal
    one a string that is not empty."""
    fa, fb = fields(a), fields(b)
    keys = set(fa) | set(fb)
    differ = [k for k in keys if fa.get(k) != fb.get(k)]
    return len(differ) <= 1 and any(isinstance(fa.get(k), str) and fa[k].strip() for k in keys if k not in differ)


def diff(src: dict, dest: dict) -> list:
    """The edits that take src to dest, in the order reconcile replays them: rename, then add and move container by
    container, each sibling placed before the one after it, then set for each field that differs, then remove, the
    deepest first. A node is matched by key; one gone from src and one new in dest that are twins are one renamed."""
    old, new = index(src), index(dest)
    gone = [k for k in old if k not in new]
    renamed = {}
    for k, n in new.items():
        if k in old:
            continue
        twin = next((g for g in gone if twins(old[g]["node"], n["node"])), None)
        if twin:
            gone.remove(twin)
            renamed[k] = twin
    ops = [{"op": "rename", "key": was, "to": k} for k, was in renamed.items()]

    def was_key(k):
        return renamed.get(k, k)

    def kids(idx, parent, field):
        return sorted(
            (k for k, n in idx.items() if n["parent"] == parent and n["field"] == field), key=lambda k: idx[k]["at"]
        )

    def following(keys, k):
        i = keys.index(k)
        return keys[i + 1] if i + 1 < len(keys) else ""

    def place(parent, node):
        for field, box in node.items():
            if not isinstance(box, dict):
                continue
            keys = kids(new, parent, field)
            for k in reversed(keys):
                before = following(keys, k)
                if k not in old and k not in renamed:
                    ops.append(
                        {
                            "op": "add",
                            "key": k,
                            "parent": parent,
                            "field": field,
                            "before": before,
                            "value": emptied(new[k]["node"]),
                        }
                    )
                    continue
                o = old[was_key(k)]
                kept_now = [was_key(x) for x in keys if x in old or x in renamed]
                kept_was = [x for x in kids(old, o["parent"], o["field"]) if x in kept_now]
                home = was_key(parent) if parent in old or parent in renamed else None if parent else ROOT_KEY
                if (o["parent"], o["field"]) != (home, field) or following(kept_now, was_key(k)) != following(
                    kept_was, was_key(k)
                ):
                    ops.append({"op": "move", "key": k, "parent": parent, "field": field, "before": before})
            for k in keys:
                place(k, new[k]["node"])

    place(ROOT_KEY, dest)
    pairs = [(ROOT_KEY, src, dest)] + [
        (k, old[was_key(k)]["node"], n["node"]) for k, n in new.items() if k in old or k in renamed
    ]
    for k, a, b in pairs:
        fa, fb = fields(a), fields(b)
        for name in list(fa) + [x for x in fb if x not in fa]:
            if fa.get(name) != fb.get(name):
                ops.append({"op": "set", "key": k, "name": name, "was": fa.get(name), "value": fb.get(name)})
    for k in sorted(gone, key=lambda g: -list(old).index(g)):
        ops.append({"op": "remove", "key": k, "was": emptied(old[k]["node"])})
    return ops


def reconcile(delta: list, tree: dict) -> tuple:
    """A copy of tree with delta, as diff gives it, replayed on it, and each edit it could not make, with why. Nothing
    of the tree is lost: a field is set only where it still has the value delta was taken from, a node removed only
    when it still is what delta was taken from and has no child left, and a node added under a key the tree already
    has is moved into place instead, its fields kept, each that differs a conflict."""
    tree, conflicts = copy.deepcopy(tree), []

    def conflict(op, why):
        conflicts.append(dict(op, why=why))

    def find(key):
        if key == ROOT_KEY:
            return {"node": tree, "parent": None, "field": None}
        return index(tree).get(key)

    def box(found):
        return find(found["parent"])["node"][found["field"]]

    def put(container, key, value, before):
        items = [(k, v) for k, v in container.items() if k != key]
        at = next((i for i, (k, _) in enumerate(items) if k == before), len(items))
        items.insert(at, (key, value))
        container.clear()
        container.update(items)

    for op in delta:
        kind, key = op.get("op"), op.get("key", "")
        try:
            here = find(key)
        except ValueError as e:
            conflict(op, str(e))
            continue
        if kind == "rename":
            if here is None:
                conflict(op, "no node %s" % key)
            elif find(op["to"]) is not None:
                conflict(op, "there is already a node %s" % op["to"])
            else:
                container = box(here)
                items = list(container.items())
                container.clear()
                container.update((op["to"] if k == key else k, v) for k, v in items)
        elif kind in ("add", "move"):
            parent = find(op.get("parent", ROOT_KEY))
            if parent is None:
                conflict(op, "no node %s to put it under" % op["parent"])
                continue
            if here is None and kind == "move":
                conflict(op, "no node %s" % key)
                continue
            if here is None:
                value = copy.deepcopy(op["value"])
            else:
                value = here["node"]
                if op.get("parent") == key or op.get("parent") in index(value):
                    conflict(op, "a node cannot go inside itself")
                    continue
                if kind == "add":
                    for name, v in fields(op["value"]).items():
                        if value.get(name) != v:
                            conflict(
                                {"op": "set", "key": key, "name": name, "was": None, "value": v},
                                "the tree already has %s, its %s kept" % (key, name),
                            )
                del box(here)[key]
            container = parent["node"].setdefault(op["field"], {})
            put(container, key, value, op.get("before") if op.get("before") in container else "")
        elif kind == "set":
            if here is None:
                conflict(op, "no node %s" % key)
            elif here["node"].get(op["name"]) == op["value"]:
                continue
            elif here["node"].get(op["name"]) != op["was"]:
                conflict(op, "its %s is no longer the one it was" % op["name"])
            elif op["value"] is None:
                here["node"].pop(op["name"], None)
            else:
                here["node"][op["name"]] = op["value"]
        elif kind == "remove":
            if here is None:
                continue
            if any(isinstance(v, dict) and v for v in here["node"].values()):
                conflict(op, "it still has children")
            elif emptied(here["node"]) != op["was"]:
                conflict(op, "it is no longer the one it was")
            else:
                del box(here)[key]
        else:
            conflict(op, "not an edit: %s" % kind)
    return tree, conflicts
