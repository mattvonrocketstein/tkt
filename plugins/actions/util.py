"""actions' command and page library: the actions the merged config gives, and the jobs that run them. It needs only
the standard library, so any python3 runs the pages."""

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

PROG = "actions"
ACTION_TAIL = 40
JOBS_KEEP = 20
# the wiki page actions were configured on before the config file; no longer read, only named so its owner can move off it
OLD_ACTIONS_PAGE = "config/Actions"
TABLER_ICONS = "https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline"

NAME = re.compile(r"[a-z0-9-]+")

# a uvx script's src urn, read here without libtkt, which the python that runs a page may lack
UVX = re.compile(r"urn:tkt:src:plugin:(?P<plugin>[a-z0-9_-]+):uvx/(?P<script>[A-Za-z0-9_-]+)\.py")
KEY = re.compile(r"[a-z][a-z0-9_]*")
# a placeholder, unless a dollar makes it a bash expansion of the same name
PLACEHOLDER = re.compile(r"(?<!\$)\{([a-z][a-z0-9_]*)\}")
CTX_VAR = re.compile(r"\$TKT_CTX_([a-z][a-z0-9_]*)")
FILLED = ("ticket", "repo", "tkt", "batch", "wiki_page", "job")
# the line a job may end its log with to say what it decided: the verdict word, then why
VERDICT = re.compile(r"^VERDICT\s+(\S+)(?:\s+(.*?))?\s*$", re.M)
PARALLEL_MAX = 8
RPC = re.compile(r"(?P<plugin>[a-z0-9][a-z0-9_-]*)\.(?P<method>[A-Za-z_][\w.]*)")
SCOPES = ("auto", "ticket", "project", "plugin", "wiki", "template", "instance")
WIKI_SCOPES = ("wiki", "template", "instance")
# template actions are wiki actions that show only on the pages under this prefix
TEMPLATES = "templates/"


def page_fits(scope, page):
    """Whether an action of this scope shows on this wiki page: any page for a wiki or instance action, a template for a
    template one. An instance action shows everywhere but runs only on an instance; see Tracker.instance_template."""
    return bool(page) and (scope in ("wiki", "instance") or scope == "template" and page.startswith(TEMPLATES))


# what a web request leaves in the environment, which a job must not see
CGI_VARS = (
    "CONTENT_LENGTH",
    "CONTENT_TYPE",
    "QUERY_STRING",
    "REQUEST_METHOD",
    "PATH_INFO",
    "SCRIPT_NAME",
    "SCRIPT_FILENAME",
    "REQUEST_URI",
    "HTTP_REFERER",
    "HTTP_COOKIE",
    "GATEWAY_INTERFACE",
)


class Fail(Exception):
    """A refusal, said by the command line as an error and by the pages as a 400."""


def _colorful(stream):
    return (
        not (os.environ.get("NO_COLOR") or os.environ.get("NOCOLOR"))
        and os.environ.get("TERM") != "dumb"
        and stream.isatty()
    )


def _say(color, msg):
    on, off = (color, "\033[0m") if _colorful(sys.stderr) else ("", "")
    sys.stderr.write("%s%s:%s %s\n" % (on, PROG, off, msg))
    sys.stderr.flush()


def note(msg):
    _say("\033[2m", msg)


def die(msg):
    _say("\033[31m", msg)
    sys.exit(1)


def misuse(msg):
    """A malformed call, as against a request that fails: same message, exit 2."""
    _say("\033[31m", msg)
    sys.exit(2)


def tostr(v):
    """A value as jq's tostring gives it: a string as it is, anything else as compact json."""
    return v if isinstance(v, str) else json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def have_jq():
    return shutil.which("jq") is not None


def self_path():
    """The tkt that ran this plugin, for a command's own-path placeholder, a job's path and the web link."""
    return os.environ.get("TKT_SELF") or shutil.which("tkt") or "tkt"


def tkt(*args, stdin=None, check=True):
    """What the tkt that ran this plugin prints for these arguments."""
    # a child fossil that sees it answers as a web server
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run([self_path(), *args], env=env, input=stdin, capture_output=True, text=True)
    if check and done.returncode:
        raise Fail("tkt %s failed: %s" % (" ".join(args), done.stderr.strip()))
    return done


