"""The actions pages: the list of actions and jobs, a ticket's buttons, a run, and one job's log, as a Microdot app run
once for each request."""

import json
import os
import random
import re
import time
from html import escape
from urllib.parse import parse_qsl, urlsplit

from microdot.wsgi import Microdot, Response

import util as lib
from libtkt import ui
from libtkt.urn import Urn, here
from libtkt.jobs import Action
from libtkt import views
from libtkt.views import BaseView, as_json, home, lean, serve, skinned, wanted_json

app = Microdot()
SUBMENU = "<div class='submenu tkt-submenu-group'></div>\n"
# each sink's entry in an action's submenu
SINK_LABELS = {"draft": "Draft", "note": "Note", "in-situ": "In situ"}
SINK_TIPS = {"draft": "Open in Session", "note": "Annotate / Comment"}


def html(s):
    return escape(s, quote=True)


def card(kind, label, body):
    return ui.card(label, str(body), kind=kind, controls=True)


class Reply(Exception):
    """A whole reply, raised from wherever a page gives up."""

    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


class Page(list):
    """Html built a part at a time."""

    def add(self, *s):
        self.extend(s)

    def __str__(self):
        return "".join(self)


def form_field(name, data):
    """One decoded field of a urlencoded string, the first of its name."""
    return next((v for k, v in parse_qsl(data, keep_blank_values=True) if k == name), "")


def wants_json(request):
    """Whether a request asks for json: as views asks, or with a format=json field in a posted form."""
    body = (request.body or b"").decode("utf-8", "replace")
    return wanted_json(request) or request.path.endswith(".json") or form_field("format", body) == "json"


