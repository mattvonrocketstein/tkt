"""jsonrpc's one endpoint: JSON-RPC 2.0 posted here, each method a tkt command called with named params, and its console at the same address. A Microdot app run once for each request."""

import json
import os
import re
import signal
import subprocess
from concurrent.futures import ThreadPoolExecutor
from html import escape as esc

# Microdot comes with the python the tkt binary carries; a host's own python3 has it only if someone installed it there
from microdot.wsgi import Microdot, Response
from urllib.parse import urlsplit

from libtkt import config, said
from libtkt.ircd import util as ircd
from libtkt.ui import card
from libtkt.views import BaseView, serve

NAME = os.environ.get("TKT_PLUGIN_NAME") or "jsonrpc"
app = Microdot()

PARSE, INVALID, NO_METHOD, BAD_PARAMS, INTERNAL = -32700, -32600, -32601, -32602, -32603
# server-defined codes, from the range the spec reserves for them
FORBIDDEN, FAILED = -32001, -32000
# seconds an rpc entry gets to list its methods
LISTING_WAIT = 15

TICKET = "[0-9a-f]{4,40}"
FIELD = "[a-z_]+"
TAG = "[A-Za-z0-9_.-]+"


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def tkt(*args, stdin=None):
    """What the tkt that ran this plugin prints for these arguments; a failure is the caller's error to report."""
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", *args], env=plugin_env(), input=stdin, capture_output=True, text=True
    )
    if done.returncode:
        raise RpcError(FAILED, "tkt %s failed" % args[0], said(done.stderr, failed=True))
    return done.stdout


def need(params, key, pattern=None):
    value = params.get(key)
    if not isinstance(value, str) or not value or (pattern and not re.fullmatch(pattern, value)):
        raise RpcError(BAD_PARAMS, "param %s is missing or malformed" % key)
    return value


# the capabilities that may call a method, any one of them sufficing
WRITE, READ = "wsa", "rsa"


def m_set(p):
    """The ticket named by id takes every other param as a field, each written as tkt set writes one."""
    ticket = need(p, "id", TICKET)
    fields = {k: v for k, v in p.items() if k != "id"}
    if not fields:
        raise RpcError(BAD_PARAMS, "tkt.set names no field")
    for k, v in fields.items():
        if not re.fullmatch(FIELD, k) or not isinstance(v, (str, int, float)):
            raise RpcError(BAD_PARAMS, "bad field %s" % k)
    for k, v in fields.items():
        tkt("set", ticket, k, str(v))
    return {"id": ticket, "set": {k: str(v) for k, v in fields.items()}}


def m_close(p):
    """The ticket named by id closed as tkt close does, its open subtasks too when cascade is true; its resolution
    defaults to Fixed, and comment is the closing comment."""
    ticket, resolution, comment = need(p, "id", TICKET), p.get("resolution", "Fixed"), p.get("comment", "")
    if not isinstance(resolution, str) or not re.fullmatch("[A-Za-z_]+", resolution) or not isinstance(comment, str):
        raise RpcError(BAD_PARAMS, "bad resolution or comment")
    cascade = ["--cascade"] if p.get("cascade") is True else []
    tkt("close", ticket, *cascade, "resolution=%s" % resolution, stdin=comment)
    return {"id": ticket, "cascade": bool(cascade)}


def tag_list(p, key):
    tags = p.get(key, [])
    if not isinstance(tags, list) or not all(isinstance(t, str) and re.fullmatch(TAG, t) for t in tags):
        raise RpcError(BAD_PARAMS, "param %s must be a list of tags" % key)
    return tags


def m_tag(p):
    """The ticket's tags: replaced whole by the tags param, else the ones it has with add gained and remove lost; the tags afterwards."""
    ticket = need(p, "id", TICKET)
    if "tags" in p:
        tags = tag_list(p, "tags")
        tkt("tag", ticket, *(tags or ["--clear"]))
        return {"id": ticket, "tags": tags}
    add, remove = tag_list(p, "add"), tag_list(p, "remove")
    if not add and not remove:
        raise RpcError(BAD_PARAMS, "tkt.tag needs tags, add or remove")
    rows = json.loads(tkt("sql", "--json", "select tags from ticket where tkt_uuid like '%s%%'" % ticket))
    if len(rows) != 1:
        raise RpcError(FAILED, "%s matches no single ticket" % ticket)
    had = (rows[0].get("tags") or "").split()
    tags = [t for t in had if t not in remove and t not in add] + [t for t in add if t not in remove]
    if tags != had:
        tkt("tag", ticket, *(tags or ["--clear"]))
    return {"id": ticket, "tags": tags}


