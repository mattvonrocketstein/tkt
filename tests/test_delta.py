"""Targets: libtkt.delta, the delta between two json trees replayed on a third, with no knowledge of markdown; unit."""

import pytest

from libtkt import delta

pytestmark = pytest.mark.unit

src = {
    "name": "shop",
    "aisles": {
        "fruit": {"label": "Fruit", "items": {"apple": {"price": 1}, "pear": {"price": 2}}},
        "dairy": {"label": "Dairy", "items": {}},
    },
}
dest = {
    "name": "shop",
    "aisles": {
        "produce": {"label": "Fruit", "items": {"apple": {"price": 3}}},
        "bakery": {"label": "Bakery", "items": {"pear": {"price": 2}}},
    },
}


def test_diff_of_a_tree_with_itself_is_empty():
    assert delta.diff(src, src) == []


def test_diff_names_renames_adds_moves_sets_and_removes():
    ops = [(o["op"], o["key"], o.get("to") or o.get("name") or o.get("parent")) for o in delta.diff(src, dest)]
    assert ops == [
        ("rename", "fruit", "produce"),
        ("add", "bakery", ""),
        ("move", "pear", "bakery"),
        ("set", "apple", "price"),
        ("remove", "dairy", None),
    ]


def test_reconcile_of_an_untouched_copy_gives_dest():
    assert delta.reconcile(delta.diff(src, dest), src) == (dest, [])


def test_reconcile_keeps_what_the_tree_changed_and_says_so():
    tree = {
        "name": "shop",
        "aisles": {
            "fruit": {"label": "Fruit", "items": {"apple": {"price": 9}, "pear": {"price": 2}}},
            "dairy": {"label": "Cheese", "items": {}},
        },
    }
    made, conflicts = delta.reconcile(delta.diff(src, dest), tree)
    assert made["aisles"]["produce"]["items"]["apple"] == {"price": 9}
    assert made["aisles"]["dairy"]["label"] == "Cheese"
    assert list(made["aisles"]["bakery"]["items"]) == ["pear"]
    assert [(c["op"], c["key"]) for c in conflicts] == [("set", "apple"), ("remove", "dairy")]


def test_reconcile_does_not_touch_its_input():
    tree = {"a": {"x": {"v": 1}}}
    delta.reconcile([{"op": "set", "key": "x", "name": "v", "was": 1, "value": 2}], tree)
    assert tree == {"a": {"x": {"v": 1}}}


def test_a_key_used_twice_is_refused():
    with pytest.raises(ValueError):
        delta.index({"a": {"k": {}}, "b": {"k": {}}})
