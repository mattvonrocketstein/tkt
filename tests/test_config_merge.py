"""The config merge, pinned on its own: layers, a .env, a live port and the environment go in, and one json config
comes out. The script's one jq program does all of it, and each case hands that program its files the way the script
does, by sourcing the script and calling the function that holds the program. No tracker or plugin folder is needed."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.skipif(shutil.which("jq") is None, reason="the config needs jq")]

SCRIPT = Path(__file__).resolve().parent.parent / "tkt"
BASH = shutil.which(os.environ.get("TKT_BASH", "bash"))
# where the files of the test now running are written
UNDER = {"tmp": None}


@pytest.fixture(autouse=True)
def _files(tmp_path):
    UNDER["tmp"] = tmp_path


def run_program(layers, dotenv=None, pid=None, env=None):
    """The program over files, farthest layer first: a layer is a document, or a pair of a label and a document, and
    a document given as text goes in untouched. A plugin's layer is labelled with its name, and a concern's with the
    plugin, a slash and the concern. The .env and the pid file are given as text, and only the given variables are in
    the environment."""
    folder = Path(tempfile.mkdtemp(dir=UNDER["tmp"]))
    args, labels = [], []
    for i, layer in enumerate(layers):
        label, doc = layer if isinstance(layer, tuple) else ("", layer)
        (folder / f"layer{i}.json").write_text(doc if isinstance(doc, str) else json.dumps(doc))
        args += ["--rawfile", f"f{i}", str(folder / f"layer{i}.json")]
        labels.append(label)
    for name, text in (("dotenv", dotenv), ("pid", pid)):
        if text is not None:
            (folder / name).write_text(text)
            args += ["--rawfile", name, str(folder / name)]
    return subprocess.run(
        [BASH, "-c", 'source "$0"; config_jq "$@"', str(SCRIPT), *args, "--args", *labels],
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], **(env or {})},
    )


def run(layers, dotenv=None, live="", env=None):
    """The program over these layers, with the .env given as its variables and the live port as itself."""
    dotenv_text = None if dotenv is None else "".join(f"{k}={v}\n" for k, v in dotenv.items())
    return run_program(layers, dotenv_text, f"4242 {live}\n" if live else None, env)


def result(r):
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def tree(root, files):
    """Files under a folder, each a path and its text, or a value written as json; the folder comes back."""
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content if isinstance(content, str) else json.dumps(content))
    return root


def sourced(call, own, homes=(), **env):
    """One of the script's functions run over folders alone: own is the tracker's folder, whose plugins folder is
    searched first and whose tkt.json is the tracker's config, and homes are the search path after it."""
    script = 'source "$0"; set -eo pipefail; TKT_DIR=$1; CONFIG_FILE=$1/tkt.json; ' + call
    return subprocess.run(
        [BASH, "-c", script, str(SCRIPT), str(own)],
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], "TKT_PLUGINS": ":".join(str(h) for h in homes), **env},
    )


def merge(*layers):
    return result(run(layers))


def ports(config, dotenv=None, live="", **env):
    return run([config], dotenv, live, env)


def settled(config, dotenv=None, live="", **env):
    return result(ports(config, dotenv, live, **env))


class TestLayers:
    """How the layers are read: which files count, where each lands, and which is nearer."""

    def test_no_layers_at_all_is_an_empty_config(self):
        assert merge() == {}

    def test_one_layer_comes_through_as_it_is(self):
        doc = {"a": 1, "b": {"c": [1, 2]}, "d": None}
        assert merge(doc) == doc

    def test_a_plugins_layer_lands_under_its_name_in_plugins(self):
        assert merge(("greet", {"a": 1})) == {"plugins": {"greet": {"a": 1}}}

    def test_a_later_layer_is_nearer_and_wins(self):
        assert merge({"a": 1}, {"a": 2}, {"a": 3}) == {"a": 3}

    def test_the_tracker_changes_a_plugins_config_under_plugins(self):
        got = merge(("greet", {"a": 1, "b": 1}), {"plugins": {"greet": {"a": 2}}})
        assert got == {"plugins": {"greet": {"a": 2, "b": 1}}}

    def test_nearness_is_the_order_the_layers_are_given_in_whatever_the_label(self):
        got = merge({"plugins": {"greet": {"a": 2}}}, ("greet", {"a": 1}))
        assert got == {"plugins": {"greet": {"a": 1}}}

    def test_two_layers_of_one_plugin_merge_into_one(self):
        got = merge(("greet", {"a": 1, "b": 1}), ("greet", {"b": 2, "c": 3}))
        assert got == {"plugins": {"greet": {"a": 1, "b": 2, "c": 3}}}

    def test_a_document_over_several_lines_is_one_layer(self):
        doc = {"a": {"b": [1, 2]}, "c": "d"}
        assert merge(json.dumps(doc, indent=2) + "\n") == doc
        assert merge(("greet", json.dumps(doc, indent=2) + "\n")) == {"plugins": {"greet": doc}}

    @pytest.mark.parametrize(
        "doc", ["{ nope", '// a comment\n{"a": 9}', "", "[1, 2]", '"text"', "7", "null", "true"], ids=repr
    )
    def test_a_layer_that_is_not_a_json_object_is_skipped(self, doc):
        assert merge({"a": 1}, doc, {"b": 2}) == {"a": 1, "b": 2}
        assert merge(("greet", doc)) == {}


class TestObjects:
    """Objects merge key by key at every depth; anything else is one value, and the nearer one wins."""

    def test_the_keys_of_both_are_kept_and_the_nearer_wins_a_shared_one(self):
        assert merge({"a": 1, "b": 1}, {"b": 2, "c": 2}) == {"a": 1, "b": 2, "c": 2}

    def test_objects_merge_at_every_depth(self):
        far = {"a": {"b": {"c": {"x": 1, "y": 1}, "keep": 1}}}
        near = {"a": {"b": {"c": {"y": 2, "z": 2}}}}
        assert merge(far, near) == {"a": {"b": {"c": {"x": 1, "y": 2, "z": 2}, "keep": 1}}}

    def test_inherited_keys_keep_their_place_and_new_ones_follow(self):
        got = merge({"b": 1, "a": 1}, {"z": 2, "a": 2, "c": 2})
        assert list(got) == ["b", "a", "z", "c"]

    def test_a_null_sets_the_key_to_null_and_does_not_remove_it(self):
        assert merge({"a": {"x": 1}, "b": 1}, {"a": None}) == {"a": None, "b": 1}
        assert merge({"a": None}, {"a": {"x": 1}}) == {"a": {"x": 1}}

    @pytest.mark.parametrize(
        "far, near",
        [
            ({"x": 1}, "text"),
            ("text", {"x": 1}),
            ({"x": 1}, [1]),
            ([{"name": "a"}], {"x": 1}),
            ([1], "text"),
            (1, False),
            ("text", 0),
        ],
        ids=repr,
    )
    def test_values_of_two_kinds_do_not_merge_and_the_nearer_wins(self, far, near):
        assert merge({"k": far}, {"k": near}) == {"k": near}


