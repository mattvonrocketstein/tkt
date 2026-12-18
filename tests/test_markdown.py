"""Pins libtkt.markdown's sections by anchor or slug, and placing a keyed block in one; unit."""

import pytest

pytestmark = pytest.mark.unit

page = "\n".join(
    [
        "# Title",
        "",
        "intro",
        "",
        '<a id="plan"></a>',
        "## The Plan",
        "",
        "step",
        "",
        "```",
        "## not a heading",
        "```",
        "",
        "### Sub",
        "",
        "x",
        "",
        '<a id="next"></a>',
        "## Next",
        "",
        "y",
        "",
    ]
)


@pytest.fixture
def md():
    from libtkt import markdown

    return markdown


@pytest.mark.parametrize("at", ["plan", "the-plan", "The Plan", "The_Plan"])
def test_a_section_is_found_by_its_anchor_or_its_headings_slug(md, at):
    assert md.section(page, at)[3] == "plan"


def test_a_section_runs_to_the_next_heading_at_its_level_and_skips_fences(md):
    got = md.body(page, "plan")
    assert got.startswith('<a id="plan"></a>\n## The Plan') and "### Sub" in got and "## Next" not in got


def test_a_section_with_no_anchor_is_named_by_its_slug(md):
    assert md.section(page, "sub")[3] == "sub"


def test_no_such_section(md):
    assert md.section(page, "nope") is None
    with pytest.raises(ValueError, match="no section nope"):
        md.place(page, "nope", "x", "k")


kettle = "## A\n\na\n\n## Todo\n\n### Temp\n\nt\n\n## Notes\n\nn\n"


def test_an_end_marker_is_an_empty_span_where_its_section_or_the_text_ends(md):
    assert md.section(kettle, "todo/__eof__") == (10, 10, 10, "todo/__eof__")
    assert md.section(kettle, "__eof__")[:3] == (13, 13, 13)
    assert md.section(kettle, "nope/__eof__") is None


@pytest.mark.parametrize(
    "at, before, made",
    [
        ("notes", "a/__eof__", "## A\n\na\n\n### Notes\n\nn\n\n## Todo\n\n### Temp\n\nt\n"),
        ("a", "todo/__eof__", "## Todo\n\n### Temp\n\nt\n\n### A\n\na\n\n## Notes\n\nn\n"),
        ("temp", "__eof__", "## A\n\na\n\n## Todo\n\n## Notes\n\nn\n\n## Temp\n\nt\n"),
    ],
)
def test_a_section_moved_ahead_of_an_end_marker_is_last_in_that_section_or_the_text(md, at, before, made):
    assert md.move(kettle, at, "", before=before) == made


@pytest.mark.parametrize("replace", [False, True])
def test_an_appended_block_goes_ahead_of_the_texts_end_marker_at_its_top_level(md, replace):
    made = md.append(kettle, "### Plan\n\np", replace)[0]
    assert made.endswith("### Temp\n\nt\n\n## Notes\n\nn\n\n## Plan\n\np\n")


def test_a_block_goes_after_the_sections_own_text_before_its_subsections(md):
    made, mark = md.place(page, "plan", "D1", "diagrammer")
    assert mark == "plan-diagrammer"
    assert made.index("D1") < made.index("### Sub")
    assert made.index("```\n\n") < made.index('<a id="plan-diagrammer"></a>')


def test_placing_again_replaces_the_block_whatever_names_the_section(md):
    once, _ = md.place(page, "plan", "D1", "diagrammer")
    twice, _ = md.place(once, "the-plan", "D2", "diagrammer")
    assert "D1" not in twice and twice.count("D2") == 1
    assert twice.count('<a id="plan-diagrammer-end"></a>') == 1


def test_blocks_of_other_keys_stay(md):
    once, _ = md.place(page, "plan", "D1", "diagrammer")
    twice, _ = md.place(once, "plan", "S1", "summarizer")
    assert "D1" in twice and "S1" in twice


