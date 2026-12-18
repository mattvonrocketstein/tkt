# /// script
# requires-python = ">=3.10"
# dependencies = ["datamodel-code-generator==0.99.0", "pydantic==2.14.4", "pydantic-ai-slim[anthropic,openai,duckduckgo,web-fetch]==2.71.0", "pydantic-ai-harness==0.71.0"]
# ///
"""src:plugin:harness:uvx/aql.py, which with src:plugin:harness:uvx/ail.py is the only code in tkt that imports pydantic
or pydantic-ai. uv runs it on the host's python with the
packages its script header pins; the python inside tkt's binary cannot load them, and never runs this file. It reads
one json request on stdin and writes one json reply on stdout. A request names a json schema and the fields of it to
resolve now; the rest stay pending, so an object can be resolved a few fields at a time, by different prompts or models."""

import sys
import sysconfig

if "cosmo" in (sysconfig.get_config_var("HOST_GNU_TYPE") or "") or sys.prefix.startswith("/zip"):
    sys.exit("src:plugin:harness:uvx/aql.py runs on the host's python through uv, never inside tkt's binary")

import asyncio  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402
import time  # noqa: E402
import types  # noqa: E402

# pydantic-ai prints a banner on its first run unless told not to, which would muddy the reply
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
from datamodel_code_generator import DataModelType, InputFileType, LiteralType, generate  # noqa: E402
from datamodel_code_generator.format import Formatter  # noqa: E402
from pydantic import BaseModel, ValidationError, create_model, model_validator  # noqa: E402
from pydantic_ai import Agent, PromptedOutput, ToolOutput, capture_run_messages  # noqa: E402
from pydantic_ai.messages import ModelResponse, TextPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

ROOT = "Answer"


# the parts pydantic-ai sends a model back with when its reply was rejected, by its older and newer names
RETRY = ("retry-prompt", "retry-feedback")
# what claude's json envelope says of a run, kept in the trace
ENVELOPE = ("duration_ms", "duration_api_ms", "num_turns", "total_cost_usd", "usage", "is_error", "session_id")
# seconds a command model is quiet before the trace says so, and the most between that line and the next
WAITING_FIRST, WAITING_MOST = 5, 30
# each answer's model and usage, or claude's envelope, given back in the reply for the jobs ledger
SPENT = []


class LogFormat(logging.Formatter):
    """A record as libtkt.LogFormat writes one: when, in universal time to the millisecond, its level, its logger and
    its message, then its data as compact json when short, else indented json on lines of its own."""

    def __init__(self):
        super().__init__("%(asctime)s %(levelname)-5s %(name)s: %(message)s")

    def formatTime(self, record, datefmt=None):
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + ".%03dZ" % record.msecs

    def formatMessage(self, record):
        line = super().formatMessage(record)
        data = getattr(record, "data", None)
        if data is None:
            return line
        flat = json.dumps(data, default=str, separators=(", ", ": "))
        return line + (" " + flat if len(flat) <= 100 else "\n" + json.dumps(data, default=str, indent=2))


LOG = logging.getLogger("tkt.uvx.aql")
_handler = logging.StreamHandler(sys.stderr)
_handler.setFormatter(LogFormat())
LOG.addHandler(_handler)
LOG.setLevel(os.environ.get("TKT_LOG_LEVEL", "INFO").upper())
LOG.propagate = False


def trace(event, level=logging.INFO, **fields):
    """One record of the run on stderr, for the caller to collect; stdout stays the reply alone."""
    LOG.log(level, event, extra={"data": fields})


def told(text, n=800):
    """A prompt or reply as a trace line holds it: its length, and its text cut to n characters."""
    s = str(text or "")
    return {"chars": len(s), "text": s if len(s) <= n else s[: n - 1] + "…"}


def runtime():
    """The python running this script and the pinned packages it loaded, by version."""
    from importlib.metadata import PackageNotFoundError, version

    def of(name):
        try:
            return version(name)
        except PackageNotFoundError:
            return None

    names = ("pydantic", "pydantic-ai-slim", "datamodel-code-generator")
    return {"python": sys.executable, "version": sys.version.split()[0], "packages": {n: of(n) for n in names}}