class TestLists:
    """A list of records merges by each record's name, or its label when it has no name; any other list is one value."""

    def test_a_list_of_plain_values_is_one_value(self):
        assert merge({"l": ["a", "b", "c"]}, {"l": ["z"]}) == {"l": ["z"]}

    def test_a_list_that_mixes_records_and_plain_values_is_one_value(self):
        assert merge({"l": [{"name": "a"}]}, {"l": [{"name": "b"}, 1]}) == {"l": [{"name": "b"}, 1]}
        assert merge({"l": [{"name": "a"}, 1]}, {"l": [{"name": "b"}]}) == {"l": [{"name": "b"}]}

    def test_an_empty_list_inherits_a_list_of_records(self):
        assert merge({"l": [{"name": "a"}]}, {"l": []}) == {"l": [{"name": "a"}]}

    def test_an_empty_list_replaces_a_list_of_plain_values(self):
        assert merge({"l": [1, 2]}, {"l": []}) == {"l": []}

    def test_records_over_an_empty_list_are_the_records(self):
        assert merge({"l": []}, {"l": [{"name": "a"}]}) == {"l": [{"name": "a"}]}
        assert merge({"l": []}, {"l": []}) == {"l": []}

    def test_a_record_with_an_inherited_name_replaces_it_whole_and_in_place(self):
        far = {"l": [{"name": "a", "x": 1, "deep": {"k": 1}}, {"name": "b"}]}
        near = {"l": [{"name": "a", "y": 2}]}
        assert merge(far, near) == {"l": [{"name": "a", "y": 2}, {"name": "b"}]}

    def test_new_records_follow_the_inherited_ones_in_their_own_order(self):
        far = {"l": [{"name": "a"}, {"name": "b"}]}
        near = {"l": [{"name": "z"}, {"name": "b", "x": 1}, {"name": "c"}]}
        assert merge(far, near) == {"l": [{"name": "a"}, {"name": "b", "x": 1}, {"name": "z"}, {"name": "c"}]}

    def test_a_label_names_a_record_that_has_no_name(self):
        far = {"l": [{"label": "a", "x": 1}]}
        assert merge(far, {"l": [{"label": "a", "x": 2}]}) == {"l": [{"label": "a", "x": 2}]}
        assert merge(far, {"l": [{"name": "a", "x": 3}]}) == {"l": [{"name": "a", "x": 3}]}

    def test_a_name_counts_before_a_label(self):
        far = {"l": [{"name": "a", "label": "shown"}]}
        assert merge(far, {"l": [{"name": "shown"}]}) == {"l": [{"name": "a", "label": "shown"}, {"name": "shown"}]}
        assert merge(far, {"l": [{"name": "a", "label": "other"}]}) == {"l": [{"name": "a", "label": "other"}]}

    def test_a_false_or_null_name_falls_back_to_the_label(self):
        far = {"l": [{"name": False, "label": "a"}, {"name": None, "label": "b"}]}
        near = {"l": [{"name": "a", "x": 1}, {"name": "b", "x": 2}]}
        assert merge(far, near) == near

    def test_a_record_with_no_name_or_label_matches_nothing_and_is_always_added(self):
        far = {"l": [{"x": 1}]}
        assert merge(far, {"l": [{"x": 1}, {"x": 2}]}) == {"l": [{"x": 1}, {"x": 1}, {"x": 2}]}

    def test_names_of_two_kinds_are_different_names(self):
        got = merge({"l": [{"name": 1}]}, {"l": [{"name": "1", "x": 1}]})
        assert got == {"l": [{"name": 1}, {"name": "1", "x": 1}]}

    def test_a_name_inherited_twice_is_replaced_twice_by_the_first_nearer_record(self):
        far = {"l": [{"name": "a", "x": 1}, {"name": "b"}, {"name": "a", "x": 2}]}
        near = {"l": [{"name": "a", "y": 1}, {"name": "a", "y": 2}]}
        assert merge(far, near) == {"l": [{"name": "a", "y": 1}, {"name": "b"}, {"name": "a", "y": 1}]}

    def test_a_new_name_given_twice_is_added_twice(self):
        near = {"l": [{"name": "z", "y": 1}, {"name": "z", "y": 2}]}
        assert merge({"l": [{"name": "a"}]}, near) == {"l": [{"name": "a"}, *near["l"]]}

    def test_lists_inside_objects_merge_by_the_same_rule(self):
        far = {"plugins": {"p": {"actions": [{"name": "a", "x": 1}, {"name": "b"}], "argv": ["far"]}}}
        near = {"plugins": {"p": {"actions": [{"name": "a", "x": 2}], "argv": ["near"]}}}
        want = {"plugins": {"p": {"actions": [{"name": "a", "x": 2}, {"name": "b"}], "argv": ["near"]}}}
        assert merge(far, near) == want

    def test_a_list_inside_a_record_is_replaced_with_its_record(self):
        far = {"l": [{"name": "a", "steps": [{"name": "one"}, {"name": "two"}]}]}
        near = {"l": [{"name": "a", "steps": [{"name": "three"}]}]}
        assert merge(far, near) == near

    def test_three_layers_merge_farthest_first(self):
        far = {"l": [{"name": "a", "x": 1}, {"name": "b", "x": 1}]}
        mid = {"l": [{"name": "b", "x": 2}, {"name": "c", "x": 2}]}
        near = {"l": [{"name": "c", "x": 3}, {"name": "d", "x": 3}]}
        want = [{"name": "a", "x": 1}, {"name": "b", "x": 2}, {"name": "c", "x": 3}, {"name": "d", "x": 3}]
        assert merge(far, mid, near) == {"l": want}


class TestEnabled:
    """A record with enabled false is left out of the merged config, after every layer has had its say."""

    def test_enabled_false_removes_an_inherited_record(self):
        far = {"l": [{"name": "a", "x": 1}, {"name": "b"}]}
        assert merge(far, {"l": [{"name": "a", "enabled": False}]}) == {"l": [{"name": "b"}]}

    def test_a_record_that_arrives_with_enabled_false_is_left_out(self):
        got = merge({"l": [{"name": "a"}]}, {"l": [{"name": "z", "enabled": False}, {"enabled": False}]})
        assert got == {"l": [{"name": "a"}]}

    def test_a_nearer_layer_brings_a_removed_record_back_by_naming_it(self):
        far = {"l": [{"name": "a", "x": 1}]}
        off = {"l": [{"name": "a", "enabled": False}]}
        assert merge(far, off, {"l": [{"name": "a", "x": 3}]}) == {"l": [{"name": "a", "x": 3}]}
        assert merge(far, off, {"other": 1}) == {"l": [], "other": 1}

    def test_a_list_emptied_of_its_records_stays_as_an_empty_list(self):
        assert merge({"l": [{"name": "a", "enabled": False}]}) == {"l": []}

    @pytest.mark.parametrize("value", ["false", None, 0, "", True], ids=repr)
    def test_only_false_itself_removes_a_record(self, value):
        doc = {"l": [{"name": "a", "enabled": value}]}
        assert merge(doc) == doc

    def test_an_object_outside_a_list_keeps_its_enabled_false(self):
        doc = {"plugins": {"p": {"enabled": False, "x": 1}}, "enabled": False}
        assert merge(doc) == doc

    def test_records_are_removed_at_any_depth(self):
        doc = {
            "plugins": {"p": {"enabled": False, "l": [{"name": "a", "enabled": False}, {"name": "b"}]}},
            "rows": [[{"enabled": False}, {"name": "c"}], [{"name": "d", "inner": [{"enabled": False}, {"k": 1}]}]],
        }
        want = {
            "plugins": {"p": {"enabled": False, "l": [{"name": "b"}]}},
            "rows": [[{"name": "c"}], [{"name": "d", "inner": [{"k": 1}]}]],
        }
        assert merge(doc) == want


