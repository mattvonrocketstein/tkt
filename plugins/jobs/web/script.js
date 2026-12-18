// action buttons on any page: a script runs here given tkt, rpc, ticket and ctx, toasting a returned string; a posted action toasts its job
(function () {
  'use strict';
  var me = document.currentScript;
  var nonce = me && (me.nonce || me.getAttribute('nonce'));
  var runs = {}, seq = 0;

  function say(msg, variant, key) {
    var ui = window.tktUi;
    if (ui && ui.toast) ui.toast(msg, { variant: variant, key: key }, variant === 'danger' ? 8000 : undefined);
    else if (variant === 'danger') alert(msg);
  }

  // the jobs list's filters: within a set, pressed buttons are alternatives; across sets, all must hold
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('.tkt-jobs-filter');
    if (!btn) return;
    e.preventDefault();
    var on = btn.getAttribute('aria-pressed') !== 'true';
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.classList.toggle('tkt-tab-active', on);
    var card = btn.closest('.tkt-card') || document, want = {};
    card.querySelectorAll('.tkt-jobs-filter[aria-pressed=true]').forEach(function (b) { (want[b.dataset.axis] = want[b.dataset.axis] || []).push(b.dataset.v); });
    card.querySelectorAll('table.tkt-jobs-list > tbody > tr').forEach(function (tr) {
      tr.hidden = Object.keys(want).some(function (axis) { return want[axis].indexOf(tr.dataset[axis]) < 0; });
    });
  });

  // a job page's log streams over the hub, running or finished, with no reload; the log card's restart tool posts the page's hidden restart form and runs the new job in place
  document.addEventListener('DOMContentLoaded', function () {
    var ui = window.tktUi, mark = document.querySelector('.tkt-job-follow');
    if (!mark || !ui || !ui.streamJob) return;
    // the whole log, so the side's trace finds every place a step is named
    var again = document.querySelector('form.tkt-job-restart'), opts = { whole: true };
    // the console's side is the job's trace, framed whole, in place of its channel list
    opts.side = ui.job.traceSide(mark.dataset.job);
    if (again) {
      opts.restart_title = again.querySelector('button').title;
      opts.callback_restart = function () {
        var body = new URLSearchParams(new FormData(again));
        body.set('format', 'json');
        return fetch(again.action, { method: 'POST', credentials: 'same-origin', headers: { Accept: 'application/json' }, body: body })
          .then(function (r) { return r.json().catch(function () { return {}; }).then(function (res) { if (!r.ok || !res.job) throw new Error(res.error || r.statusText); return res; }); })
          .then(function (res) { history.replaceState(null, '', res.url); return res; });
      };
    }
    ui.streamJob(mark.dataset.job, opts).catch(function () {});
  });

  // the csp allows no eval, so the body goes into a script tag carrying this page's nonce
  window.tktActionScript = function (id, fn) { var run = runs[id]; delete runs[id]; if (run) run(fn); };

  function run(form, from) {
    var rpc = window.tktRpc, ui = window.tktUi;
    if (!rpc) { say('script actions need the jsonrpc plugin', 'danger'); return; }
    var ticket = (form.elements.ticket && form.elements.ticket.value) || '';
    var ctx = {};
    Array.prototype.forEach.call(form.elements, function (el) {
      if (el.name && el.name.indexOf('ctx_') === 0) ctx[el.name.slice(4)] = el.value;
    });
    var button = form.querySelector('button'), label = button ? button.title : 'script';
    var id = ++seq;
    runs[id] = function (fn) {
      var toast = ui && ui.console && ui.console.toast ? ui.console.toast(null, { label: label, key: 'tkt-script-' + id, task: true }, 0) : null;
      var log = scriptLog(toast, label);
      busy(button, true);
      busy(from, true);
      thinking(1);
      log.info('starting ' + label, { ticket: ticket || null, ctx: ctx });
      Promise.resolve().then(function () { return fn(rpc.tkt, rpc, ticket, ctx, log); }).then(function (out) {
        if (typeof out === 'string' && out) log.info(out);
        if (toast) toast.end(true); else if (typeof out === 'string' && out) say(out, 'success');
      }, function (e) {
        var why = label + ' failed: ' + (e && (e.data || e.message) || e);
        log.error(why);
        if (toast) toast.end(false, true); else say(why, 'danger');
      }).then(function () {
        busy(button, false);
        busy(from, false);
        thinking(-1);
      });
    };
    var tag = document.createElement('script');
    if (nonce) tag.nonce = nonce;
    tag.textContent = 'window.tktActionScript(' + id + ', async function (tkt, rpc, ticket, ctx, log) {\n' + form.getAttribute('data-script') + '\n});';
    document.head.appendChild(tag);
    tag.remove();
    if (runs[id]) { delete runs[id]; say(label + ': the script did not compile', 'danger'); }
  }

  // a script action's log: each level a line as ui.log writes it for tkt.jobs.ui, said in its console toast; follow streams a job's log there and resolves when the job ends
  function scriptLog(toast, label) {
    var out = {};
    ['debug', 'info', 'warn', 'error'].forEach(function (level) {
      out[level] = function (msg, data) {
        var line = logged(level, msg, data);
        if (toast) toast.say(line);
        return line;
      };
    });
    out.follow = function (path) { return toast ? toast.follow(path) : Promise.resolve(null); };
    out.handoff = function (started, title) { handoff(started, title || label); };
    return out;
  }

  var HANDOFF = 'tkt-actions-follow';
  // a job the next page this tab opens follows in a console toast of its own, for a script that leaves while it runs; started is its id or the run's reply, with its agent and model
  function handoff(started, label) {
    var s = typeof started === 'object' && started ? started : { job: started };
    try { sessionStorage.setItem(HANDOFF, JSON.stringify({ job: s.job, agent: s.agent, model: s.model, label: label })); } catch (e) { /* storage refused */ }
  }
  window.tkt = window.tkt || {};
  window.tkt.jobs = Object.assign(window.tkt.jobs || {}, { handoff: handoff });
  document.addEventListener('DOMContentLoaded', function () {
    var kept = null, ui = window.tktUi;
    try { kept = JSON.parse(sessionStorage.getItem(HANDOFF) || 'null'); sessionStorage.removeItem(HANDOFF); } catch (e) { return; }
    if (!kept || !kept.job || !(ui && ui.console && ui.console.toast)) return;
    var toast = ui.console.toast(null, { label: kept.label, key: 'tkt-follow-' + kept.job, job: kept.job, agent: kept.agent, model: kept.model, task: true }, 0);
    toast.say(logged('info', 'following job ' + kept.job, { job: kept.job }));
    thinking(1);
    toast.follow('jobs/' + kept.job + '/log').then(function (info) {
      var ok = !info || info.exit === 0;
      toast.say(logged(ok ? 'info' : 'error', 'job ' + kept.job + (ok ? ' finished' : ' failed'), info ? { exit: info.exit } : undefined));
      toast.end(ok, !ok);
    }, function () { toast.end(false, true); }).then(function () { thinking(-1); });
  });

  // the button or menu entry a run started from is busy until the run ends, as ui.busy marks it
  function busy(el, on) {
    if (window.tktUi && window.tktUi.busy) window.tktUi.busy(el, on);
  }

  // the page's thinking mark is on while any job started from it runs
  var working = 0;
  function thinking(by) {
    var ui = window.tktUi;
    working = Math.max(0, working + by);
    if (ui && ui.thinking) ui.thinking(working > 0, 'jobs');
  }

  // this page's content as the server gives it now, and its resource's json when given, to tell whether a job changed what the page shows
  function snapshot(json) {
    var get = function (url, accept) { return fetch(url, { credentials: 'same-origin', cache: 'no-store', headers: { Accept: accept } }).then(function (r) { return r.ok ? r.text() : null; }); };
    var page = get(location.href, 'text/html').then(function (text) {
      var content = text && new DOMParser().parseFromString(text, 'text/html').querySelector('div.content');
      return content ? content.textContent : null;
    });
    return Promise.all([page, json ? get(json, 'application/json') : '']).then(function (got) {
      return got[0] === null || got[1] === null ? null : got[0] + '\n' + got[1];
    }, function () { return null; });
  }

  // a toast line as ui.log writes one for tkt.jobs.ui, or the bare message on a page without ui
  function logged(level, msg, data) {
    var u = window.tkt && window.tkt.ui;
    return u && u.log ? u.log('jobs.ui')[level](msg, data) : msg;
  }

  // a job's first toast line: which action, and what it runs on
  function starting(label, name, ticket, page) {
    var on = ticket ? 'ticket ' + ticket : page ? 'wiki ' + page : 'the tracker';
    return logged('info', 'starting ' + label + (name && name !== label ? ' (' + name + ')' : '') + ' on ' + on,
      { action: name || label, ticket: ticket || null, wiki_page: page || null });
  }

  // a job's console toast from ui, streaming its log; null without ui's console
  function jobToast(label, key) {
    var ui = window.tktUi;
    return ui && ui.console && ui.console.toast ? ui.console.toast(null, { label: label, key: key, task: true }, 8000) : null;
  }

  // how a job ended, as the last line of its console toast, else a toast with the job's link
  function report(d, t) {
    // a console's last log lines land a moment after the job ends, so its ending is said once they are in, as its last line
    if (t) { setTimeout(function () { t.say(d.text.replace(/:\s*$/, '')); t.end(d.ok, !d.ok); if (!d.ok) offerRetry(t, d.retry); }, 1300); return; }
    var msg;
    if (window.tktUi.job && window.tktUi.job.outcome && d.label != null) msg = window.tktUi.job.outcome(d);
    else {
      var link = document.createElement('a');
      msg = document.createElement('span');
      link.href = d.url;
      link.textContent = 'job ' + d.job;
      msg.append(d.text, link);
    }
    var shown = window.tktUi.toast(msg, { variant: d.ok ? 'success' : 'danger', key: d.key }, d.ok ? 8000 : 0);
    if (!d.ok && d.retry) msg.append(' ', retryButton(function () { if (shown && shown.dismiss) shown.dismiss(); else msg.remove(); d.retry(); }));
  }

  // a failed job's toast offers to run the same action again, which closes it and starts a fresh toast
  function retryButton(go) {
    var ui = window.tktUi, b = ui.iconButton ? ui.iconButton('refresh', 'Run it again') : Object.assign(document.createElement('button'), { type: 'button', textContent: 'Retry' });
    b.classList.add('tkt-toast-retry');
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); go(); });
    return b;
  }
  function offerRetry(t, again) {
    if (!t || !again || !t.el) return;
    var tools = t.el.querySelector('.tkt-card-tools');
    var b = retryButton(function () { t.dismiss(); again(); });
    if (tools) tools.prepend(b); else t.el.append(b);
  }

  // a job that changed the page has it drawn again, what it wrote flashed; a page that cannot be redrawn offers a reload, which never happens by itself: it would close the console of every job still running here
  function offerReload(d, t) {
    var ui = window.tktUi, b = ui.iconButton ? ui.iconButton('refresh', 'Reload to show the changes') : Object.assign(document.createElement('button'), { type: 'button', textContent: 'Reload' });
    b.classList.add('tkt-toast-reload');
    b.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (working > 0 && !confirm('Jobs started here are still running, and a reload closes their console. Reload anyway?')) return;
      location.reload();
    });
    (ui.pageWritten ? ui.pageWritten(d.anchor, true) : Promise.resolve(false)).then(function (ok) {
      var tools = t && t.el && t.el.querySelector('.tkt-card-tools'), msg = document.createElement('span');
      if (ok) return;
      if (t && t.el) {
        t.say(logged('info', 'the page changed; reload to show it'));
        return tools ? tools.prepend(b) : t.el.append(b);
      }
      msg.append(d.label + ' changed this page ', b);
      ui.toast(msg, { variant: 'info', key: d.key + '-reload' }, 0);
    });
  }

  function sameTicket(a, b) {
    return !!a && !!b && (a.indexOf(b) === 0 || b.indexOf(a) === 0);
  }

  // a posted action shows at the click: a toast, and focus on its ticket; the job's link joins the toast when the server replies
  function start(form, from) {
    var ui = window.tktUi, events = window.tkt && window.tkt.events;
    thinking(1);
    busy(from, true);
    var button = form.querySelector('button'), label = button ? button.title || button.textContent : 'Action';
    var run = {
      label: label,
      name: decodeURIComponent((form.action.match(/\/run\/([^/?#]+)/) || [])[1] || ''),
      ticket: (form.elements.ticket && form.elements.ticket.value) || '',
      key: 'page-' + (++seq),
      ended: false,
      retry: function () { if (form.isConnected) start(form, from); }
    };
    var page = form.elements.wiki_page && form.elements.wiki_page.value, detail = run.ticket || page;
    run.json = run.ticket ? form.action.replace(/\/jobs\/run\/.*$/, '/ticket/' + encodeURIComponent(run.ticket)) : '';
    run.before = detail ? snapshot(run.json) : null;
    var said = document.createElement('span'), opening = starting(label, run.name, run.ticket, page);
    said.textContent = opening;
    run.toast = jobToast(label, run.key);
    if (run.toast) run.toast.say(opening); else ui.toast(said, { variant: 'info', key: run.key }, 8000);
    // what the control that ran it says it is doing
    if (run.toast && from && from.dataset && from.dataset.tktSay) run.toast.say(logged('info', from.dataset.tktSay, { action: run.name }));
    var Urn = window.tkt && window.tkt.urn && window.tkt.urn.Urn;
    var urn = Urn && detail ? String(new Urn(run.ticket ? 'ticket' : 'wiki', detail)) : null;
    if (events && detail) events.emit('note', '', { job: run.key, tkt_id: run.ticket || null, urn: urn, quiet: true });
    // the job's own end, heard over irc, brings the next poll forward
    run.off = events ? events.on(function (e) {
      var c = e.context || {};
      return e.remote && (e.kind === 'finish' || e.kind === 'fail') && c.function === 'supervise' && c.action === run.name
        && (!run.ticket || sameTicket(String(c.tkt_id || ''), run.ticket));
    }, function () { run.ended = true; if (run.hurry) run.hurry(); }) : function () {};
    run.done = function () {
      thinking(-1);
      busy(from, false);
      run.off();
      if (events && detail) events.emit('finish', '', { job: run.key, quiet: true });
    };
    var body = new URLSearchParams(new FormData(form));
    // fossil passes no Accept header to an extension, so the reply format rides in the form
    body.set('format', 'json');
    if (button) button.disabled = true;
    fetch(form.action, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body.toString()
    })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (res) {
          if (!r.ok || !res.job) throw new Error(res.error || r.statusText || 'no job in the reply');
          return res;
        });
      })
      .then(function (res) {
        var link = document.createElement('a');
        link.href = res.url;
        link.textContent = 'job ' + res.job;
        said.textContent = label + ' started: ';
        said.append(link);
        if (run.toast) { run.toast.say(logged('info', 'running as job ' + res.job, { job: res.job })); run.toast.follow('jobs/' + res.job + '/log'); }
        if (res.status) follow(run, res); else { run.done(); if (run.toast) run.toast.end(null); }
      })
      .catch(function (e) {
        run.done();
        if (run.toast) { run.toast.say(logged('error', 'did not start: ' + e.message)); run.toast.end(false, true); offerRetry(run.toast, run.retry); } else say(label + ' did not start: ' + e.message, 'danger', run.key);
      })
      .then(function () { if (button) button.disabled = false; });
  }

  // polls a started job until it ends, at once when its end was heard; its console says how it ended, and offers a reload when the job changed the page
  function follow(run, res) {
    var wait = 300, timer = null;
    function ended(info) {
      run.done();
      var v = info.verdict, said = v && v.word === 'failed';
      var ok = info.exit === 0 && !said;
      var d = { ok: ok, url: res.url, job: res.job, key: run.key, text: run.label + (ok ? ' finished' + (v ? ' (' + v.word + ')' : '') + ': '
        : ' failed (' + (said ? v.why || 'the job said so' : info.state) + '): '),
        label: run.label, state: info.state, action: info.action, why: ok ? v && v.word : said ? v.why || 'the job said so' : info.state };
      if (!ok && run.retry) d.retry = run.retry;
      var at = info.result && info.result.anchor;
      if (ok && typeof at === 'string') d.anchor = at;
      if (!run.before) { report(d, run.toast); return; }
      Promise.all([run.before, snapshot(run.json)]).then(function (got) {
        report(d, run.toast);
        if (got[0] !== null && got[1] !== null && got[0] !== got[1]) offerReload(d, run.toast);
      });
    }
    function poll() {
      timer = null;
      fetch(res.status + '?tail=0', { credentials: 'same-origin', quiet: true, headers: { Accept: 'application/json' } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (info) {
          if (!info) { run.done(); return; }
          if (info.running) { wait = Math.min(wait * 1.6, 15000); timer = setTimeout(poll, wait); return; }
          ended(info);
        }, function () { run.done(); });
    }
    // the end is announced just before the job's exit is written, so the polls after it come quickly
    run.hurry = function () {
      wait = 200;
      if (timer) { clearTimeout(timer); poll(); }
    };
    if (run.ended) { wait = 200; poll(); } else timer = setTimeout(poll, wait);
  }

  // a dropdown of action forms, each row the action's icon and label; picking one submits its hidden form
  window.tktActionsMenu = function (forms, opts) {
    opts = opts || {};
    var wrap = document.createElement('div'), btn = document.createElement('button'), list = document.createElement('div');
    wrap.className = 'tkt-amenu' + (opts.className ? ' ' + opts.className : '');
    btn.type = 'button';
    btn.className = 'tkt-amenu-btn';
    btn.textContent = opts.label || 'Actions';
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    if (opts.title) btn.title = opts.title;
    list.className = 'tkt-amenu-list' + (opts.align === 'left' ? ' tkt-amenu-left' : '');
    list.setAttribute('role', 'menu');
    list.hidden = true;
    var items = Array.prototype.map.call(forms, function (f) {
      var src = f.querySelector('button'), item = document.createElement('button');
      item.type = 'button';
      item.setAttribute('role', 'menuitem');
      item.className = 'tkt-amenu-item';
      var img = src.querySelector('img');
      if (img) item.appendChild(img.cloneNode());
      else item.appendChild(Object.assign(document.createElement('span'), { className: 'tkt-amenu-noicon' }));
      item.appendChild(document.createTextNode(src.title || src.textContent));
      item.addEventListener('click', function () { close(); f._tktFrom = btn; f.requestSubmit(); });
      list.appendChild(item);
      return item;
    });
    function open() { list.hidden = false; btn.setAttribute('aria-expanded', 'true'); if (items[0]) items[0].focus(); document.addEventListener('mousedown', outside, true); }
    function close(refocus) { list.hidden = true; btn.setAttribute('aria-expanded', 'false'); document.removeEventListener('mousedown', outside, true); if (refocus) btn.focus(); }
    function outside(e) { if (!wrap.contains(e.target)) close(); }
    btn.addEventListener('click', function () { if (list.hidden) open(); else close(); });
    btn.addEventListener('keydown', function (e) { if (e.key === 'ArrowDown' && list.hidden) { e.preventDefault(); open(); } });
    list.addEventListener('keydown', function (e) {
      var i = items.indexOf(document.activeElement);
      if (e.key === 'Escape') { e.preventDefault(); close(true); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
      else if (e.key === 'Tab') close();
    });
    wrap.append(btn, list);
    return wrap;
  };

  // what a set of action forms is, apart from the page each form carries along
  function signature(held) {
    var bare = held.cloneNode(true);
    Array.prototype.forEach.call(bare.querySelectorAll('input[type=hidden]'), function (i) { i.remove(); });
    return bare.innerHTML;
  }

  // a view's action forms, drawn at once from what the last page of its kind got and again only when the server's differ
  window.tktActionsLoad = function (kind, url, fill, draw) {
    var key = 'tkt-actions:' + kind, shown = null;
    function show(text, kept) {
      var held = document.createElement('div');
      held.hidden = true;
      held.innerHTML = text;
      var sig = signature(held);
      if (sig === shown) return;
      shown = sig;
      if (kept) fill(held);
      draw(held.querySelectorAll('.tkt-ui-actions form'), held);
    }
    try { var kept = localStorage.getItem(key); if (kept) show(kept, true); } catch (e) {}
    var asked = fetch(url, { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw new Error(r.status + ' ' + r.statusText); return r.text(); })
      .then(function (text) {
        try { localStorage.setItem(key, text); } catch (e) {}
        show(text, false);
      });
    var ui = window.tktUi;
    asked.catch(function (e) { if (ui && ui.toast) ui.toast('Could not load ' + kind + ' actions: ' + e.message, 'warning'); });
  };

  function job(form) { return (form.getAttribute('action') || '').split('/run/').pop() || form.getAttribute('data-action-name') || ''; }

  // a job with a resource indicator: its submenu entries wear a copy of the indicator, now and on every later drawing
  var faces = {}, jobForms = {};
  function faced(name) {
    var face = faces[name];
    if (!face) return;
    document.querySelectorAll('.tkt-job-' + name + ', .tkt-submenu-sinks[data-job="' + name + '"] > .tkt-submenu-group-btn').forEach(function (b) {
      var copy = face.querySelector('svg').cloneNode(true), old = b.querySelector(':scope > img, :scope > .tkt-job-face');
      var mark = document.createElement('span');
      mark.className = 'tkt-job-face ' + [].filter.call(face.classList, function (c) { return c.indexOf('tkt-tone-') === 0; }).join(' ');
      mark.append(copy);
      if (old) old.replaceWith(mark); else b.prepend(mark);
    });
  }
  window.tktJobFace = function (name, indicator) { faces[name] = indicator; faced(name); };
  // a job run as its submenu entry runs it, from el, which shows it busy; its note sink when it has sinks; false when the page has no such job
  window.tktJobRun = function (name, el) {
    var f = jobForms[name] && (jobForms[name].note || jobForms[name][''] || jobForms[name]['in-situ']);
    if (!f) return false;
    f._tktFrom = el;
    f.requestSubmit();
    return true;
  };

  // a card a job made: its icon is that job's, and a click on it runs the job again; held until the submenu has the job
  var made = [];
  // a job's icon and how to run it again: its job button, else the page's own urn action of that name, run into a note
  function jobSource(name) {
    var btn = document.querySelector('.tkt-submenu-job.tkt-job-' + name), img = btn && btn.querySelector('img');
    if (img) return { icon: img.src, run: function () { btn.click(); } };
    var act = [].find.call(document.querySelectorAll('.tkt-urn-action-' + name), function (a) { var u = a.closest('[data-urn]'); return u && !/[#;]/.test(u.dataset.urn); });
    var face = act && act.querySelector('.tkt-urn-actions-sub-label > .tkt-ui-icon'), url = face && /url\("?([^")]+)"?\)/.exec(face.style.getPropertyValue('--tkt-icon'));
    if (!url) return null;
    return { icon: url[1], run: function () { var b = act.querySelector('button[aria-label="Note"]'); if (b) b.click(); } };
  }
  function linkIcons() {
    made.forEach(function (m) {
      var src = jobSource(m.job), img = src && { src: src.icon };
      var label = m.card.querySelector(':scope > .tkt-card-label > .tkt-bar-handle'), old = label && label.querySelector(':scope > .tkt-card-icon, :scope > .tkt-card-iconmenu .tkt-card-iconmenu-btn > .tkt-card-icon');
      var list = old && old.closest('.tkt-card-iconmenu') && old.closest('.tkt-card-iconmenu').querySelector('.tkt-card-iconmenu-list');
      if (!img || !label || (list ? list.querySelector('.tkt-card-rerun') : old && old.dataset.job === m.job)) return;
      // with a card menu, the job's icon is the menu's face and running the job again is one of its items
      if (list) {
        var face = document.createElement('span'), again = document.createElement('button'), mark = document.createElement('span');
        face.className = 'tkt-ui-icon tkt-card-icon tkt-card-icon-job';
        face.dataset.job = m.job;
        face.style.setProperty('--tkt-icon', 'url("' + img.src + '")');
        face.title = m.what + '\nMade by the ' + m.job + ' job';
        old.replaceWith(face);
        mark.className = 'tkt-ui-icon';
        mark.setAttribute('aria-hidden', 'true');
        mark.style.setProperty('--tkt-icon', 'url("' + img.src + '")');
        again.type = 'button';
        again.className = 'tkt-ui-iconbtn tkt-card-rerun';
        again.setAttribute('role', 'menuitem');
        again.setAttribute('data-tkt-menu-name', 'Run ' + m.job + ' again');
        again.append(mark);
        again.addEventListener('click', function () { var s = jobSource(m.job); if (s) s.run(); });
        list.append(again);
        return;
      }
      var icon = document.createElement('span');
      icon.className = 'tkt-ui-icon tkt-card-icon tkt-card-icon-job';
      icon.dataset.job = m.job;
      icon.style.setProperty('--tkt-icon', 'url("' + img.src + '")');
      icon.setAttribute('role', 'button');
      icon.tabIndex = 0;
      icon.title = m.what + '\nMade by the ' + m.job + ' job; click to run it again';
      icon.setAttribute('aria-label', 'Run ' + m.job + ' again');
      icon.addEventListener('click', function () { var s = jobSource(m.job); if (s) s.run(); });
      icon.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); icon.click(); } });
      if (old) old.replaceWith(icon); else label.prepend(icon);
    });
  }
  document.addEventListener('tkt-card-menu', function () { linkIcons(); });
  window.tktJobCard = function (card, name, what) {
    made.push({ card: card, job: name, what: what || '' });
    linkIcons();
    if (!jobSource(name)) waitActions();
  };
  // urn actions are drawn after load, so a card whose job is one waits for its menu to appear
  var waiting = null;
  function waitActions() {
    if (waiting) return;
    waiting = new MutationObserver(function () {
      if (!made.every(function (m) { return jobSource(m.job); })) return;
      waiting.disconnect();
      linkIcons();
    });
    waiting.observe(document.body, { childList: true, subtree: true });
  }

  // a group's dropdown, as Tools: a button whose menu holds the group's actions, shut by a pick, a click outside or Escape
  function groupMenu(ui, name) {
    var box = document.createElement('span'), btn = document.createElement('button'), menu = document.createElement('span');
    box.className = 'tkt-submenu-group tkt-submenu-group-' + name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    btn.type = 'button';
    btn.className = 'label tkt-submenu-group-btn';
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    btn.textContent = name;
    btn.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6l6 -6"/></svg>');
    menu.className = 'tkt-submenu-group-menu';
    menu.setAttribute('role', 'menu');
    function fit() { if (ui.groupFit) ui.groupFit(box); }
    function shut() { if (!box.classList.contains('tkt-submenu-group-open')) return; box.classList.remove('tkt-submenu-group-open'); btn.setAttribute('aria-expanded', 'false'); fit(); }
    btn.addEventListener('click', function () { btn.setAttribute('aria-expanded', String(box.classList.toggle('tkt-submenu-group-open'))); fit(); });
    menu.addEventListener('click', function (e) { var hit = e.target.closest('button, a'); if (hit && !hit.classList.contains('tkt-submenu-group-btn')) shut(); });
    document.addEventListener('mousedown', function (e) { if (!box.contains(e.target)) shut(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') shut(); });
    box.append(btn, menu);
    return box;
  }

  // a draft is no job: the resource's channel opened in the page, and the action's line said there, a bot's bare mention or a prompt to tkt
  function draft(f) {
    var session = window.tkt && window.tkt.session, page = f.querySelector('input[name=wiki_page]'), tid = f.querySelector('input[name=ticket]');
    var of = page && page.value ? { kind: 'wiki', id: page.value } : { kind: 'ticket', id: tid ? tid.value : '' };
    if (session && session.chat && of.id) return session.chat(of, f.dataset.say);
    if (window.tktUi && window.tktUi.toast) window.tktUi.toast('a draft needs the session plugin and a ticket or wiki page', 'danger');
  }

  // action forms as the left side of the page's submenu, each its icon and label, their groups' dropdowns far right, except groups named in left, which lead the left side wearing their first action's icon; false without the ui plugin's submenu; a place function takes the entries instead, for a page that keeps its own left side
  window.tktActionsSubmenu = function (forms, what, place, left) {
    var ui = window.tktUi;
    if (!ui || !ui.submenu) return false;
    var loose = [], groups = {}, sinks = {}, byLabel = function (a, b) { return a.label.localeCompare(b.label); };
    function filed(g, entry) { if (!g) loose.push(entry); else (groups[g] = groups[g] || []).push(entry); }
    Array.prototype.forEach.call(forms, function (f) {
      var src = f.querySelector('button'), img = src.querySelector('img'), text = document.createElement('span');
      text.textContent = src.title || src.textContent;
      // one form per sink of an action: each its own item in the action's flyout, the first making the flyout
      var name = f.dataset.sink && f.dataset.actionName, flyout = name && sinks[name];
      (jobForms[job(f)] = jobForms[job(f)] || {})[f.dataset.sink || ''] = f;
      if (f.hasAttribute('data-unlisted')) return;
      if (name && !flyout) {
        flyout = sinks[name] = groupMenu(ui, f.dataset.actionLabel);
        flyout.classList.add('tkt-submenu-sinks');
        flyout.dataset.job = name;
        if (img) flyout.querySelector('.tkt-submenu-group-btn').prepend(img.cloneNode());
        filed(f.getAttribute('data-group'), { label: f.dataset.actionLabel, el: flyout });
      }
      if (name) text.textContent = text.textContent.slice(f.dataset.actionLabel.length + 2);
      var el = ui.submenu.item({
        className: 'tkt-submenu-action tkt-submenu-job tkt-job-' + job(f),
        title: f.dataset.hint || 'Job: ' + text.textContent + ' for ' + what,
        html: (img ? img.outerHTML : '') + text.innerHTML,
        onClick: function (e) { if (f.dataset.sink === 'draft') return draft(f); f._tktFrom = e && e.currentTarget; f.requestSubmit(); }
      });
      if (f.dataset.tags) el.dataset.tags = f.dataset.tags;
      if (f.hasAttribute('data-shy')) { el.classList.add('shy'); if (flyout) flyout.classList.add('shy'); }
      if (name) return flyout.querySelector('.tkt-submenu-group-menu').append(el);
      filed(f.getAttribute('data-group'), { label: text.textContent, el: el });
    });
    // loose actions by label, then each group's dropdown by name, its actions by label
    var lhs = loose.sort(byLabel).map(function (e) { return e.el; }), boxes = [], ahead = [];
    // a group whose dropdown is the submenu's handle already, as a ticket's rsrc, fills that one anew
    if (ui.pluginSubmenu) ui.pluginSubmenu();
    var held = {};
    ui.submenu.bar().handle.querySelectorAll(':scope > .tkt-submenu-group[data-group]').forEach(function (b) {
      held[b.getAttribute('data-group')] = b;
      var menu = b.querySelector('.tkt-submenu-group-menu');
      menu.replaceChildren.apply(menu, [].slice.call(menu.querySelectorAll(':scope > :is(.tkt-permalink, .tkt-outline-lamp)')));
    });
    Object.keys(groups).sort().forEach(function (g) {
      var box = held[g] || groupMenu(ui, g), menu = box.querySelector('.tkt-submenu-group-menu');
      groups[g].sort(byLabel).forEach(function (e) { menu.append(e.el); });
      // a dropdown of shy entries alone is shy too
      if (!held[g] && groups[g].every(function (e) { return e.el.classList.contains('shy'); })) box.classList.add('shy');
      if (held[g]) return;
      if (left && left.indexOf(g) >= 0) {
        var img = menu.querySelector('img');
        if (img) box.querySelector('.tkt-submenu-group-btn').prepend(img.cloneNode());
        ahead.push(box);
      } else boxes.push(box);
    });
    lhs = ahead.concat(lhs);
    // the loose actions go left and the groups' dropdowns far right
    if (place) place(lhs.concat(boxes)); else ui.submenu({ lhs: lhs, frhs: boxes });
    Object.keys(faces).forEach(faced);
    linkIcons();
    return true;
  };

  document.addEventListener('submit', function (ev) {
    var form = ev.target;
    if (!form.classList || ev.defaultPrevented) return;
    var from = form._tktFrom || ev.submitter;
    delete form._tktFrom;
    if (form.classList.contains('tkt-action-script')) {
      ev.preventDefault();
      run(form, from);
      return;
    }
    // without the ui plugin the job page is the only report
    var ui = window.tktUi;
    if (!ui || !ui.toast || !form.closest('.tkt-ui-actions, .submenu')) return;
    if ((form.method || '').toLowerCase() !== 'post' || !/\/ext\/tkt\/plugin\/jobs\/run\//.test(form.action)) return;
    ev.preventDefault();
    start(form, from);
  });

  // a job a page's script starts: toasts its start and end, streams its log into opts.into, resolves with its status
  window.tktActions = window.tktActions || {};
  window.tktActions.start = function (name, opts) {
    opts = opts || {};
    var ui = window.tktUi, base = '/ext/tkt/plugin/jobs', label = opts.label || name, toast = opts.toast !== false;
    var body = new URLSearchParams({ format: 'json' });
    if (opts.ticket) body.set('ticket', opts.ticket);
    Object.keys(opts.ctx || {}).forEach(function (k) { body.set('ctx_' + k, String(opts.ctx[k])); });
    var said = document.createElement('span'), opening = starting(label, name, opts.ticket, '');
    said.textContent = opening;
    var key = 'page-' + (++seq);
    var again = function () { window.tktActions.start(name, opts).catch(function () {}); };
    var t = toast ? jobToast(label, key) : null;
    if (t) t.say(opening); else if (toast && ui && ui.toast) ui.toast(said, { variant: 'info', key: key }, 8000);
    thinking(1);
    return fetch(base + '/run/' + encodeURIComponent(name), {
      method: 'POST',
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body.toString()
    })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (res) {
          if (!r.ok || !res.job) throw new Error(res.error || r.statusText || 'no job in the reply');
          return res;
        });
      })
      .then(function (res) {
        var link = document.createElement('a');
        link.href = res.url;
        link.textContent = 'job ' + res.job;
        said.textContent = label + ' started: ';
        said.append(link);
        if (opts.onStart) opts.onStart(res);
        // a card as into gets ui's log console, which follows the job itself; anything else gets its log as text
        var console_ = opts.into && opts.into.classList && opts.into.classList.contains('tkt-card') && ui && ui.console && ui.console.log_stream;
        var follow = console_ ? ui.console.log_stream('jobs/' + res.job + '/log', { into: opts.into, label: label }).then(function (con) { return con.done; }) : null;
        // with no place of its own for the log, the toast streams it
        if (t) t.say(logged('info', 'running as job ' + res.job, { job: res.job }));
        if (t && !opts.into) t.follow('jobs/' + res.job + '/log');
        if (!console_ && opts.into && ui && ui.stream_file) ui.stream_file('jobs/' + res.job + '/log', { into: opts.into, label: label, timeout: 0 }).catch(function () {});
        if (opts.into && opts.focus !== false) {
          opts.into.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
          if (opts.into.tabIndex < 0) opts.into.tabIndex = -1;
          opts.into.focus({ preventScroll: true });
        }
        return (follow || ui.poll(res.status + '?tail=0', null, { interval: 700 }).done).then(function (info) {
          info = info || {};
          var v = info.verdict, ok = info.exit === 0 && !(v && v.word === 'failed');
          if (!console_ && opts.into && opts.into._tktEnd) setTimeout(opts.into._tktEnd, 400);
          if (toast) report({ ok: ok, url: res.url, job: res.job, key: key, retry: again, text: label + (ok ? ' finished: ' : ' failed (' + info.state + '): '),
            label: label, state: info.state, action: info.action, why: ok ? '' : info.state }, t);
          info.url = res.url;
          return info;
        });
      })
      .catch(function (e) {
        if (t) { t.say(logged('error', 'did not start: ' + e.message)); t.end(false, true); offerRetry(t, again); } else if (toast) say(label + ' did not start: ' + e.message, 'danger', key);
        throw e;
      })
      .finally(function () { thinking(-1); });
  };
})();

