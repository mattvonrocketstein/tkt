// the symbolist page: its microscope point's chip, an effort control, and the xref search run as a job, its log streamed
(function () {
  // the bare page takes a file in its fragment, as path:10 or path#L10-L20, and goes to that file's view
  if (!document.querySelector('.tkt-symbolist-view') && location.hash.length > 1) {
    var m = /^(.+?)(?::(\d+)(?:-(\d+))?|#L(\d+)(?:-L?(\d+))?)?$/.exec(decodeURIComponent(location.hash.slice(1)));
    var path = m[1].replace(/^\/+/, ''), line = (m[2] || m[4] || '') + ((m[3] || m[5]) ? '-' + (m[3] || m[5]) : '');
    var shy = path.split('/').some(function (s) { return /^[.-]/.test(s); }), q = new URLSearchParams();
    if (shy) q.set('path', path);
    if (line) q.set('line', line);
    var base = location.pathname.replace(/\/+$/, '');
    location.replace(base + (shy ? '' : '/' + path.split('/').map(encodeURIComponent).join('/')) + (q.toString() ? '?' + q : ''));
    return;
  }
  // each search by its effort, 1 and 2 as xref.py numbers them: its button and what it does
  var EFFORT = [null, 'grep', 'code'], run = 0;
  var EFFORT_LABEL = [null, 'every file · git grep', 'code only · ast-grep'];
  var EFFORT_KEY = [null, 'git grep at the point\'s ref: every file, docs too', 'ast-grep for code only, ctags for the definition each use sits in'];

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
    var scopes = state.scopes || {};
    paths.sort(function (a, b) {
      var sa = scopes[a] || {}, sb = scopes[b] || {};
      return (sb.defines - sa.defines) || (state.files[b].length - state.files[a].length) || (a < b ? -1 : 1);
    });
    var head = el('div', 'tkt-symbolist-results-head');
    head.append('Mentions of ', el('code', '', state.name), ' in ' + paths.length + (card.point && card.point.at ? ' other' : '') + ' files');
    var list = el('ul', 'tkt-symbolist-xref');
    box.append(head, list);
    paths.forEach(function (p) {
      var li = el('li');
      li.append(hitChip(p, state.files[p], scopes[p], state.ref));
      list.append(li);
    });
  }

  // ctags' generated names for anonymous functions and objects, shown as their shape
  function tidy(name) {
    return String(name).replace(/anonymousFunction[0-9a-f]+/g, 'ƒ').replace(/anonymousObject[0-9a-f]+/g, '{}');
  }

  // one file's mentions as a src chip: its folder dimmed before its name, then its first line, how many, whether it defines the symbol, and the definitions they sit in
  function hitChip(path, nums, scope, ref) {
    var first = Math.min.apply(null, nums), id = 'git:' + (ref ? '@' + ref : '') + ':' + path + '#L' + first;
    var u = new window.tkt.urn.Urn('src', id), marks = el('span', 'tkt-symbolist-hit');
    marks.append(el('span', 'tkt-symbolist-line', 'L' + first), el('span', 'tkt-symbolist-count', '×' + nums.length));
    marks.lastChild.title = nums.length + (nums.length === 1 ? ' mention, on line ' : ' mentions, on lines ') + nums.join(', ');
    if (scope && scope.defines) marks.append(el('span', 'tkt-symbolist-defines', 'defines'));
    if (scope && scope['in'].length) {
      var held = el('span', 'tkt-symbolist-in', 'in ' + scope['in'].slice(0, 3).map(tidy).join(', ') + (scope['in'].length > 3 ? ' +' + (scope['in'].length - 3) : ''));
      held.title = scope['in'].join(', ');
      marks.append(held);
    }
    var page = window.tkt.symbolist.srcHref(id.replace(/#.*$/, ''), first);
    return window.tktUi.src({ id: String(u), provider: 'git', path: path, href: page, marks: marks });
  }

  // a whole file's definitions, each a link to this file's view for its symbol, where xref searches for it by name
  function drawSymbols(box, at, symbols) {
    var head = el('div', 'tkt-symbolist-results-head'), list = el('ul', 'tkt-symbolist-xref');
    head.textContent = symbols.length + ' definitions in this file';
    box.replaceChildren(head, list);
    symbols.forEach(function (t) {
      var li = el('li'), a = el('a', 'tkt-symbolist-path');
      a.href = window.tkt.symbolist.href(at, t.name);
      var full = (t.scope ? t.scope + '.' : '') + t.name;
      a.append(el('code', '', tidy(full)));
      a.title = full;
      li.append(a, el('span', 'tkt-symbolist-xref-meta', (t.kind || '') + ' · L' + t.line));
      list.append(li);
    });
  }

  // the card's label, the page's subtitle and the tab's title, all named for the symbol once it is known
  function retitle(card, name) {
    var handle = card.querySelector(':scope > .tkt-card-label > .tkt-bar-handle'), title = 'Symbolist: @' + name;
    var t = handle && [].find.call(handle.childNodes, function (n) { return n.nodeType === 3 && n.data.trim(); });
    if (t) t.textContent = title + (t.nextSibling ? ' ' : '');
    document.querySelectorAll('.page-subtitle').forEach(function (s) { if (/^Symbolist/.test(s.textContent)) s.textContent = title; });
    document.title = document.title.replace(/Symbolist: .*/, title);
  }

  // the page's status, at the end of the search row, or in a row of its own for a whole file
  function statusHead(card) {
    var head = card.querySelector('.tkt-symbolist-status');
    if (head) return head;
    head = el('span', 'tkt-symbolist-status', '');
    var row = card.querySelector('.tkt-symbolist-find') || el('div', 'tkt-symbolist-find');
    if (!row.isConnected) card.querySelector('.tkt-symbolist-results').before(row);
    row.append(head);
    return head;
  }

  // the effort's search as the symbolist-xref job: its log streamed in a console toast, the results drawn from its result; it resolves when the job ends
  function search(card, effort) {
    var mine = ++run, box = card.querySelector('.tkt-symbolist-results'), head = statusHead(card), actions = window.tktActions;
    var u = new URL(location.href);
    u.searchParams.set('xref', effort);
    history.replaceState(history.state, '', u);
    draw(card, {});
    pressed(card, effort);
    box.classList.remove('tkt-symbolist-ok', 'tkt-symbolist-failed');
    if (!actions || !actions.start) { head.textContent = 'xref runs as a job, which needs the jobs plugin'; return Promise.resolve(); }
    head.textContent = 'searching…';
    function job(res, text) { head.replaceChildren(text + ' · ', Object.assign(el('a', '', 'job ' + res.job), { href: res.url })); }
    var started = {};
    return actions.start('symbolist-xref', {
      ctx: { point: card.pointText, effort: effort },
      label: 'xref @' + (card.symbol || 'line ' + (card.point.line || '?')) + ' · ' + EFFORT[effort],
      onStart: function (res) { started = res; if (mine === run) job(res, 'searching…'); }
    }).then(function (info) {
      if (mine !== run) return;
      var r = info.result || {};
      box.classList.add(r.ok ? 'tkt-symbolist-ok' : 'tkt-symbolist-failed');
      job(started, r.ok ? mentioned(card, r)
        : r.error ? r.error
        : info.exit === 0 && r.parser === '' ? 'no parser for this file type'
        : info.exit === 0 && !r.name ? 'no definition holds line ' + String(card.point.line || '').replace(/^L/, '')
        : 'failed (' + info.state + ')');
      if (r.name && r.name !== card.symbol) {
        card.symbol = r.name;
        retitle(card, r.name);
        card.querySelector('.tkt-symbolist-find-name').textContent = '@' + r.name;
      }
      if (r.ok) draw(card, r);
    }, function (e) {
      if (mine !== run) return;
      box.classList.add('tkt-symbolist-failed');
      head.textContent = 'did not start: ' + e.message;
    });
  }

  // which search the results are from
  function pressed(card, effort) {
    card.querySelectorAll('.tkt-symbolist-run').forEach(function (b) { b.setAttribute('aria-pressed', String(+b.dataset.effort === effort)); });
  }

  // the planner.symbolist-search action-manager: a search's button by its effort, held off by actionman while its job runs
  function manager(card) {
    return window.tktUi.actionman('planner.symbolist-search', {
      guard: function () { return true; },
      render: function (urn, a) {
        var b = el('button', 'tkt-symbolist-run', a.label);
        b.type = 'button';
        b.dataset.effort = a.effort;
        b.title = a.why || a.hint;
        b.disabled = !!a.why;
        return b;
      },
      callback: function (urn, a) { return search(card, a.effort); },
    });
  }

  // the search row: what it finds, a button for each way to find it, run again by clicking it again, and its status
  function finder(card, effort, why) {
    var row = card.querySelector('.tkt-symbolist-find') || el('div', 'tkt-symbolist-find'), status = row.querySelector('.tkt-symbolist-status');
    var what = el('span', 'tkt-symbolist-find-label', 'Find mentions of '), m = manager(card), urn = String(card.data.urn || '');
    what.append(el('code', 'tkt-symbolist-find-name', card.symbol ? '@' + card.symbol : 'line ' + String(card.point.line).replace(/^L/, '')));
    row.replaceChildren(what);
    if (!row.isConnected) card.querySelector('.tkt-symbolist-results').before(row);
    if (why) statusHead(card).textContent = why;
    return Promise.all([1, 2].map(function (i) {
      return m.draw(urn, { name: 'symbolist-xref', label: EFFORT_LABEL[i], hint: EFFORT_KEY[i], effort: i, why: why });
    })).then(function (buttons) {
      buttons.forEach(function (b) { row.insertBefore(b, status && status.parentNode === row ? status : null); });
      pressed(card, effort);
      return buttons;
    });
  }

  // the page's own json, from the data api; a posted point, which has no address to ask, came with the page
  function pageData(card) {
    var given = card.querySelector('.tkt-symbolist-point');
    if (given) return Promise.resolve({ point: JSON.parse(given.textContent) });
    var u = new URL(location.href);
    u.searchParams.set('format', 'json');
    return fetch(u, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) throw new Error(r.status + ' ' + r.statusText);
      return r.json();
    });
  }

  // how many files a search found mention its symbol, other than the point's own, and how many it shows
  function mentioned(card, r) {
    var n = Object.keys(r.files || {}).length, all = r.total || n, other = card.point.at ? ' other' : '';
    return (all ? all + other + (all === 1 ? ' file mentions' : ' files mention') : 'no' + other + ' file mentions') + ' @' + r.name
      + (all > n ? ' (showing the ' + n + ' most-hit of ' + all + ')' : '');
  }

  // a symbol's mentions, as the data api found them by the grep search, marked as that search's result
  function shown(card, d) {
    card.querySelector('.tkt-symbolist-run[data-effort="1"]').setAttribute('aria-pressed', 'true');
    statusHead(card).textContent = d.ok ? mentioned(card, d) : d.error || 'grep failed';
    if (d.ok) draw(card, d);
  }

  // the whole file's definitions, as the data api found them, or why there are none
  function drawFile(card, d) {
    var head = statusHead(card);
    if (d.symbols) {
      head.textContent = d.parser + ' · ' + d.symbols.length + ' definitions';
      return drawSymbols(card.querySelector('.tkt-symbolist-results'), d.point.at, d.symbols);
    }
    head.textContent = d.parser === '' ? 'no parser for this file type' : d.stderr ? 'ctags failed: ' + d.stderr : 'not a file in this repo';
  }

  function init() {
    var tp = window.tkt && window.tkt.microscope, card = document.querySelector('.tkt-card-symbolist');
    if (!tp || !card) return;
    var head = statusHead(card), ui = window.tktUi;
    head.textContent = 'reading the data api';
    ui.busy(head, true);
    pageData(card).then(function (d) { ui.busy(head, false); start(tp, card, d); }, function (e) {
      ui.busy(head, false);
      head.textContent = 'could not read the data api: ' + e.message;
    });
  }

  function start(tp, card, d) {
    var point = d.point;
    if (point && tp.legacy[point.kind]) point.kind = tp.legacy[point.kind];
    card.data = d;
    card.pointText = JSON.stringify(point);
    card.point = point;
    card.symbol = (String(point.site || '').match(/[A-Za-z_]\w*/g) || []).pop() || '';
    card.searches = !!(card.symbol || point.line);
    var view = card.querySelector('.tkt-symbolist-view'), json = card.querySelector('.tkt-symbolist-json');
    json.querySelector('pre').textContent = JSON.stringify(d, null, 2);
    tp.chip(point).then(function (c) { if (c) card.querySelector('.tkt-symbolist-chip').append(c); });
    var label = card.querySelector(':scope > .tkt-card-label'), ctl = window.tkt.ui.cardBar(label).frhs;
    // a file's own view, by its path below this page or in path, searches at grep unless xref asks otherwise
    var q = new URL(location.href).searchParams, detail = /\/symbolist\/./.test(location.pathname) || q.has('path');
    var effort = Math.max(0, Math.min(EFFORT.length - 1, q.has('xref') ? +q.get('xref') || 0 : detail ? 1 : 0));
    ctl.prepend(tp.jsonToggle(view, json));
    if (view.dataset.searchable && !card.searches) return drawFile(card, d);
    finder(card, effort, view.dataset.searchable ? '' : 'xref needs a point at a file in this repo').then(function (buttons) {
      // a point that names a symbol comes with its grep search done, which the json carries
      if (d.files && !q.has('xref')) return shown(card, d);
      if (view.dataset.searchable && effort) buttons[effort - 1].click();
      else if (view.dataset.searchable) statusHead(card).textContent = 'pick a search';
    });
  }

  // after the page's load, so the card's own controls are in place first
  if (document.readyState === 'complete') init(); else window.addEventListener('load', init);
})();