def m_edit(p):
    """The ticket's description replaced whole by the description param, as tkt edit does."""
    ticket, body = need(p, "id", TICKET), p.get("description")
    if not isinstance(body, str) or not body.strip():
        raise RpcError(BAD_PARAMS, "param description must be a non-empty string")
    tkt("edit", ticket, stdin=body)
    return {"id": ticket}


def m_show(p):
    """The ticket named by id, as the markdown tkt show prints."""
    return tkt("show", need(p, "id", TICKET))


def m_sql(p):
    """Rows of the query param as objects; tkt runs the query read-only."""
    return json.loads(tkt("sql", "--json", need(p, "query")))


def m_config(p):
    """The tracker's config, or the value at the dotted path param."""
    path = p.get("path")
    if path is not None and not (isinstance(path, str) and re.fullmatch("[A-Za-z0-9_.-]+", path)):
        raise RpcError(BAD_PARAMS, "param path is malformed")
    return json.loads(tkt("config", *([path] if path else [])))


METHODS = {
    "tkt.set": (WRITE, m_set),
    "tkt.close": (WRITE, m_close),
    "tkt.tag": (WRITE, m_tag),
    "tkt.edit": (WRITE, m_edit),
    "tkt.show": (READ, m_show),
    "tkt.sql": (READ, m_sql),
    "tkt.config": (READ, m_config),
}


def schema(required=(), extra=None, **props):
    """A method's params as a json schema object: each prop a (type, description) pair, extra the schema of any other key."""
    out = {
        "type": "object",
        "properties": {
            k: dict(t if isinstance(t, dict) else {"type": t}, description=d) for k, (t, d) in props.items()
        },
        "required": list(required),
    }
    if extra is not None:
        out["additionalProperties"] = extra
    return out


ID = ("string", "the ticket's id or a unique prefix of it")
TAGS = {"type": "array", "items": {"type": "string"}}
PARAMS = {
    "tkt.set": schema(["id"], {"type": ["string", "number"]}, id=ID),
    "tkt.close": schema(
        ["id"],
        id=ID,
        cascade=("boolean", "close its open subtasks too"),
        resolution=("string", "the resolution, Fixed when left out"),
        comment=("string", "the closing comment, in markdown"),
    ),
    "tkt.tag": schema(
        ["id"],
        id=ID,
        tags=(TAGS, "the whole new set of tags"),
        add=(TAGS, "tags to gain"),
        remove=(TAGS, "tags to lose"),
    ),
    "tkt.edit": schema(["id", "description"], id=ID, description=("string", "the new description, in markdown")),
    "tkt.show": schema(["id"], id=ID),
    "tkt.sql": schema(["query"], query=("string", "a read-only sql query")),
    "tkt.config": schema(path=("string", "a dotted path into the config")),
}


# the methods a call with no params answers in full
BARE = {"tkt.config"}


def describe(published):
    """Each published method: whether it only reads, whether it needs no params, its doc, and its params as a json schema
    where it gives one; a plugin's method that does not describe itself is neither read nor bare."""
    out = [
        {
            "method": m,
            "read": METHODS[m][0] == READ,
            "bare": m in BARE,
            "doc": (METHODS[m][1].__doc__ or "").strip(),
            "params": PARAMS[m],
        }
        for m in published
    ]
    entries = rpc_entries()
    with ThreadPoolExecutor() as pool:
        each = dict(zip(entries, pool.map(described, entries.values())))
    for name, entry in entries.items():
        found = each[name]
        verbs = list(found) if found is not None else listed_by(entry)
        for verb in verbs:
            d = (found or {}).get(verb, {})
            out.append(
                {
                    "method": "%s.%s" % (name, verb),
                    "read": d.get("read") is True,
                    "bare": d.get("bare") is True,
                    "doc": str(d.get("doc") or ""),
                }
            )
            if isinstance(d.get("params"), dict):
                out[-1]["params"] = d["params"]
    return out


