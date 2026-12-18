"""dboard's library, imported as from libtkt import dboard: the dashboards the merged config gives."""

from libtkt.panes import PanePlugin, PaneUrn

plugin = PanePlugin("dboard")


class Dboard(PaneUrn, kind="dboard"):
    """A dashboard, urn:tkt:dboard:<name>."""

    noun_given = "dashboard"
    plugin = plugin

    def resolve(self) -> str:
        import json

        return json.dumps(dict(self.spec, label=self.label))
