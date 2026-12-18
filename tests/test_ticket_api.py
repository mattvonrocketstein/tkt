"""Targets: plugins/ticket/__init__.py, the ticket data api's library: the rows ?ids= answers with, in the order asked,
each with its fields and open blockers, and the choice lists a ticket's detail json carries."""

import importlib
import json

import pytest

from test_harness import harness  # noqa: F401
from test_views import views  # noqa: F401

pytestmark = pytest.mark.unit

A = {
    "id": "aaaaaaaaaa",
    "title": "first",
    "status": "Open",
    "type": "Code_Defect",
    "severity": "Minor",
    "priority": "Low",
    "subsystem": "web",
    "foundin": "",
    "tags": "ui",
    "blockers": "bbbbbbbbbb cccccccccc",
}
B = {
    "id": "bbbbbbbbbb",
    "title": "second",
    "status": "Open",
    "type": "Feature_Request",
    "severity": "Severe",
    "priority": "High",
    "subsystem": "",
    "foundin": "",
    "tags": "",
    "blockers": "",
}
SETUP = "set status_choices {Open Closed}\nset type_choices {Code_Defect Feature_Request}"


@pytest.fixture
def ticket(views, harness, monkeypatch):  # noqa: F811
    """The plugin's library over a faked tkt sql: tickets a and b, b open, c closed, and fossil's ticket setup."""
    mod = importlib.import_module("libtkt.ticket")

    def sql(*args, stdin=None):
        q = args[-1]
        if "ticket-common" in q:
            return json.dumps([{"value": SETUP}])
        if "status <> 'Closed'" in q:
            return json.dumps([{"id": "bbbbbbbbbb", "title": "second"}])
        if "distinct status" in q:
            return json.dumps([{"v": "Open"}, {"v": "Review"}])
        if "distinct" in q:
            return "[]"
        return json.dumps([dict(B), dict(A)])

    monkeypatch.setattr(importlib.import_module("libtkt"), "tkt", sql)
    return mod


def test_ids_answers_the_tickets_in_the_order_asked_with_their_open_blockers(ticket):
    got = ticket.tickets(["aaaaaaaaaa", "bbbbbbbbbb"])
    assert [r["id"] for r in got] == ["aaaaaaaaaa", "bbbbbbbbbb"]
    assert got[0] == dict(A, blockers=[{"id": "bbbbbbbbbb", "title": "second"}])
    assert got[1]["blockers"] == []


def test_ids_that_are_not_hex_ask_nothing(ticket):
    assert ticket.tickets(["x'; drop", ""]) == []


def test_choices_are_the_setups_then_those_in_use_then_the_tickets_own(ticket):
    got = ticket.choices({"status": "Parked", "type": "Code_Defect"})
    assert got["status"] == ["Open", "Closed", "Review", "Parked"]
    assert got["type"] == ["Code_Defect", "Feature_Request"]
    assert set(got) == set(ticket.CHOICES)
