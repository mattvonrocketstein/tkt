"""hub's urn runner, imported as from libtkt.hub import runner: a urn with a field and a helper, as
urn:tkt:ticket:<id>:status;prompt=<name>, answered on the host. The helper makes the field's new value,
Urn.update writes it back, and the run is a job tkt jobs shows, its folder written by libtkt.jobs.ledger. serve takes
urns over http, from the hub's urn socket, and answers with the job at once while the run goes on."""

import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from libtkt.compose import listen_hosts
from libtkt.urn import MAKERS, Urn, UrnStr

ACTION = "urn"
# the activities a comment takes: pulled out into what it is on, or moved
ON_COMMENT = ("extract", "move", "lift")
# where a job's status json is, under the tracker's own pages
STATUS = "/ext/tkt/plugin/jobs/job/%s.json"


def lean(text: str, width: int = 240) -> str:
    """Text on one line, cut to width, for a log line."""
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 1] + "…"


def written(u: Urn) -> str:
    """The field a run on u writes; none for a comment, which only an extract or a move takes."""
    return "" if u.comment else u.field


def target(text: UrnStr) -> Urn:
    """The urn a run is for, of its kind's class; ValueError for one with no field or helper, a tool that is not there,
    or that cannot be written. A comment takes only an extract, which hoists it into what it is on, a move or a lift."""
    u = Urn.parse(text).typed
    if u.comment and u.acted not in ON_COMMENT:
        raise ValueError("a comment takes only self:extract, self:move or self:lift, not %s" % (u.helper or "a write"))
    if u.helper is not None and u.helper.kind == "tool":
        from libtkt import harness

        if not getattr(harness.Tool.resolve(u.helper), "WRITES", True):
            return u
    if u.comment:
        return u
    if not u.field:
        raise ValueError("no field to write in %s" % text)
    if u.helper is None:
        raise ValueError("no prompt, tool or bot to make %s's value in %s" % (u.field, text))
    if not u.updatable:
        raise ValueError("a %s has no field %s to write" % (u.noun, u.field))
    return u


def prompt_text(helper: Urn) -> str:
    """A prompt helper's text, as its urn:tkt:mcp:prompts:<name> resolves."""
    return helper.typed.resolve()


def asked(u: Urn, prompt: str) -> str:
    """A field's value as aql fills it from a prompt, with what u names as its input, held to the tracker's choices."""
    from libtkt.harness import AQL
    from libtkt.jobs import action_schema

    reply = AQL(
        schema=action_schema({u.field: None}), prompt=prompt, input=u.identity.typed.resolve(), fields=[u.field]
    ).run()
    value = (reply.data or {}).get(u.field)
    if value is None:
        raise RuntimeError("the model left %s unset" % u.field)
    return value if isinstance(value, str) else json.dumps(value)


def made_by_tool(u: Urn) -> str:
    """A field's value as its tool gives it: a harness tool is asked a section edit of the field's text, the section
    u's at names, else the whole text; a gateway tool is called with the urn and its field. NotImplementedError for a
    namespace that makes no value here."""
    from libtkt import harness
    from libtkt.mcp.client import Client
    from libtkt.harness import SectionEdit

    tool = u.helper.typed
    found = harness.Tool.resolve(tool)
    if tool.namespace != "mcp" and callable(getattr(found, "run", None)):
        return SectionEdit(u.read_field(u.field) or "", u.at, u.field).run(found)
    if tool.namespace != "mcp":
        raise NotImplementedError("a %s tool makes no value here: %s" % (tool.namespace or "registered", tool))
    result = Client().request(
        "tools/call", {"name": tool.name, "arguments": {"urn": str(u.identity), "field": u.field}}
    )
    if result.get("isError"):
        raise RuntimeError("tool %s failed" % tool)
    return "\n".join(c.get("text", "") for c in result.get("content") or [] if c.get("type") == "text").strip()


def made_by_prompt(u: Urn) -> str:
    return asked(u, prompt_text(u.helper))


# the makers a urn's call asks for a field's new value; a bot answers over irc, so it has none
MAKERS.update(mcp=made_by_prompt, tool=made_by_tool)