def retries(messages):
    """Each rejection pydantic-ai sent back to the model in a run, as its text."""
    return [
        p.model_response() for m in messages for p in getattr(m, "parts", []) if getattr(p, "part_kind", "") in RETRY
    ]


class Request(Exception):
    """A request this file refuses, said back to the caller as the reply's error."""


def properties(schema):
    if not isinstance(schema, dict):
        raise Request("the schema must be a json object")
    props = schema.get("properties")
    if not isinstance(props, dict) or not props:
        raise Request("the schema must be an object schema with properties")
    return props


def selected(req, schema):
    """The fields a request resolves, in schema order: those it names, else every property the known values leave."""
    props = list(properties(schema))
    if req.get("fields") is not None:
        unknown = [f for f in req["fields"] if f not in props]
        if unknown:
            raise Request("no such field in the schema: %s" % ", ".join(unknown))
        return [f for f in props if f in req["fields"]]
    known = req.get("known") or {}
    return [f for f in props if f not in known]


def sliced(schema, fields, partial):
    """The schema cut down to the fields being resolved, as plain json: its other keys and defs stay, and partial
    drops required, so each field may come back null."""
    out = {k: v for k, v in schema.items() if k not in ("properties", "required", "title")}
    out["title"] = ROOT
    out["properties"] = {f: schema["properties"][f] for f in fields}
    required = [] if partial else [f for f in schema.get("required") or [] if f in fields]
    if required:
        out["required"] = required
    return out


def model_of(schema):
    """A pydantic model for an object schema, from the source datamodel-code-generator writes for it."""
    source = generate(
        json.dumps(schema),
        input_file_type=InputFileType.JsonSchema,
        output_model_type=DataModelType.PydanticV2BaseModel,
        enum_field_as_literal=LiteralType.All,
        disable_timestamp=True,
        formatters=[Formatter.BUILTIN],
    )
    name = "aql_model_" + hashlib.sha256(source.encode()).hexdigest()[:12]
    module = sys.modules.get(name)
    if module is None:
        module = types.ModuleType(name)
        # registered first, so the models' forward references resolve in their own module
        sys.modules[name] = module
        exec(compile(source, "<%s>" % name, "exec"), module.__dict__)
    model = getattr(module, ROOT)
    model.model_rebuild(_types_namespace=module.__dict__)
    return model, source


FENCE = re.compile(r"\A\s*```[\w-]*\n(.*?)\n?```\s*\Z", re.S)
# each cleaner a request may name, applied to every string field before the schema checks it
CLEANERS = {
    "strip": lambda s: s.strip(),
    "unfence": lambda s: FENCE.match(s).group(1) if FENCE.match(s) else s,
}


def cleaned(model, names):
    """The model with the named cleaners run over its string fields before it validates them; as it is without any."""
    unknown = [n for n in names or [] if n not in CLEANERS]
    if unknown:
        raise Request("no such cleaner: %s; expected one of %s" % (", ".join(unknown), ", ".join(CLEANERS)))
    if not names:
        return model

    def clean(cls, data):
        if isinstance(data, dict):
            for name in names:
                data = {k: CLEANERS[name](v) if isinstance(v, str) else v for k, v in data.items()}
        return data

    return create_model(ROOT, __base__=model, __validators__={"clean": model_validator(mode="before")(clean)})


def transcript(messages, info):
    """The run so far as one prompt for a command model: instructions, the request, and any retry feedback."""
    out = [str(info.instructions)] if getattr(info, "instructions", None) else []
    for m in messages:
        if getattr(m, "instructions", None):
            out.append(str(m.instructions))
        for p in getattr(m, "parts", []):
            kind = getattr(p, "part_kind", "")
            if kind in ("system-prompt", "user-prompt"):
                out.append(p.content if isinstance(p.content, str) else "\n".join(str(c) for c in p.content))
            elif kind in RETRY:
                out.append("Your previous reply was rejected:\n" + p.model_response())
            elif kind == "text":
                out.append("Your previous reply:\n" + p.content)
    return "\n\n".join(x for x in out if x)


