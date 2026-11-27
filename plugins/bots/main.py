"""bots' command, tkt bots: the bot container from docker-compose.yml, run in the foreground as the bots service; Ergo
is the ircd plugin's.

init builds the image when the config enables the bots service; up runs the compose stack, down and ps manage it.
bots runs tkt's own bot and one bot per configured agent, each through bot <name> under sopel; the bot container runs them, not the host.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import time

from libtkt import bots as botlib, config, die, jsonrpc, note
from libtkt.ircd import plugin as ircd_plugin, util as ircd

stack = botlib.plugin.compose

USAGE = "usage: tkt bots up | bots | bot [name] | down | ps; tkt bots --help says more"
HELP = {
    "name": "bots",
    "summary": "bots for the tracker on the ircd service's server, run under docker",
    "commands": [
        {"name": "up", "summary": "the bot stack in the foreground; the bots service runs this"},
        {"name": "bots", "summary": "the tkt bot and one bot per configured agent, each restarted when it exits"},
        {
            "name": "bot",
            "args": "[name]",
            "summary": "one bot in the foreground: tkt, the default, in #tkt as the tkt account, else the agent of that name in #agent-<name>",
        },
        {"name": "down", "summary": "stop and remove the stack's containers"},
        {"name": "ps", "summary": "the stack's containers"},
        {"name": "init", "summary": "build the image, when the bots service is enabled; tkt init runs it"},
    ],
}


def bots():
    """tkt's bot and one bot per agent of the config, each its own sopel process, once the channels are seeded; a bot that exits is started again."""
    every = None
    for wait in (1, 2, 4, 8, 16, 30, 30, 30):
        try:
            every, channels = botlib.BOTS.values(), dict(botlib.CHANNELS.items())
            break
        except Exception as e:
            note("no bots from %s yet (%s); trying again in %ds" % (os.environ.get("TKT_URL"), e, wait))
            time.sleep(wait)
    if not every:
        die("could not read the bots from the tracker")
    default = next((b.nick for b in every if b.default), "")
    events = (
        jsonrpc.config("plugins.ircd.events.channel") or "#events",
        jsonrpc.config("plugins.ircd.events.all") or "#events-all",
    )
    ircd.seed(channels, keep=botlib.SHARED + events)
    note("seeded %s" % ", ".join(channels))
    note("bots: %s" % ", ".join(b.nick for b in every))
    me = [os.environ.get("TKT_SELF") or "tkt", "bots", "bot"]
    if default:
        note("default agent: %s answers channel lines that mention no bot" % default)
    children = {}

    def stop(*_):
        for child in children.values():
            child.terminate()
        for child in children.values():
            child.wait()
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while True:
        for name in [b.nick for b in every]:
            child = children.get(name)
            if child is None or child.poll() is not None:
                if child is not None:
                    note("%s exited with %s; starting it again" % (name, child.returncode))
                children[name] = subprocess.Popen(me + [name])
        time.sleep(5)


def bot(name=botlib.SELF):
    """One bot in the foreground under sopel, with its config, pid file and logs under .tkt/bots/<name>.
    tkt runs bot.py in #tkt, logged in as the tkt account; any other name is an agent's bot, running agent.py with #agent-<name> as its home."""
    if not ircd.NICK.match(name):
        die("not a nick: %r" % name)
    me = botlib.BOTS.get(name)
    if me is None:
        die("no bot %s; tkt bots bots runs every bot there is" % name)
    account = me.kind == botlib.ACCOUNT
    folder = os.path.join(stack.folder, name)
    os.makedirs(folder, exist_ok=True)
    cfg = os.path.join(folder, "%s.cfg" % name)
    # the tkt account's bot answers only when mentioned, so it has no home for that
    os.environ["TKT_BOT_HOME"] = "" if account else me.home
    core = {
        "nick": name,
        "user": name,
        "name": "tkt %s" % name,
        "host": os.environ.get("IRC_HOST") or "127.0.0.1",
        "port": os.environ.get("IRC_PORT") or "16667",
        "use_ssl": "false",
        "owner": os.environ.get("USER") or "tkt",
        "channels": ",".join(me.joins),
        "homedir": folder,
        "pid_dir": folder,
        "logdir": folder,
        "extra": botlib.sopel_dir(),
        "enable": "bot" if account else "agent",
    }
    # tkt's bot is one more connection of the always-on tkt account, which the seeding has registered
    if account:
        core.update({"auth_method": "sasl", "auth_username": botlib.SELF, "auth_password": ircd.SEED_PASS})
    with open(cfg, "w") as f:
        f.write("[core]\n" + "".join("%s = %s\n" % kv for kv in core.items()))
    import sopel.db
    from libtkt.bots.sopel_db import MemoryDB

    sopel.db.SopelDB = MemoryDB
    from sopel.cli.run import main as sopel_main

    return sopel_main(["start", "-c", cfg])


def up(seconds=60):
    """The bot stack in the foreground, once Ergo passes its healthcheck: sopel gives up on a server that does not
    answer, and the ircd service may still be starting."""
    deadline = time.time() + seconds
    while not ircd_plugin.compose["ircd"].is_healthy:
        if time.time() >= deadline:
            die("the ircd service is not healthy after %ds; tkt ircd ps shows it" % seconds)
        time.sleep(1)
    # compose fills the bot's tracker url from TKT_PORT, which tkt serve gives each service
    return stack.up("--no-color", "--force-recreate", "--remove-orphans")


def main(args):
    verb = args[0] if args else ""
    if verb in ("help", "-h", "--help"):
        print(json.dumps(HELP))
        return 0
    if not os.environ.get("TKT_DB"):
        die("no tracker: run this as tkt bots")
    if verb == "init":
        if config("services.bots.enabled") is not True:
            return 0
        if not shutil.which("docker"):
            note("docker is not on PATH, so the images are not built")
            return 0
        note("building the images for compose project %s" % stack.project)
        return stack.build("--quiet")
    if verb == "up":
        return up()
    if verb == "bot":
        return bot(*args[1:2])
    if verb == "bots":
        return bots()
    if verb == "down":
        return stack.down()
    if verb == "ps":
        return stack.ps()
    die(USAGE, 2)


sys.exit(main(sys.argv[1:]))
