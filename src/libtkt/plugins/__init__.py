"""Every plugin tkt finds, as a package: libtkt.plugins.<name> is that plugin's folder, its __init__.py the module."""

import json
import os


def _roots():
    """The folders that hold the plugins tkt finds, in the order it finds them."""
    from libtkt import tkt

    try:
        found = json.loads(tkt("config", "--plugins") or "{}").get("plugins") or []
    except (RuntimeError, ValueError):
        found = []
    roots = []
    for p in found:
        root = os.path.dirname(p["dir"])
        if root not in roots:
            roots.append(root)
    return roots


__path__ = _roots()