def envelope(stdout):
    """What claude's json envelope says of its run, when the command printed one; else nothing."""
    try:
        env = json.loads(stdout)
    except ValueError:
        return {}
    return {k: env[k] for k in ENVELOPE if k in env} if isinstance(env, dict) else {}


def spend_envelope(stdout, stderr):
    """Claude's envelope, as it printed it or as its filter logged it, kept for the reply's spent."""
    lines = [stdout.strip()] + stderr.splitlines()[::-1]
    for line in lines:
        if line.startswith("{") and '"modelUsage"' in line:
            try:
                env = json.loads(line)
            except ValueError:
                continue
            if isinstance(env, dict):
                SPENT.append({k: env[k] for k in ("type", "total_cost_usd", "usage", "modelUsage") if k in env})
                return


def spend_messages(messages):
    """Each answer a provider model gave, as its model and usage, kept for the reply's spent; a command model's are
    its envelope's."""
    usage = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")
    for m in messages:
        if isinstance(m, ModelResponse) and m.usage is not None and not (m.model_name or "").startswith("function:"):
            SPENT.append({"model": m.model_name, "usage": {k: getattr(m.usage, k, 0) for k in usage}})


def reply_text(stdout):
    """A command's reply: its structured output when it printed claude's json envelope, else its text."""
    try:
        env = json.loads(stdout)
    except ValueError:
        return stdout.strip()
    if isinstance(env, dict) and env.get("structured_output") is not None:
        return json.dumps(env["structured_output"])
    if isinstance(env, dict) and isinstance(env.get("result"), str):
        return env["result"]
    return stdout.strip()


def last_reply(messages):
    """What the model said last, as its length and its start, for a failure to show what it gave."""
    said = [
        "".join(getattr(p, "content", "") or "" for p in m.parts if p.part_kind == "text")
        for m in messages
        if isinstance(m, ModelResponse)
    ]
    if not said:
        return "it gave no reply"
    text = said[-1].strip()
    return "its last reply was %d chars: %s" % (len(text), json.dumps(text[:160]))


async def streamed(ctx, events):
    """A model's thinking and text written to stderr as they come, so a job's log shows them while it runs."""
    from pydantic_ai.messages import PartDeltaEvent, PartEndEvent, PartStartEvent

    async for e in events:
        if isinstance(e, PartStartEvent) and e.part.part_kind in ("thinking", "text"):
            sys.stderr.write(("thinking: " if e.part.part_kind == "thinking" else "") + (e.part.content or ""))
        elif isinstance(e, PartDeltaEvent) and e.delta.part_delta_kind in ("thinking", "text"):
            sys.stderr.write(e.delta.content_delta or "")
        elif isinstance(e, PartEndEvent) and e.part.part_kind in ("thinking", "text"):
            sys.stderr.write("\n")
        sys.stderr.flush()


class Heard:
    """What a command has said on stderr so far: whether anything, when last, and whether its last line has ended, so
    a trace line never lands inside one of its own."""

    def __init__(self, attempt):
        self.attempt, self.started, self.any, self.ended = attempt, time.monotonic(), False, True
        self.last = self.started

    def take(self, chunk):
        self.last = time.monotonic()
        if not self.any:
            trace("first output", n=self.attempt, seconds=round(self.last - self.started, 2))
        self.any, self.ended = True, chunk.endswith(b"\n")


async def waited(talk, heard, timeout):
    """Until talk is done or timeout seconds pass since heard began: a trace line each time the command has been quiet
    a while, the lines further apart the longer it stays quiet, and none while its last line is unfinished."""
    since, quiet = heard.last, WAITING_FIRST
    while not talk.done():
        now = time.monotonic()
        if now - heard.started >= timeout:
            return
        if heard.last != since:
            since, quiet = heard.last, WAITING_FIRST
        if now - since >= quiet:
            quiet += min(quiet, WAITING_MOST)
            if heard.ended:
                trace(
                    "waiting" if heard.any else "waiting, no output yet",
                    n=heard.attempt,
                    seconds=round(now - heard.started),
                    quiet=round(now - since),
                    timeout=timeout,
                )
        await asyncio.wait({talk}, timeout=min(since + quiet - now, heard.started + timeout - now))