class Tracker:
    """The tracker tkt named in TKT_DB, and every path that hangs off it."""

    def __init__(self, repo=None):
        repo = repo or os.environ.get("TKT_DB")
        if not repo:
            die("TKT_DB is not set; run this as tkt actions")
        self.repo = repo
        self.project = os.path.dirname(repo)
        self.tkt_dir = os.path.join(self.project, ".tkt")
        self.config_file = os.path.join(self.tkt_dir, "tkt.json")
        # a .tkt.json beside the tracker is still read, while there is no .tkt/tkt.json to prefer
        old = os.path.join(self.project, ".tkt.json")
        if not os.path.isfile(self.config_file) and os.path.isfile(old):
            self.config_file = old
        self.jobs_dir = os.path.join(self.tkt_dir, "jobs")
        self.ext_dir = os.path.join(self.tkt_dir, "ext")
        self._config = None
        self._plugins = None

    # the merged config and the plugins it covers

    def config(self):
        """The merged config, which tkt layers; empty without jq, as tkt cannot merge without it."""
        if self._config is None:
            self._config = {}
            if have_jq():
                found = json.loads(tkt("config").stdout or "null")
                if isinstance(found, dict):
                    self._config = found
        return self._config

    def config_ok(self):
        try:
            with open(self.config_file) as f:
                return isinstance(json.load(f), dict)
        except (OSError, ValueError):
            return False

    def plugins(self):
        """The plugins as tkt finds them, which tkt config --plugins gives; empty without jq, as for the config."""
        if self._plugins is None:
            self._plugins = {"homes": [], "plugins": []}
            if have_jq():
                found = json.loads(tkt("config", "--plugins", check=False).stdout or "null")
                if isinstance(found, dict):
                    self._plugins = found
        return self._plugins

    def plugin_homes(self):
        """The folders plugins are looked for in, in order."""
        return self.plugins().get("homes") or []

    def plugin(self, name):
        return next((p for p in self.plugins().get("plugins") or [] if p.get("name") == name), None)

    def plugin_list(self):
        return [p["name"] for p in self.plugins().get("plugins") or []]

    def plugin_disabled(self, name):
        p = self.plugin(name)
        return bool(p) and p.get("enabled") is False

    def plugin_active(self):
        return [p["name"] for p in self.plugins().get("plugins") or [] if p.get("enabled") is not False]

    def plugin_home(self, name):
        """The folder tkt takes for the plugin, whose tkt.json is its config, or None when it is not there."""
        p = self.plugin(name)
        return p.get("dir") if p else None

    # the actions

    def warn_config(self):
        if os.path.isfile(self.config_file) and not self.config_ok():
            note("%s is not valid json, so it is ignored; comments are no longer allowed" % self.config_file)

    def plugin_action(self, a, name):
        """A plugin's action with a bare uvx name made that plugin's script by its src urn,
        urn:tkt:src:plugin:<plugin>:uvx/<name>.py."""
        if isinstance(a, dict) and isinstance(a.get("uvx"), str) and NAME.fullmatch(a["uvx"]):
            return dict(a, uvx="urn:tkt:src:plugin:%s:uvx/%s.py" % (name, a["uvx"]))
        return a

    def instance_template(self, page):
        """The template a page instantiates, templates/<page> as tkt wiki copy names it, or a refusal saying why there is none."""
        if page.startswith(TEMPLATES):
            raise Fail("undefined for %s: it is a template, not an instance of one" % page)
        template = TEMPLATES + page
        if tkt("wiki", "show", page, check=False).returncode:
            raise Fail("undefined for %s: there is no such page" % page)
        if tkt("wiki", "show", template, check=False).returncode:
            raise Fail("undefined for %s: it is not an instance of a template, since there is no %s" % (page, template))
        return template

    def raw_actions(self):
        """The top-level actions, then each enabled plugin's, the first of a name winning; a skill or prompt action
        becomes its agent's command, or nothing when no agent resolves."""
        conf = self.config()
        plugins = conf.get("plugins") if isinstance(conf.get("plugins"), dict) else {}
        found = (
            [(a, None, self.project) for a in conf.get("actions") or []]
            if isinstance(conf.get("actions"), list)
            else []
        )
        for name in self.plugin_active():
            p = plugins.get(name)
            if isinstance(p, dict) and isinstance(p.get("actions"), list):
                found += [
                    (self.plugin_action(a, name), p, self.plugin_home(name) or self.project) for a in p["actions"]
                ]
        out = []
        for a, p, base in found:
            if isinstance(a, dict):
                a = self.read_prompts(a, base)
                if a is None:
                    continue
            if (
                isinstance(a, dict)
                and "command" not in a
                and "uvx" not in a
                and (isinstance(a.get("skill"), list) or isinstance(a.get("prompt"), str) and a["prompt"].strip())
            ):
                use = pick_agent(a, conf, p)
                if not use:
                    continue
                a = dict(a, command=agent_command(a, use))
            if isinstance(a, dict) and any(isinstance(b, dict) and b.get("name") == a.get("name") for b in out):
                continue
            out.append(a)
        return out

    def read_prompts(self, a, base):
        """An action with each @path prompt, its own and its steps', replaced by the file's text; None, with a note,
        when one cannot be read."""

        def read(prompt):
            if not (isinstance(prompt, str) and prompt.strip().startswith("@")):
                return prompt
            text = prompt_file(prompt, base, self.project)
            if text is None:
                note("action %s: cannot read its prompt file %s" % (a.get("name"), prompt.strip()[1:]))
            return text

        out = dict(a)
        if "prompt" in a:
            out["prompt"] = read(a["prompt"])
            if out["prompt"] is None:
                return None
        if isinstance(a.get("steps"), list):
            out["steps"] = [
                dict(s, prompt=read(s["prompt"])) if isinstance(s, dict) and "prompt" in s else s for s in a["steps"]
            ]
            if any(isinstance(s, dict) and "prompt" in s and s["prompt"] is None for s in out["steps"]):
                return None
        return out

    def needs_agent(self, name):
        """For a skill or prompt action dropped for want of a model, the setting it lacks: classifier or agent; else None."""
        conf = self.config()
        plugins = conf.get("plugins") if isinstance(conf.get("plugins"), dict) else {}
        found = list(conf.get("actions") or []) if isinstance(conf.get("actions"), list) else []
        for p in (plugins.get(n) for n in self.plugin_active()):
            if isinstance(p, dict) and isinstance(p.get("actions"), list):
                found += p["actions"]
        a = next((r for r in found if isinstance(r, dict) and r.get("name") == name), None)
        if (
            not a
            or "command" in a
            or "uvx" in a
            or not (isinstance(a.get("skill"), list) or isinstance(a.get("prompt"), str) and a["prompt"].strip())
        ):
            return None
        return "classifier" if verdict_words(a) else "agent"

    def actions(self):
        """Every valid action, in order."""
        out = [(a, r) for a, r in ((Action.of(r), r) for r in self.raw_actions()) if a]
        for a, r in out:
            a.shy = r.get("shy") is True
        return [a for a, _ in out]

    def action(self, name):
        return next((a for a in self.actions() if a.name == name), None)

    # the jobs

    def job_dir(self, job):
        return os.path.join(self.jobs_dir, job)

    def job_ids(self):
        """Job ids, newest first, since they sort by start time."""
        try:
            return sorted((d for d in os.listdir(self.jobs_dir) if os.path.isdir(self.job_dir(d))), reverse=True)
        except OSError:
            return []

    def job_active(self, name, scope, tid, ctx, page=""):
        """The running job of this action, if any: a project action runs once at a time, a ticket action once per
        ticket, a wiki action once per page, a plugin action once per context."""
        for job in self.job_ids():
            d = self.job_dir(job)
            if read(d, "action") != name:
                continue
            if scope == "ticket" and read(d, "ticket") != tid:
                continue
            if scope in WIKI_SCOPES and read(d, "wiki_page") != page:
                continue
            if scope == "plugin" and read(d, "context") != ctx:
                continue
            if job_running(d):
                return job
        return None

    def ext_link(self):
        """The ext folder holds only a link to tkt: fossil's extroot, and the first PATH entry of every job."""
        me = os.path.realpath(self_path())
        link = os.path.join(self.ext_dir, "tkt")
        os.makedirs(self.ext_dir, exist_ok=True)
        if os.path.islink(link) and os.readlink(link) == me:
            return
        tmp = link + ".new"
        if os.path.lexists(tmp):
            os.unlink(tmp)
        os.symlink(me, tmp)
        os.replace(tmp, link)

    def new_job(self):
        """A fresh job folder and its id, which sorts by start time; a batch starts several in one second from one process."""
        os.makedirs(self.jobs_dir, exist_ok=True)
        base = "%s-%d" % (time.strftime("%Y%m%d-%H%M%S"), os.getpid())
        for n in range(1000):
            job = base if n == 0 else "%s-%d" % (base, n)
            try:
                os.makedirs(self.job_dir(job))
                return job, self.job_dir(job)
            except FileExistsError:
                continue
        raise Fail("could not make a job folder under %s" % self.jobs_dir)

    def batch_tickets(self, a, ctx):
        """A batch's tickets, taken out of its context: ids or prefixes separated by spaces or commas, each one resolved."""
        given = ctx.pop("tickets", "")
        child = self.action(a.each)
        if not child:
            need = self.needs_agent(a.each)
            if need:
                raise Fail(
                    "%s runs %s for each ticket, which asks a model, but this tracker sets no %s; set %s in %s"
                    % (a.name, a.each, need, need, self.config_file)
                )
            raise Fail("%s runs %s for each ticket, but there is no action of that name" % (a.name, a.each))
        if child.scope != "ticket" or child.script is not None or child.each:
            raise Fail("%s runs %s for each ticket, which must be a ticket action run as a job" % (a.name, a.each))
        ids = []
        for t in re.split(r"[\s,]+", given.strip()):
            if t:
                tid = self.resolve(t)
                if tid not in ids:
                    ids.append(tid)
        if not ids:
            raise Fail("%s needs context tickets: the ids to run %s for, separated by spaces" % (a.name, a.each))
        return ids

    def job_start(self, name, tid, kvs, page=""):
        """Start an action in a detached supervisor and give its job id, or the running one's."""
        a = self.action(name)
        if not a:
            raise Fail("no action named %s; tkt actions list shows them" % name)
        if a.script is not None:
            raise Fail("%s is a script action, which runs only in the browser" % name)
        if a.scope == "ticket" and not tid:
            raise Fail("%s is a ticket action; give it a ticket id" % name)
        if a.scope in WIKI_SCOPES and not page_fits(a.scope, page):
            raise Fail(
                "%s is a %s action; give it a %s page"
                % (name, a.scope, TEMPLATES + "*" if a.scope == "template" else "wiki")
            )
        if a.scope == "instance":
            try:
                self.instance_template(page)
            except Fail as e:
                raise Fail("%s is %s" % (name, e))
        if a.scope not in WIKI_SCOPES:
            page = ""
        ctx = {}
        for kv in kvs:
            k, eq, v = kv.partition("=")
            if not eq or not KEY.fullmatch(k):
                raise Fail("not a context key=value: %s" % kv)
            if k in FILLED:
                raise Fail("%s is not context; it is filled in by tkt" % k)
            ctx.setdefault(k, v)
        # a batch's tickets are its input, not its context, so a second run over a changed lane still finds the first
        tickets = self.batch_tickets(a, ctx) if a.each else []
        if ctx and a.scope != "plugin":
            raise Fail("%s is a %s action, which takes no context" % (name, a.scope))
        ctx_text = "".join("%s=%s\n" % kv for kv in ctx.items())
        running = self.job_active(name, a.scope, tid, ctx_text, page)
        if running:
            return running
        if a.each:
            return self.batch_start(a, ctx, ctx_text, tickets)
        if a.rpc:
            return self.rpc_job_start(a, tid, ctx, ctx_text)
        # filled once to refuse a bad command before a job folder exists, then again with the job's id
        self.job_cmd(a, tid, ctx, page=page)
        job, d = self.new_job()
        cmd = self.job_cmd(a, tid, ctx, page=page, job=job)
        write(d, "action", name)
        write(d, "ticket", tid)
        write(d, "wiki_page", page)
        write(d, "context", ctx_text)
        write(d, "started", "%d\n" % time.time())
        write(d, "cmd", a.shown() if a.uvx else shlex.join(cmd))
        write(
            d,
            "job.json",
            json.dumps(
                {
                    "name": name,
                    "ticket": tid,
                    "wiki_page": page,
                    "argv": cmd,
                    "comment": a.comment,
                    "uvx": a.uvx,
                    "timeout": a.timeout,
                }
            ),
        )
        return self.spawn(job, d, self.job_env(job, name, tid, ctx, page))

    def rpc_job_start(self, a, tid, ctx, ctx_text):
        """An rpc action's job: its plugin's rpc entry run with the method, the context as its params on stdin; what it
        says on stderr is the job's log and its reply on stdout the job's result.json."""
        plugin, method = RPC.fullmatch(a.rpc).group("plugin", "method")
        p = self.plugin(plugin)
        entry = ((p or {}).get("entries") or {}).get("rpc")
        if not entry or p.get("enabled") is False:
            raise Fail("%s calls %s, but the %s plugin has no rpc entry here" % (a.name, a.rpc, plugin))
        runner = {"sh": "bash", "micropy": "micropython", "py": "python3"}.get(entry.rsplit(".", 1)[-1])
        if not runner:
            raise Fail("%s calls %s, whose rpc entry %s has no runner" % (a.name, a.rpc, entry))
        job, d = self.new_job()
        cmd = [runner, entry, method]
        write(d, "action", a.name)
        write(d, "ticket", tid)
        write(d, "wiki_page", "")
        write(d, "context", ctx_text)
        write(d, "started", "%d\n" % time.time())
        write(d, "cmd", "rpc %s" % a.rpc)
        job_json = {"name": a.name, "ticket": tid, "wiki_page": "", "argv": cmd, "comment": False, "uvx": None}
        job_json.update(timeout=a.timeout, stdin=json.dumps(ctx), result=True)
        write(d, "job.json", json.dumps(job_json))
        env = self.job_env(job, a.name, tid, ctx)
        env.update(TKT_PLUGIN_NAME=plugin, TKT_PLUGIN_DIR=os.path.dirname(entry), TKT_PLUGIN_URL="/ext/tkt/plugin/" + plugin)
        return self.spawn(job, d, env)

    def job_cmd(self, a, tid, ctx, batch="", page="", job=""):
        """An action's argv with its placeholders filled; batch names the batch running it, if any."""
        filled = {"ticket": tid, "repo": self.repo, "tkt": self_path(), "batch": batch, "wiki_page": page, "job": job}
        missing = set()

        def fill(m):
            k = m.group(1)
            if k in filled:
                return filled[k]
            if k in ctx:
                return ctx[k]
            missing.add(k)
            return m.group(0)

        cmd = [PLACEHOLDER.sub(fill, w) for w in a.argv]
        missing |= {k for w in cmd for k in CTX_VAR.findall(w) if k not in ctx}
        if missing:
            k = sorted(missing)[0]
            raise Fail("%s needs context %s; pass %s=<value>" % (a.name, k, k))
        return cmd

    def batch_start(self, a, ctx, ctx_text, tickets):
        """A batch job: its supervisor runs the child action's command for each ticket, a few at a time, in threads."""
        job, d = self.new_job()
        write(d, "action", a.name)
        write(d, "ticket", "")
        write(d, "context", ctx_text)
        write(d, "started", "%d\n" % time.time())
        write(d, "cmd", "each of %d ticket(s): %s, %d at a time" % (len(tickets), a.each, a.parallel))
        write(d, "children.json", "[]")
        steps = (a.record or {}).get("steps")
        write(
            d,
            "job.json",
            json.dumps(
                {
                    "name": a.name,
                    "ticket": "",
                    "batch": {
                        "each": a.each,
                        "parallel": a.parallel,
                        "tickets": tickets,
                        "steps": steps if isinstance(steps, list) else None,
                    },
                }
            ),
        )
        return self.spawn(job, d, self.job_env(job, a.name, "", ctx))

    def job_env(self, job, name, tid, ctx, page=""):
        """The environment a job's supervisor runs in: this process's, less a web request's, with tkt's ext folder
        leading the path and the job's own variables."""
        env = {k: v for k, v in os.environ.items() if k not in CGI_VARS and not k.startswith("TKT_CTX_")}
        # TKT_JOB marks every tkt run inside the job, so an agent the action starts learns where it is from tkt itself
        env.update(
            PATH=self.ext_dir + ":" + env.get("PATH", ""),
            TKT_DB=self.repo,
            TKT_JOB=job,
            TKT_JOB_DIR=self.job_dir(job),
            TKT_ACTION=name,
            TKT_TICKET=tid,
            TKT_BIN=self_path(),
            TKT_WIKI_PAGE=page,
        )
        env.update({"TKT_CTX_" + k: v for k, v in ctx.items()})
        return env

    def spawn(self, job, d, env):
        """Start a job's detached supervisor and give the job id. The supervisor is this process forked twice, so it
        outlives a web request with no program started again and no zombie left to reap."""
        self.ext_link()
        r, w = os.pipe()
        first = os.fork()
        if first == 0:
            os.close(r)
            os.setsid()
            if os.fork():
                os._exit(0)
            rc = 1
            try:
                os.write(w, b"%d" % os.getpid())
                os.close(w)
                null = os.open(os.devnull, os.O_RDWR)
                for fd in (0, 1, 2):
                    os.dup2(null, fd)
                os.chdir(self.project)
                os.environ.clear()
                os.environ.update(env)
                supervise(d)
                rc = 0
            finally:
                os._exit(rc)
        os.close(w)
        os.waitpid(first, 0)
        with os.fdopen(r) as f:
            pid = f.read()
        write(d, "pid", "%s\n" % pid)
        return job

    def retired_dir(self):
        """Where clean retires jobs: under the temp dir, one folder per project, so nothing is deleted and the os clears it."""
        return "%s/tkt-jobs/%s" % ((os.environ.get("TMPDIR") or "/tmp").rstrip("/"), os.path.basename(self.project))

    def jobs_clean(self, keep):
        """Retire every finished job but the newest keep; a running job stays, and so does the one cleaning."""
        dest = self.retired_dir()
        ids = self.job_ids()
        n = 0
        for i, job in enumerate(ids, 1):
            if i <= keep or job == os.environ.get("TKT_JOB") or job_state(self.job_dir(job)) == "running":
                continue
            os.makedirs(dest, exist_ok=True)
            shutil.move(self.job_dir(job), os.path.join(dest, job))
            n += 1
        if n:
            return "retired %d job(s) to %s; kept the newest %d" % (n, dest, keep)
        return "nothing to retire; %d job(s), keeping the newest %d" % (len(ids), keep)

    def resolve(self, given):
        """The ten-character id behind a prefix, failing unless exactly one ticket matches."""
        if not given:
            raise Fail("a ticket id is required")
        if re.search("[^0-9a-f]", given):
            raise Fail("not a ticket id: %s" % given)
        hits = self.ticket_ids(given)
        if len(hits) != 1:
            raise Fail("%s matches no single ticket" % given)
        return hits[0]

    def ticket_ids(self, prefix):
        q = "select substr(tkt_uuid,1,10) as id from ticket where tkt_uuid like '%s%%'" % prefix
        try:
            import sqlite3
        except ImportError:
            return [r["id"] for r in json.loads(tkt("sql", "--json", q).stdout or "[]")]
        con = sqlite3.connect("file:%s?mode=ro" % self.repo, uri=True)
        try:
            return [r[0] for r in con.execute(q)]
        finally:
            con.close()


