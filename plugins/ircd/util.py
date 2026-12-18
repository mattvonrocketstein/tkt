"""Ergo as the tkt account: short connections that say things, seed channels and clear their history, and the server's version."""

import base64
import os
import re
import secrets
import socket
import subprocess
import threading
import time

NICK = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
SEED_PASS = os.environ.get("TKT_IRC_SEED_PASS") or "tkt-seed-pass"


def nick(suffix=True):
    """The user's nick: plugins.ircd.nick when the config sets one, else the tkt user, cut to what a nick may hold;
    with suffix, four random hex digits after it, so each client of the same user has a nick of its own."""
    from libtkt import config, user

    name = re.sub(r"[^A-Za-z0-9_\[\]{}|^`-]", "", str(config("plugins.ircd.nick") or user()))[:20] or "guest"
    if name[0].isdigit() or name[0] == "-":
        name = "u" + name
    return "%s-%s" % (name, secrets.token_hex(2)) if suffix else name


def address():
    """Where Ergo takes plain connections, as a container on the tracker's network reaches it."""
    return os.environ.get("IRC_HOST") or "ircd.irc.tkt", int(os.environ.get("IRC_PORT") or "6667")


def connect(seconds=5):
    """A plain connection to Ergo, which listens only on the tracker's network: from a container there, a socket to
    its address; from the host, one end of a socket pair whose other end is nc run in the ircd container."""
    if os.environ.get("IRC_HOST"):
        return socket.create_connection(address(), timeout=seconds)
    from libtkt.ircd import plugin

    ours, theirs = socket.socketpair()
    argv = ["docker", "exec", "-i", "%s-ircd-1" % plugin.compose.project, "nc", "127.0.0.1", "6667"]
    try:
        child = subprocess.Popen(argv, stdin=theirs, stdout=theirs, stderr=subprocess.DEVNULL)
    finally:
        theirs.close()
    threading.Thread(target=child.wait, daemon=True).start()
    ours.settimeout(seconds)
    return ours


def websocket(host: str) -> str:
    """Where a browser reaches Ergo's websocket: the hub's /_/irc ingress, on the host its page came from."""
    from libtkt import Plugin

    return "ws://%s:%d/_/irc" % (host.rsplit(":", 1)[0] or "127.0.0.1", Plugin["hub"].port)


def login():
    """Registration as the tkt account, logging in during the handshake so the connection attaches to the account's
    always-on client once there is one; before the account exists that login fails and it goes on as a plain tkt."""
    plain = base64.b64encode(b"\0tkt\0" + SEED_PASS.encode()).decode()
    return [
        "CAP REQ :sasl message-tags batch draft/multiline",
        "AUTHENTICATE PLAIN",
        "AUTHENTICATE %s" % plain,
        "CAP END",
        "NICK tkt",
        "USER tkt 0 * :tkt",
    ]


def session(lines, seconds=5):
    """One short connection as tkt: login, then lines, then a quit, which detaches from the always-on client rather than
    leaving. Ergo handles a connection's lines in order, so its answer to a closing ping means every line before it is done."""
    token = "tkt-%s" % secrets.token_hex(4)
    with connect(seconds) as s:
        s.sendall("".join(line + "\r\n" for line in login() + list(lines) + ["PING :%s" % token]).encode())
        end, buf = time.time() + seconds, b""
        while token.encode() not in buf and time.time() < end:
            try:
                data = s.recv(65536)
            except socket.timeout:
                break
            if not data:
                break
            buf = buf[-512:] + data
        s.sendall(b"QUIT :done\r\n")


def server_version(seconds=5):
    """The ircd's server name and version, from the 004 it sends a fresh connection, which then quits unregistered."""
    nick = "tkt-%s" % secrets.token_hex(3)
    with connect(seconds) as s:
        s.sendall(("NICK %s\r\nUSER tkt 0 * :tkt\r\n" % nick).encode())
        end, buf = time.time() + seconds, b""
        while time.time() < end:
            m = re.search(rb"^:\S+ 004 \S+ (\S+) (\S+)", buf, re.M)
            if m:
                s.sendall(b"QUIT :done\r\n")
                return {"server": m.group(1).decode(), "version": m.group(2).decode()}
            data = s.recv(65536)
            if not data:
                break
            buf += data
    raise OSError("the ircd at %s:%d sent no 004" % address())


