"""libtkt's pure helpers: no tracker, no config, no kind of its own."""

import datetime
import os
import re


def person() -> str:
    """Who asks a request fossil handed a page: its fossil user when signed in, else Human, since localhost's
    auto-login is no one's."""
    signed_in = re.search(r"(^|;)\s*fossil-[0-9a-f]{16}=", os.environ.get("HTTP_COOKIE") or "")
    return (signed_in and os.environ.get("FOSSIL_USER")) or "Human"


def now() -> str:
    """This moment as a timestamp to the millisecond in utc, as JavaScript's toISOString writes it."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
