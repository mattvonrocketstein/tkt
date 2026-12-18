// tkt.urn.reader, the urn browser's page: kinds, then a kind's newest ids, then what the picked one says, read in place; enter opens its page
(function () {
  'use strict';

  function call(method, params) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return Promise.reject(new Error('no jsonrpc client on this page; is the jsonrpc plugin on?'));
    return rpc.call(method, params, { error: false }).catch(function (e) { throw new Error(e.data || e.message); });
  }

  var known = null;
  function kinds() { return known || (known = call('ui.urns', { all: true })); }

  // the page's one urn socket on the hub, ui's socket opened with the arg urn: a line out is a folder's id, a line back its listing
  var hubSock = null, waiting = {};
  function hubList(under) {
    if (!hubSock) {
      hubSock = window.tkt.ui.hub().then(function (mux) {
        return new Promise(function (ok, fail) {
          var sock = mux.open('ui', 'urn');
          sock.onopen = function () { ok(sock); };
          sock.onerror = function (e) { fail(new Error(e.message || 'the hub refused the urn socket')); };
          sock.onmessage = function (e) {
            var got = JSON.parse(e.data), w = waiting[got.under];
            delete waiting[got.under];
            if (w) (got.error ? w.fail(new Error(got.error)) : w.ok(got.items));
          };
          sock.onclose = function (e) { if (!e.reconnecting) hubSock = null; };
        });
      });
      hubSock.catch(function () { hubSock = null; });
    }
    return hubSock.then(function (sock) {
      return new Promise(function (ok, fail) { waiting[under] = { ok: ok, fail: fail }; sock.send(under); });
    });
  }

  // the tops this page answers with no call: src's browsable providers
  var TOPS = { src: [{ id: 'fs::', label: 'fs', title: 'files on disk below the tracker', branch: true }] };

  // what a kind lists under an id, or at its top: each a leaf, or a branch that lists the next step down
  function listed(kind, under, limit) {
    var base = 'urn:tkt:' + kind + ':', p = under ? { kind: kind, under: under } : { kind: kind };
    if (limit) p.limit = limit;
    var got = !under && TOPS[kind] ? Promise.resolve(TOPS[kind]) : kind === 'src' ? hubList(under) : call('ui.urns', p);
    return got.then(function (ids) {
      return ids.map(function (it) {
        var urn = it.urn || base + window.tkt.urn.encode(it.id), label = it.label || it.id;
        if (it.branch) return { label: label, title: it.title || urn, path: base + it.id, branch: it.id, load: function () { return listed(kind, it.id); } };
        var leaf = { label: label, title: it.title || urn, path: urn, run: urn, pick: { kind: it.kind || kind, ref: urn, item: it } };
        // a comment is drawn as its comment chip, a bot author's chip in it
        var bot = /^bot:(.+)$/.exec(it.login || '');
        if (kind === 'comment') leaf.chip = function () { return window.tkt.ui.comment({ urn: urn, bot: bot && { nick: bot[1], actor: it.actor } }); };
        return leaf;
      });
    });
  }

  function branches() {
    return kinds().then(function (all) {
      return all.map(function (k) {
        return { label: k.kind, path: 'urn:tkt:' + k.kind + ':', load: function () { return listed(k.kind, ''); } };
      });
    });
  }

  var urn = (window.tkt = window.tkt || {}).urn = window.tkt.urn || {};
  // what a urn lists, as the browser's tree has it: a kind's urn its top, a branch's urn the step below it
  urn.listed = function (text) {
    var m = /^(?:urn:(?:tkt:)?)?([^:]+):(.*)$/.exec(String(text || ''));
    if (!m) return Promise.reject(new Error('not a urn: ' + text));
    return listed(m[1], m[2] === '/' ? '' : m[2]);
  };
  // the same tree as an inline selector, with no composer: more.into is where it mounts, and more.pick hears each leaf picked
  urn.selector = function (more) { return window.tkt.ui.selector(Object.assign({ branches: branches() }, more)); };
  // a selector modal over the same tree as a promise of the picked urn's kind, ref and listing, or null; nav is a urn's text after urn:tkt:, opened as deep as it goes and the rest narrowing that branch, focus hears each node the cursor reaches
  urn.pick = function (more) {
    more = Object.assign({}, more);
    var target = more.nav ? 'urn:tkt:' + more.nav + (String(more.nav).indexOf(':') < 0 ? ':' : '') : '';
    delete more.nav;
    // each pick starts from a fresh tree, so a picker closed earlier leaves no open branches or cursor behind
    var old = document.querySelector('dialog[data-selector-key="' + (more.key || 'tkt-urn-pick') + '"]');
    if (old && !old.open) old.remove();
    var got = window.tkt.ui.selector.pick(Object.assign({ key: 'tkt-urn-pick', title: 'Pick a URN', branches: branches() }, more));
    var dialog = document.querySelector('dialog[data-selector-key="' + (more.key || 'tkt-urn-pick') + '"]');
    if (target && dialog && dialog.tktSelector) dialog.tktSelector.reveal(target);
    return got;
  };

  // the kinds people reach for, first and in this order; the rest follow by name
  var FIRST = ['ticket', 'wiki', 'report', 'kanban', 'dboard', 'template', 'comment', 'src'];
  // the kinds whose text is markdown, drawn as the site draws it
  var MARKDOWN = { ticket: 1, wiki: 1, template: 1, comment: 1, mcp: 1 };
  var LIMIT = 300;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function ago(when) {
    var t = Date.parse(String(when).replace(' ', 'T') + 'Z');
    if (isNaN(t)) return '';
    var s = (Date.now() - t) / 1000, steps = [[60, 's'], [60, 'm'], [24, 'h'], [30, 'd'], [12, 'mo'], [Infinity, 'y']], n = s, i;
    for (i = 0; i < steps.length && n >= steps[i][0]; i++) n /= steps[i][0];
    return Math.max(0, Math.floor(n)) + steps[Math.min(i, steps.length - 1)][1];
  }

  function hrefOf(text) {
    var u = urn.parse && urn.parse(text);
    return u && u.href ? u.href() : '';
  }

  urn.reader = function (into, opts) {
    opts = opts || {};
    var root = el('div', 'tkt-urn-reader'),
      side = el('nav', 'tkt-urn-kinds'),
      pane = el('section', 'tkt-urn-list'),
      view = el('article', 'tkt-urn-view'),
      head = el('div', 'tkt-urn-list-head'),
      filter = el('input', 'tkt-urn-filter'),
      list = el('ol', 'tkt-urn-items');
    filter.type = 'search';
    head.appendChild(filter);
    pane.append(head, list);
    root.append(side, pane, view);
    into.appendChild(root);

    var S = { kinds: {}, kind: null, trail: [], items: [], shown: [], cursor: -1, urn: '', token: 0 };

    function focus(at) { if (opts.focus) opts.focus(at); }

    function blank() {
      view.replaceChildren();
      var b = el('div', 'tkt-urn-blank');
      b.append(el('div', 'tkt-urn-blank-glyph', '⌘'), el('p', null, 'Pick something on the left to read it here.'));
      var keys = el('p', 'tkt-urn-keys');
      keys.innerHTML = '<kbd>/</kbd> filter &nbsp; <kbd>↑</kbd><kbd>↓</kbd> move &nbsp; <kbd>⏎</kbd> open its page';
      b.appendChild(keys);
      view.appendChild(b);
    }

    // the kinds rail: those with something to list up top, the empty ones folded away below
    function drawKinds() {
      return kinds().then(function (all) {
        var rank = function (k) { var i = FIRST.indexOf(k.kind); return i < 0 ? FIRST.length : i; };
        all = all.slice().sort(function (a, b) { return rank(a) - rank(b) || a.kind.localeCompare(b.kind); });
        var full = el('div', 'tkt-urn-kinds-full'), more = el('details', 'tkt-urn-kinds-more'), sum = el('summary', null, 'Empty');
        more.appendChild(sum);
        side.replaceChildren(full, more);
        more.hidden = true;
        var queue = all.map(function (k) {
          var b = el('button', 'tkt-urn-kind');
          b.type = 'button';
          b.dataset.kind = k.kind;
          b.classList.toggle('is-on', k.kind === S.kind);
          b.append(el('span', 'tkt-urn-kind-name', k.noun), el('span', 'tkt-urn-kind-n', '…'));
          b.title = 'urn:tkt:' + k.kind + ':';
          b.addEventListener('click', function () { go('urn:tkt:' + k.kind + ':', true); });
          S.kinds[k.kind] = { info: k, button: b };
          full.appendChild(b);
          return k;
        });
        // counted a few at a time: the rpc drops calls when all of them go at once
        function count() {
          var k = queue.shift();
          if (!k) return Promise.resolve();
          var b = S.kinds[k.kind].button;
          return listed(k.kind, '', LIMIT).catch(function () { return []; }).then(function (items) {
            S.kinds[k.kind].count = items.length;
            b.querySelector('.tkt-urn-kind-n').textContent = TOPS[k.kind] ? '' : items.length >= LIMIT ? LIMIT + '+' : String(items.length);
            if (!items.length && !TOPS[k.kind]) {
              more.appendChild(b);
              more.hidden = false;
              sum.textContent = 'Empty (' + (more.children.length - 1) + ')';
            }
          }).then(count);
        }
        for (var i = 0; i < 4; i++) count();
        return all;
      });
    }

    function row(n, i) {
      var li = el('li', 'tkt-urn-item' + (n.load ? ' is-branch' : '')), it = (n.pick && n.pick.item) || {};
      var main = el('div', 'tkt-urn-item-main'), meta = el('div', 'tkt-urn-item-meta');
      var title = it.title && it.title !== n.label ? it.title : '';
      main.appendChild(el('span', 'tkt-urn-item-title', n.load ? n.label + '/' : title || n.label));
      if (title) meta.appendChild(el('code', 'tkt-urn-item-id', S.kind === 'ticket' ? n.label.slice(0, 10) : n.label));
      if (it.status) meta.appendChild(el('span', 'tkt-urn-pill tkt-urn-st-' + String(it.status).toLowerCase(), it.status));
      if (it.login) meta.appendChild(el('span', 'tkt-urn-by', it.login.replace(/^(plugin|bot):/, '')));
      if (it.mtime) { var t = el('time', 'tkt-urn-ago', ago(it.mtime)); t.title = it.mtime; meta.appendChild(t); }
      li.append(main);
      if (meta.childNodes.length) li.appendChild(meta);
      li.dataset.i = i;
      li.title = n.run || n.path;
      li.addEventListener('click', function () { pick(i, true); });
      li.addEventListener('dblclick', function () { open(n); });
      return li;
    }

    function drawList() {
      var q = filter.value.trim().toLowerCase();
      S.shown = S.items.filter(function (n) {
        var it = (n.pick && n.pick.item) || {};
        return !q || [n.label, it.title, it.status, it.login].join(' ').toLowerCase().indexOf(q) >= 0;
      });
      list.replaceChildren();
      if (S.trail.length) {
        var up = el('li', 'tkt-urn-item is-up');
        up.appendChild(el('span', 'tkt-urn-item-title', '↑ ' + (S.trail.length > 1 ? S.trail[S.trail.length - 2].label : S.kind)));
        up.addEventListener('click', function () { S.trail.pop(); loadList(); });
        list.appendChild(up);
      }
      S.shown.forEach(function (n, i) { list.appendChild(row(n, i)); });
      if (!S.shown.length) list.appendChild(el('li', 'tkt-urn-none', q ? 'Nothing matches “' + q + '”.' : 'Nothing here.'));
      mark();
    }

    function mark() {
      [].forEach.call(list.querySelectorAll('.tkt-urn-item[data-i]'), function (li) {
        var on = S.shown[+li.dataset.i] && (S.shown[+li.dataset.i].run === S.urn || +li.dataset.i === S.cursor);
        li.classList.toggle('is-on', !!on);
        if (+li.dataset.i === S.cursor) li.scrollIntoView({ block: 'nearest' });
      });
    }

    function loadList() {
      var k = S.kinds[S.kind], last = S.trail[S.trail.length - 1];
      filter.placeholder = 'Filter ' + ((k && k.info.noun) || S.kind) + 's…';
      list.replaceChildren(el('li', 'tkt-urn-none', 'Loading…'));
      var token = ++S.token;
      return (last ? last.load() : listed(S.kind, '', LIMIT)).then(function (items) {
        if (token !== S.token) return;
        S.items = items;
        S.cursor = -1;
        drawList();
      }, function (e) {
        if (token === S.token) list.replaceChildren(el('li', 'tkt-urn-none', e.message));
      });
    }

    function setKind(kind) {
      [].forEach.call(side.querySelectorAll('.tkt-urn-kind'), function (b) { b.classList.toggle('is-on', b.dataset.kind === kind); });
      if (kind === S.kind) return Promise.resolve();
      S.kind = kind;
      S.trail = [];
      filter.value = '';
      return loadList();
    }

    // the urn the address names after its #: a kind alone lists it, anything more is read too
    function go(text, push) {
      var m = /^urn:tkt:([^:#;]+):(.*)$/.exec(text || '');
      if (!m) { blank(); focus(''); return; }
      if (push !== undefined && location.hash.slice(1) !== text) history[push ? 'pushState' : 'replaceState'](null, '', location.pathname + location.search + '#' + text);
      setKind(m[1]).then(function () {
        if (m[2]) read(text); else { S.urn = ''; blank(); mark(); focus('urn:tkt:' + m[1] + ':'); }
      });
    }

    function pick(i, push) {
      var n = S.shown[i];
      if (!n) return;
      S.cursor = i;
      if (n.load) { S.trail.push(n); loadList(); return; }
      go(n.run, push);
    }

    function open(n) {
      var at = n && (n.run || n.path), href = at && hrefOf(at);
      if (href) location.assign(href);
    }

    function read(text) {
      S.urn = text;
      mark();
      focus(text);
      var k = S.kinds[S.kind], noun = (k && k.info.noun) || S.kind, href = hrefOf(text), token = ++S.token;
      var n = S.items.find(function (x) { return x.run === text; }), it = (n && n.pick && n.pick.item) || {};
      view.replaceChildren();
      var top = el('header', 'tkt-urn-view-head');
      var crumb = el('div', 'tkt-urn-view-noun', noun);
      var h = el('h2', 'tkt-urn-view-title', it.title || (n && n.label) || text.replace(/^urn:tkt:[^:]+:/, ''));
      var line = el('div', 'tkt-urn-view-line');
      var code = el('code', 'tkt-urn-view-urn', text);
      var copy = el('button', 'tkt-urn-btn', 'Copy');
      copy.type = 'button';
      copy.addEventListener('click', function () {
        navigator.clipboard.writeText(text).then(function () { copy.textContent = 'Copied'; setTimeout(function () { copy.textContent = 'Copy'; }, 1200); });
      });
      line.append(code, copy);
      if (href) {
        var a = el('a', 'tkt-urn-btn tkt-urn-btn-go', 'Open ' + noun + ' →');
        a.href = href;
        line.appendChild(a);
      }
      top.append(crumb, h, line);
      var body = el('div', 'tkt-urn-view-body', '');
      body.appendChild(el('div', 'tkt-urn-none', 'Reading…'));
      view.append(top, body);
      call('ui.resolve', { urn: text }).then(function (r) {
        if (token !== S.token) return;
        var t = typeof r.text === 'string' ? r.text : JSON.stringify(r.text, null, 2);
        if (MARKDOWN[S.kind] || /^#\s/.test(t)) {
          return window.tkt.ui.markdown(t).then(function (html) {
            if (token !== S.token) return;
            body.replaceChildren();
            var md = el('div', 'markdown');
            md.innerHTML = html;
            if (md.children.length === 1 && md.firstElementChild.classList.contains('markdown')) md = md.firstElementChild;
            // the body's own title and, for a ticket, its one-row summary table become the header's title and pills
            var first = md.firstElementChild;
            if (first && first.tagName === 'H1') { h.textContent = first.textContent; first.remove(); }
            first = md.firstElementChild;
            var table = first && (first.tagName === 'TABLE' ? first : first.querySelector(':scope > table'));
            var cells = table && table.rows.length === 1 ? [].map.call(table.rows[0].cells, function (c) { return c.textContent.trim(); }) : null;
            if (S.kind === 'ticket' && cells && cells.length >= 4) {
              first.remove();
              var pills = el('div', 'tkt-urn-view-pills');
              cells.slice(1, -1).forEach(function (c, i) {
                if (c) pills.appendChild(el('span', 'tkt-urn-pill' + (i === 0 ? ' tkt-urn-st-' + c.toLowerCase() : ''), c));
              });
              top.insertBefore(pills, line);
            }
            body.appendChild(md);
          });
        }
        var pre = el('pre', 'tkt-urn-view-pre', t);
        body.replaceChildren(pre);
      }).catch(function (e) {
        if (token !== S.token) return;
        var msg = el('div', 'tkt-urn-noread');
        msg.append(el('p', null, 'No preview for a ' + noun + '.'), el('p', 'tkt-urn-why', e.message));
        if (href) { var a = el('a', null, 'Open its page instead →'); a.href = href; msg.appendChild(a); }
        body.replaceChildren(msg);
      });
    }

    filter.addEventListener('input', function () { S.cursor = -1; drawList(); });
    var moving = null;
    // the page's keys while nothing else holds focus, as well as inside the reader
    document.addEventListener('keydown', function (e) {
      if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return;
      var free = e.target === document.body || root.contains(e.target);
      if (!free) return;
      var inFilter = e.target === filter, key = e.key;
      if (inFilter && key === 'Escape') { filter.value = ''; drawList(); filter.blur(); return; }
      if (inFilter && !/^(ArrowUp|ArrowDown|Enter)$/.test(key)) return;
      if (key === 'ArrowDown') step(1);
      else if (key === 'ArrowUp') step(-1);
      else if (key === 'Enter') {
        var n = S.shown[S.cursor];
        if (n && n.load) pick(S.cursor, true); else open(n || S.items.find(function (x) { return x.run === S.urn; }));
      } else if (key === 'Backspace' && S.trail.length) { S.trail.pop(); loadList(); }
      else return;
      e.preventDefault();
    });
    function step(by) {
      if (!S.shown.length) return;
      S.cursor = Math.max(0, Math.min(S.shown.length - 1, S.cursor + by));
      mark();
      var n = S.shown[S.cursor];
      clearTimeout(moving);
      if (!n.load) moving = setTimeout(function () { go(n.run, false); }, 120);
    }
    document.addEventListener('keydown', function (e) {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
      e.preventDefault();
      filter.focus();
    });
    root.tabIndex = -1;
    window.addEventListener('popstate', function () { go(decodeURIComponent(location.hash.slice(1))); });

    blank();
    drawKinds().then(function (all) {
      var at = decodeURIComponent(location.hash.slice(1));
      go(at || 'urn:tkt:' + all[0].kind + ':', at ? undefined : false);
    });
    return root;
  };

  // the cursor's node as the locbar's urn: a leaf's own, a kind's list as its root, the tree's top as the tracker's
  function track(card, at) {
    card.setAttribute('data-tkt-subtitle-urn', (at || 'urn:tkt:/').replace(/(.):$/, '$1'));
  }

  // the submenu's handle as a dropdown, as the hub's is: the resource icon and the page's name, holding its permalink; what the handle held goes far right
  function handle() {
    var ui = window.tkt.ui, bar = ui.submenu && ui.submenu.group && ui.submenu.bar();
    if (!bar || bar.handle.querySelector(':scope > .tkt-urn-handle')) return;
    [].forEach.call(bar.flhs.querySelectorAll(':scope > .tkt-submenu-preamble'), function (n) { n.remove(); });
    ui.submenu.handle({ className: 'tkt-urn-handle', label: 'URN browser', permalink: { href: location.pathname, title: 'Copy the urn browser’s address' } });
  }

  function start() {
    var card = document.querySelector('.tkt-ui-urn');
    if (!card) return;
    window.tkt.ui.spa(card);
    track(card, null);
    var body = card.querySelector('.tkt-card-body') || card;
    urn.reader(body, { focus: function (at) { track(card, at); } });
    setTimeout(handle, 0);
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