class App:
    def __init__(self, request):
        self.env = os.environ
        self.body = (request.body or b"").decode("utf-8", "replace")
        self.trk = lib.Tracker()
        # the plugin's own address serves both its files and its page's paths
        self.files = self.base = self.env.get("SCRIPT_NAME", "")
        self.wants_json = wants_json(request)

    def ticket(self, data):
        """The ticket a request names: nothing, or a prefix matching exactly one ticket, as its ten-character id."""
        tid = form_field("ticket", data)
        if not tid:
            return ""
        if re.search("[^0-9a-f]", tid):
            raise Reply(400, "bad ticket id: %s" % tid)
        hits = self.trk.ticket_ids(tid)
        if len(hits) != 1:
            raise Reply(400, "%s matches no single ticket" % tid)
        return hits[0]

    def buttons(self, tid, only="", page="", src=None):
        """The button row: one form per action, posting the ticket along; for a ticket, a wiki page or a path of the
        git tree, given as src, the actions whose urn fits it, else the project actions."""
        rows, urns = "", lib.resource_urns(tid, page, src)
        for a in self.trk.actions():
            if not (lib.fits(a, urns) if urns else a.scope == "project" and only == "project"):
                continue
            text = html(a.label)
            grp = ' data-group="%s"' % html(a.group) if a.group else ""
            grp += ' data-tags="%s"' % html(" ".join(a.tags)) if a.tags else ""
            grp += ' data-hint="%s"' % html(a.hint) if a.hint else ""
            grp += " data-shy" if a.shy else ""
            grp += " data-unlisted" if not a.listed else ""
            # the icon comes from the cdn, so offline the button shows its text alone
            img = (
                '<img class="tkt-action-icon" src="%s/%s.svg" alt="" width="16" height="16">'
                % (lib.TABLER_ICONS, a.icon)
                if a.icon
                else ""
            )
            if a.script is not None:
                # the skin's script.js runs it on submit, so the form posts nowhere; a script gets its page as ctx.wiki_page
                extra = '<input type="hidden" name="ctx_wiki_page" value="%s">' % html(page) if page else ""
                if src is not None:
                    extra = '<input type="hidden" name="ctx_src_path" value="%s">' % html(src)
                rows += (
                    '<form class="tkt-action-script"%s data-action-name="%s" data-scope="%s" data-script="%s"><input type="hidden" name="ticket" value="%s">%s<button title="%s">%s%s</button></form>\n'
                    % (
                        grp,
                        html(a.name),
                        html(a.scope_for(tid, page, src) or ""),
                        html(a.script),
                        tid,
                        extra,
                        text,
                        img,
                        text,
                    )
                )
                continue
            extra = '<input type="hidden" name="wiki_page" value="%s">' % html(page) if page else ""
            if src is not None:
                extra = '<input type="hidden" name="src_path" value="%s">' % html(src)
            shy = ' class="shy"' if getattr(a, "shy", False) else ""
            # an action with sinks is one form per sink, which script.js gathers into the action's own submenu
            params = (a.record or {}).get("params") if isinstance((a.record or {}).get("params"), dict) else {}
            bot = str(params.get("bot") or "")
            say = a.said() or ("@" + bot if bot else "")
            for sink in [s for s in a.sinks if s != "draft" or say] or [""]:
                sunk, said = grp, text
                if sink in SINK_TIPS:
                    sunk = re.sub(r' data-hint="[^"]*"', "", sunk) + ' data-hint="%s"' % SINK_TIPS[sink]
                if sink:
                    sunk += ' data-action-name="%s" data-action-label="%s" data-sink="%s"' % (html(a.name), text, sink)
                    sunk += ' data-say="%s"' % html(say) if sink == "draft" else ""
                    extra_sink = '<input type="hidden" name="ctx_sink" value="%s">' % sink
                    said = "%s: %s" % (text, html(SINK_LABELS[sink]))
                else:
                    extra_sink = ""
                rows += (
                    '<form%s%s data-scope="%s" method="post" action="%s/run/%s"><input type="hidden" name="ticket" value="%s">%s%s<button title="%s">%s%s</button></form>\n'
                    % (
                        shy,
                        sunk,
                        html(a.scope_for(tid, page, src) or ""),
                        self.base,
                        a.name,
                        tid,
                        extra,
                        extra_sink,
                        said,
                        img,
                        said,
                    )
                )
        return '<div class="tkt-ui-actions">\n%s</div>\n' % rows if rows else ""

    def route_index(self):
        tid = self.ticket(self.env.get("QUERY_STRING", ""))
        page, inner = Page([SUBMENU]), Page()
        self.trk.warn_config()
        src = '<a href="#config"><code>%s</code></a>' % html(os.path.basename(self.trk.config_file))
        forms = self.forms_base()
        tabs = (
            '<span class="tkt-tabs" role="tablist">'
            '<a href="#actions" class="tkt-tab tkt-tab-active" role="tab" data-tab="actions" data-tab-default aria-selected="true">Actions</a>'
            '<a href="#config" class="tkt-tab" role="tab" data-tab="config" aria-selected="false" tabindex="-1">Config</a></span>'
        )
        switch = (
            '<label class="tkt-switch" data-tab-for="config" hidden><input type="checkbox" id="tkt-plugin-split"><span class="tkt-switch-track" aria-hidden="true"></span>As JSON</label>'
            if forms
            else ""
        )
        inner.add('<div class="tkt-tab-panel" data-tab="actions" role="tabpanel">\n')
        actions = self.trk.actions()
        if not lib.have_jq():
            inner.add("<p><strong>Actions need jq</strong>, which is not on the server&rsquo;s PATH.</p>\n")
        elif not actions:
            inner.add("<p>None yet. Add them to %s.</p>\n" % src)
        else:
            inner.add(self.buttons("", only="project"))
        inner.add('</div>\n<div class="tkt-tab-panel" data-tab="config" role="tabpanel" hidden>\n')
        self.config_panel(inner, forms)
        inner.add("</div>\n")
        page.add(card("tkt-card-actions", "Global Actions" + tabs + switch, inner))
        self.config_assets(page, forms)
        rows = self.buttons(tid, only="ticket") if tid and lib.have_jq() else ""
        if rows:
            page.add(
                card(
                    "tkt-card-actions",
                    'Ticket Actions <span class="tkt-card-meta">for ticket %s</span>' % ticket_chip(tid),
                    rows,
                )
            )
        found, jobs, filters = self.jobs("limit=25"), Page(), ""
        if not found:
            jobs.add('<p class="tkt-jobs-none">No jobs yet.</p>\n')
        else:
            rows = []
            for info in found:
                d = self.trk.job_dir(info["id"])
                _, took, secs = job_times(d)
                chip = self.job_chip(info["id"], info["state"], info["action"], took, secs, target=True)
                rows.append((job_group(d), job_outcome(info["state"]), chip))
            filters = jobs_filters(rows)
            jobs.add('<table class="report tkt-jobs-list"><thead><tr><th>Job</th></tr></thead><tbody>\n')
            for group, outcome, chip in rows:
                jobs.add('<tr data-group="%s" data-outcome="%s"><td>%s</td></tr>\n' % (group, outcome, chip))
            jobs.add("</tbody></table>\n")
        page.add(card("tkt-card-rsrc tkt-card-report", "Recent Jobs" + filters, jobs))
        return str(page)

    def actions_form(self, page, path, who, ro, forms):
        """One config file's list of actions under a line naming where it is: a form when plugman can draw one, else the json."""
        if not os.path.isfile(path):
            return
        try:
            with open(path) as f:
                doc = json.load(f)
            found = doc.get("actions") if isinstance(doc, dict) else None
        except (OSError, ValueError):
            return
        found = found if found not in (None, False) else []
        if ro and found == []:
            return
        page.add(
            '<div class="tkt-jedison-layer">%s <span class="tkt-card-meta"><code>%s</code> (%s)</span></div>\n'
            % (html(who), html(self.shown_path(path)), self.origin(path))
        )
        if forms:
            compact = json.dumps(found, separators=(",", ":"), ensure_ascii=False)
            # inside a json script block only a closing tag could break out, so its slash is escaped
            page.add(
                '<div class="tkt-plugin-detail"><script type="application/json" class="tkt-jedison-data">%s</script>'
                % compact.replace("</", "<\\/"),
                '<div class="tkt-jedison-form" data-schema="%s/tkt.schema.json" data-def="actions" data-readonly="%s"></div>\n'
                % (html(forms), "true" if ro else "false"),
                '<div class="tkt-plugin-jsonpane"><pre class="tkt-jedison-json"></pre></div></div>\n',
            )
        else:
            page.add("<pre>%s</pre>\n" % html(json.dumps(found, indent=2, ensure_ascii=False)))

    def shown_path(self, path):
        """A path as the server sees it: inside the project relative to it, under home with a tilde."""
        home = os.environ.get("HOME", "")
        if path.startswith(self.trk.project + "/"):
            return path[len(self.trk.project) + 1 :]
        if home and path.startswith(home + "/"):
            return "~/" + path[len(home) + 1 :]
        return path

    def origin(self, path):
        return self.trk.origin(path)

    def forms_base(self):
        """Plugman's address when it is on to draw config forms, else nothing."""
        if "plugman" in self.trk.plugin_active():
            return self.base[: -len("/jobs")] + "/plugman"
        return ""

    def config_panel(self, page, forms):
        """Every file that gives actions, the tracker's own first and editable, then each enabled plugin's and each folder of plugins', read only."""
        if not lib.have_jq():
            page.add("<p>Reading the config needs jq.</p>\n")
            return
        if os.path.isfile(self.trk.config_file):
            self.actions_form(page, self.trk.config_file, "This tracker", False, forms)
        else:
            page.add("<p>No config yet; <code>tkt init</code> writes a starting one.</p>\n")
        for name in self.trk.plugin_active():
            home = self.trk.plugin_home(name)
            if home:
                self.actions_form(page, os.path.join(home, "tkt.json"), "Plugin %s" % name, True, forms)
        for home in self.trk.plugin_homes():
            self.actions_form(page, os.path.join(home, "tkt.json"), "Folder of plugins", True, forms)
        if forms:
            page.add('<p class="tkt-card-meta">Edits are not saved yet.</p>\n')

    def config_assets(self, page, forms):
        if forms:
            b = html(forms)
            page.add(
                '<link rel="stylesheet" href="%s/detail.css">\n' % b,
                '<script src="%s/vendor/jedison/jedison.umd.js"></script><script src="%s/detail.js"></script>\n'
                % (b, b),
            )

    def route_buttons(self):
        """Unskinned, since the ticket or wiki page's script places it inside that page; wiki_page= asks for a page's
        actions, and src_path=, empty for the root, for those of a path in the git tree."""
        query = self.env.get("QUERY_STRING", "")
        wiki = form_field("wiki_page", query)
        src = lib.src_path(form_field("src_path", query)) if re.search(r"(?:^|&)src_path=", query) else None
        tid = "" if wiki or src is not None else self.ticket(query)
        return self.buttons(tid, "ticket", wiki, src)

    def route_run(self, name):
        # fossil passes no Origin, so a posted form must come from a page on this server
        referer = urlsplit(self.env.get("HTTP_REFERER", ""))
        if (referer.scheme, referer.netloc) != (
            self.env.get("REQUEST_SCHEME") or "?",
            self.env.get("HTTP_HOST") or "?",
        ):
            raise Reply(
                403, "refused a request from another site (referer: %s)" % (self.env.get("HTTP_REFERER") or "none")
            )
        if not lib.have_jq():
            raise Reply(503, "actions need jq, which is not on the server PATH")
        tid = self.ticket(self.body)
        a = self.trk.action(name)
        if not a:
            raise Reply(404, self.trk.missing_action(name))
        if a.script is not None:
            raise Reply(400, "%s is a script action, which runs in the browser" % name)
        if a.draft:
            raise Reply(400, "%s is a draft action, which runs in the browser" % name)
        # check=1 asks only whether the action could start, so a page can refuse before doing its own work
        if form_field("check", self.body) == "1":
            return as_json({"ok": True})
        wiki = form_field("wiki_page", self.body)
        src = form_field("src_path", self.body) if re.search(r"(?:^|&)src_path=", self.body) else None
        # a plugin's page passes its context as ctx_ fields, such as ctx_board for the board it shows
        keys = sorted({m.group(1) for m in re.finditer(r"(?:^|&)ctx_([a-z][a-z0-9_]*)=", self.body)})
        try:
            job = self.trk.job_start(
                name, tid, ["%s=%s" % (k, form_field("ctx_" + k, self.body)) for k in keys], wiki, src
            )
        except lib.Fail as e:
            raise Reply(400, str(e) or "%s did not start" % name)
        url = "%s/job/%s" % (self.base, job)
        if self.wants_json:
            return as_json(dict(lib.job_model(self.job_path(job)), job=job, url=url, status=url + ".json"))
        return Response.redirect(url, 303)

    def job_path(self, job):
        """A job's folder from its id, refusing ids that could leave the jobs folder."""
        if not job or "/" in job or job.startswith("."):
            raise Reply(400, "bad job id: %s" % job)
        d = self.trk.job_dir(job)
        if not os.path.isdir(d):
            raise Reply(404, "no job %s" % job)
        return d

    def route_job_json(self, job):
        """One job's state for a page polling it; tail=n sets how many log lines come along, 20 by default."""
        tail = form_field("tail", self.env.get("QUERY_STRING", ""))
        d = self.job_path(job)
        info = lib.job_info(d, job, int(tail) if tail.isdigit() else 20)
        info.update(self.chip_fields(job, d, info.get("action") or "", info))
        on = self.job_on(d)
        if on:
            info["on"] = on
        return info

    def route_job_topo(self, job):
        """A job's topo view, as its urn renders it."""
        from libtkt.jobs import Job

        self.job_path(job)
        try:
            return Job("job", job).render_json_topo()
        except RuntimeError as e:
            raise Reply(503, str(e))

    def job_on(self, d):
        """The urn a job ran on: the urn it ran, else its ticket's or wiki page's; empty when it ran on neither."""
        try:
            urn = json.loads(lib.read(d, "job.json") or "{}").get("urn")
        except ValueError:
            urn = None
        ticket, page = lib.read(d, "ticket"), lib.read(d, "wiki_page")
        return urn or (str(Urn("ticket", ticket) if ticket else Urn("wiki", page)) if ticket or page else "")

    def jobs(self, q: str) -> list:
        """Jobs newest first, without their logs, each with the fields its chip shows, as the page's json and its
        Recent Jobs table give them. action=,
        ticket= and parent= narrow them, parent= to the steps of that job; ctx_ fields match their context, running=1
        keeps the running ones, urn= keeps those on that resource or a part of it, sort=? takes them in random order,
        and limit= caps them at 20 by default."""
        want = {k[4:]: v for k, v in parse_qsl(q, keep_blank_values=True) if k.startswith("ctx_")}
        action, ticket, running = form_field("action", q), form_field("ticket", q), form_field("running", q) == "1"
        parent, limit, urn = form_field("parent", q), form_field("limit", q), form_field("urn", q)
        limit = int(limit) if limit.isdigit() else 20
        out, ids = [], self.trk.job_ids()
        if form_field("sort", q) == "?":
            random.shuffle(ids)
        for job in ids:
            d = self.trk.job_dir(job)
            if action and lib.read(d, "action") != action or ticket and (lib.read(d, "ticket") or "") != ticket:
                continue
            if parent and lib.job_model(d).get("parent") != parent:
                continue
            if urn and not same_resource(self.job_on(d), urn):
                continue
            info = lib.job_info(d, job, 0)
            if running and not info["running"] or any(info["context"].get(k) != v for k, v in want.items()):
                continue
            del info["tail"]
            info.update(self.chip_fields(job, d, info.get("action") or "", info))
            out.append(info)
            if len(out) >= limit:
                break
        return out

    def chip_fields(self, job, d, action, info=None) -> dict:
        """What a job chip shows beyond its row: what the job ran, the plugin its action is from, its scope and its
        mtime, and the agent and model it asked, when it asked one."""
        ran = lib.job_model(d)
        return {
            "kind": job_kind(d),
            "plugin": job_plugin(d) or self.owners().get(action) or "",
            "scope": self.job_scope(job),
            "mtime": job_mtime(d, info),
            "agent": ran.get("agent") or "",
            "model": ran.get("model") or "",
        }

    def job_chip(
        self,
        job,
        state,
        action="",
        took="",
        secs=None,
        target=False,
        compact=False,
        lines=None,
        lines_href="",
        lines_title="",
    ):
        """The job as ui's job chip, which ui.js builds from the json: its kind, and with target the urn of the ticket or
        wiki page it ran on; took and secs, given, show its duration, how long it ran once finished; lines, its log's line
        count, a link to lines_href when one is given. The link inside shows where ui.js is missing."""
        href = "%s/job/%s" % (self.base, job)
        d = self.job_path(job)
        data = dict(self.chip_fields(job, d, action), id=job, state=state, href=href, action=action, label=bool(action))
        if target:
            on = self.job_on(d)
            if on:
                data["on"] = on
        if took:
            data.update(took="") if state == "running" else data.update(took=took, secs=secs)
        if compact:
            data["compact"] = True
        if lines is not None:
            data["lines"] = lines
        if lines_href:
            data.update(linesHref=lines_href, linesTitle=lines_title or "Full log")
        return '<span class="tkt-job-chip" data-job="%s"><a href="%s">%s</a></span>' % (
            html(json.dumps(data)),
            html(href),
            html(job),
        )

    def owners(self):
        """Each action's plugin by its name, read once a request; a project action has none."""
        if not hasattr(self, "_owners"):
            self._owners = {a.name: a.plugin for a in self.trk.actions() if getattr(a, "plugin", None)}
        return self._owners

    def job_scope(self, job):
        """What a job ran over: a batch's child action and ticket count, then its context, as one short line."""
        d = self.job_path(job)
        try:
            batch = json.loads(lib.read(d, "job.json") or "{}").get("batch") or {}
        except ValueError:
            batch = {}
        out = ["%s × %d" % (batch["each"], len(batch.get("tickets") or []))] if batch.get("each") else []
        ctx = (lib.read(d, "context") or "").split()
        return " · ".join(out + ctx)

    def agent_chip(self, name):
        """An agent or classifier by its name as ui's agent chip: its backend and model, its config urn, and its row
        on the harness page; the name alone where ui.js is missing."""
        harness = (self.trk.config().get("plugins") or {}).get("harness") or {}
        for kind in ("agents", "classifiers"):
            conf = (harness.get(kind) or {}).get(name)
            if conf is not None:
                break
        else:
            kind, conf = "agents", None
        conf = conf if isinstance(conf, dict) else {"cmd": conf} if conf else {}
        cmd = conf.get("cmd") if isinstance(conf.get("cmd"), str) else ""
        model = conf.get("model") or (re.search(r"--model\s+(\S+)", cmd) or [None, ""])[1]
        data = {"name": name, "backend": conf.get("backend") or "", "model": model or ""}
        data["tags"] = [t for t in conf.get("tags") or [] if isinstance(t, str)]
        if conf:
            data["urn"] = "urn:tkt:config:plugins.harness.%s.%s" % (kind, name)
            data["href"] = "%s/harness/%s#%s" % (self.base.rsplit("/", 1)[0], kind, name)
        return '<span class="tkt-agent-chip" data-agent="%s"><code>%s</code></span>' % (
            html(json.dumps(data)),
            html(name),
        )

    def action_row(self, d):
        """A job's action as one row: its prompt's urn, which ref.js makes its chip, its agent and its scope; empty
        when there is none of these to show."""
        try:
            job = json.loads(lib.read(d, "job.json") or "{}")
        except ValueError:
            job = {}
        a = self.trk.action(lib.read(d, "action") or "")
        # a job from before jobs kept their prompt shows its action's prompt now
        if "prompt" not in job and a:
            job = dict(job, prompt=a.prompt_urn, agent=a.agent)
        parts = []
        if isinstance(job.get("prompt"), str):
            parts.append("prompt <code>%s</code>" % html(job["prompt"]))
        if isinstance(job.get("agent"), str):
            parts.append(self.agent_chip(job["agent"]))
        if a and a.scope:
            parts.append("scope <code>%s</code>" % html(a.scope))
        return [("Action", " · ".join(parts))] if parts else []

    def route_job(self, job):
        """One job: its tail in ui's log console, streaming while it runs and showing its outcome once it ends; the full log holds still."""
        keep = 200
        d = self.job_path(job)
        state = lib.job_state(d)
        full = form_field("full", self.env.get("QUERY_STRING", ""))
        tid = lib.read(d, "ticket") or ""
        _, took, secs = job_times(d)
        page, info = Page(), Page()
        row = '<tr><td class="tktDspLabel">%s:</td><td class="tktDspValue">%s</td></tr>\n'
        info.add(
            '<table class="label-value">\n',
            row % ("Job", self.job_chip(job, state, lib.read(d, "action") or "", took, secs)),
        )
        if tid:
            info.add(row % ("Ticket", ticket_chip(tid, full=True)))
        if lib.read(d, "src_path"):
            info.add(row % ("Path", "<code>%s</code>" % html(lib.read(d, "src_path"))))
        info.add(*(row % r for r in self.action_row(d)))
        info.add(row % ("Command", "<code>%s</code>" % html(lib.read(d, "cmd") or "")))
        ctx = lib.read(d, "context") or ""
        if ctx:
            info.add(row % ("Context", "<code>%s</code>" % html(ctx.replace("\n", " "))))
        if lib.job_posted(d):
            info.add(row % ("Comment", html(lib.job_posted(d))))
        info.add("</table>\n")
        name = lib.read(d, "action") or ""
        if self.trk.action(name):
            # a job runs again as a new job, from the same ticket, page and context; the log card's restart tool posts this form, which shows only on the full log
            fields = [("ticket", tid), ("wiki_page", lib.read(d, "wiki_page") or "")]
            fields += [("src_path", lib.read(d, "src_path") or "")] if self.trk.action(name).scope == "src" else []
            fields += [("ctx_" + k, v) for k, _, v in (kv.partition("=") for kv in ctx.splitlines() if kv)]
            inputs = "".join('<input type="hidden" name="%s" value="%s">' % (html(k), html(v)) for k, v in fields if v)
            info.add(
                '<form class="tkt-job-restart" method="post" action="%s/run/%s"%s>%s<button title="Run again">Restart</button></form>\n'
                % (html(self.base), html(name), "" if full else " hidden", inputs)
            )
        # folded at first, so the log below has the page
        page.add(card("tkt-card-metadata tkt-collapsed", "Metadata", info))
        if os.path.exists(os.path.join(d, "children.json")):
            page.add(self.parts_card(lib.batch_info(d)))
        log = lib.read(d, "log") or ""
        # an unfinished last line counts too, as when a test runner prints dots
        lines = log.count("\n") + (1 if log and not log.endswith("\n") else 0)
        if not full and lines > keep:
            meta = 'last %d of %d lines &middot; <a href="%s/job/%s?full=1">full log</a>' % (
                keep,
                lines,
                self.base,
                job,
            )
            shown = lib.tail_lines(log, keep)
        elif full:
            meta = '%d lines &middot; <a href="%s/job/%s">tail</a>' % (lines, self.base, job)
            shown = log
        else:
            meta = "%d line%s" % (lines, "" if lines == 1 else "s")
            shown = log
        kind, pre = "tkt-card-log", "<pre>%s</pre>"
        action, page_of = lib.read(d, "action") or "", "%s/job/%s" % (self.base, job)
        if not full:
            # the tail as ui's log console will show it, its state and status already final, so the console's arrival moves nothing
            if state == "running":
                kind = kind + " tkt-card-frame tkt-log-running"
                meta = '<span class="tkt-card-meta tkt-log-live">%s</span>' % self.job_chip(
                    job, state, action, compact=True
                )
            else:
                v = lib.verdict(d) or {}
                ok = state == "exit 0" and v.get("word") != "failed"
                kind = kind + " tkt-card-frame " + ("tkt-log-ok" if ok else "tkt-log-failed")
                chip = self.job_chip(
                    job,
                    state,
                    action,
                    took,
                    secs,
                    compact=True,
                    lines=lines,
                    lines_href=page_of + "?full=1" if lines > keep else "",
                )
                meta = '<span class="tkt-card-meta">%s</span>' % chip
            pre, label = '<pre class="tkt-log-pre">%s</pre>', "Log " + meta
        else:
            chip = self.job_chip(
                job, state, action, took, secs, compact=True, lines=lines, lines_href=page_of, lines_title="Tail"
            )
            label = 'Log <span class="tkt-card-meta">%s</span>' % chip
        page.add(card(kind, label, pre % html(shown)))
        if not full:
            page.add(
                '<span hidden class="tkt-job-follow" data-job="%s" data-status="%s/job/%s.json"></span>\n'
                % (html(job), html(self.base), html(job))
            )
        return str(page)

    def parts_card(self, info):
        """A job's parts, a batch's tickets or a run's steps, each with its state and verdict, under the progress count."""
        rows = Page(['<table class="tkt-parts">\n'])
        for c in info["children"]:
            v = c.get("verdict") or {}
            part = ticket_chip(c["ticket"]) if c.get("ticket") else html(str(c.get("part") or ""))
            cells = (
                part,
                state_badge(c.get("state") or ""),
                html(v.get("word") or ""),
                html(v.get("why") or c.get("error") or ""),
            )
            rows.add("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>\n" % cells)
        rows.add("</table>\n")
        return card(
            "tkt-card-parts", 'Parts <span class="tkt-card-meta">%s</span>' % html(info["progress"]["message"]), rows
        )


