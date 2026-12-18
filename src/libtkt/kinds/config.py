"""The config kind: a value in the config in effect, by its dotted path."""

import json

from .. import config
from ..urn import Urn


class Config(Urn, kind="config"):
    """A value in the config in effect, urn:tkt:config:<path>: its dotted keys, a list's item picked by its name,
    as urn:tkt:config:plugins.planner.actions.ticket-clean.prompt."""

    noun_given = "config value"

    def value(self):
        """The value its path names; LookupError where a key or a name is not there."""
        found = config()
        for key in self.id.split("."):
            if isinstance(found, dict) and key in found:
                found = found[key]
            elif isinstance(found, list):
                found = next((x for x in found if isinstance(x, dict) and x.get("name") == key), None)
                if found is None:
                    raise LookupError("no %s in the config: %s" % (key, self.id))
            else:
                raise LookupError("no %s in the config: %s" % (key, self.id))
        return found

    def exists(self) -> bool:
        try:
            self.value()
        except LookupError:
            return False
        return True

    def resolve(self) -> str:
        found = self.value()
        return found if isinstance(found, str) else json.dumps(found, indent=2)

    @classmethod
    def lineage(cls) -> dict:
        """The config's top keys, all at the top."""
        return {key: None for key in config() or {}}
