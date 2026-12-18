"""Plugin pages from a process that stays up: which requests are a python page's to answer, the environment that page
runs in, and the run itself, in a child forked for the one request so that nothing it does outlives it. The config and
the plugin listing are held here and read again when a file they come from changes. Listening for requests and
forwarding them from fossil are not here."""

import ast
import dataclasses
import glob
import hmac
import importlib
import os
import re
import runpy
import secrets
import signal
import socket
import sys
import tempfile
import traceback

import libtkt

NAME = re.compile(r"[a-z0-9_-]+\Z")
# what a forwarder's own shell has that says nothing of the request
SHELL = frozenset(("PATH", "HOME", "PWD", "OLDPWD", "SHLVL", "_", "TMPDIR", "USER", "TKT_PAGES_ASKED"))
# what tkt tells a service about itself as it starts it, which is nothing a page should take for its own
SERVICE = frozenset(("TKT_SERVICE", "TKT_SERVICE_PORT", "TKT_PORT"))
# a request body up to this long reaches the page through a pipe, which holds that much on any host
PIPED = 8192


@dataclasses.dataclass(frozen=True)
class Page:
    """One request for a python page: the entry file to run, what the page's address adds to the site's own, and the
    rest of the path, which the page sees as its own."""

    entry: str
    mount: str
    rest: str


@dataclasses.dataclass(frozen=True)
class File:
    """One request for a file a plugin serves as it is."""

    path: str


# the content type of a file a plugin serves, by how its name ends, as tkt's own handler has it
TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".json": "application/json",
    ".html": "text/html; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
}


def sent(file, given):
    """The reply for a file, as tkt's own handler sends one: tagged by what the file is now, and without its bytes
    when the browser's copy carries that tag still."""
    found = os.stat(file.path)
    tag = '"%d-%d-%d"' % (found.st_ino, found.st_size, int(found.st_mtime))
    if given.get("HTTP_IF_NONE_MATCH") == tag:
        return ("Status: 304 Not Modified\r\nETag: %s\r\n\r\n" % tag).encode()
    kind = TYPES.get(os.path.splitext(file.path)[1], "application/octet-stream")
    with open(file.path, "rb") as held:
        return ("ETag: %s\r\nContent-Type: %s\r\n\r\n" % (tag, kind)).encode() + held.read()


def routed(path, listing):
    """What a path under the plugins' address is for, as tkt's own handler would choose: a python page, a file a
    plugin serves, or None when it is neither: a shell page, a plugin turned off or not there. tkt answers those."""
    if not path.startswith("/plugin/"):
        return None
    name, _, rest = path[len("/plugin/") :].partition("/")
    whole = "/%s/" % (rest[:-1] if rest.endswith("/") else rest)
    if name == "tkt" or not NAME.match(name) or (rest and ("/../" in whole or "/./" in whole or "//" in whole)):
        return None
    plugin = next((p for p in listing.get("plugins") or [] if p.get("name") == name), None)
    if not plugin or not plugin.get("dir") or plugin.get("enabled") is False:
        return None
    folder = plugin["dir"]
    concern, _, sub = rest.partition("/")
    if concern and os.path.isfile(os.path.join(folder, concern, "tkt.json")):
        if sub and os.path.isfile(os.path.join(folder, concern, "web", sub)):
            return File(os.path.join(folder, concern, "web", sub))
        entry = os.path.join(folder, concern, "web.py")
        if os.path.isfile(entry):
            return Page(entry, "/plugin/%s/%s" % (name, concern), "/" + sub)
    for home in listing.get("homes") or [] if rest else []:
        kept = (home, name, rest) if rest == "tkt.schema.json" else (home, name, "web", rest)
        if os.path.isfile(os.path.join(*kept)):
            return File(os.path.join(*kept))
    entry = (plugin.get("entries") or {}).get("web") or ""
    if not entry.endswith(".py"):
        return None
    # older links name the entry after the plugin, which is dropped
    base = os.path.basename(entry)
    if rest == base or rest.startswith(base + "/"):
        rest = rest[len(base) :]
    elif rest:
        rest = "/" + rest
    return Page(entry, "/plugin/" + name, rest)


