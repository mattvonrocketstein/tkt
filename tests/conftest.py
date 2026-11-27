# every test here is a unit test or an integration test, and one marked as neither or as both stops the run
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
LEVELS = {"unit", "integration"}


def pytest_collection_modifyitems(items):
    wrong = [
        item.nodeid
        for item in items
        if HERE in Path(item.path).resolve().parents and len(LEVELS & {mark.name for mark in item.iter_markers()}) != 1
    ]
    if wrong:
        raise pytest.UsageError(
            "each test is marked unit or integration, and only one of them:\n  " + "\n  ".join(wrong)
        )
