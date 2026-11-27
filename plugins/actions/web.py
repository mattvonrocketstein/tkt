"""The actions pages: the list of actions and jobs, a ticket's buttons, a run, and one job's log. tkt runs this once
for each request, as a web program; it uses the standard library alone, so any python3 serves it."""

import json
import os
import re
import sys
import time
from urllib.parse import parse_qsl, urlsplit

import util as lib

CARD_SVG = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
CARD_CLIP = '<path d="M9 5h-2a2 2 0 0 0 -2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-12a2 2 0 0 0 -2 -2h-2"/><path d="M9 3m0 2a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v0a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/>'


def html(s):
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")
    )


class Reply(Exception):
    """A whole reply, raised from wherever a page gives up."""

    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


class Page:
    def __init__(self):
        self.parts = []

    def add(self, *s):
        self.parts.extend(s)

    def skinned(self, status, title):
        """A skinned page: fossil wraps html in the skin only when it opens with a fossil-doc div, whose data-title titles it."""
        self.head = "Status: %s\r\nContent-Type: text/html; charset=utf-8\r\n\r\n" % status
        self.add(
            "<div class='fossil-doc' data-title='%s'>\n<div class='submenu tkt-submenu-group'></div>\n" % html(title)
        )
        self.tail = "</div>\n"

    def card_open(self, cls, label):
        """A card as the ticket view draws one: a label row with the fold and copy controls, then a body."""
        self.add(
            '<div class="tkt-card %s"><div class="tkt-card-label">%s<span class="tkt-card-ctl">' % (cls, label),
            '<a href="#" class="tkt-fold" aria-label="Collapse">%s class="tkt-fold-up"><path d="M6 15l6 -6l6 6"/></svg>%s class="tkt-fold-down"><path d="M6 9l6 6l6 -6"/></svg></a>'
            % (CARD_SVG, CARD_SVG),
            '<a href="#" class="tkt-copy" aria-label="Copy contents">%s class="tkt-clip">%s</svg>%s class="tkt-clipped">%s<path d="M9 14l2 2l4 -4"/></svg></a>'
            % (CARD_SVG, CARD_CLIP, CARD_SVG, CARD_CLIP),
            '</span></div>\n<div class="tkt-card-body">',
        )

    def card_close(self):
        self.add("</div></div>\n")

    @classmethod
    def json(cls, status, data):
        """A json reply for a page's script, which fossil passes through as it is."""
        page = cls()
        page.head = (
            "Status: %s\r\nContent-Type: application/json; charset=utf-8\r\nCache-Control: no-store\r\n\r\n" % status
        )
        page.add(json.dumps(data, ensure_ascii=False))
        page.tail = ""
        return page


def form_field(name, data):
    """One decoded field of a urlencoded string, the first of its name."""
    return next((v for k, v in parse_qsl(data, keep_blank_values=True) if k == name), "")


