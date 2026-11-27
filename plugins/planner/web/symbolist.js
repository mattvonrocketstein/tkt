// the symbolist page: its touch point's chip, an effort control, and the xref search run as a job, its log streamed
(function () {
  var EFFORT = ['off', 'grep', 'code'], run = 0;
  var EFFORT_KEY = ['no search', 'git grep at the point\'s ref: every file, docs too', 'ast-grep for code only, ctags for where each use sits'];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // the results as one row per file: its chip at its first hit, its count, and what scope found for it
  function draw(card, state) {
    var box = card.querySelector('.tkt-symbolist-results'), ref = window.tkt.ref, urn = window.tkt.urn;
    var paths = Object.keys(state.files || {});
    box.replaceChildren();
    if (!state.files) return;
    paths.sort(function (a, b) {
      var sa = state.scopes[a] || {}, sb = state.scopes[b] || {};
      return (sb.defines - sa.defines) || (state.files[b].length - state.files[a].length) || (a < b ? -1 : 1);
    });
    var head = el('div', 'tkt-symbolist-results-head');
    head.append('Mentions of ', el('code', '', state.name), ' in ' + paths.length + ' other files');
    var list = el('ul', 'tkt-symbolist-xref');
    box.append(head, list);
    paths.forEach(function (p) {
      var nums = state.files[p], s = state.scopes[p], li = el('li'), u = urn.parse('urn:tkt:src:git:' + (state.ref ? '@' + state.ref + ':' : '') + p + '#L' + Math.min.apply(null, nums));
      var meta = el('span', 'tkt-symbolist-xref-meta', '×' + nums.length);
      if (s && s.defines) meta.append(el('span', 'tkt-symbolist-defines', 'defines'));
      if (s && s['in'].length) {
        var held = el('span', 'tkt-symbolist-in', 'in ' + s['in'].slice(0, 3).join(', ') + (s['in'].length > 3 ? ' +' + (s['in'].length - 3) : ''));
        held.title = s['in'].join(', ');
        meta.append(held);
      }
      li.append(el('span', 'tkt-symbolist-dir', p.replace(/[^/]*$/, '')), el('span', 'tkt-symbolist-path', p), meta);
      list.append(li);
      if (u && ref && ref.urnChip) ref.urnChip(u).then(function (c) { if (c) li.querySelector('.tkt-symbolist-path').replaceWith(c); });
    });
  }

  // the card's label, the page's subtitle and the tab's title, all named for the symbol once it is known
  function retitle(card, name) {
    var label = card.querySelector(':scope > .tkt-card-label'), t = label && label.firstChild, title = 'Symbolist: @' + name;
    if (t && t.nodeType === 3) t.textContent = title;
    document.querySelectorAll('.page-subtitle').forEach(function (s) { if (/^Symbolist/.test(s.textContent)) s.textContent = title; });
    document.title = document.title.replace(/Symbolist: .*/, title);
  }

  // the effort's search as the symbolist-xref job: its log streamed into the card, the results drawn from its result
  function search(card, effort) {
    var mine = ++run, box = card.querySelector('.tkt-symbolist-log'), pre = box.querySelector('pre');
    var head = box.querySelector('.tkt-symbolist-log-head'), actions = window.tktActions;
    draw(card, {});
    box.className = 'tkt-symbolist-log';
    if (!effort) { head.textContent = 'pick grep or code to find other files that mention it'; pre.hidden = true; return; }
    if (!actions || !actions.start) { head.textContent = 'xref runs as a job, which needs the actions plugin'; return; }
    head.textContent = EFFORT[effort] + ': starting';
    pre.textContent = '';
    pre.hidden = false;
    box.classList.add('tkt-symbolist-running');
    actions.start('symbolist-xref', {
      ctx: { point: card.pointText, effort: effort },
      label: 'xref @' + (card.symbol || 'line ' + (card.point.line || '?')),
      into: pre,
      onStart: function (res) {
        if (mine !== run) return;
        head.replaceChildren(EFFORT[effort] + ': ', Object.assign(el('a', '', 'job ' + res.job), { href: res.url }));
      }
    }).then(function (info) {
      if (mine !== run) return;
      var r = info.result || {};
      box.classList.remove('tkt-symbolist-running');
      box.classList.add(r.ok ? 'tkt-symbolist-ok' : 'tkt-symbolist-failed');
      head.append(r.ok ? ' · ' + Object.keys(r.files || {}).length + ' files' : ' · failed (' + info.state + ')');
      if (r.name && r.name !== card.symbol) retitle(card, r.name);
      if (r.ok) draw(card, r);
    }, function (e) {
      if (mine !== run) return;
      box.classList.remove('tkt-symbolist-running');
      box.classList.add('tkt-symbolist-failed');
      head.textContent = EFFORT[effort] + ': did not start: ' + e.message;
    });
  }

  // the effort as three stops on a line, each named, so the control is its own key; a click or an arrow key sets it
  function slider(card, effort) {
    var box = el('span', 'tkt-symbolist-effort'), stops = [];
    box.setAttribute('role', 'radiogroup');
    box.setAttribute('aria-label', 'xref effort');
    function set(n, go) {
      effort = n;
      stops.forEach(function (b, i) {
        b.setAttribute('aria-checked', String(i === n));
        b.tabIndex = i === n ? 0 : -1;
        b.classList.toggle('tkt-symbolist-reached', i <= n);
      });
      if (!go) return;
      var u = new URL(location.href);
      if (n) u.searchParams.set('xref', n); else u.searchParams.delete('xref');
      history.replaceState(history.state, '', u);
      search(card, n);
    }
    EFFORT.forEach(function (name, i) {
      var b = el('button', 'tkt-symbolist-stop', name);
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.title = EFFORT_KEY[i];
      b.addEventListener('click', function (e) { e.stopPropagation(); if (i !== effort) set(i, true); });
      stops.push(b);
      box.append(b);
    });
    box.addEventListener('keydown', function (e) {
      var d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key];
      if (!d) return;
      e.preventDefault();
      var n = Math.max(0, Math.min(EFFORT.length - 1, effort + d));
      if (n !== effort) { set(n, true); stops[n].focus(); }
    });
    set(effort, false);
    return box;
  }

  function init() {
    var tp = window.tkt && window.tkt.touchPoints, card = document.querySelector('.tkt-card-symbolist');
    var data = card && card.querySelector('.tkt-symbolist-point'), point;
    if (!tp || !data) return;
    try { point = JSON.parse(data.textContent); } catch (e) { return; }
    if (point && tp.legacy[point.kind]) point.kind = tp.legacy[point.kind];
    card.pointText = data.textContent;
    card.point = point;
    card.symbol = (String(point.site || '').match(/[A-Za-z_]\w*/g) || []).pop() || '';
    var view = card.querySelector('.tkt-symbolist-view'), json = card.querySelector('.tkt-symbolist-json');
    tp.chip(point).then(function (c) { if (c) card.querySelector('.tkt-symbolist-chip').append(c); });
    var label = card.querySelector(':scope > .tkt-card-label'), ctl = label.querySelector(':scope > .tkt-card-ctl');
    if (!ctl) { ctl = document.createElement('span'); ctl.className = 'tkt-card-ctl'; label.append(ctl); }
    var effort = Math.max(0, Math.min(EFFORT.length - 1, +new URL(location.href).searchParams.get('xref') || 0));
    ctl.prepend(tp.jsonToggle(view, json));
    if (!view.dataset.searchable) {
      var off = slider(card, 0);
      off.classList.add('tkt-symbolist-effort-off');
      off.title = 'xref needs a point at a file in this repo';
      off.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
      ctl.prepend(off);
      return;
    }
    ctl.prepend(slider(card, effort));
    search(card, effort);
  }

  // after the page's load, so the card's own controls are in place first
  if (document.readyState === 'complete') init(); else window.addEventListener('load', init);
})();
