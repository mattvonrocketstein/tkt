"""Targets: libtkt.pages, the request handling of the process that serves plugin pages, with no socket: which page a
path is for, the environment the page runs in, the run in a forked child, and what is watched for change; unit."""

import json
import os
import socket
import time

import pytest

import libtkt
from libtkt import pages

pytestmark = [pytest.mark.unit, pytest.mark.skipif(not hasattr(os, "fork"), reason="the pages run in forked children")]

# a page that answers with what it was run with, as a program fossil runs would print it
ECHO = (
    "import json, os, sys\n"
    "import libtkt\n"
    "seen = getattr(libtkt, 'marked_by_a_page', None)\n"
    "libtkt.marked_by_a_page = 'yes'\n"
    "os.environ['SET_BY_A_PAGE'] = 'yes'\n"
    "body = sys.stdin.buffer.read()\n"
    "facts = {'env': dict(os.environ), 'body': len(body), 'tail': body[-8:].decode(), 'argv': sys.argv,\n"
    "         'path0': sys.path[0], 'file': __file__, 'name': __name__, 'prog': libtkt.PROG, 'seen': seen}\n"
    "sys.stdout.write('Status: 200 OK\\r\\nContent-Type: application/json\\r\\n\\r\\n' + json.dumps(facts))\n"
)


def tree(root, files):
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content if isinstance(content, str) else json.dumps(content))
    return root


def listed(root, *plugins, homes=("home",)):
    """A plugin listing as tkt gives it, for plugins named as a name alone or with what the listing says of them."""
    rows = []
    for plugin in plugins:
        name, more = (plugin, {}) if isinstance(plugin, str) else plugin
        folder = root / homes[0] / name
        web = next((str(folder / f) for f in ("web.sh", "web.py") if (folder / f).is_file()), None)
        row = {"name": name, "dir": str(folder), "enabled": True, "core": False, "entries": {"web": web} if web else {}}
        rows.append({**row, **more})
    return {"homes": [str(root / h) for h in homes], "plugins": rows}


def ran(page, env, body=b""):
    """The page run for one request: its exit status and everything it wrote."""
    reader, writer = os.pipe()
    pid = pages.run(page, env, body, writer)
    os.close(writer)
    out = b""
    while chunk := os.read(reader, 65536):
        out += chunk
    os.close(reader)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), out


def facts(out):
    head, _, body = out.partition(b"\r\n\r\n")
    assert head == b"Status: 200 OK\r\nContent-Type: application/json"
    return json.loads(body)


