"""The mchat service: the one list of mchats, each open until it is closed and all of them lost when the service
stops. Every client sees every mchat. Clients speak json lines over tcp: in, list, open, say and close; out, hello with
each mchat and its transcript, then each open, said, typing, thinking, error and close as it happens. A say may carry
about, the urn of what its text concerns, and the typing and thinking of its turn carry it too."""

import asyncio
import json
import os
import time
import uuid

from libtkt import log
from libtkt.compose import listen_hosts
from libtkt.urn import Urn

from .. import anon, told
from ..agent import DEFAULT_TIMEOUT, THINKING, Agent, AgentUrn
from . import CLAUDE, mchat_urn

LOG = log("harness.mchat")
# a turn's text as the model hears it when it is about a urn
_ABOUT = "About: %s\n\n%s"
# a claude mchat's own process: one conversation over stdin and stdout, no tools, no mcp
_CLAUDE_ARGS = [
    "-p",
    "--input-format",
    "stream-json",
    "--output-format",
    "stream-json",
    "--verbose",
    "--include-partial-messages",
    "--settings",
    '{"showThinkingSummaries":true}',
    "--tools",
    "",
    "--strict-mcp-config",
    "--no-chrome",
]


class _Lines:
    """Text that comes in pieces, handed on a whole line at a time."""

    def __init__(self, heard):
        self.heard, self.held = heard, ""

    def add(self, text):
        *lines, self.held = (self.held + text).split("\n")
        for line in lines:
            self.flush(line)

    def flush(self, line=None):
        if line is None:
            line, self.held = self.held, ""
        if line.strip():
            self.heard(line)


class _Http:
    """An agent of an inference service, which keeps nothing: each turn sends the whole conversation again."""

    def __init__(self, agent):
        self.agent, self.messages = agent, []

    async def turn(self, text, heard):
        self.messages.append({"role": "user", "content": text})
        try:
            reply = await asyncio.to_thread(self.agent.complete, list(self.messages), self.agent.timeout)
        except Exception:
            self.messages.pop()
            raise
        reply = THINKING.sub("", reply).strip()
        self.messages.append({"role": "assistant", "content": reply})
        return reply

    async def close(self):
        pass


class _Claude:
    """The claude command line as one long-lived process, a turn a user message on its stdin and the turn's result
    on its stdout."""

    def __init__(self, urn, argv, cwd, timeout=DEFAULT_TIMEOUT):
        self.urn, self.argv, self.cwd, self.timeout, self.proc = urn, argv, cwd, timeout, None

    @classmethod
    def of_model(cls, urn, model, cwd):
        return cls(urn, [CLAUDE, *_CLAUDE_ARGS, "--model", model], cwd)

    @classmethod
    def of_agent(cls, urn, agent, cwd):
        """The agent's own command with every grant its config lists, its prompt left to stdin as one conversation of
        stream-json."""
        cmd, more = agent.granted(list(agent.grants)), ["--input-format", "stream-json"]
        if isinstance(cmd, list):
            return cls(urn, [w for w in cmd if w != "{prompt}"] + more, cwd, agent.timeout)
        line = cmd.replace("{prompt}", "") + " " + " ".join(more) + ' "$@"'
        return cls(urn, ["bash", "-c", line, "mchat"], cwd, agent.timeout)

    async def start(self):
        session = str(uuid.uuid4())
        self.proc = await asyncio.create_subprocess_exec(
            *self.argv,
            "--session-id",
            session,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self.cwd,
            limit=1 << 24,
        )
        asyncio.ensure_future(self.drain_stderr())
        LOG.info(
            "mchat %s started claude",
            self.urn,
            extra={
                "data": {
                    "pid": self.proc.pid,
                    "session": session,
                    "cwd": anon(self.cwd),
                    "argv": told(" ".join(self.argv), 400),
                }
            },
        )

    async def drain_stderr(self):
        while line := await self.proc.stderr.readline():
            LOG.warning(
                "mchat %s: claude said on stderr",
                self.urn,
                extra={"data": {"pid": self.proc.pid, "line": told(line.decode(errors="replace"), 400)}},
            )

    async def turn(self, text, heard):
        """A turn's answer; heard gets each line it thinks or says as it comes."""
        if self.proc is None or self.proc.returncode is not None:
            await self.start()
        msg = {"type": "user", "message": {"role": "user", "content": text}}
        self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        await self.proc.stdin.drain()
        try:
            return await asyncio.wait_for(self.result(_Lines(heard)), self.timeout)
        except asyncio.TimeoutError:
            await self.close()
            raise RuntimeError("claude gave no answer within %ds" % self.timeout)

    async def result(self, thinking):
        while True:
            line = await self.proc.stdout.readline()
            if not line:
                code = await self.proc.wait()
                LOG.warning(
                    "mchat %s: claude exited mid-turn", self.urn, extra={"data": {"pid": self.proc.pid, "code": code}}
                )
                raise RuntimeError("claude exited %s" % code)
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "stream_event":
                event = ev.get("event") or {}
                delta = event.get("delta") or {}
                if delta.get("type") in ("thinking_delta", "text_delta"):
                    thinking.add(delta.get("thinking") or delta.get("text") or "")
                elif event.get("type") == "content_block_stop":
                    thinking.flush()
            if ev.get("type") != "result":
                continue
            LOG.info(
                "mchat %s: claude answered",
                self.urn,
                extra={
                    "data": {
                        k: ev.get(k)
                        for k in ("subtype", "duration_ms", "num_turns", "total_cost_usd", "usage")
                        if ev.get(k) is not None
                    }
                },
            )
            if ev.get("is_error"):
                raise RuntimeError(str(ev.get("result") or ev.get("subtype") or "claude gave an error"))
            return str(ev.get("result") or "")

    async def close(self):
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            code = await self.proc.wait()
            LOG.info("mchat %s stopped claude", self.urn, extra={"data": {"pid": self.proc.pid, "code": code}})


