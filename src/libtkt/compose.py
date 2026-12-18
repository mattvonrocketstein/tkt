"""A plugin's docker compose project, plugin.compose, as a pass-through to the docker compose command line: any
attribute is a verb, so plugin.compose.ps() and plugin.compose("logs", "-f") act on the project, and
plugin.compose["bot"].stop() on one of its services, as docker compose stop bot. The plugin's docker-compose.yml goes
to compose on stdin, and the overlays its library adds, merged into one, on a pipe."""

import functools
import json
import os
import re
import shutil
import signal
import subprocess
import zlib

import libtkt

# the compose commands that start containers, and so need the tracker's network to be there
STARTS = ("up", "run", "create", "start", "restart", "watch")
# the host, as a container reaches it
HOST_AT = "host.docker.internal"


def host_service(name: str) -> str:
    """A service of the config's host and port, as a container reaches it."""
    return "%s:%s" % (HOST_AT, libtkt.config("services.%s.port" % name) or "")


def tracker_url() -> str:
    """The tracker's web address as a container on its network reaches it: the hub's ingress when fossil sits behind
    it, where fossil's own port speaks scgi, else the host's fossil."""
    fossil = os.environ.get("TKT_FOSSIL_PORT")
    port = os.environ.get("TKT_PORT") or libtkt.config("services.tkt.port")
    return "http://ingress.hub.tkt" if fossil and str(fossil) != str(port) else "http://%s:%s" % (HOST_AT, fossil or port)


def listen_hosts() -> list:
    """The host's addresses a service listens on for containers to reach it by host_service: its loopback, and the
    address tkt start gives where containers reach the host at another one, as on linux."""
    return ["127.0.0.1", *filter(None, [os.environ.get("TKT_HOST_IP")])]


def merge(base, extra):
    """Extra merged into base: objects key by key, lists one after the other, anything else replaced."""
    if isinstance(base, dict) and isinstance(extra, dict):
        return {**base, **{k: merge(base[k], v) if k in base else v for k, v in extra.items()}}
    if isinstance(base, list) and isinstance(extra, list):
        return base + extra
    return extra