class TestRouted:
    """Which requests are a python page's, chosen as tkt's own handler chooses."""

    FILES = {
        "home/p/web.py": "",
        "home/p/tkt.json": {},
        "home/p/web/p.css": "",
        "home/p/web/js/p.js": "",
        "home/p/tkt.schema.json": {},
        "home/p/side/tkt.json": {},
        "home/p/side/web.py": "",
        "home/p/side/web/side.js": "",
        "home/p/quiet/tkt.json": {},
        "home/p/loose/web.py": "",
        "home/sh/web.sh": "",
        "home/cli/main.py": "",
    }

    @pytest.fixture
    def listing(self, tmp_path):
        tree(tmp_path, self.FILES)
        return listed(tmp_path, "p", "sh", "cli")

    def page(self, tmp_path, entry, mount, rest):
        return pages.Page(str(tmp_path / "home" / entry), mount, rest)

    @pytest.mark.parametrize(
        "path, rest",
        [
            ("/plugin/p", ""),
            ("/plugin/p/", ""),
            ("/plugin/p/a", "/a"),
            ("/plugin/p/a/b/", "/a/b/"),
            ("/plugin/p/x.css", "/x.css"),
        ],
    )
    def test_a_path_under_a_plugin_is_its_pages_with_the_rest_as_the_pages_own_path(
        self, tmp_path, listing, path, rest
    ):
        assert pages.routed(path, listing) == self.page(tmp_path, "p/web.py", "/plugin/p", rest)

    @pytest.mark.parametrize("path, rest", [("/plugin/p/web.py", ""), ("/plugin/p/web.py/a", "/a")])
    def test_the_entrys_own_name_at_the_front_of_the_path_is_dropped(self, tmp_path, listing, path, rest):
        assert pages.routed(path, listing) == self.page(tmp_path, "p/web.py", "/plugin/p", rest)

    @pytest.mark.parametrize(
        "path, rest", [("/plugin/p/side", "/"), ("/plugin/p/side/", "/"), ("/plugin/p/side/a/b", "/a/b")]
    )
    def test_a_concern_with_a_page_of_its_own_answers_under_its_name(self, tmp_path, listing, path, rest):
        assert pages.routed(path, listing) == self.page(tmp_path, "p/side/web.py", "/plugin/p/side", rest)

    @pytest.mark.parametrize("path, rest", [("/plugin/p/quiet", "/quiet"), ("/plugin/p/loose", "/loose")])
    def test_a_folder_that_is_no_concern_with_a_page_is_the_plugins_pages_path(self, tmp_path, listing, path, rest):
        assert pages.routed(path, listing) == self.page(tmp_path, "p/web.py", "/plugin/p", rest)

    @pytest.mark.parametrize(
        "path, file",
        [
            ("/plugin/p/p.css", "p/web/p.css"),
            ("/plugin/p/js/p.js", "p/web/js/p.js"),
            ("/plugin/p/tkt.schema.json", "p/tkt.schema.json"),
            ("/plugin/p/side/side.js", "p/side/web/side.js"),
        ],
    )
    def test_a_file_the_plugin_serves_is_that_file_and_no_pages(self, tmp_path, listing, path, file):
        assert pages.routed(path, listing) == pages.File(str(tmp_path / "home" / file))

    @pytest.mark.parametrize(
        "path",
        [
            "/plugin/sh",
            "/plugin/cli",
            "/plugin/gone",
            "/plugin/tkt",
            "/plugin/",
            "/plugin/P",
            "/plugin/p/../sh",
            "/plugin/p/./a",
            "/plugin/p//a",
            "/parents",
            "/plugins/p",
            "",
        ],
    )
    def test_these_are_left_to_tkt(self, listing, path):
        assert pages.routed(path, listing) is None

    def test_a_plugin_turned_off_or_without_a_folder_is_left_to_tkt(self, tmp_path):
        tree(tmp_path, self.FILES)
        assert pages.routed("/plugin/p", listed(tmp_path, ("p", {"enabled": False}))) is None
        assert pages.routed("/plugin/p", listed(tmp_path, ("p", {"dir": None}))) is None
        assert pages.routed("/plugin/p", {}) is None

    def test_a_file_in_any_folder_searched_counts_as_the_plugins(self, tmp_path):
        tree(tmp_path, {**self.FILES, "far/p/web/far.css": "", "far/p/web/p.css": "the farther copy"})
        listing = listed(tmp_path, "p", homes=("home", "far"))
        assert pages.routed("/plugin/p/far.css", listing) == pages.File(str(tmp_path / "far/p/web/far.css"))
        assert pages.routed("/plugin/p/p.css", listing) == pages.File(str(tmp_path / "home/p/web/p.css"))

    def test_a_file_of_a_plugin_turned_off_is_left_to_tkt(self, tmp_path):
        tree(tmp_path, self.FILES)
        assert pages.routed("/plugin/p/p.css", listed(tmp_path, ("p", {"enabled": False}))) is None


class TestSent:
    """A file is sent as tkt's own handler sends one: tagged, typed by its name, and bodiless when unchanged."""

    def tag(self, path):
        found = path.stat()
        return '"%d-%d-%d"' % (found.st_ino, found.st_size, int(found.st_mtime))

    @pytest.mark.parametrize(
        "name, kind",
        [
            ("a.css", "text/css; charset=utf-8"),
            ("a.js", "text/javascript; charset=utf-8"),
            ("a.svg", "image/svg+xml"),
            ("a.png", "image/png"),
            ("a.jpeg", "image/jpeg"),
            ("a.json", "application/json"),
            ("a.html", "text/html; charset=utf-8"),
            ("a.md", "text/plain; charset=utf-8"),
            ("a.woff2", "application/octet-stream"),
            ("a.CSS", "application/octet-stream"),
            ("plain", "application/octet-stream"),
        ],
    )
    def test_the_file_goes_whole_with_its_tag_and_the_type_its_name_gives(self, tmp_path, name, kind):
        path = tmp_path / name
        path.write_bytes(b"\x00\xffbytes as they are\r\n")
        want = ("ETag: %s\r\nContent-Type: %s\r\n\r\n" % (self.tag(path), kind)).encode()
        assert pages.sent(pages.File(str(path)), {}) == want + b"\x00\xffbytes as they are\r\n"

    def test_a_browser_that_has_this_very_file_is_told_so_and_sent_no_bytes(self, tmp_path):
        path = tmp_path / "a.css"
        path.write_text("a{}")
        tag = self.tag(path)
        got = pages.sent(pages.File(str(path)), {"HTTP_IF_NONE_MATCH": tag})
        assert got == ("Status: 304 Not Modified\r\nETag: %s\r\n\r\n" % tag).encode()
        assert b"a{}" in pages.sent(pages.File(str(path)), {"HTTP_IF_NONE_MATCH": '"some-other-tag"'})


