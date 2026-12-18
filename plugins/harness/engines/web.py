"""The engines concern's page, urn:tkt:plugin:harness/engines: the inference services the agents can run on."""

from microdot.wsgi import Microdot

from libtkt.harness.data import answered
from libtkt.harness.engines.page import page
from libtkt.views import serve, wanted_json

app = Microdot()


@app.get("/")
def engines(request):
    return answered("engines") if wanted_json(request) else page()


serve(app)
