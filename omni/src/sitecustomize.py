"""Every plugins folder tkt searches, put on the import path of the python the binary carries, so a plugin imports
another's library by the plugin's name, as in import aql. The folders go in tkt's search order, the
tracker's own first, and after everything else, so a package of the same name installed in python wins."""

import os
import sys


def _homes():
    db = os.environ.get("TKT_DB")
    if db:
        yield os.path.join(os.path.dirname(os.path.abspath(db)), ".tkt", "plugins")
    for home in (os.environ.get("TKT_PLUGINS") or "").split(":"):
        if home:
            yield home


for _home in _homes():
    if os.path.isdir(_home) and _home not in sys.path:
        sys.path.append(_home)
