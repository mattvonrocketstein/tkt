"""harness's data api: its urn and tabs with each concern's rows. The page answers with it, a concern's page answers
with it filtered to that concern, and each concern's view draws its rows from it."""

import json

from libtkt import tkt
from libtkt.harness import roles
from libtkt.harness.agent import AgentUrn
from libtkt.harness.mchat import Model
from libtkt.harness.util import HOME, agent_model, configured
from libtkt.urn import Urn
from libtkt.views import as_json

AT = "urn:tkt:plugin:harness"
OWN = HOME + "/ext/tkt/plugin/harness"
TABS = [
    ("agents", "Agents"),
    ("classifiers", "Classifiers"),
    ("models", "Models"),
    ("engines", "Engines"),
    ("roles", "Roles"),
    ("prompts", "Prompts"),
]


def named(kind) -> list:
    """Each name under plugins.harness.<kind> as a row: its config urn, backend, model, tags and whole config, and
    for an agent an mchat can reach, the urn that opens one."""
    rows = []
    for name, raw in configured("plugins.harness." + kind).items():
        conf, cmd, model = agent_model(raw)
        row = {"name": name, "urn": "urn:tkt:config:plugins.harness.%s.%s" % (kind, name)}
        row.update(backend=conf.get("backend") or "", model=model)
        row["tags"] = [t for t in conf.get("tags") or [] if isinstance(t, str)]
        if kind == "agents" and Model.of_agent(row["backend"], model, cmd):
            row["mchat"] = str(AgentUrn("agent", name))
        rows.append(dict(row, config=raw))
    return rows


def models() -> list:
    """Each model an agent runs that an mchat can reach, as a row: its urn, its id, and the agents that run it."""
    found = {}
    for name, conf in configured("plugins.harness.agents").items():
        conf, cmd, model = agent_model(conf)
        urn = Model.of_agent(conf.get("backend") or "", model, cmd)
        if urn:
            found.setdefault(str(urn), []).append(name)
    return [{"urn": urn, "id": Model.parse(urn).id, "agents": names} for urn, names in sorted(found.items())]


def engines() -> list:
    """Each service of kind inference as a row: its name, its api, whether it is enabled, where the services page
    shows it, and its running state and plugin when the services plugin knows it."""
    found = {n: c for n, c in configured("services").items() if isinstance(c, dict) and c.get("kind") == "inference"}
    try:
        known = {s["name"]: s for s in json.loads(tkt("services", "list", "--json") or "[]")} if found else {}
    except (RuntimeError, ValueError):
        known = {}
    rows = []
    for name, cfg in found.items():
        row = {"name": name, "base_url": cfg.get("base_url") or "", "enabled": cfg.get("enabled") is not False}
        row["href"] = "%s/ext/tkt/plugin/services#svc-%s" % (HOME, name)
        if name in known:
            row.update(state=known[name].get("state") or "", plugin=known[name].get("plugin") or "")
        rows.append(row)
    return rows


ROWS = {
    "agents": lambda: named("agents"),
    "classifiers": lambda: named("classifiers"),
    "models": models,
    "engines": engines,
    "roles": roles.listed,
}


def data(filter: str = "") -> dict:
    """The page's json: its urn, its tabs, and each concern's rows, only the concerns the filter names, by comma,
    when it names any."""
    asked = [n for n in filter.split(",") if n]
    out = dict(Urn.parse(AT).to_json(), tabs=[{"name": k, "label": v, "href": "%s/%s" % (OWN, k)} for k, v in TABS])
    out.update({k: rows() for k, rows in ROWS.items() if not asked or k in asked})
    return out


def answered(filter: str = ""):
    """The page's json as a response."""
    return as_json(data(filter))
