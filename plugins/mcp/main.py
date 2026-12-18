"""mcp's command, tkt mcp: runs the mcpjungle gateway in docker as a tkt service, rebuilt on every start from the servers the config names."""

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zlib

try:
    from libtkt import Plugin, die, note
    from libtkt import mcp as mcplib
    from libtkt.compose import tracker_url
    from libtkt.mcp.client import Client, hello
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


@functools.cache
def settings():
    """The whole merged config, read once per run."""
    return tkt_json("config") or {}


@functools.cache
def plugin_list():
    return tkt_json("config", "--plugins").get("plugins", [])


def config(path, default=None):
    value = settings()
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return default if value is None else value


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
    """A plugin's action prompts, prompts/*.prompt and *.md by name, less a README.md; the skill leaves these out."""
    tier = os.path.join(folder, "prompts")
    if not os.path.isdir(tier):
        return []
    return [
        os.path.join(tier, n)
        for n in sorted(os.listdir(tier), key=str.encode)
        if os.path.splitext(n)[1] in (".md", ".prompt") and n != "README.md" and os.path.isfile(os.path.join(tier, n))
    ]


def skill_files():
    """The skill components of each enabled plugin, in the order tkt lists them."""
    plugins = plugin_list()
    return [path for p in plugins if p.get("enabled") for path in skill_parts(p["dir"])]


def role_files():
    """The role files the harness finds, served by the roles server; the skill and the tkt server leave these out."""
    from libtkt.harness import roles

    return roles.files()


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
    for p in plugin_list():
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
    """The tracker's jsonrpc endpoint as the container reaches it."""
    return tracker_url() + "/ext/tkt/plugin/jsonrpc"


def host_fields(guest):
    """What a guest server's words may name, as the host sees it: the project's folder, the user's uid and gid, the
    compose project its containers are labelled with so stop and panic find them, and the contributing plugin's own
    scalar config, such as its version."""
    own = config("plugins.%s" % guest, {}) if guest else {}
    fields = {
        k: str(v)
        for k, v in (own if isinstance(own, dict) else {}).items()
        if isinstance(v, (str, int, float)) and not isinstance(v, bool)
    }
    fields.update(
        project=os.path.dirname(os.path.abspath(REPO)),
        uid=str(os.getuid()),
        gid=str(os.getgid()),
        compose_project="tkt-%s-%d" % (guest, zlib.crc32(REPO.encode())),
    )
    return fields


def filled(word, fields):
    """A word with each of the fields it names in braces filled in; any other braces left as they are."""
    return re.sub(r"\{([a-z_][a-z0-9_]*)\}", lambda m: fields.get(m.group(1), m.group(0)), word)


def resolve(server, skills, roles):
    """A server's placeholders filled in: a guest's host fields in each word, then a tool in braces runs from the
    mounted binary through sh, since an ape needs a shell to start. The plugin a guest came from is not the gateway's to keep."""
    guest = server.pop("plugin", None)
    if guest:
        fields = host_fields(guest)
        server["args"] = [filled(a, fields) for a in server.get("args", [])]
        for key in ("command", "url"):
            if isinstance(server.get(key), str):
                server[key] = filled(server[key], fields)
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


def write_manifest():
    folder = os.path.join(STATE, "servers")
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        os.remove(os.path.join(folder, old))
    for server in servers():
        write(os.path.join("servers", server["name"] + ".json"), json.dumps(server, indent=2) + "\n")
    groups = os.path.join(STATE, "groups")
    os.makedirs(groups, exist_ok=True)
    for old in os.listdir(groups):
        os.remove(os.path.join(groups, old))
    for name in guests():
        group = {"name": name, "description": "the %s plugin's server alone" % name, "included_servers": [name]}
        write(os.path.join("groups", name + ".json"), json.dumps(group, indent=2) + "\n")


def owners():
    """Each server another plugin contributes, by name, with that plugin's name."""
    return {
        k: v["plugin"]
        for k, v in (config("plugins.mcp.servers", {}) or {}).items()
        if isinstance(v, dict) and v.get("plugin")
    }


