"""wiki's json-rpc methods, which the jsonrpc plugin publishes as wiki.<method>: the commands of main.py that need no
stdin, as they are, and page reads and writes that carry the text as a param. Bare, it lists them."""

import os
import sys
from typing import Annotated

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main  # noqa: E402
from main import Base, Force, plugin  # noqa: E402

for fn in (main.list_, main.history, main.lex, main.templates, main.template, main.template_status, main.meta):
    plugin.rpc(fn)
for fn in (
    main.rm,
    main.undo,
    main.lex_set,
    main.lex_rm,
    main.template_new,
    main.template_clone,
    main.copy,
    main.mv,
    main.meta_rm,
    main.link,
    main.unlink,
    main.clone,
):
    plugin.rpc(fn, writes=True)


@plugin.rpc(name="meta_set", writes=True)
def meta_set(page: str, meta: Annotated[dict, "keys to set, kept as given; the other keys stay"]):
    """Set keys of a page's metadata from a json object, keeping the others. The metadata after."""
    import json

    main.check_name(page)
    if not main.exists(page):
        main.missing(page)
    if not meta:
        return main.meta_of(page)
    if "singleton" in meta and not page.startswith("templates/"):
        main.die("%s is not a template; only a templates/ page is a singleton" % page)
    sets = ", ".join("%s, json(%s)" % (main.meta_path(k), main.lit(json.dumps(v))) for k, v in meta.items())
    main.meta_upsert(page, "json_set(meta, %s)" % sets)
    return main.meta_of(page)


@plugin.rpc(name="show")
def show_page(page: str, *, version: Annotated[str, "an earlier version to read instead"] = ""):
    """A page's text and the version it is at, which put's base wants; or an earlier version's text."""
    main.check_name(page)
    if version:
        v = main.pick_version(page, version)
        return {"page": page, "version": v["uuid"][:10], "text": main.version_text(v["uuid"])}
    if not main.exists(page):
        main.missing(page)
    return {"page": page, "version": main.current(page), "text": main.export(page)}


@plugin.rpc(name="put", writes=True)
def put_page(page: str, text: str, *, base: Base = "", force: Force = False):
    """Create or replace a page with text; refused when base is given and the page changed since. Its new version."""
    main.check_name(page)
    main.guard(page, base, force)
    return {"page": page, "version": main.put_text(page, text)}


if __name__ == "__main__":
    plugin.rpc_main(sys.argv[1:])