class TestPreload:
    """What the pages import is loaded ahead, but for what would keep this process's environment for its own."""

    def test_the_imports_at_the_top_of_a_page_are_named_with_what_they_take(self, tmp_path):
        source = (
            "import json, os.path\n"
            "from html import escape as esc\n"
            "from libtkt import ui, views\n"
            "from . import beside\n"
            "def later():\n"
            "    import inside_a_function\n"
        )
        entry = tree(tmp_path, {"web.py": source}) / "web.py"
        assert pages.imports(str(entry)) == [
            "json",
            "os.path",
            "html",
            "html.escape",
            "libtkt",
            "libtkt.ui",
            "libtkt.views",
        ]
        assert pages.imports(str(tree(tmp_path, {"bad.py": "def broken(:\n"}) / "bad.py")) == []

    @pytest.mark.parametrize(
        "source, reads",
        [
            ("import os\nNAME = os.environ.get('X')\n", True),
            ("import os\nNAME = os.getenv('X')\n", True),
            ("from os import environ\nclass C:\n    NAME = environ['X']\n", True),
            ("import os\nclass C:\n    NAME = os.environ['X']\n", True),
            ("import os\nif True:\n    NAME = os.environ.get('X')\n", True),
            ("import os\ndef f():\n    return os.environ.get('X')\n", False),
            ("import os\nf = lambda: os.environ\n", False),
            ("x = 1\n", False),
            ("def broken(:\n", True),
        ],
    )
    def test_a_module_that_reads_the_environment_outside_a_function_is_told_apart(self, tmp_path, source, reads):
        assert pages.reads_environment(str(tree(tmp_path, {"m.py": source}) / "m.py")) is reads

    def test_what_python_itself_gives_is_loaded_and_what_is_beside_the_page_is_not(self, tmp_path, monkeypatch):
        tree(tmp_path, {"home/p/web.py": "import colorsys\nimport beside_this_page\nimport not_installed_anywhere\n"})
        tree(tmp_path, {"home/p/beside_this_page.py": "X = 1\n"})
        monkeypatch.delitem(pages.sys.modules, "colorsys", raising=False)
        assert pages.preloaded([str(tmp_path / "home/p/web.py")]) == ["colorsys"]
        assert "colorsys" in pages.sys.modules and "beside_this_page" not in pages.sys.modules

    def test_a_module_put_back_is_gone_from_its_package_too_so_a_page_loads_it_afresh(self, tmp_path, monkeypatch):
        package = tree(
            tmp_path,
            {
                "libtkt_like/__init__.py": "",
                "libtkt_like/steady.py": "X = 1\n",
                "libtkt_like/moody.py": "import os\nNAME = os.environ.get('TKT_PLUGIN_NAME')\n",
                "web.py": "from libtkt_like import moody, steady\n",
            },
        )
        monkeypatch.syspath_prepend(str(package))
        monkeypatch.setattr(pages.libtkt, "__file__", str(package / "libtkt_like" / "__init__.py"))
        monkeypatch.setattr(pages.sys, "stdlib_module_names", {*pages.sys.stdlib_module_names, "libtkt_like"})
        try:
            assert pages.preloaded([str(package / "web.py")]) == ["libtkt_like", "libtkt_like.steady"]
            loaded = pages.sys.modules["libtkt_like"]
            assert "libtkt_like.moody" not in pages.sys.modules and not hasattr(loaded, "moody")
            assert loaded.steady.X == 1
        finally:
            for name in [n for n in pages.sys.modules if n.startswith("libtkt_like")]:
                del pages.sys.modules[name]