def guests():
    """The servers other plugins contribute, each of which gets a tool group of its own name."""
    return sorted(owners())


def register_groups(failed=()):
    """Make each written group again through the gateway's own cli, after its servers are registered; a group whose
    server failed to register is left unmade, since the server's own failure already says why."""
    for file in sorted(os.listdir(os.path.join(STATE, "groups"))):
        name = file[: -len(".json")]
        if name in failed:
            continue
        gateway.exec(
            "-T", "mcpjungle", "--registry", IN_REGISTRY, "delete", "group", name, capture_output=True, timeout=LIMIT
        )
        done = gateway.exec(
            "-T",
            "mcpjungle",
            "--registry",
            IN_REGISTRY,
            "create",
            "group",
            "-c",
            "%s/groups/%s" % (IN_STATE, file),
            capture_output=True,
            timeout=LIMIT,
        )
        if done.returncode:
            print((done.stdout + done.stderr).strip(), file=sys.stderr)
        note(
            "made the %s tool group" % name
            if done.returncode == 0
            else "making the %s tool group failed; see the log above" % name
        )


def register_all():
    """Register every written server through the gateway's own cli; a failure is noted and the rest still register."""
    failed = set()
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
        owner = owners().get(name)
        if done.returncode:
            failed.add(name)
        note(
            "registered %s" % name
            if done.returncode == 0
            else "registering %s failed; see the log above%s"
            % (
                name,
                "; it is the %s plugin's, so tkt init, which builds what that plugin's server runs, is the likely fix"
                % owner
                if owner
                else "",
            )
        )
    register_groups(failed)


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
def init(*, demo: bool = False, build: bool = False):
    """Read every enabled plugin's mcp.prompts again in the background, so later starts find them written and
    tkt init does not wait on the fetch; with build, only build the gateway's image instead."""
    if build:
        sys.exit(stack.init(["--build"]))
    if not REPO or os.fork():
        return
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    try:
        plugin_prompts(fresh=True)
    finally:
        os._exit(0)


@plugin.command()
def up():
    """Run the gateway in the foreground and register the configured servers; the mcp service runs this."""
    need_repo()
    write_manifest()
    # the database lives in the container, so recreating it starts the gateway from the config alone
    parent = os.getpid()
    if os.fork() == 0:
        try:
            register_when_up(parent)
        finally:
            os._exit(0)
    sys.exit(stack.up("--no-color"))


@plugin.command()
def bootstrap():
    """Write the manifest and register its servers with the running gateway again; up does this on every start."""
    need_repo()
    write_manifest()
    sys.exit(register_all())


@plugin.command(fields=["name", "transport", "command", "url"])
def manifest():
    """The server configs bootstrap writes and registers, resolved from config; reads no running gateway."""
    need_repo()
    return servers()


@plugin.command()
def url():
    """The gateway's MCP endpoint."""
    need_repo()
    return mcplib.plugin.gateway


def gateway_session(timeout=10):
    """An initialized session with the running gateway; dies when it does not answer or refuses."""
    try:
        return Client(url(), timeout=timeout)
    except OSError as e:
        die("the gateway at %s does not answer: %s; tkt services list says whether mcp runs" % (url(), e))
    except RuntimeError as e:
        die("the gateway refused it: %s" % e)


def entry(item, kind):
    server, _, rest = item["name"].partition("/")
    about = (item.get("description") or "").strip().splitlines()
    return dict(item, kind=kind, server=server, short=rest, about=about[0] if about else "")