def begin(text: UrnStr, root=None, parent: str = "") -> tuple:
    """A run's job, started for a urn target takes, as a step of the job parent names when given; ValueError for one
    it refuses."""
    from libtkt.jobs import ledger

    u = target(text)
    led = ledger.Ledger.start(
        ACTION,
        ticket=u.id if u.kind == "ticket" else "",
        wiki_page=u.id if u.kind == "wiki" else "",
        context={"field": written(u)},
        cmd="urn %s" % u,
        plugin="hub",
        root=root,
        urn=str(u),
        **({"parent": parent} if parent else {}),
    )
    led.pid()
    return led, u


def work(led, u: Urn) -> int:
    """A started run done: the value made, written back, and the job's result and exit code written; its exit code."""
    import libtkt
    from libtkt.jobs import ledger

    libtkt.TRACE_TO.set(lambda line: led.log(line + "\n"))
    ledger.CURRENT.set(led)
    made, field = {}, written(u)
    try:
        if u.acted:
            led.log("running %s\n" % u)
            went = (~u)()
            deleted = u.acted == "delete"
            value, moved = str(went), u.acted in ("move", "lift")
            anchor = "" if deleted else went.at if moved else u.at
            anchor = anchor or ("comment-%s" % went.comment if moved and went.comment else "")
            made = {"deleted": u.at} if deleted else {"made": value, "href": Urn(went.kind, went.id).href}
            made.update({"moved": value} if moved else {})
        elif not field and u.helper is not None and u.helper.kind == "tool":
            from libtkt import harness

            led.log("running %s\n" % u.helper)
            value, made = harness.Tool.resolve(u.helper).make(u)
            anchor = ""
        else:
            # a field write keeps its made value for the job's result, so it is made and written apart
            led.log("making %s with %s\n" % (u.field, u.helper))
            value = u.make_value()
            led.log("writing %s\n" % u.field)
            anchor = u.update(value)
    except Exception as e:
        led.log("failed: %s: %s\n" % (type(e).__name__, e))
        led.result({"urn": str(u), "field": field, "error": str(e)})
        led.finish(1)
        return 1
    led.log("result %s\n" % lean(value))
    led.result(dict({"urn": str(u), "field": field, "value": value, "anchor": anchor}, **made))
    led.finish(0)
    return 0


def step_actions() -> dict:
    """Each urn action by its name: those a tool declares, then those each enabled plugin's config defines under
    urn_actions, read again at each ask, a config one taking the place of a tool's of the same name."""
    from libtkt import config
    from libtkt.harness.tool import tools

    known = tools()
    plugins = [
        c
        for c in (config("plugins", fresh=True) or {}).values()
        if isinstance(c, dict) and c.get("enabled") is not False
    ]
    declared = [a for c in plugins for a in c.get("urn_actions") or []]
    found = [t.action for t in known.values() if t.action] + [inherit(a, known) for a in declared]
    return {a["name"]: a for a in found if isinstance(a, dict) and a.get("name")}


def inherit(action, known) -> dict:
    """A config action as it is offered: one that sets no tags takes the tags of the tools its steps run, in turn."""
    if not isinstance(action, dict) or action.get("tags"):
        return action
    found = [m for s in action.get("steps") or [] for m in re.findall(r";tool=([\w/:.-]+)", str(s.get("urn", "")))]
    used = [m.rpartition(":")[2] for m in found if not m.startswith("self:")]
    tags = [t for name in used if name in known for t in known[name].extra.get("tags") or []]
    return dict(action, tags=list(dict.fromkeys(tags))) if tags else action


def filled(template: str, lineage: list[UrnStr]) -> UrnStr:
    """A step's urn from its template: the urn the action was run on, and the last urn of the lineage so far."""
    return template.replace("{last_urn}", lineage[-1]).replace("{urn}", lineage[0])


def left(u: Urn, result: dict) -> UrnStr:
    """The urn a step's run adds to the lineage: what it made, else what it wrote to, without its helper."""
    return result.get("made") or str(u.bare())