terms = "\n".join(
    [
        "## Domain",
        "",
        "| Term | Meaning |",
        "| --- | --- |",
        "| a | x \\| y |",
        "",
        "```",
        "| t | m |",
        "| --- | --- |",
        "```",
        "",
        "## Empty",
        "",
        "words",
        "",
        "## Last",
        "",
        "z",
    ]
)


def test_a_sections_table_reads_its_cells_with_escaped_bars(md):
    assert md.table(terms, "domain") == (["Term", "Meaning"], [["a", "x | y"]])


def test_a_table_in_a_fence_is_not_a_table(md):
    assert len(md.tables(terms)) == 1
    assert md.table(terms, "empty") is None


def test_set_table_replaces_only_the_table(md):
    made = md.set_table(terms, "domain", ["Term", "Meaning"], [["a", "x | y"], ["b", "w"]])
    assert made == terms.replace("| a | x \\| y |", "| a | x \\| y |\n| b | w |")


def test_set_table_adds_one_after_a_sections_own_text(md):
    made = md.set_table(terms, "empty", ["K", "V"], [["k", "v"]])
    assert "words\n\n| K | V |\n| --- | --- |\n| k | v |\n\n## Last" in made
    with pytest.raises(ValueError, match="no section nope"):
        md.set_table(terms, "nope", ["K"], [])


def test_a_cut_takes_all_under_a_heading_and_leaves_what_it_is_given(md):
    left, under = md.cut(page, "plan", "gone")
    assert under == "step\n\n```\n## not a heading\n```\n\n### Sub\n\nx"
    assert '<a id="plan"></a>\n## The Plan\n\ngone\n\n<a id="next"></a>\n## Next' in left
    assert md.cut(page, "plan")[0].count("\n## The Plan\n\n<a id=") == 1 and md.title(page, "plan") == "The Plan"
    with pytest.raises(ValueError, match="no section nope"):
        md.cut(page, "nope")


nested = "# T\n\n## A\n\na\n\n### A1\n\nx\n\n## B\n\nb\n"


def test_a_block_that_opens_with_a_heading_nests_after_a_sections_subsections_leveled_below_it(md):
    made, name = md.nest(nested, "a", "## Plan\n\nstep\n\n### Sub\n\ny")
    assert made == "# T\n\n## A\n\na\n\n### A1\n\nx\n\n### Plan\n\nstep\n\n#### Sub\n\ny\n\n## B\n\nb\n"
    assert name == "plan" and md.opening('<a id="p"></a>\n## Plan') == "p"
    with pytest.raises(ValueError, match="no section nope"):
        md.nest(nested, "nope", "x")


def test_a_block_with_no_heading_nests_at_the_end_of_a_sections_own_text(md):
    assert md.nest(nested, "a", "note text") == ("# T\n\n## A\n\na\n\nnote text\n\n### A1\n\nx\n\n## B\n\nb\n", "")


def test_a_block_is_not_joined_over_a_section_of_its_name_or_past_six_levels(md):
    with pytest.raises(ValueError, match="already a section b there"):
        md.nest(nested, "a", "## B\n\nz")
    with pytest.raises(ValueError, match="deeper than six"):
        md.nest("###### Deep\n\nd", "deep", "# X")


@pytest.mark.parametrize(
    "text, block, made",
    [
        (nested, "#### Plan\n\nstep", nested.rstrip("\n") + "\n\n## Plan\n\nstep\n"),
        ("## S\n\nx", "# Plan\n\np", "## S\n\nx\n\n## Plan\n\np"),
        ("plain", "### Plan\n\np", "plain\n\n### Plan\n\np"),
    ],
    ids=["below a lone title", "with the shallowest", "as it was"],
)
def test_an_appended_block_is_leveled_with_the_texts_sections(md, text, block, made):
    assert md.append(text, block) == (made, "plan")