@plugin.command(aliases=["list"], fields=["name", "kind", "server", "about"])
def ls(server: str = "", *, tools: bool = False, prompts: bool = False, roles: bool = False):
    """What the running gateway serves: each server with its count of tools and prompts, or with tools, prompts or
    roles the items themselves, optionally only one server's; fails at once when the gateway is down."""
    need_repo()
    client = gateway_session(timeout=3)
    if roles:
        prompts, server = True, server or "roles"
    items = []
    try:
        if tools or not prompts:
            items += [entry(t, "tool") for t in client.list("tools")]
        if prompts or not tools:
            items += [entry(p, "prompt") for p in client.list("prompts")]
    except (OSError, RuntimeError) as e:
        die("the gateway failed a list: %s" % e)
    if server:
        items = [i for i in items if i["server"] == server]
        if not items:
            die("the gateway serves nothing from %s" % server)
    if tools or prompts:
        return sorted(items, key=lambda i: i["name"])
    counts = {}
    for i in items:
        c = counts.setdefault(i["server"], {"tool": 0, "prompt": 0})
        c[i["kind"]] += 1
    return [
        {
            "name": s,
            "kind": "server",
            "server": s,
            "tools": c["tool"],
            "prompts": c["prompt"],
            "about": "%d tools, %d prompts" % (c["tool"], c["prompt"]),
        }
        for s, c in sorted(counts.items())
    ]


@plugin.command()
def version():
    """The running gateway's server name, its version, and the MCP protocol it speaks."""
    need_repo()
    info = gateway_session().initialized
    server = info.get("serverInfo") or {}
    return {
        "name": server.get("name", ""),
        "version": server.get("version", ""),
        "protocol": info.get("protocolVersion", ""),
    }


def probe(server):
    """Whether a registered server starts in the gateway's container and answers an MCP initialize, and why not."""
    greet = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": hello("tkt-mcp")})
    if server.get("transport") != "stdio":
        return True, ""
    try:
        done = gateway.exec(
            "-T",
            "sh",
            "-c",
            'printf "%s\\n" "$0" | "$@"',
            greet,
            server["command"],
            *server.get("args", []),
            capture_output=True,
            timeout=LIMIT,
        )
    except subprocess.TimeoutExpired:
        return False, "no answer in %ds" % LIMIT
    for line in done.stdout.splitlines():
        try:
            if "result" in json.loads(line):
                return True, ""
        except ValueError:
            continue
    tail = (done.stderr.strip().splitlines() or ["exit status %d" % done.returncode])[-1]
    return False, tail


def gateway_tools(name):
    """How many tools the gateway registered for a server."""
    done = gateway.exec(
        "-T",
        "mcpjungle",
        "--registry",
        IN_REGISTRY,
        "list",
        "tools",
        "--server",
        name,
        capture_output=True,
        timeout=LIMIT,
    )
    lines = (done.stdout + done.stderr).splitlines()
    return sum(1 for line in lines if re.match(r"^\d+\. ", line)) if done.returncode == 0 else 0


@plugin.command(fields=["name", "ok", "why"])
def check():
    """Each registered server, started in the gateway's container as the gateway starts it: whether it answers an
    MCP initialize, and the last line it wrote when it does not."""
    need_repo()
    folder = os.path.join(STATE, "servers")
    out, guest = [], owners()
    for file in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        name = file[: -len(".json")]
        # a guest is not started here, since each start may be a container; the tools its registration listed stand in for it
        if name in guest:
            ok = bool(gateway_tools(name))
            out.append(
                {
                    "name": name,
                    "ok": ok,
                    "why": ""
                    if ok
                    else "the gateway lists no tools for it; tkt mcp bootstrap registers it again, and says why it fails",
                }
            )
            continue
        with open(os.path.join(folder, file)) as f:
            server = json.load(f)
        ok, why = probe(server)
        # a wiki server offers prompts alone, so only a server that proxies the tracker's tools must list some
        args = server.get("args", [])
        if ok and "--rpc" in args and "--wiki" not in args and not gateway_tools(file[: -len(".json")]):
            ok, why = (
                False,
                "the gateway lists no tools for it; the tracker's jsonrpc did not answer when it registered",
            )
        out.append({"name": file[: -len(".json")], "ok": ok, "why": why})
    return out


@plugin.command()
def down():
    """Remove the gateway's container."""
    need_repo()
    sys.exit(stack.down())


if __name__ == "__main__":
    plugin.main()