class TestEnvironment:
    """The environment a page is run in: the process's own, then the request's, then what tkt tells an entry."""

    OWN = {
        "PATH": "/own/bin",
        "HOME": "/own/home",
        "USER": "owner",
        "TKT_DB": "/t/tracker.fossil",
        "TKT_SELF": "/t/tkt",
    }
    GIVEN = {
        "PATH": "/usr/bin",
        "HOME": "/",
        "PWD": "/somewhere",
        "SHLVL": "1",
        "_": "/usr/bin/env",
        "SCRIPT_NAME": "/ext/tkt",
        "PATH_INFO": "/plugin/p/a",
        "REQUEST_METHOD": "GET",
        "FOSSIL_USER": "ada",
        "FOSSIL_CAPABILITIES": "s",
        "HTTP_REFERER": "http://h/x",
        "GATEWAY_INTERFACE": "CGI/1.1",
    }

    def env(self, tmp_path, entry="home/p/web.py", mount="/plugin/p", rest="/a", given=None, files=None):
        tree(tmp_path, files or {"home/p/web.py": "", "home/p/tkt.json": {}})
        page = pages.Page(str(tmp_path / entry), mount, rest)
        return pages.environment(page, self.GIVEN if given is None else given, self.OWN)

    def test_the_request_is_seen_as_fossil_gave_it_with_the_address_moved_to_the_page(self, tmp_path):
        env = self.env(tmp_path)
        assert (env["SCRIPT_NAME"], env["PATH_INFO"]) == ("/ext/tkt/plugin/p", "/a")
        assert (env["REQUEST_METHOD"], env["FOSSIL_CAPABILITIES"], env["HTTP_REFERER"]) == ("GET", "s", "http://h/x")
        assert env["GATEWAY_INTERFACE"] == "CGI/1.0"

    def test_the_forwarders_own_shell_gives_nothing_and_the_process_keeps_its_own(self, tmp_path):
        env = self.env(tmp_path)
        assert (env["PATH"], env["HOME"], env["TKT_DB"], env["TKT_SELF"]) == (
            "/own/bin",
            "/own/home",
            "/t/tracker.fossil",
            "/t/tkt",
        )
        assert not {"PWD", "SHLVL", "_"} & set(env)

    def test_the_user_is_the_one_fossil_names_else_the_processs_own(self, tmp_path):
        assert self.env(tmp_path)["USER"] == "ada"
        assert self.env(tmp_path, given={"REMOTE_USER": "bob"})["USER"] == "bob"
        assert self.env(tmp_path, given={})["USER"] == "owner"

    def test_the_entry_is_told_its_plugin(self, tmp_path):
        env = self.env(tmp_path)
        assert (env["TKT_PLUGIN_NAME"], env["TKT_PLUGIN_DIR"], env["TKT_CONCERN"]) == (
            "p",
            str(tmp_path / "home/p"),
            "",
        )
        assert env["TKT_PLUGIN_URL"] == "/ext/tkt/plugin/p"

    def test_a_concerns_entry_runs_as_its_plugins(self, tmp_path):
        files = {"home/p/tkt.json": {}, "home/p/side/tkt.json": {}, "home/p/side/web.py": ""}
        env = self.env(tmp_path, "home/p/side/web.py", "/plugin/p/side", "/", files=files)
        assert (env["TKT_PLUGIN_NAME"], env["TKT_PLUGIN_DIR"], env["TKT_CONCERN"]) == (
            "p",
            str(tmp_path / "home/p"),
            "side",
        )
        assert (env["SCRIPT_NAME"], env["PATH_INFO"], env["TKT_PLUGIN_URL"]) == (
            "/ext/tkt/plugin/p/side",
            "/",
            "/ext/tkt/plugin/p",
        )

    def test_the_processs_own_environment_is_left_as_it_was(self, tmp_path):
        own = dict(self.OWN)
        self.env(tmp_path)
        assert self.OWN == own


