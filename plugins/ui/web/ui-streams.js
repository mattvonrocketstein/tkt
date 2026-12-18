// ui.js's streamed job output and job chips, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var HOME = _.HOME;
  function cardSpec() { return _.cardSpec.apply(this, arguments); }
  function cardTools() { return _.cardTools.apply(this, arguments); }
  function consoleReady() { return _.consoleReady.apply(this, arguments); }
  function floatIn() { return _.floatIn.apply(this, arguments); }
  var glyphs = _.glyphs;
  var irc = _.irc;
  function jsonChips() { return _.jsonChips.apply(this, arguments); }
  function minFrame() { return _.minFrame.apply(this, arguments); }
  function quakeFrame() { return _.quakeFrame.apply(this, arguments); }
  function setTone() { return _.setTone.apply(this, arguments); }
  function showToast() { return _.showToast.apply(this, arguments); }

  // a floating card for a stream when the page has none of its own; a second stream reuses it
  function streamPopup(label) {
    var pop = document.querySelector('.tkt-stream-pop');
    if (!pop) {
      pop = document.createElement('div');
      pop.className = 'tkt-float tkt-float-accent tkt-stream-pop';
      pop.innerHTML = '<div class="tkt-stream-head"><span class="tkt-stream-dot"></span><span class="tkt-stream-title"></span></div><pre></pre>';
      pop._tktProgress = ui.progress(0, 0, { title: 'Job progress' });
      var close = ui.iconButton('x', 'Close'), head = pop.querySelector('.tkt-stream-head');
      // a click elsewhere on the page folds it down to its header, and a click on the header opens it again
      function outside(e) { if (!pop.contains(e.target) && !e.target.closest('.tkt-job-stream')) pop.classList.add('tkt-stream-collapsed'); }
      function dismiss() {
        if (pop._tktStream && pop._tktStream.readyState !== 3) pop._tktEnd();
        clearTimeout(pop._tktPoll);
        clearTimeout(pop._tktFade);
        document.removeEventListener('pointerdown', outside);
        pop.classList.remove('tkt-float-show');
        setTimeout(function () { pop.remove(); }, 220);
      }
      // once the stream has ended, it fades away after its timeout, held while the pointer is over it
      pop._tktArm = function (ms) {
        pop._tktFadeMs = ms;
        clearTimeout(pop._tktFade);
        if (ms > 0) pop._tktFade = setTimeout(dismiss, ms);
      };
      pop.addEventListener('mouseenter', function () { clearTimeout(pop._tktFade); });
      pop.addEventListener('mouseleave', function () { if (pop._tktFadeMs) pop._tktArm(pop._tktFadeMs); });
      close.addEventListener('click', function (e) { e.stopPropagation(); dismiss(); });
      head.addEventListener('click', function () { pop.classList.remove('tkt-stream-collapsed'); });
      document.addEventListener('pointerdown', outside);
      head.append(pop._tktProgress.el, close);
      document.body.append(pop);
      floatIn(pop);
    }
    clearTimeout(pop._tktPoll);
    pop._tktArm(0);
    pop.classList.remove('tkt-stream-collapsed');
    pop._tktProgress.el.hidden = true;
    setTone(pop, 'info');
    pop.querySelector('.tkt-stream-title').textContent = label;
    return pop;
  }
  // polls a job's json into the popup's bar: a count for a batch, a busy bar otherwise, and the popup's tone when it ends
  function followJob(id, pop) {
    var bar = pop._tktProgress, url = HOME + '/ext/tkt/plugin/jobs/job/' + encodeURIComponent(id) + '.json?tail=0';
    function tick() {
      if (!pop.isConnected) return;
      fetch(url, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (!j || !pop.isConnected) return;
        var counted = j.progress && j.progress.meta.total > 0;
        if (j.running) {
          if (counted) bar.set(j.progress);
          pop._tktPoll = setTimeout(tick, 2000);
          return;
        }
        bar.set({ message: counted ? j.progress.message : j.state, meta: counted ? j.progress.meta : { done: 1, total: 1 } });
        setTone(pop, j.state === 'exit 0' ? 'success' : 'danger');
        // the log's last lines may still be in flight, so the stream ends a moment after the job
        var sock = pop._tktStream;
        setTimeout(function () { if (sock && pop._tktStream === sock) pop._tktEnd(); }, 1500);
      }, function () { pop._tktPoll = setTimeout(tick, 5000); });
    }
    tick();
  }
  // how long a popup lingers once its stream ends, in ms; opts.timeout overrides it per stream, and zero keeps it open
  ui.streamTimeout = 8000;
  // follows a log under .tkt through ui's socket on the hub, into opts.channel of the in-page console, else opts.into (a pre, or a card with one), else a popup
  ui.stream_file = function (path, opts) {
    opts = opts || {};
    var box = opts.into || streamPopup(opts.label || path), pre = null;
    if (!opts.channel) pre = box.tagName === 'PRE' ? box : box.querySelector('pre') || box.appendChild(document.createElement('pre'));
    if (box._tktStream) box._tktStream.close();
    return ui.hub().then(function (mux) {
      var sock = mux.open('ui', path), fresh = true, recent = [], replay = null;
      box._tktStream = sock;
      box.classList.add('tkt-streaming');
      var bar = box._tktProgress;
      if (bar) { bar.el.hidden = false; bar.busy('streaming'); }
      // in a channel, a run of log lines and their tracebacks goes as one fenced turn once the stream pauses
      var run = [], flushing = null, fenced = null, prose = [];
      function flush() {
        clearTimeout(flushing);
        // a run of plain lines, as an answer's markdown, goes as one turn so it renders whole
        var said = prose.join('\n').replace(/^\s*\n|\s+$/g, '');
        if (said && window.tktConsole) window.tktConsole.say(opts.channel, said);
        prose = [];
        if (run.length && window.tktConsole) window.tktConsole.say(opts.channel, ui.logFence(run));
        run = [];
        if (fenced && window.tktConsole) window.tktConsole.say(opts.channel, fenced.join('\n'));
        fenced = null;
      }
      function line(text) {
        if (opts.channel) {
          // a fenced block's lines go as one turn, so the console draws it as markdown
          if (fenced && ui.LOG_LINE.test(text)) { fenced.push(fenced[0].trim().slice(0, 3)); flush(); }
          else if (fenced) {
            var shut = /^(\s*(```|~~~))(.*)$/.exec(text);
            if (!shut || shut[2] !== fenced[0].trim().slice(0, 3) || /^[\w-]+$/.test(shut[3])) { fenced.push(text); return; }
            fenced.push(shut[1]);
            flush();
            if (!shut[3].trim()) return;
            text = shut[3];
          }
          var said = ui.logLine(text, run.length);
          // an event's line goes alone
          if (said.kind === 'event') { flush(); if (window.tktConsole) window.tktConsole.say(opts.channel, text); return; }
          if (/^\s*(```|~~~)[\w-]*\s*$/.test(text)) { flush(); fenced = [text]; return; }
          if (said.kind === 'log') run.push(said.text);
          else {
            if (run.length) flush();
            prose.push(text);
          }
          clearTimeout(flushing);
          flushing = setTimeout(flush, 150);
          return;
        }
        if (fresh) { pre.textContent = ''; fresh = false; }
        var end = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 4;
        // an event the drawn one before it takes in, past blank lines, adds nothing of its own
        var last = pre.lastChild, at = ui.logLine(text, last && last.tagName === 'CODE'), event = at.event, tail = event && pre.lastElementChild;
        for (var after = tail && tail.nextSibling; after; after = after.nextSibling) if (after.textContent.trim()) tail = null;
        var joined = tail && tail.matches('.tkt-tool-call') && ui.joinEvent(tail, event), drawn = !joined && ui.drawEvent(event);
        if (joined || drawn) { if (drawn) pre.append(drawn, '\n'); }
        else if (at.more) {
          // the record's own text is kept, since a chip drawn in it reads shorter than what it stands for
          last.textContent = last._tktLog = (last._tktLog || last.textContent) + at.text + '\n';
          ui.highlightLog(last);
        } else if (at.kind === 'log') {
          var code = document.createElement('code');
          code.textContent = code._tktLog = at.text + '\n';
          pre.append(code);
          ui.highlightLog(code);
        } else pre.append(text + '\n');
        if (pre.childNodes.length > 5000) pre.removeChild(pre.firstChild);
        if (end) pre.scrollTop = pre.scrollHeight;
      }
      // after a reconnect the server sends its last lines again, so those already shown are skipped
      sock.onmessage = function (e) {
        if (replay) {
          if (replay.at < 0) replay.at = replay.lines.indexOf(e.data);
          if (replay.at >= 0 && replay.lines[replay.at] === e.data) { if (++replay.at >= replay.lines.length) replay = null; return; }
          replay = null;
        }
        recent.push(e.data);
        if (recent.length > 200) recent.shift();
        line(e.data);
      };
      sock.onerror = function (e) { ui.toast(e.message, 'error'); };
      // the mux fires no close for a socket the page shuts, so a local end runs the same steps itself
      function ended() {
        if (opts.channel) flush();
        if (opts.ended) opts.ended();
        box.classList.remove('tkt-streaming');
        if (bar && bar.el.classList.contains('tkt-progress-busy')) bar.set({ message: 'ended', meta: { done: 1, total: 1 } });
        if (box._tktArm) box._tktArm(opts.timeout != null ? opts.timeout : ui.streamTimeout);
      }
      sock.onclose = function (e) {
        if (e.reconnecting) replay = { lines: recent.slice(), at: -1 }; else ended();
      };
      box._tktEnd = function () { sock.close(); ended(); };
      return sock;
    }, function (err) { ui.toast('Could not stream ' + path + ': ' + err.message, 'error'); throw err; });
  };
  // a log under .tkt as a quake console of its own read-only channel, in opts.into (a card) or a modal; a job's log is followed to its outcome, and a later call into the same card follows there
  var ACTIONS = HOME + '/ext/tkt/plugin/jobs';
  irc.console.log_stream = function (path, opts) {
    opts = opts || {};
    var job = opts.job || (/^jobs\/([^/]+)\/log$/.exec(path) || [])[1];
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    if (into && into._tktLog) return into._tktLog.then(function (c) { c.follow(path, job); return c; });
    var channel = '#' + path.replace(/^jobs\/([^/]+)\/log$/, 'job-$1').replace(/\.log$/, '').replace(/[^\w.-]/g, '-');
    var given = Object.assign({ channel: channel, key: 'tkt-log-' + channel.slice(1), title: opts.label || path, composer: 'none', topic: false,
                                handle: function () { return 'this log is read-only'; }, as: 'log', keep: 5000 }, opts, { into: into });
    var made = consoleReady().then(function (con) {
      con.channel(given.channel, given.handle, { nick: given.as, keep: given.keep });
      var shown = into ? irc.console.quake.card(given)
        : irc.console.modal(Object.assign({ dialogClass: 'tkt-quake-modal', frameClass: 'tkt-quake-frame' }, given)).then(function (c) { return quakeFrame(minFrame(c, given), given); });
      return shown.then(function (c) { if (c.frame) c.frame.classList.add('tkt-log-frame'); return logRuns(c, con, given); });
    });
    if (into) into._tktLog = made;
    return made.then(function (c) { c.follow(path, job); return c; });
  };
  // a log console's runs: each follow streams one log into the channel, a newer run silencing an older one
  function logRuns(c, con, given) {
    var card = c.card || (c.dialog && c.dialog.card), run = 0, sink = null, poller = null;
    var label = card && card.querySelector(':scope > .tkt-card-label');
    var meta = label && (label.querySelector('.tkt-card-meta') || ui.cardBar(label).lhs.appendChild(Object.assign(document.createElement('span'), { className: 'tkt-card-meta' })));
    // the job's compact chip from what the server drew in the header, else a plain link
    var drawn = meta && meta.querySelector('[data-job]'), chipped = drawn && JSON.parse(drawn.getAttribute('data-job'));
    function jobLink(id, state, more) {
      if (chipped && chipped.id === id) return ui.job(Object.assign({}, chipped, state ? { state: state } : {}, more || {}));
      return Object.assign(document.createElement('a'), { href: ACTIONS + '/job/' + encodeURIComponent(id), textContent: 'job ' + id });
    }
    // the title's status, pulsing slowly while live, and the card's edge and the frame's side edge in the state's tone
    function status(parts, state) {
      if (meta) { meta.replaceChildren.apply(meta, parts); meta.classList.toggle('tkt-log-live', state === 'running'); }
      if (card) { card.classList.remove('tkt-log-running', 'tkt-log-ok', 'tkt-log-failed'); if (state) card.classList.add('tkt-log-' + state); }
      if (c.onState) return c.onState(state || '');
      c.frame._tktLogState = state || '';
      edge();
    }
    function edge() {
      var doc;
      try { doc = c.frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement) return;
      doc.documentElement.setAttribute('data-tkt-logview', '');
      // a job that asked an agent is an agent-transcript, which extends the base-transcript every log is
      doc.documentElement.setAttribute('data-tkt-transcript', c.frame._tktTranscript || 'base');
      if (c.frame._tktLogState) doc.documentElement.setAttribute('data-tkt-log', c.frame._tktLogState); else doc.documentElement.removeAttribute('data-tkt-log');
    }
    c.frame.addEventListener('load', edge);
    function stop() {
      clearInterval(ticker);
      if (sink && sink._tktEnd) sink._tktEnd();
      if (poller) poller.stop();
      poller = null;
    }
    c.stop = stop;
    // the run's elapsed time, ticking each second from the job's start while it runs
    var clock = document.createElement('span'), ticker = null;
    clock.className = 'tkt-log-clock';
    function since(secs) {
      secs = Math.max(0, Math.round(secs));
      var h = Math.floor(secs / 3600), m = Math.floor(secs % 3600 / 60), s = secs % 60, pad = function (v) { return (v < 10 ? '0' : '') + v; };
      return h ? h + 'h ' + pad(m) + 'm' : m ? m + 'm ' + pad(s) + 's' : s + 's';
    }
    function tick(started) {
      clearInterval(ticker);
      var t0 = started ? started * 1000 : Date.now();
      function show() { clock.textContent = since((Date.now() - t0) / 1000); }
      show();
      ticker = setInterval(show, 1000);
    }
    c.follow = function (path, id) {
      var mine = ++run;
      stop();
      if (mine > 1) con.say(given.channel, '--- ' + (id ? 'job ' + id : path) + ' ---');
      var here = sink = document.createElement('div');
      // a card the server drew already finished keeps its status until the job's json says the same
      var settled = mine === 1 && card && /\btkt-log-(ok|failed)\b/.test(card.className);
      if (!settled) {
        tick(null);
        var own = id && chipped && chipped.id === id;
        status(own && !given.onJob ? [jobLink(id, 'running', { took: clock, lines: null })] : id && !given.onJob ? ['streaming… · ', clock, ' · ', jobLink(id, 'running')] : given.onJob ? [clock] : ['streaming… · ', clock], 'running');
      }
      ui.stream_file(path + (given.whole ? ';all' : ''), { channel: given.channel, into: here, ended: function () { if (mine === run && !id) { clearInterval(ticker); status(['finished · ', clock]); } } }).catch(function () {});
      c.frame._tktTranscript = 'base';
      edge();
      if (!id) { c.done = Promise.resolve(null); return c.done; }
      var timed = false;
      poller = ui.poll(ACTIONS + '/job/' + encodeURIComponent(id) + '.json?tail=0', function (j) {
        if (!timed && mine === run && j && j.started) { timed = true; tick(j.started); }
        if (mine === run && j && j.agent && c.frame._tktTranscript !== 'agent') { c.frame._tktTranscript = 'agent'; edge(); }
        if (mine === run && j && given.onJob) given.onJob(j);
      }, { interval: 700 });
      c.done = poller.done.then(function (info) {
        info = info || {};
        if (mine !== run) return info;
        var ok = info.exit === 0 && !(info.verdict && info.verdict.word === 'failed'), n = info.lines;
        clearInterval(ticker);
        if (info.started && info.finished) clock.textContent = since(info.finished - info.started);
        // the log's last lines may still be in flight, so the stream ends a moment after the job
        setTimeout(function () { if (here._tktEnd) here._tktEnd(); }, 400);
        // past the 200 lines the stream starts from, the whole log is a page of its own
        var full = n > 200 && !given.whole ? ACTIONS + '/job/' + encodeURIComponent(id) + '?full=1' : null, parts;
        if (chipped && chipped.id === id && !given.onJob) {
          var secs = info.started && info.finished ? info.finished - info.started : null;
          parts = [jobLink(id, info.state, { took: clock.textContent, secs: secs, lines: n, linesHref: full })];
        } else {
          parts = [(ok ? 'exit 0' : 'failed (' + (info.state || '?') + ')') + (n == null ? '' : ' · ' + n + ' line' + (n === 1 ? '' : 's')) + ' · ', clock];
          if (!given.onJob) parts.push(' · ', jobLink(id, info.state));
          if (full) parts.push(' · ', Object.assign(document.createElement('a'), { href: full, textContent: 'full log' }));
        }
        status(parts, ok ? 'ok' : 'failed');
        if (given.onEnd) given.onEnd(info, id);
        return info;
      });
      return c.done;
    };
    // a restart, from the icon or a caller: callback_restart may answer with the new job, or its id, which then streams here in place
    c.restart = function () {
      if (!given.callback_restart) return Promise.resolve(null);
      var mine = run;
      status(['starting'], 'running');
      return Promise.resolve().then(function () { return given.callback_restart(given.channel); }).then(function (res) {
        var id = res && (typeof res === 'string' ? res : res.job);
        if (mine !== run) return res;
        if (id) c.follow('jobs/' + id + '/log', id); else status(['restart sent']);
        return res;
      }, function (e) {
        if (mine === run) status(['did not start: ' + (e && e.message || e)], 'failed');
      });
    };
    if (given.callback_restart) {
      var tip = given.restart_title || 'Run again';
      channelAction(c.frame, given.channel, 'refresh', tip, function () { c.restart(); });
      // the same restart as a tool in the card's title
      if (label && !label.querySelector('.tkt-log-restart')) {
        var tools = cardTools(label);
        var b = ui.iconButton('refresh', tip);
        b.classList.add('tkt-log-restart');
        b.addEventListener('click', function (e) { e.preventDefault(); c.restart(); });
        tools.prepend(b);
      }
    }
    return c;
  }
  // an icon button on a channel's row in gamja's channel list, put back each time gamja draws the list again
  function channelAction(frame, channel, icon, title, fn) {
    function place() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.body) return;
      [].forEach.call(doc.querySelectorAll('#buffer-list li.type-channel > a'), function (a) {
        if (a.textContent.trim() !== channel || a.querySelector('.tkt-notebook-act')) return;
        var b = ui.iconButton(icon, title);
        b.classList.add('tkt-notebook-act');
        b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); fn(channel); });
        a.append(b);
      });
      if (!doc.tktChannelActs) {
        doc.tktChannelActs = true;
        new doc.defaultView.MutationObserver(place).observe(doc.body, { childList: true, subtree: true });
      }
    }
    frame.addEventListener('load', place);
    place();
  }
  // a live tail of a log file on the server, in a modal
  ui.log_tail = function (path) { return irc.console.log_stream(path, { label: path }); };
  // a read-only console in a toast, fed by a log path, an irc channel, a socket's lines, a function given say, or the caller through say, follow and end; the timer waits for the outcome, which sets the variant
  var toastSerial = 0, shared = null;
  function toastChannel(label) {
    var slug = String(label || '').toLowerCase().replace(/[^\w.-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 24);
    return '#' + (slug || 'toast') + '-' + (++toastSerial);
  }
  // a log record at warning level or worse, as the console draws them
  var WARNED = /^\S*\d\dT[\d:.]+Z?\s+(WARN|WARNING|ERROR|CRITICAL)\b/m;
  // a readout keeps no blank lines at its ends, and at most one in a row inside; one that opens as a log is drawn as one
  function tidy(text) {
    text = String(text).replace(/\r\n?/g, '\n').replace(/^(?:[ \t]*\n)+/, '').replace(/\n(?:[ \t]*\n){2,}/g, '\n\n').replace(/\s+$/, '');
    var lines = text.split('\n');
    if (ui.logLine(lines[0]).kind !== 'log') return text;
    return ui.logFence(lines.map(function (l) { return ui.logLine(l, true).text; }));
  }
  // the shared toast stays while any of its channels still runs, and once none does it goes as its own channel's end said
  function hostCheck(host) {
    var live = !host.ended || Object.keys(host.tabs).some(function (n) { return !host.tabs[n].ended || host.tabs[n].task; });
    // once all is ended it times out, twice as slowly when a warning was logged or an outcome was one
    if (live) host.t.hold(); else if (host.stay !== undefined) host.t.release(host.stay ? 0 : undefined, host.warned ? 2 : 1);
    host.t.console.then(function (c) {
      if (!host.rejoins) {
        host.rejoins = true;
        c.frame.addEventListener('load', function () { Object.keys(host.tabs).forEach(function (n) { joinBeside(host, n); }); });
      }
      var doc;
      try { doc = c.frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement) return;
      doc.documentElement.toggleAttribute('data-tkt-tabs', Object.keys(host.tabs).length > 0);
      host.show();
      // a part leaves gamja on its server buffer, which a toast hides, so the first channel left takes its place
      if (doc.tktTabWatch || !doc.body) return;
      doc.tktTabWatch = new doc.defaultView.MutationObserver(function () {
        var next = doc.querySelector('#buffer-list li.type-server.active ~ li.type-channel > a');
        if (next) next.click(); else host.show();
      });
      doc.tktTabWatch.observe(doc.body, { subtree: true, attributes: true, attributeFilter: ['class'], childList: true });
    }, function () {});
  }
  // joins a tab's channel in the shared toast's frame, retrying until that frame's socket is in one of the toast's channels
  function joinBeside(host, name) {
    return consoleReady().then(function (con) {
      return new Promise(function (ok) {
        var tries = 0;
        (function again() {
          if (con.join(name, [host.name].concat(Object.keys(host.tabs))) || ++tries > 50) ok();
          else setTimeout(again, 100);
        })();
      });
    }).then(function () { hostCheck(host); });
  }
  function isTask(opts) { return !!opts.task; }
  // a channel's tab brought to the front of a toast's frame, once gamja has drawn it
  function front(frame, name, tries) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    var a = doc && [].filter.call(doc.querySelectorAll('#buffer-list li > a'), function (x) { return decodeURIComponent(x.getAttribute('href') || '').replace(/^irc:\/\/\//, '').replace(/,isuser$/, '') === name; })[0];
    if (a) a.click(); else if ((tries || 0) < 30) setTimeout(function () { front(frame, name, (tries || 0) + 1); }, 100);
  }
  // an Escape pressed inside a frame, after each of its loads, is heard again by the document around it
  function escapeOut(frame, outer) {
    function hook() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || doc.tktEscapeOut) return;
      doc.tktEscapeOut = true;
      doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !e.defaultPrevented) outer.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); });
    }
    frame.addEventListener('load', hook);
    hook();
  }
  ui.job.escapeOut = escapeOut;
  // a console toast while another is up: a channel of its own, joined as a tab in that toast's frame; a task opens the toast again, wide
  function tabToast(source, opts) {
    var host = shared, name = toastChannel(opts.label), path = typeof source === 'string' ? source : null;
    if (isTask(opts)) { host.t.el.classList.add('tkt-toast-task'); host.t.minimize(false); }
    var settle, unfeed = null, abort = new AbortController(), stopped = false;
    if (opts.key && host.keyed[opts.key]) host.keyed[opts.key].dismiss();
    var tab = { el: host.t.el, signal: abort.signal, ended: false, task: isTask(opts), done: new Promise(function (ok) { settle = ok; }) };
    var rec = host.recs[name] = { label: opts.label || (path ? String(path) : name), variant: null, state: '', retry: null,
                                  known: { id: opts.job, state: 'running', model: opts.model, agent: opts.agent, action: opts.action, plugin: opts.plugin, on: opts.on, target: opts.target, answered: '', usage: null } };
    // the tab's head chip follows its job's json, as the toast's own channel does
    function onJob(j) {
      var was = JSON.stringify(rec.known);
      Object.keys(rec.known).forEach(function (k) { if (j[k]) rec.known[k] = j[k]; });
      if (JSON.stringify(rec.known) !== was && host.front === name) { host.front = null; host.show(); }
      else if (rec.known.id && host.show) host.show();
    }
    host.tabs[name] = tab;
    if (opts.key) host.keyed[opts.key] = tab;
    function stop() {
      if (stopped) return;
      stopped = true;
      clearTimeout(ceiling);
      if (unfeed) unfeed();
      abort.abort();
      ready.then(function (r) { if (r.c.stop) r.c.stop(); }, function () {});
    }
    var ready = consoleReady().then(function (con) {
      con.channel(name, function () { return 'this toast is read-only'; }, { nick: 'log', keep: 5000, topic: opts.label || '', onPart: function () { tab.dismiss(); } });
      return host.t.console.then(function (c) {
        var mine = { frame: c.frame, onState: function (s) { rec.state = s; host.show(); } };
        return joinBeside(host, name).then(function () {
          if (isTask(opts)) front(c.frame, name);
          return { con: con, c: logRuns(mine, con, { channel: name, onJob: onJob, whole: true }) };
        });
      });
    });
    tab.console = ready.then(function (r) { return r.c; });
    tab.known = function (j) { onJob(j || {}); return tab; };
    tab.say = function (text) {
      text = tidy(text);
      if (WARNED.test(text)) host.warned = true;
      if (text) ready.then(function (r) { if (!stopped) r.con.say(name, text); });
      return tab;
    };
    tab.follow = function (p) { return ready.then(function (r) { return r.c.follow(p, (/^jobs\/([^/]+)\/log$/.exec(p) || [])[1]); }); };
    tab.end = function (outcome, stay) {
      if (tab.ended) return tab;
      tab.ended = true;
      clearTimeout(ceiling);
      var v = outcomeVariant(outcome);
      if (v) rec.variant = v;
      if (v === 'warning') host.warned = true;
      if (v) tab.say(ui.log('ui.toast')[v === 'danger' ? 'error' : v === 'warning' ? 'warn' : 'info']((opts.label || 'run') + ': ' + (v === 'success' ? 'finished' : v === 'danger' ? 'failed' : v)));
      settle(outcome);
      if (!stay && !isTask(opts)) setTimeout(function () { if (host.tabs[name] === tab) tab.dismiss(); }, ui.streamTimeout);
      hostCheck(host);
      return tab;
    };
    tab.dismiss = function () {
      stop();
      if (!tab.ended) { tab.ended = true; settle(false); }
      if (host.tabs[name] !== tab) return;
      delete host.tabs[name];
      delete host.recs[name];
      if (opts.key && host.keyed[opts.key] === tab) delete host.keyed[opts.key];
      // gamja keeps a buffer the server parted, so its own leave button closes the tab where there is one
      ready.then(function (r) {
        var doc = null;
        try { doc = host.frame && host.frame.contentDocument; } catch (e) { /* frame gone */ }
        var leave = doc && doc.querySelector('#buffer-list button[title="Leave ' + CSS.escape(name) + '"]');
        if (leave) leave.click(); else r.con.part(name);
      }, function () {});
      hostCheck(host);
    };
    tab.minimize = function (on) { host.t.minimize(on); return tab; };
    tab.release = function () { return tab; };
    tab.preamble = function () { return tab; };
    tab.offerRetry = function (go, title) {
      if (!rec.retry) rec.retry = { go: go, title: title, close: tab.dismiss };
      host.show();
      return tab;
    };
    var ceilingMs = opts.ceiling != null ? opts.ceiling : 120000;
    var ceiling = ceilingMs > 0 ? setTimeout(function () {
      if (tab.ended) return;
      tab.say(ui.log('ui.toast').warn('still running after ' + Math.round(ceilingMs / 1000) + 's; follow it from the job link'));
      tab.end('warning');
      ready.then(function (r) { if (r.c.stop) r.c.stop(); }, function () {});
    }, ceilingMs) : null;
    if (path) tab.follow(path).then(tab.end, function () { tab.end(false); });
    else if (typeof source === 'function') Promise.resolve().then(function () { return source(tab.say, tab); }).then(tab.end, function (e) { tab.say(e && e.message || e); tab.end(false); });
    else if (source && typeof source === 'object' && (source.addEventListener || 'onmessage' in source)) unfeed = feed(source, tab);
    return tab;
  }
  // a console's side holding the trace of the job in front, one per job its tabs follow, opened 40% wide once a job's id is known
  ui.job.traceSide = function (id) {
    var at = null, job = id || null, opened = false;
    function mount() {
      if (!at || !job) return;
      var all = [].slice.call(at.sec.querySelectorAll('iframe.tkt-side-trace')), f = all.filter(function (x) { return x.dataset.job === job; })[0];
      all.forEach(function (x) { x.hidden = x !== f; });
      if (f) return;
      f = at.doc.createElement('iframe');
      f.className = 'tkt-side-trace';
      f.dataset.job = job;
      f.title = 'Trace of job ' + job;
      // unseen until its page says its card is drawn, or a while has passed, the side naming the trace meanwhile
      var win = at.doc.defaultView;
      function shown() { f.classList.remove('is-loading'); win.removeEventListener('message', said); }
      function said(e) { if (e.source === f.contentWindow && e.data && e.data.tkt === 'frame-ready') shown(); }
      f.classList.add('is-loading');
      at.sec.dataset.wait = 'Trace: job ' + job;
      win.addEventListener('message', said);
      win.setTimeout(shown, 10000);
      f.src = ACTIONS + '/job/' + encodeURIComponent(job) + '/trace';
      // its chips drag out onto the page's drops, as the console's own do
      f.addEventListener('load', function () { if (ui.urnDragFrom && f.contentDocument) ui.urnDragFrom(f.contentDocument); });
      at.sec.append(f);
      ui.job.escapeOut(f, at.doc);
      if (opened) return;
      opened = true;
      var toast = at.doc.defaultView.frameElement && at.doc.defaultView.frameElement.closest('.tkt-toast-console');
      if (toast) toast.style.width = '';
      at.doc.defaultView.setTimeout(function () { at.doc.documentElement.style.setProperty('--tkt-lhs', '40%'); });
    }
    function side(sec, doc) { at = { sec: sec, doc: doc }; opened = false; mount(); }
    side.trace = true;
    side.job = function (j) { if (j && !job) { job = j; mount(); } };
    side.show = function (j) { if (j && j !== job) { job = j; mount(); } };
    return side;
  };
  // the harness's mchat script, loaded once on a page that lacks it
  var mchatLoaded = null;
  function mchatReady() {
    var h = window.tkt.harness;
    if (h && h.mchat) return Promise.resolve(h.mchat);
    if (!mchatLoaded) mchatLoaded = new Promise(function (ok, no) {
      var s = document.createElement('script');
      s.src = HOME + '/ext/tkt/plugin/harness/mchat/mchat.js';
      s.onload = function () { ok(window.tkt.harness.mchat); };
      s.onerror = function () { mchatLoaded = null; no(new Error('mchat is not available')); };
      document.head.append(s);
    });
    return mchatLoaded;
  }
  // the handle's New submenu: Models and Agents, each an mchat opened as a tab of this toast's console
  function newMchats(host) {
    function entry(icon, title, urn) {
      var b = ui.iconButton(icon, title);
      b.addEventListener('click', function (e) {
        e.preventDefault();
        mchatReady().then(function (m) { return m.begin(urn); }).then(function (name) {
          return consoleReady().then(function (con) {
            con.query(name, 'mchat: open', [host.name].concat(Object.keys(host.tabs)));
            return host.t.console;
          }).then(function (c) { host.t.minimize(false); front(c.frame, name); });
        }).catch(function (err) { ui.toast(String(err && err.message || err), 'warning'); });
      });
      return b;
    }
    function fill(sub, rows) {
      var list = sub.querySelector(':scope > .tkt-urn-actions-submenu');
      rows.forEach(function (it) { it.tabIndex = -1; it.setAttribute('role', 'menuitem'); _.labelled(it, it.title); list.append(it); });
    }
    var models = ui.flyout('Models', ui.icon('message-chatbot'), []), agents = ui.flyout('Agents', ui.icon('robot'), []);
    var made = ui.flyout('New', ui.icon('square-dashed-plus'), [models, agents]);
    function rows(kind) {
      return fetch(HOME + '/ext/tkt/plugin/harness/' + kind + '?format=json', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
        .then(function (r) { return r.ok ? r.json() : {}; }).then(function (d) { return d[kind] || []; }, function () { return []; });
    }
    rows('models').then(function (rs) { fill(models, rs.map(function (r) { return entry('message-chatbot', r.id, r.urn); })); });
    rows('agents').then(function (rs) { fill(agents, rs.filter(function (r) { return r.mchat; }).map(function (r) { return entry('robot', r.name, r.mchat); })); });
    return made;
  }
  irc.console.toast = function (source, config, duration) {
    var opts = typeof config === 'string' ? { variant: config } : Object.assign({}, config);
    if (duration != null) opts.duration = duration;
    var ircChannel = typeof source === 'string' && /^#/.test(source);
    if (!ircChannel && shared && !opts.alone) return tabToast(source, opts);
    var path = typeof source === 'string' && !ircChannel ? source : null;
    var name = ircChannel ? source : toastChannel(opts.label);
    var card = ui.card(cardSpec({ label: opts.label, title: opts.title || source && String(path || source) || 'Console' }));
    card.classList.add('tkt-log-toast');
    var t = showToast(card, { variant: opts.variant || 'info', duration: opts.duration != null ? opts.duration : ui.streamTimeout,
                              position: opts.position, key: opts.key, hold: !ircChannel, onDismiss: function () {
                                stopAll();
                                document.removeEventListener('keydown', host.escape);
                                if (modal) modal.remove();
                                if (shared !== host) return;
                                shared = null;
                                Object.keys(host.tabs).forEach(function (n) { host.tabs[n].dismiss(); });
                              } });
    var host = { t: t, name: name, tabs: {}, keyed: {}, recs: {}, ended: false, stay: undefined };
    if (!ircChannel) shared = host;
    if (opts.height != null) card.style.setProperty('--tkt-toast-h', typeof opts.height === 'number' ? opts.height + 'px' : opts.height);
    // the card is the toast: its title row takes the toast's icon and close button
    var label = card.querySelector(':scope > .tkt-card-label'), mark = t.el.querySelector(':scope > .tkt-toast-icon');
    var tools = cardTools(label), handle = ui.cardBar(label).handle;
    t.el.classList.add('tkt-toast-console');
    // a task, a job action's run as its caller says, opens wide; Escape folds a task or a tool to its head
    if (isTask(opts)) t.el.classList.add('tkt-toast-task');
    host.escape = function (e) { if (e.key === 'Escape' && !e.defaultPrevented && !t.el.classList.contains('tkt-toast-min')) t.minimize(true); };
    document.addEventListener('keydown', host.escape);
    Promise.resolve().then(function () { t.console.then(function (c) { if (c.frame) escapeOut(c.frame, document); }, function () {}); });
    mark.classList.add('tkt-card-icon');
    var had = handle.querySelector(':scope > .tkt-card-icon');
    if (had) had.replaceWith(mark); else handle.prepend(mark);
    // the icon is the handle of a menu holding the permalink, disabled until a job gives it a page
    ui.cardPermalink(card, { menu: true, href: false });
    var menuList = handle.querySelector(':scope > .tkt-card-iconmenu > .tkt-card-iconmenu-list');
    var clip = ui.iconButton('clipboard', 'Clip: Log Stream');
    clip.classList.add('tkt-card-clip', 'tkt-card-clip-log');
    clip.setAttribute('role', 'menuitem');
    clip.setAttribute('data-tkt-menu-name', 'Clip: Log Stream');
    clip.addEventListener('click', function (e) {
      e.preventDefault();
      t.console.then(function (c) { return ui.copy(readout(c.frame)); }).then(function (ok) {
        ui.toast(ok ? 'Copied log stream' : 'Could not copy', ok ? 'success' : 'warning', 2000);
      });
    });
    menuList.append(clip);
    // a view mode's lamp, off unless the viewer turned it on, kept per viewer: lit, its class is on the frame's body, or off when inverse
    function lamp(icon, title, key, cls, inverse) {
      var b = ui.iconButton(icon, _.GROUPS.mode.prefix + title), was = null;
      b.classList.add('tkt-mode-lamp');
      b.setAttribute('role', 'menuitem');
      b.tabIndex = -1;
      _.labelled(b, title);
      function set(on) {
        b.classList.toggle('tkt-on', on);
        b.setAttribute('aria-pressed', String(on));
        t.console.then(function (c) {
          if (!c.frame) return;
          c.frame.classList.toggle(cls, inverse ? !on : on);
          var doc = c.frame.contentDocument;
          if (doc && doc.body) doc.body.classList.toggle(cls, inverse ? !on : on);
        }, function () {});
      }
      b.addEventListener('click', function (e) {
        e.preventDefault();
        var on = b.getAttribute('aria-pressed') !== 'true';
        try { localStorage.setItem('tkt-console-' + key, on ? '1' : '0'); } catch (err) { /* storage refused */ }
        set(on);
      });
      try { was = localStorage.getItem('tkt-console-' + key); } catch (e) { /* storage refused */ }
      Promise.resolve().then(function () { set(was === '1'); });
      return b;
    }
    Promise.resolve().then(function () { t.console.then(function (c) { if (c.frame) c.frame.classList.add('tkt-toast-frame'); }, function () {}); });
    var times = lamp('clock', 'Timestamps', 'times', 'tkt-log-notimes', true);
    var raw = lamp('brush', 'Raw', 'raw', 'tkt-log-raw', false);
    // the lamps sit under the handle's view mode submenu, which the tools show again as an icon
    var modes = ui.flyout(_.GROUPS.mode.label, ui.icon(_.GROUPS.mode.icon), [raw, times]);
    modes.classList.add('tkt-card-sub', 'tkt-card-mode');
    _.leadBuiltin(menuList, modes);
    menuList.append(newMchats(host));
    // its geometry: a corner card, a column docked right, or a strip docked along the bottom, each resized from its inner edge
    var mode = 'corner', w = 0, h = 0, home = null, grip = document.createElement('span'), modal = null, popper = null;
    grip.className = 'tkt-toast-grip';
    t.el.append(grip);
    function place(m) {
      var held = m === 'centered' || m === 'minimap';
      if (m !== 'corner' && !home) home = t.el.parentNode;
      if (held) {
        if (!modal) {
          modal = ui.modal('tkt-toast-modal');
          popper = ui.modal.pops(modal, { title: opts.label || 'Console', icon: 'terminal-2' });
          modal.addEventListener('close', function () { if (mode === 'centered' || mode === 'minimap') place('corner'); });
          // the readout's frame takes the keys, so its Escape closes the modal too, after each reload of the frame
          t.console.then(function (c) {
            function hook() {
              var doc = c.frame && c.frame.contentDocument;
              if (!doc || doc.tktEscHook) return;
              doc.tktEscHook = true;
              doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && mode === 'centered' && modal.open) modal.close(); });
            }
            hook();
            if (c.frame) c.frame.addEventListener('load', hook);
          }, function () {});
        }
        modal.append(t.el);
        popper.pop(m === 'minimap');
        if (!modal.open) popper.open();
      } else {
        if (m !== 'corner' && t.el.parentNode !== document.body) document.body.append(t.el);
        if (m === 'corner' && home) { if (home.isConnected) home.append(t.el); home = null; }
        if (modal && modal.open) { mode = m; modal.close(); }
      }
      mode = m;
      t.el.classList.toggle('tkt-toast-dock-right', m === 'right');
      t.el.classList.toggle('tkt-toast-dock-bottom', m === 'bottom');
      t.el.classList.toggle('tkt-toast-dock-centered', held);
      t.el.style.width = w && m !== 'bottom' && !held ? w + 'px' : '';
      t.el.style.minWidth = w && m !== 'bottom' && !held ? '0' : '';
      t.el.style.maxWidth = w && m !== 'bottom' && !held ? 'none' : '';
      t.el.classList.toggle('tkt-toast-sized', !!h && m !== 'right' && !held);
      if (h) t.el.style.setProperty('--tkt-toast-h', h + 'px');
      t.el.style.setProperty('--tkt-toast-head', label.offsetHeight + 'px');
      docks.set(m);
      if (m !== 'corner') t.minimize(false);
    }
    var PLACES = [['corner', 'box-align-bottom-right', 'Dock: Corner'], ['right', 'box-align-right', 'Dock: Right'],
                  ['bottom', 'box-align-bottom', 'Dock: Bottom'], ['centered', 'box-align-center', 'Dock: Centered'],
                  ['minimap', 'picture-in-picture', 'Dock: Minimap']];
    var docks = ui.iconmenu(PLACES, mode, place, 'Dock');
    docks.button.classList.add('tkt-toast-place');
    var fold = ui.iconButton('chevron-down', 'Collapse');
    fold.classList.add('tkt-toast-place');
    fold.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); t.minimize(!t.el.classList.contains('tkt-toast-min')); });
    // its chevron and name follow the toast however it was collapsed or opened
    var folded = null;
    function foldMark() {
      var min = t.el.classList.contains('tkt-toast-min');
      if (min === folded) return;
      folded = min;
      fold.title = min ? 'Expand' : 'Collapse';
      fold.setAttribute('aria-label', fold.title);
      fold.setAttribute('aria-expanded', String(!min));
      fold.replaceChildren(ui.icon(min ? 'chevron-up' : 'chevron-down'));
    }
    foldMark();
    new MutationObserver(foldMark).observe(t.el, { attributes: true, attributeFilter: ['class'] });
    grip.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var x0 = e.clientX, y0 = e.clientY, w0 = t.el.offsetWidth, frame = t.el.querySelector('iframe'), h0 = frame ? frame.offsetHeight : 160;
      grip.setPointerCapture(e.pointerId);
      function move(ev) {
        if (mode !== 'bottom') w = Math.max(240, Math.min(innerWidth - 32, w0 + x0 - ev.clientX));
        if (mode !== 'right') h = Math.max(40, Math.min(innerHeight - 80, h0 + y0 - ev.clientY));
        place(mode);
      }
      function up() { grip.removeEventListener('pointermove', move); grip.removeEventListener('pointerup', up); grip.removeEventListener('pointercancel', up); }
      grip.addEventListener('pointermove', move);
      grip.addEventListener('pointerup', up);
      grip.addEventListener('pointercancel', up);
    });
    tools.append(docks, fold, t.el.querySelector(':scope > .tkt-toast-close'));
    ui.modeBeside(card, modes, docks);
    // a retry tool beside raw, once: it closes this toast and calls go
    t.offerRetry = function (go, title) {
      var rec = host.recs[name];
      if (!rec.retry) rec.retry = { go: go, title: title, close: function () { t.dismiss(); } };
      host.show();
      return t;
    };
    var given = Object.assign({ channel: name, title: opts.label || name, composer: 'none', topic: false, as: 'log', keep: 5000,
                                handle: function () { return 'this toast is read-only'; } }, opts, { into: card, key: 'tkt-toast-' + toastSerial + '-' + name.slice(1) });
    ['variant', 'duration', 'position', 'height', 'ceiling'].forEach(function (k) { delete given[k]; });
    // a job's whole log, with its trace docked beside it once the job is known
    if (!ircChannel && !given.side) { given.side = ui.job.traceSide(opts.job); given.whole = true; }
    host.side = given.side;
    // the title is one head chip: the caller's preamble and label, then the job it follows and that job's model, as given and then as its status says
    var heads = document.createElement('span'), drawn = null, pre = [].concat(opts.preamble || []);
    var known = { id: opts.job, state: 'running', model: opts.model, agent: opts.agent, action: opts.action, plugin: opts.plugin, on: opts.on, target: opts.target, kind: opts.kind, scope: opts.scope, answered: '', usage: null };
    heads.className = 'tkt-toast-chips';
    [].slice.call(handle.childNodes).forEach(function (n) { if (n.nodeType === 3) n.remove(); });
    handle.append(heads);
    function head() {
      heads.replaceChildren(ui.job.head(Object.assign({ label: opts.label || (path ? String(path) : ''), preamble: pre }, known)));
    }
    given.onJob = function (j) {
      var was = JSON.stringify(known);
      Object.keys(known).forEach(function (k) { if (j[k]) known[k] = j[k]; });
      if (given.side && given.side.job) given.side.job(known.id);
      if (drawn === null || JSON.stringify(known) !== was) { drawn = true; if (host.front == null || host.front === name) head(); }
      tip();
    };
    // the icon says what the channel in front is and how it stands; the toast goes away, so its permalink is that channel's job page
    function tip() {
      var front = host.front && host.recs[host.front] ? host.front : name, rec = host.recs[front] || {}, k = front === name ? known : rec.known || {};
      var what = front === name ? opts.label || (path ? String(path) : '') : rec.label;
      var state = rec.state || { success: 'ok', danger: 'failed', warning: 'warning' }[rec.variant] || (k.id ? k.state : '');
      var text = [k.id ? 'Job ' + k.id : 'Console', what, state].filter(Boolean).join(' · ');
      var icon = t.el.querySelector('.tkt-toast-icon'), btn = icon.closest('.tkt-card-iconmenu-btn');
      icon.title = text;
      if (btn) btn.setAttribute('aria-label', text);
      ui.cardPermalink.set(card, k.id ? ACTIONS + '/job/' + encodeURIComponent(k.id) : null);
    }
    // what a caller learns of a run as it goes, such as its model, redraws the head chip
    t.known = function (j) { given.onJob(j || {}); return t; };
    // a caller's add-on leads the head chip, before its label
    t.preamble = function (nodes) { pre = pre.concat(nodes); if (host.front === name) head(); return t; };
    function paint(v) {
      if (t.el.classList.contains('tkt-toast-' + v)) return;
      var icon = ui.icon(glyphs[v]);
      setTone(t.el, v);
      t.el.className = t.el.className.replace(/\btkt-toast-(info|success|warning|danger)\b/, 'tkt-toast-' + v);
      icon.classList.add('tkt-toast-icon', 'tkt-card-icon');
      t.el.querySelector('.tkt-toast-icon').replaceWith(icon);
    }
    host.recs[name] = { label: null, variant: opts.variant || null, state: '', retry: null };
    // the toast's head chip, tone, edge and retry tool are those of the channel in front
    host.show = function () {
      var doc = null;
      try { doc = host.frame && host.frame.contentDocument; } catch (e) { /* frame gone */ }
      var a = Object.keys(host.tabs).length && doc && doc.querySelector('#buffer-list li.type-channel.active > a');
      var front = a ? decodeURIComponent(a.getAttribute('href').replace(/^irc:\/\/\//, '')) : name;
      if (!host.recs[front]) front = name;
      var rec = host.recs[front];
      if (host.front !== front) {
        host.front = front;
        if (front === name) head(); else heads.replaceChildren(ui.job.head(Object.assign({ label: rec.label, preamble: [] }, rec.known)));
        var meta = label.querySelector('.tkt-card-meta');
        if (meta) meta.hidden = front !== name;
      }
      paint(rec.variant || 'info');
      tip();
      if (host.side && host.side.show) host.side.show(front === name ? known.id : rec.known && rec.known.id);
      var state =rec.state || { success: 'ok', danger: 'failed' }[rec.variant] || '';
      if (doc && doc.documentElement && host.frame._tktLogState !== state) {
        host.frame._tktLogState = state;
        if (state) doc.documentElement.setAttribute('data-tkt-log', state); else doc.documentElement.removeAttribute('data-tkt-log');
      }
      var rb = tools.querySelector('.tkt-toast-retry-tool');
      if (rb && rb._tktRec !== rec) { rb.remove(); rb = null; }
      if (rec.retry && !rb) {
        rb = ui.iconButton('refresh', rec.retry.title || 'Run it again');
        rb.classList.add('tkt-toast-retry-tool');
        rb._tktRec = rec;
        rb.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); rec.retry.close(); rec.retry.go(); });
        tools.prepend(rb);
      }
    };
    given.onJob({});
    ['job', 'model', 'agent', 'action', 'plugin', 'preamble'].forEach(function (k) { delete given[k]; });
    if (ircChannel) delete given.handle;
    var settle, ended = false, closed = false, unfeed = null, unfeedOutside = function () {}, abort = new AbortController();
    t.done = new Promise(function (ok) { settle = ok; });
    t.signal = abort.signal;
    // a closed toast stops all it follows: the log's stream and poller, a socket's listeners, and a function's signal
    function stopAll() {
      if (closed) return;
      closed = true;
      clearTimeout(ceiling);
      unfeedOutside();
      if (unfeed) unfeed();
      abort.abort();
      ready.then(function (r) { if (r.c.stop) r.c.stop(); }, function () {});
    }
    // past the ceiling with no outcome, the toast stops following and points at the job instead
    var ceilingMs = opts.ceiling != null ? opts.ceiling : 120000;
    var ceiling = !ircChannel && ceilingMs > 0 ? setTimeout(function () {
      if (ended) return;
      t.say(ui.log('ui.toast').warn('still running after ' + Math.round(ceilingMs / 1000) + 's; follow it from the job link'));
      t.end('warning');
      ready.then(function (r) { if (r.c.stop) r.c.stop(); }, function () {});
    }, ceilingMs) : null;
    var ready = consoleReady().then(function (con) {
      if (!ircChannel) con.channel(name, given.handle, { nick: given.as, keep: given.keep, onPart: function () { stopAll(); hostCheck(host); } });
      return irc.console.quake.card(given).then(function (c) {
        c.frame.tabIndex = -1;
        function bare() { try { c.frame.contentDocument.documentElement.setAttribute('data-tkt-toast', ''); } catch (e) {} }
        c.frame.addEventListener('load', bare);
        bare();
        host.frame = c.frame;
        if (!ircChannel) c.onState = function (s) { host.recs[name].state = s; host.show(); };
        return { con: con, c: ircChannel ? c : logRuns(c, con, given) };
      });
    });
    ready.catch(function () { t.end(false); });
    t.console = ready.then(function (r) { return r.c; });
    t.say = function (text) {
      text = tidy(text);
      if (!text) return t;
      if (WARNED.test(text)) host.warned = true;
      ready.then(function (r) { if (!ircChannel && !closed) r.con.say(name, text); });
      return t;
    };
    t.follow = function (p) { return ready.then(function (r) { return r.c.follow(p, (/^jobs\/([^/]+)\/log$/.exec(p) || [])[1]); }); };
    t.end = function (outcome, stay) {
      if (ended) return t;
      ended = true;
      clearTimeout(ceiling);
      var v = opts.variant ? null : outcomeVariant(outcome);
      if (v) host.recs[name].variant = v;
      if (v === 'warning') host.warned = true;
      host.ended = true;
      host.stay = !!stay;
      hostCheck(host);
      settle(outcome);
      if (outcomeVariant(outcome) === 'success' && !stay) foldOnceLeft();
      // once finished, a click on its head or anywhere outside it folds it to its head
      label.addEventListener('click', function (e) {
        if (t.el.classList.contains('tkt-toast-min') || e.target.closest('button, a, input')) return;
        e.stopPropagation();
        t.minimize(true);
      });
      function outside(e) { if (!t.el.contains(e.target)) t.minimize(true); }
      if (closed) return t;
      document.addEventListener('mousedown', outside);
      unfeedOutside = function () { document.removeEventListener('mousedown', outside); };
      return t;
    };
    // a run that succeeded folds to its head once, as soon as neither the pointer nor the user's focus is on it; focus counts once the pointer has been there, since the log's frame can take focus on its own
    function foldOnceLeft() {
      var folded = false, touched = t.el.matches(':hover');
      t.el.addEventListener('mouseenter', function () { touched = true; }, { once: true });
      function on() { return t.el.matches(':hover') || (touched && t.el.contains(document.activeElement)); }
      function later() { setTimeout(fold, 0); }
      function fold() {
        if (closed || folded) return;
        if (!on()) { folded = true; t.minimize(true); return; }
        t.el.addEventListener('mouseleave', later, { once: true });
        t.el.addEventListener('focusout', later, { once: true });
      }
      fold();
    }
    if (path) t.follow(path).then(t.end, function () { t.end(false); });
    else if (typeof source === 'function') Promise.resolve().then(function () { return source(t.say, t); }).then(t.end, function (e) { t.say(e && e.message || e); t.end(false); });
    else if (source && typeof source === 'object' && (source.addEventListener || 'onmessage' in source)) unfeed = feed(source, t);
    return t;
  };
  // a console frame's lines as plain text, without their times, nicks or tags
  function readout(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return ''; }
    if (!doc) return '';
    return [].map.call(doc.querySelectorAll('#buffer .logline.talk'), function (l) {
      var copy = l.cloneNode(true);
      copy.querySelectorAll('.timestamp, .nick, .nick-caret, .tkt-irc-tags').forEach(function (x) { x.remove(); });
      return copy.textContent.trim();
    }).join('\n');
  }
  // a socket's messages as lines, its close as the outcome, a clean one a success; returns what lets the socket go again
  function feed(sock, t) {
    function line(e) { t.say(e.data); }
    function shut(e) { t.end(!e || e.code === 1000 || e.wasClean); }
    function fail() { t.end(false); }
    if (sock.addEventListener) {
      sock.addEventListener('message', line); sock.addEventListener('close', shut); sock.addEventListener('error', fail);
      return function () { sock.removeEventListener('message', line); sock.removeEventListener('close', shut); sock.removeEventListener('error', fail); };
    }
    sock.onmessage = line; sock.onclose = shut;
    return function () { if (sock.onmessage === line) sock.onmessage = null; if (sock.onclose === shut) sock.onclose = null; };
  }
  // an outcome as a variant: a variant's name, true or false, or a job's json with its exit and verdict
  function outcomeVariant(o) {
    if (typeof o === 'string') return glyphs[o] ? o : null;
    if (typeof o === 'boolean') return o ? 'success' : 'danger';
    if (o && o.exit != null) return o.exit === 0 && !(o.verdict && o.verdict.word === 'failed') ? 'success' : 'danger';
    return null;
  }
  // a job's log: into the job page's own log card, which then stops reloading, or else a popup
  ui.streamJob = function (id, opts) {
    var here = new RegExp('/job/' + id.replace(/[^\w.-]/g, '') + '$').test(location.pathname);
    var card = here && document.querySelector('.tkt-card-log');
    if (card) {
      var meta = document.querySelector('meta[name="tkt-reload"]');
      if (meta) meta.remove();
      var body = card.querySelector('.tkt-card-body');
      // the server's lines stay until the console shows its own, or has loaded with none, so the swap moves nothing
      return irc.console.log_stream('jobs/' + id + '/log', Object.assign({ into: card, label: 'Job ' + id }, opts)).then(function (con) {
        var t0 = Date.now(), loaded = 0;
        con.frame.addEventListener('load', function () { loaded = Date.now(); });
        (function swap() {
          var pre = body && body.querySelector(':scope > pre'), doc;
          if (!pre) return;
          try { doc = con.frame.contentDocument; } catch (e) {}
          var shown = doc && doc.querySelector('#buffer .logline');
          if (shown || (loaded && Date.now() - loaded > 1500) || Date.now() - t0 > 10000) { pre.remove(); return; }
          setTimeout(swap, 30);
        })();
        return con;
      });
    }
    var done = ui.stream_file('jobs/' + id + '/log', Object.assign({ label: 'Job ' + id }, opts));
    var pop = !card && document.querySelector('.tkt-stream-pop');
    return pop ? done.then(function (sock) { followJob(id, pop); return sock; }) : done;
  };
  // whether two texts are urns of the one resource, whatever their views and params
  function sameUrn(a, b) {
    var p = window.tkt.urn && window.tkt.urn.parse, ua = a && b && p && p(a), ub = ua && p(b);
    return !!ub && String(ua.identity()) === String(ub.identity());
  }
  // a console toast's head chip: the caller's preamble and label, then the job as a bare compact chip carrying its model
  ui.job.head = function (o) {
    var el = document.createElement('span'), label = document.createElement('span');
    el.className = 'tkt-toast-head';
    el.append.apply(el, [].concat(o.preamble || []));
    var plain = String(o.label || '').trim(), action = (o.plugin ? o.plugin + '/' : '') + (o.action || '');
    if (plain && plain !== o.action && plain !== action && !sameUrn(plain, o.on)) {
      label.className = 'tkt-toast-head-label';
      label.textContent = label.title = plain;
      el.append(label);
    }
    var model = o.answered || o.model || o.agent, agent = o.agent && o.agent !== model ? o.agent : '';
    if (o.id) el.append(ui.job({ id: o.id, state: o.state, action: o.action || '', plugin: o.plugin, on: o.on, target: o.target, kind: o.kind, scope: o.scope, model: model, agent: agent, label: !!(o.action || o.on || o.target), bare: true, compact: true }));
    if (o.id && o.usage && o.state !== 'running') el.append(jobUsage(o.usage));
    else if (o.on || o.target) {
      // a run with no job says what it asks and what it ran on
      if (o.target) el.append(ui.urnEmbed(o.target, 'Asks'));
      if (o.on) el.append(ui.urnEmbed(o.on, 'Ran on'));
    } else if (!el.childNodes.length) el.append(Object.assign(label, { className: 'tkt-toast-head-label', textContent: plain || 'Console' }));
    // a run with no job yet shows its model beside the label; once it has one, the job's chip carries it
    if (model && !o.id) {
      var m = ui.model({ id: model, bare: true, compact: true, title: 'Model ' + model + (agent ? ', agent ' + agent : '') });
      m.classList.add('tkt-toast-head-model');
      el.append(m);
    }
    return el;
  };
  // a finished job's usage as its tokens in and out and its cost where known, the whole record in its tooltip
  function jobUsage(u) {
    var el = document.createElement('span'), n = function (v) { return v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e3 ? (v / 1e3).toFixed(1) + 'k' : String(v); };
    var cost = function (v) { return '$' + (v < 0.01 ? v.toFixed(4) : v.toFixed(2)); };
    var line = function (r) {
      return [['input_tokens', 'in'], ['output_tokens', 'out'], ['cache_read_tokens', 'cache read'], ['cache_write_tokens', 'cache write']]
        .filter(function (k) { return r[k[0]] != null; }).map(function (k) { return r[k[0]].toLocaleString() + ' ' + k[1]; })
        .concat(r.cost_usd != null ? [cost(r.cost_usd)] : []).join(', ');
    };
    el.className = 'tkt-toast-head-usage';
    el.textContent = [n(u.input_tokens || 0) + ' in', n(u.output_tokens || 0) + ' out'].concat(u.cost_usd != null ? [cost(u.cost_usd)] : []).join(' · ');
    el.title = ['Usage over ' + u.answers + ' answer' + (u.answers === 1 ? '' : 's') + ': ' + line(u)]
      .concat(Object.keys(u.models || {}).map(function (m) { return (m || 'unnamed model') + ': ' + line(u.models[m]); })).join('\n');
    return el;
  }
  // how a run ended, for its toast: its label, the outcome and why in the outcome's tone, then the job's compact chip
  ui.job.outcome = function (d) {
    var el = document.createElement('span'), head = document.createElement('span'), word = document.createElement('span');
    el.className = 'tkt-job-outcome';
    head.className = 'tkt-job-outcome-head';
    if (d.label) head.append(Object.assign(document.createElement('strong'), { className: 'tkt-job-outcome-label', textContent: d.label }));
    word.className = 'tkt-job-outcome-word tkt-tone-' + (d.ok ? 'success' : 'danger');
    word.textContent = (d.ok ? 'finished' : 'failed') + (d.why ? ' · ' + d.why : '');
    head.append(word);
    el.append(head);
    if (d.job) el.append(ui.job({ id: d.job, href: d.url, state: d.state || (d.ok ? 'exit 0' : 'failed'), action: d.action || '', label: !!d.action, compact: true, bare: true }));
    return el;
  };
  // a server drawn span.tkt-job-chip with the job's json in data-job becomes the chip
  ui.jobChips = function () { jsonChips('span.tkt-job-chip', 'job', ui.job); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.jobChips); else ui.jobChips();

  // chips that share a parent take the width of the widest of them; a page that changes chips in place can call it itself
  ui.alignChips = function () {
    var groups = new Map();
    document.querySelectorAll('.tkt-wgt').forEach(function (el) {
      var p = el.parentElement;
      // a card label's chips sit in a line, not a list
      if (!p || p.closest('.tkt-card-label')) return;
      if (!groups.has(p)) groups.set(p, []);
      groups.get(p).push(el);
    });
    // siblings share two columns: every left side as wide as the widest, every right side too, so labels and marks line up
    function column(parts) {
      parts = parts.filter(Boolean);
      parts.forEach(function (p) { p.style.width = ''; });
      if (parts.length < 2) return;
      var w = Math.max.apply(null, parts.map(function (p) { return p.getBoundingClientRect().width; }));
      parts.forEach(function (p) { p.style.width = Math.ceil(w) + 'px'; });
    }
    groups.forEach(function (els) {
      var pick = function (sel) { return els.map(function (el) { return el.querySelector(':scope > ' + sel); }); };
      els.forEach(function (el) { el.style.width = ''; });
      if (els.length < 2) { column(pick('.tkt-wgt-lhs')); column(pick('.tkt-wgt-rhs')); return; }
      column(pick('.tkt-wgt-lhs'));
      column(pick('.tkt-wgt-rhs'));
      column(els);
    });
  };
  // chips come and go as pages build them; the observer runs before the next paint, so they never show unaligned
  function watchChips() {
    ui.alignChips();
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var t = list[i].target;
        if (t.nodeType === 1 && (t.closest('.tkt-wgt') || t.querySelector('.tkt-wgt'))) { ui.alignChips(); return; }
      }
    }).observe(document.body, { childList: true, subtree: true });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(ui.alignChips);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchChips); else watchChips();
})();