class App:
    def __init__(self, env, body):
        self.env = env
        self.body = body
        self.trk = lib.Tracker()
        # the plugin's own address serves both its files and its page's paths
        self.files = self.base = env.get("SCRIPT_NAME", "")
        # a script asks for json with a format=json field, since fossil passes no Accept header; its errors come back as json too
        query = env.get("QUERY_STRING", "")
        self.wants_json = (
            "application/json" in env.get("HTTP_ACCEPT", "")
            or form_field("format", query) == "json"
            or form_field("format", body) == "json"
        )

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

    def stylesheet(self, page):
        page.add('<link rel="stylesheet" href="%s/actions.css">\n' % self.files)

    def buttons(self, tid, only="", page=""):
        """The button row: one form per action, posting the ticket along; on a ticket's page only ticket actions, and
        on a wiki page only the wiki actions, with the template ones when the page is a template."""
        rows = ""
        for a in self.trk.actions():
            if page:
                if not lib.page_fits(a.scope, page):
                    continue
            elif a.scope == "ticket" and not tid:
                continue
            elif only and a.scope != only:
                continue
            elif not only and a.scope not in ("ticket", "project"):
                continue
            text = html(a.label)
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
                rows += (
                    '<form class="tkt-action-script" data-action-name="%s" data-script="%s"><input type="hidden" name="ticket" value="%s">%s<button title="%s">%s%s</button></form>\n'
                    % (html(a.name), html(a.script), tid, extra, text, img, text)
                )
                continue
            extra = '<input type="hidden" name="wiki_page" value="%s">' % html(page) if page else ""
            rows += (
                '<form%s method="post" action="%s/run/%s"><input type="hidden" name="ticket" value="%s">%s<button title="%s">%s%s</button></form>\n'
                % (' class="shy"' if getattr(a, "shy", False) else "", self.base, a.name, tid, extra, text, img, text)
            )
        return '<div class="tkt-ui-actions">\n%s</div>\n' % rows if rows else ""

    def route(self):
        path = self.env.get("PATH_INFO", "")
        if path in ("", "/"):
            return self.route_index()
        if path == "/buttons":
            return self.route_buttons()
        if path.startswith("/run/"):
            return self.route_run(path[len("/run/") :])
        if path == "/jobs.json":
            self.wants_json = True
            return self.route_jobs_json()
        if path.startswith("/job/") and path.endswith(".json"):
            self.wants_json = True
            return self.route_job_json(path[len("/job/") : -len(".json")])
        if path.startswith("/job/"):
            return self.route_job(path[len("/job/") :])
        raise Reply(404, "no page %s" % path)

    def route_index(self):
        tid = self.ticket(self.env.get("QUERY_STRING", ""))
        page = Page()
        page.skinned(200, "Actions")
        self.stylesheet(page)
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
        page.card_open("tkt-card-actions", "Global Actions" + tabs + switch)
        page.add('<div class="tkt-tab-panel" data-tab="actions" role="tabpanel">\n')
        actions = self.trk.actions()
        if not lib.have_jq():
            page.add("<p><strong>Actions need jq</strong>, which is not on the server&rsquo;s PATH.</p>\n")
        elif not actions:
            page.add("<p>None yet. Add them to %s.</p>\n" % src)
        else:
            page.add(self.buttons("", only="project"))
            # ticket actions need a ticket, so without one they are only named, as run from a ticket's page
            named = [a.label for a in actions if a.scope == "ticket"]
            if not tid and named:
                page.add('<p class="tkt-actions-note">From a ticket&rsquo;s page: %s.</p>\n' % html(", ".join(named)))
        page.add('</div>\n<div class="tkt-tab-panel" data-tab="config" role="tabpanel" hidden>\n')
        self.config_panel(page, forms)
        page.add("</div>\n")
        page.card_close()
        self.config_assets(page, forms)
        rows = self.buttons(tid, only="ticket") if tid and lib.have_jq() else ""
        if rows:
            page.card_open(
                "tkt-card-actions", 'Ticket Actions <span class="tkt-card-meta">for ticket %s</span>' % ticket_chip(tid)
            )
            page.add(rows)
            page.card_close()
        page.card_open("tkt-card-report", "Recent Jobs")
        ids = self.trk.job_ids()
        if not ids:
            page.add('<p class="tkt-jobs-none">No jobs yet.</p>\n')
        else:
            page.add(
                '<table class="report"><thead><tr><th>Job</th><th>Action</th><th>Started</th><th>Duration</th></tr></thead><tbody>\n'
            )
            for job in ids[:25]:
                d = self.trk.job_dir(job)
                _, took, t0 = job_times(d)
                page.add(
                    "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>\n"
                    % (self.job_chip(job, lib.job_state(d)), html(lib.read(d, "action") or ""), ago_cell(t0), took)
                )
            page.add("</tbody></table>\n")
        page.card_close()
        return page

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
        if path.startswith("/zip/"):
            return "builtin"
        if path.startswith(self.trk.tkt_dir + "/"):
            return "project config"
        return "search path"

    def forms_base(self):
        """Plugman's address when it is on to draw config forms, else nothing."""
        if "plugman" in self.trk.plugin_active():
            return self.base[: -len("/actions")] + "/plugman"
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
        """Unskinned, since the ticket or wiki page's script places it inside that page; wiki_page= asks for a page's actions."""
        query = self.env.get("QUERY_STRING", "")
        wiki = form_field("wiki_page", query)
        tid = "" if wiki else self.ticket(query)
        page = Page()
        page.head = "Content-Type: text/html; charset=utf-8\r\n\r\n"
        page.tail = ""
        page.add(self.buttons(tid, "ticket", wiki))
        return page

    def route_run(self, name):
        if self.env.get("REQUEST_METHOD") != "POST":
            raise Reply(405, "actions run only from a POST")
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
            raise Reply(404, "no action named %s" % name)
        if a.script is not None:
            raise Reply(400, "%s is a script action, which runs in the browser" % name)
        if a.scope == "ticket" and not tid:
            raise Reply(400, "%s is a ticket action; run it from a ticket" % name)
        wiki = form_field("wiki_page", self.body)
        if a.scope in lib.WIKI_SCOPES and not lib.page_fits(a.scope, wiki):
            raise Reply(
                400,
                "%s is a %s action; run it from a %s page"
                % (name, a.scope, "template" if a.scope == "template" else "wiki"),
            )
        # a plugin's page passes its context as ctx_ fields, such as ctx_board for the board it shows
        keys = sorted({m.group(1) for m in re.finditer(r"(?:^|&)ctx_([a-z][a-z0-9_]*)=", self.body)})
        try:
            job = self.trk.job_start(name, tid, ["%s=%s" % (k, form_field("ctx_" + k, self.body)) for k in keys], wiki)
        except lib.Fail as e:
            raise Reply(400, str(e) or "%s did not start" % name)
        if self.wants_json:
            return Page.json(
                200, {"job": job, "url": "%s/job/%s" % (self.base, job), "status": "%s/job/%s.json" % (self.base, job)}
            )
        page = Page()
        page.head = "Status: 303 See Other\r\nLocation: %s/job/%s\r\n\r\n" % (self.base, job)
        page.tail = ""
        return page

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
        return Page.json(200, lib.job_info(self.job_path(job), job, int(tail) if tail.isdigit() else 20))

    def route_jobs_json(self):
        """Jobs newest first, without their logs: action= and ticket= narrow them, ctx_ fields match their context,
        running=1 keeps the running ones, and limit= caps them at 20 by default."""
        q = self.env.get("QUERY_STRING", "")
        want = {k[4:]: v for k, v in parse_qsl(q, keep_blank_values=True) if k.startswith("ctx_")}
        action, ticket, running = form_field("action", q), form_field("ticket", q), form_field("running", q) == "1"
        limit = form_field("limit", q)
        limit = int(limit) if limit.isdigit() else 20
        out = []
        for job in self.trk.job_ids():
            d = self.trk.job_dir(job)
            if action and lib.read(d, "action") != action or ticket and (lib.read(d, "ticket") or "") != ticket:
                continue
            info = lib.job_info(d, job, 0)
            if running and not info["running"] or any(info["context"].get(k) != v for k, v in want.items()):
                continue
            del info["tail"]
            out.append(info)
            if len(out) >= limit:
                break
        return Page.json(200, {"jobs": out})

    def job_chip(self, job, state, action=""):
        """The job as ui's job chip, which ui.js builds from the json; the link inside shows where ui.js is missing."""
        href = "%s/job/%s" % (self.base, job)
        data = {
            "id": job,
            "state": state,
            "href": href,
            "action": action,
            "label": bool(action),
            "scope": self.job_scope(job),
        }
        return '<span class="tkt-job-chip" data-job="%s"><a href="%s">%s</a></span>' % (
            html(json.dumps(data)),
            html(href),
            html(job),
        )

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

    def route_job(self, job):
        """One job: its tail in ui's log console, streaming while it runs and showing its outcome once it ends; the full log holds still."""
        keep = 200
        d = self.job_path(job)
        state = lib.job_state(d)
        full = form_field("full", self.env.get("QUERY_STRING", ""))
        tid = lib.read(d, "ticket") or ""
        when, took, _ = job_times(d)
        page = Page()
        page.skinned(200, "Job: %s" % (lib.read(d, "action") or ""))
        self.stylesheet(page)
        page.add(
            '<div class="tkt-job-submenu" hidden data-href="%s%s"></div>\n'
            '<script src="%s/job.js" defer></script>\n' % (self.base, "?ticket=" + tid if tid else "", self.files)
        )
        page.card_open("tkt-card-fields", "Job")
        row = '<tr><td class="tktDspLabel">%s:</td><td class="tktDspValue">%s</td></tr>\n'
        page.add(
            '<table class="label-value">\n',
            row % ("Job", self.job_chip(job, state, lib.read(d, "action") or "")),
            row % ("Command", "<code>%s</code>" % html(lib.read(d, "cmd") or "")),
        )
        if tid:
            page.add(row % ("Ticket", ticket_chip(tid)))
        ctx = lib.read(d, "context") or ""
        if ctx:
            page.add(row % ("Context", "<code>%s</code>" % html(ctx.replace("\n", " "))))
        if lib.job_posted(d):
            page.add(row % ("Comment", html(lib.job_posted(d))))
        if when:
            page.add(row % ("Started", when), row % ("Duration", took + (" so far" if state == "running" else "")))
        page.add("</table>\n")
        name = lib.read(d, "action") or ""
        if self.trk.action(name):
            # a job runs again as a new job, from the same ticket, page and context; the log card's restart tool posts this form, which shows only on the full log
            fields = [("ticket", tid), ("wiki_page", lib.read(d, "wiki_page") or "")]
            fields += [("ctx_" + k, v) for k, _, v in (kv.partition("=") for kv in ctx.splitlines() if kv)]
            page.add(
                '<form class="tkt-job-restart" method="post" action="%s/run/%s"%s>%s<button title="Run %s again as a new job">Restart</button></form>\n'
                % (
                    html(self.base),
                    html(name),
                    "" if full else " hidden",
                    "".join('<input type="hidden" name="%s" value="%s">' % (html(k), html(v)) for k, v in fields if v),
                    html(name),
                )
            )
        page.card_close()
        if os.path.exists(os.path.join(d, "children.json")):
            self.parts_card(page, lib.batch_info(d))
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
        if not full:
            # the tail as ui's log console will show it, its state and status already final, so the console's arrival moves nothing
            link = '<a href="%s/job/%s">job %s</a>' % (html(self.base), html(job), html(job))
            if state == "running":
                kind, meta = kind + " tkt-card-frame tkt-log-running", '<span class="tkt-card-meta tkt-log-live">streaming&hellip; &middot; %s</span>' % link
            else:
                v = lib.verdict(d) or {}
                ok = state == "exit 0" and v.get("word") != "failed"
                word = "exit 0" if ok else "failed (%s)" % html(state)
                said = "%s &middot; %d line%s%s &middot; " % (word, lines, "" if lines == 1 else "s", " &middot; " + took if took else "")
                kind = kind + " tkt-card-frame " + ("tkt-log-ok" if ok else "tkt-log-failed")
                more = ' &middot; <a href="%s/job/%s?full=1">full log</a>' % (html(self.base), html(job)) if lines > keep else ""
                meta = '<span class="tkt-card-meta">%s%s%s</span>' % (said, link, more)
            pre = '<pre class="tkt-log-pre">%s</pre>'
            page.card_open(kind, "Log " + meta)
        else:
            page.card_open(kind, 'Log <span class="tkt-card-meta">%s</span>' % meta)
        page.add(pre % html(shown))
        page.card_close()
        if not full:
            page.add(
                '<span hidden class="tkt-job-follow" data-job="%s" data-status="%s/job/%s.json"></span>\n'
                % (html(job), html(self.base), html(job))
            )
        return page

    def parts_card(self, page, info):
        """A job's parts, a batch's tickets or a run's steps, each with its state and verdict, under the progress count."""
        page.card_open(
            "tkt-card-parts", 'Parts <span class="tkt-card-meta">%s</span>' % html(info["progress"]["message"])
        )
        page.add('<table class="tkt-parts">\n')
        for c in info["children"]:
            v = c.get("verdict") or {}
            part = ticket_chip(c["ticket"]) if c.get("ticket") else html(str(c.get("part") or ""))
            page.add(
                "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>\n"
                % (
                    part,
                    state_badge(c.get("state") or ""),
                    html(v.get("word") or ""),
                    html(v.get("why") or c.get("error") or ""),
                )
            )
        page.add("</table>\n")
        page.card_close()


