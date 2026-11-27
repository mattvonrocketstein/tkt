"""wiki's page: a redirect to fossil's own index of wiki pages, the wiki having no page of its own."""

import os

home = (os.environ.get("SCRIPT_NAME") or "").removesuffix("/ext/tkt/plugin/wiki")
print("Status: 302 Found\r\nLocation: %s/wcontent\r\nContent-Type: text/plain\r\n\r" % home)