def test_a_ticket_note_at_a_section_edits_its_description(monkeypatch):
    import json

    import libtkt
    from libtkt.urn import Urn

    said = []

    def tkt(*args, stdin=None):
        said.append((args, stdin))
        return json.dumps([{"tkt_uuid": "abc123", "value": page}]) if args[0] == "sql" else ""

    monkeypatch.setattr(libtkt, "tkt", tkt)
    got = Urn("ticket", "abc", "", {"at": "plan"}).typed.annotate("D1", by="bot:diagrammer")
    assert got == "plan-diagrammer"
    assert said[-1][0] == ("edit", "abc123") and "D1" in said[-1][1]
    assert not [a for a, _ in said if a[0] == "comment"]


def test_to_json_nests_sections_under_their_headings(md):
    got = md.to_json(page)
    assert got["body"] == ""
    title = got["sections"]["title"]
    assert (title["level"], title["body"]) == (1, "intro")
    assert list(title["sections"]) == ["plan", "next"]
    plan = title["sections"]["plan"]
    assert plan["title"] == "The Plan"
    assert plan["body"] == "step\n\n```\n## not a heading\n```"
    assert plan["sections"]["sub"] == {"title": "Sub", "level": 3, "body": "x", "sections": {}}
    assert title["sections"]["next"]["body"] == "y"


@pytest.mark.parametrize(
    "text, made",
    [
        ("just prose\n\n- a list", {"body": "just prose\n\n- a list", "pad": [0, 0], "sections": {}}),
        (
            "lead\n\n### Deep\n\nd",
            {
                "body": "lead",
                "sections": {"deep": {"title": "Deep", "level": 3, "body": "d", "pad": [1, 0], "sections": {}}},
            },
        ),
        ("", {"body": "", "pad": [1, 0], "sections": {}}),
    ],
    ids=["no headings", "a fragment starting deep", "empty"],
)
def test_to_json_takes_a_fragment(md, text, made):
    assert md.to_json(text) == made


def test_to_json_suffixes_a_repeated_name(md):
    got = md.to_json("## Notes\n\na\n\n## Notes\n\nb\n\n## Notes\n\nc")
    assert {k: v["body"] for k, v in got["sections"].items()} == {"notes": "a", "notes-2": "b", "notes-3": "c"}


def test_to_json_keys_sections_by_urn_under_a_base(md):
    got = md.to_json(page, urn_base="urn:tkt:wiki:Mapping")
    assert list(got) == [
        "urn:tkt:wiki:Mapping",
        "urn:tkt:wiki:Mapping:body:/title",
        "urn:tkt:wiki:Mapping:body:/plan",
        "urn:tkt:wiki:Mapping:body:/sub",
        "urn:tkt:wiki:Mapping:body:/next",
    ]
    assert got["urn:tkt:wiki:Mapping"] == {"body": "", "children": ["urn:tkt:wiki:Mapping:body:/title"]}
    assert got["urn:tkt:wiki:Mapping:body:/plan"]["parent"] == "urn:tkt:wiki:Mapping:body:/title"
    assert got["urn:tkt:wiki:Mapping:body:/plan"]["children"] == ["urn:tkt:wiki:Mapping:body:/sub"]
    assert got["urn:tkt:wiki:Mapping:body:/sub"]["body"] == "x"


def test_to_json_reads_a_urns_text_narrowed_to_its_section(md, monkeypatch):
    import json

    import libtkt

    monkeypatch.setattr(
        libtkt,
        "tkt",
        lambda *a, stdin=None: json.dumps([{"tkt_uuid": "abc123", "value": page}]) if a[0] == "sql" else "",
    )
    whole = md.to_json(urn="urn:tkt:ticket:abc")
    assert list(whole["sections"]["title"]["sections"]) == ["plan", "next"]
    part = md.to_json(urn="urn:tkt:ticket:abc#plan")
    assert list(part["sections"]) == ["plan"]
    assert list(part["sections"]["plan"]["sections"]) == ["sub"]


def test_to_json_needs_a_text_or_a_urn(md):
    with pytest.raises(ValueError):
        md.to_json()


