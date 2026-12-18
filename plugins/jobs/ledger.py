"""A job's folder under .tkt/jobs, as tkt jobs keeps one and its status json reads it, for a runner other than the
jobs plugin's own, imported as from libtkt.jobs import ledger. Only the standard library, as util uses."""

import contextvars
import json
import os
import threading
import time

# the job a thread's run belongs to, so the agent and model it asks are recorded in it
CURRENT = contextvars.ContextVar("tkt_job", default=None)
# a usage record's counts, each by its names in claude's envelope, its per-model usage, /v1, ollama and pydantic-ai
COUNTS = {
    "input_tokens": ("input_tokens", "inputTokens", "prompt_tokens", "prompt_eval_count"),
    "output_tokens": ("output_tokens", "outputTokens", "completion_tokens", "eval_count"),
    "cache_read_tokens": ("cache_read_input_tokens", "cacheReadInputTokens", "cache_read_tokens"),
    "cache_write_tokens": ("cache_creation_input_tokens", "cacheCreationInputTokens", "cache_write_tokens"),
    "cost_usd": ("total_cost_usd", "costUSD", "cost_usd"),
}
# the line a claude filter logs of its result: the envelope without its reply
ENVELOPE = '{"type":"result"'


def current():
    """The job this thread runs, else the one TKT_JOB_DIR names for a process an action started; None outside a job."""
    d = os.environ.get("TKT_JOB_DIR")
    return CURRENT.get() or (Ledger(d) if d and os.path.isfile(os.path.join(d, "job.json")) else None)


def asked(agent: str, model: str) -> None:
    """The agent and model the current job's run asked, joined to its job.json; nothing outside a job."""
    led = current()
    if led is not None and model:
        led.write("job.json", json.dumps(dict(led.job, agent=agent, model=model)))


def counted(usage) -> dict:
    """A usage as one record of counts, whatever api gave it; a count it does not give is left out."""
    if not isinstance(usage, dict):
        return {}
    out = {}
    for k, names in COUNTS.items():
        got = [usage[n] for n in names if isinstance(usage.get(n), (int, float)) and not isinstance(usage[n], bool)]
        if got:
            out[k] = got[0]
    cached = usage.get("prompt_tokens_details")
    if "cache_read_tokens" not in out and isinstance(cached, dict) and isinstance(cached.get("cached_tokens"), int):
        out["cache_read_tokens"] = cached["cached_tokens"]
    return out


def spent(model, usage) -> None:
    """A model's answer and its usage, a line of the current job's usage file and of the job it is a step of; nothing
    outside a job, or for a usage that counts nothing."""
    led, record = current(), counted(usage)
    if led is None or not record:
        return
    line = json.dumps(dict(record, model=model if isinstance(model, str) else "")) + "\n"
    parent = led.job.get("parent")
    up = os.path.join(os.path.dirname(led.dir), parent) if isinstance(parent, str) and parent else None
    for d in filter(None, (led.dir, up)):
        if os.path.isdir(d):
            with open(os.path.join(d, "usage"), "a") as f:
                f.write(line)


def enveloped(env) -> None:
    """What claude's result envelope says each model answered with, spent: by model where it says, else as a whole."""
    if not isinstance(env, dict):
        return
    by_model = env.get("modelUsage")
    if isinstance(by_model, dict) and by_model:
        for model, usage in by_model.items():
            spent(model, usage)
    else:
        spent(env.get("model"), dict(env.get("usage") or {}, total_cost_usd=env.get("total_cost_usd")))


def answered(entries) -> None:
    """What a uvx script's reply says was spent: claude's envelopes, and a model and its usage for each other answer."""
    for e in entries if isinstance(entries, list) else []:
        if isinstance(e, dict) and (e.get("type") == "result" or "modelUsage" in e):
            enveloped(e)
        elif isinstance(e, dict):
            spent(e.get("model"), e.get("usage"))


def logged(text) -> None:
    """The last result envelope a claude filter logged in text, spent."""
    for line in reversed((text or "").splitlines()):
        if line.startswith(ENVELOPE):
            try:
                enveloped(json.loads(line))
            except ValueError:
                pass
            return


