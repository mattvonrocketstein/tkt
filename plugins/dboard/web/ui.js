// a dboard's card from its config: a grid of containers, each a treegrid with the standard tree keys
(function () {
  'use strict';
  var tkt = window.tkt = window.tkt || {}, ui = tkt.ui;
  var CHIPS = { ticket: 'ticket', wiki: 'wiki', git: 'src', fs: 'src', jobs: 'job' };

  // the chips but a wiki page's are short: ids and paths cut down, each whole on hover
  function chip(kind, r) {
    if (kind === 'wiki') return ui.wiki({ name: r.id, title: r.title, mtime: r.mtime, tags: r.tags });
    // a kind ui draws no chip of its own is its urn's ref chip
    if (kind === 'mcp' && tkt.ref) return tkt.ref.chip(r.urn, null, { clip: true });
    return ui.chip(CHIPS[kind] || kind, Object.assign(kind === 'ticket' ? { icon: true } : {}, r, { short: true }));
  }

  function group(label, path, kids, href) { return kids.length ? [{ name: label, path: path, kids: kids, href: href || undefined }] : null; }

  // the whole listing a pane shows the newest of: a kind's as the recent api reads it, unlimited; a urn's view, else its kind's list page
  var LISTS = { ticket: 'ticket/?', wiki: 'wiki/?', git: 'src/?provider=git&', fs: 'src/?provider=fs&', jobs: 'jobs/?' };
  function whole(c) {
    if (c.type === 'kind') return LISTS[c.kind] ? tkt.urn.site + '/ext/tkt/plugin/' + LISTS[c.kind] + 'sort=-mtime' : '';
    var u = tkt.urn.parse(c.urn.replace(/:?\/\*$/, ''));
    if (!u) return '';
    var list = (tkt.urn.routes(u.kind) || {}).list;
    return (u.id && u.href()) || (list ? tkt.urn.site + list : '');
  }

  // the urn browser's node as a treegrid row: a leaf as its own chip, else its kind's; a branch as its label
  function urnRow(n) {
    if (!n.pick) return { name: n.label, path: n.path };
    return { name: '', path: n.path, lead: n.chip ? n.chip() : chip(n.pick.kind, n.pick.item) };
  }

  // each container type: its spec and the dboard api's data to a promise of its treegrid's nodes, or null for nothing to show; a plugin's own types, set under tkt.dboardTypes before or after this runs, stand beside these
  var TYPES = tkt.dboardTypes = Object.assign(tkt.dboardTypes || {}, {
    kind: function (c, got) {
      var rows = ((got.kinds || {})[c.kind] || []).filter(function (r) { return r.mtime; });
      return Promise.resolve(group(c.label || c.kind, c.kind, rows.map(function (r, i) {
        return { name: '', path: c.kind + '/' + i, lead: chip(c.kind, r) };
      }), whole(c)));
    },
    urn: function (c) {
      // a pane whose listing or chips fail shows nothing, so the others still draw
      return tkt.urn.listed(c.urn).then(function (got) {
        return group(c.label || c.urn, c.urn, (c.limit && !c.paged ? got.slice(0, c.limit) : got).map(urnRow), whole(c));
      }).catch(function (e) {
        if (window.console) console.warn('dboard: pane ' + c.urn + ' left out', e);
        return null;
      });
    }
  });

  // a session container's channel in the session widget, in its cell; it is no treegrid, so the arrows pass it by
  function sessionPane(cell, c) {
    var at = ((document.querySelector('script[src*="/session/session.js"]') || {}).src || '').replace(/\/session\/session\.js.*$/, '/ui');
    cell.replaceChildren();
    cell.classList.remove('tkt-dboard-pending');
    cell.classList.add('tkt-dboard-session');
    ui.frameCard(c.label || c.channel, c.src, { key: 'dboard-' + c.channel, ready: 'message', into: cell });
    if (!window.tktIrcFrame && at) document.head.appendChild(Object.assign(document.createElement('script'), { src: at + '/frame.js' })).dataset.css = at + '/gamja.css';
  }

  function shown(g) { return [].filter.call(g.el.tBodies[0].rows, function (r) { return !r.hidden; }); }
  function head(g) { return g.el.tBodies[0].rows[0]; }
  function go(tr) { if (tr) { tr.focus(); tr.scrollIntoView({ block: 'nearest' }); } }

  // the pane the arrow points at from this one, among those sharing its row or column; past the edge it wraps to the far end of that line
  var DIRS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  function toward(grids, from, key) {
    var d = DIRS[key], flat = d[0] !== 0, box = function (g) { return g.el.closest('.tkt-dboard-cell').getBoundingClientRect(); };
    var o = box(from), om = flat ? o.left + o.width / 2 : o.top + o.height / 2, best = null, wrap = null;
    grids.forEach(function (g) {
      if (g === from) return;
      var r = box(g);
      var shared = flat ? Math.min(r.bottom, o.bottom) - Math.max(r.top, o.top) : Math.min(r.right, o.right) - Math.max(r.left, o.left);
      if (shared <= 0) return;
      var along = ((flat ? r.left + r.width / 2 : r.top + r.height / 2) - om) * (d[0] + d[1]);
      if (along > 0) { if (!best || along < best.s) best = { g: g, s: along }; }
      else if (!wrap || along < wrap.s) wrap = { g: g, s: along };
    });
    return (best || wrap || {}).g;
  }

  // the row of a pane nearest the height of the row being left
  function level(g, tr) {
    var y = tr.getBoundingClientRect().top, best = null;
    shown(g).forEach(function (r) { var dy = Math.abs(r.getBoundingClientRect().top - y); if (!best || dy < best.d) best = { r: r, d: dy }; });
    return best && best.r;
  }

  // a pane is one column of rows: the arrows walk it and run on into the pane they point at; escape climbs to its head, then out
  function chain(grids) { grids.forEach(function (g) { wire(grids, g); }); }
  function wire(grids, g) {
    (function () {
      var own = g.el._tktKey;
      g.el._tktKey = function (e, tr) {
        var rows = shown(g), at = rows.indexOf(tr), to;
        if (e.key === 'ArrowDown' && at < rows.length - 1) { go(rows[at + 1]); return true; }
        if (e.key === 'ArrowUp' && at > 0) { go(rows[at - 1]); return true; }
        if (e.key === 'ArrowDown') { to = toward(grids, g, e.key); go(to ? head(to) : rows[0]); return true; }
        if (e.key === 'ArrowUp') { to = toward(grids, g, e.key); go(to ? shown(to).pop() : rows[rows.length - 1]); return true; }
        if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { to = toward(grids, g, e.key); if (to) go(level(to, tr)); return true; }
        if (e.key === 'Home') { go(rows[0]); return true; }
        if (e.key === 'End') { go(rows[rows.length - 1]); return true; }
        if (e.key === 'Escape') {
          if (at > 0) go(rows[0]); else if (ui.keys && ui.keys.bar) ui.keys.bar(tr); else tr.blur();
          return true;
        }
        return own(e, tr);
      };
    })();
  }

  // a pane's treegrid in its cell; a paged one shows limit rows of its group at a time, with a pager under it that redraws the grid in place
  function pane(cell, c, nodes, grids) {
    var g = {}, size = c.paged && c.limit, top = nodes[0], all = (top && top.kids) || [], page = 0;
    var pager = size && all.length > size ? document.createElement('nav') : null;
    function step(label, to, on) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'tkt-dboard-page';
      b.textContent = label;
      b.disabled = !on;
      b.addEventListener('click', function () { page = to; draw(); pager.querySelector('button:not([disabled])').focus(); });
      return b;
    }
    function draw() {
      var shown = pager ? [Object.assign({}, top, { kids: all.slice(page * size, (page + 1) * size) })] : nodes;
      cell.replaceChildren();
      var t = ui.treegrid(cell, { nodes: shown, label: c.label || c.urn || c.kind });
      t.open(true);
      g.el = t.el;
      if (g.wired) wire(grids, g);
      if (!pager) return;
      var at = document.createElement('span'), last = Math.ceil(all.length / size) - 1;
      at.textContent = (page * size + 1) + '–' + Math.min((page + 1) * size, all.length) + ' of ' + all.length;
      pager.className = 'tkt-dboard-pager';
      pager.replaceChildren(step('‹', page - 1, page > 0), at, step('›', page + 1, page < last));
      cell.append(pager);
    }
    draw();
    // a paged pane keeps its first page's height, so a short last page moves no pane around it
    if (pager) cell.style.minHeight = cell.offsetHeight + 'px';
    g.wired = true;
    return g;
  }


  var LEAST = 48;
  function fr(w) { return 'minmax(0, ' + w + 'fr)'; }

  // a board's grips in its gaps: one along a pane's right edge moves the column line there, one along its bottom sets its height; a double click puts it back, and what the drags leave is kept under key
  function sizer(box, flow, key, n) {
    var s = {}, grips = [], dragging = false, queued = 0, first = flow.style.gridTemplateColumns;
    try { s = JSON.parse(localStorage.getItem(key) || '{}') || {}; } catch (e) {}
    s.h = s.h || {};
    function keep() { try { localStorage.setItem(key, JSON.stringify(s)); } catch (e) {} }
    function cells() { return [].filter.call(flow.children, function (n) { return n.classList.contains('tkt-dboard-cell'); }); }
    function tracks() { return getComputedStyle(flow).gridTemplateColumns.split(' ').map(parseFloat); }
    if (s.cols && s.cols.length === n) flow.style.gridTemplateColumns = s.cols.map(fr).join(' ');
    cells().forEach(function (cell) {
      var h = s.h[cell.dataset.tktPane];
      if (h) { cell.style.height = h + 'px'; cell.classList.add('tkt-dboard-sized'); }
    });

    function drag(grip, move, done) {
      grip.addEventListener('pointerdown', function (e) {
        if (e.button) return;
        e.preventDefault();
        grip.setPointerCapture(e.pointerId);
        grip.classList.add('is-dragging');
        dragging = true;
        var x0 = e.clientX, y0 = e.clientY, l0 = grip.offsetLeft, t0 = grip.offsetTop;
        function on(p) { var d = move(p.clientX - x0, p.clientY - y0); grip.style.left = l0 + d[0] + 'px'; grip.style.top = t0 + d[1] + 'px'; }
        function up() {
          grip.removeEventListener('pointermove', on);
          grip.removeEventListener('pointerup', up);
          dragging = false;
          done();
          keep();
          place();
        }
        grip.addEventListener('pointermove', on);
        grip.addEventListener('pointerup', up);
      });
    }

    function grip(side, at) {
      var el = document.createElement('div');
      el.className = 'tkt-dboard-grip is-' + side;
      el.title = 'Drag to resize, double-click to reset';
      Object.keys(at).forEach(function (k) { el.style[k] = at[k] + 'px'; });
      box.append(el);
      grips.push(el);
      return el;
    }

    // the column line after track b, moved by dx: the tracks on each side scale together, none below the least width
    function column(b, at) {
      var el = grip('e', at), w0;
      drag(el, function (dx) {
        w0 = w0 || tracks();
        var left = w0.slice(0, b + 1), right = w0.slice(b + 1), sum = function (a) { return a.reduce(function (x, y) { return x + y; }, 0); };
        var L = sum(left), R = sum(right), lo = LEAST / Math.min.apply(null, left), ro = LEAST / Math.min.apply(null, right);
        dx = Math.max(L * lo - L, Math.min(dx, R - R * ro));
        flow.style.gridTemplateColumns = w0.map(function (w, i) { return fr(i <= b ? w * (L + dx) / L : w * (R - dx) / R); }).join(' ');
        return [dx, 0];
      }, function () { w0 = null; s.cols = tracks().map(Math.round); });
      el.addEventListener('dblclick', function () { delete s.cols; flow.style.gridTemplateColumns = first; keep(); place(); });
    }

    function height(cell, at) {
      var el = grip('s', at), h0, name = cell.dataset.tktPane;
      drag(el, function (dx, dy) {
        h0 = h0 || cell.offsetHeight;
        var h = Math.max(LEAST, h0 + dy);
        cell.style.minHeight = '';
        cell.style.height = h + 'px';
        cell.classList.add('tkt-dboard-sized');
        return [0, h - h0];
      }, function () { h0 = null; s.h[name] = cell.offsetHeight; });
      el.addEventListener('dblclick', function () { delete s.h[name]; cell.style.height = ''; cell.classList.remove('tkt-dboard-sized'); keep(); place(); });
    }

    // the grips drawn again where the panes now sit; a newspaper has none
    function place() {
      grips.forEach(function (el) { el.remove(); });
      grips = [];
      var cs = getComputedStyle(flow);
      if (cs.display !== 'grid' || !box.contains(flow)) return;
      var cg = parseFloat(cs.columnGap) || 0, rg = parseFloat(cs.rowGap) || 0, x = flow.offsetLeft + parseFloat(cs.paddingLeft);
      var ends = tracks().map(function (w) { x += w; var e = x; x += cg; return e; });
      cells().forEach(function (cell) {
        var l = cell.offsetLeft, t = cell.offsetTop, w = cell.offsetWidth, h = cell.offsetHeight, b = 0;
        ends.forEach(function (e, i) { if (Math.abs(e - l - w) < Math.abs(ends[b] - l - w)) b = i; });
        if (b < ends.length - 1) column(b, { left: l + w + cg / 2 - 4, top: t, height: h });
        height(cell, { left: l, top: t + h + rg / 2 - 4, width: w });
      });
    }
    function soon() { if (!queued && !dragging) queued = requestAnimationFrame(function () { queued = 0; place(); }); }
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(soon);
      ro.observe(flow);
      cells().forEach(function (cell) { ro.observe(cell); });
    }
    new MutationObserver(soon).observe(flow, { childList: true, attributes: true, attributeFilter: ['class'] });
    soon();
  }

  // a dboard's grid from its config, for the card its page drew
  tkt.dboard = function (spec) {
    spec = spec || {};
    var g = spec.grid || {}, box = document.createElement('div'), flow = box.appendChild(document.createElement('div'));
    box.className = 'tkt-dboard';
    flow.className = 'tkt-dboard-grid';
    // as a list the panes sit where the grid's areas put them, one column without areas; as a newspaper they flow inside the scroller, columns its most
    if (g.areas) {
      flow.style.gridTemplateColumns = 'repeat(' + (g.columns || 1) + ', minmax(0, 1fr))';
      flow.style.gridTemplateAreas = g.areas.map(function (a) { return '"' + a + '"'; }).join(' ');
    }
    if (g.columns) flow.style.setProperty('--tkt-newspaper-n', g.columns);
    // the lamp between the two, a board without areas starting as a newspaper; each board keeps its own choice
    if (ui.newspaperToggle) box.lamp = ui.newspaperToggle({ key: 'tkt-dboard-flow:' + (spec.label || location.pathname), on: !g.areas, lists: function () { return [flow]; } });
    var containers = spec.containers || [];
    var kinds = containers.filter(function (c) { return c.type === 'kind'; }).map(function (c) { return c.kind; });
    var api = spec.api ? spec.api + (spec.api.indexOf('?') < 0 ? '?' : '&') : '';
    // each pane holds its place and draws as its own data comes, so a slow one keeps no other waiting
    var grids = [], cells = containers.map(function (c) {
      var cell = document.createElement('section');
      cell.className = 'tkt-dboard-cell tkt-dboard-pending';
      cell.className += ' tkt-newspaper-item';
      if (g.areas && c.area) cell.style.gridArea = c.area;
      cell.dataset.tktPane = c.area || c.label || c.urn || c.kind || c.channel || '';
      cell.textContent = (c.label || c.urn || c.kind) + '…';
      flow.append(cell);
      return cell;
    });
    sizer(box, flow, 'tkt-dboard-size:' + (spec.label || location.pathname), g.areas ? g.columns || 1 : 1);
    if (ui.thinking) ui.thinking(true, box);
    var kindData = kinds.length ? fetch(api + 'kinds=' + encodeURIComponent(kinds.join(',')), { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : {}; }, function () { return {}; }) : Promise.resolve({});
    Promise.all(containers.map(function (c, i) {
      if (c.type === 'session') { if (c.src) sessionPane(cells[i], c); else cells[i].remove(); return null; }
      var made = c.type === 'kind' ? kindData.then(function (got) { return TYPES.kind(c, got); }) : TYPES[c.type] ? Promise.resolve().then(function () { return TYPES[c.type](c, {}); }) : Promise.resolve(null);
      // a pane whose type fails is left out, so the others still draw
      return made.catch(function (e) { if (window.console) console.warn('dboard: pane ' + (c.label || c.type) + ' left out', e); return null; }).then(function (nodes) {
        if (!nodes) { cells[i].remove(); return; }
        cells[i].classList.remove('tkt-dboard-pending');
        var g = pane(cells[i], c, nodes, grids);
        grids.push(g);
        wire(grids, g);
      });
    })).then(function () {
      if (ui.thinking) ui.thinking(false, box);
      if (!grids.length) box.replaceChildren(document.createTextNode('Nothing has changed yet.'));
    });
    return box;
  };

  // a board's lamp among its card's controls; a spa card's controls go with its header, so there it sits on the submenu's right
  function lamp(box) {
    var card = box.closest('.tkt-card'), label = card && card.querySelector(':scope > .tkt-card-label'), spa = false;
    if (!box.lamp || !label) return;
    try { spa = !!JSON.parse(card.dataset.tktCard || '{}').spa; } catch (e) { /* no spec */ }
    if (spa && ui.submenu) ui.submenu({ rhs: [box.lamp] }); else ui.cardBar(label).frhs.prepend(box.lamp);
  }

  // a page's dboards, each a holder of its config's api, become their grids
  function mount() {
    document.querySelectorAll('[data-tkt-dboard]').forEach(function (el) {
      fetch(el.dataset.api, { headers: { Accept: 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (spec) {
          var box = tkt.dboard(spec);
          el.replaceWith(box);
          lamp(box);
        });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();