def job_plugin(d):
    """The plugin whose action a job ran, as its job.json gives it, or an rpc job's plugin; empty when neither does."""
    try:
        job = json.loads(lib.read(d, "job.json") or "{}")
    except ValueError:
        job = {}
    if isinstance(job.get("plugin"), str):
        return job["plugin"]
    m = re.match(r"rpc (\w[\w-]*)\.", lib.read(d, "cmd") or "")
    return m.group(1) if m else ""


def same_resource(a, b):
    """Whether two urns name the same resource, their sections and params aside; a ticket's short id names it too."""
    a, b = (re.split(r"[#;?]", u, 1)[0] for u in (a or "", b or ""))
    if not a or not b:
        return False
    ka, _, ia = a.rpartition(":")
    kb, _, ib = b.rpartition(":")
    return (
        a == b
        or ka == kb == "urn:tkt:ticket"
        and len(min(ia, ib, key=len)) >= 4
        and (ia.startswith(ib) or ib.startswith(ia))
    )


def job_mtime(d, info=None):
    """When a job finished, else when it started, as the tracker writes times; None when it has neither."""
    info = info or lib.job_info(d, os.path.basename(d), 0)
    at = info.get("finished") or info.get("started")
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(at)) if at else None


def job_group(d):
    """How a job came to run, for the jobs list's filter: urn for a urn action, ask for an agent's prompt, else its kind."""
    try:
        job = json.loads(lib.read(d, "job.json") or "{}")
    except ValueError:
        job = {}
    if job.get("urn"):
        return "urn"
    kind = job_kind(d)
    return "ask" if kind == "prompt" else kind


