// a src file page as a code browser: its text highlighted by prism, each name in its code a link to where symbolist.define finds it defined, or at a definition to its usages
(function () {
  // the rules that land on one place, as xref.resolve names them; ranked asks, external and none say why not
  var LANDS = { 'same-file': 1, imported: 1, included: 1, only: 1 };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function note(msg, tone) { if (window.tktUi && window.tktUi.toast) window.tktUi.toast(msg, tone || 'info'); }

  // a src urn's id, without its kind or its lines
  function srcId(urn) { return String(urn).replace(/^urn:tkt:src:/, '').replace(/[#;].*$/, ''); }
  function pathOf(id) { return id.replace(/^[a-z]+:[^:]*:/, ''); }

  // the page of a file in the same provider and ref as this one, at a line
  function fileHref(here, path, line) { return window.tkt.symbolist.srcHref(here.replace(/[^:]*$/, '') + path, line); }

  // prism's name for a file's language, by its extension, a template's by its inner one
  var LANG = {
    py: 'python', js: 'javascript', mjs: 'javascript', ts: 'typescript', jsx: 'jsx', tsx: 'tsx', sh: 'bash', bash: 'bash',
    c: 'c', h: 'cpp', cc: 'cpp', cpp: 'cpp', hpp: 'cpp', cxx: 'cpp', go: 'go', rs: 'rust', java: 'java', rb: 'ruby',
    json: 'json', yml: 'yaml', yaml: 'yaml', toml: 'toml', css: 'css', html: 'markup', xml: 'markup', svg: 'markup',
    sql: 'sql', lua: 'lua', mk: 'makefile', md: 'markdown', swift: 'swift', kt: 'kotlin', glsl: 'glsl', frag: 'glsl', vert: 'glsl'
  };
  function language(path) {
    var name = path.split('/').pop().replace(/\.j2$/, ''), ext = name.indexOf('.') < 0 ? '' : name.split('.').pop().toLowerCase();
    return name === 'Makefile' ? 'makefile' : LANG[ext] || '';
  }

  // the text highlighted by prism, once its grammar is in; plain when prism or the grammar is not to be had
  function highlight(code, path) {
    var P = window.Prism, lang = language(path);
    if (!P || !lang) return Promise.resolve();
    code.classList.add('language-' + lang);
    var ready = P.languages[lang] || !P.plugins.autoloader ? Promise.resolve()
      : new Promise(function (ok) { P.plugins.autoloader.loadLanguages([lang], ok, ok); });
    return ready.then(function () { if (P.languages[lang]) P.highlightElement(code); });
  }

  // B1: a mark where each line starts, and each name outside comments and strings a span to click, inside prism's tokens
  function lines(code) {
    var walk = document.createTreeWalker(code, NodeFilter.SHOW_TEXT), texts = [], line = 1;
    while (walk.nextNode()) texts.push(walk.currentNode);
    code.prepend(mark(1));
    texts.forEach(function (t) {
      var prose = t.parentNode.closest && t.parentNode.closest('.token.comment, .token.string, .token.triple-quoted-string');
      var out = document.createDocumentFragment(), s = t.data, last = 0;
      s.replace(/\n|[A-Za-z_]\w*/g, function (hit, at) {
        if (at > last) out.append(s.slice(last, at));
        last = at + hit.length;
        if (hit === '\n') return out.append('\n', mark(++line));
        if (prose) return out.append(hit);
        var span = el('span', 'tkt-sym', hit);
        span.dataset.line = line;
        out.append(span);
      });
      if (last < s.length) out.append(s.slice(last));
      t.replaceWith(out);
    });
  }
  function mark(n) { var m = el('span', 'tkt-sym-mark'); m.dataset.line = n; return m; }

  // the line or lines the hash names, scrolled to and marked
  function land(code) {
    var m = /^#L(\d+)(?:-L(\d+))?/.exec(location.hash);
    span(code, m && +m[1], m && +(m[2] || m[1]), true);
  }
  function markAt(code, n) { return code.querySelector('.tkt-sym-mark[data-line="' + n + '"]'); }

  // B4: lines a to b marked by a bar behind them and, where they can be picked and not bare, a handle beside them; none when a is none
  function span(code, a, b, scroll, bare) {
    var pre = code.closest('pre'), at = a && markAt(code, a), bar = pre.querySelector('.tkt-sym-here') || el('div', 'tkt-sym-here');
    if (code._tktHandle) code._tktHandle.remove();
    code._tktHandle = null;
    code._tktSpan = at ? a + '-' + b : '';
    if (!at) return bar.remove();
    var last = markAt(code, b) || at, next = markAt(code, b + 1), box = pre.getBoundingClientRect(), from = at.getBoundingClientRect().top;
    var top = from - box.top + pre.scrollTop;
    var height = (next ? next.getBoundingClientRect().top : last.getBoundingClientRect().top + (parseFloat(getComputedStyle(code).lineHeight) || 18)) - from;
    bar.dataset.line = a;
    bar.style.top = top + 'px';
    bar.style.height = height + 'px';
    if (!bar.isConnected) pre.append(bar);
    var h = !bare && handle(code, a, b), held = pre.parentElement;
    if (h && held) {
      held.classList.add('tkt-sym-held');
      h.style.top = pre.offsetTop + top + 'px';
      h.style.left = pre.offsetLeft + 'px';
      h.hidden = pre.style.display === 'none';
      held.append(h);
      code._tktHandle = h;
    }
    if (scroll) glide(from + scrollY - innerHeight / 2 + Math.min(height, innerHeight / 2) / 2);
  }

  // the line whose mark is the last at or above y
  function lineAt(code, y) {
    var marks = code.querySelectorAll('.tkt-sym-mark'), lo = 0, hi = marks.length - 1;
    if (hi < 0) return 0;
    while (lo < hi) {
      var mid = (lo + hi + 1) >> 1;
      if (marks[mid].getBoundingClientRect().top <= y) lo = mid; else hi = mid - 1;
    }
    return +marks[lo].dataset.line;
  }

  // B4: a run of lines picked by a drag down the gutter, or by a click on a line and then a shift-click on another; o says where its permalink goes and what its handle does
  function pickLines(here, code, o) {
    var anchor = 0, pre = code.closest('pre');
    code._tktLines = Object.assign({ here: here }, o);
    // the handle drawn once the pick is done, not at each line a drag passes
    function choose(a, b, done) {
      var lo = Math.min(a, b), hi = Math.max(a, b);
      if (done || code._tktSpan !== lo + '-' + hi) span(code, lo, hi, false, !done);
      if (done && o.chosen) o.chosen(lo, hi);
    }
    // the handle steps aside while the code editor stands in for the code
    ['tkt-easymde-open', 'tkt-easymde-close'].forEach(function (t) {
      pre.addEventListener(t, function () { if (code._tktHandle) code._tktHandle.hidden = t === 'tkt-easymde-open'; });
    });
    // a press in the gutter, or a shift-press once a line is clicked and no text is selected; any other press selects text as ever
    code.addEventListener('mousedown', function (e) {
      var gutter = e.target.closest && e.target.closest('.tkt-sym-mark'), quiet = !String(window.getSelection() || '');
      if (e.button || !gutter && !(e.shiftKey && anchor && quiet)) return;
      e.preventDefault();
      var line = lineAt(code, e.clientY);
      if (!(e.shiftKey && anchor)) anchor = line;
      if (!gutter) return choose(anchor, line, true);
      choose(anchor, line, false);
      function move(ev) { choose(anchor, lineAt(code, ev.clientY), false); }
      function up(ev) {
        document.removeEventListener('mousemove', move);
        document.removeEventListener('mouseup', up);
        choose(anchor, lineAt(code, ev.clientY), true);
      }
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
    });
    code.addEventListener('click', function (e) {
      if (!e.shiftKey && !String(window.getSelection() || '') && !e.target.closest('.tkt-sym-mark')) anchor = lineAt(code, e.clientY);
    });
  }

  // the text of lines a to b
  function textOf(code, a, b) {
    var first = code._tktFirst || 1;
    return code.textContent.split('\n').slice(a - first, b - first + 1).join('\n');
  }

  // the definition line a sits in, as symbolist.define finds it from a line with no name: its name, scope, kind and lines
  function enclosing(here, a) {
    return window.tkt.rpc.call('planner.symbolist.define', { point: { at: here, line: a } }).then(function (r) {
      if (!r || !r.ok || !r.name) throw new Error('line ' + a + ' sits in no definition');
      var own = pathOf(srcId(here)), d = (r.definitions || []).filter(function (t) { return t.path === own && t.line <= a && a <= (t.end || t.line); })[0];
      if (!d) throw new Error('line ' + a + ' sits in no definition');
      return { name: r.name, scope: d.scope, kind: d.kind, line: d.line, end: d.end, path: own };
    });
  }

  // B5: the lines' handle, a pilcrow whose menu acts on the file's urn at those lines, as a heading's does on its section
  function handle(code, a, b) {
    var ui = window.tktUi, _ = ui && ui._, o = code._tktLines;
    if (!o || !_ || !_.urnActionsMenu || !ui.iconButton) return null;
    var here = o.here, lines = '#L' + a + (b > a ? '-L' + b : ''), urn = here + lines, name = b > a ? 'Lines ' + a + '-' + b : 'Line ' + a;
    var box = _.urnActionsMenu('handle'), btn = box.querySelector('.tkt-urn-actions-btn');
    box.classList.add('tkt-sym-handle');
    btn.innerHTML = _.PILCROW;
    btn.title = name;
    btn.setAttribute('aria-label', name);
    function clip(text, what) { ui.copy(text).then(function (ok) { ui.toast(ok ? 'Clipped ' + what : 'Could not copy ' + what, ok ? 'success' : 'warning', 2000); }); }
    function act(icon, label, run) {
      var item = ui.iconButton(icon, label);
      item.addEventListener('click', function (e) { e.preventDefault(); run(); });
      box.add(item);
    }
    // the symbol's actions ask for it only when picked
    function inSymbol(run) {
      return function () { enclosing(here, a).then(run, function (e) { note('symbolist: ' + e.message, 'warning'); }); };
    }
    // a plain click copies the full address and, on the file's page, puts it in the address bar; a modified click still opens the link
    var perm = ui.iconButton('hash', 'Permalink', o.href(lines));
    perm.addEventListener('click', function (e) {
      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      if (o.chosen) o.chosen(a, b);
      ui.copy(perm.href).then(function (ok) { ui.toast(ok ? 'Permalink copied' : 'Could not copy the permalink', ok ? 'success' : 'warning', 2000); });
    });
    box.add(perm);
    act('clipboard', 'Clip: URN', function () { clip(urn, urn); });
    act('file-text', 'Copy text', function () { clip(textOf(code, a, b), name.toLowerCase()); });
    if (ui.easymde && ui.easymde.code) act('pencil', 'Edit', function () {
      ui.easymde.code(urn, code.closest('pre'), o.edited ? { closed: o.edited } : {}).catch(function (err) { ui.toast('Editor: ' + err.message, 'danger', 0); });
    });
    act('poly-stella-octangula', 'Neighborhood', inSymbol(function (d) { o.near(d); }));
    act('arrow-merge-right', 'Callgraph', inSymbol(function (d) {
      var to = window.tkt.symbolist && window.tkt.symbolist.graph({ at: here, site: (d.scope ? d.scope + '.' : '') + d.name });
      if (to) location.href = to; else note('symbolist: no call graph for ' + d.name, 'warning');
    }));
    return box;
  }

  // the window scrolled to y, eased over a moment that grows a little with the distance
  var gliding = 0;
  function glide(y) {
    var from = scrollY, to = Math.max(0, y), span = to - from, run = ++gliding;
    if (Math.abs(span) < 2 || matchMedia('(prefers-reduced-motion: reduce)').matches) return scrollTo(0, to);
    var ms = Math.min(700, 250 + Math.abs(span) / 20), t0 = performance.now();
    (function step(now) {
      if (run !== gliding) return;
      var p = Math.min(1, (now - t0) / ms), ease = 1 - Math.pow(1 - p, 3);
      scrollTo(0, from + span * ease);
      if (p < 1) requestAnimationFrame(step);
    })(t0);
  }

  // this page's own address at a line, or at lines given as a hash; fossil's base href would read a bare hash against another page
  function atLine(line) { return location.pathname + location.search + (/^#/.test(line) ? line : '#L' + line); }

  // B3: go to one definition, on this page when it is this file
  function go(here, code, d) {
    if (d.path !== pathOf(srcId(here))) return (location.href = fileHref(srcId(here), d.path, d.line));
    history.replaceState(history.state, '', atLine(d.line));
    land(code);
  }

  // B3: places to go, as a list under the name: several definitions as resolve ranked them, or a definition's usages
  function pick(here, code, span, title, places, to, also) {
    closePick();
    var box = el('div', 'tkt-float tkt-sym-pick');
    box.setAttribute('role', 'dialog');
    var head = el('div', 'tkt-sym-pick-head tkt-sym-pick-bar'), ui = window.tktUi;
    head.append(el('span', 'tkt-sym-pick-title', title));
    box.append(head, placeList(here, code, places, to));
    if (also) box.append(el('div', 'tkt-sym-pick-head tkt-sym-pick-also', also.title), placeList(here, code, also.places, to));
    if (ui && ui.iconButton) {
      // the lists as plain text, a title line then a path:line and its code per place
      var text = [title].concat(rows(places), also ? [also.title].concat(rows(also.places)) : []).join('\n');
      var clip = ui.iconButton('clipboard', 'Clip: list'), shut = ui.iconButton('x', 'Close');
      clip.addEventListener('click', function () { ui.copy(text).then(function (ok) { ui.toast(ok ? 'Clipped ' + title : 'Could not copy the list', ok ? 'success' : 'warning', 2000); }); });
      shut.addEventListener('click', closePick);
      head.append(clip, shut);
    }
    var at = span.getBoundingClientRect();
    box.style.left = Math.max(8, at.left + window.scrollX) + 'px';
    box.style.top = at.bottom + window.scrollY + 4 + 'px';
    document.body.append(box);
    requestAnimationFrame(function () { requestAnimationFrame(function () { box.classList.add('tkt-float-show'); }); });
  }
  function rows(places) { return places.map(function (d) { return '  ' + d.path + ':' + d.line + (d.text != null ? '  ' + d.text.trim() : ''); }); }
  // the places as rows, each its chip and then its line of code or its kind
  function placeList(here, code, places, to) {
    var list = el('ul');
    places.forEach(function (d) {
      var li = el('li'), href = fileHref(srcId(here), d.path, d.line), a = placeChip(here, d, href) || el('a', '', d.path + ':' + d.line);
      var label = a.matches('a') ? a : a.querySelector('a.tkt-wgt-label');
      if (!a.matches('a')) label.href = href; else a.href = href;
      label.addEventListener('click', function (e) { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); closePick(); (to || go)(here, code, d); });
      var meta = d.text != null ? el('code', 'tkt-sym-text', d.text) : el('span', 'tkt-sym-kind', (d.scope ? d.scope + '.' : '') + (d.kind || ''));
      if (d.role === 'call' || d.role === 'reference') {
        var role = el('span', 'tkt-sym-role', d.role === 'call' ? 'call' : 'ref');
        role.title = d.role === 'call' ? 'Call: the name is followed by a paren on this line' : 'Reference: the name appears on this line, not called';
        li.append(role);
      }
      li.append(a, meta);
      list.append(li);
    });
    return list;
  }
  // a place as the chip of the symbol it sits in, at its line, else as its file's src chip with its line; its file's neighborhood beside it
  function placeChip(here, d, href) {
    var ui = window.tktUi;
    if (!ui || !ui.src) return null;
    var id = srcId(here).replace(/[^:]*$/, '') + d.path, page = href.replace(/#.*$/, ''), near = ui.topo && ui.topo.mark && ui.topo.mark('src', id, page);
    if (d.in && ui.symbol) {
      var sym = ui.symbol({ name: (d.in.scope ? d.in.scope + '.' : '') + d.in.name, kind: d.in.kind, path: d.path, line: d.line, href: href, nameTitle: d.role === 'definition' ? 'Another definition of this name' : 'The ' + (d.in.kind || 'symbol') + ' this line sits in' });
      sym.classList.add('tkt-sym-place');
      if (near) sym.append(near);
      return sym;
    }
    var chip = ui.src({ id: id, path: d.path, provider: id.split(':')[0], href: href, marks: near });
    var label = chip.querySelector('a.tkt-wgt-label');
    if (label) label.append(el('span', 'tkt-sym-line', ':' + d.line));
    chip.classList.add('tkt-sym-place');
    return chip;
  }
  function closePick() { document.querySelectorAll('.tkt-sym-pick').forEach(function (b) { b.remove(); }); }

  // B2: the clicked name, and whether it is called there, as resolve reads a site
  function define(here, code, span, to) {
    var after = span.nextSibling, called = !!after && /^\s*\(/.test(after.textContent);
    var point = { at: here, site: span.textContent + (called ? '(' : ''), line: +span.dataset.line };
    span.classList.add('tkt-sym-busy');
    return window.tkt.rpc.call('planner.symbolist.define', { point: point }).then(function (r) {
      span.classList.remove('tkt-sym-busy');
      if (!r || !r.ok) return note('symbolist: ' + (r && r.error || 'no answer'), 'danger');
      (r.definitions || []).forEach(function (d) { d.name = d.name || r.name; });
      if (r.rule === 'definition') {
        var used = r.usages.filter(function (u) { return u.role !== 'definition'; }), others = r.usages.filter(function (u) { return u.role === 'definition'; });
        if (!r.usages.length) return note(r.name + ' is defined here and used nowhere else in this repo');
        var also = others.length ? { title: others.length + (others.length === 1 ? ' other definition of ' : ' other definitions of ') + r.name, places: others } : null;
        return pick(here, code, span, used.length ? used.length + (used.length === 1 ? ' usage of ' : ' usages of ') + r.name : 'No usages of ' + r.name, used, to, also);
      }
      if (LANDS[r.rule] && r.definitions.length === 1) return (to || go)(here, code, r.definitions[0]);
      if (r.definitions.length) return pick(here, code, span, r.definitions.length + (r.definitions.length === 1 ? ' definition of ' : ' definitions of ') + r.name, r.definitions, to);
      note(r.rule === 'external' ? r.name + ' comes from ' + r.module + ', outside this repo' : r.name + ' is not defined in this repo');
    }, function (e) {
      span.classList.remove('tkt-sym-busy');
      note('symbolist: ' + e.message, 'danger');
    });
  }

  function init() {
    var crumb = document.querySelector('[data-tkt-src-urn]'), code = document.querySelector('pre.tkt-src-text > code');
    if (!crumb || !code || !window.tkt || !window.tkt.rpc) return;
    var here = crumb.getAttribute('data-tkt-src-urn').replace(/[#;].*$/, '');
    highlight(code, pathOf(srcId(here))).catch(function () {}).then(function () {
      lines(code);
      pickLines(here, code, {
        href: atLine,
        chosen: function (a, b) { history.replaceState(history.state, '', atLine('#L' + a + (b > a ? '-L' + b : ''))); },
        near: function (d) { nearby(here, d); }
      });
      land(code);
    });
    // a click that made no selection is a jump, so text can still be selected and copied; a shift-click picks lines
    code.addEventListener('click', function (e) {
      var span = e.target.closest && e.target.closest('.tkt-sym');
      if (!span || e.shiftKey || String(window.getSelection() || '')) return;
      define(here, code, span);
    });
    document.addEventListener('click', function (e) { if (!e.target.closest('.tkt-sym-pick, .tkt-sym')) closePick(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closePick(); });
    window.addEventListener('hashchange', function () { land(code); });
  }
  // a symbol's neighborhood in its window, read at the symbol once the graph has it
  function nearby(here, d) {
    var t = window.tktUi && window.tktUi.topo && window.tktUi.topo.graph, page = fileHref(srcId(here), d.path).replace(/#.*$/, '');
    if (!t || !t.modal) return void (location.href = page + '?view=topo');
    var id = here + '#' + (d.scope ? d.scope + '.' : '') + d.name;
    t.modal({ src: page + '/topo.json', label: 'Topo' }).then(function (g) {
      function at() { if (g.nodeById && g.nodeById.has(id)) g.focus(id); }
      if (g.graph) at(); else g.el.addEventListener('tkt-graph:loaded', at, { once: true });
    });
  }

  // another view of a file's code, such as a preview of it: its names clickable as here, each jump taken by to; lines picked as here, o.edited told when the editor closes
  function wire(here, code, to, first, o) {
    lines(code);
    code._tktFirst = first > 1 ? first : 1;
    if (first > 1) code.querySelectorAll('[data-line]').forEach(function (n) { n.dataset.line = +n.dataset.line + first - 1; });
    pickLines(here, code, {
      href: function (lines) { return window.tkt.symbolist.srcHref(srcId(here)) + lines; },
      edited: o && o.edited,
      near: function (d) { (to || go)(here, code, { path: d.path, line: d.line, in: d }); }
    });
    code.addEventListener('click', function (e) {
      var span = e.target.closest && e.target.closest('.tkt-sym');
      if (!span || e.shiftKey || String(window.getSelection() || '')) return;
      e.stopPropagation();
      define(here, code, span, to);
    });
  }
  // for other pages that show a file's code, such as a preview of it
  (window.tkt = window.tkt || {}).srcCode = { highlight: highlight, language: language, wire: wire, href: function (here, d) { return fileHref(srcId(here), d.path, d.line); } };
  if (document.readyState === 'complete') init(); else window.addEventListener('load', init);
})();