def turn(channel, text):
    """The lines that say text in a channel as one turn: a multiline batch, blank lines kept, a long line sent in
    pieces that the batch glues back together. A short single line is a plain message."""
    text = text.strip("\n")
    if "\n" not in text and len(text) <= 400:
        return ["PRIVMSG %s :%s" % (channel, text or " ")]
    ref = "t%s" % secrets.token_hex(3)
    lines = ["BATCH +%s draft/multiline %s" % (ref, channel)]
    for line in text.strip("\n").splitlines() or [""]:
        # irc caps a line near 512 bytes, so a long one goes in pieces
        pieces = [line[i : i + 400] for i in range(0, len(line), 400)] or [""]
        lines += [
            "@batch=%s%s PRIVMSG %s :%s" % (ref, ";draft/multiline-concat" if i else "", channel, p)
            for i, p in enumerate(pieces)
        ]
    return lines + ["BATCH -%s" % ref]


def say(channel, text):
    """Say text in a channel as tkt, which stays in it, as one turn."""
    session(["JOIN %s" % channel] + turn(channel, text))


def seed(channels, invite=(), register=True, keep=(), say=None):
    """Set each channel's topic and invite these nicks, registering it to the tkt account unless register is false;
    safe to rerun, since Ergo refuses what is already done. channels maps a name to its topic. A registered channel
    outlives its last member, history and all; an unregistered one, as a ticket's or wiki page's room, goes with it.
    The tkt account is always-on, so tkt parts each channel again unless keep names it, as the events channel.
    say maps a channel to text tkt posts in it before parting, as one turn."""
    lines = [
        "NS REGISTER %s" % SEED_PASS,
        "NS IDENTIFY tkt %s" % SEED_PASS,
        "NS SET always-on true",
        "OPER tkt %s" % SEED_PASS,
    ]
    for name, topic in channels.items():
        # a channel someone joined first has ops elsewhere, so tkt takes them to set the topic
        lines += ["JOIN %s" % name, "SAMODE %s +o tkt" % name] + (["CS REGISTER %s" % name] if register else [])
        lines += ["TOPIC %s :%s" % (name, topic)] if topic else []
        lines += ["INVITE %s %s" % (n, name) for n in invite]
        if (say or {}).get(name):
            lines += turn(name, say[name])
    lines += ["PART %s" % name for name in channels if name.lower() not in {k.lower() for k in keep}]
    session(lines)


class ChanServ:
    """A connection that sends lines and reads ChanServ's notices back, waiting for the one a step needs."""

    def __init__(self, sock):
        self.sock, self.buf, self.said = sock, b"", []

    def send(self, *lines):
        for line in lines:
            self.sock.sendall((line + "\r\n").encode())
            time.sleep(0.1)

    def wait(self, pattern, seconds=5):
        """The first notice from here on that matches pattern, or None once seconds pass without one."""
        start, end = len(self.said), time.time() + seconds
        while True:
            for line in self.said[start:]:
                m = re.search(pattern, line)
                if m:
                    return m
            start = len(self.said)
            if time.time() >= end:
                return None
            self.sock.settimeout(max(0.1, end - time.time()))
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                continue
            if not data:
                return None
            self.buf += data
            *lines, self.buf = self.buf.split(b"\r\n")
            for raw in lines:
                line = raw.decode(errors="replace")
                if line.startswith(":ChanServ!") and " NOTICE " in line:
                    self.said.append(line.split(" :", 1)[-1])


def clear(channel):
    """Wipe a channel's history on the server, which Ergo does only for a registered channel: turn its history off and
    back to the default, which empties the buffer for good. A channel registered only for this, as a ticket's or wiki
    page's room, is unregistered again, so it still goes with its last member. Returns what ChanServ said."""
    if not re.fullmatch(r"#[^\s,:\x00-\x1f]{1,63}", channel or ""):
        raise ValueError("param channel is missing or malformed")
    nick = "tkt-%s" % secrets.token_hex(3)
    with connect() as s:
        cs = ChanServ(s)
        cs.send(
            "NICK %s" % nick,
            "USER tkt 0 * :tkt",
            "NS IDENTIFY tkt %s" % SEED_PASS,
            "OPER tkt %s" % SEED_PASS,
            "JOIN %s" % channel,
            "SAMODE %s +o %s" % (channel, nick),
            "CS REGISTER %s" % channel,
        )
        fresh = cs.wait(r"successfully registered|already registered")
        fresh = bool(fresh) and "successfully" in fresh.group(0)
        cs.send("CS SET %s HISTORY off" % channel)
        cleared = cs.wait(r"history setting is: disabled")
        cs.send("CS SET %s HISTORY default" % channel)
        cs.wait(r"Given current server settings")
        if fresh:
            cs.send("CS UNREGISTER %s" % channel)
            code = cs.wait(r"UNREGISTER \S+ (\S+)")
            if code:
                cs.send("CS UNREGISTER %s %s" % (channel, code.group(1)))
                cs.wait(r"is now unregistered")
        cs.send("PART %s" % channel, "QUIT :cleared")
    if not cleared:
        raise RuntimeError("history not cleared: %s" % ("; ".join(cs.said) or "no reply from ChanServ"))
    return cs.said
