"""project's tools: reviews of the project as a whole, each filed as one ticket."""

from libtkt import mcp
from libtkt.harness.tools import PromptToTicket

TAG = "release-candidate"
# what leads every review's root ticket: the way back to the project, and the tickets that carry the tag
HEADER = (
    "Release review of [the project](/ext/tkt/plugin/project) · [%s tickets](/ext/tkt/plugin/report/by-tag#tag=%s)"
    % (TAG, TAG)
)


@PromptToTicket.declare(
    prompt=str(mcp.Urn.make("prompts", "tkt/project/release-review")),
    urn=["urn:tkt:plugin:project"],
    needs=["project/automation"],
    header=HEADER,
    tagged=[TAG],
    label="Release Review",
    icon="clipboard-check",
    hint="Review the release candidate; file what fails as one ticket",
)
def release_review(made):
    """A release candidate checked for leaked files, broken CI, bad doc links and loose ends, its failures filed as
    one review ticket."""
    if not made:
        return "Release review: nothing failed; no ticket filed."
    return "Release review: filed %s" % made[0]