async def talked(proc, given, heard, head=None):
    """A command's stdout, stderr and exit code once it ends, like communicate, with its stderr passed on as it comes
    and told to heard; given goes to head, the command a filter reads, when there is one, and head's exit code counts
    when the filter's is zero."""
    fed = head or proc
    fed.stdin.write(given)
    await fed.stdin.drain()
    fed.stdin.close()
    err = bytearray()

    async def follow():
        while chunk := await proc.stderr.read(4096):
            err.extend(chunk)
            heard.take(chunk)
            sys.stderr.buffer.write(chunk)
            sys.stderr.flush()

    out, _ = await asyncio.gather(proc.stdout.read(), follow())
    code = await proc.wait()
    if head:
        code = await head.wait() if not code else code
    return out, bytes(err), code


async def spawned(argv, filter):
    """A command started, its stdout through filter when one is given, as the process whose output and exit code
    count and the process that takes stdin; the command's own stderr is passed on as it is when it has a filter."""
    pipe = asyncio.subprocess.PIPE
    if not filter:
        proc = await asyncio.create_subprocess_exec(*argv, stdin=pipe, stdout=pipe, stderr=pipe)
        return proc, None
    r, w = os.pipe()
    try:
        head = await asyncio.create_subprocess_exec(*argv, stdin=pipe, stdout=w)
    finally:
        os.close(w)
    try:
        proc = await asyncio.create_subprocess_exec(*filter, stdin=r, stdout=pipe, stderr=pipe)
    finally:
        os.close(r)
    return proc, head


def command_model(template, schema_json, timeout, filter=None):
    """A model that runs an agent command template: {prompt} and {schema} are filled in, and without {prompt} the
    prompt goes on stdin. A string runs under bash with the values quoted; a list runs as it is. A filter, an argv,
    reads its stdout and gives the reply in its place. A nonzero exit from either, or a reply that is empty or null,
    is the command's failure, not an answer to check."""

    async def run(messages, info):
        prompt = transcript(messages, info)
        words = template if isinstance(template, list) else [template]
        piped = not any("{prompt}" in w for w in words)
        if isinstance(template, list):
            argv = [w.replace("{prompt}", prompt).replace("{schema}", schema_json) for w in template]
        else:
            argv = [
                "bash",
                "-c",
                template.replace("{prompt}", shlex.quote(prompt)).replace("{schema}", shlex.quote(schema_json)),
            ]
        attempt, started = sum(isinstance(m, ModelResponse) for m in messages) + 1, time.monotonic()
        trace("attempt", n=attempt, argv0=argv[0], piped=piped, timeout=timeout, prompt_chars=len(prompt))
        trace("attempt prompt", logging.DEBUG, n=attempt, prompt=told(prompt))
        heard = Heard(attempt)
        proc, head = await spawned(argv, filter)
        talk = asyncio.ensure_future(talked(proc, prompt.encode() if piped else b"", heard, head))
        await waited(talk, heard, timeout)
        if not heard.ended:
            sys.stderr.write("\n")
        if not talk.done():
            talk.cancel()
            raise asyncio.TimeoutError("the agent command gave no reply in %g seconds" % timeout)
        out, err, code = talk.result()
        spend_envelope(out.decode(errors="replace"), err.decode(errors="replace"))
        said = reply_text(out.decode(errors="replace"))
        gave = said.strip() not in ("", "null")
        trace(
            "attempted",
            logging.INFO if gave and not code else logging.WARNING,
            n=attempt,
            seconds=round(time.monotonic() - started, 2),
            exit=code,
            reply_chars=len(said),
            stderr=told(err.decode(errors="replace"), 400),
            **envelope(out.decode(errors="replace")),
        )
        trace("attempt reply", logging.DEBUG, n=attempt, reply=told(said))
        why = err.decode(errors="replace")[-400:].strip()
        why = ": " + why if why else ""
        if code:
            raise RuntimeError("the agent command failed (exit %d)%s" % (code, why))
        if not gave:
            raise RuntimeError("the agent command exited 0 and gave no reply%s" % why)
        return ModelResponse(parts=[TextPart(said)])

    return FunctionModel(run, model_name="command")


