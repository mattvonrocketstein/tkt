"""hub/urn's tools: ones a urn names as tool=<name> to make a section's new body, asked as a SectionEdit."""

import os

from libtkt import harness
from libtkt.harness import AQL, SectionEdit
from libtkt.harness.edit import LONGER, SHORTER
from libtkt.urn import Ticket, Urn

PROMPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")
RESOURCES = Ticket["*"] | Urn["wiki"]["*"]
# a ticket's or wiki page's text, whole or any section of it
BODIES = RESOURCES | RESOURCES["*"]


def edited(rule: str):
    """The aql for a section edit held to the rule, its schema checked against the target's current body."""

    def aql(instruction):
        body = SectionEdit.asked(instruction.request)["body"]
        return AQL(retries=2, schema=SectionEdit.schema(body, rule), clean=["strip"], input=instruction.request)

    return aql


def prompt(name: str) -> str:
    """The text of hub's prompts/<name>.md."""
    with open(os.path.join(PROMPTS, name + ".md"), encoding="utf-8") as f:
        return f.read()


@harness.Tool.declare(
    prompt=prompt("elab"), aql=edited(LONGER), urn=BODIES, label="Elaborate", icon="wand", tags=["content"]
)
def elaborate(reply):
    """A section's body elaborated from itself and its field: longer, what it implies spelled out, no fact added or lost."""
    return reply.data.get("body")


@harness.Tool.declare(
    prompt=prompt("compact"),
    aql=edited(SHORTER),
    urn=BODIES | Ticket["*"]["@title"],
    label="Compact",
    icon="fold",
    tags=["content"],
)
def compact(reply):
    """A section's body compressed without loss: shorter, every fact and reference kept, its form kept."""
    return reply.data.get("body")
