"""The models concern's page, urn:tkt:plugin:harness/models: the models the harness's agents run."""

from microdot.wsgi import Microdot

from libtkt.harness.data import answered
from libtkt.harness.models.page import page
from libtkt.views import serve, wanted_json

app = Microdot()


@app.get("/")
def models(request):
    return answered("models") if wanted_json(request) else page()


serve(app)
