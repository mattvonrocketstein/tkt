"""openwiki's library, imported as from libtkt import openwiki: its urns, urn:tkt:openwiki:<page>, a page of the
project's OpenWiki by its id in the visualizer's graph, its path under the wiki without .md."""

import json
import os

from libtkt import Plugin
from libtkt.urn import Urn

plugin = Plugin("openwiki")


def workspace() -> str:
    """The openwiki workspace, .tkt/openwiki beside the tracker."""
    return os.path.join(os.path.dirname(os.path.abspath(os.environ.get("TKT_DB") or ".")), ".tkt", "openwiki")


def nodes() -> dict:
    """The visualizer's export of the wiki, each page's node by its id; empty before there is one."""
    try:
        with open(os.path.join(workspace(), "visualizer", "graph.json")) as f:
            found = json.load(f).get("nodes") or []
    except (OSError, ValueError, AttributeError):
        return {}
    return {n["id"]: n for n in found if isinstance(n, dict) and isinstance(n.get("id"), str)}


class Page(Urn, kind="openwiki"):
    """A page of the project's OpenWiki, urn:tkt:openwiki:<page>, as urn:tkt:openwiki:ai-usage/index; its page is the
    openwiki plugin's, reading it in the visualizer. Its title, type and description are the export's."""

    noun_given = "openwiki page"
    routes = {"": "/ext/tkt/plugin/openwiki/page/{path}"}
    list_route = "/ext/tkt/plugin/openwiki"
    json_fields = ("title", "type", "description")

    @property
    def node(self) -> dict:
        """Its node in the visualizer's export; empty for a page the export has not got."""
        return nodes().get(self.id) or {}

    @property
    def title(self) -> str:
        return str(self.node.get("title") or "")

    @property
    def type(self) -> str:
        return str(self.node.get("type") or "")

    @property
    def description(self) -> str:
        return str(self.node.get("description") or "")

    @property
    def file(self) -> str:
        """Its markdown file in the wiki; empty for an id that would leave the wiki."""
        parts = self.id.split("/")
        if not self.id or self.id.startswith("/") or any(p in ("", ".", "..") for p in parts):
            return ""
        return os.path.join(workspace(), "wiki", *parts) + ".md"

    def exists(self) -> bool:
        return bool(self.file) and os.path.isfile(self.file)

    def resolve(self) -> str:
        """Its markdown as the wiki holds it; ValueError for a page the wiki has not got."""
        if not self.exists():
            raise ValueError("openwiki: no page %s" % self.id)
        with open(self.file) as f:
            return f.read()
