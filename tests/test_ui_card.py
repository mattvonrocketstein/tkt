"""libtkt.ui's cards: the fold control names what a click on it will do."""

import pytest

from libtkt import ui

pytestmark = pytest.mark.unit


def fold(html):
    return html.split('class="tkt-fold" aria-label="', 1)[1].split('"', 1)[0]


def test_an_open_card_offers_to_collapse():
    assert fold(ui.card("Metadata", "<p>x</p>", kind="tkt-card-metadata", controls=True)) == "Collapse"


def test_a_card_that_starts_folded_offers_to_expand():
    html = ui.card("Metadata", "<p>x</p>", kind="tkt-card-metadata tkt-collapsed", controls=True)
    assert 'class="tkt-card tkt-card-metadata tkt-collapsed"' in html and fold(html) == "Expand"
