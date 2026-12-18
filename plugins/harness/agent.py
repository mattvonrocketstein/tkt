"""An agent of the config, and one run of it. A cli agent's command runs as a process; an inference agent asks its
service's OpenAI-compatible api, or, given MCP tools, takes a turn over the gateway through src:plugin:harness:uvx/ail.py.

Every agent is an object with a backend. The cli backend has cmd, a command template with a {prompt} placeholder; a
bare template, a string or a list of words, is short for it. Any other backend names an inference service, which serves
the agent's model."""

import dataclasses
import json
import os
import re
import shlex
import subprocess
import urllib.error
import urllib.request
from typing import Any, Optional

import logging
import time

import libtkt
from libtkt import Plugin, config, log, proc
from libtkt.urn import Urn

from . import anon, brief, inference_url, plugin, shown, told
from .grant import Grant, pydantic

LOG = log("harness.agent")

THINKING = re.compile(r"<think>.*?</think>\s*", re.S)
CLI = "cli"
DEFAULT_TIMEOUT = 300
# what a run that is no tool's needs: to read the project and its history, keep its job's files, and drive tkt by its skill
SKILLED = ("project/read", "mcp/git/read-only", "jobs/write", "harness/tkt", "mcp/skills")


class AgentUrn(Urn, kind="agent"):
    """An agent of the config, urn:tkt:agent:<name>; an mchat on one runs as the agent does."""

    noun_given = "agent"
    list_route = "/ext/tkt/plugin/harness/agents"
    routes = {"": list_route}

    @classmethod
    def parse(cls, text: str, known=None) -> "AgentUrn":
        """An agent's urn; ValueError for one that names no agent."""
        found = super().parse(text, known)
        if not found.id:
            raise ValueError("not an agent urn: %s" % text)
        return found

    def agent(self) -> "Agent":
        return Agent.named(self.id)