def environment(page, given, own):
    """What the page's process has in its environment: this process's own, then the request's as fossil gave it to
    the forwarder, then what tkt tells an entry about itself. A concern's entry runs as its plugin's."""
    folder, concern = os.path.dirname(page.entry), ""
    if os.path.isfile(os.path.join(folder, "tkt.json")) and os.path.isfile(
        os.path.join(os.path.dirname(folder), "tkt.json")
    ):
        concern, folder = os.path.basename(folder), os.path.dirname(folder)
    name = os.path.basename(folder)
    env = dict(own)
    env.update({k: v for k, v in given.items() if k not in SHELL})
    env.update(
        GATEWAY_INTERFACE="CGI/1.0",
        SCRIPT_NAME=(given.get("SCRIPT_NAME") or "") + page.mount,
        PATH_INFO=page.rest,
        TKT_PLUGIN_NAME=name,
        TKT_PLUGIN_DIR=folder,
        TKT_CONCERN=concern,
        TKT_PLUGIN_URL="/ext/tkt/plugin/" + name,
        USER=given.get("FOSSIL_USER") or given.get("REMOTE_USER") or own.get("USER") or "",
    )
    return env


def body_fd(body):
    """A descriptor the request's body is read from: a pipe already filled and closed, or for a long body a file."""
    if len(body) <= PIPED:
        reader, writer = os.pipe()
        os.write(writer, body)
        os.close(writer)
        return reader
    with tempfile.TemporaryFile() as held:
        held.write(body)
        held.flush()
        fd = os.dup(held.fileno())
    os.lseek(fd, 0, os.SEEK_SET)
    return fd


def taken(fd, length):
    """As many bytes as the request said its body has, read from a descriptor, or fewer when the sender stopped."""
    body = b""
    while len(body) < length:
        more = os.read(fd, min(65536, length - len(body)))
        if not more:
            break
        body += more
    return body


def run(page, env, body, out):
    """Run the page for one request in a child of this process and return the child's pid at once. The child has the
    environment given, reads the body as its input and writes its reply to the descriptor given, as a program fossil
    runs would; it ends when the page does, with the page's own exit status, or 1 when the page raised. The body is
    its bytes, or a descriptor the child takes them from before the page starts."""
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid:
        return pid
    status = 1
    try:
        os.environ.clear()
        os.environ.update(env)
        libtkt.PROG = env.get("TKT_PLUGIN_NAME") or "tkt"
        # the page's input is never the socket itself, which a shell the page starts would take for a remote login
        if isinstance(body, int):
            body = taken(body, int(env.get("CONTENT_LENGTH") or 0))
        os.dup2(body_fd(body), 0)
        os.dup2(out, 1)
        sys.stdin = os.fdopen(0, "r", closefd=False)
        sys.stdout = os.fdopen(1, "w", closefd=False)
        sys.argv = [page.entry]
        sys.path.insert(0, os.path.dirname(page.entry))
        runpy.run_path(page.entry, run_name="__main__")
        status = 0
    except SystemExit as left:
        status = left.code if isinstance(left.code, int) else int(left.code is not None)
    except BaseException:
        traceback.print_exc()
    finally:
        try:
            sys.stdout.flush()
        except (OSError, ValueError):
            pass
        os._exit(status)


class Watch:
    """Files and folders remembered by their size and the time they last changed, to tell when any is no longer as
    it was: changed, gone, or there when it was not."""

    def __init__(self, paths=()):
        self.seen = {path: self.stamp(path) for path in paths}

    @staticmethod
    def stamp(path):
        try:
            found = os.stat(path)
        except OSError:
            return None
        return found.st_mtime_ns, found.st_size

    def changed(self):
        return [path for path, was in self.seen.items() if self.stamp(path) != was]


def config_inputs(listing, tkt_dir):
    """Every file the merged config and the plugin listing are read from, and every folder whose contents decide
    which files those are: the folders searched, each plugin's and each folder inside it, then the tracker's own."""
    project = os.path.dirname(tkt_dir)
    paths = [os.path.join(tkt_dir, "tkt.json"), os.path.join(project, ".tkt.json"), os.path.join(project, ".env")]
    paths.append(os.path.join(tkt_dir, "tkt.pid"))
    for home in listing.get("homes") or []:
        paths += [home, os.path.join(home, "tkt.json")]
    for plugin in listing.get("plugins") or []:
        folder = plugin.get("dir")
        if not folder:
            continue
        paths += [folder, os.path.join(folder, "tkt.json")]
        for inner in sorted(glob.glob(os.path.join(glob.escape(folder), "*", ""))):
            paths += [inner.rstrip(os.sep), os.path.join(inner, "tkt.json")]
    return paths