def ticket_chip(tid):
    """The ticket as ui's ticket chip, which ui.js builds from the json; the link inside shows where ui.js is missing."""
    return '<span class="tkt-ticket-chip" data-ticket="%s"><a href="/tktview/%s">%s</a></span>' % (
        html(json.dumps({"id": tid})),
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
    """When a job started, and how long it ran or has run so far; jobs from before the started file have neither."""
    started = lib.read(d, "started")
    if not started or not started.strip().isdigit():
        return "", "", None
    t0 = int(started)
    try:
        t1 = int(os.path.getmtime(os.path.join(d, "exit")))
    except OSError:
        t1 = int(time.time())
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)), span(t1 - t0), t0


def ago_cell(t0):
    """A start time the skin's script shows as '3 hours ago', the utc time first and hidden so the cell sorts by it."""
    if t0 is None:
        return ""
    utc = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t0))
    return '<span hidden>%s</span><span class="tkt-ago" data-utc="%s" aria-label="%s UTC">%s</span>' % (
        utc,
        utc,
        utc,
        utc,
    )


def main():
    env = os.environ
    n = int(env.get("CONTENT_LENGTH") or 0)
    # exactly the length given, since fossil never closes stdin
    body = sys.stdin.buffer.read(n).decode("utf-8", "replace") if n > 0 else ""
    app = None
    try:
        app = App(env, body)
        page = app.route()
    except Reply as r:
        if app is not None and app.wants_json:
            page = Page.json(r.status, {"error": str(r)})
        else:
            page = Page()
            page.skinned(r.status, str(r.status))
            page.add("<p>%s</p>\n" % html(str(r)))
    out = sys.stdout.buffer
    out.write((page.head + "".join(page.parts) + page.tail).encode("utf-8"))
    out.flush()


main()