class TestRun:
    """A page is run in a child of the process, as a program of its own would be, and leaves the process untouched."""

    @pytest.fixture
    def page(self, tmp_path):
        tree(tmp_path, {"home/p/web.py": ECHO})
        return pages.Page(str(tmp_path / "home/p/web.py"), "/plugin/p", "")

    def test_the_page_runs_as_a_program_with_the_environment_given_and_nothing_else(self, page):
        status, out = ran(page, {"ONLY": "this", "TKT_PLUGIN_NAME": "p"})
        got = facts(out)
        assert status == 0
        assert got["env"] == {"ONLY": "this", "TKT_PLUGIN_NAME": "p", "SET_BY_A_PAGE": "yes"}
        assert (got["argv"], got["file"], got["name"]) == ([page.entry], page.entry, "__main__")
        assert got["path0"] == os.path.dirname(page.entry) and got["prog"] == "p"

    @pytest.mark.parametrize("size", [0, 5, pages.PIPED, pages.PIPED + 1, 300000])
    def test_the_body_is_the_pages_input_whatever_its_length(self, page, size):
        body = (b"x" * size)[: max(size - 8, 0)] + b"the-end!"[: min(size, 8)]
        got = facts(ran(page, {}, body)[1])
        assert got["body"] == size and got["tail"] == body[-8:].decode()

    @pytest.mark.parametrize("length", [0, 11, 20000])
    def test_a_body_taken_from_a_socket_reaches_the_page_through_something_that_is_no_socket(self, tmp_path, length):
        source = (
            "import os, stat, sys\n"
            "body = sys.stdin.buffer.read()\n"
            "print(stat.S_ISSOCK(os.fstat(0).st_mode), len(body), body[-3:].decode(), end='')\n"
        )
        tree(tmp_path, {"home/p/web.py": source})
        page = pages.Page(str(tmp_path / "home/p/web.py"), "/plugin/p", "")
        near, far = socket.socketpair()
        reader, writer = os.pipe()
        pid = pages.run(page, {"CONTENT_LENGTH": str(length)}, near.fileno(), writer)
        os.close(writer)
        near.close()
        far.sendall(b"x" * max(length - 3, 0) + b"end"[: min(length, 3)] + b"more than the request said")
        assert os.read(reader, 100).decode() == "False %d %s" % (length, "end" if length else "")
        os.waitpid(pid, 0)
        far.close()

    def test_nothing_a_page_does_reaches_the_process_or_the_next_page(self, page):
        before = dict(os.environ)
        assert facts(ran(page, {})[1])["seen"] is None
        assert facts(ran(page, {})[1])["seen"] is None
        assert dict(os.environ) == before and not hasattr(libtkt, "marked_by_a_page")
        assert libtkt.PROG != "p" or os.environ.get("TKT_PLUGIN_NAME") == "p"

    def test_several_pages_run_at_once(self, tmp_path):
        tree(tmp_path, {"home/slow/web.py": "import sys, time\ntime.sleep(0.4)\nsys.stdout.write('done')\n"})
        page = pages.Page(str(tmp_path / "home/slow/web.py"), "/plugin/slow", "")
        began = time.monotonic()
        running = []
        for _ in range(6):
            reader, writer = os.pipe()
            running.append((pages.run(page, {}, b"", writer), reader))
            os.close(writer)
        for pid, reader in running:
            assert os.read(reader, 100) == b"done"
            os.close(reader)
            os.waitpid(pid, 0)
        assert time.monotonic() - began < 1.5

    @pytest.mark.parametrize(
        "source, status, wrote",
        [
            ("import sys\nsys.stdout.write('part')\nsys.exit(3)\n", 3, b"part"),
            ("import sys\nsys.exit()\n", 0, b""),
            ("import sys\nsys.exit('a message')\n", 1, b""),
            ("import sys\nsys.stdout.write('part')\nraise ValueError('broken')\n", 1, b"part"),
            ("this is not python\n", 1, b""),
        ],
        ids=["exit 3", "exit", "exit with a message", "raises", "does not parse"],
    )
    def test_a_page_that_stops_early_ends_its_child_alone(self, tmp_path, source, status, wrote):
        tree(tmp_path, {"home/p/web.py": source})
        assert ran(pages.Page(str(tmp_path / "home/p/web.py"), "/plugin/p", ""), {}) == (status, wrote)

    def test_a_page_sees_its_own_file_as_it_is_now(self, tmp_path):
        entry = tree(tmp_path, {"home/p/web.py": "print('one', end='')\n"}) / "home/p/web.py"
        page = pages.Page(str(entry), "/plugin/p", "")
        assert ran(page, {})[1] == b"one"
        entry.write_text("print('two', end='')\n")
        assert ran(page, {})[1] == b"two"

    def test_a_page_imports_the_modules_beside_it_as_they_are_now(self, tmp_path):
        tree(tmp_path, {"home/p/web.py": "import beside_a_page\nprint(beside_a_page.SAYS, end='')\n"})
        beside = tree(tmp_path, {"home/p/beside_a_page.py": "SAYS = 'one'\n"}) / "home/p/beside_a_page.py"
        page = pages.Page(str(tmp_path / "home/p/web.py"), "/plugin/p", "")
        assert ran(page, {"PYTHONDONTWRITEBYTECODE": "1"})[1] == b"one"
        beside.write_text("SAYS = 'two, and longer'\n")
        assert ran(page, {"PYTHONDONTWRITEBYTECODE": "1"})[1] == b"two, and longer"


