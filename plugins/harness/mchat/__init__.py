"""The mchat concern, urn:tkt:plugin:harness/mchat: a chat with a model over its api, kept by the hub's
mchat service, open until it is closed. Its urns: a Model, urn:tkt:model:<backend>:<model>, the backend claude
or an inference service of the config and the model its id there, as urn:tkt:model:ollama:qwen3:latest or
urn:tkt:model:claude:opus; or an agent's AgentUrn, urn:tkt:agent:<name>, which chats as that agent runs."""

import os

from libtkt.compose import host_service
from libtkt.urn import Urn

from .. import inference
from ..agent import AgentUrn

CLAUDE = "claude"
# the model aliases the claude command line takes
_CLAUDE_MODELS = ("opus", "sonnet", "haiku")


class Model(Urn, kind="model"):
    """A model a backend serves, by the backend's name and the model's id there."""

    noun_given = "model"
    json_fields = ("backend", "model")
    list_route = "/ext/tkt/plugin/harness/models"
    routes = {"": list_route}

    @classmethod
    def parse(cls, text: str, known=None) -> "Model":
        """One of mchat's urns; ValueError for one that names no backend or no model."""
        found = super().parse(text, known)
        if not found.backend or not found.model:
            raise ValueError("not a model urn: %s" % text)
        return found

    @classmethod
    def make(cls, backend: str, model: str) -> "Model":
        return cls.parse(str(cls("model", "%s:%s" % (backend, model))))

    @classmethod
    def of_agent(cls, backend: str, model: str, cmd=None):
        """An agent's model: an inference agent's, or a cli agent's that runs claude with a --model; None for others."""
        if backend not in ("", "cli"):
            return cls.make(backend, model) if model else None
        words = cmd.split() if isinstance(cmd, str) else [str(w) for w in cmd or []]
        if not words or os.path.basename(words[0]) != CLAUDE or "--model" not in words[:-1]:
            return None
        named = words[words.index("--model") + 1]
        if named == "{model}":
            return cls.make(CLAUDE, model) if model else None
        return cls.make(CLAUDE, named)

    @property
    def backend(self) -> str:
        return self.id.partition(":")[0]

    @property
    def model(self) -> str:
        return self.id.partition(":")[2]

    def exists(self) -> bool:
        """Whether its backend is the claude command line or an inference service of the config."""
        return self.backend == CLAUDE or self.backend in inference()

    @classmethod
    def lineage(cls) -> dict:
        """The models the config names, all at the top: claude's aliases, and each inference service's model."""
        found = ["%s:%s" % (CLAUDE, m) for m in _CLAUDE_MODELS]
        found += ["%s:%s" % (name, cfg["model"]) for name, cfg in inference(every=True).items() if cfg.get("model")]
        return {id: None for id in found}


def mchat_urn(text: str) -> Urn:
    """The urn an mchat is about: an agent's, else a model's; ValueError for neither."""
    return AgentUrn.parse(text) if str(text).startswith("urn:tkt:agent:") else Model.parse(text)


def websocket_config(conf: dict) -> dict:
    """The harness/mchat socket's config: where the mchat service is, as the hub's container reaches it."""
    return dict(conf, service=host_service("mchat"))