def user_prompt(req, partial):
    text = str(req.get("prompt") or "Fill in the fields from the input.")
    if req.get("input"):
        text += "\n\nInput:\n" + str(req["input"])
    if req.get("known"):
        text += "\n\nAlready known, for context; do not repeat these:\n" + json.dumps(req["known"], indent=1)
    if partial:
        text += "\n\nLeave a field null when the input does not settle it."
    return text


class Finding(BaseModel):
    claim: str
    cite: str


class Findings(BaseModel):
    findings: list[Finding]


GATHER = """Before anything is answered, gather the evidence the request below needs that it does not already give.
Each text given under a heading below is already in hand and is evidence as it stands: do not look it up again, and
do not search for it. Use your tools only for what lies outside it. Give each finding with the URL, path or command it
came from; with nothing to look up, give an empty list of findings. A lookup that finds nothing is a finding too: when
a path, name or page the given text names is not there, say so, cited by where you looked; that the text is out of
date is evidence. Do not answer the request itself yet.

"""

EVIDENCE_GIVEN = """Evidence comes from two places: each text given under a heading above, cited by that heading as
shown, and the findings below, gathered with tools, cited as each gives it. A finding that something a given text
names is not there outweighs the text, which is then out of date. A search results page is where a finding was looked
for, not a cite. The findings:
"""


def gathered(model, asked, granted, retries, streams, named, settings=None):
    """The prompt with the evidence a tool run gathered for it added: a model granted its capabilities, asked only for
    flat findings as its final tool call, so the full schema is never asked of a run that uses tools. A run that
    gives none, or fails, leaves the given texts as the only evidence."""
    agent = Agent(
        model, output_type=ToolOutput(Findings), retries=retries, capabilities=granted, model_settings=settings
    )
    began = time.monotonic()
    with capture_run_messages() as messages:
        try:
            result = agent.run_sync(GATHER + asked, event_stream_handler=streamed if streams else None)
        except Exception as e:
            # nothing gathered is an answer too: the given texts stay the evidence
            trace(
                "gathered nothing",
                logging.WARNING,
                error="%s: %s" % (type(e).__name__, e),
                seconds=round(time.monotonic() - began, 2),
            )
            result = None
        finally:
            spend_messages(messages)
            for part in (p for m in messages for p in getattr(m, "parts", []) if p.part_kind == "tool-call"):
                trace("tool call", tool=part.tool_name, args=str(part.args)[:300])
    found = [f.model_dump() for f in result.output.findings] if result else []
    cited = {f["cite"] for f in found}
    found += [f for f in missed(messages) if f["cite"] not in cited]
    if result:
        trace("gathered", findings=len(found), usage=result.usage, seconds=round(time.monotonic() - began, 2))
        trace("gathered findings", logging.DEBUG, findings=found)
    return (
        asked
        + "\n\n"
        + EVIDENCE_GIVEN
        + (json.dumps(found, indent=1) if found else "none; the given texts are the evidence.")
    )


# a short tool result saying what was looked for is not there, as file and fetch tools word it
NOT_THERE = re.compile(r"not found|no such|does not exist|not a (?:file|directory)|\b404\b", re.I)


