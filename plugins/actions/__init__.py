"""actions' library, imported as from libtkt import actions: helpers over an action's record, as a plugin's tkt.json
gives it."""

from libtkt.schema import TicketSchema


class Record(dict):
    """An action's record, as a plugin's tkt.json gives it."""

    @property
    def steps(self) -> dict:
        """Its steps by name: its steps list, each with fields and a prompt, else the action itself as one step."""
        steps = self.get("steps")
        if isinstance(steps, list) and steps:
            return {s.get("name"): s for s in steps if isinstance(s, dict) and isinstance(s.get("name"), str)}
        return {None: self}

    def step_names(self, only=None) -> list:
        """Its steps, in order; only, when given, keeps those it names."""
        names = list(self.steps)
        if only:
            names = [n for n in names if n in only]
        if not names:
            raise ValueError("none of the steps %s is a step of %s" % (", ".join(only), self.get("name")))
        return names


def action_schema(fields):
    """A ticket schema for an action's fields: a list narrows a field to those of its choices, a string adds a field
    of text it describes, and anything else takes the field as the tracker has it."""
    ts = TicketSchema.load()
    known = [f for f, spec in fields.items() if not isinstance(spec, str)]
    schema = ts.json_schema(known)
    for f, spec in fields.items():
        if isinstance(spec, str):
            schema["properties"][f] = {"type": "string", "description": spec}
        elif isinstance(spec, list):
            prop = schema["properties"][f]
            prop["enum"] = [s for s in prop.get("enum", spec) if s in spec]
            if prop.get("default") not in prop["enum"]:
                prop.pop("default", None)
    return schema
