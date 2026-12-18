# harness's uvx/aql.py as units: what its log says while an agent command runs, with the packages only uv gives it stubbed
import asyncio
import importlib.util
import re
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.unit

SCRIPT = Path(__file__).resolve().parent.parent / "plugins" / "harness" / "uvx" / "aql.py"
STUBS = (
    "datamodel_code_generator",
    "datamodel_code_generator.format",
    "pydantic",
    "pydantic_ai",
    "pydantic_ai.messages",
    "pydantic_ai.models",
    "pydantic_ai.models.function",
)


@pytest.fixture
def aql(monkeypatch, capsys):
    for name in STUBS:
        monkeypatch.setitem(sys.modules, name, MagicMock())
    sys.modules["pydantic"].BaseModel = object
    spec = importlib.util.spec_from_file_location("aql_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.LOG, "handlers", [module._handler])
    monkeypatch.setattr(module, "WAITING_FIRST", 0.1)
    return module


def logged(aql, capsys, script, timeout=10):
    """The stderr lines of a shell command run as an agent command is, and whether it ended in time."""
    aql._handler.stream = sys.stderr

    async def run():
        heard = aql.Heard(1)
        proc, head = await aql.spawned(["bash", "-c", script], None)
        talk = asyncio.ensure_future(aql.talked(proc, b"", heard, head))
        await aql.waited(talk, heard, timeout)
        done = talk.done()
        if not done:
            proc.kill()
        await talk
        return done

    done = asyncio.run(run())
    return capsys.readouterr().err.splitlines(), done


def events(lines):
    return [m.group(1) for m in (re.search(r"tkt\.uvx\.aql: ([a-z, ]+?) \{", line) for line in lines) if m]


def test_no_line_lands_inside_one_the_command_has_not_finished(aql, capsys):
    lines, _ = logged(aql, capsys, """printf '{"a": "x' >&2; sleep 0.5; printf 'y"}\\n' >&2""")
    assert '{"a": "xy"}' in lines
    assert events(lines) == ["first output"]


def test_a_command_quiet_from_the_start_is_said_to_have_no_output_until_its_first(aql, capsys):
    lines, _ = logged(aql, capsys, "sleep 0.4; echo one >&2; sleep 0.4")
    said = events(lines)
    first = said.index("first output")
    assert first and set(said[:first]) == {"waiting, no output yet"}
    assert said[first + 1 :] and set(said[first + 1 :]) == {"waiting"}


def test_the_wait_ends_at_the_timeout(aql, capsys):
    _, done = logged(aql, capsys, "exec sleep 5", timeout=0.3)
    assert done is False