def begin_steps(name: str, text: UrnStr, root=None) -> tuple:
    """A step action's job, started for the urn it is run on; ValueError for an action hub's config does not define,
    one with no steps, or text that is no urn."""
    from libtkt.jobs import ledger

    from libtkt.urn import fits

    action = step_actions().get(name)
    if action is None or not action.get("steps"):
        raise ValueError("no urn action %s with steps" % name)
    first = Urn.parse(text)
    given = action.get("urn")
    patterns = [p for p in (given if isinstance(given, list) else [given]) if isinstance(p, str)]
    # params such as an asked one's or instructions are the run's own, so the urn is also matched by its address alone
    bare = Urn(
        first.kind, first.id, first.view, {k: v for k, v in first.params.items() if k in ("at", "field", "comment")}
    )
    if not fits(patterns, first) and not fits(patterns, bare):
        raise ValueError("urn action %s is not for %s" % (name, first))
    led = ledger.Ledger.start(
        ACTION,
        ticket=first.id if first.kind == "ticket" else "",
        wiki_page=first.id if first.kind == "wiki" else "",
        context={"action": name},
        cmd="urn %s %s" % (name, first),
        plugin="hub",
        root=root,
        urn=str(first),
        steps=name,
    )
    led.pid()
    return led, action, first


def work_steps(led, action: dict, first: Urn, root=None) -> int:
    """A started step action done: each step run in turn as a job of its own, on a urn filled from the lineage, which
    each step's run adds to; a step that is refused or fails ends it there, with what earlier steps wrote kept. The
    job's result is the lineage and each step's job; its exit code."""
    lineage, ran, said = [str(first)], [], {"urn": str(first), "action": action["name"]}
    steps = action["steps"]
    led.log(
        "%s · urn action on a %s · %d step%s\ninput %s\n"
        % (
            action["name"],
            "comment" if first.comment else "section" if first.at else first.kind,
            len(steps),
            "" if len(steps) == 1 else "s",
            first,
        )
    )
    for n, step in enumerate(steps):
        name = step.get("name") or "step %d" % (n + 1)
        text = filled(str(step.get("urn") or ""), lineage)
        try:
            sub, u = begin(text, root, led.id)
        except (ValueError, NotImplementedError) as e:
            rc, result = 1, {"error": str(e)}
            ran.append({"name": name, "urn": text, "exit": rc})
        else:
            led.log("%s: %s as job %s\n" % (name, text, sub.id))
            rc = work(sub, u)
            result = json.loads(sub.read("result.json") or "{}")
            ran.append({"name": name, "urn": text, "job": sub.id, "exit": rc})
        if rc:
            error = "%s failed: %s" % (name, result.get("error") or "exit %d" % rc)
            led.log(error + "\n")
            led.result(dict(said, lineage=lineage, steps=ran, error=error))
            led.finish(1)
            return 1
        lineage.append(left(u, result))
    led.log("result %s\n" % " → ".join(lineage))
    # where a last step's move landed goes along, so the page can go there
    landed = {k: result[k] for k in ("moved", "href", "anchor") if result.get(k)} if result.get("moved") else {}
    led.result(dict(said, lineage=lineage, steps=ran, value=lineage[-1], **landed))
    led.finish(0)
    return 0


def start(text: UrnStr, root=None, action: str = "") -> dict:
    """A run begun and left going in a thread, as the job its caller waits on with ended, polls, or hears end over
    #events; with an action, that step action's run on the urn."""
    if action:
        led, found, first = begin_steps(action, text, root)
        threading.Thread(target=work_steps, args=(led, found, first, root), daemon=True).start()
    else:
        led, u = begin(text, root)
        threading.Thread(target=work, args=(led, u), daemon=True).start()
    return {"job": led.id, "status": STATUS % led.id}


def ended(job: str, root=None, timeout: float = 600, wait: float = 0) -> dict:
    """A job of this runner once it has ended, as its exit code and result; ValueError for a job it does not have, or
    one still running when the timeout is up. With a wait, a job still running after that many seconds is answered as
    running, for a caller that asks again."""
    from libtkt.jobs import ledger

    if not re.fullmatch(r"\d{8}-\d{6}-\d+(-\d+)?", job or ""):
        raise ValueError("not a job id: %r" % job)
    led = ledger.Ledger(os.path.join(root or ledger.jobs_dir(), job), plugin="hub")
    if led.job.get("name") != ACTION:
        raise ValueError("no urn job %s" % job)
    began = time.monotonic()
    until = began + timeout
    while led.read("exit") is None:
        if wait and time.monotonic() > began + wait:
            return {"job": job, "status": STATUS % job, "running": True}
        if time.monotonic() > until:
            raise ValueError("job %s is still running after %ds" % (job, timeout))
        time.sleep(0.2)
    rc = int((led.read("exit") or "1").strip() or 1)
    return {"job": job, "status": STATUS % job, "exit": rc, "result": json.loads(led.read("result.json") or "{}")}