class TestServices:
    """Every plugin's services are gathered into the services at the top, with the tracker's own over them."""

    def test_a_plugins_services_are_gathered_and_it_keeps_its_own_copy(self):
        got = merge(("a", {"services": {"s": {"port": 1}}}))
        assert got == {
            "plugins": {"a": {"services": {"s": {"port": 1}}}},
            "services": {"s": {"port": 1}, "tkt": {"port": 3333}},
        }

    def test_two_plugins_services_merge_and_the_later_plugin_wins_a_shared_key(self):
        got = merge(
            ("a", {"services": {"s": {"port": 1, "x": 1}, "t": {}}}),
            ("b", {"services": {"s": {"port": 2}, "u": {}}}),
        )
        assert got["services"] == {"s": {"port": 2, "x": 1}, "t": {}, "u": {}, "tkt": {"port": 3333}}
        assert list(got["services"]) == ["s", "t", "u", "tkt"]

    def test_the_services_at_the_top_go_over_the_plugins(self):
        got = merge(("a", {"services": {"s": {"port": 1, "x": 1}}}), {"services": {"s": {"port": 9}, "own": {}}})
        assert got["services"] == {"s": {"port": 9, "x": 1}, "own": {}, "tkt": {"port": 3333}}

    def test_the_services_at_the_top_win_wherever_their_layer_comes(self):
        got = merge({"services": {"s": {"port": 9}}}, ("a", {"services": {"s": {"port": 1}}}))
        assert got["services"] == {"s": {"port": 9}, "tkt": {"port": 3333}}

    def test_a_change_to_a_plugins_services_under_plugins_is_gathered_too(self):
        got = merge(("a", {"services": {"s": {"port": 1}}}), {"plugins": {"a": {"services": {"s": {"port": 5}}}}})
        assert got["services"] == {"s": {"port": 5}, "tkt": {"port": 3333}}

    def test_a_disabled_plugins_services_are_gathered_all_the_same(self):
        got = merge(("a", {"enabled": False, "services": {"s": {"port": 1}}}))
        assert got["services"] == {"s": {"port": 1}, "tkt": {"port": 3333}}

    def test_no_services_anywhere_adds_no_services_key(self):
        assert merge(("a", {"x": 1}), {"y": 1}) == {"plugins": {"a": {"x": 1}}, "y": 1}
        assert merge(("a", {"services": {}})) == {"plugins": {"a": {"services": {}}}}
        assert merge({"services": {}}) == {"services": {"tkt": {"port": 3333}}}

    @pytest.mark.parametrize("services", [[{"name": "s"}], "text", 7, None], ids=repr)
    def test_a_plugins_services_that_are_not_an_object_are_passed_over(self, services):
        doc = {"plugins": {"a": {"services": services}, "b": 1}}
        assert merge(doc) == doc


class TestHarness:
    """The harness plugin is given the agents, classifiers and tools of every other enabled plugin, with its own over
    them."""

    @pytest.mark.parametrize("key", ["agents", "classifiers", "tools"])
    def test_another_plugins_entries_are_given_to_the_harness(self, key):
        got = merge(("harness", {}), ("a", {key: {"x": {"m": 1}}}))
        assert got["plugins"]["harness"] == {key: {"x": {"m": 1}}}
        assert got["plugins"]["a"] == {key: {"x": {"m": 1}}}

    def test_agents_and_classifiers_are_gathered_apart(self):
        got = merge(("harness", {}), ("a", {"agents": {"x": {}}}), ("b", {"classifiers": {"y": {}}}))
        assert got["plugins"]["harness"] == {"agents": {"x": {}}, "classifiers": {"y": {}}}

    def test_the_harness_plugins_own_go_over_what_it_is_given(self):
        got = merge(
            ("a", {"agents": {"x": {"m": 1, "k": 1}, "y": {}}}), ("harness", {"agents": {"x": {"m": 2}, "h": {}}})
        )
        assert got["plugins"]["harness"]["agents"] == {"x": {"m": 2, "k": 1}, "y": {}, "h": {}}
        got = merge(("harness", {"agents": {"x": {"m": 2}}}), ("a", {"agents": {"x": {"m": 1}}}))
        assert got["plugins"]["harness"]["agents"] == {"x": {"m": 2}}

    def test_among_the_givers_the_later_plugin_wins_a_shared_key(self):
        got = merge(("harness", {}), ("a", {"agents": {"x": {"m": 1, "k": 1}}}), ("b", {"agents": {"x": {"m": 2}}}))
        assert got["plugins"]["harness"]["agents"] == {"x": {"m": 2, "k": 1}}

    def test_the_tracker_changes_a_given_agent_under_the_plugin_that_gives_it(self):
        got = merge(
            ("harness", {}), ("a", {"agents": {"x": {"m": 1}}}), {"plugins": {"a": {"agents": {"x": {"m": 5}}}}}
        )
        assert got["plugins"]["harness"]["agents"] == {"x": {"m": 5}}

    def test_a_disabled_plugin_gives_nothing(self):
        got = merge(("harness", {}), ("a", {"enabled": False, "agents": {"x": {}}}))
        assert got["plugins"]["harness"] == {}

    @pytest.mark.parametrize("agents", [[{"name": "x"}], "text", 7, None], ids=repr)
    def test_entries_that_are_not_an_object_give_nothing(self, agents):
        doc = {"plugins": {"harness": {}, "a": {"agents": agents}, "b": 1}}
        assert merge(doc) == doc

    def test_without_a_harness_plugin_nothing_is_gathered(self):
        doc = {"plugins": {"a": {"agents": {"x": {}}}}}
        assert merge(doc) == doc
        assert merge({"agents": {"x": {}}}) == {"agents": {"x": {}}}

    def test_a_harness_given_nothing_gains_no_keys(self):
        assert merge(("harness", {"k": 1}), ("a", {"k": 1})) == {"plugins": {"harness": {"k": 1}, "a": {"k": 1}}}

    def test_a_disabled_harness_is_given_them_all_the_same(self):
        got = merge(("harness", {"enabled": False}), ("a", {"agents": {"x": {}}}))
        assert got["plugins"]["harness"] == {"enabled": False, "agents": {"x": {}}}

    def test_a_null_harness_becomes_an_object_holding_what_it_is_given(self):
        got = merge({"plugins": {"harness": None, "a": {"agents": {"x": {}}}}})
        assert got["plugins"]["harness"] == {"agents": {"x": {}}}

    def test_agents_at_the_top_of_the_config_are_given_to_no_one(self):
        got = merge(("harness", {}), {"agents": {"top": {}}})
        assert got == {"plugins": {"harness": {}}, "agents": {"top": {}}}


