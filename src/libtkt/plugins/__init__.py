"""Every plugin tkt finds, as a package: libtkt.plugins.<name> is that plugin's folder, its __init__.py the module."""

import os


def _roots():
    """The folders that hold the plugins tkt finds, in the order it finds them: TKT_PLUGIN_ROOTS, as tkt sets it for a
    plugin it runs, else the folders of tkt config --plugins."""
    given = os.environ.get("TKT_PLUGIN_ROOTS")
    if given is not None:
        return [r for r in dict.fromkeys(given.split(":")) if r and os.path.isdir(r)]
    from libtkt import found_plugins

    try:
        found = found_plugins()
    except (RuntimeError, ValueError):
        found = []
    roots = []
    for p in found:
        root = os.path.dirname(p["dir"])
        if root not in roots:
            roots.append(root)
    return roots


__path__ = _roots()
