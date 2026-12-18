"""src's pages: the top of this repo and of the tracker's folder, and each file or folder's own, by its src id."""

import json
from html import escape as esc

from microdot.wsgi import Microdot, Response

from libtkt import config, git, tkt
from libtkt.ui import card
from libtkt.urn import LISTINGS, PROVIDERS, Src, folder_of, fs_recent, git_recent
from libtkt import views
from libtkt.views import home, serve

app = Microdot()
# the providers the list page shows the top of, each with the meta it is read with
TOPS = (("git", ""), ("fs", ""))


def file_icon(path: str, cls: str = "tkt-card-icon") -> str:
    """A file's icon, from the src kind's icons by its whole name, else its last extension, else the kind's own.
    Its tooltip names its type, and says so when that type has no icon of its own."""
    kind = config("plugins.src.kinds.src") or {}
    name = path.rstrip("/").rpartition("/")[2]
    bare = name.lstrip(".")
    ext = "." + name.rpartition(".")[2].lower() if "." in bare else ""
    icons = kind.get("icons") or {}
    known = icons.get(name) or icons.get(ext)
    title = (ext[1:] + " file" if ext else bare or "file") + ("" if known else " (unknown type)")
    return icon_span(known or kind.get("icon") or "file", cls, title=title)


def icon_span(icon: str, cls: str, plugin: str = "ui", title: str = "") -> str:
    """An icon's span; with a title it is an image by that name, else decoration."""
    said = 'role="img" title="%s" aria-label="%s"' % (esc(title), esc(title)) if title else 'aria-hidden="true"'
    span = '<span class="tkt-ui-icon %s" %s style="--tkt-icon: url(&quot;%s/uv/plugin/%s/icons/%s.svg&quot;)"></span>'
    return span % (cls, said, esc(home()), plugin, esc(icon))


def entries(found) -> str:
    """Srcs as a list of links to their pages here, by name, each led by its folder or file icon."""
    item = '<li class="tkt-newspaper-item"><a href="%s">%s%s</a></li>'

    def icon(s):
        if s.folder:
            return icon_span("folder", "tkt-src-icon tkt-src-dir-icon", "git", title="folder")
        return file_icon(s.path, "tkt-src-icon tkt-src-file-icon")

    return "<ul class='tkt-src-entries'>%s</ul>\n" % "".join(
        item % (esc(s.own(s.id)), icon(s), esc(s.path.rpartition("/")[2])) for s in found
    )


