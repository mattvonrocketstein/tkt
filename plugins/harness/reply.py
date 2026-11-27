"""The reply a run makes."""

import dataclasses
from typing import Any

import libtkt

from . import brief, shown


@libtkt.dataclass(frozen=True)
class Reply:
    """What came of a run, only ever made whole: data, the output as unstructured text or a json value already valid,
    and metadata, as json, what made it, such as the aql or ail as run, or the tool that passed it on."""

    data: Any = None
    metadata: dict = dataclasses.field(default_factory=dict)

    def __repr__(self) -> str:
        data = (
            brief(self.data)
            if isinstance(self.data, str)
            else "{%s}" % ", ".join(self.data or {})
            if isinstance(self.data, dict)
            else self.data
        )
        return shown(type(self).__qualname__, data, metadata="[%s]" % ", ".join(self.metadata) if self.metadata else "")