@libtkt.dataclass(frozen=True)
class Agent:
    """An agent in its long form: its name, its backend, its cmd for the cli backend or its model for an inference
    service, and its tags."""

    name: str = ""
    backend: str = CLI
    cmd: Any = None
    model: Optional[str] = None
    tags: list = dataclasses.field(default_factory=list)
    filter: Any = None
    grants: list = dataclasses.field(default_factory=list)
    timeout: int = DEFAULT_TIMEOUT
    prompt: str = ""
    template: str = ""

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
        filter = spec.get("filter")
        if not (
            filter is None
            or isinstance(filter, str)
            or isinstance(filter, list)
            and all(isinstance(w, str) for w in filter)
        ):
            raise Agent.Exception("an agent's filter is a jq program, as text or a list of its lines")
        grants = spec.get("grants", [])
        if not (isinstance(grants, list) and all(isinstance(g, str) and g for g in grants)):
            raise Agent.Exception("an agent's grants are a list of grant names")
        timeout = spec.get("timeout", DEFAULT_TIMEOUT)
        if not (isinstance(timeout, int) and not isinstance(timeout, bool) and timeout > 0):
            raise Agent.Exception("an agent's timeout is a whole number of seconds")
        prompt = spec.get("prompt", "")
        if not isinstance(prompt, str):
            raise Agent.Exception("an agent's prompt is text, an @ reference to a file, or a urn")
        cmd = spec.get("cmd")
        if spec.get("template") is not None:
            cmd, filter = cls.templated(spec, filter)
        return cls(
            name=name,
            backend=spec["backend"],
            cmd=cmd,
            model=spec.get("model"),
            tags=tags,
            filter=filter,
            grants=grants,
            timeout=timeout,
            prompt=prompt.strip(),
            template=spec.get("template") or "",
        )

    @staticmethod
    def templated(spec, filter):
        """A cli agent's cmd and filter from the command template it names, which the plugin its name starts with
        defines: the template's cmd with {extra} filled from its own list, each word double-quoted so an environment
        variable in it takes the run's value, and the template's filter unless it gives its own."""
        name = spec.get("template")
        owner = name.partition("/")[0] if isinstance(name, str) else ""
        found = config("plugins.%s.templates" % owner) if re.fullmatch(r"[A-Za-z0-9_-]+", owner) else None
        tpl = found.get(name) if isinstance(found, dict) else None
        if not (isinstance(tpl, dict) and isinstance(tpl.get("cmd"), str)):
            raise Agent.Exception(
                "no command template %r: the %s plugin defines none of that name" % (name, owner or "named")
            )
        if spec.get("cmd") is not None:
            raise Agent.Exception("an agent names a template or gives a cmd, not both")
        lists = {k: spec.get(k, []) for k in ("extra",)}
        for k, v in lists.items():
            if not (isinstance(v, list) and all(isinstance(w, str) for w in v)):
                raise Agent.Exception("an agent's %s are a list of words" % k)
        cmd = tpl["cmd"]
        for k, v in lists.items():
            cmd = cmd.replace("{%s}" % k, " ".join('"%s"' % re.sub(r'(["`\\])', r"\\\1", w) for w in v))
        return cmd, filter if filter is not None else tpl.get("filter")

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
    def fill(template, prompt: str, schema: str = "", fields=None):
        """A command template with its placeholders filled: argv for a list, else a line of bash with the prompt
        double-quoted and escaped, the schema shell-quoted, and each of the caller's fields escaped to sit inside a
        double-quoted word, as a template's extra words are."""
        fields = fields or {}
        if isinstance(template, list):
            out = [str(w).replace("{prompt}", prompt).replace("{schema}", schema) for w in template]
            for k, v in fields.items():
                out = [w.replace("{%s}" % k, str(v)) for w in out]
            return out
        line = str(template)
        for k, v in fields.items():
            line = line.replace("{%s}" % k, re.sub(r'(["$`\\])', r"\\\1", str(v)))
        quoted = '"%s"' % re.sub(r'(["$`\\])', r"\\\1", prompt)
        return line.replace("{prompt}", quoted).replace("{schema}", shlex.quote(schema))

    @property
    def cli(self) -> bool:
        return self.backend == CLI

    @property
    def prompt_text(self) -> str:
        """Its prompt by value, as an action's is read: a urn dereferenced, an @ reference's file, its {plugin_dir}
        and {project} filled in and a relative path taken from this plugin's folder, else the text as it is; empty
        without one. This class's Exception when it cannot be read."""
        try:
            if self.prompt.startswith("urn:tkt:"):
                return str(~Urn.parse(self.prompt)).strip()
            if self.prompt.startswith("@"):
                base = plugin.dir or ""
                project = os.path.dirname(os.environ.get("TKT_DB") or "") or os.getcwd()
                name = self.prompt[1:].replace("{plugin_dir}", base).replace("{project}", project)
                with open(os.path.join(base, os.path.expanduser(name)), encoding="utf-8") as f:
                    return f.read().strip()
        except (ValueError, LookupError, OSError, RuntimeError, AttributeError) as e:
            raise Agent.Exception("agent %s: cannot read its prompt %s (%s)" % (self.name, self.prompt, e))
        return self.prompt

    @property
    def filter_argv(self) -> Optional[list]:
        """The command its cli stdout runs through, from its filter's jq program; None without one."""
        return proc.jq(self.filter) if self.cli and self.filter else None

    @property
    def command(self):
        """Its command template, when it is a cli agent with one, its {model} filled from its model and its {grants}
        left empty; else None."""
        return self.granted()

    def able(self, needs=()) -> list:
        """Those of the grants named that its config lists."""
        return [n for n in needs if n in self.grants]

    def check(self, needs=()) -> None:
        """Nothing, when this agent lists every grant named; else this class's Exception naming the first it does
        not. A cli agent is granted by its {grants} placeholder, so a need takes one in its cmd, and takes its prompt
        by its {system} placeholder, so an agent with a prompt needs that one."""
        for need in needs:
            if need not in self.grants:
                raise Agent.Exception("agent %s cannot grant %r: its grants do not list it" % (self.name, need))
        if self.cli and needs and "{grants}" not in str(self.cmd):
            raise Agent.Exception("agent %s cannot grant %s: its cmd has no {grants}" % (self.name, ", ".join(needs)))
        if self.cli and self.prompt and "{system}" not in str(self.cmd):
            raise Agent.Exception("agent %s cannot take its prompt: its cmd has no {system}" % self.name)

    def compile(self, needs=()) -> list:
        """The grants named as this agent's backend takes them: for a cli agent the words of its command, written by
        the plugin its template's name starts with, and for an inference agent the capabilities pydantic-ai takes. This
        class's Exception for a grant it does not list, or a cli agent no plugin compiles for; Grant's for a grant
        that is not defined or a capability the backend cannot be given."""
        for need in needs:
            if need not in self.grants:
                raise Agent.Exception("agent %s cannot grant %r: its grants do not list it" % (self.name, need))
        if not needs:
            return []
        capabilities = Grant.capabilities_of(needs)
        if not self.cli:
            return pydantic(capabilities, os.path.dirname(os.environ.get("TKT_DB") or "") or os.getcwd())
        if not self.template:
            raise Agent.Exception(
                "agent %s cannot grant %s: its cmd names no template, so no plugin compiles it"
                % (self.name, ", ".join(needs))
            )
        owner = self.template.partition("/")[0]
        written = getattr(libtkt.library(owner), "compile", None)
        if not callable(written):
            raise Agent.Exception(
                "agent %s cannot grant %s: the %s plugin compiles no grants for its template %s"
                % (self.name, ", ".join(needs), owner, self.template)
            )
        return written(capabilities)

    @staticmethod
    def word(w: str) -> str:
        """A word of a line of bash: as it is when plain, else double-quoted, so a variable in it takes the run's
        value."""
        return w if re.fullmatch(r"[A-Za-z0-9_./=:,+@%-]+", w) else '"%s"' % re.sub(r'(["`\\])', r"\\\1", w)

    def granted(self, needs=()):
        """Its command template with {model} filled, {system} filled with its prompt's text, empty without one, and
        {grants} filled with the grants named as compile writes them, a word of its own in a list template; None when
        it is no cli agent with one. Check's or compile's Exception when it cannot be granted one or take its
        prompt."""
        self.check(needs)
        if not (self.cli and self.is_template(self.cmd)):
            return None
        try:
            words = self.compile(needs)
        except Grant.Exception as e:
            raise Agent.Exception("agent %s cannot grant %s: %s" % (self.name, ", ".join(needs), e))
        model = self.model or "{model}"
        system = self.prompt_text if "{system}" in str(self.cmd) else ""
        if isinstance(self.cmd, list):
            out = []
            for w in self.cmd:
                w = str(w).replace("{model}", model).replace("{system}", system)
                out += words if w == "{grants}" else [w.replace("{grants}", " ".join(words))]
            return out
        quoted = '"%s"' % re.sub(r'(["$`\\])', r"\\\1", system)
        return (
            self.cmd.replace("{model}", model)
            .replace("{system}", quoted)
            .replace("{grants}", " ".join(self.word(w) for w in words))
        )

    def led(self, system: str = "") -> str:
        """A run's system text with this agent's prompt ahead of it."""
        return "\n\n".join(x for x in (self.prompt_text, system) if x)

    @property
    def base_url(self) -> str:
        """Where its inference service's /v1 api is: the service's base_url, else its port on this host."""
        cfg = config("services.%s" % self.backend) if re.fullmatch(r"[A-Za-z0-9_-]+", self.backend) else None
        if not isinstance(cfg, dict) or cfg.get("kind") != "inference":
            raise Agent.Exception("backend %r is neither cli nor an inference service in the config" % self.backend)
        if cfg.get("enabled") is False:
            raise Agent.Exception("the %s service is disabled" % self.backend)
        return inference_url(cfg)

    @staticmethod
    def rules(needs=()) -> str:
        """What the grants named tell an agent of how to use them, such as what of git it may run, under one heading."""
        told = [g.instructions for g in (Grant.named(n) for n in needs) if g.instructions]
        return "\n\n".join(["What you are allowed:"] + told) if told else ""

    def run(
        self, pieces, timeout: Optional[int] = None, cwd: Optional[str] = None, needs=(), fields=None, heard=None
    ) -> str:
        """One run over resolved pieces of context, as what it said, granted the capabilities named, within timeout
        seconds, by default the agent's own. A cli agent gets one prompt, the source on its stdin, fields filling the
        caller's placeholders, and heard each raw line of its stdout as it comes; an inference agent gets the
        instructions as its system turn and, with tools, a turn over the gateway. Pieces may be a prompt as text.
        This class's Exception when it cannot be run, cannot grant a capability, or fails."""
        command = self.granted(needs)
        timeout = timeout or self.timeout
        if isinstance(pieces, str):
            pieces = Bare(pieces)
        instructions = "\n\n".join(x for x in (pieces.instructions, self.rules(needs)) if x)
        if not self.cli:
            text = pieces.with_source(pieces.request(listings=False))
            tools = [t.name for t in pieces.tools]
            said = self.turn(instructions, text, tools) if tools else self.chat(instructions, text, timeout)
            # a reasoning model's thinking is not its answer
            return THINKING.sub("", said).strip()
        if not command:
            raise Agent.Exception("the agent's cmd is not a command template with {prompt}")
        source = pieces.source
        on_stdin = "The %s is on stdin." % source.label if source and source.text.strip() else ""
        prompt = "\n\n".join(x for x in (instructions, on_stdin, pieces.request(listings=True)) if x)
        cmd = self.fill(command, prompt, fields=fields)
        argv = cmd if isinstance(cmd, list) else ["bash", "-c", cmd]
        LOG.info(
            "runs cli agent %s",
            self.name,
            extra={
                "data": {
                    "template": command,
                    "needs": list(needs),
                    "argv0": anon(argv[0]),
                    "cwd": anon(cwd),
                    "timeout": timeout,
                    "prompt_chars": len(prompt),
                    "rules_chars": len(self.rules(needs)),
                    "stdin": {"source": source.label, "chars": len(source.text)} if source else None,
                }
            },
        )
        LOG.debug("prompt for cli agent %s", self.name, extra={"data": told(prompt)})
        began = time.monotonic()
        try:
            # what the filter logs, its thinking and tool calls, goes to the run's trace as it comes, as a job's log
            trace = libtkt.TRACE_TO.get()
            if heard:
                done = proc.run(
                    argv, input=source.text if source else "", timeout=timeout, cwd=cwd, said=trace, said_out=heard
                )
                if self.filter_argv:
                    rc = done.returncode
                    done = proc.run(self.filter_argv, input=done.stdout, timeout=timeout, cwd=cwd, said=trace)
                    done.returncode = done.returncode or rc
            else:
                done = proc.run(
                    argv, self.filter_argv, input=source.text if source else "", timeout=timeout, cwd=cwd, said=trace
                )
        except subprocess.TimeoutExpired:
            raise Agent.Exception("the agent gave no answer within %ds" % timeout)
        except OSError as e:
            raise Agent.Exception("the agent's command could not start: %s" % e.strerror)
        from libtkt.jobs import ledger

        ledger.logged(done.stderr)
        said = (done.stdout or "").strip() or (done.stderr or "").strip()
        LOG.log(
            logging.WARNING if done.returncode else logging.INFO,
            "cli agent %s exited %d",
            self.name,
            done.returncode,
            extra={
                "data": {
                    "took": round(time.monotonic() - began, 1),
                    "stdout_chars": len(done.stdout or ""),
                    "stderr": told(done.stderr, 400),
                }
            },
        )
        if done.returncode:
            raise Agent.Exception("the agent exited %d: %s" % (done.returncode, said[-400:] or "with no output"))
        return said

    def chat(self, system: str, user: str, timeout: int = 300) -> str:
        """One chat completion: the instructions as its system turn, the request as its user turn."""
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
        return self.complete(messages, timeout)

    def complete(self, messages: list, timeout: int = 300) -> str:
        """The answer to a whole conversation, as role and content messages, from its inference service, its prompt
        leading the system turn."""
        if not isinstance(self.model, str) or not self.model:
            raise Agent.Exception("the agent names no model")
        if self.prompt:
            given = messages[0] if messages and messages[0].get("role") == "system" else None
            system = {"role": "system", "content": self.led(given["content"] if given else "")}
            messages = [system] + list(messages[1:] if given else messages)
        url = self.base_url + "/chat/completions"
        body = json.dumps({"model": self.model, "messages": messages, "stream": False}).encode()
        LOG.info(
            "chat %s on %s",
            self.name,
            self.backend,
            extra={
                "data": {
                    "url": url,
                    "model": self.model,
                    "timeout": timeout,
                    "messages": len(messages),
                    "chars": sum(len(m.get("content") or "") for m in messages),
                }
            },
        )
        LOG.debug(
            "messages for chat %s",
            self.name,
            extra={"data": {"messages": [dict(m, content=told(m.get("content"))) for m in messages]}},
        )
        began = time.monotonic()
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}), timeout=timeout
            ) as r:
                reply = json.load(r)
        except urllib.error.HTTPError as e:
            raise Agent.Exception("%s answered %d: %s" % (self.backend, e.code, _http_detail(e)))
        except urllib.error.URLError as e:
            raise Agent.Exception("cannot reach the %s service at %s: %s" % (self.backend, url, e.reason))
        except TimeoutError:
            raise Agent.Exception("the %s service gave no answer within %ds" % (self.backend, timeout))
        except ValueError:
            raise Agent.Exception("the %s service answered with something other than json" % self.backend)
        first = (reply.get("choices") or [{}])[0] if isinstance(reply, dict) else {}
        if isinstance(reply, dict):
            from libtkt.jobs import ledger

            ledger.spent(reply.get("model") or self.model, reply.get("usage"))
        LOG.info(
            "chat %s answered",
            self.name,
            extra={
                "data": {
                    "took": round(time.monotonic() - began, 1),
                    "model": reply.get("model") if isinstance(reply, dict) else None,
                    "finish_reason": first.get("finish_reason") if isinstance(first, dict) else None,
                    "usage": reply.get("usage") if isinstance(reply, dict) else None,
                }
            },
        )
        try:
            return reply["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise Agent.Exception("the %s service's answer has no message in it" % self.backend)

    def turn(self, instructions: str, text: str, tools: list[str]) -> str:
        """A turn with MCP tools it may call, through src:plugin:harness:uvx/ail.py, over the gateway the hub carries at /mcp; the
        instructions, led by its prompt, and text come resolved, so the turn fetches nothing but the tools."""
        instructions = self.led(instructions)
        req = {
            "instructions": instructions,
            "text": text,
            "tools": tools,
            "gateway": Plugin["mcp"].gateway,
            "model": {"base_url": self.base_url, "model": self.model},
        }
        LOG.info(
            "turn %s through uvx ail",
            self.name,
            extra={
                "data": {
                    "model": req["model"],
                    "gateway": req["gateway"],
                    "tools": tools,
                    "instructions_chars": len(instructions or ""),
                    "text_chars": len(text),
                }
            },
        )
        LOG.debug(
            "prompts for turn %s", self.name, extra={"data": {"instructions": told(instructions), "text": told(text)}}
        )
        began = time.monotonic()
        reply = plugin.uvx(req, "ail")
        from libtkt.jobs import ledger

        ledger.answered(reply.pop("spent", None))
        LOG.log(
            logging.WARNING if reply.get("error") else logging.INFO,
            "turn %s ended",
            self.name,
            extra={"data": {"took": round(time.monotonic() - began, 1), "error": reply.get("error")}},
        )
        if reply.get("error"):
            raise Agent.Exception("the agent's turn failed: %s" % reply["error"])
        return str(reply.get("reply") or "")


@dataclasses.dataclass(frozen=True)
class Bare:
    """A prompt as text, standing in for resolved pieces: no instructions, source or tools, its text the request."""

    text: str
    instructions: str = ""
    source: Any = None
    tools: tuple = ()

    def request(self, listings=True) -> str:
        return self.text

    def with_source(self, text: str) -> str:
        return text


def rendered(conf):
    """An agent's config as its cmd, from the template it names if it names one; the cmd as given when it is malformed."""
    try:
        return Agent.of(conf).cmd
    except Agent.Exception:
        return conf.get("cmd") if isinstance(conf, dict) else conf


def _http_detail(e) -> str:
    """What an error reply says about itself, cut to one short line."""
    try:
        said = json.loads(e.read() or b"{}")
        said = (said.get("error") or {}).get("message") if isinstance(said.get("error"), dict) else said.get("error")
    except (ValueError, AttributeError, OSError):
        said = None
    return str(said or e.reason).splitlines()[0][:200]
