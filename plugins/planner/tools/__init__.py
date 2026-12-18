"""planner's tools, one module each in this folder, every one imported here so that discovering tools declares them all;
each module's public names, by its __all__, are this package's too."""

import importlib
import pkgutil


def drop_nulls(value):
    """The value with every field aql left null taken out, at any depth."""
    if isinstance(value, dict):
        return {k: drop_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [drop_nulls(v) for v in value]
    return value


def line(what: str) -> dict:
    return {"type": "string", "minLength": 1, "pattern": "^[^\\n]+$", "description": what}


for _info in pkgutil.iter_modules(__path__):
    _module = importlib.import_module("%s.%s" % (__name__, _info.name))
    globals().update({n: getattr(_module, n) for n in getattr(_module, "__all__", ())})