class Action:
    def __init__(
        self,
        name,
        label,
        comment,
        scope,
        icon,
        given,
        argv,
        script=None,
        each=None,
        parallel=1,
        uvx=None,
        record=None,
        rpc=None,
        timeout=None,
    ):
        self.name, self.label, self.comment, self.scope, self.icon, self.given, self.argv = (
            name,
            label,
            comment,
            scope,
            icon,
            given,
            argv,
        )
        # a uvx action hands its record to a plugin's uvx script, by its uri, through that plugin's runner when it has one
        self.uvx, self.record = uvx, record
        # a script action runs in the browser, so it has a script and no argv
        self.script = script
        # a batch action runs the ticket action named by each once per ticket it is given, parallel of them at a time
        self.each, self.parallel = each, parallel
        # an rpc action's job calls a plugin's json-rpc method, its context as the params; timeout ends a job in seconds
        self.rpc, self.timeout = rpc, timeout

    @classmethod
    def of(cls, r):
        """The action a config record makes, or None for one that is not valid."""
        if not isinstance(r, dict):
            return None
        name, scope, command = r.get("name"), r.get("scope") or "auto", r.get("command")
        if not (isinstance(name, str) and NAME.fullmatch(name)) or scope not in SCOPES:
            return None
        icon = r.get("icon")
        icon = icon if isinstance(icon, str) and NAME.fullmatch(icon) else None
        label = tostr(r.get("label") if r.get("label") not in (None, False) else name)
        script = r.get("script")
        each = r.get("each")
        if "command" not in r and isinstance(each, str) and NAME.fullmatch(each):
            par = r.get("parallel")
            par = min(par, PARALLEL_MAX) if isinstance(par, int) and not isinstance(par, bool) and par > 0 else 1
            return cls(
                name,
                label,
                False,
                "project" if scope == "auto" else scope,
                icon,
                [],
                [],
                each=each,
                parallel=par,
                record=r,
            )
        timeout = r.get("timeout")
        timeout = timeout if isinstance(timeout, int) and not isinstance(timeout, bool) and timeout > 0 else None
        rpc = r.get("rpc")
        if "command" not in r and isinstance(rpc, str) and RPC.fullmatch(rpc):
            scope = "plugin" if scope == "auto" else scope
            return cls(name, label, False, scope, icon, [rpc], [], record=r, rpc=rpc, timeout=timeout)
        uvx = r.get("uvx")
        if "command" not in r and isinstance(uvx, str) and UVX.fullmatch(uvx):
            scope = "ticket" if scope == "auto" else scope
            return cls(name, label, r.get("comment") not in (None, False), scope, icon, [], [], uvx=uvx, record=r)
        if "command" not in r and isinstance(script, str) and script.strip():
            if scope == "auto":
                scope = (
                    "wiki"
                    if re.search(r"\bwiki_page\b", script)
                    else "ticket"
                    if re.search(r"\bticket\b", script)
                    else "project"
                )
            return cls(name, label, False, scope, icon, [], [], script)
        if isinstance(command, list) and command:
            given = argv = [tostr(w) for w in command]
        elif isinstance(command, str) and command.strip():
            given = [command]
            argv = ["bash", "-c", PLACEHOLDER.sub(cls._quoted, command)]
        else:
            return None
        if scope == "auto":
            scope = (
                "wiki"
                if any("{wiki_page}" in w for w in given)
                else "ticket"
                if any("{ticket}" in w for w in given)
                else "project"
            )
        return cls(name, label, r.get("comment") not in (None, False), scope, icon, given, argv, timeout=timeout)

    @staticmethod
    def _quoted(m):
        """In a line of bash a placeholder becomes its quoted variable."""
        k = m.group(1)
        return '"$%s"' % {
            "ticket": "TKT_TICKET",
            "repo": "TKT_DB",
            "tkt": "TKT_BIN",
            "batch": "TKT_BATCH",
            "wiki_page": "TKT_WIKI_PAGE",
            "job": "TKT_JOB",
        }.get(k, "TKT_CTX_" + k)

    def shown(self):
        """The command as the list shows it: a script marked as one, a line of bash as written, else the words."""
        if self.script is not None:
            return "js: " + self.script
        if self.each:
            return "each ticket: %s, %d at a time" % (self.each, self.parallel)
        if self.uvx:
            return "uvx: " + self.uvx
        if len(self.argv) == 3 and self.argv[:2] == ["bash", "-c"]:
            return self.argv[2]
        return " ".join(self.argv)