def job_outcome(state):
    """A job's state as the jobs list filters it: passed, failed, running or died."""
    state = state or ""
    if state == "exit 0":
        return "passed"
    if state.startswith("exit"):
        return "failed"
    return "running" if state == "running" else "died"


def jobs_filters(rows):
    """The jobs list's filters as card tabs for its label, one row by how a job came to run and one by its outcome,
    each with its count; script.js toggles them and hides the rows they leave out."""
    out = []
    for axis, values in (
        ("group", ("urn", "ask", "command", "uvx", "rpc", "batch")),
        ("outcome", ("failed", "running", "passed", "died")),
    ):
        at = 0 if axis == "group" else 1
        counts = [(v, sum(r[at] == v for r in rows)) for v in values]
        tabs = "".join(
            '<a href="#" class="tkt-tab tkt-jobs-filter" role="button" data-axis="%s" data-v="%s" aria-pressed="false">%s <span>%d</span></a>'
            % (axis, v, v, n)
            for v, n in counts
            if n
        )
        if tabs:
            out.append(
                '<span class="tkt-tabs tkt-jobs-filters" role="group" aria-label="Filter by %s">%s</span>'
                % (axis, tabs)
            )
    return "".join(out)


def job_kind(d):
    """What a job ran: batch, rpc, uvx, prompt or command, from its job.json."""
    try:
        job = json.loads(lib.read(d, "job.json") or "{}")
    except ValueError:
        job = {}
    if job.get("batch"):
        return "batch"
    if (lib.read(d, "cmd") or "").startswith("rpc "):
        return "rpc"
    if job.get("uvx"):
        return "uvx"
    if job.get("prompt") or job.get("agent") or job.get("origin"):
        return "prompt"
    return "command"