class Compose:
    """The plugin's project, or with a service one service of it; overlays are objects, or functions of the project
    that give one, merged into its compose file, and env the extra variables compose runs with, or a function that
    gives them."""

    def __init__(self, plugin, service=None, overlays=None, env=None):
        self.plugin, self.service = plugin, service
        self.overlays = [] if overlays is None else overlays
        self.env = {} if env is None else env

    def __getitem__(self, service: str) -> "Compose":
        return Compose(self.plugin, service, self.overlays, self.env)

    def __repr__(self):
        return "Compose(%s%s)" % (self.project, "[%s]" % self.service if self.service else "")

    @property
    def project(self) -> str:
        """One compose project per plugin and tracker, named from the tracker's path."""
        return "tkt-%s-%d" % (self.plugin.name, zlib.crc32((os.environ.get("TKT_DB") or "").encode()))

    @property
    def folder(self) -> str:
        """The project's folder under .tkt, its project directory."""
        folder = os.path.join(os.path.dirname(os.environ.get("TKT_DB") or ""), ".tkt", self.plugin.name)
        os.makedirs(folder, exist_ok=True)
        return folder

    @functools.cached_property
    def yml(self) -> str:
        with open(os.path.join(self.plugin.dir or "", "docker-compose.yml")) as f:
            return f.read()

    @property
    def services(self) -> list:
        """The service names of the compose file, its keys under services."""
        return re.findall(
            r"^  ([A-Za-z0-9_.-]+):",
            (re.search(r"^services:\n((?:[ #].*\n|\n)*)", self.yml, re.M) or [None, ""])[1],
            re.M,
        )

    @property
    def labels(self) -> dict:
        """Every service labelled with its tracker and plugin, so tkt status finds a tracker's containers."""
        db = os.environ.get("TKT_DB") or ""
        return {"services": {s: {"labels": {"tkt.db": db, "tkt.plugin": self.plugin.name}} for s in self.services}}

    @property
    def overlay(self) -> dict:
        """Every overlay merged into one, over the labels."""
        out = self.labels
        for overlay in self.overlays:
            out = merge(out, overlay(self) if callable(overlay) else overlay)
        return out

    def __call__(self, *args, **kw):
        """docker compose with these arguments, in the project: with keywords, as subprocess.run takes them, for its
        result; bare, in the foreground for its exit code, a signal to stop passed on to docker. The compose file goes
        on stdin and the overlay on a pipe, so nothing is written to disk."""
        if not shutil.which("docker"):
            libtkt.die("the %s service needs docker, which is not on PATH" % self.plugin.name)
        extra = self.env(self) if callable(self.env) else self.env
        starts = bool(args) and args[0] in STARTS
        extra = dict({"TKT_URL": tracker_url()}, **extra)
        env = libtkt.compose_env(self.plugin.name, binary="TKT_BIN" in self.yml, starts=starts, **extra)
        r, w = os.pipe()
        with os.fdopen(w, "w") as f:
            json.dump(self.overlay, f)
        argv = [
            "docker",
            "compose",
            "-p",
            self.project,
            "--project-directory",
            self.folder,
            "-f",
            "-",
            "-f",
            "/dev/fd/%d" % r,
            *args,
        ]
        if kw:
            try:
                return subprocess.run(argv, env=env, pass_fds=(r,), **dict({"text": True, "input": self.yml}, **kw))
            finally:
                os.close(r)
        child = subprocess.Popen(argv, env=env, stdin=subprocess.PIPE, text=True, pass_fds=(r,))
        os.close(r)
        child.stdin.write(self.yml)
        child.stdin.close()
        old = {s: signal.signal(s, lambda *_: child.terminate()) for s in (signal.SIGTERM, signal.SIGINT)}
        try:
            return child.wait()
        finally:
            for s, handler in old.items():
                signal.signal(s, handler)

    @property
    def is_healthy(self) -> bool:
        """Whether every container of the service, or of the project, runs and passes its healthcheck."""
        done = self.ps("--format", "json", capture_output=True)
        found = [json.loads(line) for line in done.stdout.splitlines() if line.strip()] if done.returncode == 0 else []
        found = [c for row in found for c in (row if isinstance(row, list) else [row])]
        return bool(found) and all(c.get("Health") == "healthy" for c in found)

    def init(self, args) -> int:
        """The plugin's init with these arguments: bare, nothing; with --build, its images, when its service is enabled
        and docker is on PATH."""
        if args not in ([], ["--build"]):
            libtkt.misuse("usage: tkt %s init [--build]" % self.plugin.name)
        if not args or libtkt.config("services.%s.enabled" % self.plugin.name) is not True:
            return 0
        if not shutil.which("docker"):
            libtkt.note("docker is not on PATH, so the images are not built")
            return 0
        if "TKT_BIN" in self.yml and not libtkt.bin():
            libtkt.note("the %s service needs the omnibus tkt, so the images are not built" % self.plugin.name)
            return 0
        libtkt.note("building the images for compose project %s" % self.project)
        return self.build("--quiet")

    def __getattr__(self, verb):
        if verb.startswith("_"):
            raise AttributeError(verb)

        def run(*args, **kw):
            if not self.service:
                return self(verb.replace("_", "-"), *args, **kw)
            if verb not in ("exec", "run"):
                return self(verb.replace("_", "-"), *args, self.service, **kw)
            # exec and run take a command after the service, so it goes after their own flags, as in exec -T bot sh
            flags = list(args[: next((i for i, a in enumerate(args) if not str(a).startswith("-")), len(args))])
            return self(verb, *flags, self.service, *args[len(flags) :], **kw)

        return run