class TestShapesThatFail:
    """Shapes the config cannot be read from: jq stops with an error and prints no config at all."""

    @pytest.mark.parametrize(
        "doc",
        [
            {"plugins": "text"},
            {"plugins": 7},
            {"plugins": []},
            {"plugins": {"harness": True}},
            {"plugins": {"harness": "x"}},
        ],
        ids=repr,
    )
    def test_the_merge_fails_whole(self, doc):
        r = run([{"a": 1}, doc])
        assert r.returncode != 0 and r.stdout == "" and "jq: error" in r.stderr

    @pytest.mark.parametrize(
        "doc", [{"plugins": None}, {"plugins": {}}, {"plugins": {"a": 1, "b": "text", "c": []}}], ids=repr
    )
    def test_these_are_read_as_no_plugins(self, doc):
        assert merge(doc) == doc

    @pytest.mark.parametrize("services", ["text", [1], 7], ids=repr)
    def test_services_at_the_top_that_are_not_an_object_fail_the_whole_config(self, services):
        for layers in ([{"services": services}], [("a", {"services": {"s": {}}}), {"services": services}]):
            r = run(layers)
            assert r.returncode != 0 and r.stdout == "" and "jq: error" in r.stderr


class TestPorts:
    """Each service's port is settled after the merge: its variable, then the .env, then the config."""

    BOTH = {"services": {"tkt": {"port": 9000}, "a": {"port": "{port}+1"}}}

    def port(self, config, name, dotenv=None, live="", **env):
        return settled(config, dotenv, live, **env)["services"][name].get("port")

    def test_a_config_without_services_passes_through(self):
        assert settled({"a": 1}) == {"a": 1}
        assert settled({"services": {}}) == {"services": {"tkt": {"port": 3333}}}

    def test_everything_but_the_ports_passes_through(self):
        doc = {"plugins": {"a": {"services": {"s": {"port": "{port}+1"}}}}, "services": {"s": {"port": 1, "x": [1]}}}
        assert settled(doc) == {**doc, "services": {**doc["services"], "tkt": {"port": 3333}}}

    def test_a_number_stays_and_a_string_of_digits_becomes_a_number(self):
        got = settled({"services": {"a": {"port": 8123}, "b": {"port": "8124"}}})
        assert got == {"services": {"a": {"port": 8123}, "b": {"port": 8124}, "tkt": {"port": 3333}}}

    def test_the_hub_has_no_port_of_its_own(self):
        assert settled({"services": {"hub": {"port": 7000}}}) == {"services": {"hub": {}, "tkt": {"port": 3333}}}

    def test_an_offset_counts_up_from_tkts_own_port(self):
        assert settled(self.BOTH) == {"services": {"tkt": {"port": 9000}, "a": {"port": 9001}}}

    def test_without_a_port_for_tkt_an_offset_counts_from_3333(self):
        assert self.port({"services": {"a": {"port": "{port}+2"}}}, "a") == 3335

    @pytest.mark.parametrize(
        "dotenv, live, env, want",
        [
            ({}, "", {}, 9001),
            ({"TKT_PORT": "7000"}, "", {}, 7001),
            ({"TKT_PORT": "7000"}, "6000", {}, 6001),
            ({"TKT_PORT": "7000"}, "6000", {"TKT_PORT": "5000"}, 5001),
            ({"TKT_SERVICES_TKT_PORT": "4000"}, "", {}, 4001),
            ({"TKT_SERVICES_TKT_PORT": "4000"}, "", {"TKT_SERVICES_TKT_PORT": "3000"}, 3001),
            ({"TKT_PORT": "7000", "TKT_SERVICES_TKT_PORT": "4000"}, "", {}, 7001),
        ],
    )
    def test_the_base_is_the_variable_then_the_live_port_then_the_dotenv_then_tkts_own(self, dotenv, live, env, want):
        assert self.port(self.BOTH, "a", dotenv, live, **env) == want

    def test_tkts_own_port_is_the_base(self):
        assert self.port(self.BOTH, "tkt", {"TKT_PORT": "7000"}, "6000", TKT_PORT="5000") == 5000

    @pytest.mark.parametrize("value", ["junk", ""], ids=repr)
    def test_a_base_variable_that_is_not_a_number_counts_as_3333(self, value):
        assert self.port(self.BOTH, "a", {"TKT_PORT": "7000"}, "6000", TKT_PORT=value) == 3334

    def test_an_offset_for_tkts_own_port_counts_from_3333(self):
        got = settled({"services": {"tkt": {"port": "{port}+1"}, "a": {"port": "{port}+1"}}})
        assert got == {"services": {"tkt": {"port": 3333}, "a": {"port": 3334}}}

    def test_tkts_own_port_as_a_string_of_digits_is_a_base(self):
        assert self.port({"services": {"tkt": {"port": "9001"}, "a": {"port": "{port}+1"}}}, "a") == 9002

    def test_a_services_variable_goes_over_the_dotenv_which_goes_over_the_config(self):
        doc = {"services": {"a": {"port": 5}}}
        assert self.port(doc, "a") == 5
        assert self.port(doc, "a", {"TKT_SERVICES_A_PORT": "11"}) == 11
        assert self.port(doc, "a", {"TKT_SERVICES_A_PORT": "11"}, TKT_SERVICES_A_PORT="12") == 12

    def test_the_variable_is_the_services_name_in_capitals_with_dots_and_dashes_as_underscores(self):
        assert self.port({"services": {"my-svc.x": {"port": 1}}}, "my-svc.x", TKT_SERVICES_MY_SVC_X_PORT="22") == 22

    def test_a_variable_gives_a_port_to_a_service_that_has_none_and_may_be_an_offset(self):
        doc = {"services": {"d": {}}}
        assert self.port(doc, "d", TKT_SERVICES_D_PORT="8200") == 8200
        assert self.port(doc, "d", {"TKT_SERVICES_D_PORT": "{port}+3"}) == 3336

    @pytest.mark.parametrize("value", ["x", "{port}+a", "{port}", " 80", "80.5", True], ids=repr)
    def test_any_other_port_is_left_as_it_is(self, value):
        assert self.port({"services": {"a": {"port": value}}}, "a") == value

    def test_a_null_port_is_dropped_and_a_service_without_one_gains_none(self):
        got = settled({"services": {"a": {"port": None, "x": 1}, "b": {}}})
        assert got == {"services": {"a": {"x": 1}, "b": {}, "tkt": {"port": 3333}}}

    def test_a_service_that_is_not_an_object_is_left_as_it_is(self):
        doc = {"services": {"a": 7, "b": "text", "c": None, "d": [1]}}
        assert settled(doc, TKT_SERVICES_A_PORT="1") == {"services": {**doc["services"], "tkt": {"port": 3333}}}


