"""The judge concern, urn:tkt:plugin:planner/judge: a classifier of markdown, whose verdict says on each axis
whether the advice it holds is still worth following; see its roles/judge.md."""

# each axis of the verdict, by its key, with the question it answers
AXES = {
    "correct": "is what it says true of the system as it stands",
    "applicable": "does it bear on the work it is given for",
    "timely": "does it still hold now, rather than for a moment past",
    "superseded": "has later advice, code or a decision replaced it",
}


def verdict_schema() -> dict:
    """The role's output as an aql schema: a boolean per axis, each with a one-line why."""
    props = {k: {"type": "boolean", "description": q} for k, q in AXES.items()}
    props["why"] = {
        "type": "object",
        "properties": {k: {"type": "string", "description": "one line on the %s verdict" % k} for k in AXES},
        "description": "the reason for each axis",
    }
    return {"type": "object", "title": "Judge", "properties": props, "required": list(AXES)}
