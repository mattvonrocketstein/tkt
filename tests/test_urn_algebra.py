# the urn algebra's subscripts and children, pure; what has no use yet is an xfail that may throw anything
import pytest

from libtkt.urn import MD, Lens, Ticket, Urn, fits

pytestmark = pytest.mark.unit

X = Ticket["abc"]
OWN = ("at", "field", "comment", "format", "view", "pre", "post")

undefined = pytest.mark.xfail(strict=False, reason="undefined: may throw anything")


def same(a, b):
    return str(a) == str(b) and a.params == b.params


class TestPaths:
    def test_a_field_is_the_segment_after_the_id(self):
        assert (
            str(X @ "title") == str(X["@title"]) == str(X[":title"]) == str(X[["title"]]) == "urn:tkt:ticket:abc:title"
        )

    def test_a_child_of_a_ticket_is_a_comment_by_number_or_place(self):
        assert (str(X / 527), str(X / -1)) == ("urn:tkt:ticket:abc:/527", "urn:tkt:ticket:abc:/-1")

    def test_a_child_of_a_field_is_a_section_and_the_section_field_is_canonical(self):
        assert same(X @ "description" / "plan", X["plan"])
        assert str(X["plan"]) == "urn:tkt:ticket:abc:description:/plan"

    def test_a_child_of_a_comment_is_a_section_of_it(self):
        assert (X / 527 / "design").params == {"comment": "527", "at": "design"}

    def test_a_nested_section_keeps_its_whole_path(self):
        assert str(X @ "description" / "plan" / "next") == "urn:tkt:ticket:abc:description:/plan:/next"
        assert (X @ "description" / "plan" / "next").at == "next"

    def test_the_legacy_forms_parse_to_the_canonical_one(self):
        assert same(Urn.parse("urn:tkt:ticket:abc#plan"), X["plan"])
        assert same(Urn.parse("urn:tkt:ticket:abc;comment=527"), X / 527)

    @pytest.mark.parametrize(
        "u",
        [
            X @ "title",
            X / 527,
            X / -1,
            X["plan"],
            X / 527 / "design",
            X @ "description" / "plan" / "next",
            X[:"compact"],
            X[MD],
            X["plan"][: "move" : {"n": 2}],
        ],
        ids=str,
    )
    def test_each_form_round_trips_through_its_text(self, u):
        assert same(Urn.parse(str(u)), u)

    @pytest.mark.parametrize(
        "bad", ["urn:tkt:ticket:abc:/plan", "urn:tkt:ticket:abc:/0", "urn:tkt:ticket:abc:title;field=body"]
    )
    def test_a_child_or_field_that_can_name_nothing_is_refused(self, bad):
        with pytest.raises(ValueError):
            Urn.parse(bad)

    def test_a_star_stays_in_its_segment_and_a_double_star_does_not(self):
        assert not fits("urn:tkt:ticket:*", X @ "title") and fits("urn:tkt:ticket:*:/*", X / 527)
        assert fits("urn:tkt:(ticket|wiki):*:*:/*", X["plan"]) and fits("urn:tkt:**", X / 527 / "design")


class TestSlices:
    def test_a_whole_slice_is_its_json(self):
        assert X[:].params == {"format": "json"}

    def test_a_slice_to_a_tool_is_that_action_with_no_args(self):
        assert X[:"compact"].params == {"tool": "compact"}

    def test_a_slice_from_a_name_reads_through_it(self):
        assert X["markdown.to_json":].params == {"pre": "markdown.to_json"}
        assert X["markdown.to_json":"compact"].params == {"pre": "markdown.to_json", "tool": "compact"}

    def test_a_lens_gives_both_sides(self):
        assert X[MD].params == {"pre": "markdown.to_json", "post": "markdown.from_json"}
        assert X[Lens("markdown.to_json")].params == {"pre": "markdown.to_json"}

    def test_a_lens_may_start_a_slice(self):
        assert X[MD:"compact"].params == {"pre": "markdown.to_json", "post": "markdown.from_json", "tool": "compact"}

    def test_a_path_or_child_key_never_reaches_the_slice(self):
        assert (X["foo:bar"].id, X["foo:bar"].params) == ("abc:foo", {"field": "bar"}) and X["plan"].params == {
            "at": "plan"
        }

    def test_a_slice_step_is_the_tools_args_as_a_dict(self):
        assert same(X[: "move" : {"n": 1}], X[:"move"](n=1))
        assert str(X[: "move" : {"n": 1}]) == "urn:tkt:ticket:abc;tool=move;n=1"

    def test_a_slice_step_is_the_tools_args_as_param_text(self):
        to = "urn:tkt:wiki:Notes"
        assert same(X[: "move" : "n=-1;to=" + to.replace(":", "%3A")], X[:"move"](n=-1, to=to))

    def test_empty_args_are_the_bare_tool(self):
        assert same(X[: "compact" : {}], X[:"compact"]) and same(X[:"compact":""], X[:"compact"])

    def test_the_read_side_is_kept_with_a_tool_and_its_args(self):
        assert X["markdown.to_json" : "move" : {"n": 1}].params == {"pre": "markdown.to_json", "tool": "move", "n": "1"}

    def test_a_union_takes_a_tool_and_its_args(self):
        both = (X | Ticket["def"])[: "move" : {"n": 1}]
        assert [str(u) for u in both] == ["urn:tkt:ticket:abc;tool=move;n=1", "urn:tkt:ticket:def;tool=move;n=1"]

    @undefined
    def test_args_with_no_tool_are_refused(self):
        with pytest.raises(TypeError):
            X[:: {"n": 1}]

    @undefined
    @pytest.mark.parametrize("key", OWN)
    def test_an_arg_named_like_the_urns_own_param_is_refused(self, key):
        assert X[: "move" : {"n": 1}].params["n"] == "1"
        with pytest.raises(TypeError):
            X[: "move" : {key: "x"}]
