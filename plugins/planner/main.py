"""planner: the points of a ticket, found by the microscope tool and kept in its microscope_data field."""

import sys
from typing import Annotated

try:
    from libtkt import Plugin, die
    from libtkt.harness import AQL
    from libtkt.planner import tools
except ImportError as e:
    sys.exit("planner: needs libtkt (%s, under %s); use the omnibus tkt" % (e, sys.executable))

plugin = Plugin(
    __file__, "microscope, research and critique: where a ticket meets the code and pages, and answers with evidence"
)


@plugin.command
def microscope(
    id,
    *,
    agent: Annotated[str, "-a", "the agent of the config that runs the tool"] = "",
    dry: Annotated[bool, "say what would change, and change nothing"] = False,
):
    """Write a ticket's microscope_data field: keep the records there that fit the schema, ask the microscope tool for
    them again and any missing, and replace each passage elsewhere that only records one with a hint pointing there."""
    try:
        return tools.tend(id, agent=agent, write=not dry)
    except AQL.Exception as e:
        die("the microscope tool gave no valid points: %s" % e)
    except (ValueError, RuntimeError) as e:
        die(str(e))


@plugin.command
def research(
    urn,
    *,
    ask: Annotated[str, "-q", "the question, when the urn's text does not ask one"] = "",
    agent: Annotated[str, "-a", "the agent of the config that runs the tool"] = "",
    concept: Annotated[bool, "research the concept it names, from the web, not the topic in the project"] = False,
    json: Annotated[bool, "give the research as json data, with the source and the refs read"] = False,
):
    """Research anything a urn names, a ticket, a page or a section of one, with every urn its text names read in: as
    a topic of the project, from its files, or with concept as a concept, from the web; print the answer as
    markdown."""
    tool = tools.research_concept if concept else tools.research_topic
    try:
        out = tools.research(urn, ask=ask, agent=agent, tool=tool)
    except AQL.Exception as e:
        die("%s gave no valid answer: %s" % (tool.name, e))
    except (ValueError, RuntimeError) as e:
        die(str(e))
    return out if json else tools.research_markdown(out["data"])


@plugin.command
def critique(
    urn,
    *,
    ask: Annotated[str, "-q", "what to judge, when the urn's text does not say"] = "",
    agent: Annotated[str, "-a", "the agent of the config that runs the tool"] = "",
    json: Annotated[bool, "give the critique as json data, with the source and the refs read"] = False,
):
    """Judge what anything a urn names proposes or points at, a dependency, design or claim, as research does, and
    print the verdict and its evidence as markdown."""
    try:
        out = tools.research(urn, ask=ask, agent=agent, tool=tools.critic)
    except AQL.Exception as e:
        die("the critic gave no valid verdict: %s" % e)
    except (ValueError, RuntimeError) as e:
        die(str(e))
    return out if json else tools.critique_markdown(out["data"])


if __name__ == "__main__":
    plugin.main()