def described(entry):
    """An rpc entry's methods by name as it describes them when run with --describe, or None when it cannot."""
    done = listing(entry, "--describe")
    try:
        listed = json.loads(done.stdout) if done.returncode == 0 else None
    except ValueError:
        return None
    if not isinstance(listed, list):
        return None
    return {
        d["method"]: d
        for d in listed
        if isinstance(d, dict) and isinstance(d.get("method"), str) and re.fullmatch(VERB, d["method"])
    }


def enabled():
    """The methods this tracker publishes: those its config lists under this plugin's methods, and that exist here."""
    try:
        listed = config("plugins.%s.methods" % NAME) or []
    except (RuntimeError, ValueError):
        listed = []
    return [m for m in listed if m in METHODS]


def call(req, published):
    """One request object's response, or None for a notification."""
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": INVALID, "message": "invalid request"}}
    rid, notify = req.get("id"), "id" not in req
    try:
        method = req["method"]
        if method == "rpc.discover":
            result = published + contributed()
        elif method == "rpc.describe":
            result = describe(published)
        elif method not in METHODS and not method.startswith(("tkt.", "rpc.")):
            params = req.get("params", {})
            if not isinstance(params, dict):
                raise RpcError(BAD_PARAMS, "params must be named, an object")
            result = plugin_call(method, params)
        else:
            if method not in published:
                raise RpcError(NO_METHOD, "no method %s" % method)
            caps, fn = METHODS[method]
            have = os.environ.get("FOSSIL_CAPABILITIES")
            if have is not None and not set(caps) & set(have):
                raise RpcError(FORBIDDEN, "%s needs one of the capabilities %s" % (method, caps))
            params = req.get("params", {})
            if not isinstance(params, dict):
                raise RpcError(BAD_PARAMS, "params must be named, an object")
            result = fn(params)
    except RpcError as e:
        err = {"code": e.code, "message": e.message}
        if e.data is not None:
            err["data"] = e.data
        return None if notify else {"jsonrpc": "2.0", "id": rid, "error": err}
    except Exception as e:
        return None if notify else {"jsonrpc": "2.0", "id": rid, "error": {"code": INTERNAL, "message": str(e)}}
    return None if notify else {"jsonrpc": "2.0", "id": rid, "result": result}


def plugin_env():
    # fossil answers as a web server while this is set, as it is when tkt runs the page
    return {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}


RUNNERS = {"sh": "bash", "micropy": "micropython", "py": "python3"}
PLUGIN = "[a-z0-9][a-z0-9_-]*"
# a plugin's method, dotted when a concern of it owns the method, as symbolist.xref
VERB = r"[a-z0-9_]+(\.[a-z0-9_]+)*"


def rpc_entries():
    """Each active plugin's rpc entry, by plugin name, as tkt config --plugins finds them; read once a request."""
    if rpc_entries.found is None:
        rpc_entries.found = plugin_rpc_entries()
    return rpc_entries.found


rpc_entries.found = None


def plugin_rpc_entries():
    try:
        found = json.loads(tkt("config", "--plugins"))
    except (RpcError, ValueError):
        return {}
    return {
        p["name"]: p["entries"]["rpc"]
        for p in found.get("plugins") or []
        if p.get("enabled") is not False
        and (p.get("entries") or {}).get("rpc")
        and re.fullmatch(PLUGIN, p["name"])
        and p["name"] not in ("tkt", "rpc", NAME)
    }


def rpc_entry(name):
    return rpc_entries().get(name)