def jobs_dir(repo=None) -> str:
    """The jobs folder of the tracker repo names, else the one TKT_DB names; RuntimeError for neither."""
    repo = repo or os.environ.get("TKT_DB")
    if not repo:
        raise RuntimeError("TKT_DB is not set")
    return os.path.join(os.path.dirname(os.path.abspath(repo)), ".tkt", "jobs")


class Ledger:
    """One job's folder: start makes it, the runner writes its pid, log and result as it goes, and finish writes its
    exit code last, which is what marks it done."""

    def __init__(self, d: str, plugin: str = "jobs"):
        self.dir, self.id, self.plugin = d, os.path.basename(d), plugin

    @classmethod
    def start(cls, name, ticket="", wiki_page="", context=None, cmd="", plugin="jobs", root=None, **more) -> "Ledger":
        """A new job of the action name, its folder named as tkt jobs names one so it sorts by its start; more joins
        its job.json, such as the urn it was run for. Its start is announced."""
        root = root or jobs_dir()
        os.makedirs(root, exist_ok=True)
        base = "%s-%d" % (time.strftime("%Y%m%d-%H%M%S"), os.getpid())
        for n in range(1000):
            d = os.path.join(root, base if n == 0 else "%s-%d" % (base, n))
            try:
                os.makedirs(d)
                break
            except FileExistsError:
                continue
        else:
            raise RuntimeError("could not make a job folder under %s" % root)
        led = cls(d, plugin)
        led.write("action", name)
        led.write("ticket", ticket)
        led.write("wiki_page", wiki_page)
        led.write("context", "".join("%s=%s\n" % kv for kv in (context or {}).items()))
        led.write("started", "%d\n" % time.time())
        led.write("cmd", cmd)
        job = {"name": name, "ticket": ticket, "wiki_page": wiki_page, "comment": False, "uvx": None}
        led.write("job.json", json.dumps(dict(job, **more)))
        led.announce("start")
        return led

    def write(self, name: str, text: str) -> None:
        """A file of the job put in place whole, so a reader never finds it empty."""
        path = os.path.join(self.dir, name)
        part = "%s.%d.%d.part" % (path, os.getpid(), threading.get_ident())
        with open(part, "w") as f:
            f.write(text)
        os.replace(part, path)

    def read(self, name: str):
        try:
            with open(os.path.join(self.dir, name), errors="replace") as f:
                return f.read()
        except OSError:
            return None

    @property
    def job(self) -> dict:
        return json.loads(self.read("job.json") or "{}")

    def pid(self, pid=None) -> None:
        """The process running it, this one by default, as its status checks it is alive."""
        self.write("pid", "%d\n" % (pid or os.getpid()))

    def log(self, text: str) -> None:
        with open(os.path.join(self.dir, "log"), "a") as f:
            f.write(text)

    def result(self, data) -> None:
        """What it gave, as its status json's result once it has ended."""
        self.write("result.json", json.dumps(data))

    def finish(self, rc: int) -> None:
        """Its exit code, written last, then its end announced."""
        self.write("exit", "%d\n" % rc)
        self.announce("end", rc)

    def announce(self, kind: str, rc=None) -> None:
        """An irc event for its start or end, worded as tkt jobs words its own, when libtkt and its sinks are there."""
        try:
            from libtkt import event
        except ImportError:
            return
        job = self.job
        on = job.get("ticket") or job.get("wiki_page")
        what = "action %s%s" % (job.get("name"), " on %s" % on if on else "")
        if kind == "start":
            message = "%s started" % what
        else:
            began = (self.read("started") or "").strip()
            took = time.time() - int(began) if began.isdigit() else 0
            message = "%s %s with exit %d in %ds" % (what, "finished" if rc == 0 else "failed", rc, took)
            kind = "finish" if rc == 0 else "fail"
        event.emit(
            "irc",
            kind,
            message,
            plugin=self.plugin,
            module=__name__,
            function="announce",
            exit=rc,
            action=job.get("name"),
            tkt_id=job.get("ticket"),
            wiki_page=job.get("wiki_page"),
            urn=job.get("urn"),
            job=self.id,
        )
