"""The mchat concern's page, urn:tkt:plugin:harness/mchat: the one mchat widget, and at /<agent> the same widget open
on that agent's model."""

from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt import ui
from libtkt.harness import Agent, AgentUrn
from libtkt.harness.mchat import Model
from libtkt.util import person
from libtkt.views import files, serve, skinned

app = Microdot()
_TEXT = {"Content-Type": "text/plain; charset=utf-8"}


_ICON = (
    '<span class="tkt-ui-icon" aria-hidden="true" '
    'style="--tkt-icon: url(&quot;/uv/plugin/ui/icons/message-chatbot.svg&quot;)"></span> '
)


def _page(title, urn=""):
    box = '<div class="tkt-mchat" data-mchat-open="%s" data-nick="%s"></div>' % (esc(urn), esc(person()))
    body = ui.card(_ICON + esc(title), box, kind="tkt-card-mchat")
    return skinned(title, '%s<script src="%s/mchat.js"></script>\n' % (body, esc(files())))


@app.get("/")
def index(request):
    return _page("mchat")


@app.get("/<name>")
def agent(request, name):
    """The widget open on an agent, which chats as the agent runs; 404 for no such agent, or one with no model."""
    try:
        found = Agent.named(name)
    except Agent.Exception as e:
        return Response(str(e), 404, _TEXT)
    if not Model.of_agent(found.backend, found.model, found.cmd):
        return Response("agent %s has no model an mchat can reach" % name, 404, _TEXT)
    return _page("mchat " + name, str(AgentUrn("agent", name)))


serve(app)
