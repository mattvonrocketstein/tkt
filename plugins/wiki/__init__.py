"""wiki's library, imported as from libtkt import wiki: its urns, urn:tkt:wiki:<page>."""

import json

from libtkt import Plugin, tkt
from libtkt.urn import Urn

plugin = Plugin("wiki")


class Page(Urn, kind="wiki"):
    """A wiki page, urn:tkt:wiki:<page>."""

    noun_given = "wiki page"

    @property
    def page(self) -> str:
        return self.id

    def exists(self) -> bool:
        """Whether the page's newest version is there and not emptied, as the wiki command judges it, in one query."""
        lit = "'%s'" % self.page.replace("'", "''")
        found = json.loads(
            tkt(
                "sql",
                "--json",
                "select substr(comment,1,1) as mark from event where type='w'"
                " and substr(comment,1,1) in ('+',':','-') and substr(comment,2)=%s"
                " order by mtime desc, objid desc limit 1" % lit,
            )
            or "[]"
        )
        return bool(found) and found[0]["mark"] != "-"

    def resolve(self) -> str:
        return tkt("wiki", "show", self.page)
