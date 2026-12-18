// ui.js's jobs, urn actions and the tform chip, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var FILES = _.FILES;
  var HOME = _.HOME;
  function chipFlags() { return _.chipFlags.apply(this, arguments); }
  var events = _.events;
  var irc = _.irc;
  function jobsDrawn() { return _.jobsDrawn.apply(this, arguments); }
  function landed() { return _.landed.apply(this, arguments); }
  function locked() { return _.locked.apply(this, arguments); }
  function markUrn() { return _.markUrn.apply(this, arguments); }
  function outlineLamp() { return _.outlineLamp.apply(this, arguments); }
  function sectionNodes() { return _.sectionNodes.apply(this, arguments); }
  function sides() { return _.sides.apply(this, arguments); }
  function wikiClone() { return _.wikiClone.apply(this, arguments); }
  function tufteLamp() { return _.tufteLamp.apply(this, arguments); }
  function wysiwygLamp() { return _.wysiwygLamp.apply(this, arguments); }
  // a job's state as a colored dot: exit 0 passed, another exit failed, running, or died
  var JOB_STATES = { ok: 'passed', bad: 'failed', run: 'running', dead: 'died' };
  var JOB_BADGES = { ok: 'ok', bad: 'bad', run: 'run', dead: 'idle' };
  function jobClass(state) {
    state = String(state || '');
    return state === 'exit 0' ? 'ok' : /^exit/.test(state) ? 'bad' : state === 'running' ? 'run' : 'dead';
  }
  // a urn's compact chip to nest inside another chip: its text until tkt.ref loads, then the linked chip
  ui.urnEmbed = function (urn, what) {
    var held = document.createElement('span');
    held.className = 'tkt-no-ref tkt-urn-embed';
    held.textContent = urn;
    held.title = (what ? what + ' ' : '') + urn;
    (document.readyState === 'complete' ? Promise.resolve() : new Promise(function (ok) { window.addEventListener('load', ok); })).then(function () {
      var u = window.tkt.ref && window.tkt.urn && window.tkt.urn.parse(urn);
      return u && window.tkt.ref.urnChip(u);
    }).then(function (a) {
      if (!a) return;
      a.classList.add('tkt-urn-embed');
      a.title = held.title;
      a.addEventListener('click', function (e) { e.stopPropagation(); });
      held.replaceWith(a);
    });
    return held;
  };
  // a job chip from the actions plugin's job json: id, state, and action and scope, shown when label is not false
  ui.job = function (o) {
    // the hexagon is the link to the job's page; without it, the id is
    var el = document.createElement('span'), link = document.createElement(o.icon === false ? 'a' : 'span'), dot = document.createElement('span');
    var home = o.home != null ? o.home : HOME;
    var cls = jobClass(o.state), tip = 'State: ' + (o.state || 'unknown') + ', ' + JOB_STATES[cls];
    el.className = 'tkt-wgt tkt-job-chip';
    chipFlags(el, o);
    // compact keeps its plugin/action, kind, what it ran on, its target and scope, and leaves out the rest, its id among them
    var compact = !!o.compact;
    if (compact) o = Object.assign({}, o, { stream: false, took: o.took || '' });
    el.setAttribute('data-job-id', o.id);
    el.setAttribute('data-job-state', cls);
    markUrn(el, 'job', o.id);
    link.className = 'tkt-wgt-label';
    var href = o.href || home + '/ext/tkt/plugin/jobs/job/' + encodeURIComponent(o.id);
    if (o.icon === false) link.href = href;
    // its short id drops the date, so time-pid; the whole id is its tooltip
    link.textContent = String(o.id).replace(/^\d{8}-(?=\d{6}-)/, '');
    link.title = o.icon === false ? 'Open job ' + o.id : 'Job ' + o.id;
    dot.className = 'tkt-badge is-small tkt-job-state is-' + JOB_BADGES[cls];
    dot.textContent = JOB_STATES[cls];
    dot.title = tip;
    // its state leads its name, after its model where it has one
    var lhs = [dot, link], rhs = [];
    var cb = ui.copyButton(String(o.id), 'Clip: Job ID');
    cb.classList.add('tkt-job-copy');
    ['click', 'pointerdown'].forEach(function (t) { cb.addEventListener(t, function (e) { e.stopPropagation(); }); });
    // the model it asked, tinted like its kind, left of its name
    if (o.model) {
      var md = document.createElement('span');
      md.className = 'tkt-job-kind tkt-job-model';
      md.setAttribute('data-v', 'model');
      md.textContent = o.model;
      md.title = 'Model ' + o.model + (o.agent ? ', agent ' + o.agent : '');
      lhs.unshift(md);
    }
    if (o.icon !== false) {
      var hi = document.createElement('a'), glyph = ui.icon('hexagon-letter-j');
      glyph.classList.add('tkt-job-icon');
      hi.className = 'tkt-job-open';
      hi.href = href;
      hi.title = 'Open job ' + o.id;
      hi.setAttribute('aria-label', hi.title);
      hi.addEventListener('click', function (e) { e.stopPropagation(); });
      hi.append(glyph);
      lhs.unshift(hi);
    }
    if (o.kind && o.label !== false) { var kd = document.createElement('span'); kd.className = 'tkt-job-kind'; kd.setAttribute('data-v', o.kind); kd.textContent = o.kind; kd.title = 'Runs a ' + o.kind; lhs.push(kd); }
    // its action, as plugin/action with the plugin dimmer, stands in place of its id
    if (o.action && o.label !== false) {
      var a = document.createElement('span');
      a.className = 'tkt-job-action tkt-job-detail';
      a.title = 'Action ' + (o.plugin ? o.plugin + '/' : '') + o.action + ', job ' + o.id;
      if (o.plugin) { var pl = document.createElement('span'); pl.className = 'tkt-job-plugin'; pl.textContent = o.plugin + '/'; a.append(pl); }
      a.append(o.action);
      lhs.splice(lhs.indexOf(link), 1, a);
      link = a;
    } else if (compact) lhs.splice(lhs.indexOf(link), 1);
    // the clipboard for its id follows its name
    if (!compact) lhs.splice(lhs.indexOf(link) + 1, 0, cb);
    // what it ran on, and its target, each as its urn's chip nested in this one
    if (o.on && o.label !== false) lhs.push(ui.urnEmbed(o.on, 'Ran on'));
    if (o.target && o.label !== false) {
      var tg = document.createElement('span'), tk = document.createElement('span');
      tg.className = 'tkt-job-action tkt-job-target';
      tk.className = 'tkt-job-key';
      tk.textContent = 'target=';
      tg.append(tk, ui.urnEmbed(o.target, 'Target'));
      lhs.push(tg);
    }
    if (o.scope && o.label !== false) { var sc = document.createElement('span'); sc.className = 'tkt-job-action tkt-job-scope'; sc.textContent = o.scope; sc.title = o.scope; lhs.push(sc); }
    // its duration, given took: dim until it finishes, then toned by how long it ran; a live clock given as took ticks meanwhile
    if (o.took != null && (!compact || o.took)) {
      var live = typeof o.took === 'object', tk = document.createElement('span'), done = live || cls !== 'run' && o.took;
      tk.className = 'tkt-job-took';
      tk.title = 'Duration';
      tk.append(ui.icon('hourglass'));
      if (done) {
        var tt = document.createElement('span');
        tt.className = 'tkt-job-took-text';
        if (live) tt.append(o.took); else tt.textContent = o.took;
        tk.append(tt);
        if (o.secs != null) tk.classList.add(o.secs < 120 ? 'tkt-tone-success' : o.secs > 240 ? 'tkt-tone-danger' : 'tkt-tone-warning');
      } else tk.setAttribute('aria-disabled', 'true');
      rhs.unshift(tk);
    }
    // its log's line count, a link to the whole log where linesHref gives one
    if (o.lines != null) {
      var ln = document.createElement(o.linesHref ? 'a' : 'span');
      ln.className = 'tkt-job-lines';
      ln.textContent = o.lines + ' line' + (o.lines === 1 ? '' : 's');
      ln.title = o.linesHref ? (o.linesTitle || 'Full log') : 'Log lines';
      if (o.linesHref) { ln.href = o.linesHref; ln.addEventListener('click', function (e) { e.stopPropagation(); }); }
      rhs.push(ln);
    }
    if (o.mtime) rhs.push(ui.chip.timestamp(o.mtime));
    if (o.stream !== false) {
      var b = ui.iconButton('terminal', 'Streaming Logs');
      b.classList.add('tkt-job-stream');
      b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); ui.streamJob(o.id); });
      rhs.push(b);
    }
    return sides(el, lhs, rhs);
  };

  // the hub's one websocket for this page, opened on first use; it resolves to the mux, or fails when the hub is down
  var HUB = FILES.replace(/\/ui$/, '/hub'), hubMux = null;
  ui.hub = function () {
    if (hubMux) return hubMux;
    // the hub's state is slow to ask, so the tab keeps the last answer and checks it again behind the page
    var kept = null, asked = fetch(HUB + '/state').then(function (r) { return r.json(); });
    try { kept = JSON.parse(sessionStorage.getItem('tkt-hub-state') || 'null'); } catch (e) {}
    asked.then(function (o) {
      try { if (o.websocketd.up) sessionStorage.setItem('tkt-hub-state', JSON.stringify(o)); else sessionStorage.removeItem('tkt-hub-state'); } catch (e) {}
    }, function () {});
    hubMux = (kept && kept.websocketd && kept.websocketd.up ? Promise.resolve(kept) : asked).then(function (o) {
      if (!o.websocketd.up) throw new Error('the hub is down; tkt services start hub');
      return window.tktMux ? o : new Promise(function (ok, fail) {
        var s = document.createElement('script');
        s.src = HUB + '/mux.js';
        s.onload = function () { ok(o); };
        s.onerror = function () { fail(new Error('could not load the hub client')); };
        document.head.append(s);
      });
    }).then(function (o) {
      var mux = window.tktMux('ws://' + location.hostname + ':' + o.websocketd.port + '/_/mux'), down = null, leaving = false;
      // a browser may close the socket as the page navigates away, which is not the hub going down
      window.addEventListener('beforeunload', function () { leaving = true; setTimeout(function () { leaving = false; }, 5000); });
      window.addEventListener('pageshow', function () { leaving = false; });
      // one toast for the hub at a time, each taking the last one's place: retrying, then back, or given up
      function say(msg, variant, ms) { ui.toast(msg, { variant: variant, key: 'hub' }, ms); }
      mux.watchers.push(function (state) {
        if (state === 'closed' && !down && !leaving) { down = true; say('The hub is unreachable; retrying', 'warning', 0); }
        else if (state === 'hello' && down) { down = false; say('The hub is back', 'success', 2000); }
        else if (state === 'failed' && !leaving) { down = true; say('The hub is unreachable; reload the page to try again', 'danger', 0); }
      });
      return mux;
    });
    hubMux.catch(function () { hubMux = null; });
    return hubMux;
  };
  var JOBS = HOME + '/ext/tkt/plugin/jobs/job/', urnRuns = 0;
  // the reply the hub/urn socket gives one urn: its job and status, or the reason it was refused
  function urnAsked(urn, started, action) {
    return ui.hub().then(function (mux) {
      return new Promise(function (ok) {
        var sock = mux.open('hub/urn'), id = ++urnRuns, sent = false, job = null, settled = false;
        function settle(r) { if (settled) return; settled = true; sock.close(); ok(r); }
        sock.onopen = function () {
          if (sent || settled) return;
          sent = true;
          sock.send(JSON.stringify(action ? { urn: urn, action: action, id: id } : { urn: urn, id: id }));
        };
        sock.onerror = function (e) { settle({ error: e.message || 'the hub refused the urn socket' }); };
        // a socket that closes before its last reply leaves a started run to its job's own status, and refuses one never begun
        sock.onclose = function () {
          if (settled || !sent) return;
          settle(job ? { job: job } : { error: 'the urn socket closed before the run began' });
        };
        sock.onmessage = function (e) {
          var r; try { r = JSON.parse(e.data); } catch (err) { return; }
          if (r.id !== id) return;
          // a run's first reply is its job as it starts, and its last its exit code and result
          if (r.job && r.exit == null && !r.error) { job = r.job; if (started) started(r.job); return; }
          settle(r);
        };
      });
    });
  }
  // a job's status once it ends: at its finish heard over #events, else at a poll that finds it ended
  function jobEnded(job) {
    var url = JOBS + encodeURIComponent(job) + '.json?tail=0';
    var task = ui.loading ? ui.loading.start({ label: 'job ' + job, tone: 'info', slow: 0 }) : null;
    return new Promise(function (ok) {
      if (task) { var whole = ok; ok = function (j) { task.done(); whole(j); }; }
      var timer = null, off = null, wait = 1000;
      function poll() {
        fetch(url, { credentials: 'same-origin', quiet: true }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
          if (j && !j.running) { if (off) off(); ok(j); return; }
          wait = Math.min(wait * 1.6, 15000);
          timer = setTimeout(poll, wait);
        }, function () { timer = setTimeout(poll, 5000); });
      }
      off = events.on({ job: job, kind: ['finish', 'fail'] }, function () { clearTimeout(timer); wait = 200; poll(); });
      timer = setTimeout(poll, wait);
    });
  }
  // the page's text, Metadata rows and comments drawn again after a write, with what the anchor names shown; a page that cannot be redrawn reloads, unless the view is to stay still
  ui.pageWritten = function (at, still) {
    return ui.redraw([TEXT, 'table.label-value'], '.tkt-card-comment').then(function (ok) {
      // several sections each flash, the view brought only to the first
      if (ok) [].concat(at || []).forEach(function (a, i) { sectionShown(document, a, still || i > 0); });
      else if (!still) location.reload();
      return ok;
    });
  };
  // a written section or card brought into view, unless the view is to stay still, and flashed once: a heading with all under it
  function sectionShown(root, at, still) {
    var h = at && root.querySelector('[id="' + CSS.escape(at) + '"]'), level = h && /^H[1-6]$/.test(h.tagName) ? +h.tagName[1] : 0;
    if (!h) return;
    var part = [h];
    for (var el = level && h.nextElementSibling; el && !(/^H[1-6]$/.test(el.tagName) && +el.tagName[1] <= level); el = el.nextElementSibling) part.push(el);
    ui.focus(h, { still: still, smooth: true });
    part.forEach(function (el) { ui.pulse(el, { mode: 'written' }); });
  }
  // a note saved on this page's resource from its channel: drawn here and flashed where it is, the view and the focus left alone; resolves to whether this page showed it
  ui.noteWritten = function (r) {
    return r && r.anchor && pageShows(r.kind, r.id) ? ui.pageWritten(r.anchor, true) : Promise.resolve(false);
  };
  // whether this page's resource is the one of a kind and id, a ticket's id matched by either's prefix of the other
  function pageShows(kind, id) {
    var u = pageUrn();
    id = String(id || '');
    return !!u && u.kind === kind && (u.id === id || (kind === 'ticket' && !!id && (u.id.indexOf(id) === 0 || id.indexOf(u.id) === 0)));
  }
  // what an agent's turn was about, which it may have written: drawn again when this page shows it, the view left alone, and a changed body flashed whole when the urn names no section
  ui.turnWritten = function (urn) {
    var u = tkt.urn.load(urn);
    if (!u || !pageShows(u.kind, u.id)) return Promise.resolve(false);
    function bodies() { return [].filter.call(document.querySelectorAll(TEXT), function (md) { return !md.closest('dialog'); }); }
    var was = bodies().map(function (md) { return md.textContent; });
    return ui.pageWritten(u.params.at, true).then(function (ok) {
      if (ok && !u.params.at) bodies().forEach(function (md, i) { if (md.textContent !== was[i]) ui.pulse(md, { mode: 'written' }); });
      return ok;
    });
  };
  // a run's value into each element standing for its urn's field, and a link's filter on that field along with it
  function urnWritten(result) {
    var field = result.field, value = String(result.value), u = window.tkt.urn && window.tkt.urn.load(result.urn);
    // a section or a comment is text the server renders; a comment extracted into its ticket is gone as a comment
    if (u && (u.params.comment || u.params.at)) return ui.pageWritten(u.params.comment ? '' : result.anchor || u.params.at);
    // a step action's own value is the last urn of its lineage, so a field's new text is what its last step wrote
    var last = result.steps && result.steps[result.steps.length - 1];
    if (last && last.job) return jobEnded(last.job).then(function (j) {
      if (j.result && j.result.open && j.result.href) return landed(j.result);
      if (j.result && j.result.value != null) urnWritten(j.result);
    });
    (window.tkt.urn ? window.tkt.urn.elements(result.urn) : []).forEach(function (el) {
      el.textContent = value;
      if (el.tagName === 'A' && el.hash.indexOf('#' + field + '=') === 0) el.hash = field + '=' + encodeURIComponent(value);
      ui.pulse(el, { mode: 'written' });
    });
  }
  // a urn run on the host through the hub, its job's log streamed in a console toast that ends in its outcome, its value written into the page; resolves to its result, or null
  ui.runUrn = function (urn, opts) {
    opts = opts || {};
    var js = jsToolName(urn);
    if (js) return ui.actionman.ready(js).then(function (m) { return m.callback(String(urn).replace(/;tool=[^;#]*/, ''), { name: opts.action || js, label: opts.label || js }, null); });
    var label = opts.label || urn, key = 'tkt-urn-' + (opts.action || '') + urn;
    var t = irc.console.toast(null, { label: label, key: key, action: opts.action, plugin: opts.plugin, agent: opts.agent, model: opts.model, on: urn }, 6000), log = Promise.resolve(), steps = null;
    var ulog = ui.log('ui.urn');
    function again() { ui.runUrn(urn, opts); }
    t.say(ulog.info('starting ' + (opts.action ? 'urn action ' + opts.action : 'urn run') + ' on ' + urn, { urn: urn, action: opts.action || null }));
    function started(job) {
      ui.aimAt(job, urn);
      t.say(ulog.info('running as job ' + job, { job: job }));
      log = t.follow('jobs/' + job + '/log');
      // each step's own log, streamed in turn as the step starts, since the job's log only marks where steps begin and end
      var seen = {};
      steps = ui.poll(JOBS.replace(/job\/$/, '') + '?format=json&parent=' + encodeURIComponent(job), function (j) {
        ((j && j.jobs) || []).slice().reverse().forEach(function (step) {
          if (seen[step.id]) return;
          seen[step.id] = true;
          log = t.follow('jobs/' + step.id + '/log');
        });
      }, { interval: 700 });
      steps.done.catch(function () {});
    }
    return urnAsked(urn, started, opts.action).then(function (r) {
      if (r.error) { t.say(ulog.error('refused: ' + r.error)); t.end(false, true); t.offerRetry(again); return null; }
      var ended = r.result ? Promise.resolve({ exit: r.exit, result: r.result, state: 'exit ' + r.exit }) : jobEnded(r.job);
      return ended.then(function (j) {
        if (steps) steps.stop();
        return log.then(function () { return j; }, function () { return j; });
      }).then(function (j) {
        ui.unaim(r.job);
        var res = j.result || {}, ok = j.exit === 0 && res.value != null;
        if (ok && (res.moved || (res.open && res.href))) landed(res); else if (ok) urnWritten(res);
        var did = res.lineage ? 'ran: ' + res.lineage.join(' → ') : res.made ? 'made ' + res.made : res.deleted ? 'deleted #' + res.deleted :'set ' + res.field + ' to ' + res.value;
        t.say(ok ? ulog.info(did) : ulog.error('failed: ' + (res.error || j.state), { exit: j.exit }));
        t.end(ok, !ok);
        if (!ok) t.offerRetry(again);
        return ok ? res : null;
      });
    }, function (e) {
      t.say(ulog.error('could not reach the hub: ' + (e && e.message || e)));
      t.end(false, true);
      t.offerRetry(again);
      return null;
    });
  };
  // an element marked as running: no second click, its icon pulsing as tkt-busy styles it, and counted on the loading bar
  var busyLoading = new WeakMap();
  ui.busy = function (el, on) {
    if (!el || !el.classList) return;
    var held = busyLoading.get(el);
    if (on && !held && ui.loading) busyLoading.set(el, ui.loading.start({ label: el.getAttribute('aria-label') || el.title || (el.textContent || '').trim() }));
    if (!on && held) { held.done(); busyLoading.delete(el); }
    el.classList.toggle('tkt-busy', !!on);
    if (on) el.setAttribute('aria-busy', 'true'); else el.removeAttribute('aria-busy');
    if ('disabled' in el) el.disabled = !!on;
  };
  // a button running a urn, through ui.runUrn, held off while its run goes on; opts are icon, label and runUrn's
  ui.urnAction = function (urn, opts) {
    opts = opts || {};
    var btn = ui.iconButton(opts.icon || 'wand', opts.label || 'Run ' + urn);
    btn.setAttribute('data-urn-action', urn);
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      if (btn.disabled) return;
      asked(urn, opts).then(function (run) {
        if (run == null) return;
        ui.busy(btn, true);
        ui.runUrn(run, opts).then(function () { ui.busy(btn, false); });
      });
    });
    return btn;
  };
  // the urn an action runs on, once its dialog is answered: its ask's params filled in, or confirm said yes; null when cancelled
  function asked(urn, opts) {
    var ask = opts.ask || {};
    if (!Object.keys(ask).length && !opts.confirm) return Promise.resolve(urn);
    var text = typeof opts.confirm === 'string' ? opts.confirm : opts.hint;
    return ui.ask({ label: opts.label || urn, text: text, fields: ask, go: opts.go }).then(function (said) {
      if (!said) return null;
      var u = window.tkt.urn.load(urn);
      return String(new window.tkt.urn.Urn(u.kind, u.id, u.view || null, Object.assign({}, u.params, said)));
    });
  }
  // a modal that asks before something happens, as a promise of its answers, or null when declined. Its spec: label, text, warn for what cannot be undone, fields, go and cancel for its buttons' words, and danger for a step that destroys, which starts on Cancel
  ui.dialog = function (spec) {
    var dialog = ui.modal({ label: spec.label, className: 'tkt-ask-modal' }), form = document.createElement('form');
    var fields = spec.fields || {}, oops = document.createElement('p'), row = document.createElement('p');
    form.method = 'dialog';
    form.className = 'tkt-ask';
    if (spec.text) { var p = document.createElement('p'); p.textContent = spec.text; form.append(p); }
    if (spec.warn) { var w = document.createElement('p'); w.className = 'tkt-ask-warn'; w.textContent = spec.warn; form.append(w); }
    Object.keys(fields).forEach(function (key) {
      var f = typeof fields[key] === 'string' ? { label: fields[key] } : fields[key], lab = document.createElement('label');
      var input = document.createElement('input');
      input.name = key;
      input.placeholder = f.placeholder || '';
      // a checkbox field leads its label, and answers true when ticked
      if (f.type === 'checkbox') { input.type = 'checkbox'; lab.className = 'tkt-ask-check'; lab.append(input, f.label || key); form.append(lab); return; }
      lab.append(f.label || key, input);
      form.append(lab);
    });
    oops.className = 'tkt-ask-oops';
    oops.hidden = true;
    var no = document.createElement('button'), go = document.createElement('button');
    no.type = 'button';
    no.textContent = spec.cancel || 'Cancel';
    go.type = 'submit';
    go.value = 'go';
    go.textContent = spec.go || 'Run';
    if (spec.danger) go.classList.add('tkt-ask-danger');
    row.className = 'tkt-ask-row';
    row.append(no, go);
    form.append(oops, row);
    dialog.card.body.append(form);
    return new Promise(function (done) {
      // settled here, not only on close, since a hidden page never gets a dialog's close event
      function finish(said) {
        if (!dialog.isConnected) return;
        if (dialog.open) dialog.close();
        dialog.remove();
        done(said);
      }
      no.addEventListener('click', function () { finish(null); });
      form.addEventListener('submit', function (e) {
        var got = {}, bad = null;
        e.preventDefault();
        [].forEach.call(form.querySelectorAll('input'), function (i) {
          var v = i.value.trim();
          if (i.type === 'checkbox') { if (i.checked) got[i.name] = true; return; }
          if (!v) return;
          if (/^urn:/.test(v) && !window.tkt.urn.load(v)) bad = bad || 'not a urn: ' + v;
          got[i.name] = v;
        });
        if (bad) { oops.textContent = bad; oops.hidden = false; return; }
        finish(got);
      });
      dialog.addEventListener('close', function () { finish(null); });
      // the arrows walk its fields and buttons, a text field keeping left and right for its caret; enter off a button is its go
      form.addEventListener('keydown', function (e) {
        var stops = [].slice.call(form.querySelectorAll('input, button')), at = stops.indexOf(document.activeElement);
        var typing = at >= 0 && stops[at].tagName === 'INPUT' && stops[at].type !== 'checkbox';
        var step = { ArrowDown: 1, ArrowUp: -1, ArrowRight: typing ? 0 : 1, ArrowLeft: typing ? 0 : -1 }[e.key];
        if (step) { e.preventDefault(); stops[(at + step + stops.length) % stops.length].focus(); }
        else if (e.key === 'Enter' && document.activeElement.tagName !== 'BUTTON') { e.preventDefault(); form.requestSubmit(go); }
      });
      dialog.showModal();
      (form.querySelector('input:not([type=checkbox])') || (spec.danger ? no : go)).focus();
    });
  };
  // the dialog as a run's question: what it asks for, then Run
  ui.ask = function (spec) { return ui.dialog(spec); };
  // a server drawn button.tkt-urn-action with its urn in data-urn-action becomes the urn's action button
  ui.urnActions = function () {
    document.querySelectorAll('.tkt-urn-action[data-urn-action]:not([data-built])').forEach(function (el) {
      var made = ui.urnAction(el.getAttribute('data-urn-action'), { label: el.title || undefined, icon: el.getAttribute('data-icon') || undefined });
      made.setAttribute('data-built', '');
      el.replaceWith(made);
    });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.urnActions); else ui.urnActions();
  // each heading of a ticket's description or a wiki page stands for its section, urn#section, by the heading's id
  var HEADS = 'h1, h2, h3, h4, h5, h6', TEXT = '.tkt-card-rsrc .markdown, .content > .markdown';
  // the field a bare section is in, by kind, as each kind's section_field in libtkt.urn gives it
  var SECTION_FIELD = { ticket: 'description', wiki: 'body' };
  // a section's compact name in menu labels: its field and section, as in :description:/intro
  ui.sectionRef = function (kind, at, field) { return ':' + (field || SECTION_FIELD[kind] || 'field') + (at ? ':/' + at : ''); };
  // the wiki page shown: from the urn a proxied page is marked with, else from fossil's own address
  function wikiPage() {
    var mark = document.querySelector('meta[name="tkt-urn"]'), m = mark && /^urn:tkt:wiki:(.+)$/.exec(mark.content);
    if (m) return decodeURIComponent(m[1]);
    var u = addressed();
    return u && u.kind === 'wiki' && !u.view ? u.id : '';
  }
  // the urn this page's own address names, by the routes
  function addressed() { return tkt.urn.unroute(location.pathname.replace(/\/+$/, ''), new URLSearchParams(location.search)); }
  // whether a ticket's page is shown: one proxied and marked with its urn, or fossil's own
  function ticketShown() {
    var mark = document.querySelector('meta[name="tkt-urn"]');
    var u = !mark && addressed();
    return mark ? /^urn:tkt:ticket:/.test(mark.content) : !!u && u.kind === 'ticket' && !u.view;
  }
  function pageUrn() {
    var title = document.querySelector('#rsrc-title [data-urn]'), page = wikiPage(), src = document.querySelector('[data-tkt-src-urn]');
    if (title) return tkt.urn.load(title.getAttribute('data-urn'));
    if (src) return tkt.urn.load(src.getAttribute('data-tkt-src-urn'));
    if (page) return new tkt.urn.Urn('wiki', page);
    // any other page's resource, as a board's, by the urn its card's subtitle names
    var sub = document.querySelector('[data-tkt-subtitle-urn]');
    return sub ? tkt.urn.load(sub.getAttribute('data-tkt-subtitle-urn')) : null;
  }
  ui.pageUrn = pageUrn;
  function sectionUrns(root) {
    var u = pageUrn();
    if (!u) return;
    (root || document).querySelectorAll(':is(' + TEXT + ') :is(' + HEADS + ')[id]:not([data-urn])').forEach(function (h) {
      h.setAttribute('data-urn', String(new tkt.urn.Urn(u.kind, u.id, null, { at: h.id })));
    });
  }
  // whether a step action's urn pattern, or one of its list, matches this urn, a star matching within one segment
  function urnFits(a, urn) {
    return tkt.urn.fits(a.urn, urn);
  }
  // the step actions hub's config defines, asked for once a page, once the jsonrpc plugin's deferred script has run
  var stepsAsked = null;
  function stepActions() {
    stepsAsked = stepsAsked || new Promise(function (ok) {
      if (document.readyState === 'complete' || window.tkt.rpc) ok(); else document.addEventListener('DOMContentLoaded', ok);
    }).then(function () {
      var rpc = window.tkt.rpc;
      return rpc ? rpc.call('ui.actions', {}) : [];
    }).then(function (list) { return Array.isArray(list) ? list : []; }, function () { return []; });
    return stepsAsked;
  }
  // an action's menu label, its section ref or urn as code, its words drawn by css so a heading keeps its own text
  var LABEL_DATA = /(@[\w-]+(?:#[\w.\/-]+)?|urn:tkt:\S+)/;
  // a menu item labelled from its title, which then becomes its tip, when it has one
  function labelled(item, text) {
    item.append(actionLabel(text));
    if (item.dataset.tip) item.title = item.dataset.tip;
  }
  function actionLabel(text) {
    var span = document.createElement('span');
    span.className = 'tkt-urn-action-label';
    String(text).split(LABEL_DATA).forEach(function (part, i) {
      if (!part) return;
      var el = document.createElement(i % 2 ? 'code' : 'span');
      el.dataset.label = part;
      span.append(el);
    });
    return span;
  }
  // the tform chip's groups, in the order its menu shows them; an untagged action goes under other
  var TFORM_TAGS = ['content', 'structure', 'topology', 'tools', 'prompts', 'related', 'resource', 'other'];
  // the groups an action's first tag gathers it into: one entry of its own in any menu of actions, however few it holds, its items' labels without the prefix the group says
  var GROUPS = { clip: { label: 'Clipboard', icon: 'clipboard', prefix: 'Clip: ' }, content: { label: 'Content', icon: 'file-text', prefix: '' }, mode: { label: 'View Mode', icon: 'eye', prefix: 'View Mode: ' }, prompts: { label: 'Prompts', icon: 'message-chatbot', prefix: '' } };
  // the tags of actions that head a handle's own menu rather than a group of their own
  var HANDLE_TAGS = ['clip', 'mode', 'submenu', 'mainmenu'];
  // the fewest items a tag group needs to be a submenu of its own; fewer stand in the menu as they are
  var SUBMENU_AT = 3;
  var STRUCTURE_PATHS = '<path d="M3 17a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v2a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/><path d="M15 17a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v2a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/>'
    + '<path d="M9 5a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v2a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/><path d="M6 15v-1a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v1"/><path d="M12 9l0 3"/>';
  // each tag submenu's icon paths, the same in a section's handle and a card's menu
  var SUBMENU_PATHS = {
    structure: STRUCTURE_PATHS,
    topology: '<path d="M10 5a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M3 19a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M17 19a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M6.5 17.5l5.5 -4.5l5.5 4.5"/><path d="M12 7l0 6"/>',
    tools: '<path d="M3 21h4l13 -13a1.5 1.5 0 0 0 -4 -4l-13 13v4"/><path d="M14.5 5.5l4 4"/><path d="M12 8l-5 -5l-4 4l5 5"/><path d="M7 8l-1.5 1.5"/><path d="M16 12l5 5l-4 4l-5 -5"/><path d="M16 17l-1.5 1.5"/>',
    prompts: '<path d="M5 7l5 5l-5 5"/><path d="M12 19l7 0"/>',
    resource: '<path d="M12 3l8 4.5l0 9l-8 4.5l-8 -4.5l0 -9l8 -4.5"/><path d="M12 12l8 -4.5"/><path d="M12 12l0 9"/><path d="M12 12l-8 -4.5"/>'
  };
  function submenuSvg(tag) {
    return SUBMENU_PATHS[tag] ? '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + SUBMENU_PATHS[tag] + '</svg>' : null;
  }
  function firstTag(a) { return [].concat(a.tags || [])[0]; }
  function hasTag(a, tag) { return [].concat(a.tags || []).indexOf(tag) >= 0; }
  // an action once for its first tag, and again for each later tag that names a group
  function inGroups(a) {
    var tags = [].concat(a.tags || []);
    return [a].concat(tags.slice(1).filter(function (t) { return GROUPS[t] || TFORM_TAGS.indexOf(t) >= 0; }).map(function (t) { return Object.assign({}, a, { tags: [t] }); }));
  }
  // the group a drawn action button falls in by its first tag, or none
  function groupOf(item) {
    var t = ((item.dataset && item.dataset.tags) || '').split(' ')[0];
    return GROUPS[t] ? t : '';
  }
  // the step actions that fit a urn, in their configured order
  function fitting(list, urn) { return list.filter(function (a) { return urnFits(a, urn); }); }
  // a hamburger dropdown of urn action buttons, shut by a pick, a click outside or Escape; each is labelled by its title
  function urnActionsMenu(on) {
    var box = document.createElement('span'), btn = document.createElement('button'), menu = document.createElement('span'), tip = { section: 'Section Magic', comment: 'Comment Magic' }[on] || 'Field Magic';
    box.className = 'tkt-urn-actions tkt-urn-actions-' + on;
    btn.type = 'button';
    btn.className = 'tkt-ui-iconbtn tkt-urn-actions-btn';
    btn.title = tip;
    btn.setAttribute('aria-label', tip);
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    menu.className = 'tkt-urn-actions-menu';
    menu.setAttribute('role', 'menu');
    function shut() { box.classList.remove('tkt-urn-actions-open'); btn.setAttribute('aria-expanded', 'false'); }
    function items() { return [].filter.call(menu.children, function (el) { return !el.hidden && el.getAttribute('role') === 'menuitem'; }); }
    // the menus beside this one, as a section's daggers are, which the arrow keys and the pointer move between
    function siblings() { var g = box.parentNode; return g ? [].filter.call(g.children, function (el) { return el.classList.contains('tkt-urn-actions'); }) : [box]; }
    box.open = function (at) {
      document.querySelectorAll('.tkt-urn-actions-open').forEach(function (o) { if (o !== box && o.shut) o.shut(); });
      box.classList.remove('tkt-urn-actions-flip');
      box.classList.add('tkt-urn-actions-open');
      btn.setAttribute('aria-expanded', 'true');
      // a menu that would run off either side of the window opens the other way
      var r = menu.getBoundingClientRect();
      if (r.left < 0 || r.right > document.documentElement.clientWidth) box.classList.add('tkt-urn-actions-flip');
      var list = items();
      if (at != null && list.length) list[(at + list.length) % list.length].focus();
    };
    box.shut = shut;
    function step(d, opened) {
      var all = siblings(), next = all[(all.indexOf(box) + d + all.length) % all.length];
      if (next === box) return;
      shut();
      if (opened) next.open(0); else next.querySelector('.tkt-urn-actions-btn').focus();
    }
    btn.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); if (box.classList.contains('tkt-urn-actions-open')) shut(); else box.open(e.detail ? null : 0); });
    btn.addEventListener('keydown', function (e) {
      var k = e.key;
      if (k === 'ArrowDown' || k === 'ArrowUp') { e.preventDefault(); box.open(k === 'ArrowDown' ? 0 : -1); }
      else if (k === 'ArrowRight' || k === 'ArrowLeft') { e.preventDefault(); step(k === 'ArrowRight' ? 1 : -1, box.classList.contains('tkt-urn-actions-open')); }
    });
    btn.addEventListener('mouseenter', function () {
      if (!box.classList.contains('tkt-urn-actions-open') && siblings().some(function (o) { return o !== box && o.classList.contains('tkt-urn-actions-open'); })) box.open();
    });
    menu.addEventListener('keydown', function (e) {
      var list = items(), i = list.indexOf(document.activeElement), k = e.key;
      if (k === 'ArrowDown' || k === 'ArrowUp') { e.preventDefault(); list[(i + (k === 'ArrowDown' ? 1 : -1) + list.length) % list.length].focus(); }
      else if (k === 'Home' || k === 'End') { e.preventDefault(); list[k === 'Home' ? 0 : list.length - 1].focus(); }
      else if (k === 'ArrowRight' || k === 'ArrowLeft') { e.preventDefault(); step(k === 'ArrowRight' ? 1 : -1, true); }
      else if (k === 'Escape') { e.preventDefault(); e.stopPropagation(); shut(); btn.focus(); }
      else if (k === 'Tab') shut();
    });
    menu.addEventListener('mouseover', function (e) { var it = e.target.closest('[role=menuitem]'); if (it && it.parentNode === menu) it.focus({ preventScroll: true }); });
    menu.addEventListener('click', function (e) { if (e.target.closest('button, a')) shut(); });
    document.addEventListener('mousedown', function (e) { if (!box.contains(e.target)) shut(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') shut(); });
    // a menu whose items all share one ref, as a section's handle does, shows it once rather than on each item
    function unref(text) { return box.ref ? String(text).split(box.ref).join('') : text; }
    box.unref = unref;
    // a flyout drawn with its label already set keeps the full one as its tooltip
    box.unrefLabels = function (item) {
      if (!box.ref) return;
      [].forEach.call(item.querySelectorAll('.tkt-urn-actions-sub-label > .tkt-urn-action-label'), function (l) {
        var parts = [].slice.call(l.querySelectorAll('[data-label]')), full = parts.map(function (s) { return s.dataset.label; }).join('');
        if (unref(full) === full) return;
        var sub = l.closest('.tkt-urn-actions-sub');
        if (!sub.title) sub.title = full;
        parts.forEach(function (s) { s.dataset.label = unref(s.dataset.label); });
      });
    };
    box.add = function (item) {
      var g = on !== 'field' && groupOf(item), into = menu;
      item.setAttribute('role', 'menuitem');
      item.tabIndex = -1;
      box.unrefLabels(item);
      if (item.title && !item.querySelector(':scope > :is(.tkt-urn-action-label, .tkt-urn-actions-sub-label)')) labelled(item, unref(g ? item.title.replace(GROUPS[g].prefix, '') : item.title));
      if (g) {
        var fly = menu.querySelector(':scope > .tkt-urn-actions-group-' + g);
        if (!fly) {
          fly = ui.flyout(GROUPS[g].label, ui.icon(GROUPS[g].icon), []);
          fly.classList.add('tkt-urn-actions-group-' + g);
          if (g === 'clip' || g === 'mode') _.leadBuiltin(menu, fly); else menu.append(fly);
        }
        into = fly.querySelector(':scope > .tkt-urn-actions-submenu');
      }
      into.append(item);
    };
    box.append(btn, menu);
    return box;
  }
  // a field's menu filled with the urn actions that fit it, hidden while none does
  function fieldActions(box, u) {
    var urn = String(u), ref = ' ' + ui.sectionRef(u.kind, u.params.at, u.params.field), menu = box.querySelector('.tkt-urn-actions-menu');
    box.hidden = !box.querySelector('[role=menuitem]');
    // the field's ref, shared by every item, shown once at the head of the menu
    box.ref = ref;
    if (menu && !menu.querySelector(':scope > .tkt-section-ref')) {
      var remark = Object.assign(document.createElement('span'), { className: 'tkt-section-ref tkt-menu-ref' });
      remark.dataset.ref = '(' + ref.trim() + ')';
      remark.setAttribute('role', 'presentation');
      menu.prepend(remark);
    }
    return stepActions().then(function (list) {
      // clip actions last, after those that change the field
      var fit = fitting(list, urn), clips = fit.filter(function (a) { return hasTag(a, 'clip'); });
      return drawAll(fit.filter(function (a) { return !hasTag(a, 'clip'); }).concat(clips), urn, function (a) { return (a.label || a.name) + ref; });
    }).then(function (drawn) {
      drawn.forEach(function (d) {
        if (hasTag(d[0], 'clip')) _.builtin(d[1]);
        box.add(d[1]);
        box.hidden = false;
      });
    });
  }
  // the tform chip of a resource, or of one of its sections when at is set: one menu of every urn action that fits, grouped by tag
  function tformChip(kind, id, at, divert) {
    var u = new tkt.urn.Urn(kind, id, null, at ? { at: at } : {}), urn = String(u), ref = at ? ' ' + ui.sectionRef(kind, at) : '';
    var box = urnActionsMenu(at ? 'section' : 'resource'), menu = box.querySelector('.tkt-urn-actions-menu'), btn = box.querySelector('.tkt-urn-actions-btn');
    box.classList.add('tkt-tform');
    btn.title = 'Transform: ' + (at ? ui.sectionRef(kind, at) : kind === 'wiki' ? 'Page' : 'Ticket');
    btn.setAttribute('aria-label', btn.title);
    var rank = function (t) { var i = TFORM_TAGS.indexOf(t); return i < 0 ? TFORM_TAGS.length : i; };
    // an action under its first tag's heading, the heading made when it is the first of its group
    function put(el, tags) {
      var t = firstTag({ tags: tags }) || 'other', heads = menu.querySelectorAll(':scope > .tkt-tform-head');
      // a group another menu collects goes there instead; one a handle's menu heads is left out where there is no handle
      if (HANDLE_TAGS.indexOf(t) >= 0) return divert && divert.handle ? divert.handle(el) : undefined;
      if (divert && divert[t]) return divert[t](el);
      var head = [].find.call(heads, function (h) { return h.dataset.tag === t; });
      if (!head) {
        head = document.createElement('span');
        head.className = 'tkt-tform-head';
        head.dataset.tag = t;
        head.textContent = t.charAt(0).toUpperCase() + t.slice(1);
        menu.insertBefore(head, [].find.call(heads, function (h) { return rank(h.dataset.tag) > rank(t) || (rank(h.dataset.tag) === rank(t) && h.dataset.tag > t); }) || null);
      }
      var next = head.nextElementSibling;
      while (next && !next.classList.contains('tkt-tform-head')) next = next.nextElementSibling;
      box.add(el);
      var node = el.parentNode === menu ? el : el.parentNode.closest('.tkt-urn-actions-sub');
      if (node !== next) menu.insertBefore(node, next);
      box.hidden = false;
    }
    // an empty one stays hidden, its items all gone to the menus it was diverted to
    box.hidden = true;
    stepActions().then(function (list) {
      var each = [].concat.apply([], fitting(list, urn).map(inGroups));
      return drawAll(each, urn, function (a) { return (a.label || a.name) + ref; });
    }).then(function (drawn) {
      drawn.forEach(function (d) { put(d[1], d[0].tags); });
      return at ? null : jobsDrawn();
    }).then(function () {
      if (at) return;
      // a structure job runs from its own submenu entry, as the jobs plugin draws it
      [].forEach.call(document.querySelectorAll('.tkt-submenu-job[data-tags~="structure"]'), function (j) {
        var b = ui.iconButton('wand', j.textContent.trim()), img = j.querySelector('img'), icon = b.querySelector('.tkt-ui-icon');
        if (img && icon) icon.replaceWith(img.cloneNode());
        b.classList.add('tkt-urn-action-job');
        b.addEventListener('click', function (e) { e.preventDefault(); j.click(); });
        put(b, j.getAttribute('data-tags').split(' '));
      });
    });
    return box;
  }
  var PILCROW = '<svg viewBox="5 3 16 18" width="10" height="11.25" fill="none" stroke="currentColor" stroke-width="2.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 4v16"/><path d="M17 4v16"/><path d="M19 4h-9.5a4.5 4.5 0 0 0 0 9h3.5"/></svg>';
  // a section's heading retitled, then, when its anchor changed with it, the job that updates links to it elsewhere; the page then opens at its new anchor
  function retitleSection(u, title) {
    var rpc = window.tkt.rpc, home = HOME;
    if (!rpc) return Promise.reject(new Error('no jsonrpc'));
    return rpc.call('ui.run', { urn: urnAction(u, 'retitle', { title: title }) }, { error: 'Could not retitle the section' }).then(function (r) {
      history.replaceState(null, '', location.pathname + location.search + '#' + encodeURIComponent(r.at));
      if (r.at === u.params.at) return ui.pageWritten(r.at);
      var body = new URLSearchParams({ ticket: u.kind === 'ticket' ? u.id : '', wiki_page: u.kind === 'wiki' ? u.id : '', format: 'json' });
      return fetch(home + '/ext/tkt/plugin/jobs/run/section-links', { method: 'POST', headers: { Accept: 'application/json' }, body: body }).then(function (res) {
        ui.toast(res.ok ? 'Section retitled; updating links to it' : 'Section retitled, but its links job did not start', res.ok ? 'success' : 'warning', 3000);
        setTimeout(function () { ui.pageWritten(r.at); }, 600);
      });
    });
  }
  // the ui plugin's action-managers, each the guard, element and click of the urn actions whose ui names it
  var man = ui.actionman;
  function stop(e) { if (e) e.stopPropagation(); }
  man('ui.clip', { callback: null, render: function (urn, a) { return ui.copyButton(urn, a.label); } });
  // the urn's related view: its kind's tagged report, filtered to its tags; a resource's own, not a section's or a comment's
  man('ui.related', {
    when: function (urn) { var u = tkt.urn.parse(urn); return !(u.params.at || u.params.comment); },
    callback: function (urn, a, el, e) {
      stop(e);
      var u = tkt.urn.parse(urn);
      location.href = new tkt.urn.Urn(u.kind, u.id, 'related').href();
    },
  });
  // the page's own scope: its outermost cards, else its text, else what folds on it, as a listing's tree
  ui.pageNodes = function () {
    var cards = [].filter.call(document.querySelectorAll('.tkt-card'), function (n) { return !n.parentElement.closest('.tkt-card, dialog'); });
    if (cards.length) return cards;
    var md = document.querySelector('.content .markdown');
    return [].slice.call(md ? md.children : document.querySelectorAll('.content [data-rail-fold]'));
  };
  function sectionHead(urn) { return tkt.urn.parse(urn).params.at ? [].filter.call(document.querySelectorAll('[data-urn="' + CSS.escape(urn) + '"]'), function (h) { return !h.closest('[data-tkt-no-modes]'); })[0] || null : null; }
  function cardText(urn) { return [].map.call(document.querySelectorAll('[data-tkt-card-urn="' + CSS.escape(urn) + '"]'), function (c) { return c.querySelector(':scope > .tkt-card-body > .markdown'); }).filter(Boolean)[0]; }
  // the texts that stand in for what a scope shows, as an editor's preview in place of a body: a mode over the scope covers them too
  function standIns(nodes) { return [].concat.apply([], nodes.map(function (n) { var card = n.closest('.tkt-card') || n; return [].slice.call(card.querySelectorAll('[data-tkt-text]')); })).filter(function (t, i, all) { return all.indexOf(t) === i; }); }
  // a view mode's manager: its urn patterns say what it is for; drawn, its lamp sets what the urn names there, a section or a card's text, or at.page the whole page, whose lamp is one a mode however many faces show it
  var pageLamps = {};
  man('ui.mode', {
    callback: null,
    page: true,
    head: true,
    nodes: function (urn, at) {
      var head = this.head;
      if (at && at.page) return ui.pageNodes;
      return function () {
        var h = sectionHead(urn), md = !h && cardText(urn);
        return h ? (head ? [h] : []).concat(sectionNodes(h)) : md ? [].slice.call(md.children) : [];
      };
    },
    when: function (urn, a, got, at) { return this.nodes(urn, at)().length > 0; },
    render: function (urn, a, got, at) {
      var page = at && at.page, lamp = page && pageLamps[a.name] || this.lamp(urn, this.nodes(urn, at), at || {});
      if (page) { pageLamps[a.name] = lamp; lamp._tktKeep = true; }
      lamp.title = a.label;
      lamp.setAttribute('aria-label', a.label);
      return lamp;
    },
  });
  // outline folds what runs under a section, not the section itself
  man('ui.outline', { extends: 'ui.mode', head: false, lamp: function (urn, nodes, at) { var whole = at.page || !sectionHead(urn); return outlineLamp(nodes, { title: whole, texts: whole }); } });
  // wysiwyg over a src page of a file that is not markdown opens the file in the code editor in place of its text
  function codeLamp(nodes) {
    var pre = document.querySelector('pre.tkt-src-text'), src = pre && document.querySelector('[data-tkt-src-urn]');
    if (!src || !(ui.easymde && ui.easymde.codeToggle)) return null;
    var urn = src.getAttribute('data-tkt-src-urn');
    var lamp = wysiwygLamp(nodes, { bare: true, apply: function (on) {
      ui.easymde.codeToggle(urn, pre, on).catch(function (err) { ui.toast('Editor: ' + err.message, 'danger', 0); if (lamp._tktOn) lamp._tktSet(false); });
    } });
    pre.addEventListener('tkt-easymde-close', function () { if (lamp._tktOn) lamp._tktSet(false); });
    return lamp;
  }
  // wysiwyg over the page sets every lamp inside it; over a resource's body it starts off with the contents' own lamp under it; over a section it starts as its heading is
  man('ui.wysiwyg', { extends: 'ui.mode', when: function (urn, a, got, at) {
      return !(at && at.page) || ui.pageNodes().some(function (n) { return n.closest('.markdown') || n.querySelector('.markdown, :is(h1, h2, h3, h4, h5, h6)[data-urn]'); });
    }, lamp: function (urn, nodes, at) {
      if (at.page) return codeLamp(nodes) || wysiwygLamp(nodes, { apply: function () {}, bare: true });
      var h = sectionHead(urn), md = !h && cardText(urn);
      if (h) return wysiwygLamp(nodes, { on: h.classList.contains('tkt-wysiwyg') });
      var lamp = wysiwygLamp(nodes, { follows: function () { return [md._tktToc && md._tktToc._tktSwipe]; } });
      // a redrawn body takes the lamp's state again, its sections' own lamps with it
      md.addEventListener('tkt-redrawn', function () { if (lamp._tktOn) lamp._tktSet(true); });
      return lamp;
    } });
  // tufte over the page draws each card's text in two columns; elsewhere it starts as the text it covers already is
  man('ui.tufte', { extends: 'ui.mode', lamp: function (urn, nodes, at) {
      if (!at.page) {
        var now = nodes(), card = !sectionHead(urn);
        return tufteLamp(nodes, { on: now.length > 0 && now.every(function (n) { return n._tktTufte; }), apply: function (on) {
          ui.tufte.two(nodes(), on);
          if (card) standIns(nodes()).forEach(function (t) { ui.tufte.two(t, on); });
        } });
      }
      function texts() { return [].concat.apply([], nodes().map(function (n) { return [].slice.call(n.querySelectorAll('.tkt-card-body > .markdown, [data-tkt-text]')); })).filter(function (md, i, all) { return !md.closest('dialog, [data-tkt-no-modes]') && all.indexOf(md) === i; }); }
      return tufteLamp(nodes, { apply: function (on) { texts().forEach(function (md) { ui.tufte.two(md, on); }); } });
    } });
  // the mode actions that fit the urn, each put as it is drawn: one a manager can draw over the page as a face of the page's lamp, any other, when own asks, as drawn for the urn itself
  ui.modeFaces = function (urn, put, own) {
    return stepActions().then(function (list) {
      return Promise.all(fitting(list, urn).filter(function (a) { return firstTag(a) === 'mode'; }).map(function (a) {
        return ui.actionman.ready(a.ui).then(function (m) {
          if (m.page) return actionButton(a, urn, a.label || a.name, { page: true }).then(function (lamp) { return lamp && [a, modeFace(a, lamp)]; });
          return own ? actionButton(a, urn, a.label || a.name).then(function (b) { return b && [a, b]; }) : null;
        }, function () { return null; });
      }));
    }).then(function (got) { got.filter(Boolean).forEach(function (d) { put(d[1], d[0]); }); });
  };
  // the mode actions that fit the urn, each drawn over what the urn names, a card's text, never the page
  ui.modeLamps = function (urn, put) {
    return stepActions().then(function (list) {
      return Promise.all(fitting(list, urn).filter(function (a) { return firstTag(a) === 'mode'; }).map(function (a) {
        return actionButton(a, urn, a.label || a.name).then(function (b) { return b && [a, b]; }, function () { return null; });
      }));
    }).then(function (got) { got.filter(Boolean).forEach(function (d) { put(d[1], d[0]); }); });
  };
  // a button showing a lamp kept elsewhere: a click is the lamp's, and it is lit, mixed or hidden as the lamp is
  function modeFace(a, lamp) {
    var b = ui.iconButton(a.icon, a.label);
    b.classList.add('tkt-mode-face');
    function show() {
      var state = lamp.getAttribute('aria-pressed');
      b.classList.toggle('tkt-on', state === 'true');
      b.classList.toggle('tkt-mixed', state === 'mixed');
      b.setAttribute('aria-pressed', state || 'false');
      b.hidden = lamp.hidden;
    }
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); lamp.click(); });
    new MutationObserver(show).observe(lamp, { attributes: true, attributeFilter: ['aria-pressed', 'hidden'] });
    show();
    return b;
  }
  // what the urn names, read as ~ reads it, copied once it comes
  man('ui.body', {
    callback: function (urn, a) {
      var label = a.label, text = window.tkt.rpc.call('ui.resolve', { urn: urn }).then(function (r) { return String(r.text); });
      // a pending clipboard item keeps the click's permission while the text is fetched
      var done = window.ClipboardItem && navigator.clipboard && navigator.clipboard.write
        ? navigator.clipboard.write([new ClipboardItem({ 'text/plain': text.then(function (t) { return new Blob([t], { type: 'text/plain' }); }) })]).then(function () { return true; }, function () { return text.then(ui.copy); })
        : text.then(ui.copy);
      done.then(function (ok) { ui.toast(ok ? 'Copied ' + label.replace(/^Clip: /, '').toLowerCase() : 'Could not copy', ok ? 'success' : 'warning', 2000); });
    },
  });
  // fossil's own history page of the resource
  man('ui.history', {
    callback: function (urn, a, el, e) {
      stop(e);
      var u = tkt.urn.parse(urn);
      location.href = HOME + (u.kind === 'wiki' ? '/whistory?name=' + encodeURIComponent(u.id) : '/tkthistory/' + u.id);
    },
  });
  man('ui.clone', { callback: function (urn, a, el, e) { stop(e); wikiClone(HOME, tkt.urn.parse(urn).id); } });
  // the action run here through ui.run once confirmed, the page locked until the browser moves on
  man('ui.run', {
    callback: function (urn, a, b, e) {
      stop(e);
      var u = tkt.urn.parse(urn), at = u.params.at, comment = u.params.comment, field = !at && !comment && u.params.field;
      var what = comment ? 'this comment' : at ? 'the section' : field ? a.what || 'the field ' + field : (u.kind === 'wiki' ? 'wiki page ' : 'ticket ') + u.id;
      var warn = comment ? 'It is shunned: removed for good, and it cannot be brought back.'
        : a.name !== 'delete' ? '' : at ? 'The section and everything under it is removed from the text.'
        : field ? 'The field is emptied, and its history stays in fossil.'
        : u.kind === 'wiki' ? 'It is retired, and its history stays in fossil.' : 'It is shunned: removed for good, and it cannot be brought back.';
      var sure = warn ? ui.dialog({ label: a.label, text: a.label + ' ' + what + '?', warn: warn, go: a.label, danger: true }) : Promise.resolve({});
      return sure.then(function (said) {
        if (!said) return;
        var home = HOME, note = ui.toast(a.label + ' ' + what + '…', 'info', 0);
        locked(true);
        function done() {
          locked(false);
          if (note) note.dismiss();
          ui.toast(a.label + ' ' + what + ': done', 'success', 2000);
          return true;
        }
        return window.tkt.rpc.call('ui.run', { urn: urnAction(u, a.name) }, { error: 'Could not ' + a.name + ' ' + what }).then(function (r) {
          // an emptied field is its caller's to clear from the page
          if (field) return done();
          if (!(at || comment)) return location.replace(home + (a.name === 'delete' ? r.list : r.href));
          return ui.pageWritten(r.anchor).then(done);
        }, function () {
          locked(false);
          if (note) note.dismiss();
        });
      });
    },
  });
  // the session channel of what the urn names; a ticket's section has a channel of its own, any other section is asked about in its page's
  man('ui.chat', {
    callback: function (urn, a, el, e) {
      stop(e);
      var u = tkt.urn.parse(urn), at = u.params.at, of = { kind: u.kind, id: u.id }, session = window.tkt.session;
      if (at && u.kind === 'ticket') of.urn = urn;
      if (session && session.chat) session.chat(of, at && u.kind !== 'ticket' ? '#' + at : undefined);
      else ui.toast(a.label + ' needs the session plugin', 'danger');
    },
  });
  // a jobs plugin job, its job param, started on the ticket the urn names, then its run's page, as its submenu form went
  man('ui.job', {
    callback: function (urn, a, el, e) {
      stop(e);
      var label = a.label, home = HOME, body = new URLSearchParams({ ticket: tkt.urn.parse(urn).id, format: 'json' });
      fetch(home + '/ext/tkt/plugin/jobs/run/' + encodeURIComponent(this.job), { method: 'POST', headers: { Accept: 'application/json' }, body: body }).then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (r) {
          if (res.ok && r.url) location.href = r.url;
          else ui.toast(label + ' did not start' + (r.error ? ': ' + r.error : ''), 'danger');
        });
      }, function () { ui.toast(label + ' did not start', 'danger'); });
    },
  });
  // a bot run on the urn through the session plugin, by its bot, sinks, ask, prompt and rpc params: one button per sink that fits, a flyout when several do
  man('ui.bot', {
    callback: null,
    when: function (urn) { var sinks = fitSinks(urn, this.sinks); return sinks.length ? sinks : null; },
    render: function (urn, a, sinks) {
      var p = { bot: this.bot, ask: this.ask, prompt: this.prompt, rpc: this.rpc, hint: a.hint, icon: a.icon };
      var made = sinkButtons(urn, a.label, p, sinks);
      return made.length > 1 ? ui.flyout(a.label, ui.icon(a.icon), made) : made[0];
    },
  });
  // the sinks of those wanted that fit the urn: only a ticket or wiki page takes a note, and a comment no reply in place; a draft or a log fits any
  function fitSinks(urn, wanted) {
    var u = tkt.urn.parse(urn), comment = u.params.comment, writable = u.kind === 'ticket' || u.kind === 'wiki';
    return (wanted || ['note']).filter(function (s) { return SINKS[s] && (s === 'draft' || s === 'log' || writable) && !(comment && s === 'in-situ'); });
  }
  // a bot's sink buttons for the urn, of its sinks that fit, each sending its reply there
  function botSinks(urn, label, a) { return sinkButtons(urn, label, a, fitSinks(urn, a.sinks)); }
  function sinkButtons(urn, label, a, sinks) {
    return sinks.map(function (s) {
      var b = sinks.length > 1 ? ui.iconButton(SINKS[s].icon, SINKS[s].label) : ui.iconButton(a.icon, label + ': ' + SINKS[s].label);
      if (SINKS[s].tip) b.dataset.tip = SINKS[s].tip;
      b.dataset.sink = s;
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        var session = window.tkt.session;
        if (!session || !session.bot) return ui.toast(label + ' needs the session plugin', 'danger');
        // an action with an ask has its answers said to the bot as the request
        var said = a.ask ? ui.ask({ label: label, text: a.hint, fields: a.ask, go: label }) : Promise.resolve({});
        said.then(function (got) {
          if (!got) return;
          var request = Object.keys(got).map(function (k) { return got[k]; }).join(' ');
          linesOf(urn).then(function (at) { if (at) session.bot(at, a.bot, label + ': ' + SINKS[s].label, s, a.rpc, a.prompt, request); });
        });
      });
      return b;
    });
  }
  // a file's urn, asked to name its lines when the whole file is over the harness's source_lines; null when the asking is dismissed
  function linesOf(urn) {
    if (!/^urn:tkt:src:/.test(urn) || /#L\d/i.test(urn)) return Promise.resolve(urn);
    var rpc = window.tkt.rpc;
    return Promise.all([rpc.call('tkt.config', { path: 'plugins.harness.source_lines' }, { error: false }), rpc.call('ui.resolve', { urn: urn }, { error: false })]).then(function (got) {
      var cap = parseInt(got[0], 10) || 0, n = String(got[1].text).split('\n').length;
      if (!cap || n <= cap) return urn;
      return ui.ask({ label: urn, text: 'This file is ' + n + ' lines, over ' + cap + '. Which lines?', fields: { lines: { label: 'Lines', placeholder: 'L1-L' + cap } } }).then(function (said) {
        var at = said && String(said.lines || '').replace(/^#?L?/i, 'L');
        return at && /^L\d+(-L?\d+)?$/i.test(at) ? urn + '#' + at.replace(/-(\d)/, '-L$1') : null;
      });
    }, function () { return urn; });
  }
  // the manager a page tool's urn names, as urn:tkt:tool:js:<plugin>.<name>; empty for any other
  function jsToolName(urn) { var m = /;tool=js:([\w.-]+)/.exec(String(urn || '')); return m ? m[1] : ''; }
  // where a bot's reply goes, each its menu item
  var SINKS = { draft: { label: 'Draft', icon: 'messages', tip: 'Open in Session' }, note: { label: 'Note', icon: 'message-circle', tip: 'Annotate / Comment' }, 'in-situ': { label: 'In situ', icon: 'replace' }, log: { label: 'Run', icon: 'terminal-2', tip: 'Run as a job; its reply in the job log' } };
  // an action whose ui names no manager the page has: a disabled button saying so, rather than nothing
  function missing(a, label, e) {
    window.console.error(e);
    var b = ui.iconButton('alert-triangle', label);
    b.disabled = true;
    b.title = String(e && e.message || e);
    return b;
  }
  // a urn action drawn by the manager its ui names, as a promise of its element; null when a guard leaves it out
  function actionButton(a, urn, label, at) {
    var act = Object.assign({}, a, { label: label });
    return ui.actionman.ready(a.ui).then(function (m) { return m.draw(urn, act, at); }, function (e) { return missing(a, label, e); }).then(function (b) {
      if (!b) return null;
      b.classList.add('tkt-urn-action-' + a.name);
      if (a.hint && !b.dataset.tip) b.dataset.tip = a.hint;
      b.dataset.tags = [].concat(a.tags || []).join(' ');
      return b;
    });
  }
  // each action drawn for the urn, in order, as a promise of [action, element] pairs, those its guards leave out dropped
  function drawAll(list, urn, label, at) {
    return Promise.all(list.map(function (a) {
      return actionButton(a, urn, label ? label(a) : a.label || a.name, at).then(function (b) { return b && [a, b]; });
    })).then(function (got) { return got.filter(Boolean); });
  }
  // the action urn of the urn tool name done on u with its own params, as Urn.action makes it
  function urnAction(u, name, params) {
    var keep = {};
    Object.keys(u.params || {}).forEach(function (k) { if (['tool', 'n', 'to', 'after', 'before'].indexOf(k) < 0) keep[k] = u.params[k]; });
    return String(new window.tkt.urn.Urn(u.kind, u.id, null, Object.assign(keep, { tool: 'self:' + name }, params || {})));
  }
  Object.assign(_, { GROUPS: GROUPS, HANDLE_TAGS: HANDLE_TAGS, botSinks: botSinks, firstTag: firstTag, fitting: fitting, hasTag: hasTag, inGroups: inGroups, submenuSvg: submenuSvg,HEADS: HEADS, PILCROW: PILCROW, SUBMENU_AT: SUBMENU_AT, TFORM_TAGS: TFORM_TAGS, actionButton: actionButton, actionLabel: actionLabel, labelled: labelled, asked: asked, fieldActions: fieldActions, pageUrn: pageUrn, retitleSection: retitleSection, sectionShown: sectionShown, sectionUrns: sectionUrns, stepActions: stepActions, tformChip: tformChip, ticketShown: ticketShown, urnAction: urnAction, urnActionsMenu: urnActionsMenu, urnFits: urnFits, wikiPage: wikiPage, drawAll: drawAll });
})();
