"""openspec's command, tkt spec by its cli_name: OpenSpec from docker-compose.yml, its openspec folder the tracker's .tkt/openspec, which
tkt alone drives and which is made again from the config on each call. Its propose has a model write a ticket's
proposal into the ticket's change and puts it on the ticket as a comment."""

import json
import os
import re
import shlex
import shutil
import sys

from libtkt import Plugin, config, die, log, note, tkt
from libtkt.urn import Urn

plugin = Plugin(__file__)
stack = plugin.compose
ROOT = os.path.dirname(os.path.abspath(os.environ.get("TKT_DB") or "."))
HOME = os.path.join(ROOT, ".tkt", "openspec")
# the schema a config with templates forks spec-driven into
FORK = "tkt"
stack.env = lambda _: {
    "OPENSPEC_VERSION": str(config("plugins.openspec.version") or die("plugins.openspec.version is not set")),
    "OPENSPEC_HOME": HOME,
    "OPENSPEC_UID": str(os.getuid()),
    "OPENSPEC_GID": str(os.getgid()),
    "COMPOSE_PROGRESS": "quiet",
}

# each subcommand and the artifact it writes
STEPS = {"propose": "proposal", "design": "design", "tasks": "tasks", "task": "tasks"}
USAGE = "usage: tkt spec propose|design|tasks [-n] <urn> | tkt spec -- <openspec args> | tkt spec init [--build]"
HELP = {
    "name": "spec",
    "summary": "OpenSpec under docker, over the tracker's .tkt/openspec",
    "commands": [
        {
            "name": "propose",
            "args": "[-n] <urn>",
            "summary": "write the ticket's proposal from its text, or a section's, into its change and comment it; -n prints the prompt and writes nothing",
        },
        {"name": "design", "args": "[-n] <urn>", "summary": "write the change's design.md, as propose does"},
        {
            "name": "tasks",
            "args": "[-n] <urn>",
            "summary": "write the change's tasks.md, as propose does; task is the same",
        },
        {"name": "--", "args": "<openspec args>", "summary": "openspec with these arguments"},
        {
            "name": "init",
            "args": "[--build]",
            "summary": "build the image, then make .tkt/openspec from the config; --build only builds",
        },
    ],
}


def ticket_urn(text):
    """The ticket urn a bare ticket id or a urn names; an exit for anything else."""
    if re.fullmatch(r"[0-9a-fA-F]{4,64}", text):
        text = "urn:tkt:ticket:" + text
    try:
        urn = Urn.parse(text)
    except ValueError as e:
        die(str(e), 2)
    if urn.kind != "ticket":
        die("not a ticket urn: %s" % text, 2)
    return urn


def openspec(*args, **kw):
    """openspec with these arguments in a fresh container; with keywords, captured as subprocess.run takes them."""
    tty = not kw and sys.stdin.isatty() and sys.stdout.isatty()
    return stack.run("--rm", "--quiet-pull", *([] if tty else ["-T"]), "cli", *args, **kw)


def run(*args):
    """openspec with these arguments, captured; an exit when it fails."""
    log("spec").info("openspec %s" % " ".join(shlex.quote(str(a)) for a in args))
    done = openspec(*args, capture_output=True, text=True)
    if done.returncode:
        die("openspec %s failed: %s" % (" ".join(args), (done.stderr or done.stdout).strip()))
    return done.stdout


def call(key, fields):
    """The openspec command plugins.openspec.<key> names, filled from fields, run for its json."""
    return json.loads(
        run(
            *[
                str(a).format(**fields)
                for a in config("plugins.openspec." + key) or die("plugins.openspec.%s is not set" % key)
            ]
        )
    )


def prepare():
    """.tkt/openspec's config made from plugins.spec: its schema, context and rules over openspec's defaults, and with
    templates, spec-driven forked and their files written over the fork's. The schema's name, which every call passes,
    since a change's own metadata would otherwise outrank the config."""
    os.makedirs(HOME, exist_ok=True)
    templates = config("plugins.openspec.templates") or {}
    schema = config("plugins.openspec.openspec_schema") or {}
    made = {"schema": FORK if templates or schema else config("plugins.openspec.schema") or "spec-driven"}
    made.update({k: config("plugins.openspec." + k) for k in ("context", "rules") if config("plugins.openspec." + k)})
    with open(os.path.join(HOME, "config.yaml"), "w") as f:
        json.dump(made, f, indent=2)
    if made["schema"] != FORK:
        return made["schema"]
    run("schema", "fork", config("plugins.openspec.schema") or "spec-driven", FORK, "--force", "--json")
    for name, text in templates.items():
        with open(os.path.join(HOME, "schemas", FORK, "templates", os.path.basename(name)), "w") as f:
            f.write(text.rstrip() + "\n")
    if schema:
        overlay(os.path.join("schemas", FORK, "schema.yaml"), schema)
    return FORK


# a yaml file under the openspec folder with an object laid over it: objects merge by key, a list of objects with ids by id, anything else is replaced
OVERLAY = """
const fs = require('fs'), Y = require(require.resolve('yaml', {paths: ['/usr/local/lib/node_modules/@fission-ai/openspec']}));
const file = '/workspace/openspec/' + process.argv[1], over = JSON.parse(process.argv[2]);
const obj = v => v && typeof v === 'object' && !Array.isArray(v);
function merge(a, b) {
  if (Array.isArray(a) && Array.isArray(b) && b.every(x => obj(x) && 'id' in x)) {
    const out = a.slice();
    b.forEach(x => { const i = out.findIndex(y => obj(y) && y.id === x.id); if (i < 0) out.push(x); else out[i] = merge(out[i], x); });
    return out;
  }
  if (obj(a) && obj(b)) { const out = Object.assign({}, a); Object.keys(b).forEach(k => { out[k] = merge(a[k], b[k]); }); return out; }
  return b;
}
fs.writeFileSync(file, Y.stringify(merge(Y.parse(fs.readFileSync(file, 'utf8')), over), {lineWidth: 0}));
"""


