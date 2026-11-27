"""An agent of the config, and one run of it. A cli agent's command runs as a process; an inference agent asks its
service's OpenAI-compatible api, or, given MCP tools, takes a turn over the gateway through src:plugin:harness:uvx/ail.py.

Every agent is an object with a backend. The cli backend has cmd, a command template with a {prompt} placeholder; a
bare template, a string or a list of words, is short for it. Any other backend names an inference service, which serves
the agent's model."""

import dataclasses
import json
import re
import shlex
import subprocess
import urllib.error
import urllib.request
from typing import Any, Optional

import libtkt
from libtkt import config

from . import brief, plugin, shown

THINKING = re.compile(r"<think>.*?</think>\s*", re.S)
CLI = "cli"


@libtkt.dataclass(frozen=True)
class Agent:
    """An agent in its long form: its name, its backend, its cmd for the cli backend or its model for an inference
    service, and its tags."""

    name: str = ""
    backend: str = CLI
    cmd: Any = None
    model: Optional[str] = None
    tags: list = dataclasses.field(default_factory=list)

    id = property(lambda self: self.name)

    class Exception(RuntimeError):
        """An agent that is missing, malformed, failed, or did not answer, said in one line fit to show a user."""

    def __repr__(self) -> str:
        how = "%s %s" % (
            self.backend,
            brief(" ".join(self.cmd) if isinstance(self.cmd, list) else self.cmd) if self.cli else self.model,
        )
        return shown("Agent", self.name or None, how, tags=self.tags)

    @classmethod
    def of(cls, spec, name: str = "") -> "Agent":
        """An agent from any form of its config: a bare template is the cli backend's cmd, with no tags."""
        if isinstance(spec, (str, list)):
            return cls(name=name, cmd=spec)
        if not (isinstance(spec, dict) and isinstance(spec.get("backend"), str) and spec["backend"]):
            raise Agent.Exception("an agent is a command template, or an object with a backend")
        tags = spec.get("tags", [])
        if not (isinstance(tags, list) and all(isinstance(t, str) and t for t in tags)):
            raise Agent.Exception("an agent's tags are a list of words")
        return cls(name=name, backend=spec["backend"], cmd=spec.get("cmd"), model=spec.get("model"), tags=tags)

    @classmethod
    def configs(cls) -> dict:
        """The agents by name, as the config gives them."""
        found = plugin.config("agents")
        return found if isinstance(found, dict) else {}

    @classmethod
    def named(cls, name: str, kinds=("agents",)) -> "Agent":
        """The agent of that name, from the first of this plugin's kinds, agents or classifiers, that names it."""
        for kind in kinds:
            found = plugin.config(kind)
            if isinstance(found, dict) and name in found:
                return cls.of(found[name], name)
        raise Agent.Exception("no %s named %r in the config" % (" or ".join(k[:-1] for k in kinds), name))

    @classmethod
    def default_name(cls) -> Optional[str]:
        """The name of the config's default agent: the agent the top-level agent key names, or the one whose config it
        repeats; None when it names neither."""
        want, named = config("agent"), cls.configs()
        if isinstance(want, str) and want in named:
            return want
        return next((n for n, spec in named.items() if want and spec == want), None)

    @staticmethod
    def is_template(t) -> bool:
        return (isinstance(t, str) and "{prompt}" in t) or (
            isinstance(t, list) and any("{prompt}" in str(w) for w in t)
        )

    @staticmethod
    def fill(template, prompt: str, schema: str = ""):
        """A command template with its placeholders filled: argv for a list, else a line of bash with the prompt
        double-quoted and escaped, and the schema shell-quoted."""
        if isinstance(template, list):
            return [str(w).replace("{prompt}", prompt).replace("{schema}", schema) for w in template]
        quoted = '"%s"' % re.sub(r'(["$`\\])', r"\\\1", prompt)
        return str(template).replace("{prompt}", quoted).replace("{schema}", shlex.quote(schema))

    @property
    def cli(self) -> bool:
        return self.backend == CLI

    @property
    def command(self):
        """Its command template, when it is a cli agent with one; else None."""
        return self.cmd if self.cli and self.is_template(self.cmd) else None

    @property
    def base_url(self) -> str:
        """Where its inference service's /v1 api is: the service's base_url, else its port on this host."""
        cfg = config("services.%s" % self.backend) if re.fullmatch(r"[A-Za-z0-9_-]+", self.backend) else None
        if not isinstance(cfg, dict) or cfg.get("kind") != "inference":
            raise Agent.Exception("backend %r is neither cli nor an inference service in the config" % self.backend)
        if cfg.get("enabled") is False:
            raise Agent.Exception("the %s service is disabled" % self.backend)
        return (cfg.get("base_url") or "http://127.0.0.1:%s/v1" % cfg.get("port")).rstrip("/")

    def run(self, pieces, timeout: int = 300, cwd: Optional[str] = None) -> str:
        """One run over resolved pieces of context, as what it said. A cli agent gets one prompt, with the source on its
        stdin; an inference agent gets the instructions as its system turn, and with tools it may call, a turn over the
        gateway. This class's Exception when it cannot be run or fails."""
        if not self.cli:
            text = pieces.with_source(pieces.request(listings=False))
            tools = [t.name for t in pieces.tools]
            said = (
                self.turn(pieces.instructions, text, tools) if tools else self.chat(pieces.instructions, text, timeout)
            )
            # a reasoning model's thinking is not its answer
            return THINKING.sub("", said).strip()
        if not self.command:
            raise Agent.Exception("the agent's cmd is not a command template with {prompt}")
        source = pieces.source
        on_stdin = "The %s is on stdin." % source.label if source and source.text.strip() else ""
        prompt = "\n\n".join(x for x in (pieces.instructions, on_stdin, pieces.request(listings=True)) if x)
        cmd = self.fill(self.command, prompt)
        try:
            done = subprocess.run(
                cmd if isinstance(cmd, list) else ["bash", "-c", cmd],
                input=source.text if source else "",
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=cwd,
            )
        except subprocess.TimeoutExpired:
            raise Agent.Exception("the agent gave no answer within %ds" % timeout)
        except OSError as e:
            raise Agent.Exception("the agent's command could not start: %s" % e.strerror)
        said = (done.stdout or "").strip() or (done.stderr or "").strip()
        if done.returncode:
            raise Agent.Exception("the agent exited %d: %s" % (done.returncode, said[-400:] or "with no output"))
        return said

    def chat(self, system: str, user: str, timeout: int = 300) -> str:
        """One chat completion: the instructions as its system turn, the request as its user turn."""
        if not isinstance(self.model, str) or not self.model:
            raise Agent.Exception("the agent names no model")
        url = self.base_url + "/chat/completions"
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
        body = json.dumps({"model": self.model, "messages": messages, "stream": False}).encode()
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}), timeout=timeout
            ) as r:
                reply = json.load(r)
        except urllib.error.HTTPError as e:
            raise Agent.Exception("%s answered %d: %s" % (self.backend, e.code, http_detail(e)))
        except urllib.error.URLError as e:
            raise Agent.Exception("cannot reach the %s service at %s: %s" % (self.backend, url, e.reason))
        except TimeoutError:
            raise Agent.Exception("the %s service gave no answer within %ds" % (self.backend, timeout))
        except ValueError:
            raise Agent.Exception("the %s service answered with something other than json" % self.backend)
        try:
            return reply["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise Agent.Exception("the %s service's answer has no message in it" % self.backend)

    def turn(self, instructions: str, text: str, tools: list[str]) -> str:
        """A turn with MCP tools it may call, through src:plugin:harness:uvx/ail.py, over the gateway the hub carries at /mcp; the
        instructions and text come resolved, so the turn fetches nothing but the tools."""
        req = {
            "instructions": instructions,
            "text": text,
            "tools": tools,
            "gateway": "http://127.0.0.1:%d/mcp" % int(config("services.hub.port") or 18096),
            "model": {"base_url": self.base_url, "model": self.model},
        }
        reply = plugin.uvx(req, "ail")
        if reply.get("error"):
            raise Agent.Exception("the agent's turn failed: %s" % reply["error"])
        return str(reply.get("reply") or "")


def http_detail(e) -> str:
    """What an error reply says about itself, cut to one short line."""
    try:
        said = json.loads(e.read() or b"{}")
        said = (said.get("error") or {}).get("message") if isinstance(said.get("error"), dict) else said.get("error")
    except (ValueError, AttributeError, OSError):
        said = None
    return str(said or e.reason).splitlines()[0][:200]
