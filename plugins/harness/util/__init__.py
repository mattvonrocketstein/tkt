"""What harness's concern pages share: where the site is, a config section as a dict, an agent's model, and an html
response."""

import os
import re

from microdot.wsgi import Response

from libtkt import config
from libtkt.harness.agent import rendered

HOME = re.sub(r"/ext/tkt/plugin/.*$", "", os.environ.get("SCRIPT_NAME") or "")


def configured(path: str) -> dict:
    """The config section at path, or an empty dict for none, one that is not a dict, or a config that fails."""
    try:
        found = config(path) or {}
    except RuntimeError:
        found = {}
    return found if isinstance(found, dict) else {}


def agent_model(conf) -> tuple:
    """An agent's config as a dict, its rendered command, and the model it names or its command's --model gives."""
    conf = conf if isinstance(conf, dict) else {"cmd": conf} if conf else {}
    cmd = rendered(conf)
    model = conf.get("model") or (re.search(r"--model\s+(\S+)", cmd if isinstance(cmd, str) else "") or [None, ""])[1]
    return conf, cmd, model or ""


def html(text: str) -> Response:
    """The text as a whole html response."""
    return Response(text, 200, {"Content-Type": "text/html; charset=utf-8"})