@pytest.mark.parametrize(
    "text",
    [
        page,
        "",
        "\n",
        "just prose",
        "# A\n## B\n### C",
        "\n\n# A ##\n\n\n\nbody  \n\n\n",
        '<a id="x"></a>  \n##   Spaced\ttitle  #\n\ntext',
        "## Notes\n\na\n## Notes\nb\n\n\n## Notes",
        "lead\r\n\r\n## Crlf\r\n\r\nx\r\n",
        "## Fence\n\n```\n## inside\n```\n",
    ],
    ids=["page", "empty", "newline", "prose", "packed", "padded", "raw heading", "repeats", "crlf", "fence"],
)
def test_from_json_gives_back_the_text_to_json_read(md, text):
    assert md.from_json(md.to_json(text)) == text


def test_to_json_keeps_only_what_differs_from_how_from_json_writes(md):
    got = md.to_json('<a id="x"></a>\n##  Odd ##\n\n\nbody')["sections"]["x"]
    assert got == {
        "title": "Odd",
        "level": 2,
        "anchor": "x",
        "body": "body",
        "pad": [2, 0],
        "heading": "##  Odd ##",
        "sections": {},
    }


was = "## Goals\n\nWhat it is for.\n\n## Files\n\n| path | role |\n\n## Old\n\nstale guidance\n"
now = "## Aims\n\nWhat it is for.\n\n## Entry points\n\nWhere it starts.\n\n## Files\n\n| path | role | owner |\n"


def test_diff_of_a_text_with_itself_is_empty(md):
    assert md.diff(page, page) == []


def test_diff_names_each_edit_in_replay_order(md):
    assert [(o["op"], o["key"], o.get("name")) for o in md.diff(was, now)] == [
        ("rename", "goals", None),
        ("add", "entry-points", None),
        ("set", "aims", "title"),
        ("set", "files", "body"),
        ("remove", "old", None),
    ]
    add = md.diff(was, now)[1]
    assert (add["parent"], add["field"], add["before"], add["value"]["body"]) == (
        "",
        "sections",
        "files",
        "Where it starts.",
    )


def test_diff_moves_a_section_to_a_new_parent(md):
    src = "## A\n\na\n\n## B\n\nb\n\n### C\n\nc\n"
    dest = "## A\n\na\n\n### C\n\nc\n\n## B\n\nb\n"
    assert md.diff(src, dest) == [{"op": "move", "key": "c", "parent": "a", "field": "sections", "before": ""}]


def test_reconcile_of_an_untouched_copy_gives_the_new_text(md):
    made, conflicts = md.reconcile(md.diff(was, now), was)
    assert conflicts == []
    assert made == now


def test_reconcile_keeps_every_line_of_a_filled_page(md):
    filled = "## Goals\n\nShip it.\n\n## Files\n\n| a.py | main |\n\n## Old\n\nmy notes\n\n## Mine\n\nextra\n"
    made, conflicts = md.reconcile(md.diff(was, now), filled)
    assert [s["title"] for s in md.outline(made)[1]] == ["Aims", "Entry points", "Files", "Old", "Mine"]
    assert all(line in made for line in filled.splitlines() if line.strip() and not line.startswith("#"))
    assert [(c["op"], c["key"]) for c in conflicts] == [("set", "files"), ("remove", "old")]


def test_reconcile_moves_a_section_the_text_already_has_instead_of_adding_it(md):
    text = "## Goals\n\nWhat it is for.\n\n## Files\n\nx\n\n## Entry points\n\nmain.py\n"
    made, conflicts = md.reconcile(md.diff(was, now), text)
    assert [s["name"] for s in md.outline(made)[1]].count("entry-points") == 1
    assert [s["name"] for s in md.outline(made)[1]][:3] == ["aims", "entry-points", "files"]
    assert "main.py" in made
    assert ("set", "entry-points") in [(c["op"], c["key"]) for c in conflicts]


def test_reconcile_reports_an_edit_it_cannot_place(md):
    made, conflicts = md.reconcile(
        [{"op": "move", "key": "nowhere", "parent": "", "field": "sections", "before": ""}, {"op": "nope"}], page
    )
    assert made == page
    assert [c["why"] for c in conflicts] == ["no node nowhere", "not an edit: nope"]
