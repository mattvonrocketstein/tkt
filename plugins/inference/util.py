"""inference's api: the inference servers the config names, and the models each serves. Every engine is asked through its
OpenAI-compatible /v1 api; an engine with more to say, such as ollama, adds its own details by model id."""

import json
import os
import subprocess
import urllib.error
import urllib.request

from libtkt import config

NAME = os.environ.get("TKT_PLUGIN_NAME") or "inference"
TIMEOUT = 3


def tkt_json(*args):
    """What the tkt that ran this prints for these arguments, as json."""
    # fossil answers as a web server while this is set, as it is when a page runs this
    env = {k: v for k, v in os.environ.items() if k != "GATEWAY_INTERFACE"}
    done = subprocess.run(
        [os.environ.get("TKT_SELF") or "tkt", *args],
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip().removeprefix("tkt: ") or "tkt %s failed" % " ".join(args))
    return json.loads(done.stdout or "null")


def servers(every=False):
    """Each service whose kind is inference, by name, in config order; disabled ones too when every is set."""
    cfgs = config("services") or {}
    return {
        k: v
        for k, v in cfgs.items()
        if isinstance(v, dict) and v.get("kind") == "inference" and (every or v.get("enabled") is not False)
    }


def base_url(cfg):
    """Where a server's /v1 api is: its base_url, else its port on this host."""
    return (cfg.get("base_url") or "http://127.0.0.1:%s/v1" % cfg.get("port")).rstrip("/")


def get(url):
    with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
        return json.load(r)


def ollama_details(cfg):
    """Ollama's own model list, by name: size on disk, family, parameter count and quantization."""
    root = base_url(cfg).removesuffix("/v1")
    out = {}
    for m in (get(root + "/api/tags") or {}).get("models") or []:
        d = m.get("details") or {}
        out[m.get("name")] = {
            "size": m.get("size"),
            "family": d.get("family"),
            "parameters": d.get("parameter_size"),
            "quantization": d.get("quantization_level"),
        }
    return out


# the engines with details beyond /v1, by the engine key a service names
DETAILS = {"ollama": ollama_details}


def models(cfg):
    """The models a server offers, each an id plus whatever its engine adds; raises when the server does not answer."""
    found = [{"id": m.get("id")} for m in (get(base_url(cfg) + "/models") or {}).get("data") or [] if m.get("id")]
    extra = DETAILS.get(cfg.get("engine"))
    if extra:
        try:
            more = extra(cfg)
        except (OSError, ValueError, urllib.error.URLError):
            more = {}
        for m in found:
            m.update({k: v for k, v in (more.get(m["id"]) or {}).items() if v is not None})
    return found


def survey(every=False, only=None):
    """Every inference server with its models, or the error that kept them from being listed; given only, that one server."""
    out = []
    for name, cfg in servers(every).items():
        if only and name != only:
            continue
        row = {
            "name": name,
            "label": cfg.get("label") or name,
            "engine": cfg.get("engine"),
            "base_url": base_url(cfg),
            "enabled": cfg.get("enabled") is not False,
            "models": [],
            "error": None,
        }
        try:
            row["models"] = models(cfg)
        except (OSError, ValueError, urllib.error.URLError) as e:
            row["error"] = str(getattr(e, "reason", None) or e)
        out.append(row)
    return out