def read(d, name):
    try:
        with open(os.path.join(d, name)) as f:
            return f.read()
    except OSError:
        return None


def write(d, name, text):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)


def job_running(d):
    pid = read(d, "pid")
    if pid is None or os.path.exists(os.path.join(d, "exit")):
        return False
    try:
        os.kill(int(pid), 0)
    except PermissionError:
        return True
    except (OSError, ValueError):
        return False
    return True


PID_GRACE = 60


def pid_pending(d):
    """Whether a job with no pid yet may still get one: only briefly, since a launch killed midway never writes it."""
    try:
        return time.time() - os.path.getmtime(os.path.join(d, "started")) < PID_GRACE
    except OSError:
        return False


def job_state(d):
    """Done once it wrote its exit code, running while its pid lives or briefly before it has one, died otherwise; exit is
    read again after the pid, which a job that just ended has given up."""
    code = read(d, "exit")
    if code is not None:
        return "exit %s" % code.strip()
    if read(d, "pid") is None and pid_pending(d) or job_running(d):
        return "running"
    code = read(d, "exit")
    if code is not None:
        return "exit %s" % code.strip()
    return "died"


def job_posted(d):
    """What became of a job's comment: posted, failed, or not posted for want of a ticket; nothing without one."""
    return (read(d, "posted") or "").strip()