class TestConcerns:
    """A concern's file is a layer of its plugin's config, read as the concern's own folder would have it."""

    def test_a_concern_lands_under_its_plugin_without_its_label(self):
        got = result(run_program([("p/side", {"label": "Side", "a": 1})]))
        assert got == {"plugins": {"p": {"a": 1}}}

    def test_the_plugin_folder_in_any_string_becomes_the_concerns(self):
        doc = {
            "a": "{plugin_dir}/bin and {plugin_dir}",
            "l": [{"name": "n", "command": ["{plugin_dir}/run", "plain"]}],
            "{plugin_dir}": 1,
        }
        want = {
            "a": "{plugin_dir}/side/bin and {plugin_dir}/side",
            "l": [{"name": "n", "command": ["{plugin_dir}/side/run", "plain"]}],
            "{plugin_dir}": 1,
        }
        assert result(run_program([("p/side", doc)])) == {"plugins": {"p": want}}

    def test_a_plugins_own_layer_keeps_its_label_and_its_plugin_folder(self):
        doc = {"label": "P", "a": "{plugin_dir}/bin"}
        assert result(run_program([("p", doc)])) == {"plugins": {"p": doc}}

    def test_a_concern_merges_with_its_plugins_layer_as_any_layer_does(self):
        got = result(
            run_program(
                [
                    ("p", {"label": "P", "actions": [{"name": "a", "x": 1}], "k": 1}),
                    ("p/side", {"label": "Side", "actions": [{"name": "a", "x": 2}, {"name": "b"}]}),
                    {"plugins": {"p": {"actions": [{"name": "b", "enabled": False}]}}},
                ]
            )
        )
        assert got == {"plugins": {"p": {"label": "P", "actions": [{"name": "a", "x": 2}], "k": 1}}}

    @pytest.mark.parametrize("text", ["{ nope", "// comment\n{}", "[1]", '"text"', "7", "true", "false"], ids=repr)
    def test_a_concern_that_is_not_a_json_object_leaves_its_plugin_an_empty_entry(self, text):
        assert result(run_program([("p/side", text)])) == {"plugins": {"p": {}}}
        got = result(run_program([("p", {"a": 1}), ("p/side", text)]))
        assert got == {"plugins": {"p": {"a": 1}}}

    @pytest.mark.parametrize("text", ["", "  \n", "null"], ids=repr)
    def test_an_empty_or_null_concern_is_skipped(self, text):
        assert result(run_program([("p/side", text)])) == {}


class TestDotenvText:
    """How the .env is read: only the lines that set a TKT_ variable from their first column."""

    def base(self, text):
        """The port an offset of one settles to, which shows the base the .env gave."""
        got = result(run_program([{"services": {"a": {"port": "{port}+1"}}}], dotenv=text))
        return got["services"]["a"]["port"] - 1

    @pytest.mark.parametrize(
        "text",
        [
            "TKT_PORT=7000\n",
            "TKT_PORT=7000",
            "export TKT_PORT=7000\n",
            "export\t TKT_PORT=7000\n",
            "TKT_PORT=7000 # the port\n",
            "TKT_PORT=7000\t#x\n",
            "TKT_PORT=7000   \n",
            "TKT_PORT=7000\r\n",
            'TKT_PORT="7000"\n',
            "TKT_PORT='7000'\n",
            'TKT_PORT="7000"  # quoted, then a comment\n',
            "OTHER=1\n\n# a comment\nTKT_PORT=7000\nTKT_OTHER=2\n",
        ],
        ids=repr,
    )
    def test_these_lines_set_the_variable(self, text):
        assert self.base(text) == 7000

    def test_the_last_line_for_a_variable_wins(self):
        assert self.base("TKT_PORT=1\nTKT_PORT=7000\n") == 7000

    @pytest.mark.parametrize(
        "text",
        ["", " TKT_PORT=7000\n", "#TKT_PORT=7000\n", "TKT_PORT =7000\n", "export TKT_PORT\n", "PORT=7000\n"],
        ids=repr,
    )
    def test_these_lines_set_nothing(self, text):
        assert self.base(text) == 3333

    @pytest.mark.parametrize(
        "text",
        ["TKT_PORT=7000#x\n", "TKT_PORT=\"7000'\n", 'TKT_PORT="7000 #x"\n', "TKT_PORT=70=00\n", "TKT_PORT=\n"],
        ids=repr,
    )
    def test_these_lines_set_a_value_that_is_no_number(self, text):
        assert self.base(text) == 3333
        assert self.base("TKT_PORT=7000\n" + text) == 3333

    def test_a_services_variable_is_read_the_same_way(self):
        doc = {"services": {"a": {"port": 5}}}
        got = result(run_program([doc], dotenv='export TKT_SERVICES_A_PORT="{port}+3" # an offset\nTKT_PORT=7000\n'))
        assert got == {"services": {"a": {"port": 7003}, "tkt": {"port": 7000}}}

    def test_a_services_variable_set_to_nothing_leaves_an_empty_port(self):
        got = result(run_program([{"services": {"a": {"port": 5}}}], dotenv="TKT_SERVICES_A_PORT=\n"))
        assert got == {"services": {"a": {"port": ""}, "tkt": {"port": 3333}}}


