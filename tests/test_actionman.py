"""Urn actions drawn through action-managers on tkt.ui.BaseAction, and the ui key that replaces js in config (ticket
5213b9da2e): the page module's contract under node, and the plugins' config; unit."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "plugins" / "ui" / "web"
MODULE = WEB / "ui-actionman.js"
PLUGINS = {p.parent.name for p in (ROOT / "plugins").glob("*/tkt.json")}
QUALIFIED = re.compile(r"^([a-z][a-z0-9-]*)\.[a-z][a-z0-9_-]*$")
MOVED = ("bot", "sinks", "ask", "prompt")


def urn_actions():
    """Each plugin's urn actions from its tkt.json, as (plugin, action)."""
    for path in sorted((ROOT / "plugins").glob("*/tkt.json")):
        for action in json.loads(path.read_text()).get("urn_actions") or []:
            yield path.parent.name, action


def qualified(name) -> bool:
    found = QUALIFIED.match(str(name))
    return bool(found) and found.group(1) in PLUGINS


CASES = [
    "base_is_exported",
    "every_manager_extends_base",
    "no_ui_is_base",
    "a_name_resolves_to_its_manager",
    "an_unknown_name_fails_naming_it",
    "an_unqualified_name_is_refused",
    "an_unknown_base_fails",
    "the_base_guard_is_the_urn_patterns",
    "an_override_guard_runs_only_after_the_base_one",
    "an_override_guard_may_leave_it_out_async",
    "a_guard_hands_its_answer_down_and_to_render",
    "a_failed_guard_stops_the_ones_below_it",
    "the_base_render_is_an_icon_button",
    "a_click_runs_the_callback_with_its_element",
    "the_base_callback_runs_the_action_on_the_server",
    "an_object_gives_its_manager_parameters",
]


class TestManager:
    """Intent: BaseAction's defaults, actionman's registry and resolution, and one guarded path from guard to render
    to callback. Targets: plugins/ui/web/ui-actionman.js, run by tests/actionman_check.js."""

    @pytest.mark.parametrize("case", CASES)
    def test_the_module(self, case):
        node = shutil.which("node")
        if not node:
            pytest.skip("no node on the PATH")
        check = [node, str(ROOT / "tests" / "actionman_check.js"), str(WEB / "urn.js"), str(MODULE), case]
        ran = subprocess.run(check, capture_output=True, text=True, timeout=30)
        assert (ran.returncode, ran.stderr) == (0, "")

    def test_the_page_loads_it_after_ui_and_before_the_actions(self):
        skin = json.loads((ROOT / "plugins" / "ui" / "tkt.json").read_text())["skin"][0]["js"]
        assert "ui-actionman.js" in skin
        assert skin.index("ui.js") < skin.index("ui-actionman.js") < skin.index("ui-actions.js")


class TestConfig:
    """Intent: config names a manager by a qualified ui key, never by js, with an action's parameters inside it.
    Targets: urn_actions in every plugins/*/tkt.json, and Task.action in plugins/harness/tools."""

    def test_no_action_names_a_builder_by_js(self):
        assert [(p, a["name"]) for p, a in urn_actions() if "js" in a] == []

    def test_each_ui_names_a_qualified_manager(self):
        named = [(p, a.get("ui")) for p, a in urn_actions() if "ui" in a]
        assert named
        wrong = [
            (p, ui)
            for p, ui in named
            if not (
                qualified(ui)
                if isinstance(ui, str)
                else isinstance(ui, dict) and qualified(ui.get("extends", "ui.base"))
            )
        ]
        assert wrong == []

    def test_an_actions_parameters_are_inside_its_ui(self):
        assert [(p, a["name"], k) for p, a in urn_actions() for k in MOVED if k in a] == []

    def test_a_tasks_action_is_the_bot_manager_with_its_bot_and_sinks(self, harness):  # noqa: F811
        from libtkt.harness import tools

        action = tools.dispatch.action
        assert not {"js", *MOVED} & set(action)
        assert action["ui"] == {"extends": "ui.bot", "bot": "dispatch", "sinks": ["log"]}


class TestCleanCut:
    """Intent: nothing reads the old js builders or page tools once managers replace them. Targets: page js under
    plugins/*/web."""

    SOURCES = [p for p in sorted((ROOT / "plugins").glob("*/web/**/*.js")) if "vendor" not in p.parts]

    @pytest.mark.parametrize("old", [r"\bJS_ACTIONS\b", r"\bui\.jsAction\(", r"\bui\.tool\(", r"\ba\.js\b"])
    def test_no_page_script_uses_it(self, old):
        assert [str(p.relative_to(ROOT)) for p in self.SOURCES if re.search(old, p.read_text(errors="replace"))] == []