def job_info(d, job, tail=20):
    """A job as plain data, for the status json: what ran, its state, its times, and the last lines of its log."""
    state = job_state(d)
    started = (read(d, "started") or "").strip()
    try:
        finished = int(os.path.getmtime(os.path.join(d, "exit")))
    except OSError:
        finished = None
    log = read(d, "log") or ""
    ctx = dict(kv.partition("=")[::2] for kv in (read(d, "context") or "").splitlines() if "=" in kv)
    info = {
        "id": job,
        "action": read(d, "action") or "",
        "ticket": read(d, "ticket") or "",
        "context": ctx,
        "state": state,
        "running": state == "running",
        "exit": int(state[5:]) if state.startswith("exit ") and state[5:].lstrip("-").isdigit() else None,
        "started": int(started) if started.isdigit() else None,
        "finished": finished,
        "posted": job_posted(d),
        "lines": log.count("\n") + (1 if log and not log.endswith("\n") else 0),
        "tail": tail_lines(log, tail) if tail > 0 else "",
        "verdict": verdict(d),
    }
    if os.path.exists(os.path.join(d, "children.json")):
        info.update(batch_info(d))
    if not info["running"] and os.path.exists(os.path.join(d, "result.json")):
        try:
            info["result"] = json.loads(read(d, "result.json") or "null")
        except ValueError:
            info["result"] = None
    return info


