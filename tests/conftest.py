# every test here is a unit, integration or system test, and one marked as none or as two stops the run
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
LEVELS = {"unit", "integration", "system"}
# a tracker server on this machine, as a developer's own on 3333, is never what a test reaches
os.environ["TKT_URL"] = "http://127.0.0.1:9"
# the tkt under test by platform; an explicit TKT_CMD wins over either, as when CI names a downloaded binary
PLATFORMS = {"omnibus": f"sh {HERE.parent / 'omni' / 'tkt'}", "slim": ""}


def pytest_addoption(parser):
    parser.addoption(
        "--platform",
        choices=sorted(PLATFORMS),
        default=os.environ.get("TKT_PLATFORM", "omnibus"),
        help="the tkt under test: omnibus (omni/tkt) or slim (this checkout's script); default $TKT_PLATFORM or omnibus",
    )


def pytest_configure(config):
    platform = config.getoption("--platform")
    if os.environ.get("TKT_CMD"):
        platform = "custom"
    elif platform == "omnibus" and not (HERE.parent / "omni" / "tkt").exists():
        raise pytest.UsageError("platform omnibus needs omni/tkt; run make build, or pass --platform=slim")
    elif PLATFORMS[platform]:
        os.environ["TKT_CMD"] = PLATFORMS[platform]
    config.stash[PLATFORM_KEY] = platform


PLATFORM_KEY = pytest.StashKey[str]()


def pytest_report_header(config):
    return f"tkt platform: {config.stash[PLATFORM_KEY]} ({os.environ.get('TKT_CMD') or 'the checkout script'})"


@pytest.fixture
def tkt_platform(request):
    """The platform under test: omnibus, slim, or custom for a TKT_CMD of the caller's."""
    return request.config.stash[PLATFORM_KEY]


def _docker(*args, timeout=60):
    """A docker command's output lines; none when docker fails or hangs, so cleanup never fails the run."""
    try:
        done = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return done.stdout.splitlines() if done.returncode == 0 else []


def _mine(path, base):
    return bool(path) and os.path.realpath(path).startswith(base + os.sep)


@pytest.fixture(scope="module", autouse=True)
def no_docker_stacks_left(tmp_path_factory):
    """After each module, every compose stack and network of a tracker under this run's own temp folder is taken down,
    so a long run never fills docker's address pools; another run's lives under its own temp folder and is never touched."""
    yield
    take_down(tmp_path_factory.getbasetemp())


def take_down(folder):
    """Every compose stack and tracker network of a tracker under the folder, taken down; nothing without docker."""
    if not shutil.which("docker"):
        return
    base = os.path.realpath(folder)
    projects = set()
    for line in _docker(
        "ps",
        "-a",
        "--filter",
        "label=com.docker.compose.project",
        "--format",
        '{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.project.working_dir"}}',
    ):
        project, _, folder = line.partition("\t")
        if _mine(folder, base):
            projects.add(project)
    for project in sorted(projects):
        _docker("compose", "-p", project, "down", "--remove-orphans", "--timeout", "5", timeout=120)
    for line in _docker("network", "ls", "--filter", "label=tkt.db", "--format", '{{.Name}}\t{{.Label "tkt.db"}}'):
        name, _, db = line.partition("\t")
        if _mine(db, base):
            _docker("network", "rm", name)


def pytest_collection_modifyitems(config, items):
    if config.stash[PLATFORM_KEY] != "slim":
        skip = pytest.mark.skip(reason="a slim-platform test; the platform is %s" % config.stash[PLATFORM_KEY])
        for item in items:
            if item.get_closest_marker("slim"):
                item.add_marker(skip)
    wrong = [
        item.nodeid
        for item in items
        if HERE in Path(item.path).resolve().parents and len(LEVELS & {mark.name for mark in item.iter_markers()}) != 1
    ]
    if wrong:
        raise pytest.UsageError(
            "each test is marked unit, integration or system, and only one of them:\n  " + "\n  ".join(wrong)
        )