class TestTree:
    """Which files of a tree become layers, and in what order: each folder of plugins' file, the farthest folder
    first, then each plugin's own and its concerns', then the tracker's."""

    def config(self, tmp_path, files, homes=("far1", "far2"), **env):
        tree(tmp_path, files)
        return result(sourced("config_json", tmp_path / "own", [tmp_path / h for h in homes], **env))

    def test_an_empty_tree_is_an_empty_config(self, tmp_path):
        assert self.config(tmp_path, {}) == {}

    def test_a_nearer_folders_file_goes_over_a_farther_ones_and_the_trackers_over_all(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far2/tkt.json": {"a": "far2", "b": "far2", "c": "far2", "d": "far2"},
                "far1/tkt.json": {"b": "far1", "c": "far1", "d": "far1"},
                "own/plugins/tkt.json": {"c": "own plugins", "d": "own plugins"},
                "own/tkt.json": {"d": "tracker"},
            },
        )
        assert got == {"a": "far2", "b": "far1", "c": "own plugins", "d": "tracker"}

    def test_a_plugins_own_file_goes_over_a_folders_and_under_the_trackers(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far1/tkt.json": {"plugins": {"p": {"x": "folder", "y": "folder", "z": "folder"}}},
                "far1/p/tkt.json": {"y": "plugin", "z": "plugin"},
                "own/tkt.json": {"plugins": {"p": {"z": "tracker"}}},
            },
        )
        assert got == {"plugins": {"p": {"x": "folder", "y": "plugin", "z": "tracker"}}}

    def test_a_plugin_needs_no_entry_file_to_bring_its_config(self, tmp_path):
        got = self.config(tmp_path, {"far1/bare/tkt.json": {"a": 1}, "far1/empty/notes.txt": "nothing here\n"})
        assert got == {"plugins": {"bare": {"a": 1}}}

    def test_a_folder_named_tkt_is_no_plugin(self, tmp_path):
        assert self.config(tmp_path, {"far1/tkt/tkt.json": {"a": 1}}) == {}

    def test_a_plugins_config_is_that_of_the_first_folder_holding_it(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far1/p/main.sh": "echo near\n",
                "far1/p/tkt.json": {"from": "far1"},
                "far2/p/main.sh": "echo far\n",
                "far2/p/tkt.json": {"from": "far2", "more": 1},
            },
        )
        assert got == {"plugins": {"p": {"from": "far1"}}}

    def test_a_plugins_config_is_read_from_the_folder_that_holds_its_entry(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far1/p/tkt.json": {"from": "far1"},
                "far2/p/main.sh": "echo far\n",
                "far2/p/tkt.json": {"from": "far2"},
            },
        )
        assert got == {"plugins": {"p": {"from": "far2"}}}

    def test_a_concern_is_a_layer_over_its_plugins_own_and_under_the_trackers(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far1/p/tkt.json": {"label": "P", "x": "plugin", "y": "plugin", "z": "plugin"},
                "far1/p/side/tkt.json": {"label": "Side", "y": "side", "z": "side", "bin": "{plugin_dir}/run"},
                "own/tkt.json": {"plugins": {"p": {"z": "tracker"}}},
            },
        )
        want = {"label": "P", "x": "plugin", "y": "side", "z": "tracker", "bin": "{plugin_dir}/side/run"}
        assert got == {"plugins": {"p": want}}

    def test_concerns_are_read_in_the_order_of_their_names(self, tmp_path):
        got = self.config(
            tmp_path,
            {
                "far1/p/main.sh": "echo p\n",
                "far1/p/beta/tkt.json": {"a": "beta", "b": "beta"},
                "far1/p/alpha/tkt.json": {"a": "alpha", "only": "alpha"},
                "far1/p/web/tkt.json": {"web": True},
                "far1/p/deep/er/tkt.json": {"deep": True},
            },
        )
        assert got == {"plugins": {"p": {"a": "beta", "only": "alpha", "b": "beta", "web": True}}}

    def test_the_dotenv_and_the_pid_file_are_read_where_the_script_keeps_them(self, tmp_path):
        files = {
            "own/tkt.json": {"services": {"a": {"port": "{port}+1"}, "b": {"port": 1}}},
            "project/.env": "TKT_PORT=7000\nTKT_SERVICES_B_PORT=7500\n",
            "own/tkt.pid": "4242 6000\n",
        }
        dotenv, pid = str(tmp_path / "project" / ".env"), str(tmp_path / "own" / "tkt.pid")
        assert self.config(tmp_path, files)["services"] == {
            "a": {"port": 3334},
            "b": {"port": 1},
            "tkt": {"port": 3333},
        }
        got = self.config(tmp_path, files, DOTENV_FILE=dotenv)
        assert got["services"] == {"a": {"port": 7001}, "b": {"port": 7500}, "tkt": {"port": 7000}}
        got = self.config(tmp_path, files, DOTENV_FILE=dotenv, PID_FILE=pid)
        assert got["services"] == {"a": {"port": 6001}, "b": {"port": 7500}, "tkt": {"port": 6000}}


class TestPluginListing:
    """The plugins as the script finds them: the folders searched, then each plugin's folder, state and entries."""

    def listing(self, tmp_path, files, homes=("far1", "far2")):
        tree(tmp_path, files)
        return result(sourced("plugin_json", tmp_path / "own", [tmp_path / h for h in homes]))

    def named(self, listing, name):
        return next(p for p in listing["plugins"] if p["name"] == name)

    def test_no_plugins_lists_the_folders_searched_and_nothing_else(self, tmp_path):
        got = self.listing(tmp_path, {})
        assert got == {"homes": [str(tmp_path / h) for h in ("own/plugins", "far1", "far2")], "plugins": []}

    def test_a_plugin_is_listed_with_its_folder_and_each_entry_it_has(self, tmp_path):
        got = self.listing(
            tmp_path, {"far1/p/main.sh": "", "far1/p/web.py": "", "far1/p/rpc.py": "", "far1/q/web.sh": ""}
        )
        p, q = str(tmp_path / "far1" / "p"), str(tmp_path / "far1" / "q")
        assert got["plugins"] == [
            {
                "name": "p",
                "dir": p,
                "enabled": True,
                "core": False,
                "entries": {"main": p + "/main.sh", "web": p + "/web.py", "rpc": p + "/rpc.py"},
                "description": None,
                "init": [],
                "capabilities": ["cli", "rpc", "web"],
            },
            {
                "name": "q",
                "dir": q,
                "enabled": True,
                "core": False,
                "entries": {"web": q + "/web.sh"},
                "description": None,
                "init": [],
                "capabilities": ["web"],
            },
        ]
        assert list(got["plugins"][0]) == [
            "name",
            "dir",
            "enabled",
            "core",
            "entries",
            "description",
            "init",
            "capabilities",
        ]
        assert list(got["plugins"][0]["entries"]) == ["main", "web", "rpc"]

    def test_a_plugin_lists_what_its_folder_and_its_config_offer(self, tmp_path):
        got = self.listing(
            tmp_path,
            {
                "far1/p/main.sh": "",
                "far1/p/websocket.js": "",
                "far1/p/skill/10-main.md": "",
                "far1/p/sql/schema.sql": "",
                "far1/p/part/tkt.json": {},
                "far1/p/part/roles/r.md": "",
                "far1/p/prompts/a.prompt": "",
                "far1/p/tools.py": "",
                "far1/p/tkt.json": {"description": "P.", "init": ["init", "demo"], "actions": [{"name": "a"}]},
            },
        )
        p = self.named(got, "p")
        assert p["description"] == "P." and p["init"] == ["init", "demo"]
        assert p["capabilities"] == [
            "actions",
            "cli",
            "demo",
            "init",
            "prompts",
            "roles",
            "skill",
            "sql",
            "tools",
            "websocket",
        ]

    def test_plugins_come_in_the_order_found_the_trackers_own_folder_first(self, tmp_path):
        got = self.listing(
            tmp_path, {"far2/a/main.sh": "", "far1/z/main.sh": "", "far1/b/main.sh": "", "own/plugins/m/main.sh": ""}
        )
        assert [p["name"] for p in got["plugins"]] == ["m", "b", "z", "a"]

    def test_an_entry_in_shell_wins_over_one_in_python(self, tmp_path):
        got = self.listing(tmp_path, {"far1/p/main.py": "", "far1/p/main.sh": "", "far1/p/main.micropy": ""})
        assert self.named(got, "p")["entries"] == {"main": str(tmp_path / "far1" / "p" / "main.sh")}

    def test_a_plugins_entries_are_those_of_the_first_folder_holding_any(self, tmp_path):
        got = self.listing(tmp_path, {"far1/p/web.py": "", "far2/p/main.sh": "", "far2/p/web.py": ""})
        p = self.named(got, "p")
        assert p["dir"] == str(tmp_path / "far1" / "p") and p["entries"] == {"web": p["dir"] + "/web.py"}
        assert len(got["plugins"]) == 1

    def test_a_folder_with_only_a_web_folder_or_only_its_config_is_a_plugin_without_entries(self, tmp_path):
        got = self.listing(tmp_path, {"far1/pages/web/a.css": "", "far1/conf/tkt.json": {}})
        assert self.named(got, "pages") == {
            "name": "pages",
            "dir": str(tmp_path / "far1" / "pages"),
            "enabled": True,
            "core": False,
            "entries": {},
            "description": None,
            "init": [],
            "capabilities": [],
        }
        assert self.named(got, "conf")["dir"] == str(tmp_path / "far1" / "conf")

    def test_a_folder_with_nothing_of_a_plugin_is_listed_without_a_folder(self, tmp_path):
        got = self.listing(tmp_path, {"far1/hollow/notes.txt": "", "far1/tkt/main.sh": ""})
        assert got["plugins"] == [
            {
                "name": "hollow",
                "dir": None,
                "enabled": True,
                "core": False,
                "entries": {},
                "description": None,
                "init": [],
                "capabilities": [],
            }
        ]

    def test_the_config_turns_a_plugin_off_unless_it_is_core(self, tmp_path):
        got = self.listing(
            tmp_path,
            {
                "far1/plain/main.sh": "",
                "far1/kept/main.sh": "",
                "far1/kept/tkt.json": {"core": True},
                "far1/other/main.sh": "",
                "own/tkt.json": {
                    "plugins": {"plain": {"enabled": False}, "kept": {"enabled": False}, "gone": {"enabled": False}}
                },
            },
        )
        state = {p["name"]: (p["enabled"], p["core"]) for p in got["plugins"]}
        assert state == {"kept": (True, True), "other": (True, False), "plain": (False, False)}

    @pytest.mark.parametrize("value", ["false", 0, None, True], ids=repr)
    def test_only_false_itself_turns_a_plugin_off(self, tmp_path, value):
        got = self.listing(tmp_path, {"far1/p/main.sh": "", "own/tkt.json": {"plugins": {"p": {"enabled": value}}}})
        assert self.named(got, "p")["enabled"] is True

    def test_a_websocket_file_is_listed_among_the_entries_and_a_concerns_under_its_name(self, tmp_path):
        got = self.listing(
            tmp_path,
            {
                "far1/p/main.sh": "",
                "far1/p/websocket.js": "",
                "far1/p/side/tkt.json": {},
                "far1/p/side/websocket.js": "",
                "far1/p/quiet/tkt.json": {},
                "far1/p/loose/websocket.js": "",
            },
        )
        p = str(tmp_path / "far1" / "p")
        assert self.named(got, "p")["entries"] == {
            "main": p + "/main.sh",
            "websocket": p + "/websocket.js",
            "websocket/side": p + "/side/websocket.js",
        }