def missed(messages) -> list:
    """Each tool call of a run that failed or was told to retry, as a finding: what was looked for, cited by the call,
    so a lookup that found nothing reaches the answer even when the model leaves it out of its findings."""
    calls = {p.tool_call_id: p for m in messages for p in getattr(m, "parts", []) if p.part_kind == "tool-call"}
    out = []
    for p in (p for m in messages for p in getattr(m, "parts", [])):
        said = p.content if isinstance(getattr(p, "content", None), str) else ""
        failed = p.part_kind == "retry-prompt" or (
            p.part_kind == "tool-return" and (" tool failed: " in said or len(said) < 400 and NOT_THERE.search(said))
        )
        call = calls.get(getattr(p, "tool_call_id", None))
        if not (failed and call and call.tool_name != "final_result"):
            continue
        cite = "%s %s" % (call.tool_name, call.args_as_json_str() if hasattr(call, "args_as_json_str") else call.args)
        out.append(
            {"claim": "looked up, and the tool said: %s" % " ".join(str(said or p.content).split())[:300], "cite": cite}
        )
    return out


def told_errors():
    """A capability that gives a failed tool call's error back to the model as the call's result, so a search that
    finds nothing or a page that will not load is something it can work around, not the end of its run."""
    from pydantic_ai.capabilities import AbstractCapability

    class ToldErrors(AbstractCapability):
        async def on_tool_execute_error(self, ctx, *, call, tool_def, args, error):
            trace("tool failed", logging.WARNING, tool=call.tool_name, error="%s: %s" % (type(error).__name__, error))
            return "The %s tool failed: %s: %s" % (call.tool_name, type(error).__name__, error)

    return ToldErrors()


def capabilities(specs):
    """pydantic-ai capabilities, each made from its class and the arguments beside it, and with any of them, one that
    tells the model of its tools' errors. A bare class name is one of pydantic_ai.capabilities; a dotted one names its
    module, such as pydantic_ai_harness.FileSystem."""
    import importlib

    made = []
    for spec in specs or []:
        args = dict(spec)
        name = args.pop("class", None)
        cls = None
        if isinstance(name, str):
            module, _, attr = name.rpartition(".")
            try:
                cls = getattr(importlib.import_module(module or "pydantic_ai.capabilities"), attr, None)
            except ImportError:
                cls = None
        if not isinstance(cls, type):
            raise Request("no pydantic-ai capability named %r" % name)
        made.append(cls(**args))
    return made + [told_errors()] if made else made


