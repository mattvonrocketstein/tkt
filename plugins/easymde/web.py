"""The easymde plugin's routes: a src file's whole text written back, and a resource's body read and written."""

from urllib.parse import urlsplit

from microdot.wsgi import Microdot, Response

from libtkt.urn import Urn
from libtkt.views import serve

app = Microdot()


def foreign(request) -> bool:
    """Whether a request comes from a page on another site."""
    return urlsplit(request.headers.get("Referer") or "").netloc != (request.headers.get("Host") or "?")


def refused(text: str, status: int = 400) -> Response:
    """An error answer as json, its message in error, since fossil wraps a plain text answer in the site's page."""
    return Response({"error": text}, status_code=status)


@app.post("/body")
def body(request):
    """A resource's body, the field its kind keeps its markdown in, read; with text, that text written to it first.
    Refused unless it comes from a page on this server."""
    if foreign(request):
        return refused("refused a request from another site", 403)
    got = request.json or {}
    urn = Urn.load(str(got.get("urn") or "")).bare()
    field = getattr(urn.held, "section_field", "") if urn.held is not None else ""
    if urn.kind == "src" or not field or urn.params:
        return refused("no body to edit in %s" % urn)
    try:
        if got.get("text") is not None:
            urn.typed.write_field(field, str(got["text"]))
        text = ~urn(field=field)
    except Exception as e:
        return refused(str(e))
    return {"urn": str(urn), "field": field, "text": str(text or "")}


@app.post("/save")
def save(request):
    """The text written to the src the urn names, only its lines when it names lines; with was, the text read before,
    refused when the file no longer holds it there; refused unless it comes from a page on this server."""
    if foreign(request):
        return refused("refused a request from another site", 403)
    body = request.json or {}
    urn = Urn.load(str(body.get("urn") or ""))
    if urn.kind != "src":
        return refused("not a src: %s" % urn)
    try:
        was = body.get("was")
        urn.typed.write_field("text", str(body.get("text") or ""), None if was is None else str(was))
    except (NotImplementedError, ValueError) as e:
        return refused(str(e))
    return {"urn": str(urn)}


serve(app)
