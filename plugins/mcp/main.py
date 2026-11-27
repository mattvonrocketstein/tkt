"""mcp's command, tkt mcp: runs the mcpjungle gateway in docker as a tkt service, rebuilt on every start from the servers the config names."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

try:
    from libtkt import Plugin, die, note
    from libtkt import mcp as mcplib
    from libtkt.urn import Src
except ImportError:
    sys.exit("mcp: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)")

plugin = Plugin("mcp", "an MCP gateway in front of the configured servers")
stack = mcplib.plugin.compose
gateway = stack["gateway"]

PLUGIN_DIR = os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("TKT_DB") or ""
STATE = os.path.join(os.path.dirname(REPO), ".tkt", "mcp")
TKT = os.environ.get("TKT_SELF") or "tkt"
LIMIT = 60

# where the container finds the host's tkt binary and the links that run each tool it carries
IN_BIN = "/opt/tkt/bin"
IN_STATE = "/state"
IN_REGISTRY = "http://127.0.0.1:8080"
TOOL = re.compile(r"^\{([a-z0-9]+)\}$")
PROMPT_NAME = re.compile(r"^[A-Za-z0-9_-]+$")


def tkt_json(*args):
    done = subprocess.run([TKT, *args], capture_output=True, text=True, timeout=LIMIT)
    if done.returncode != 0:
        die(done.stderr.strip() or "tkt %s failed" % " ".join(args))
    return json.loads(done.stdout or "null")


def config(path, default=None):
    value = tkt_json("config", path)
    return default if value is None else value


def port():
    """The hub's ingress port, which carries the gateway at /mcp."""
    return int(config("services.hub.port", 18096))


def skill_parts(folder):
    """A plugin's skill components in the order tkt's skill_md uses: skill/*.md and *.prompt by name less extension, a lone skill.md as main."""
    parts = []
    if os.path.isfile(os.path.join(folder, "skill.md")):
        parts.append(("main", os.path.join(folder, "skill.md")))
    tier = os.path.join(folder, "skill")
    if os.path.isdir(tier):
        for n in os.listdir(tier):
            stem, ext = os.path.splitext(n)
            if ext in (".md", ".prompt") and os.path.isfile(os.path.join(tier, n)):
                parts.append((stem, os.path.join(tier, n)))
    parts = [path for _, path in sorted(parts, key=lambda p: (p[0].encode(), p[1].encode()))]
    return parts + prompt_parts(folder)


def prompt_parts(folder):
    """A plugin's action prompts, prompts/*.prompt and *.md by name; the skill leaves these out."""
    tier = os.path.join(folder, "prompts")
    if not os.path.isdir(tier):
        return []
    return [
        os.path.join(tier, n)
        for n in sorted(os.listdir(tier), key=str.encode)
        if os.path.splitext(n)[1] in (".md", ".prompt") and os.path.isfile(os.path.join(tier, n))
    ]


def skill_files():
    """The skill components of each enabled plugin, in the order tkt lists them."""
    plugins = tkt_json("config", "--plugins").get("plugins", [])
    return [path for p in plugins if p.get("enabled") for path in skill_parts(p["dir"])]


def role_files():
    """Each enabled plugin's roles, roles/*.md by name; the skill and the tkt server leave these out."""
    out = []
    for p in tkt_json("config", "--plugins").get("plugins", []):
        tier = os.path.join(p["dir"], "roles")
        if p.get("enabled") and os.path.isdir(tier):
            out += [
                os.path.join(tier, n)
                for n in sorted(os.listdir(tier), key=str.encode)
                if n.endswith(".md") and os.path.isfile(os.path.join(tier, n))
            ]
    return out


def src_of(name):
    """The file an @ reference names by its src urn, as @github:<owner>/<repo>[@<ref>]:<path>; None for a path."""
    try:
        return Src.parse(name)
    except ValueError:
        return None


def prompt_text(ref, base):
    """The text of an @ reference: a src urn through the cache, else a file, its {plugin_dir} filled in and a
    relative path taken from base. OSError or ValueError when it cannot be read."""
    if not (isinstance(ref, str) and ref.strip().startswith("@")):
        raise ValueError("%r is not an @ reference" % ref)
    source = prompt_source(ref, base)
    found = src_of(source)
    if found:
        if found.provider == "github" and "@" not in found.meta:
            note("%s names no ref, so it is read from the default branch" % found)
        return found.resolve()
    with open(source, encoding="utf-8") as f:
        return f.read()


def prompt_source(ref, base):
    """Where an @ reference reads from: its src urn in its canonical form, else the file's full path."""
    name = ref.strip()[1:].replace("{plugin_dir}", base)
    found = src_of(name)
    return str(found) if found else os.path.join(base, os.path.expanduser(name))


def plugin_prompts(fresh=False):
    """Each enabled plugin's mcp.prompts as prompts/<plugin>/<name>.md in this plugin's state, get-or-create, or all
    read again when fresh; the paths are as the container finds them. One that cannot be read is noted and left out."""
    folder = os.path.join(STATE, "prompts")
    if fresh:
        shutil.rmtree(folder, ignore_errors=True)
    out, sources = [], {}
    for p in tkt_json("config", "--plugins").get("plugins", []):
        listed = config("plugins.%s.mcp.prompts" % p["name"], {}) if p.get("enabled") else {}
        for name, ref in listed.items() if isinstance(listed, dict) else []:
            if not PROMPT_NAME.match(name):
                note("%s: the mcp prompt name %r is not a plain word, so it is left out" % (p["name"], name))
                continue
            rel = "prompts/%s/%s.md" % (p["name"], name)
            if not os.path.isfile(os.path.join(STATE, rel)):
                try:
                    write(rel, prompt_text(ref, p["dir"]))
                except (OSError, ValueError, UnicodeDecodeError) as e:
                    note("%s: the mcp prompt %s cannot be read (%s), so it is left out" % (p["name"], name, e))
                    continue
            sources["%s/%s" % (p["name"], name)] = prompt_source(ref, p["dir"])
            out.append("%s/%s" % (IN_STATE, rel))
    write("prompts/sources.json", json.dumps(sources, indent=2))
    return out


