# bots as units: which urns in a line the tkt account's bot owns
import pytest

from test_harness import harness  # noqa: F401

pytestmark = pytest.mark.unit

KINDS = {"ticket", "wiki", "src", "kanban"}


@pytest.fixture
def bots(harness):  # noqa: F811
    from libtkt import bots

    return bots


def owned(bots, line):
    return [str(u) for u in bots.owned(line, KINDS)]


class TestOwnedUrns:
    @pytest.mark.parametrize(
        "line, urn",
        [
            ("urn:tkt:ticket:20435bb456", "urn:tkt:ticket:20435bb456"),
            ("urn:tkt:wiki:agents/Home", "urn:tkt:wiki:agents/Home"),
            ("ticket:20435bb456", "urn:tkt:ticket:20435bb456"),
            ("tkt:wiki:agents/Home", "urn:tkt:wiki:agents/Home"),
        ],
    )
    def test_a_bare_ticket_or_wiki_urn_is_owned(self, bots, line, urn):
        assert owned(bots, line) == [urn]

    def test_one_among_other_words_is_owned(self, bots):
        assert owned(bots, "see (urn:tkt:ticket:abc123), please") == ["urn:tkt:ticket:abc123"]

    @pytest.mark.parametrize(
        "line",
        [
            "urn:tkt:ticket:abc123;bot=opus",
            "urn:tkt:wiki:agents/Home;bot=opus",
            "urn:tkt:ticket:abc123;bot=tkt",
            "urn:tkt:ticket:abc123;note=new;bot=opus",
        ],
    )
    def test_one_said_to_a_bot_is_not_owned(self, bots, line):
        assert owned(bots, line) == []

    @pytest.mark.parametrize("line", ["urn:tkt:ticket:abc123;view=irc", "urn:tkt:ticket:abc123;note=new"])
    def test_one_with_a_view_or_a_param_is_not_owned(self, bots, line):
        assert owned(bots, line) == []

    @pytest.mark.parametrize(
        "line", ["urn:tkt:kanban:default", "urn:tkt:src:git::src/libtkt/urn.py", "urn:tkt:irc:tkt"]
    )
    def test_one_of_another_kind_is_not_owned(self, bots, line):
        assert owned(bots, line) == []

    def test_a_line_with_no_urn_owns_nothing(self, bots):
        assert owned(bots, "ticket abc123 is done") == []

    def test_each_is_owned_once_in_order(self, bots):
        line = "urn:tkt:wiki:agents/Home urn:tkt:ticket:abc123 ticket:abc123"
        assert owned(bots, line) == ["urn:tkt:wiki:agents/Home", "urn:tkt:ticket:abc123"]

    def test_a_bare_one_beside_one_said_to_a_bot_is_still_owned(self, bots):
        assert owned(bots, "urn:tkt:ticket:abc123;bot=opus urn:tkt:ticket:def456") == ["urn:tkt:ticket:def456"]