def batch_info(d):
    """A job's parts, a batch's tickets or a run's steps, with each one's state and verdict, and the counts a progress
    bar wants: total, done, ok, failed, and how many gave each verdict word."""
    try:
        with open(os.path.join(d, "children.json")) as f:
            children = json.load(f)
        total = len(children)
    except (OSError, ValueError):
        meta = {"done": 0, "total": 0, "running": []}
        return {
            "children": [],
            "total": 0,
            "done": 0,
            "ok": 0,
            "failed": 0,
            "verdicts": {},
            "progress": {"message": progress_message(meta), "meta": meta},
        }
    finished = [c for c in children if c.get("state") not in ("waiting", "running")]
    ok = sum(c["state"] == "exit 0" for c in finished)
    verdicts = {}
    for c in finished:
        if c.get("verdict"):
            verdicts[c["verdict"]["word"]] = verdicts.get(c["verdict"]["word"], 0) + 1
    running = [str(c.get("part") or c.get("ticket") or "")[:10] for c in children if c.get("state") == "running"]
    meta = {"done": len(finished), "total": total, "running": running}
    return {
        "children": children,
        "total": total,
        "done": len(finished),
        "ok": ok,
        "failed": len(finished) - ok,
        "verdicts": verdicts,
        "progress": {"message": progress_message(meta), "meta": meta},
    }


def progress_message(meta):
    """The line a progress display shows for a job with parts: its count, then the parts running now."""
    count = "%d / %d" % (meta["done"], meta["total"])
    return count + (" · " + ", ".join(meta["running"]) if meta["running"] else "")


def tail_lines(text, n):
    return "".join(text.splitlines(keepends=True)[-n:])


def template(t):
    """A cli agent's command template, as a string or a list of words, else None; None too without the harness."""
    try:
        from libtkt.harness.agent import Agent
    except ImportError:
        return None
    try:
        t = Agent.of(t).command
    except Agent.Exception:
        t = None
    return [tostr(w) for w in t] if isinstance(t, list) else t


def pick_agent(a, conf, plugin):
    """The command template a skill or prompt action runs, each setting looked up in its plugin's before the project's,
    and a name looked up in the harness plugin's agents or classifiers.
    An action with verdicts runs a classifier, the one it names or the default, when one resolves and takes a schema;
    any other action, or one with no classifier, runs the agent it names or the default. A setting may be a template itself."""

    def setting(key):
        for scope in (plugin, conf):
            if isinstance(scope, dict) and scope.get(key) not in (None, ""):
                return scope[key]
        return None

    def resolve(want, kind):
        if template(want):
            return template(want)
        harness = (conf.get("plugins") or {}).get("harness") if isinstance(conf.get("plugins"), dict) else None
        named = harness.get(kind) if isinstance(harness, dict) and isinstance(harness.get(kind), dict) else {}
        return template(named.get(want)) if isinstance(want, str) and template(named.get(want)) else None

    if verdict_words(a):
        use = resolve(a.get("classifier") or setting("classifier"), "classifiers")
        if use and any("{schema}" in w for w in (use if isinstance(use, list) else [use])):
            return use
    return resolve(a.get("agent") or setting("agent"), "agents")


def prompt_file(prompt, base, project=None):
    """The text of an @path prompt, its {plugin_dir} and {project} filled in and a relative path taken from base;
    None when it cannot be read or is blank. A top-level action's plugin_dir is the project."""
    name = prompt.strip()[1:].replace("{plugin_dir}", base).replace("{project}", project or base)
    path = os.path.join(base, os.path.expanduser(name))
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read().strip()
    except OSError:
        return None
    return text or None