def transport(urn, cwd):
    """The way to talk to an agent as it runs, or to a model urn's backend; ValueError for one none of them reaches."""
    found = mchat_urn(urn)
    if isinstance(found, AgentUrn):
        agent = found.agent()
        if agent.cli and agent.command:
            return _Claude.of_agent(urn, agent, cwd)
        if not agent.cli:
            return _Http(agent)
        raise ValueError("agent %s has no command template an mchat can run" % agent.name)
    if found.backend == CLAUDE:
        return _Claude.of_model(urn, found.model, cwd)
    if not found.exists():
        raise ValueError("no backend %s in the config" % found.backend)
    return _Http(Agent(name=str(found), backend=found.backend, model=found.model))


class Mchat:
    def __init__(self, urn, via):
        self.urn, self.via, self.transcript, self.lock = urn, via, [], asyncio.Lock()

    def state(self):
        return {"urn": self.urn, "transcript": self.transcript}


class Service:
    def __init__(self, cwd):
        self.cwd, self.mchats, self.clients = cwd, {}, set()

    def send(self, msg):
        line = (json.dumps(msg) + "\n").encode()
        for w in list(self.clients):
            try:
                w.write(line)
            except Exception as e:
                LOG.info("mchat dropped a client", extra={"data": {"error": str(e)}})
                self.clients.discard(w)

    def open(self, urn):
        urn = str(mchat_urn(urn))
        if urn not in self.mchats:
            self.mchats[urn] = Mchat(urn, transport(urn, self.cwd))
            LOG.info(
                "mchat %s opened",
                urn,
                extra={"data": {"via": type(self.mchats[urn].via).__name__, "open": len(self.mchats)}},
            )
            self.send({"op": "open", "urn": urn})
        return self.mchats[urn]

    async def say(self, urn, text, by, client="", about=""):
        """A turn of the urn's mchat. About is the urn of what the text concerns, when it has one: the transcript keeps
        it beside the text, and the model hears it on a line of its own ahead of the text."""
        try:
            m = self.open(urn)
            about = about and str(Urn.parse(about))
        except Exception as e:
            LOG.warning("mchat %s cannot open", urn, extra={"data": {"error": str(e)}})
            return self.send({"op": "error", "urn": urn, "text": str(e)})
        said = {"who": by or "Human", "client": client, "text": text, "at": time.time()}
        if about:
            said["about"] = about
        m.transcript.append(said)
        self.send(dict(said, op="said", urn=m.urn))
        LOG.debug(
            "mchat %s heard",
            m.urn,
            extra={"data": {"by": said["who"], "client": client, "about": about, "text": told(text)}},
        )
        async with m.lock:
            typing = {"op": "typing", "urn": m.urn, "about": about}
            self.send(dict(typing, state="active"))
            began = time.monotonic()
            try:
                reply = await m.via.turn(
                    _ABOUT % (about, text) if about else text,
                    lambda line: self.send({"op": "thinking", "urn": m.urn, "about": about, "text": line}),
                )
            except Exception as e:
                LOG.warning(
                    "mchat %s failed a turn",
                    m.urn,
                    extra={"data": {"error": str(e), "took": round(time.monotonic() - began, 1)}},
                )
                self.send({"op": "error", "urn": m.urn, "text": str(e)})
                return self.send(dict(typing, state="done"))
            LOG.info(
                "mchat %s took a turn",
                m.urn,
                extra={
                    "data": {
                        "took": round(time.monotonic() - began, 1),
                        "heard_chars": len(text),
                        "said_chars": len(reply),
                    }
                },
            )
            self.send(dict(typing, state="done"))
        said = {"who": m.urn, "text": reply, "at": time.time()}
        m.transcript.append(said)
        self.send(dict(said, op="said", urn=m.urn))

    async def close(self, urn):
        m = self.mchats.pop(urn, None)
        if m:
            await m.via.close()
            LOG.info("mchat %s closed", urn, extra={"data": {"turns": len(m.transcript), "open": len(self.mchats)}})
            self.send({"op": "close", "urn": urn})

    async def clear(self, urn, client=""):
        """An open mchat begun again: its transport closed and made anew from the config, its transcript emptied."""
        m = self.mchats.get(urn)
        if not m:
            return
        await m.via.close()
        turns, m.via, m.transcript = len(m.transcript), transport(urn, self.cwd), []
        LOG.info("mchat %s cleared", urn, extra={"data": {"turns": turns}})
        self.send({"op": "clear", "urn": urn, "client": client})

    async def handle(self, msg, writer):
        op, urn = msg.get("op"), msg.get("urn") or ""
        if op == "list":
            writer.write(
                (json.dumps({"op": "hello", "mchats": [m.state() for m in self.mchats.values()]}) + "\n").encode()
            )
        elif op == "open":
            self.open(urn)
        elif op == "say" and isinstance(msg.get("text"), str) and msg["text"].strip():
            about = msg.get("about") if isinstance(msg.get("about"), str) else ""
            asyncio.ensure_future(self.say(urn, msg["text"], msg.get("by") or "", msg.get("client") or "", about))
        elif op == "close":
            await self.close(urn)
        elif op == "clear":
            await self.clear(urn, msg.get("client") or "")
        else:
            LOG.debug("mchat ignored a message", extra={"data": {"op": op, "urn": urn}})

    async def client(self, reader, writer):
        self.clients.add(writer)
        LOG.debug("mchat client connected", extra={"data": {"clients": len(self.clients)}})
        await self.handle({"op": "list"}, writer)
        try:
            while line := await reader.readline():
                try:
                    msg = json.loads(line)
                    if isinstance(msg, dict):
                        await self.handle(msg, writer)
                except ValueError:
                    LOG.debug(
                        "mchat got a line that is not json",
                        extra={"data": {"line": told(line.decode(errors="replace"), 200)}},
                    )
                except Exception as e:
                    LOG.warning(
                        "mchat failed a message",
                        extra={"data": {"op": msg.get("op"), "urn": msg.get("urn"), "error": str(e)}},
                    )
                    writer.write(
                        (json.dumps({"op": "error", "urn": msg.get("urn") or "", "text": str(e)}) + "\n").encode()
                    )
        except ConnectionError:
            pass
        finally:
            self.clients.discard(writer)
            LOG.debug("mchat client left", extra={"data": {"clients": len(self.clients)}})
            writer.close()


async def serve(hosts, port, cwd):
    service = Service(cwd)
    server = await asyncio.start_server(service.client, hosts, port, limit=1 << 24)
    LOG.info("mchat listening on %s, port %d", " and ".join(hosts), port, extra={"data": {"cwd": anon(cwd)}})
    async with server:
        await server.serve_forever()


def run(port):
    asyncio.run(serve(listen_hosts(), port, os.environ.get("TKT_PROJECT") or os.getcwd()))
