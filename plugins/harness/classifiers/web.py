"""The classifiers concern's page, urn:tkt:plugin:harness/classifiers: the classifiers the config names, drawn by the
agents concern."""

from microdot.wsgi import Microdot

from libtkt.harness.agents.page import page
from libtkt.harness.data import answered
from libtkt.views import serve, wanted_json

app = Microdot()


@app.get("/")
def classifiers(request):
    return answered("classifiers") if wanted_json(request) else page("classifiers")


serve(app)