def agent_command(a, use):
    """An agent template filled for one action: its prompt, its verdict schema where the template takes one, else a
    closing instruction to give a verdict line, and its input piped in when it has one."""
    if isinstance(a.get("skill"), list):
        text = " ".join(["/tkt {ticket}"] + [tostr(s) for s in a["skill"]])
    else:
        text = a["prompt"]
    words = verdict_words(a)
    takes_schema = any("{schema}" in w for w in (use if isinstance(use, list) else [use]))
    if words and not takes_schema:
        text += "\n\nEnd your reply with one line, VERDICT and then one of: %s." % ", ".join(words)
    schema = json.dumps(verdict_schema(words), separators=(",", ":")) if words else ""
    given = a.get("input") if isinstance(a.get("input"), str) and a["input"].strip() else ""
    from libtkt.harness.agent import Agent

    filled = Agent.fill(use, text, schema)
    if isinstance(use, list):
        # a list runs without a shell, so its input is piped through one that then runs the list
        return ["bash", "-c", given + ' | "$@"', "_"] + filled if given else filled
    return "%s | %s" % (given, filled) if given else filled


def verdict_words(a):
    """The verdict words a prompt or skill action allows, or an empty list."""
    v = a.get("verdicts")
    return [w for w in v if isinstance(w, str) and re.fullmatch(r"\S+", w)] if isinstance(v, list) else []


def verdict_schema(words):
    return {
        "type": "object",
        "properties": {"verdict": {"type": "string", "enum": words}},
        "required": ["verdict"],
        "additionalProperties": False,
    }


def verdict(d):
    """A job's verdict, from its log."""
    return parse_verdict(read(d, "log") or "")


def parse_verdict(log):
    """A verdict in a command's output, as its word and why, or None: from the agent's structured reply, else the last
    verdict line."""
    for line in reversed(log.splitlines()):
        line = line.strip()
        if line.startswith("{") and '"structured_output"' in line:
            try:
                out = json.loads(line).get("structured_output") or {}
            except ValueError:
                break
            if isinstance(out.get("verdict"), str):
                return {"word": out["verdict"], "why": out.get("why") or ""}
            break
    found = VERDICT.findall(log)
    return {"word": found[-1][0], "why": found[-1][1]} if found else None


class Parts:
    """The parts of a job, a batch's tickets or a steps run's steps, each with its state and verdict; children.json
    holds them as they change, and each change is a line of the log, so both kinds show progress the same way."""

    def __init__(self, d, log, names, **each):
        import threading

        self.d, self.log, self.lock = d, log, threading.Lock()
        self.entries = [dict(each, part=n, state="waiting", verdict=None) for n in names]
        write(d, "children.json", json.dumps(self.entries))

    def note(self, c, line, **change):
        with self.lock:
            c.update(change)
            write(self.d, "children.json", json.dumps(self.entries))
            self.log.write("%s: %s\n" % (c["part"], line))

    def ended(self, c, rc, text, v=None):
        """A part's end, by its exit code and output: its verdict, from the output unless given, and its error when it failed."""
        v = v or parse_verdict(text)
        extra = {"error": tail_lines(text, 5).strip()} if rc else {}
        self.note(
            c,
            "exit %d%s"
            % (rc, " -- %s %s" % (v["word"], v["why"]) if v else " -- " + extra.get("error", "").replace("\n", " | ")),
            state="exit %d" % (128 - rc if rc < 0 else rc),
            verdict=v,
            **extra,
        )

    def ok(self):
        return sum(c["state"] == "exit 0" for c in self.entries)


def supervise_batch(d, batch):
    """Run the child action for each ticket in a pool of parallel threads, each with its own ticket in its
    environment; its parts are the tickets. It exits 0 when every child did."""
    from concurrent.futures import ThreadPoolExecutor

    trk = Tracker()
    me = os.path.basename(d)
    a = trk.action(batch["each"])
    with open(os.path.join(d, "log"), "a", buffering=1) as log:
        log.write(
            "%d ticket(s), %s for each, %d at a time\n" % (len(batch["tickets"]), batch["each"], batch["parallel"])
        )
        parts = Parts(d, log, batch["tickets"])
        for c in parts.entries:
            c["ticket"] = c["part"]
        note = parts.note

        def run(c):
            tid = c["ticket"]
            if a.uvx:
                note(c, "running", state="running")
                rc, text = uvx_run(trk, a, tid, only=batch.get("steps"))
            else:
                try:
                    cmd = trk.job_cmd(a, tid, {}, me)
                except Fail as e:
                    note(c, "not started: %s" % e, state="not started", error=str(e))
                    return
                env = dict(os.environ, TKT_ACTION=a.name, TKT_TICKET=tid, TKT_BATCH=me)
                note(c, "running", state="running")
                try:
                    out = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
                    rc, text = out.returncode, out.stdout + out.stderr
                except OSError as e:
                    rc, text = 127, "%s: %s\n" % (cmd[0], e)
            parts.ended(c, rc, text)

        with ThreadPoolExecutor(max_workers=batch["parallel"]) as pool:
            list(pool.map(run, parts.entries))
        ok = parts.ok()
        log.write("done: %d of %d ok\n" % (ok, len(parts.entries)))
    return 0 if ok == len(parts.entries) else 1


def announce(job, kind, rc=None, began=None):
    """An irc event for a job starting or ending, when libtkt and its sinks are there to send one."""
    try:
        from libtkt import event
    except ImportError:
        return
    on = " on %s" % (job.get("ticket") or job.get("wiki_page")) if job.get("ticket") or job.get("wiki_page") else ""
    if job.get("batch"):
        on = " over %d ticket(s)" % len(job["batch"]["tickets"])
    what = "action %s%s" % (job["name"], on)
    if kind == "start":
        message = "%s started" % what
    else:
        message = "%s %s with exit %d in %ds" % (what, "finished" if rc == 0 else "failed", rc, time.time() - began)
        kind = "finish" if rc == 0 else "fail"
    event.emit(
        "irc",
        kind,
        message,
        plugin=PROG,
        module=__name__,
        function="supervise",
        exit=rc,
        action=job["name"],
        tkt_id=job.get("ticket"),
        wiki_page=job.get("wiki_page"),
    )