class TestBrokenFiles:
    """Before the config is read for a setting, each file it comes from is checked, and one that is no json object
    is named."""

    FILES = {
        "own/tkt.json": {"a": 1},
        "far1/tkt.json": "{ nope",
        "far1/good/tkt.json": {"label": "Good"},
        "far1/good/main.sh": "",
        "far1/pretty/tkt.json": '{\n  "a": {\n    "b": [1, 2]\n  }\n}\n',
        "far1/list/tkt.json": "[1, 2]",
        "far1/text/tkt.json": '"text"',
        "far1/empty/tkt.json": "",
        "far1/blank/tkt.json": "  \n",
        "far1/null/tkt.json": "null",
        "far1/comment/tkt.json": '// a comment\n{"a": 1}',
        "far1/two/tkt.json": '{"a": 1}\n{"b": 2}\n',
    }
    BAD = ["blank", "comment", "empty", "list", "null", "text", "two"]

    def broken(self, tmp_path, files):
        tree(tmp_path, files)
        r = sourced("config_broken", tmp_path / "own", [tmp_path / "far1"])
        assert r.returncode == 0, r.stderr
        return r.stdout.splitlines()

    def test_every_file_that_is_no_json_object_is_named_and_no_other(self, tmp_path):
        want = [str(tmp_path / "far1" / name / "tkt.json") for name in self.BAD] + [str(tmp_path / "far1" / "tkt.json")]
        assert self.broken(tmp_path, self.FILES) == want

    def test_the_trackers_own_file_is_checked_last(self, tmp_path):
        got = self.broken(tmp_path, {"own/tkt.json": "[1]", "far1/bad/tkt.json": "{ nope"})
        assert got == [str(tmp_path / "far1/bad/tkt.json"), str(tmp_path / "own/tkt.json")]

    def test_with_every_file_sound_or_no_file_at_all_none_is_named(self, tmp_path):
        assert self.broken(tmp_path, {"own/tkt.json": {}, "far1/p/tkt.json": {}, "far1/tkt.json": {}}) == []
        assert self.broken(tmp_path / "bare", {"far1/p/main.sh": ""}) == []

    def test_a_concerns_file_is_not_among_those_checked(self, tmp_path):
        assert self.broken(tmp_path, {"far1/p/tkt.json": {}, "far1/p/side/tkt.json": "{ nope"}) == []

    @pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
    def test_a_file_that_cannot_be_read_is_named(self, tmp_path):
        tree(tmp_path, {"far1/locked/tkt.json": "{}", "far1/open/tkt.json": "[1]"})
        (tmp_path / "far1/locked/tkt.json").chmod(0)
        try:
            got = self.broken(tmp_path, {})
        finally:
            (tmp_path / "far1/locked/tkt.json").chmod(0o644)
        assert got == [str(tmp_path / "far1/locked/tkt.json"), str(tmp_path / "far1/open/tkt.json")]

    def test_reading_a_setting_stops_at_a_broken_file_and_names_it(self, tmp_path):
        tree(tmp_path, {"own/tkt.json": {"a": 1}, "far1/p/tkt.json": "{ nope"})
        r = sourced("cfg a", tmp_path / "own", [tmp_path / "far1"])
        assert r.returncode != 0 and "bad config" in r.stderr and str(tmp_path / "far1/p/tkt.json") in r.stderr


