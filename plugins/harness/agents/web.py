"""The agents concern's page, urn:tkt:plugin:harness/agents: the agents the config names."""

from microdot.wsgi import Microdot

from libtkt.harness.agents.page import page
from libtkt.harness.data import answered
from libtkt.views import serve, wanted_json

app = Microdot()


@app.get("/")
def agents(request):
    return answered("agents") if wanted_json(request) else page("agents")


serve(app)