def supervise(d):
    """Run a job's command into its log, post its comment when it has one, and write its exit code last."""
    with open(os.path.join(d, "job.json")) as f:
        job = json.load(f)
    began, rc = time.time(), 1
    announce(job, "start")
    try:
        rc = run_job(d, job)
    finally:
        announce(job, "end", rc=rc, began=began)


def run_job(d, job):
    if job.get("batch"):
        try:
            rc = supervise_batch(d, job["batch"])
        except Exception as e:
            with open(os.path.join(d, "log"), "a") as log:
                log.write("batch failed: %s: %s\n" % (type(e).__name__, e))
            rc = 1
        write(d, "exit", "%d\n" % rc)
        return rc
    if job.get("uvx"):
        a = Tracker().action(job["name"])
        with open(os.path.join(d, "log"), "w", buffering=1) as log:
            if a:
                rc, text = uvx_run(Tracker(), a, job["ticket"], job.get("wiki_page") or "", d=d, log=log)
            else:
                rc, text = 1, "no action %s\n" % job["name"]
            log.write(text)
    else:
        rc = run_argv(d, job)
    if rc < 0:
        rc = 128 - rc
    if job["comment"] and not job["ticket"]:
        write(d, "posted", "not posted: no ticket\n")
    elif job["comment"]:
        with open(os.path.join(d, "log"), errors="replace") as f:
            body = "action `%s` exited %d\n\n```\n%s```\n" % (job["name"], rc, tail_lines(f.read(), ACTION_TAIL))
        with open(os.path.join(d, "post.log"), "w") as out:
            done = subprocess.run(
                [self_path(), "comment", job["ticket"]], input=body, text=True, stdout=out, stderr=subprocess.STDOUT
            )
        write(
            d,
            "posted",
            "posted to %s\n" % job["ticket"] if done.returncode == 0 else "posting failed; see post.log in the job\n",
        )
    write(d, "exit", "%d\n" % rc)
    return rc


def uvx_run(trk, a, tid, page="", only=None, d=None, log=None):
    """A uvx action on one target, as an exit code and the rest of its log. The runner its plugin registers for the script
    runs each step with what earlier steps resolved, and maps all of it to a verdict; without a runner it is
    one request of the record and target, and the reply's verdict. Given a job folder and its log, the steps are its
    parts, so the job shows progress as a batch does; only limits the steps run."""
    try:
        from libtkt import PLUGINS, Plugin

        found = UVX.fullmatch(a.uvx)
        held = PLUGINS.get(found["plugin"])
        runner = held.runners.get(found["script"]) if held else None
        target = {"ticket": tid, "wiki_page": page}
        from libtkt.actions import Record

        steps = Record(a.record).step_names(only) if runner else [None]
        parts = Parts(d, log, steps) if d and log and steps != [None] else None
        known, asked, text = {}, [], ""
        for i, step in enumerate(steps):
            c = parts.entries[i] if parts else None
            if c:
                parts.note(c, "running", state="running")
            if runner:
                try:
                    got = runner.of_step(a.record, target, step=step, known=known).run()
                    reply = {
                        "data": got.data,
                        "resolved": got.resolved,
                        "unresolved": got.unresolved,
                        "pending": got.pending,
                    }
                except runner.Exception as e:
                    reply = e.response
            else:
                reply = Plugin(found["plugin"]).uvx({"action": a.record, **target}, found["script"])
            rc, line = 1 if reply.get("error") else 0, json.dumps(reply)
            if c:
                parts.ended(
                    c,
                    rc,
                    line,
                    v={"word": "resolved", "why": ", ".join(reply.get("resolved") or [])} if rc == 0 else None,
                )
            else:
                text += ("%s: " % step if step else "") + line + "\n"
            if rc:
                return rc, text
            known.update(reply.get("data") or {})
            asked += (reply.get("resolved") or []) + (reply.get("unresolved") or [])
        if runner:
            v = runner.verdict(a.record, known, asked)
        else:
            v = reply.get("verdict")
        text += "%s\n" % json.dumps({"data": known})
        if isinstance(v, dict) and v.get("word"):
            text += "VERDICT %s %s\n" % (v["word"], v.get("why") or "")
        return 0, text
    except Exception as e:
        return 1, "uvx %s failed: %s: %s\n" % (a.uvx, type(e).__name__, e)


def run_argv(d, job):
    """A job's command into its log, ended with all it started once its timeout passes; an rpc job's stdin is its
    params, and its stdout, the reply, goes to result.json."""
    timeout, given = job.get("timeout"), job.get("stdin")
    with open(os.path.join(d, "log"), "wb") as log:
        out = open(os.path.join(d, "result.json"), "wb") if job.get("result") else log
        try:
            run = subprocess.Popen(
                job["argv"],
                stdin=subprocess.PIPE if given is not None else subprocess.DEVNULL,
                stdout=out,
                stderr=log if job.get("result") else subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                run.communicate(given.encode() if given is not None else None, timeout=timeout)
                rc = run.returncode
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(run.pid, signal.SIGKILL)
                except OSError:
                    pass
                run.wait()
                log.write(("timed out after %ds\n" % timeout).encode())
                rc = 124
        except FileNotFoundError:
            log.write(("%s: command not found\n" % job["argv"][0]).encode())
            rc = 127
        except PermissionError:
            log.write(("%s: permission denied\n" % job["argv"][0]).encode())
            rc = 126
        finally:
            if out is not log:
                out.close()
    return rc