class TestWatch:
    """A watch tells which of its paths are no longer as they were."""

    def test_nothing_has_changed_until_something_does(self, tmp_path):
        tree(tmp_path, {"a": "1", "d/b": "2"})
        watch = pages.Watch([str(tmp_path / p) for p in ("a", "d", "d/b", "gone")])
        assert watch.changed() == []

    def test_a_file_with_new_contents_has_changed(self, tmp_path):
        tree(tmp_path, {"a": "1", "b": "2"})
        watch = pages.Watch([str(tmp_path / "a"), str(tmp_path / "b")])
        (tmp_path / "a").write_text("longer")
        assert watch.changed() == [str(tmp_path / "a")]

    def test_a_file_that_goes_or_comes_has_changed(self, tmp_path):
        tree(tmp_path, {"a": "1"})
        watch = pages.Watch([str(tmp_path / "a"), str(tmp_path / "new")])
        (tmp_path / "a").rename(tmp_path / "away")
        (tmp_path / "new").write_text("")
        assert watch.changed() == [str(tmp_path / "a"), str(tmp_path / "new")]

    def test_a_folder_that_gains_or_loses_an_entry_has_changed(self, tmp_path):
        tree(tmp_path, {"d/a": "1", "e/a": "1"})
        watch = pages.Watch([str(tmp_path / "d"), str(tmp_path / "e")])
        os.utime(tmp_path / "d", ns=(1, 1))
        (tmp_path / "d" / "b").write_text("")
        assert watch.changed() == [str(tmp_path / "d")]


class TestConfigInputs:
    """What is watched for the config and the listing: the files they are read from and the folders that decide which."""

    def test_the_trackers_files_each_folder_searched_and_each_plugins_folders(self, tmp_path):
        tree(tmp_path, {"home/p/web.py": "", "home/p/side/tkt.json": {}, "home/p/web/p.css": "", "home/q/main.sh": ""})
        listing = listed(tmp_path, "p", "q", ("hollow", {"dir": None}))
        own, home = tmp_path / "own" / ".tkt", tmp_path / "home"
        got = pages.config_inputs(listing, str(own))
        assert got == [
            str(own / "tkt.json"),
            str(tmp_path / "own" / ".tkt.json"),
            str(tmp_path / "own" / ".env"),
            str(own / "tkt.pid"),
            str(home),
            str(home / "tkt.json"),
            str(home / "p"),
            str(home / "p" / "tkt.json"),
            str(home / "p" / "side"),
            str(home / "p" / "side" / "tkt.json"),
            str(home / "p" / "web"),
            str(home / "p" / "web" / "tkt.json"),
            str(home / "q"),
            str(home / "q" / "tkt.json"),
        ]

    def test_the_loaded_sources_are_python_files_that_are_there(self):
        found = pages.sources()
        assert pages.__file__ in found and libtkt.__file__ in found
        assert all(f.endswith(".py") and os.path.isfile(f) for f in found)