def ticket_chip(tid, full=False):
    """The ticket as ui's ticket chip, which ui.js builds from the json; full adds its title, status, type, severity and
    tags. The link inside shows where ui.js is missing."""
    data = {"id": tid}
    if full and re.fullmatch(r"[0-9a-f]{4,40}", tid):
        q = "select tkt_uuid as id, title, status, type, severity, tags from ticket where tkt_uuid like '%s%%'" % tid
        try:
            rows = json.loads(lib.tkt("sql", "--json", q, check=False).stdout or "[]")
        except ValueError:
            rows = []
        if len(rows) == 1:
            data = {k: v for k, v in rows[0].items() if v}
    return '<span class="tkt-ticket-chip" data-ticket="%s"><a href="/tktview/%s">%s</a></span>' % (
        html(json.dumps(data)),
        html(tid),
        html(tid),
    )


def state_badge(state):
    """A job's state as a badge: exit 0 passes, any other exit fails, died is muted."""
    cls = "ok" if state == "exit 0" else "bad" if state.startswith("exit") else "run" if state == "running" else "dead"
    return '<span class="tkt-jobstate tkt-jobstate-%s">%s</span>' % (cls, html(state))


def span(s):
    """Seconds as 4s, 2m 5s, or 1h 3m."""
    if s < 60:
        return "%ds" % s
    if s < 3600:
        return "%dm %ds" % (s // 60, s % 60)
    return "%dh %dm" % (s // 3600, s % 3600 // 60)


def job_times(d):
    """When a job started, how long it ran or has run so far, and that in seconds; jobs from before the started file
    have none of them."""
    started = lib.read(d, "started")
    if not started or not started.strip().isdigit():
        return "", "", None
    t0 = int(started)
    try:
        t1 = int(os.path.getmtime(os.path.join(d, "exit")))
    except OSError:
        t1 = int(time.time())
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)), span(t1 - t0), t1 - t0


