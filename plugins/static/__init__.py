"""static's library, imported as from libtkt import static: the sites the merged config gives, and their urns,
urn:tkt:static:<site>."""

import json

from libtkt import Plugin, config
from libtkt.urn import Urn

plugin = Plugin("static")


def sites():
    """The merged config's sites, by name; tkt does the merging."""
    found = config("plugins.static.websocket.sites") or {}
    return {name: site for name, site in found.items() if isinstance(site, dict)}


class Site(Urn, kind="static"):
    """A static site, urn:tkt:static:<site>."""

    noun_given = "static site"

    @property
    def site(self) -> str:
        return self.id

    def exists(self) -> bool:
        return self.site in sites()

    def resolve(self) -> str:
        """The site's config as json, led by its name; ValueError for a site the config does not give."""
        found = sites().get(self.site)
        if found is None:
            raise ValueError("static: no site named %s" % self.site)
        return json.dumps(dict({"name": self.site}, **found), indent=2)
