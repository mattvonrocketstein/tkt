"""The roles concern's page, urn:tkt:plugin:harness/roles: the gateway's role prompts, drawn by the prompts concern."""

from microdot.wsgi import Microdot

from libtkt.harness.data import answered
from libtkt.harness.prompts.page import page
from libtkt.views import serve, wanted_json

app = Microdot()


@app.get("/")
def roles(request):
    if wanted_json(request):
        return answered("roles")
    return page("Roles")


serve(app)