class Files(views.Resource, Src):
    plural = "Files"

    @classmethod
    def index(cls, request):
        """Asked for a sort or a limit, the listing as src chips; else the top of each provider the list page shows,
        where it has one here."""
        if cls.sorts(request) or cls.limit(request) is not None:
            rows = cls.arranged(request, cls.listing(request))
            chip = "<li><span class='tkt-src-chip' data-src='%s'></span></li>"
            drawn = "".join(chip % esc(json.dumps(dict(r, href=home() + r["href"]))) for r in rows)
            return (
                "<ul class='tkt-src-entries tkt-src-chips'>%s</ul>\n" % drawn if drawn else "<p>No files to show.</p>"
            )
        out = []
        for provider, meta in TOPS:
            try:
                tree = {p.rstrip("/"): p.endswith("/") for p in LISTINGS[provider](meta, "")}
                found = [cls.made("%s:%s:%s" % (provider, meta, p), tree) for p in tree]
            except (OSError, ValueError):
                continue
            out.append("<h3>%s</h3>\n%s" % (esc(provider), entries(found)))
        return "".join(out) or "<p>No files to show.</p>"

    @classmethod
    def listing(cls, request):
        """Asked for a sort or a limit, the newest files, each with its mtime: git's by their last commit, fs's those
        changed on disk since; provider picks one, else both. Asked for a random order, one file git tracks. Else none,
        since files are listed a folder at a time."""
        if cls.sorts(request) == ["?"]:
            found = cls.objects.random()
            return [cls.made(found.id).brief(folder=False)] if found else []
        if not cls.sorts(request) and cls.limit(request) is None:
            return []
        n, asked = cls.limit(request) or 50, request.args.get("provider")
        out = []
        for provider, recent in (("git", git_recent), ("fs", fs_recent)):
            if asked and asked != provider:
                continue
            try:
                out += [dict(cls.made(provider + "::" + p).brief(folder=False), mtime=when) for p, when in recent(n)]
            except OSError:
                pass
        return out

    @property
    def title(self) -> str:
        return "src: %s" % (self.path or "/")

    def brief(self, folder: bool = None) -> dict:
        """Its brief, with whether it is a folder, looked up unless the caller already knows."""
        return dict(super().brief(), folder=self.folder if folder is None else folder)

    def detail(self, request):
        """Its page as a resource's: its name as the title, a Metadata card of its fields and where it sits, and a
        Body card; the md_edit field asks for the rendered markdown alone, as the editor reads it."""
        out = git.cgit_for(self)
        crumb = "<span hidden data-tkt-src-urn='%s' data-tkt-subtitle-urn='%s'%s></span>\n" % (
            esc(str(self)),
            esc(str(self)),
            " data-tkt-src-cgit='%s'" % esc(home() + out) if out else "",
        )
        if "md_edit" in request.args:
            return crumb + "<div class='tkt-src-md' data-tkt-src-urn='%s'>\n%s</div>\n" % (
                esc(str(self)),
                tkt("run", "test-markdown-render", "--safe", "-", stdin=self.resolve()),
            )
        size = self.metadata().get("size")
        count = " data-tkt-src-count='%d'" % len(list(self.children())) if folder_of(*self.parts()) else ""
        count += " data-tkt-src-size='%d'" % size if isinstance(size, int) else ""
        title = "<h1 id='rsrc-title' class='tkt-rsrc-title' data-kind='src'%s>%s</h1>\n" % (count, esc(self.name))
        name, kind = (
            ("Directory", "tkt-rsrc-list tkt-src-list")
            if folder_of(*self.parts())
            else (file_icon(self.path) + "Body", "tkt-src-body")
        )
        return (
            crumb
            + title
            + self.metadata_card()
            + card(
                name,
                self.body_html(request),
                kind="tkt-card-rsrc " + kind,
                controls=True,
                attrs={"data-urn": str(self)},
            )
        )

    def body_html(self, request) -> str:
        """A folder's entries, a markdown file rendered unless the raw field asks for its text, or a file's text."""
        if folder_of(*self.parts()):
            return entries(self.children())
        if self.path.lower().endswith((".md", ".md.j2")) and "raw" not in request.args:
            # the renderer's own wrapper takes the class, so the nodes stay its children as the view modes expect
            drawn = tkt("run", "test-markdown-render", "--safe", "-", stdin=self.resolve())
            return drawn.replace('<div class="markdown">', '<div class="markdown tkt-src-rendered">', 1)
        return "<div class='markdown tkt-src-code'><pre class='tkt-src-text'><code>%s</code></pre></div>\n" % esc(
            self.resolve()
        )

    def metadata_card(self) -> str:
        """Its parent and siblings are its Sequence row, which the page draws from its json view, and a folder's count,
        a file's size and its CGit link are on its chip."""
        return card(
            "Metadata",
            "<table class='label-value tkt-src-rows'></table>\n",
            kind="tkt-card-metadata tkt-src-fields",
            controls=True,
            attrs={"data-urn": str(self)},
        )


@app.before_request
def located(request):
    """A path naming no provider goes to the provider that has it, git when it tracks it, else fs."""
    path = request.path.split("/ext/tkt/plugin/src", 1)[-1].strip("/")
    if not path or path.partition("/")[0] in PROVIDERS or ":" in path or request.args.get("id"):
        return None
    for provider in ("git", "fs"):
        found = Files["%s::%s" % (provider, path)]
        if found.exists():
            query = request.query_string
            return Response.redirect(found.own(found.id) + ("?" + query if query else ""))
    return None


Files.mount(app)
if __name__ == "__main__":
    serve(app)
