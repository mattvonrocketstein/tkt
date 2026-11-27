"""plugman's command, tkt plugins: list the tracker's plugins, show where one lives and what it offers, and name the
folders searched. What tkt knows of the plugins comes from tkt config --plugins, the same query any program uses."""

import json
import os
import shutil
import subprocess
import sys

try:
    from libtkt import Plugin, die, note
except ImportError:
    sys.exit(
        "plugins: needs libtkt; use the omnibus tkt, or pip install it from the tkt repository (see docs/distro.md)"
    )

name = "plugins"
plugin = Plugin(name, "the tracker's plugins")

# what a plugin may have beside its entries, each listed by show when present
PARTS = ("web", "sql", "data", "templates", "skill.md", "skill", "tkt.json")

# a subprocess that outlives this is killed, so a child stuck before it runs cannot spin for good
LIMIT = 60


def env():
    # fossil answers as a web server while this is set, as it is when a page runs this
    return {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}


def tkt_out(*args):
    """What the tkt that ran this prints for these arguments."""
    tkt = os.environ.get("TKT_SELF") or "tkt"
    try:
        done = subprocess.run(
            [tkt, *args], env=env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=LIMIT
        )
    except subprocess.TimeoutExpired:
        die("tkt %s did not answer within %ds" % (" ".join(args), LIMIT))
    if done.returncode:
        sys.stderr.write(done.stderr)
        sys.exit(done.returncode)
    return done.stdout


def found():
    return json.loads(tkt_out("config", "--plugins"))


def named(plugin_name):
    p = next((p for p in found()["plugins"] if p["name"] == plugin_name), None)
    if not p:
        die("no plugin named %s; tkt %s list shows them" % (plugin_name, name))
    return p


@plugin.command(aliases=["ls"], fields=["name", "enabled", "home"])
def list_():
    """Every installed plugin: its name, whether it is enabled, then the folder it is found in."""
    return [
        {"name": p["name"], "enabled": bool(p.get("enabled")), "home": os.path.dirname(p.get("dir") or "")}
        for p in found()["plugins"]
    ]


@plugin.command(aliases=["get"])
def show(plugin_name: str):
    """One plugin's folder, entry files, whether it is enabled, and what it gives the config."""
    p = named(plugin_name)
    folder = p.get("dir") or ""
    out = [
        "name:    %s" % p["name"],
        "enabled: %s" % ("yes" if p.get("enabled") else "no"),
        "folder:  %s" % (folder or "-"),
    ]
    out += ["%s:%s%s" % (kind, " " * (8 - len(kind)), path) for kind, path in (p.get("entries") or {}).items()]
    out.append(
        "parts:   %s" % " ".join(part for part in PARTS if folder and os.path.exists(os.path.join(folder, part)))
    )
    out.append("config:")
    out.append(json.dumps((json.loads(tkt_out("config", "plugins")) or {}).get(p["name"]) or {}, indent=2))
    return "\n".join(out) + "\n"


@plugin.command()
def homes():
    """The folders searched for plugins, in order."""
    return "\n".join(found()["homes"]) + "\n"


def config_file():
    project = os.path.dirname(os.environ.get("TKT_DB") or "")
    if not project:
        die("cannot find the project's config file")
    return os.path.join(project, ".tkt", "tkt.json")


def set_enabled(plugin_name, on):
    """Write plugins.<name>.enabled into the project's own config, which wins over the plugin's own tkt.json."""
    path = config_file()
    try:
        with open(path) as f:
            cfg = json.load(f)
    except FileNotFoundError:
        cfg = {}
    except ValueError as e:
        die("%s is not valid json: %s" % (path, e))
    plugins = cfg.setdefault("plugins", {})
    entry = plugins.get(plugin_name) if isinstance(plugins.get(plugin_name), dict) else {}
    entry["enabled"] = on
    plugins[plugin_name] = entry
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d" % (path, os.getpid())
    with open(tmp, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def turn(plugin_name, on):
    if not on and plugin_name == "plugman":
        die("plugman cannot turn itself off; set plugins.plugman.enabled in %s" % config_file())
    p = named(plugin_name)
    if not on and p.get("core"):
        die("%s is a core plugin and cannot be disabled" % plugin_name)
    set_enabled(plugin_name, on)
    note("%s is %s in %s" % (plugin_name, "enabled" if on else "disabled", config_file()))


@plugin.command(writes=True)
def enable(plugin_name: str):
    """Set the plugin's enabled to true in the project's config."""
    turn(plugin_name, True)


@plugin.command(writes=True)
def disable(plugin_name: str):
    """Set the plugin's enabled to false in the project's config."""
    turn(plugin_name, False)


def fossil(*args):
    repo = os.environ.get("TKT_DB") or ""
    return subprocess.run(
        [shutil.which("fossil") or "fossil", *args, "-R", repo],
        env=env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=LIMIT,
    )


@plugin.command(hidden=True)
def init(*, demo: bool = False):
    """Each markdown file under data is the wiki page its path names; tkt owns these docs, so init rewrites a page whose text differs."""
    data = os.path.join(os.environ.get("TKT_PLUGIN_DIR") or os.path.dirname(os.path.abspath(__file__)), "data")
    try:
        for path in sorted(os.path.join(d, f) for d, _, fs in os.walk(data) for f in fs if f.endswith(".md")):
            page = os.path.relpath(path, data)[: -len(".md")]
            with open(path) as f:
                text = f.read()
            old = fossil("wiki", "export", page)
            if old.returncode == 0 and old.stdout.rstrip("\n") == text.rstrip("\n"):
                continue
            if fossil(
                "wiki", "create" if old.returncode else "commit", page, path, "--mimetype", "text/x-markdown"
            ).returncode:
                raise OSError(page)
    except (OSError, subprocess.TimeoutExpired):
        note("docs pages: seeding them failed")


if __name__ == "__main__":
    plugin.main()
