"""The wysiwyg section editor: the server side it saves through, pinned as it is, and the md-sections component
contract it must meet once factored out of ui.js (ticket 6efd7712ac); unit."""

import importlib.util
import re
import shutil
import subprocess
from types import SimpleNamespace
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "plugins" / "ui" / "web"
PENDING = pytest.mark.xfail(strict=True, reason="md-sections not factored out yet: ticket 6efd7712ac")

DOC = "\n".join(
    [
        "# Doc",
        "",
        "intro",
        "",
        "## A",
        "",
        "a text",
        "",
        "### A1",
        "",
        "a1 text",
        "",
        "## B",
        "",
        "b text",
        "",
        '<a id="cee"></a>',
        "## C",
        "",
        "c text",
        "",
    ]
)


def doc(*lines):
    return "\n".join(lines) + "\n"


@pytest.fixture
def md():
    from libtkt import markdown

    return markdown


class TestServerSections:
    def test_a_sections_own_text_stops_at_its_first_subsection(self, md):
        assert md.own(DOC, "a") == "a text"

    def test_rewriting_own_text_keeps_the_heading_and_subsections(self, md):
        assert md.rewrite(DOC, "a", "new a") == DOC.replace("a text\n\n### A1", "new a\n\n### A1")

    def test_reorder_moves_siblings_with_their_anchors_and_subsections(self, md):
        assert md.reorder(DOC, ["c", "a", "b"]) == doc(
            "# Doc",
            "",
            "intro",
            "",
            '<a id="cee"></a>',
            "## C",
            "",
            "c text",
            "",
            "## A",
            "",
            "a text",
            "",
            "### A1",
            "",
            "a1 text",
            "",
            "## B",
            "",
            "b text",
        )

    def test_move_under_a_parent_lands_last_in_it_leveled_below_it(self, md):
        assert md.move(DOC, "a1", "b") == doc(
            "# Doc",
            "",
            "intro",
            "",
            "## A",
            "",
            "a text",
            "",
            "## B",
            "",
            "b text",
            "",
            "### A1",
            "",
            "a1 text",
            "",
            '<a id="cee"></a>',
            "## C",
            "",
            "c text",
        )

    def test_move_to_the_top_level_takes_the_level_the_page_gives(self, md):
        assert md.move(DOC, "a1", "", "", 2).endswith("## C\n\nc text\n\n## A1\n\na1 text\n")

    def test_move_to_the_top_level_with_no_level_given_takes_the_shallowest(self, md):
        assert md.move(DOC, "b", "").endswith("## C\n\nc text\n\n# B\n\nb text\n")
        assert md.move(DOC, "b", "", "a").startswith("# Doc\n\nintro\n\n## B\n\nb text\n\n## A\n")

    def test_put_after_a_section_lands_past_its_subsections_at_its_level(self, md):
        rest, block = md.drop(DOC, "b")
        assert md.put(rest, block, after="a")[0].startswith(
            "# Doc\n\nintro\n\n## A\n\na text\n\n### A1\n\na1 text\n\n## B\n"
        )
        rest, block = md.drop(DOC, "c")
        assert '### A1\n\na1 text\n\n<a id="cee"></a>\n### C\n\nc text' in md.put(rest, block, after="a1")[0]

    def test_put_before_a_nested_section_with_no_parent_takes_its_level(self, md):
        rest, block = md.drop(DOC, "b")
        assert "## A\n\na text\n\n### B\n\nb text\n\n### A1" in md.put(rest, block, before="a1")[0]

    def test_retitle_keeps_the_anchor_and_answers_the_name(self, md):
        text, name = md.retitle(DOC, "cee", "See")
        assert (name, text) == ("cee", DOC.replace("## C\n", "## See\n"))

    @pytest.mark.parametrize(
        "call, why",
        [
            (lambda m: m.own(DOC, "zz"), "no section zz"),
            (lambda m: m.reorder(DOC, ["a", "a"]), "named twice"),
            (lambda m: m.reorder(DOC, ["a", "c"]), "not one unbroken run"),
            (lambda m: m.move(DOC, "a", "a1"), "cannot go inside itself"),
            (lambda m: m.retitle(DOC, "a", "  "), "cannot be blank"),
        ],
        ids=["missing", "twice", "gap", "into-itself", "blank-title"],
    )
    def test_a_bad_change_is_refused(self, md, call, why):
        with pytest.raises(ValueError, match=why):
            call(md)


