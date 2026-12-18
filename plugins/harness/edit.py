"""Section edits: one section of a field's markdown made new by a tool, the rest of the field given as read-only
context, json both ways. The tool is asked {context, target, body} and answers {body}, for the target alone."""

import json
import re
from typing import Optional

from libtkt import config, markdown

LONGER, SHORTER = "longer", "shorter"


def _container(text: str) -> str:
    """A pattern for the container the text sits in: its fence with the same opening line, a json object or array; empty
    for plain text."""
    text = text.strip()
    fence = re.match(r"((`{3,}|~{3,})[^\n]*)\n", text)
    if fence and text.endswith(fence.group(2)):
        return r"^%s\n[\s\S]*\n%s$" % (re.escape(fence.group(1)), re.escape(fence.group(2)))
    for start, end in ("{}", "[]"):
        if text.startswith(start) and text.endswith(end):
            return r"^\%s[\s\S]*\%s$" % (start, end)
    return ""


def _heading(text: str, line: int) -> str:
    """The heading on that line of the text, as written."""
    return text.split("\n")[line].strip()


class SectionEdit:
    """The edit of one section of a field's text, at names it; with no at, the whole text is the target and there is
    no context. context is each other section's own text by its heading line, so the tool sees the field's shape."""

    def __init__(self, text: str, at: str = "", field: str = "the text"):
        self.text, self.at, self.field = text, at, field
        if not at:
            self.target, self.body, self.context = "", text, {}
            return
        span = markdown.section(text, at)
        if span is None:
            raise ValueError("no section %s" % at)
        found = markdown.headings(text)
        line = next(i for i, _, _, a in found if (i - 1 if a else i) == span[0])
        self.target, self.body = _heading(text, line), markdown.own(text, at)
        self.context = {
            _heading(text, i): markdown.own(text, name)
            for (i, _, _, _), name in zip(found, markdown.names(text))
            if i != line
        }

    @property
    def request(self) -> str:
        """What the tool is asked, as json."""
        return json.dumps({"context": self.context, "target": self.target, "body": self.body}, ensure_ascii=False)

    @classmethod
    def asked(cls, request: str) -> dict:
        """A request as a tool reads it back: its context, target and body."""
        return json.loads(request)

    @staticmethod
    def schema(body: str, rule: Optional[str] = None) -> dict:
        """The answer's schema: a body held to the rule against the target's current body, in the same container."""
        body = body.strip()
        value = {"type": "string", "minLength": 1}
        if rule == LONGER:
            value["minLength"] = len(body) + 1
        elif rule == SHORTER:
            value["maxLength"] = max(len(body) - 1, 1)
        if _container(body):
            value["pattern"] = _container(body)
        return {"type": "object", "properties": {"body": value}, "required": ["body"]}

    def run(self, tool) -> str:
        """The target's new body, as the tool makes it on the default agent; RuntimeError when there is nothing to work
        from or the tool gives nothing."""
        from .ail import AIL

        if not self.body.strip() and not any(v.strip() for v in self.context.values()):
            raise RuntimeError(
                "%s is empty, so there is nothing for %s to work from" % (self.at or self.field, tool.name)
            )
        value = tool.run(AIL(request=self.request, agent=config("agent") or "")).data
        if not isinstance(value, str) or not value.strip():
            raise RuntimeError("tool %s gave no value" % tool.name)
        return value.strip()
