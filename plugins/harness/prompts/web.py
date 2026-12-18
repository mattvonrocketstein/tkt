"""The prompts concern's page, urn:tkt:plugin:harness/prompts: the gateway's prompts other than roles."""

from microdot.wsgi import Microdot

from libtkt.harness.prompts.page import page
from libtkt.views import serve

app = Microdot()


@app.get("/")
def prompts(request):
    return page("Prompts")


serve(app)