class TestRpcWire:
    """The calls the browser makes today; a tkt adapter for md-sections must keep making them."""

    @pytest.fixture
    def rpc(self, monkeypatch):
        spec = importlib.util.spec_from_file_location("ui_rpc", ROOT / "plugins" / "ui" / "rpc.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        said = []

        class Fake:
            kind, id, at, text = "ticket", "abc", "a", "a text"

            def __str__(self):
                return "urn:tkt:ticket:abc#a"

            def section_of(self, done):
                said.append(("read",))
                return self, "## A\n\n%s\n\n### A1\n\nsub\n" % self.text

            def __getitem__(self, key):
                assert key == slice(None, "self:rewrite")

                def given(text):
                    run = lambda: said.append(("rewrite", text)) or setattr(self, "text", text) or self
                    return type("Action", (), {"__invert__": lambda _: run})()

                return given

        monkeypatch.setattr(mod, "named", lambda p: Fake())
        mod.said = said
        return mod

    def test_section_reads_then_writes_own_text(self, rpc):
        assert rpc.m_section({"urn": "x"})["text"] == "a text"
        assert rpc.m_section({"urn": "x", "text": "b"})["text"] == "b"
        assert rpc.said == [("read",), ("rewrite", "b"), ("read",)]

    @pytest.mark.parametrize(
        "to",
        ["urn:tkt:ticket:abc;after=c", "urn:tkt:ticket:abc;before=c", "urn:tkt:ticket:abc:description:/b;top=2"],
        ids=["after", "before", "under"],
    )
    def test_run_does_the_move_its_urn_names_and_answers_where_it_landed(self, rpc, monkeypatch, to):
        from libtkt.urn import Urn

        monkeypatch.setattr(
            Urn,
            "move",
            lambda self, to=None: (
                rpc.said.append(("move", str(self), str(to))) or Urn("ticket", "abc", "", {"at": "a1"})
            ),
        )
        run = Urn("ticket", "abc", "", {"at": "a1"})[:"self:move"](to=to)
        got = rpc.m_run({"urn": str(run)})
        assert rpc.said == [("move", "urn:tkt:ticket:abc:description:/a1", to)]
        assert (got["urn"], got["made"], got["at"]) == (str(run), "urn:tkt:ticket:abc:description:/a1", "a1")

    def test_run_by_n_is_a_step_along_its_siblings(self, rpc, monkeypatch):
        from libtkt.urn import Urn

        monkeypatch.setattr(Urn, "stepped", lambda self, n: rpc.said.append(("stepped", str(self), n)))
        rpc.m_run({"urn": str(Urn("ticket", "abc", "", {"at": "a1"}) - 1)})
        assert rpc.said == [("stepped", "urn:tkt:ticket:abc:description:/a1;tool=self:move;n=-1", -1)]


class TestComponent:
    """The md-sections contract: its own files, nothing of tkt inside them, and ui.js left with only the adapter."""

    JS, CSS = WEB / "md-sections.js", WEB / "md-sections.css"

    @PENDING
    def test_the_component_has_its_own_js_and_css(self):
        assert self.JS.is_file() and self.CSS.is_file()

    @PENDING
    @pytest.mark.parametrize("word", ["window.tkt", "tkt.rpc", "urn", "fetch", "location", "tkt-card", "jobs"])
    def test_the_component_knows_nothing_of_tkt(self, word):
        assert not re.search(r"(?<![\w-])%s\b" % re.escape(word), self.JS.read_text() + self.CSS.read_text())

    @PENDING
    def test_its_outline_nests_headings_as_the_section_model_does(self):
        node = shutil.which("node")
        if not node:
            pytest.skip("no node on the PATH")
        ran = subprocess.run(
            [node, str(ROOT / "tests" / "md_sections_check.js"), str(self.JS)], capture_output=True, text=True
        )
        assert (ran.returncode, ran.stderr) == (0, "")

    @PENDING
    @pytest.mark.parametrize(
        "name", ["mdSections", "sectionDrops", "sectionEdits", "sectionSpan", "tocSwipe", "sectionDragged"]
    )
    def test_ui_js_no_longer_holds_the_editor(self, name):
        assert not re.search(r"\b(function|var) %s\b" % name, "".join(p.read_text() for p in WEB.glob("ui*.js")))

    @PENDING
    def test_ui_js_has_one_heading_selector(self):
        assert len(re.findall(r"'h1, h2, h3, h4, h5, h6'", "".join(p.read_text() for p in WEB.glob("ui*.js")))) <= 1

    @PENDING
    def test_one_drag_system(self):
        text = self.JS.read_text()
        assert not ("dragstart" in text and "pointerdown" in text)

    @PENDING
    @pytest.mark.parametrize(
        "rule", [".tkt-section-drop-line", ".tkt-section-ghost", ".tkt-toc-grip", ".tkt-section-source"]
    )
    def test_the_editors_css_left_ui_css(self, rule):
        assert rule not in (WEB / "ui.css").read_text()