class TestPages:
    """Between requests the process holds the config and the listing, and reads them again when their files change."""

    @pytest.fixture
    def held(self, tmp_path, monkeypatch):
        """A process over a small tree, with tkt's answers made up and each ask of it recorded."""
        tree(tmp_path, {"home/p/web.py": "", "home/p/tkt.json": {}, "own/.tkt/tkt.json": {}})
        asked = []
        state = {"listing": listed(tmp_path, "p"), "config": {"n": 1}}

        def tkt(*args):
            asked.append(args)
            return json.dumps(state["listing"] if args == ("config", "--plugins") else state["config"])

        monkeypatch.setattr(libtkt, "tkt", tkt)
        monkeypatch.setattr(libtkt, "_config", None)
        monkeypatch.setattr(libtkt, "_handed", {"config": "", "plugins": ""})
        libtkt.found_plugins.cache_clear()
        own = {"TKT_DB": str(tmp_path / "own" / "tracker.fossil"), "USER": "owner"}
        yield pages.Pages(own), asked, state, tmp_path
        libtkt.found_plugins.cache_clear()

    def test_with_nothing_handed_it_asks_tkt_once_and_libtkt_reads_what_it_holds(self, held):
        process, asked, _, _ = held
        assert asked == [("config",), ("config", "--plugins")]
        assert libtkt.config("n") == 1 and [p["name"] for p in libtkt.found_plugins()] == ["p"]
        assert asked == [("config",), ("config", "--plugins")]

    def test_what_tkt_handed_the_process_is_used_and_tkt_is_not_asked(self, tmp_path, monkeypatch):
        tree(tmp_path, {"home/p/web.py": ""})
        handed = {"config": '{"n": 2}', "plugins": json.dumps(listed(tmp_path, "p"))}
        monkeypatch.setattr(libtkt, "_handed", handed)
        monkeypatch.setattr(libtkt, "tkt", lambda *a: pytest.fail("asked tkt"))
        process = pages.Pages({"TKT_DB": str(tmp_path / "own" / "tracker.fossil")})
        assert process.page({"PATH_INFO": "/plugin/p"})[0].entry == str(tmp_path / "home/p/web.py")

    def test_a_request_is_given_its_page_and_environment_or_nothing(self, held):
        process, _, _, tmp_path = held
        page, env = process.page({"PATH_INFO": "/plugin/p/a", "SCRIPT_NAME": "/ext/tkt", "FOSSIL_USER": "ada"})
        assert page == pages.Page(str(tmp_path / "home/p/web.py"), "/plugin/p", "/a")
        assert (env["SCRIPT_NAME"], env["PATH_INFO"], env["USER"]) == ("/ext/tkt/plugin/p", "/a", "ada")
        assert process.page({"PATH_INFO": "/plugin/gone"}) is None and process.page({}) is None

    def test_what_tkt_told_the_service_of_itself_is_kept_from_every_page(self, held, tmp_path):
        own = {"TKT_DB": str(tmp_path / "own" / "tracker.fossil"), "KEPT": "yes"}
        told = {"TKT_SERVICE": "pages", "TKT_SERVICE_PORT": "18115", "TKT_PORT": "9096"}
        _, env = pages.Pages({**own, **told}).page({"PATH_INFO": "/plugin/p"})
        assert env["KEPT"] == "yes" and not set(told) & set(env)

    def test_unchanged_files_mean_tkt_is_not_asked_again(self, held):
        process, asked, _, _ = held
        for _ in range(3):
            process.page({"PATH_INFO": "/plugin/p"})
        assert len(asked) == 2

    def test_a_changed_config_file_has_tkt_asked_again_before_the_request_is_answered(self, held):
        process, asked, state, tmp_path = held
        state["config"] = {"n": 5}
        state["listing"] = listed(tmp_path, ("p", {"enabled": False}))
        (tmp_path / "own" / ".tkt" / "tkt.json").write_text('{"plugins": {"p": {"enabled": false}}}')
        assert process.page({"PATH_INFO": "/plugin/p"}) is None
        assert len(asked) == 4 and libtkt.config("n") == 5 and libtkt.found_plugins()[0]["enabled"] is False
        process.page({"PATH_INFO": "/plugin/p"})
        assert len(asked) == 4

    def test_a_plugin_that_appears_is_found_at_the_next_request(self, held):
        process, asked, state, tmp_path = held
        assert process.page({"PATH_INFO": "/plugin/q"}) is None
        tree(tmp_path, {"home/q/web.py": ""})
        state["listing"] = listed(tmp_path, "p", "q")
        assert process.page({"PATH_INFO": "/plugin/q"})[0].entry == str(tmp_path / "home/q/web.py")
        assert len(asked) == 4

    def test_a_loaded_python_file_that_changes_is_reported(self, held, tmp_path):
        process = held[0]
        assert process.outdated() == []
        loaded = tmp_path / "loaded.py"
        loaded.write_text("")
        process.loaded = pages.Watch([str(loaded), pages.__file__])
        loaded.write_text("changed")
        assert process.outdated() == [str(loaded)]
