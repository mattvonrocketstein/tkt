"""Targets: libtkt.event.sink_files and libtkt.plugins' folders, read from TKT_EVENT_SINKS and TKT_PLUGIN_ROOTS as tkt
sets them for a python plugin it runs, so neither runs tkt config --plugins; unit."""

import importlib

import pytest

pytestmark = pytest.mark.unit


def test_sink_files_come_from_the_env_and_skip_missing_paths(tmp_path, monkeypatch):
    from libtkt import event

    sink = tmp_path / "ircd" / "events.py"
    sink.parent.mkdir()
    sink.write_text("")
    monkeypatch.setattr(event, "_tkt", lambda *a: pytest.fail("ran tkt %s" % " ".join(a)))
    monkeypatch.setenv("TKT_EVENT_SINKS", "%s\n%s\n" % (sink, tmp_path / "gone" / "events.py"))
    assert event.sink_files() == [("ircd", str(sink))]
    monkeypatch.setenv("TKT_EVENT_SINKS", "")
    assert event.sink_files() == []


def test_sink_files_ask_tkt_without_the_env(monkeypatch):
    from libtkt import event

    asked = []
    monkeypatch.delenv("TKT_EVENT_SINKS", raising=False)
    monkeypatch.setattr(event, "_tkt", lambda *a: asked.append(a) or "")
    assert event.sink_files() == [] and asked == [("config", "--plugins")]


def test_plugin_roots_come_from_the_env_in_order(tmp_path, monkeypatch):
    import libtkt
    import libtkt.plugins

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    was = list(libtkt.plugins.__path__)
    monkeypatch.setattr(libtkt, "found_plugins", lambda: pytest.fail("ran tkt config --plugins"))
    monkeypatch.setenv("TKT_PLUGIN_ROOTS", "%s:%s:%s:%s" % (b, tmp_path / "gone", a, b))
    try:
        assert importlib.reload(libtkt.plugins).__path__ == [str(b), str(a)]
    finally:
        libtkt.plugins.__path__ = was


@pytest.fixture
def asks(monkeypatch):
    """libtkt with its config unread and each run of tkt recorded in place of being made."""
    import libtkt

    asked = []
    replies = {("config",): '{"from": "tkt"}', ("config", "--plugins"): '{"plugins": [{"name": "asked"}]}'}
    monkeypatch.setattr(libtkt, "_config", None)
    monkeypatch.setattr(libtkt, "tkt", lambda *a, **kw: asked.append(a) or replies[a])
    libtkt.found_plugins.cache_clear()
    yield asked
    libtkt.found_plugins.cache_clear()


def test_the_config_is_what_tkt_handed_the_process_and_tkt_is_not_asked(asks, monkeypatch):
    import libtkt

    monkeypatch.setitem(libtkt._handed, "config", '{"from": "handed", "a": {"b": 1}}')
    assert libtkt.config("from") == "handed" and libtkt.config("a.b") == 1 and libtkt.config("gone") is None
    assert asks == []


def test_a_fresh_config_is_asked_of_tkt_whatever_was_handed(asks, monkeypatch):
    import libtkt

    monkeypatch.setitem(libtkt._handed, "config", '{"from": "handed"}')
    assert libtkt.config("from", fresh=True) == "tkt" and asks == [("config",)]


@pytest.mark.parametrize("given", ["", "{ nope", "[1]", "null"])
def test_the_config_is_asked_of_tkt_when_none_was_handed(asks, monkeypatch, given):
    import libtkt

    monkeypatch.setitem(libtkt._handed, "config", given)
    assert libtkt.config("from") == "tkt" and asks == [("config",)]


def test_the_plugins_found_are_those_of_the_listing_tkt_handed(asks, monkeypatch):
    import libtkt

    monkeypatch.setitem(libtkt._handed, "plugins", '{"homes": ["/x"], "plugins": [{"name": "handed"}]}')
    assert libtkt.found_plugins() == [{"name": "handed"}] and asks == []


def test_the_plugins_found_are_asked_of_tkt_when_no_listing_was_handed(asks, monkeypatch):
    import libtkt

    monkeypatch.setitem(libtkt._handed, "plugins", "")
    assert libtkt.found_plugins() == [{"name": "asked"}] and asks == [("config", "--plugins")]


def test_what_was_handed_leaves_the_environment_as_libtkt_loads():
    import os
    import subprocess
    import sys

    show = "import os, libtkt; print(sorted(k for k in os.environ if k in libtkt.HANDED.values()), libtkt.handed('config'))"
    env = dict(os.environ, TKT_MERGED_CONFIG='{"a": 1}', TKT_FOUND_PLUGINS='{"plugins": []}')
    done = subprocess.run([sys.executable, "-c", show], capture_output=True, text=True, env=env)
    assert done.stdout.strip() == "[] {'a': 1}", done.stderr