class Jobs(BaseView):
    """The actions and the recent jobs; its json is the jobs the query asks for."""

    at, title, styles = "urn:tkt:job", "Actions", ("actions.css",)

    def page_json(self, request):
        return {"jobs": App(request).jobs(request.query_string or "")}

    def page_html(self, request):
        return App(request).route_index()


class Actions(views.Resource, Action):
    """The actions as urns: the list and each one's json; the page of either is the Actions tab of the jobs page."""

    plural = "Actions"
    # the fields of a row the list can be narrowed by
    filters = ("scope", "plugin", "group", "origin")

    @classmethod
    def index(cls, request):
        return Response.redirect(home() + "/ext/tkt/plugin/jobs#actions")

    def detail(self, request):
        return self.index(request)

    @classmethod
    def listing(cls, request):
        return cls.rows(**{k: request.args[k] for k in cls.filters if request.args.get(k) is not None})


class JobView(BaseView):
    """One job and its log; its json is the job's state, as a polling page gets it."""

    styles = ("actions.css",)

    def __init__(self, job):
        self.job, self.at = job, str(here())

    def page_json(self, request):
        return App(request).route_job_json(self.job)

    def page_html(self, request):
        app = App(request)
        self.title = "Job: %s" % (lib.read(app.job_path(self.job), "action") or "")
        return app.route_job(self.job)