// on a resource's page, its latest job left of the topology chip: a pulsing job icon while one runs, else how the last one ended
(function () {
  var base = '/ext/tkt/plugin/jobs', urn = '', li = null, timer = null;
  var STATES = { ok: 'passed', bad: 'failed', run: 'running', dead: 'died' };
  function cls(state) { return state === 'exit 0' ? 'ok' : /^exit/.test(state) ? 'bad' : state === 'running' ? 'run' : 'dead'; }

  function place() {
    if (li.isConnected) return true;
    var topo = document.querySelector('.mainmenu li.tkt-topologyli'), ul = document.querySelector('.mainmenu ul.mainmenu-lhs');
    if (topo) topo.before(li); else if (ul) ul.prepend(li); else return false;
    return true;
  }

  function draw(job) {
    var ui = window.tktUi;
    if (!job) { if (li) li.remove(); return; }
    var c = cls(String(job.state || '')), a;
    if (!li) {
      li = document.createElement('li');
      li.className = 'tkt-trayjob';
      a = document.createElement('a');
      var face = ui && ui.icon ? ui.icon('hexagon-letter-j', { size: 20, fit: 18, color: 'currentColor', glow: 'bright hover', shade: 'pencil' }) : 'J';
      if (face.stop) { face.stop(); a.addEventListener('mouseenter', function () { if (face.play) face.play(); }); }
      a.append(face);
      li.append(a);
    }
    a = li.firstChild;
    a.href = base + '/job/' + encodeURIComponent(job.id);
    a.title = 'Job ' + job.id + (job.action ? ' (' + job.action + ')' : '') + ': ' + STATES[c] + (c === 'run' ? '' : ', ' + job.state);
    a.setAttribute('aria-label', a.title);
    li.setAttribute('data-job-state', c);
    li.classList.toggle('tkt-pulse', c === 'run');
    if (!place()) window.addEventListener('load', place, { once: true });
  }

  function look() {
    clearTimeout(timer);
    fetch(base + '?format=json&limit=1&urn=' + encodeURIComponent(urn), { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        var job = d && d.jobs && d.jobs[0];
        draw(job);
        if (job && job.running) timer = setTimeout(look, 3000);
      })
      .catch(function () {});
  }

  // a job started or ended on this resource, heard over irc, looks again at once
  function listen() {
    var events = window.tkt && window.tkt.events, root = urn.split(/[#;?]/)[0];
    if (!events || !events.on) return;
    events.on(function (e) {
      var c = e.context || {}, on = String(c.urn || ''), id = String(c.tkt_id || '');
      return e.remote && (e.kind === 'start' || e.kind === 'finish' || e.kind === 'fail')
        && (on.indexOf(root) === 0 || id && root.indexOf('urn:tkt:ticket:' + id.slice(0, 10)) === 0);
    }, look);
  }

  function go() {
    var ui = window.tktUi, u = ui && ui.pageUrn && ui.pageUrn();
    urn = u ? String(u) : '';
    if (urn) { look(); listen(); }
  }
  if (document.readyState === 'complete') go(); else window.addEventListener('load', go, { once: true });
})();
