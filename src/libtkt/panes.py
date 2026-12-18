"""Plugins whose config names panes, one shown at a time, as kanban's boards and dboard's dashboards: PanePlugin is the
plugin, PaneUrn the model of one pane, urn:tkt:<kind>:<name>."""

from . import Plugin
from .urn import Urn


def live(pane) -> bool:
    """Whether a pane shows: always without a when query, else only while that query finds a row, and not when it fails."""
    from .schema import sql

    when = pane.get("when")
    if not when:
        return True
    try:
        return bool(sql(str(when)))
    except (RuntimeError, ValueError):
        return False


def showing(panes) -> dict:
    """The panes of a config's value that show now, by name: each an object whose when query, if any, finds a row."""
    return {n: p for n, p in (panes or {}).items() if isinstance(p, dict) and live(p)}


class PanePlugin(Plugin):
    """A plugin whose panes are under key in its config; its pages carry the panes chip, their tabs ahead of its own."""

    def __init__(self, name=None, key="boards", **options):
        super().__init__(name, **options)
        self.key = key

    def panes(self) -> dict:
        return showing(self.config(self.key))

    def chip(self, name: str, base: str) -> str:
        """The mark ui makes the page's panes chip from: every pane's tab, the one named marked."""
        from .views import ViewPane

        return '<span hidden data-tkt-panes="%s">%s</span>\n' % (self.name, ViewPane(self.panes(), base).tabs(name))


class PaneUrn(Urn):
    """One pane of a PanePlugin, named by its id; a subclass names its kind and its plugin."""

    plugin: PanePlugin = None

    def __init_subclass__(cls, **options):
        super().__init_subclass__(**options)
        if cls.plugin is not None:
            home = "/ext/tkt/plugin/%s" % cls.plugin.name
            cls.list_route, cls.routes = home, {"": home + "/{path}"}

    @property
    def spec(self):
        """Its config, None for a pane that does not show."""
        return self.plugin.panes().get(self.id)

    @property
    def label(self) -> str:
        return str((self.spec or {}).get("label") or self.id)

    def exists(self) -> bool:
        return self.spec is not None

    @classmethod
    def lineage(cls) -> dict:
        """Every pane that shows, by its name, all at the top."""
        return {name: None for name in cls.plugin.panes()}
