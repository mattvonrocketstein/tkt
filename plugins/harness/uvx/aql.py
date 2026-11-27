# /// script
# requires-python = ">=3.10"
# dependencies = ["datamodel-code-generator==0.99.0", "pydantic==2.14.4", "pydantic-ai-slim[anthropic]==2.71.0"]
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
import os  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402
import time  # noqa: E402
import types  # noqa: E402

# pydantic-ai prints a banner on its first run unless told not to, which would muddy the reply
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
from datamodel_code_generator import DataModelType, InputFileType, LiteralType, generate  # noqa: E402
from pydantic import ValidationError, create_model, model_validator  # noqa: E402
from pydantic_ai import Agent, PromptedOutput, capture_run_messages  # noqa: E402
from pydantic_ai.messages import ModelResponse, TextPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

ROOT = "Answer"


# the parts pydantic-ai sends a model back with when its reply was rejected, by its older and newer names
RETRY = ("retry-prompt", "retry-feedback")
# what claude's json envelope says of a run, kept in the trace
ENVELOPE = ("duration_ms", "duration_api_ms", "num_turns", "total_cost_usd", "usage", "is_error", "session_id")


def trace(event, **fields):
    """One line of the run's trace on stderr, as json, for the caller to collect; stdout stays the reply alone."""
    print(json.dumps(dict({"aql": event}, **fields), default=str), file=sys.stderr, flush=True)


def retries(messages):
    """Each rejection pydantic-ai sent back to the model in a run, as its text."""
    return [
        p.model_response()
        for m in messages
        for p in getattr(m, "parts", [])
        if getattr(p, "part_kind", "") in RETRY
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


def command_model(template, schema_json, timeout):
    """A model that runs an agent command template: {prompt} and {schema} are filled in, and without {prompt} the
    prompt goes on stdin. A string runs under bash with the values quoted; a list runs as it is."""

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
        trace("attempt", n=attempt, prompt_chars=len(prompt))
        proc = await asyncio.create_subprocess_exec(
            *argv, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await asyncio.wait_for(proc.communicate(prompt.encode() if piped else b""), timeout)
        trace(
            "attempted",
            n=attempt,
            seconds=round(time.monotonic() - started, 2),
            exit=proc.returncode,
            reply_chars=len(out),
            **envelope(out.decode(errors="replace")),
        )
        if proc.returncode:
            raise RuntimeError(
                "the agent command failed (exit %d): %s" % (proc.returncode, err.decode()[-400:].strip())
            )
        return ModelResponse(parts=[TextPart(reply_text(out.decode()))])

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


def resolve(req):
    """One request: query asks a model for the selected fields, validate checks given data, schema shows what a model is
    asked for. A response lists the fields resolved, those left unresolved, and those pending for a later request."""
    schema = req.get("schema")
    fields = selected(req, schema)
    if not fields:
        raise Request("nothing to resolve: every field is already known")
    partial = req.get("partial", True) is not False
    sub, source = model_of(sliced(schema, fields, partial))
    sub = cleaned(sub, req.get("clean"))
    op = req.get("op") or "query"
    if op == "schema":
        return {"fields": fields, "schema": sub.model_json_schema(by_alias=True), "source": source}
    if op == "validate":
        data = sub.model_validate(req.get("data") or {}).model_dump(mode="json", by_alias=True)
    elif op == "query":
        model = req.get("model")
        if isinstance(model, dict) and model.get("command"):
            model = command_model(
                model["command"], json.dumps(sub.model_json_schema(by_alias=True)), float(req.get("timeout") or 300)
            )
        elif not isinstance(model, str) or not model:
            raise Request("a query needs a model: a provider name such as anthropic:claude-haiku-5-5, or a command")
        agent = Agent(model, output_type=PromptedOutput(sub), retries=int(req.get("retries", 2)))
        started, ok = time.monotonic(), False
        with capture_run_messages() as messages:
            try:
                data = agent.run_sync(user_prompt(req, partial)).output.model_dump(mode="json", by_alias=True)
                ok = True
            finally:
                rejected = retries(messages)
                for n, why in enumerate(rejected, 1):
                    trace("rejected", n=n, why=why[-2000:])
                trace("query", ok=ok, attempts=len(rejected) + 1, seconds=round(time.monotonic() - started, 2))
    else:
        raise Request("unknown op %s; expected query, validate or schema" % op)
    known = req.get("known") or {}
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
        print(json.dumps(resolve(req)))
    except ValidationError as e:
        print(
            json.dumps({"error": "the data does not fit the schema", "errors": json.loads(e.json(include_url=False))})
        )
        sys.exit(1)
    except (Request, ValueError, KeyError, RuntimeError, asyncio.TimeoutError) as e:
        print(json.dumps({"error": str(e) or type(e).__name__}))
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": "%s: %s" % (type(e).__name__, e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