def run_entry(entry, *args, stdin="", timeout=None):
    """One run of an rpc entry, as a finished process. Past timeout seconds it is ended with everything it started, and
    the run comes back failed, so an entry that hangs costs one answer and not every answer after it."""
    name = os.path.basename(os.path.dirname(entry))
    env = dict(
        plugin_env(),
        TKT_PLUGIN_NAME=name,
        TKT_PLUGIN_DIR=os.path.dirname(entry),
        TKT_PLUGIN_URL="/ext/tkt/plugin/" + name,
    )
    argv = [RUNNERS[entry.rsplit(".", 1)[1]], entry, *args]
    # a session of its own, so ending it reaches a child that holds its pipes open
    run = subprocess.Popen(
        argv,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = run.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(run.pid, signal.SIGKILL)
        except OSError:
            pass
        run.communicate()
        return subprocess.CompletedProcess(argv, -1, "", "%s gave no answer within %ds" % (name, timeout))
    return subprocess.CompletedProcess(argv, run.returncode, out, err)


def listing(entry, *args):
    """A run that only lists an entry's methods, which takes a second; one that hangs is ended and tried once more."""
    done = run_entry(entry, *args, timeout=LISTING_WAIT)
    return done if done.returncode != -1 else run_entry(entry, *args, timeout=LISTING_WAIT)


def contributed():
    """The methods other plugins publish, each as plugin.method, from what each rpc entry lists when run bare."""
    entries = rpc_entries()
    with ThreadPoolExecutor() as pool:
        each = dict(zip(entries, pool.map(listed_by, entries.values())))
    return ["%s.%s" % (name, m) for name in entries for m in each[name]]


def listed_by(entry):
    """The method names an rpc entry lists when run bare."""
    done = listing(entry)
    try:
        listed = json.loads(done.stdout) if done.returncode == 0 else []
    except ValueError:
        return []
    return [m for m in listed if isinstance(m, str) and re.fullmatch(VERB, m)] if isinstance(listed, list) else []


def plugin_call(method, params):
    """A method another plugin's rpc entry answers: plugin.method runs that plugin's entry with the method's name."""
    name, _, verb = method.partition(".")
    entry = rpc_entry(name) if re.fullmatch(VERB, verb) else None
    if not entry:
        raise RpcError(NO_METHOD, "no method %s" % method)
    done = run_entry(entry, verb, stdin=json.dumps(params))
    if done.returncode == 2:
        raise RpcError(NO_METHOD, "no method %s" % method)
    if done.returncode:
        raise RpcError(FAILED, "%s failed" % method, said(done.stderr, failed=True))
    try:
        return json.loads(done.stdout) if done.stdout.strip() else None
    except ValueError:
        raise RpcError(INTERNAL, "%s did not answer with json" % method)


def reply(body):
    if body is None or body == []:
        return Response("", 204)
    return Response(json.dumps(body), 200, {"Content-Type": "application/json"})


class Console(BaseView):
    """The rpc console: gamja on the page's own console, its #rpc channel calling this endpoint. Its json is every
    published method, as rpc.describe gives it."""

    at, title = "urn:tkt:plugin:" + NAME, "RPC console"

    def page_json(self, request):
        return describe(enabled())

    def page_html(self, request):
        meta = "Each line a method and its params, called on this endpoint. Try <code>help</code> or <code>tkt.config path=plugins.bots.channels</code>."
        attrs = {"data-nick": ircd.nick(suffix=False)}
        body = card(
            "RPC console", "", kind="tkt-card-frame tkt-rpc-console", attrs=attrs, spa={"footer": False}, meta=meta
        )
        return body + '<script defer src="%s/rpc-console.js"></script>\n' % esc(os.environ.get("SCRIPT_NAME") or "")


Console.route(app)


@app.post("/")
def route_rpc(request):
    """A request or a batch of them; every method writes or reads through tkt, as the command line would."""
    # as tkt's own pages do, a call is refused unless it comes from a page on this server
    if urlsplit(request.headers.get("Referer") or "").netloc != (request.headers.get("Host") or "?"):
        return reply(
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": FORBIDDEN, "message": "refused a request from another site"},
            }
        )
    # a call made for a bot's job, as the mcp server says in the query, since fossil hands a page no headers of its own
    for key, var in (("bot", "TKT_BOT"), ("job", "TKT_JOB")):
        given = request.args.get(key) or ""
        if re.fullmatch(r"[A-Za-z0-9_.-]+", given):
            os.environ[var] = given
    try:
        body = json.loads(request.body.decode("utf-8") if request.body else "")
    except ValueError:
        return reply({"jsonrpc": "2.0", "id": None, "error": {"code": PARSE, "message": "parse error"}})
    # a listing also needs the plugins' entries, read beside the config rather than after it
    lists = any(
        isinstance(r, dict) and r.get("method") in ("rpc.discover", "rpc.describe")
        for r in (body if isinstance(body, list) else [body])
    )
    with ThreadPoolExecutor() as pool:
        early = pool.submit(rpc_entries) if lists else None
        published = enabled()
        if early:
            early.result()
    if isinstance(body, list):
        if not body:
            return reply({"jsonrpc": "2.0", "id": None, "error": {"code": INVALID, "message": "empty batch"}})
        return reply([r for r in (call(req, published) for req in body) if r is not None])
    return reply(call(body, published))


serve(app)