Jobs.route(app)
actions = Microdot()
Actions.mount(actions)
app.mount(actions, url_prefix="/actions")


@app.get("/actions")
def route_actions(request):
    """The list's address without its closing slash, sent on to the list with its query."""
    query = request.query_string or ""
    return Response.redirect("%s/actions/%s" % (os.environ.get("SCRIPT_NAME", ""), "?" + query if query else ""))


app.get("/buttons")(
    lambda request: Response(App(request).route_buttons(), 200, {"Content-Type": "text/html; charset=utf-8"})
)
app.post("/run/<name>")(lambda request, name: App(request).route_run(name))


# what a trace alone needs of the site's skin: its look, and the scripts that draw a trace card
TRACE_CSS = ["/builtin/skins/blitz/css.txt?mimetype=text/css", "/style.css", "ui/ui.css", "ui/ref.css", "graph/graph.css", "planner/topo/ui.css"]
TRACE_JS = ["ui/urn.js", "ui/ui.js", "ui/ui-menu.js", "ui/ui-markdown.js", "ui/ui-frames.js", "ui/ui-chips.js", "ui/ref.js",
            "git/xref.js", "git/ui.js", "graph/graph.js", "planner/topo/ui.js"]


@app.get("/job/<path:job>")
def route_job(request, job):
    head, _, last = job.rpartition("/")
    if head and (last == "topo.json" or last == "topo" and request.args.get("format") == "json"):
        return as_json(App(request).route_job_topo(head))
    # a view of the job by its name in the path, as a ticket's, is its page asked for that view
    if head and last == "trace":
        App(request).job_path(head)
        here = "%s/job/%s" % (os.environ.get("SCRIPT_NAME", ""), head)
        mark = '<div class="tkt-trace-embed" data-src="%s/topo.json"></div>\n' % html(here)
        return lean("Trace: job %s" % head, mark, TRACE_CSS, TRACE_JS)
    if head and last in ("topo", "graph"):
        return Response.redirect("%s/job/%s?view=%s" % (os.environ.get("SCRIPT_NAME", ""), head, last))
    if job.endswith(".json"):
        return as_json(App(request).route_job_json(job.removesuffix(".json")))
    return JobView(job).respond(request)


@app.errorhandler(Reply)
def replied(request, e):
    if wants_json(request):
        return as_json({"error": str(e)}, e.status)
    return skinned(str(e.status), "<p>%s</p>\n" % html(str(e)), e.status)


@app.errorhandler(404)
def missing(request):
    return skinned("404", "<p>no page %s</p>\n" % html(request.path), 404)


@app.errorhandler(405)
def unposted(request):
    return replied(request, Reply(405, "actions run only from a POST"))


serve(app)
