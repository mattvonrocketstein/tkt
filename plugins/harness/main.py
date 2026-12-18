"""harness: agents, tools and the agent query language. Its aql commands ask a model for fields of a json schema through
src:plugin:harness:uvx/aql.py, which with src:plugin:harness:uvx/ail.py is the only code in tkt on pydantic and
pydantic-ai."""

import json
import shutil
import sys
from typing import Annotated

try:
    from libtkt import Plugin, Stdin, die, uvx_path
    from libtkt.harness.aql import AQL
except ImportError as e:
    sys.exit(
        "harness: needs libtkt (%s, under %s); use" % (e, sys.executable)
        + " the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

Fields = Annotated[str, "-f", "the fields to resolve, comma-separated; all of them by default"]
Model = Annotated[
    str, "-m", "a classifier or agent name from the config, or a provider name such as anthropic:claude-haiku-5-5"
]

plugin = Plugin(__file__, "agents, tools and aql: answers from agents, checked against a json schema")


def _answer(run):
    """Print what run gives as json, a reply as its data and fields; on the query's Exception, its response, exiting 1."""
    try:
        out = run()
    except AQL.Exception as e:
        print(json.dumps(e.response))
        sys.exit(1)
    if not isinstance(out, dict):
        out = {"data": out.data, "resolved": out.resolved, "unresolved": out.unresolved, "pending": out.pending}
    print(json.dumps(out))


def _read_schema(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        die("cannot read the schema %s: %s" % (path, e))


def _split(fields):
    return [f.strip() for f in fields.split(",") if f.strip()] if fields else None


def _read_json(text, what):
    try:
        return json.loads(text) if text and text.strip() else {}
    except ValueError as e:
        die("%s is not json: %s" % (what, e))


@plugin.command
def aql_query(
    schema,
    *,
    prompt: Annotated[str, "-p", "what to ask"] = "",
    fields: Fields = "",
    model: Model = "",
    known: Annotated[str, "-k", "fields already resolved, as a json object"] = "",
    whole: Annotated[bool, "every field must be resolved"] = False,
    input: Stdin = None,
):
    """Ask a model for some fields of a json schema, from the input on stdin; the response says which are still pending."""
    _answer(
        AQL(
            schema=_read_schema(schema),
            prompt=prompt,
            input=input or "",
            fields=_split(fields),
            known=_read_json(known, "--known"),
            model=model or None,
            partial=not whole,
        ).run
    )


@plugin.command
def aql_validate(
    schema,
    *,
    fields: Fields = "",
    whole: Annotated[bool, "every required field must be there"] = False,
    data: Stdin = None,
):
    """Check a json object on stdin against a schema: the fields it has, or with --whole, all of them."""
    obj = _read_json(data, "the data")
    aql = AQL(schema=_read_schema(schema), fields=None if whole else _split(fields) or list(obj), partial=not whole)
    _answer(lambda: aql.run(data=obj))


@plugin.command
def aql_show(schema, *, fields: Fields = "", whole: Annotated[bool, "as asked with --whole"] = False):
    """The schema a model is held to for these fields, as pydantic writes it."""
    _answer(AQL(schema=_read_schema(schema), fields=_split(fields), partial=not whole).pydantic_schema)


@plugin.command
def aql_where():
    """Where src:plugin:harness:uvx/aql.py runs from, the uv that runs it, and the default model."""
    try:
        model = AQL().sent_model()
    except AQL.Exception as e:
        model = e.response
    return {"uvx": uvx_path(__file__, "aql"), "uv": shutil.which("uv"), "model": model}


@plugin.command
def mchat_up():
    """The mchat service in the foreground, on its port from the config; the mchat service runs this."""
    from libtkt import config
    from libtkt.harness.mchat import service

    port = config("services.mchat.port")
    if not port:
        die("the config gives no services.mchat.port")
    service.run(int(port))


if __name__ == "__main__":
    plugin.main()