def resolve(req):
    """One request: query asks a model for the selected fields, validate checks given data, schema shows what a model is
    asked for. A response lists the fields resolved, those left unresolved, and those pending for a later request."""
    schema = req.get("schema")
    fields = selected(req, schema)
    if not fields:
        raise Request("nothing to resolve: every field is already known")
    partial = req.get("partial", True) is not False
    known = req.get("known") or {}
    sliced_schema = sliced(schema, fields, partial)
    trace(
        "fields",
        resolving=fields,
        known=list(known),
        pending=[k for k in properties(schema) if k not in fields and k not in known],
        partial=partial,
        clean=req.get("clean") or [],
    )
    trace("schema", logging.DEBUG, schema=sliced_schema)
    sub, source = model_of(sliced_schema)
    sub = cleaned(sub, req.get("clean"))
    op = req.get("op") or "query"
    if op == "schema":
        return {"fields": fields, "schema": sub.model_json_schema(by_alias=True), "source": source}
    if op == "validate":
        data = sub.model_validate(req.get("data") or {}).model_dump(mode="json", by_alias=True)
        trace("validated", data=data)
    elif op == "query":
        model, who = req.get("model"), req.get("who") or ""
        streams = True
        granted = req.get("capabilities") or []
        if granted and isinstance(model, dict) and model.get("command"):
            raise Request("a command model cannot take capabilities; its agent's grants give them")
        granted = capabilities(granted)
        if granted:
            trace("capabilities", names=[type(c).__name__ for c in granted])
        if isinstance(model, dict) and model.get("command"):
            words = model["command"] if isinstance(model["command"], list) else shlex.split(model["command"])
            named = " ".join(words[: words.index("--model") + 2] if "--model" in words[:-1] else words[:1])
            trace("model", who=who, kind="command", command=model["command"], timeout=float(req.get("timeout") or 300))
            model = command_model(
                model["command"],
                json.dumps(sub.model_json_schema(by_alias=True)),
                float(req.get("timeout") or 300),
                model.get("filter"),
            )
            streams = False
        elif isinstance(model, dict) and model.get("base_url"):
            from pydantic_ai.models.openai import OpenAIChatModel
            from pydantic_ai.providers.openai import OpenAIProvider

            named = "%s at %s" % (model.get("model"), model["base_url"])
            trace("model", who=who, kind="openai-compatible", model=model.get("model"), base_url=model["base_url"])
            model = OpenAIChatModel(
                model["model"], provider=OpenAIProvider(base_url=model["base_url"], api_key="local")
            )
        elif not isinstance(model, str) or not model:
            raise Request(
                "a query needs a model, and the config sets no classifier: set classifier in .tkt/tkt.json to a"
                " classifier or agent name, a provider name such as anthropic:claude-haiku-5-5, or a command"
            )
        else:
            named = model
            trace("model", who=who, kind="provider", model=model)
        named = "%s (%s)" % (who, named) if who else named
        settings = {"timeout": float(req.get("timeout") or 300)}
        agent = Agent(
            model, output_type=PromptedOutput(sub), retries=int(req.get("retries", 2)), model_settings=settings
        )
        asked = user_prompt(req, partial)
        if granted:
            asked = gathered(model, asked, granted, int(req.get("retries", 2)), streams, named, settings)
        trace("asks", retries=int(req.get("retries", 2)), prompt_chars=len(asked))
        trace("asks prompt", logging.DEBUG, prompt=told(asked))
        started, ok = time.monotonic(), False
        with capture_run_messages() as messages:
            try:
                result = agent.run_sync(asked, event_stream_handler=streamed if streams else None)
                data = result.output.model_dump(mode="json", by_alias=True)
                ok = True
                trace("answered", data=data, usage=result.usage)
            except Exception as e:
                said = retries(messages)
                why = sorted(set(re.findall(r'"msg":"((?:[^"\\]|\\.)*)"', " ".join(said))))
                if not why:
                    raise Request("%s failed: %s: %s" % (named, type(e).__name__, e)) from e
                raise Request(
                    "%s gave no reply that passed the schema in %d tries: %s; %s"
                    % (named, len(said) + 1, "; ".join(why), last_reply(messages))
                ) from e
            finally:
                spend_messages(messages)
                rejected = retries(messages)
                for n, why in enumerate(rejected, 1):
                    trace("rejected", logging.WARNING, n=n, why=why[-2000:])
                trace("query", ok=ok, attempts=len(rejected) + 1, seconds=round(time.monotonic() - started, 2))
    else:
        raise Request("unknown op %s; expected query, validate or schema" % op)
    props = properties(schema)
    return {
        "data": {k: v for k, v in data.items() if v is not None},
        "resolved": [k for k in fields if data.get(k) is not None],
        "unresolved": [k for k in fields if data.get(k) is None],
        "pending": [k for k in props if k not in fields and k not in known],
    }


def main():
    try:
        req = json.loads(sys.stdin.read() or "{}")
        if not isinstance(req, dict):
            raise Request("the request must be a json object")
        trace("runs", op=req.get("op") or "query", **runtime())
        print(json.dumps(dict(resolve(req), spent=SPENT)))
    except ValidationError as e:
        failed({"error": "the data does not fit the schema", "errors": json.loads(e.json(include_url=False))})
    except (Request, ValueError, KeyError, RuntimeError, asyncio.TimeoutError) as e:
        failed({"error": str(e) or type(e).__name__})
    except Exception as e:
        failed({"error": "%s: %s" % (type(e).__name__, e)})


def failed(reply):
    """A failed request's reply on stdout, said in the trace too, and its exit."""
    trace("failed", logging.ERROR, **reply)
    print(json.dumps(dict(reply, spent=SPENT)))
    sys.exit(1)


if __name__ == "__main__":
    main()
