// rails, a bracket down the left of an element whose nodes fold it, and the one call that gives any element its own
(function () {
  'use strict';
  var ui = window.tktUi;

  // one run of rail into ends, a host's positioned layer: a head elbow at from and a tail elbow reaching to, each tied off with a bullet that calls act
  ui.railRun = function (ends, from, to, act) {
    var run = [], look = act.look || ui.railLook(act.depth), x = act.indent || 0;
    if (ui.rails.modeOf(ends) === 'accent') return railAccent(ends, from, to, act, x);
    function dress(el) { el.style.setProperty('--tkt-rail-w', look.w + 'px'); el.style.setProperty('--tkt-rail-c', look.c); if (x) el.style.marginLeft = x + 'px'; }
    ['head', 'tail'].forEach(function (kind) {
      var elbow = document.createElement('span'), bullet = document.createElement('button');
      elbow.className = 'tkt-rail-end tkt-rail-' + kind;
      elbow._tktRail = act;
      dress(elbow);
      ends.append(elbow);
      bullet.type = 'button';
      // a rail's nodes are for the mouse; the keys reach the same folds through the headings and stubs
      bullet.tabIndex = -1;
      bullet.title = act.title(kind);
      bullet.addEventListener('click', function (e) { e.preventDefault(); act.click(kind); });
      elbow.append(bullet);
      // a short run grows to two elbows, stopping short of whatever its caller says stands below it
      var h = elbow.offsetHeight, at = kind === 'head' ? from : Math.max(to, Math.min(from + h + h, act.below || Infinity)) - h;
      elbow.style.top = at + 'px';
      run.push(kind === 'head' ? at + h : at);
    });
    var tail = ends.lastElementChild, top = from, bottom = run[1] + tail.offsetHeight, pinch = ui.railRun.pinch;
    ends.append(railBrace(top, bottom, tail.offsetWidth, pinch, look));
    ends.lastElementChild._tktRail = act;
    if (x) ends.lastElementChild.style.marginLeft = x + 'px';
    // every pinch can be clicked; only an open, tall run shows its node unhovered
    var mid = document.createElement('span'), bullet = document.createElement('button');
    mid.className = 'tkt-rail-mid' + (act.mid ? ' tkt-rail-mid-' + act.mid.name : act.open && act.open() && run[1] - run[0] >= ui.railRun.midMin ? '' : ' tkt-rail-mid-quiet');
    dress(mid);
    mid.style.top = (top + bottom) / 2 + 'px';
    mid.style.left = -pinch + 'px';
    bullet.type = 'button';
    bullet.tabIndex = -1;
    bullet.title = act.mid ? act.mid.label() + ': ' + act.title('mid') : act.title('mid');
    bullet.addEventListener('click', function (e) { e.preventDefault(); act.click('mid'); });
    mid.append(bullet);
    mid._tktRail = act;
    ends.append(mid);
    run.push(act.depth);
    return run;
  };
  ui.railRun.midMin = 240;
  ui.railRun.pinch = 5;
  ui.railRun.step = 14;
  // a run drawn in the accent mode, a plain left border that thins and fades with depth
  function railAccent(ends, from, to, act, x) {
    var d = Math.max(1, Math.min(4, act.depth || 1)), bar = document.createElement('span');
    bar.className = 'tkt-rail-accent';
    bar.style.top = from + 'px';
    bar.style.height = Math.max(0, to - from) + 'px';
    bar.style.borderLeftWidth = [3, 2, 1.5, 1][d - 1] + 'px';
    bar.style.opacity = [0.8, 0.6, 0.45, 0.3][d - 1];
    if (x) bar.style.marginLeft = x + 'px';
    bar._tktRail = act;
    ends.append(bar);
    // its head, middle and tail fold it as a bracket's nodes do, a double slash showing only under the pointer
    [['head', from], ['mid', (from + Math.max(from, to)) / 2], ['tail', Math.max(from, to)]].forEach(function (p) {
      var node = document.createElement('span'), b = document.createElement('button');
      node.className = 'tkt-rail-node tkt-rail-node-' + p[0];
      node.style.top = p[1] + 'px';
      if (x) node.style.marginLeft = x + 'px';
      b.type = 'button';
      b.tabIndex = -1;
      b.title = p[0] === 'mid' && act.mid ? act.mid.label() + ': ' + act.title('mid') : act.title(p[0]);
      b.addEventListener('click', function (e) { e.preventDefault(); act.click(p[0]); });
      node.append(b);
      node._tktRail = act;
      ends.append(node);
    });
    return [from, to, act.depth];
  }
  // a run drawn as a curly bracket: hooked in at both ends, pinched out to the left at its middle
  function railBrace(top, bottom, width, pinch, look) {
    var NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
    var h = bottom - top, s = look.w / 2, y0 = s, y1 = h - s, m = h / 2, r = Math.min(7, (y1 - y0) / 4), x = pinch + s, w = pinch + width;
    svg.setAttribute('class', 'tkt-rail-brace');
    svg.setAttribute('width', w);
    svg.setAttribute('height', h);
    svg.setAttribute('aria-hidden', 'true');
    svg.style.top = top + 'px';
    svg.style.left = -pinch + 'px';
    path.setAttribute('d', ['M', w, y0, 'Q', x, y0, x, y0 + r, 'L', x, m - r, 'Q', x, m, s, m, 'Q', x, m, x, m + r, 'L', x, y1 - r, 'Q', x, y1, w, y1].join(' '));
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', look.c);
    path.setAttribute('stroke-width', look.w);
    path.setAttribute('stroke-linecap', 'round');
    if (look.dash) path.setAttribute('stroke-dasharray', look.dash);
    svg.append(path);
    return svg;
  }
  // a run fades with depth inside its card, never heavier than the card's border; 1 is the outermost, solid, and deeper ones are dashed
  ui.railLook = function (depth) {
    var d = Math.max(1, Math.min(4, depth || 1));
    return { w: 1, c: 'color-mix(in srgb, var(--tkt-rail) ' + [85, 70, 55, 45][d - 1] + '%, transparent)', dash: d > 1 ? '3 3' : '' };
  };
  // a heading's nesting in its body, 1 for the shallowest level there
  ui.railDepth = function (md, level) {
    var levels = [].map.call(md.querySelectorAll(':scope > .tkt-section-chip'), function (c) { return +c.tagName[1]; });
    return levels.length ? level - Math.min.apply(null, levels) + 1 : 1;
  };
  // the box a rail's runs are placed against: the body when it is set in columns, else the rail's own host
  ui.railBox = function (host) { return host.closest('.tkt-tufte-two') || host; };
  // where els stand in box, a column at a time: each column's top, bottom and left edge, in box's coordinates, with the column's step from the first; one column when box is not set in columns
  ui.railCols = function (box, els) {
    var b = box.getBoundingClientRect(), top0 = b.top + box.clientTop, left0 = b.left + box.clientLeft, n = 1, pitch = 0, inner = left0;
    if (box.matches('.tkt-tufte-two')) {
      var cs = getComputedStyle(box), gap = parseFloat(cs.columnGap) || 0, cw = parseFloat(cs.columnWidth) || 0, pl = parseFloat(cs.paddingLeft) || 0;
      var w = box.clientWidth - pl - (parseFloat(cs.paddingRight) || 0);
      n = cw ? Math.max(1, Math.min(parseInt(cs.columnCount, 10) || 1, Math.floor((w + gap) / (cw + gap)))) : 1;
      pitch = (w + gap) / n;
      inner = left0 + pl;
    }
    var cols = [];
    els.forEach(function (el) {
      [].forEach.call(el.getClientRects(), function (r) {
        if (!r.width && !r.height) return;
        var i = n > 1 ? Math.max(0, Math.min(n - 1, Math.floor((r.left - inner + 2) / pitch))) : 0;
        var c = cols[i] || (cols[i] = { index: i, step: i * pitch, top: Infinity, bottom: -Infinity, left: Infinity });
        c.top = Math.min(c.top, r.top - top0);
        c.bottom = Math.max(c.bottom, r.bottom - top0);
        c.left = Math.min(c.left, r.left - left0);
      });
    });
    return cols.filter(Boolean);
  };
  // a run split over columns: one run per column, the first from where it starts, each marked where it carries on in the next
  ui.railRuns = function (ends, from, cols, act, x) {
    if (!cols.length) cols = [{ index: 0, step: 0, top: from, bottom: from, left: 0 }];
    return cols.map(function (c, k) {
      var look = act.look || ui.railLook(act.depth);
      // a run carried on in a later column keeps its hooks, drawn pale and dotted
      if (k) look = Object.assign({}, look, { c: 'color-mix(in srgb, ' + look.c + ' 55%, transparent)', dash: '1 3' });
      var run = ui.railRun(ends, k ? c.top : from, c.bottom, Object.assign({}, act, { look: look, indent: (act.indent || 0) + x(c) }));
      var heads = ends.querySelectorAll('.tkt-rail-head'), tails = ends.querySelectorAll('.tkt-rail-tail');
      if (k) heads[heads.length - 1].classList.add('tkt-rail-cont');
      if (k < cols.length - 1) tails[tails.length - 1].classList.add('tkt-rail-cont');
      return run;
    });
  };
  // settles a host around its drawn runs
  ui.railPaint = function (host, runs, ends, spare) {
    // a last run taller than its host, as when folded, gets room below so its tail does not overhang, and some to spare unless told how much
    var pad = parseFloat(host.style.paddingBottom) || 0, tails = ends && ends.getClientRects().length ? ends.querySelectorAll('.tkt-rail-tail') : [];
    var need = tails.length ? Math.ceil(runs[runs.length - 1][1] + tails[tails.length - 1].offsetHeight + (spare === undefined ? 6 : spare) - (host.getBoundingClientRect().height - pad)) : 0;
    if (Math.abs(Math.max(0, need) - pad) >= 1) host.style.paddingBottom = need > 0 ? need + 'px' : '';
  };
  // the rails' own folds among nodes: lit, each open one shuts and is marked with by; put out, those by shut open again
  ui.railFolds = function (nodes, on, by) {
    ui.railFolds.hosts(nodes).forEach(function (host) {
      if (on && !host._tktRailFold()) { host._tktRailFold(true); host.dataset.railFolded = by; }
      if (!on && host.dataset.railFolded === by) { host._tktRailFold(false); delete host.dataset.railFolded; }
    });
  };
  ui.railFolds.hosts = function (nodes) {
    var out = [];
    nodes.forEach(function (n) {
      if (n.matches('[data-rail-fold]')) out.push(n);
      out.push.apply(out, n.querySelectorAll('[data-rail-fold]'));
    });
    return out.filter(function (h) { return h._tktRailFold; });
  };

  // an element wrapped and hung off a rail of its own whose nodes fold it, by default hiding it whole; returns the wrap
  ui.rails = function (el, opts) {
    opts = opts || {};
    var shutClass = opts.shutClass || 'tkt-rails-shut', head = opts.head || function () { return el; };
    var title = opts.title || function (shut) { return shut ? 'Expand' : 'Collapse'; };
    var wrap = document.createElement('div'), ends = document.createElement('div');
    wrap.className = 'tkt-rails' + (opts.wrapClass ? ' ' + opts.wrapClass : '');
    ends.className = 'tkt-rail-ends';
    ends.contentEditable = 'false';
    el.before(wrap);
    wrap.append(ends, el);
    // the wrap stands in for the block in its section's indent
    if (el.style.getPropertyValue('--tkt-sec-in')) { wrap.style.setProperty('--tkt-sec-in', el.style.getPropertyValue('--tkt-sec-in')); el.style.removeProperty('--tkt-sec-in'); }
    if (el.classList.contains('tkt-wysiwyg')) { wrap.classList.add('tkt-wysiwyg'); el.classList.remove('tkt-wysiwyg'); }
    wrap.dataset.railFold = '';
    wrap._tktRailFold = function (shut) {
      if (shut === undefined) return el.classList.contains(shutClass);
      el.classList.toggle(shutClass, shut);
      draw();
    };
    // a given depth, else one deeper than the section heading before it
    function depth() {
      if (opts.depth) return opts.depth;
      for (var n = wrap; n; n = n.previousElementSibling) if (/^H[1-6]$/.test(n.tagName)) return ui.railDepth(wrap.parentElement, +n.tagName[1]) + 1;
      return 1;
    }
    function draw() {
      var box = ui.railBox(wrap), b = box.getBoundingClientRect(), top = b.top + box.clientTop, h = head().getClientRects()[0] || head().getBoundingClientRect(), shut = el.classList.contains(shutClass);
      ends.replaceChildren();
      // in columns the runs sit against the columned body, one beside each column the block runs through
      var cols = box === wrap ? [] : ui.railCols(box, [wrap]);
      var fromTop = typeof opts.fromTop === 'function' ? opts.fromTop() : opts.fromTop;
      var from = fromTop ? h.top - top + 2 : h.top - top + h.height / 2 + 2;
      var act = {
        depth: depth(),
        look: opts.look,
        mid: opts.mid,
        open: function () { return !shut; },
        title: function () { return title(shut); },
        click: function () { el.classList.toggle(shutClass); draw(); }
      };
      if (box !== wrap) { wrap.style.paddingBottom = ''; ui.railRuns(ends, from, cols, act, function (c) { return c.left; }); return; }
      // a folded block's bracket already reaches past its line, so it takes no room to spare
      ui.railPaint(wrap, [ui.railRun(ends, from, (el.offsetParent ? el : head()).getBoundingClientRect().bottom - top, act)], ends, shut ? 0 : undefined);
    }
    wrap._tktRailDraw = draw;
    document.addEventListener('tkt-rails-mode', function () { draw(); });
    draw();
    // a resize the rail's own drawing caused is not drawn again, so a layout its runs move cannot feed itself
    var md = wrap.closest('.markdown') || wrap;
    function size() { return [wrap.offsetWidth, wrap.offsetHeight, md.offsetWidth, md.offsetHeight].join(); }
    var drawn = size();
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(function () { if (size() !== drawn) { draw(); drawn = size(); } });
      ro.observe(wrap);
      ro.observe(md);
    }
    return wrap;
  };
  // the rail mode, brackets unless set: in minimal a section has a toggle before its name in place of its run, and blocks keep theirs; in accent every run is a left border
  var MODES = ['brackets', 'minimal', 'accent'], KEY = 'tkt-rails-mode';
  ui.rails.MODES = MODES;
  ui.rails.mode = function (want) {
    var root = document.documentElement;
    if (want === undefined) return root.dataset.tktRails || MODES[0];
    if (MODES.indexOf(want) < 0) throw new Error('no rail mode ' + want);
    root.dataset.tktRails = want;
    try { localStorage.setItem(KEY, want); } catch (e) { /* storage refused */ }
    document.dispatchEvent(new CustomEvent('tkt-rails-mode', { detail: want }));
    return want;
  };
  // the mode an element's rails take: minimal for one set in tufte's columns, else the nearest data-tkt-rails it stands in, else the page's
  ui.rails.modeOf = function (el) {
    if (el.closest('.tkt-tufte-two')) return 'minimal';
    var own = el.closest('[data-tkt-rails]');
    return own && MODES.indexOf(own.dataset.tktRails) >= 0 ? own.dataset.tktRails : ui.rails.mode();
  };
  (function () {
    var kept = null;
    try { kept = localStorage.getItem(KEY); } catch (e) { /* storage refused */ }
    document.documentElement.dataset.tktRails = MODES.indexOf(kept) >= 0 ? kept : MODES[0];
  })();
  // the occlusion a folded block ends in, saying what the fold hides: a button, so the in-place editor leaves it alone, that opens the block again
  ui.rails.more = function (wrap, tip, what) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-fold-more tkt-occlusion';
    b.textContent = '…' + (what ? ' ' + what : '');
    b.title = tip;
    b.contentEditable = 'false';
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); wrap._tktRailFold(!wrap._tktRailFold()); });
    return b;
  };
  // how much a fold hides, as an occlusion says it: none says nothing
  ui.rails.count = function (n, noun) { return n > 0 ? n + ' more ' + noun + (n === 1 ? '' : 's') : ''; };
})();
