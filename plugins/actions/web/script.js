// action buttons on any page: a script runs here given tkt, rpc, ticket and ctx, toasting a returned string; a posted action toasts its job
(function () {
  'use strict';
  var me = document.currentScript;
  var nonce = me && (me.nonce || me.getAttribute('nonce'));
  var runs = {}, seq = 0;

  function say(msg, variant) {
    var ui = window.tktUi;
    if (ui && ui.toast) ui.toast(msg, variant, variant === 'danger' ? 8000 : undefined);
    else if (variant === 'danger') alert(msg);
  }

  // a job page's log streams over the hub, running or finished, with no reload; the log card's restart tool posts the page's hidden restart form and runs the new job in place
  document.addEventListener('DOMContentLoaded', function () {
    var ui = window.tktUi, mark = document.querySelector('.tkt-job-follow');
    if (!mark || !ui || !ui.streamJob) return;
    var again = document.querySelector('form.tkt-job-restart'), opts = {};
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

  function run(form) {
    var rpc = window.tktRpc;
    if (!rpc) { say('script actions need the jsonrpc plugin', 'danger'); return; }
    var ticket = (form.elements.ticket && form.elements.ticket.value) || '';
    var ctx = {};
    Array.prototype.forEach.call(form.elements, function (el) {
      if (el.name && el.name.indexOf('ctx_') === 0) ctx[el.name.slice(4)] = el.value;
    });
    var button = form.querySelector('button'), label = button ? button.title : 'script';
    var id = ++seq;
    runs[id] = function (fn) {
      if (button) button.disabled = true;
      Promise.resolve().then(function () { return fn(rpc.tkt, rpc, ticket, ctx); }).then(function (out) {
        if (typeof out === 'string' && out) say(out, 'success');
      }, function (e) {
        say(label + ' failed: ' + (e && (e.data || e.message) || e), 'danger');
      }).then(function () { if (button) button.disabled = false; });
    };
    var tag = document.createElement('script');
    if (nonce) tag.nonce = nonce;
    tag.textContent = 'window.tktActionScript(' + id + ', async function (tkt, rpc, ticket, ctx) {\n' + form.getAttribute('data-script') + '\n});';
    document.head.appendChild(tag);
    tag.remove();
    if (runs[id]) { delete runs[id]; say(label + ': the script did not compile', 'danger'); }
  }

  // the page's thinking mark is on while any job started from it runs
  var working = 0;
  function thinking(by) {
    var ui = window.tktUi;
    working = Math.max(0, working + by);
    if (ui && ui.thinking) ui.thinking(working > 0);
  }

  // the text of this page's content as the server gives it now, to tell whether a job changed what the page shows
  function snapshot() {
    return fetch(location.href, { credentials: 'same-origin', cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        var content = text && new DOMParser().parseFromString(text, 'text/html').querySelector('div.content');
        return content ? content.textContent : null;
      }, function () { return null; });
  }

  // how a job ended, as a toast with the job's link
  function report(d) {
    var msg = document.createElement('span'), link = document.createElement('a');
    link.href = d.url;
    link.textContent = 'job ' + d.job;
    msg.append(d.text, link);
    window.tktUi.toast(msg, d.ok ? 'success' : 'danger', d.ok ? 8000 : 0);
  }

  // a report kept across the reload that shows what its job changed
  var KEPT = 'tkt-actions-report';
  document.addEventListener('DOMContentLoaded', function () {
    try {
      var kept = sessionStorage.getItem(KEPT);
      if (!kept) return;
      sessionStorage.removeItem(KEPT);
      if (window.tktUi && window.tktUi.toast) report(JSON.parse(kept));
    } catch (e) {}
  });

  function sameTicket(a, b) {
    return !!a && !!b && (a.indexOf(b) === 0 || b.indexOf(a) === 0);
  }

  // a posted action shows at the click: a toast, and focus on its ticket; the job's link joins the toast when the server replies
  function start(form) {
    var ui = window.tktUi, events = window.tkt && window.tkt.events;
    thinking(1);
    var button = form.querySelector('button'), label = button ? button.title || button.textContent : 'Action';
    var run = {
      label: label,
      name: decodeURIComponent((form.action.match(/\/run\/([^/?#]+)/) || [])[1] || ''),
      ticket: (form.elements.ticket && form.elements.ticket.value) || '',
      key: 'page-' + (++seq),
      ended: false
    };
    var detail = run.ticket || (form.elements.wiki_page && form.elements.wiki_page.value);
    run.before = detail ? snapshot() : null;
    var said = document.createElement('span');
    said.textContent = label + ' starting';
    ui.toast(said, 'info', 8000);
    if (events && run.ticket) events.emit('note', '', { job: run.key, tkt_id: run.ticket, quiet: true });
    // the job's own end, heard over irc, brings the next poll forward
    run.off = events ? events.on(function (e) {
      var c = e.context || {};
      return e.remote && (e.kind === 'finish' || e.kind === 'fail') && c.function === 'supervise' && c.action === run.name
        && (!run.ticket || sameTicket(String(c.tkt_id || ''), run.ticket));
    }, function () { run.ended = true; if (run.hurry) run.hurry(); }) : function () {};
    run.done = function () {
      thinking(-1);
      run.off();
      if (events && run.ticket) events.emit('finish', '', { job: run.key, quiet: true });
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
        if (res.status) follow(run, res); else run.done();
      })
      .catch(function (e) { run.done(); say(label + ' did not start: ' + e.message, 'danger'); })
      .then(function () { if (button) button.disabled = false; });
  }

  // polls a started job until it ends, at once when its end was heard; then the page reloads if the job changed it, else a toast says how it ended
  function follow(run, res) {
    var wait = 2000, timer = null;
    function ended(info) {
      run.done();
      var v = info.verdict, said = v && v.word === 'failed';
      var ok = info.exit === 0 && !said;
      var d = { ok: ok, url: res.url, job: res.job, text: run.label + (ok ? ' finished' + (v ? ' (' + v.word + ')' : '') + ': '
        : ' failed (' + (said ? v.why || 'the job said so' : info.state) + '): ') };
      if (!run.before) { report(d); return; }
      Promise.all([run.before, snapshot()]).then(function (got) {
        if (got[0] === null || got[1] === null || got[0] === got[1]) { report(d); return; }
        try { sessionStorage.setItem(KEPT, JSON.stringify(d)); } catch (e) { report(d); return; }
        location.reload();
      });
    }
    function poll() {
      timer = null;
      fetch(res.status + '?tail=0', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (info) {
          if (!info) { run.done(); return; }
          if (info.running) { wait = Math.min(wait * 1.5, 15000); timer = setTimeout(poll, wait); return; }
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
      item.addEventListener('click', function () { close(); f.requestSubmit(); });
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
    fetch(url, { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (text === null) return;
        try { localStorage.setItem(key, text); } catch (e) {}
        show(text, false);
      }, function () {});
  };

  // action forms as the left side of the page's submenu, each its icon and label, what the page drew going right; false without the ui plugin's submenu
  window.tktActionsSubmenu = function (forms, what) {
    var ui = window.tktUi;
    if (!ui || !ui.submenu) return false;
    ui.submenu({ lhs: Array.prototype.map.call(forms, function (f) {
      var src = f.querySelector('button'), img = src.querySelector('img'), text = document.createElement('span');
      text.textContent = src.title || src.textContent;
      return {
        className: 'tkt-submenu-action tkt-submenu-job',
        title: 'Job: ' + text.textContent + ' for ' + what,
        html: (img ? img.outerHTML : '') + text.innerHTML,
        onClick: function () { f.requestSubmit(); }
      };
    }) });
    return true;
  };

  document.addEventListener('submit', function (ev) {
    var form = ev.target;
    if (!form.classList || ev.defaultPrevented) return;
    if (form.classList.contains('tkt-action-script')) {
      ev.preventDefault();
      run(form);
      return;
    }
    // a batch form belongs to the page that drew it, and without the ui plugin the job page is the only report
    var ui = window.tktUi;
    if (!ui || !ui.toast || form.classList.contains('tkt-action-batch') || !form.closest('.tkt-ui-actions, .submenu')) return;
    if ((form.method || '').toLowerCase() !== 'post' || !/\/ext\/tkt\/plugin\/actions\/run\//.test(form.action)) return;
    ev.preventDefault();
    start(form);
  });

  // a job a page's script starts: toasts its start and end, streams its log into opts.into, resolves with its status
  window.tktActions = window.tktActions || {};
  window.tktActions.start = function (name, opts) {
    opts = opts || {};
    var ui = window.tktUi, base = '/ext/tkt/plugin/actions', label = opts.label || name, toast = opts.toast !== false;
    var body = new URLSearchParams({ format: 'json' });
    if (opts.ticket) body.set('ticket', opts.ticket);
    Object.keys(opts.ctx || {}).forEach(function (k) { body.set('ctx_' + k, String(opts.ctx[k])); });
    var said = document.createElement('span');
    said.textContent = label + ' starting';
    if (toast && ui && ui.toast) ui.toast(said, 'info', 8000);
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
          if (toast) report({ ok: ok, url: res.url, job: res.job, text: label + (ok ? ' finished: ' : ' failed (' + info.state + '): ') });
          info.url = res.url;
          return info;
        });
      })
      .catch(function (e) {
        if (toast) say(label + ' did not start: ' + e.message, 'danger');
        throw e;
      })
      .finally(function () { thinking(-1); });
  };
})();