RUNNERS = {"sh": "bash", "micropy": "micropython", "py": "python3"}


def rpc_entry(plugin: str) -> str:
    """An enabled plugin's rpc entry, read fresh, since this service outlives a change of plugins; ValueError for none."""
    from libtkt import tkt

    found = json.loads(tkt("config", "--plugins") or "{}").get("plugins") or []
    p = next((p for p in found if p.get("name") == plugin and p.get("enabled") is not False), None)
    entry = ((p or {}).get("entries") or {}).get("rpc")
    if not entry or entry.rsplit(".", 1)[-1] not in RUNNERS:
        raise ValueError("no method %s.*; the %s plugin has no rpc entry here" % (plugin, plugin))
    return entry


def rpc_stream(method: str, params: dict, say) -> None:
    """A plugin's rpc method run as the jsonrpc plugin runs it, each line of its stderr said as {"log"} while it runs,
    then {"result"} or {"error"} with the jsonrpc plugin's codes."""
    import subprocess

    from libtkt import host_env, said

    plugin, _, verb = method.partition(".")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", plugin) or not re.fullmatch(r"[a-z0-9_]+", verb):
        return say({"error": {"code": -32601, "message": "no method %s" % method}})
    try:
        entry = rpc_entry(plugin)
    except ValueError as e:
        return say({"error": {"code": -32601, "message": str(e)}})
    env = dict(
        host_env(),
        TKT_PLUGIN_NAME=plugin,
        TKT_PLUGIN_DIR=os.path.dirname(entry),
        TKT_PLUGIN_URL="/ext/tkt/plugin/" + plugin,
    )
    run = subprocess.Popen(
        [RUNNERS[entry.rsplit(".", 1)[-1]], entry, verb],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    out = []
    reader = threading.Thread(target=lambda: out.append(run.stdout.read()), daemon=True)
    reader.start()
    run.stdin.write(json.dumps(params))
    run.stdin.close()
    err = []
    for line in run.stderr:
        err.append(line)
        say({"log": line.rstrip("\n")})
    rc = run.wait()
    reader.join()
    text = "".join(out)
    if rc == 2:
        return say({"error": {"code": -32601, "message": "no method %s" % method}})
    if rc:
        return say(
            {"error": {"code": -32000, "message": "%s failed" % method, "data": said("".join(err), failed=True)}}
        )
    try:
        say({"result": json.loads(text) if text.strip() else None})
    except ValueError:
        say({"error": {"code": -32603, "message": "%s did not answer with json" % method}})


class Handler(BaseHTTPRequestHandler):
    """A posted urn answered with its job, a posted job answered once it ends, a posted rpc call answered as a stream
    of json lines, or a 400 with the reason any is refused."""

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            if body.get("rpc"):
                return self.stream(str(body["rpc"]), body.get("params") if isinstance(body.get("params"), dict) else {})
            if body.get("job"):
                code, reply = 200, ended(str(body["job"]), wait=float(body.get("wait") or 0))
            else:
                code, reply = 200, start(str(body.get("urn") or ""), action=str(body.get("action") or ""))
        except (ValueError, NotImplementedError) as e:
            code, reply = 400, {"error": str(e)}
        data = json.dumps(reply).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def stream(self, method, params):
        """An rpc call's lines, each flushed as it comes, the reply ending when the call does."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()

        def say(msg):
            try:
                self.wfile.write((json.dumps(msg) + "\n").encode())
                self.wfile.flush()
            except OSError:
                pass

        rpc_stream(method, params, say)

    def log_message(self, format, *args):
        pass


def serve(port: int) -> None:
    """The runner on each address the hub's containers and the host reach it at, until it is stopped."""
    servers = [ThreadingHTTPServer((host, port), Handler) for host in listen_hosts()]
    for server in servers[1:]:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    servers[0].serve_forever()