def overlay(path, over):
    """The yaml file at path under the openspec folder, with over laid on it as openspec's own reader parses it."""
    done = stack.run(
        "--rm",
        "--quiet-pull",
        "-T",
        "--entrypoint",
        "node",
        "cli",
        "-e",
        OVERLAY,
        path,
        json.dumps(over),
        capture_output=True,
    )
    if done.returncode:
        die("could not lay plugins.openspec.openspec_schema over %s: %s" % (path, (done.stderr or done.stdout).strip()))


def request(urn):
    """The ticket's title, and the text the urn names: its description, or the section of it."""
    from libtkt import markdown

    rows = json.loads(
        tkt(
            "sql",
            "--json",
            "select coalesce(title,'') as title from ticket where tkt_uuid like '%s%%'" % urn.id.replace("'", ""),
        )
        or "[]"
    )
    if len(rows) != 1:
        die("no one ticket %s" % urn.id)
    text = urn.typed.read_field("description") or ""
    return rows[0]["title"], markdown.body(text, urn.at) if urn.at else text


def fence(text, lang=""):
    """Text in a code fence longer than any backtick run inside it."""
    ticks = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", text)), default=0))
    return "%s%s\n%s\n%s" % (ticks, lang, text.rstrip(), ticks)


def write(artifact, urn, dry):
    """The ticket's change made when missing, and one of its artifacts written by a model from openspec's
    instructions, with the ticket's text as the request and the change's other documents to read; the comment that
    says so, or with dry the prompt alone."""
    title, text = request(urn)
    fields = {"id": urn.id, "section": urn.at or "", "title": title}
    fields["change"] = str(config("plugins.openspec.change") or "{id}").format(**fields)
    fields["schema"] = prepare()
    folder = os.path.join(HOME, "changes", fields["change"])
    if not os.path.isdir(folder):
        call("create", fields)
    got = call("instructions", dict(fields, artifact=artifact))
    if "*" in got["outputPath"]:
        die("%s is many files (%s), which tkt spec does not write" % (artifact, got["outputPath"]))
    path = os.path.join(HOME, os.path.relpath(got["resolvedOutputPath"], "/workspace/openspec"))
    deps = [
        "- %s (`%s`): %s" % (d["id"], d["path"], "written" if d.get("done") else "not written yet")
        for d in got.get("dependencies") or []
    ]
    parts = ["**Instructions**\n\n%s" % fence(got.get("instruction", ""), "markdown")]
    for key in ("context", "rules"):
        if got.get(key):
            parts.append(
                "**%s**\n\n%s"
                % (key.title(), fence(got[key] if isinstance(got[key], str) else json.dumps(got[key], indent=2)))
            )
    parts.append("**Template**\n\n%s" % fence(got.get("template", ""), "markdown"))
    shown = "\n\n".join(parts) + "\n"
    if deps:
        shown += "\n**Depends on**, in `%s`\n\n%s\n" % (os.path.relpath(folder, ROOT), "\n".join(deps))
    log("spec").info(
        "%s %s" % (artifact, fields["change"]),
        extra={
            "data": {
                k: got.get(k) for k in ("schemaName", "instruction", "context", "rules", "template", "dependencies")
            }
        },
    )
    if dry:
        return shown
    prompt = (
        "%s\n\n**Ticket** %s, %s\n\n%s\n\nThe project's files are in the current folder, yours to read, not to change; the change's documents are in %s.\n"
        % (shown, urn, title, fence(text, "markdown"), os.path.relpath(folder, ROOT))
    )
    model = config("plugins.openspec.model")
    schema = os.path.join(plugin.dir, "artifact.schema.json")
    os.chdir(ROOT)
    out = tkt("harness", "aql-query", schema, "--whole", *(["-m", model] if model else []), stdin=prompt)
    content = json.loads(out.strip().splitlines()[-1])["data"]["content"]
    with open(path, "w") as f:
        f.write(content.rstrip() + "\n")
    src = "urn:tkt:src:fs::" + os.path.relpath(path, ROOT).replace(os.sep, "/")
    note("wrote %s" % src)
    refs = ["- %s" % src] + (["- %s" % urn] if urn.at else [])
    return "%s\n\n## Reference\n\n%s\n" % (content.rstrip(), "\n".join(refs))


def main(args):
    if not args or args[0] in ("help", "-h", "--help"):
        print(json.dumps(HELP) if args else USAGE)
        return 0
    if args[0] == "init":
        if args[1:] not in ([], ["--build"]):
            die(USAGE, 2)
        if not shutil.which("docker"):
            note("docker is not on PATH, so openspec is not set up")
            return 0
        rc = stack.build("--quiet")
        if not rc and not args[1:]:
            prepare()
        return rc
    if args[0] == "--":
        prepare()
        return openspec(*args[1:])
    if args[0] not in STEPS:
        die(USAGE, 2)
    dry = "-n" in args[1:]
    rest = [a for a in args[1:] if a != "-n"]
    if len(rest) != 1:
        die(USAGE, 2)
    urn = ticket_urn(rest[0])
    text = write(STEPS[args[0]], urn, dry)
    if dry:
        print(text)
        return 0
    step = next(k for k, v in STEPS.items() if v == STEPS[args[0]])
    tkt("comment", urn.id, "as=plugin:openspec", "actor=%s" % plugin.tool(step), stdin=text)
    note("commented on ticket %s" % urn.id)
    return 0


sys.exit(main(sys.argv[1:]))