def rpc_url():
    """The tracker's jsonrpc endpoint as the container reaches it: the host's tkt server, at the port tkt serve gives each service."""
    at = os.environ.get("TKT_PORT") or config("services.tkt.port", 9080)
    return "http://host.docker.internal:%s/ext/tkt/plugin/jsonrpc" % at


def resolve(server, skills, roles):
    """A server's placeholders filled in: a tool in braces runs from the mounted binary through sh, since an ape needs a shell to start."""
    args = []
    for arg in server.get("args", []):
        args += (
            skills
            if arg == "{skills}"
            else roles
            if arg == "{roles}"
            else [rpc_url()]
            if arg == "{rpc}"
            else [arg.replace("{plugin}", PLUGIN_DIR)]
        )
    tool = TOOL.match(server.get("command", ""))
    if tool:
        server["command"] = "/bin/sh"
        args = ["-c", 'exec "$0" "$@"', "%s/%s" % (IN_BIN, tool.group(1))] + args
    server["args"] = args
    return server


def servers():
    skills, roles = skill_files() + plugin_prompts(), role_files()
    return [resolve(dict(v, name=k), skills, roles) for k, v in config("plugins.mcp.servers", {}).items()]


def write(name, text):
    path = os.path.join(STATE, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)
    return path


def write_servers():
    folder = os.path.join(STATE, "servers")
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        os.remove(os.path.join(folder, old))
    for server in servers():
        write(os.path.join("servers", server["name"] + ".json"), json.dumps(server, indent=2) + "\n")


def register_all():
    """Register every written server through the gateway's own cli; a failure is noted and the rest still register."""
    for file in sorted(os.listdir(os.path.join(STATE, "servers"))):
        name = file[: -len(".json")]
        gateway.exec(
            "-T", "mcpjungle", "--registry", IN_REGISTRY, "deregister", name, capture_output=True, timeout=LIMIT
        )
        done = gateway.exec(
            "-T",
            "mcpjungle",
            "--registry",
            IN_REGISTRY,
            "register",
            "-c",
            "%s/servers/%s" % (IN_STATE, file),
            capture_output=True,
            timeout=LIMIT,
        )
        out = "\n".join(
            line for line in (done.stdout + done.stderr).splitlines() if line and not line.startswith("TIP:")
        )
        if out:
            print(out, file=sys.stderr)
        note("registered %s" % name if done.returncode == 0 else "registering %s failed; see the log above" % name)


def register_when_up(parent):
    """Once the gateway answers inside its container, register the servers; runs beside compose, which owns the service's pid."""
    for _ in range(120):
        done = gateway.exec(
            "-T", "mcpjungle", "--registry", IN_REGISTRY, "list", "servers", capture_output=True, timeout=LIMIT
        )
        if done.returncode == 0:
            return register_all()
        try:
            os.kill(parent, 0)
        except OSError:
            return
        time.sleep(0.5)
    note("the gateway did not answer")


def need_repo():
    if not REPO:
        die("no tracker: run this as tkt mcp")


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Read every enabled plugin's mcp.prompts again, so later starts find them written."""
    if REPO:
        plugin_prompts(fresh=True)


@plugin.command()
def up():
    """Run the gateway in the foreground and register the configured servers; the mcp service runs this."""
    need_repo()
    write_servers()
    # the database lives in the container, so recreating it starts the gateway from the config alone
    parent = os.getpid()
    if os.fork() == 0:
        try:
            register_when_up(parent)
        finally:
            os._exit(0)
    sys.exit(stack.up("--build", "--force-recreate", "--no-color"))


@plugin.command()
def register():
    """Register the configured servers with the running gateway again."""
    need_repo()
    write_servers()
    sys.exit(register_all())


@plugin.command(aliases=["ls", "list"], fields=["name", "transport", "command", "url"])
def servers_():
    """The server configs as the gateway gets them: name, transport, then its command or url."""
    need_repo()
    return servers()


@plugin.command()
def url():
    """The gateway's MCP endpoint."""
    need_repo()
    return "http://127.0.0.1:%d/mcp" % port()


@plugin.command()
def version():
    """The running gateway's server name, its version, and the MCP protocol it speaks."""
    need_repo()
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "tkt-mcp", "version": "1"},
            },
        }
    ).encode()
    head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url(), body, head), timeout=10) as r:
            text = r.read().decode()
    except OSError as e:
        die("the gateway at %s does not answer: %s" % (url(), e))
    # a streamable http reply comes as json, or as server-sent events whose data line holds it
    data = next((line[5:] for line in text.splitlines() if line.startswith("data:")), text)
    info = json.loads(data).get("result") or {}
    server = info.get("serverInfo") or {}
    return {
        "name": server.get("name", ""),
        "version": server.get("version", ""),
        "protocol": info.get("protocolVersion", ""),
    }


@plugin.command()
def down():
    """Remove the gateway's container."""
    need_repo()
    sys.exit(stack.down())


if __name__ == "__main__":
    plugin.main()