class TestServiceKinds:
    """The services the config names and whether tkt starts each or only watches it."""

    SERVICES = {
        "run": {"cmd": ["x"]},
        "watch": {"port": 1},
        "said": {"type": "monitored", "cmd": ["x"]},
        "off": {"cmd": ["x"], "enabled": False},
        "tkt": {"port": 9000},
        "bad name": {"cmd": ["x"]},
        "not-an-object": 7,
    }

    def kinds(self, tmp_path, services=None, every="", dotenv=None, **env):
        tree(tmp_path, {"own/tkt.json": {"services": self.SERVICES if services is None else services}})
        if dotenv is not None:
            tree(tmp_path, {"project/.env": dotenv})
            env["DOTENV_FILE"] = str(tmp_path / "project" / ".env")
        return sourced("services_kinds " + every, tmp_path / "own", **env)

    def lines(self, r):
        assert r.returncode == 0, r.stderr
        return r.stdout.splitlines()

    def test_a_service_with_a_cmd_is_managed_and_one_without_is_monitored_unless_it_says(self, tmp_path):
        assert self.lines(self.kinds(tmp_path)) == ["run managed", "watch monitored", "said monitored"]

    def test_all_includes_the_ones_turned_off_and_never_tkts_own_or_a_name_that_is_no_name(self, tmp_path):
        got = self.lines(self.kinds(tmp_path, every="all"))
        assert got == ["run managed", "watch monitored", "said monitored", "off managed"]

    def test_no_services_at_all_is_no_lines(self, tmp_path):
        assert self.lines(self.kinds(tmp_path, {})) == []

    def test_the_variable_for_a_services_type_goes_over_the_dotenv_which_goes_over_the_config(self, tmp_path):
        services = {"my-svc": {"cmd": ["x"]}}
        dotenv = "TKT_SERVICES_MY_SVC_TYPE=monitored\n"
        assert self.lines(self.kinds(tmp_path, services)) == ["my-svc managed"]
        assert self.lines(self.kinds(tmp_path, services, dotenv=dotenv)) == ["my-svc monitored"]
        got = self.kinds(tmp_path, services, dotenv=dotenv, TKT_SERVICES_MY_SVC_TYPE="managed")
        assert self.lines(got) == ["my-svc managed"]

    def test_a_dotenv_that_sets_no_services_type_or_cmd_changes_nothing(self, tmp_path):
        got = self.kinds(tmp_path, dotenv="TKT_PORT=7000\nTKT_SERVICES_RUN_PORT=7001\nOTHER=1\n")
        assert self.lines(got) == ["run managed", "watch monitored", "said monitored"]

    @pytest.mark.parametrize("kind", ["bogus", "two words", ""])
    def test_a_type_that_is_neither_stops_the_listing_and_names_the_setting(self, tmp_path, kind):
        r = self.kinds(tmp_path, {"first": {"cmd": ["x"]}, "odd": {"type": kind, "cmd": ["x"]}})
        assert r.returncode != 0 and "services.odd.type" in r.stderr and "not managed or monitored" in r.stderr
        assert r.stdout.splitlines() == ["first managed"]

    def test_a_managed_service_needs_a_cmd_from_the_config_the_dotenv_or_its_variable(self, tmp_path):
        services = {"bare": {"type": "managed"}}
        r = self.kinds(tmp_path, services)
        assert r.returncode != 0 and "services.bare.cmd" in r.stderr and "a managed service needs one" in r.stderr
        assert self.lines(self.kinds(tmp_path, services, TKT_SERVICES_BARE_CMD="x")) == ["bare managed"]
        assert self.lines(self.kinds(tmp_path, services, dotenv="TKT_SERVICES_BARE_CMD=x\n")) == ["bare managed"]

    def test_a_plugins_services_are_listed_ahead_of_the_trackers_own(self, tmp_path):
        tree(
            tmp_path, {"own/tkt.json": {"services": {"a": {"cmd": ["x"]}}}, "far1/p/tkt.json": {"services": {"b": {}}}}
        )
        r = sourced("services_kinds all", tmp_path / "own", [tmp_path / "far1"])
        assert self.lines(r) == ["b monitored", "a managed"]


class TestHandedToAnEntry:
    """A python entry is run with the merged config and the plugin listing in its environment, so it asks for neither."""

    SHOW = "import json, os\nprint(json.dumps([os.environ.get('TKT_MERGED_CONFIG'), os.environ.get('TKT_FOUND_PLUGINS')]))\n"
    FILES = {
        "far1/p/main.py": SHOW,
        "far1/p/tkt.json": {"label": "P"},
        "far1/q/main.sh": 'printf \'["%s","%s"]\\n\' "$TKT_MERGED_CONFIG" "$TKT_FOUND_PLUGINS"\n',
        "own/tkt.json": {"mine": 1},
    }

    def ran(self, tmp_path, entry, before=""):
        tree(tmp_path, self.FILES)
        call = '%s plugin_run "%s"' % (before, tmp_path / entry)
        return result(sourced(call, tmp_path / "own", [tmp_path / "far1"]))

    def asked(self, tmp_path, function):
        return result(sourced(function, tmp_path / "own", [tmp_path / "far1"]))

    def test_a_python_entry_is_handed_what_tkt_config_would_print(self, tmp_path):
        config, listing = self.ran(tmp_path, "far1/p/main.py")
        assert (
            json.loads(config) == self.asked(tmp_path, "config_json") == {"plugins": {"p": {"label": "P"}}, "mine": 1}
        )
        assert json.loads(listing) == self.asked(tmp_path, "plugin_json")
        assert [p["name"] for p in json.loads(listing)["plugins"]] == ["p", "q"]

    def test_a_shell_entry_is_handed_neither(self, tmp_path):
        assert self.ran(tmp_path, "far1/q/main.sh") == ["", ""]

    def test_one_too_long_for_the_environment_is_not_handed(self, tmp_path):
        config, listing = self.ran(tmp_path, "far1/p/main.py", before="PLUGIN_HANDED_MAX=200;")
        assert json.loads(config) == self.asked(tmp_path, "config_json") and listing == ""
        assert self.ran(tmp_path, "far1/p/main.py", before="PLUGIN_HANDED_MAX=10;") == ["", ""]

    def test_a_config_that_cannot_be_merged_hands_nothing_and_still_runs_the_entry(self, tmp_path):
        tree(tmp_path, {"own/tkt.json": {"plugins": "not an object"}})
        files = {k: v for k, v in self.FILES.items() if k != "own/tkt.json"}
        tree(tmp_path, files)
        r = sourced('plugin_run "%s"' % (tmp_path / "far1/p/main.py"), tmp_path / "own", [tmp_path / "far1"])
        assert result(r) == ["", ""]


class TestPidText:
    """How the pid file is read: the live port is what follows the pid on its first line."""

    def base(self, text):
        got = result(run_program([{"services": {"a": {"port": "{port}+1"}}}], pid=text))
        return got["services"]["a"]["port"] - 1

    @pytest.mark.parametrize(
        "text",
        ["4242 6000\n", "4242 6000", "4242\t6000\n", "  4242   6000  \n", "4242 6000\n1 2\n", "4242 6000 36214\n"],
        ids=repr,
    )
    def test_the_port_follows_the_pid_on_the_first_line(self, text):
        assert self.base(text) == 6000

    @pytest.mark.parametrize("text", ["", "4242\n", "\n4242 6000\n"], ids=repr)
    def test_a_first_line_without_one_port_after_the_pid_gives_no_live_port(self, text):
        assert self.base(text) == 3333

    def test_a_live_port_that_is_no_number_still_hides_the_dotenv_and_the_config(self):
        doc = {"services": {"tkt": {"port": 9000}, "a": {"port": "{port}+1"}}}
        got = result(run_program([doc], dotenv="TKT_PORT=7000\n", pid="4242 nope\n"))
        assert got["services"]["a"]["port"] == 3334
