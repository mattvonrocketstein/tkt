"""The user-story role made a tool, which renders one user story as markdown."""

from libtkt import harness, mcp
from libtkt.harness import AQL

from . import drop_nulls, line

__all__ = ["USER_STORY", "story_markdown", "user_story"]

USER_STORY = {
    "type": "object",
    "title": "UserStory",
    "required": ["summary", "as_a", "i_want_to", "so_that", "scenario", "given", "when", "then"],
    "properties": {
        "summary": line("a short title saying how value reaches the persona"),
        "as_a": line("the user by name if known, else persona, else role"),
        "i_want_to": line("the action the user takes"),
        "so_that": line("the outcome the user gets"),
        "scenario": line("one scenario whose actor is the as_a user"),
        "given": {"type": "array", "minItems": 1, "items": line("a precondition"), "description": "the preconditions"},
        "when": line("the one trigger, matching i_want_to"),
        "then": line("the one outcome, matching so_that"),
        "assumptions": {"type": "array", "items": line("an inferred detail"), "description": "what was inferred"},
        "split": line("why one When or Then is not enough, when it is not"),
    },
}


def story_markdown(s: dict) -> str:
    """A user story as the markdown of the user-story template."""
    given = ["- **Given**: %s" % s["given"][0]] + ["- **and Given**: %s" % g for g in s["given"][1:]]
    out = [
        "### User Story: %s" % s["summary"],
        "",
        "#### Use Case:",
        "- **As a** %s," % s["as_a"],
        "- **I want to** %s," % s["i_want_to"],
        "- **so that** %s." % s["so_that"],
        "",
        "#### Acceptance Criteria:",
        "- **Scenario**: %s" % s["scenario"],
        *given,
        "- **When**: %s" % s["when"],
        "- **Then**: %s" % s["then"],
    ]
    if s.get("split"):
        out += ["", "**Split signal**: %s" % s["split"]]
    if s.get("assumptions"):
        out += ["", "#### Assumptions:"] + ["- %s" % a for a in s["assumptions"]]
    return "\n".join(out)


@harness.Tool.declare(
    prompt=str(mcp.Urn.make("prompts", "roles/planner/user-story")), aql=AQL(retries=2, schema=USER_STORY)
)
def user_story(reply):
    """One user story, As-a / I-want / So-that with one Given-When-Then scenario, for the ticket or ask it is given,
    as markdown."""
    return story_markdown(drop_nulls(reply.data))