def sources():
    """The python files this process has loaded, which a child would run as they were when loaded."""
    files = (getattr(module, "__file__", None) for module in list(sys.modules.values()))
    return sorted({f for f in files if f and f.endswith(".py")})


class Pages:
    """What the process that stays up knows between requests: its own environment, the config and the plugin listing
    as tkt last gave them, and the files to watch. Each request is given its page and that page's environment."""

    def __init__(self, own=None):
        own = os.environ if own is None else own
        self.own = {name: value for name, value in own.items() if name not in SERVICE}
        self.tkt_dir = os.path.join(os.path.dirname(self.own.get("TKT_DB") or ""), ".tkt")
        self.listing = libtkt.handed("plugins")
        if not isinstance(self.listing, dict) or not isinstance(libtkt.handed("config"), dict):
            self.read()
        self.inputs = Watch(config_inputs(self.listing, self.tkt_dir))
        self.loaded = Watch(sources())

    def read(self):
        """Ask tkt for the config and the listing, and hold both where libtkt and every child of this process look."""
        libtkt._handed.update(config=libtkt.tkt("config"), plugins=libtkt.tkt("config", "--plugins"))
        libtkt._config = None
        libtkt.found_plugins.cache_clear()
        self.listing = libtkt.handed("plugins") or {}

    def outdated(self):
        """The loaded python files that have changed since, which only starting this process again can take up."""
        return self.loaded.changed()

    def routed(self, given):
        """What a request is for: a page, a file, or None. The config and the listing are read again first when a
        file they come from has changed."""
        if self.inputs.changed():
            self.read()
            self.inputs = Watch(config_inputs(self.listing, self.tkt_dir))
        return routed(given.get("PATH_INFO") or "", self.listing)

    def page(self, given):
        """The page for a request and the environment to run it in, or None when the request is not a python page's."""
        page = self.routed(given)
        return (page, environment(page, given, self.own)) if isinstance(page, Page) else None

    def preload(self):
        """Load ahead what the pages import, so that a child finds it loaded, and watch those files too."""
        entries = ((p.get("entries") or {}).get("web") or "" for p in self.listing.get("plugins") or [])
        concerns = (
            os.path.join(inner, "web.py")
            for p in self.listing.get("plugins") or []
            if p.get("dir")
            for inner in sorted(glob.glob(os.path.join(glob.escape(p["dir"]), "*", "")))
        )
        kept = preloaded(e for e in [*entries, *concerns] if e.endswith(".py") and os.path.isfile(e))
        self.loaded = Watch(sources())
        return kept


def imports(entry):
    """The modules a page's file imports at its top, by name; none for a file that does not parse."""
    try:
        with open(entry, encoding="utf-8") as held:
            body = ast.parse(held.read()).body
    except (OSError, SyntaxError, ValueError):
        return []
    names = []
    for node in body:
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names += [node.module] + ["%s.%s" % (node.module, alias.name) for alias in node.names]
    return names


def reads_environment(path):
    """Whether a python file reads the environment as it loads, outside any function: such a module would keep what
    this process has, where a page's own process would have read the page's."""
    try:
        with open(path, encoding="utf-8") as held:
            tree = ast.parse(held.read())
    except (OSError, SyntaxError, ValueError):
        return True
    pending = list(tree.body)
    while pending:
        node = pending.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        named = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""
        if named in ("environ", "getenv"):
            return True
        pending += list(ast.iter_child_nodes(node))
    return False


def preloaded(entries):
    """Import what these pages import from libtkt, from Microdot and from python itself, and return the names kept.
    A module of libtkt or of a plugin that reads the environment as it loads is put back, with all that came in
    with it, and left for each page's own process to load."""
    ours = os.path.dirname(os.path.abspath(libtkt.__file__))
    homes = [h for h in (os.environ.get("TKT_PLUGIN_ROOTS") or "").split(":") if h]
    kept = []
    for name in sorted({name for entry in entries for name in imports(entry)}):
        top = name.partition(".")[0]
        if name in sys.modules or not (top in ("libtkt", "microdot", "wsgiref") or top in sys.stdlib_module_names):
            continue
        before = set(sys.modules)
        try:
            importlib.import_module(name)
        except Exception:
            came = set(sys.modules) - before
        else:
            came = set(sys.modules) - before
            files = (getattr(sys.modules[m], "__file__", None) or "" for m in came)
            watched = [f for f in files if f.endswith(".py") and any(f.startswith(d + os.sep) for d in [ours, *homes])]
            if not any(reads_environment(f) for f in watched):
                kept.append(name)
                continue
        for gone in came:
            sys.modules.pop(gone, None)
            # its package would otherwise still hand it over by name, loaded as it was here
            above, _, last = gone.rpartition(".")
            if above in sys.modules and hasattr(sys.modules[above], last):
                delattr(sys.modules[above], last)
    return kept


# the file beside the tracker's pid file that tells the forwarder where this process listens and what to say first
ADDRESS = "pages.addr"
# how long a forwarder has to say what it wants, so that a silent one cannot hold the others up
PATIENCE = 5


class Silent(ConnectionError):
    """A connection that came and went without a word, as when tkt looks to see whether the port answers."""


def asked(conn):
    """What a forwarder sent: the word it was told to say first, then the request's environment. The word ends its
    line; each variable after it ends in a zero byte, and one more zero byte ends them all."""
    data = b""
    while not data.endswith(b"\0\0"):
        more = conn.recv(65536)
        if not more and not data:
            raise Silent()
        if not more:
            raise ConnectionError("the forwarder left before it had said everything")
        data += more
    word, _, rest = data.partition(b"\n")
    pairs = (pair.split("=", 1) for pair in rest.decode("utf-8", "surrogateescape").split("\0") if "=" in pair)
    return word.decode("ascii", "replace"), dict(pairs)


def answered(process, conn, word):
    """Answer one forwarder and say whether this process should start again. A request for a file is told ok and sent
    the file; one for a python page is told ok and handed to a child, which reads any body from the forwarder and
    replies to it directly. Any other is told no, and so is every request once a loaded python file has changed,
    which is when this process should start again."""
    conn.settimeout(PATIENCE)
    said, given = asked(conn)
    if not hmac.compare_digest(said, word):
        return False
    if process.outdated():
        conn.sendall(b"no\n")
        return True
    found = process.routed(given)
    if isinstance(found, File):
        conn.sendall(b"ok\n" + sent(found, given))
    elif isinstance(found, Page):
        conn.sendall(b"ok\n")
        conn.setblocking(True)
        run(found, environment(found, given, process.own), conn.fileno(), conn.fileno())
    else:
        conn.sendall(b"no\n")
    return False


def reaped():
    """Collect every child that has ended, so that none is left waiting to be asked how it went."""
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        pass


def serve(port, own=None):
    """Answer forwarders on the loopback at this port until stopped. Where it listens and the word a forwarder must
    say first are kept in a file only this user can read, which goes when this process does; when a loaded python
    file changes, this process starts itself again to take it up."""
    process = Pages(own)
    process.preload()
    # stopped as tkt stops a service, it still takes its address file away
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    word = secrets.token_hex(16)
    server = socket.socket(socket.AF_INET)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", int(port)))
    server.listen(64)
    server.settimeout(1)
    address = os.path.join(process.tkt_dir, ADDRESS)
    with os.fdopen(os.open(address, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as kept:
        kept.write("%d %s\n" % (server.getsockname()[1], word))
    again = False
    try:
        while not again:
            reaped()
            try:
                conn, _ = server.accept()
            except socket.timeout:
                continue
            try:
                again = answered(process, conn, word)
            except Silent:
                pass
            except (OSError, ValueError) as failed:
                print("pages: a request went unanswered: %s" % failed, file=sys.stderr, flush=True)
            finally:
                conn.close()
    finally:
        server.close()
        if os.path.exists(address):
            os.unlink(address)
    print("pages: a loaded file changed; starting again", file=sys.stderr, flush=True)
    os.execv(sys.executable, [sys.executable, *sys.argv])
