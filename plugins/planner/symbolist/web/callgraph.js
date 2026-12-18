// the symbolist's call graph on the graph plugin's page: modes and filters over its query, recenter, back, and links to the symbolist
(function () {
  'use strict';
  var SOURCE = /\/symbolist\/callgraph\.json$/;

  // each mode is a query argument of the graph's url, its choices, and the first the default
  var MODES = [
    { arg: 'hops', label: 'hops', choices: ['1', '2', '3'], tip: 'How many calls away from the center to follow' },
    { arg: 'zoom', label: 'zoom', choices: ['symbol', 'file', 'directory'], tip: 'What one node stands for: a definition, a file, or a folder' },
    { arg: 'kinds', label: 'kinds', choices: ['callables', 'functions', 'classes'],
      tip: 'Which definitions are nodes: functions and classes, functions only, or classes only; the center stays whatever it is' },
    { arg: 'resolve', label: 'resolve', choices: ['all', 'nearest', 'syntax'],
      tip: 'Which definitions a called name may mean. A definition in the caller\'s own file always wins.',
      tips: {
        all: 'All: every definition of that name',
        nearest: 'Nearest: of those, only the ones sharing the most folders with the caller',
        syntax: 'Syntax: only what the use\'s form allows, then the nearest of those.\n' +
          '  foo: a top-level definition, or one nested in a function around the use\n' +
          '  self.foo: a member of the class around the use\n' +
          '  name.foo: one in a class or module called name, else any member\n' +
          '  (…).foo: any member',
      } },
  ];

  // what each of the reader's lists holds, by relation and direction
  var LINK_HINTS = {
    'calls:in': 'The definitions that call this one',
    'calls:out': 'What this definition calls',
    'contains:out': 'The definitions inside this one, such as a class\'s methods',
    'contains:in': 'The definition this one sits inside, such as its class',
  };

  // the layout's lamps, one lit: each the graph's own layout name, its icon, and its tooltip; the first the default
  var LAYOUTS = [
    { name: 'horizontal', icon: 'layout-rows', tip: 'Panes in rows: the list above the graph, the reader below it' },
    { name: 'vertical', icon: 'layout-columns', tip: 'Panes in columns: the list and the reader beside the graph' },
  ];

  // a node as a symbol chip in the src chip's manner: its kind and a colon, its scope and name, then an at sign and its file at its lines unless only its kind is asked for
  function symbolChip(n, where) {
    var chip = document.createElement('span'), name = String(n.title), dot = name.lastIndexOf('.');
    var src = /^`([^`]+?):(\d+)(?:-(\d+))?`\s+(\S+)/.exec(String(n.body || ''));
    chip.className = 'tkt-callgraph-chip';
    chip.innerHTML = (src ? '<span class="tkt-callgraph-kind">' + esc(src[4]) + '</span><span class="tkt-callgraph-colon">:</span>' : '') +
      (dot > 0 ? '<span class="tkt-callgraph-scope">' + esc(name.slice(0, dot + 1)) + '</span>' : '') +
      '<span class="tkt-callgraph-name">' + esc(name.slice(dot + 1)) + '</span>';
    if (where === 'kind') return chip;
    chip.classList.add('is-full');
    chip.insertAdjacentHTML('beforeend', '<span class="tkt-callgraph-sep">@</span>');
    if (!src) {
      var at = /^(.*\/)?([^\/]+:\d+)$/.exec(String(n.description || ''));
      if (at) chip.insertAdjacentHTML('beforeend', '<span class="tkt-callgraph-at">' + esc(at[2]) + '</span>');
      else chip.lastChild.remove();
      return chip;
    }
    var link = document.createElement('a'), sym = window.tkt && window.tkt.symbolist, dir = src[1].replace(/[^\/]*$/, '');
    link.className = 'tkt-callgraph-at';
    link.href = sym ? sym.srcHref('fs::' + src[1], src[2]) : '#';
    link.title = 'Open ' + src[1] + ' at line ' + src[2];
    link.innerHTML = '<span class="tkt-callgraph-dir">' + esc(dir) + '</span>' + esc(src[1].slice(dir.length)) + ':' + esc(src[2]) + (src[3] ? '-' + esc(src[3]) : '');
    chip.append(link);
    return chip;
  }

  // each filter is a checkbox: the argument's value when checked and when not, and whether it starts checked
  var FILTERS = [
    { arg: 'family', label: 'Same Language', on: '1', off: '0', checked: true, tip: 'Match a called name only to definitions in the caller\'s language family' },
    { arg: 'tests', label: 'Exclude Tests', on: '0', off: '1', checked: true, tip: 'Leave out callers and callees in test files' },
    { arg: 'private', label: 'Hide Private', on: '0', off: '1', checked: true, tip: 'Leave out definitions named with a leading underscore; dunders and the center stay' },
    { arg: 'merge', label: 'Merge Duplicates', on: '1', off: '0', checked: false, tip: 'Draw definitions of one name on one side as a single node' },
  ];

  // tabler outline icons as data urls: current-location
  function icon(paths) {
    return 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
      paths.map(function (d) { return '<path d="' + d + '"/>'; }).join('') + '</svg>');
  }
  var ICONS = {
    center: icon(['M9 12a3 3 0 1 0 6 0a3 3 0 1 0 -6 0', 'M4 12a8 8 0 1 0 16 0a8 8 0 1 0 -16 0', 'M12 2v2', 'M12 20v2', 'M20 12h2', 'M2 12h2']),
  };

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }
  function titled(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

  // where a node's code is, from its id, a src urn: its path, and its symbol from the urn's section
  function place(n) {
    var m = /^urn:tkt:src:[^:]*:[^:]*:([^#;]+)(?:#([^;]*))?/.exec(n.id);
    return m ? { path: decodeURIComponent(m[1]), name: m[2] ? decodeURIComponent(m[2]) : '' } : null;
  }

  function CallGraph(g) {
    this.g = g;
    this.source = g.src.split('?')[0];
    // on the graph's own page the address holds the query; elsewhere, as in a page that built the graph itself, the graph's src
    this.own = location.pathname.slice(-this.source.length) === this.source;
    this.search = this.own ? location.search : '?' + (g.src.split('?')[1] || '');
    // the centers visited here as their queries, and where in them the page is; held in memory only, so a reload clears it
    this.trace = new window.tkt.urn.Trace([this.search]);
    this.panel = this.controls();
    g.el.before(this.panel);
    this.bar = this.tracebar();
    g.canvas.append(this.bar);
    g.el.classList.add('tkt-callgraph');
    g.tuningSlot = g.dockSlot = this.panel.querySelector('.tkt-callgraph-view');
    if (g.headSlot) g.headSlot.prepend(this.panel.querySelector('.tkt-callgraph-lamps'));
    g.typeOrder = ['up', 'center', 'down'];
    g.typeLabels = { up: 'Incoming', center: 'Center', down: 'Outgoing' };
    g.linkLabels = { 'calls:out': 'Calls', 'calls:in': 'Callers', 'contains:out': 'Members', 'contains:in': 'Containers' };
    g.typeHints = { center: 'You are Here', up: 'Incoming: what calls the center', down: 'Outgoing: what the center calls' };
    g.chip = symbolChip;
    g.recolor();
    g.el.addEventListener('tkt-graph:sidebar', this.sides.bind(this));
    g.sidebar();
    g.layout(new URLSearchParams(this.search).get('layout') || LAYOUTS[0].name);
    g.layouts = { small: 'lr', large: 'rings' };
    g.ringOf = function (n) {
      var hops = (n.tags || []).reduce(function (h, t) { return /^hops:\d+$/.test(t) ? +t.slice(5) : h; }, 0);
      return n.type === 'center' ? 0 : Math.max(1, hops);
    };
    g.halfOf = function (n) { return n.type === 'up' ? -1 : n.type === 'down' ? 1 : 0; };
    g.G.dagLevelDistance(90).onDagError(function () {});
    g.tactics();
    g.G.d3Force('charge').strength(-120);
    var self = this, last = { id: '', at: 0 };
    g.click = function (n) {
      var now = performance.now(), twice = last.id === n.id && now - last.at < 400;
      last = { id: n.id, at: twice ? 0 : now };
      if (twice) self.recenter(n);
      else g.select(n.id);
    };
    g.el.addEventListener('tkt-graph:read', function (e) { self.read(e.detail.node); });
    // the panes' lamps join the graph's menu as a group of their own, its icon the lit one's
    g.el.addEventListener('tkt-graph:menu', function (e) {
      var ui = window.tktUi, lamps = [].slice.call(g.frame.querySelectorAll('.tkt-callgraph-lamp'));
      var lit = lamps.filter(function (b) { return b.classList.contains('tkt-on'); })[0] || lamps[0];
      var panes = lit && ui.menu.group({ label: 'Panes', title: lit.title, icon: ui.menu.item(lit).icon }, [lamps]);
      if (panes) e.detail.items.push(panes);
    });
    this.sync();
    this.settle(false);
    if (g.readerId) this.read(g.nodeById.get(g.readerId));
  }

  CallGraph.prototype.controls = function () {
    var q = new URLSearchParams(this.search), self = this;
    var modes = MODES.map(function (m) {
      var now = q.get(m.arg) || m.choices[0];
      var tips = m.tips || {}, tip = [m.tip].concat(m.choices.filter(function (c) { return tips[c]; }).map(function (c) { return tips[c]; })).join('\n');
      var opts = m.choices.map(function (c) {
        return '<option value="' + c + '"' + (c === now ? ' selected' : '') + (tips[c] ? ' title="' + esc(tips[c]) + '"' : '') + '>' + esc(titled(c)) + '</option>';
      }).join('');
      return '<label data-mode="' + m.arg + '" title="' + esc(tip) + '"><span>' + titled(m.label) + '</span><select data-arg="' + m.arg + '">' + opts + '</select></label>';
    }).join('');
    // the filters as checkboxes in a dropdown, its button counting those on
    var filters = '<details class="tkt-callgraph-filtermenu"><summary title="Which callers and callees to leave out or merge">Filters <span class="tkt-callgraph-filtercount"></span></summary>' +
      '<div class="tkt-callgraph-filterlist" role="menu">' + FILTERS.map(function (f) {
        return '<label data-filter="' + f.arg + '" title="' + esc(f.tip) + '"><input type="checkbox" data-arg="' + f.arg + '"><span>' + esc(f.label) + '</span></label>';
      }).join('') + '</div></details>';
    var panel = document.createElement('div');
    panel.className = 'tkt-callgraph-panel';
    panel.innerHTML = '<div class="tkt-callgraph-toolbar" role="toolbar" aria-label="Call graph">' +
      '<div class="tkt-callgraph-modes">' + modes + '</div>' +
      '<div class="tkt-callgraph-filters">' + filters + '</div>' +
      '<div class="tkt-callgraph-view"><span class="tkt-callgraph-lamps"></span></div></div>';
    panel.querySelector('.tkt-callgraph-lamps').append.apply(panel.querySelector('.tkt-callgraph-lamps'), LAYOUTS.map(function (l) {
      var b = window.tktUi.iconButton(l.icon, l.tip);
      b.classList.add('tkt-callgraph-lamp', 'tkt-mode-lamp');
      b.dataset.layout = l.name;
      b.addEventListener('click', function () { self.arrange(l.name); });
      return b;
    }));
    panel.addEventListener('change', function (e) {
      var s = e.target, now = new URLSearchParams(self.search);
      var m = MODES.find(function (x) { return x.arg === s.dataset.arg; }), f = FILTERS.find(function (x) { return x.arg === s.dataset.arg; });
      if (m && s.value === m.choices[0]) now.delete(m.arg);
      else if (m) now.set(m.arg, s.value);
      else if (s.checked === f.checked) now.delete(f.arg);
      else now.set(f.arg, s.checked ? f.on : f.off);
      self.trace = self.trace.put('?' + now);
      self.go('?' + now, false);
    });
    var menu = panel.querySelector('.tkt-callgraph-filtermenu');
    document.addEventListener('mousedown', function (e) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') menu.open = false; });
    return panel;
  };

  // the panes laid out by one of the layouts, kept in the query, and its lamp lit
  CallGraph.prototype.arrange = function (name) {
    var now = new URLSearchParams(this.search);
    if (name === LAYOUTS[0].name) now.delete('layout');
    else now.set('layout', name);
    this.remember('?' + now);
    this.trace = this.trace.put(this.search);
    this.g.layout(name);
    this.sync();
  };

  // the controls set from the address; back dim at the trace's start, next shown once there is a trace and dim at its tip
  CallGraph.prototype.sync = function () {
    var q = new URLSearchParams(this.search), p = this.panel, ahead = this.trace.ahead, at = this.trace.at;
    MODES.forEach(function (m) { p.querySelector('select[data-arg="' + m.arg + '"]').value = q.get(m.arg) || m.choices[0]; });
    FILTERS.forEach(function (f) { p.querySelector('input[data-arg="' + f.arg + '"]').checked = q.has(f.arg) ? q.get(f.arg) === f.on : f.checked; });
    p.querySelector('.tkt-callgraph-filtercount').textContent = '(' + p.querySelectorAll('.tkt-callgraph-filterlist input:checked').length + ' on)';
    var lit = q.get('layout') || LAYOUTS[0].name;
    this.g.frame.querySelectorAll('.tkt-callgraph-lamp').forEach(function (b) {
      b.classList.toggle('tkt-on', b.dataset.layout === lit);
      b.setAttribute('aria-pressed', String(b.dataset.layout === lit));
    });
    var bar = this.bar, back = bar.querySelector('[data-step="-1"]'), next = bar.querySelector('[data-step="1"]'), self = this;
    back.disabled = !at;
    back.title = at ? 'Back, ' + at + ' behind' : 'Trace has no previous yet';
    next.disabled = !ahead;
    next.title = ahead ? 'Next, ' + ahead + ' ahead' : 'Trace has no next yet';
    var crumbs = bar.querySelector('.tkt-callgraph-crumbs');
    crumbs.innerHTML = '';
    crumbs.classList.toggle('is-empty', this.trace.length < 2);
    if (this.trace.length < 2) crumbs.textContent = 'No Trace Yet - Double Click the Next Node';
    else this.trace.forEach(function (s, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'tkt-callgraph-crumb' + (i === at ? ' is-on' : '');
      b.textContent = crumb(s);
      b.title = i === at ? 'You are here' : 'Go to ' + crumb(s);
      if (i === at) b.setAttribute('aria-current', 'step');
      b.addEventListener('click', function () { self.step(i - self.trace.at); });
      crumbs.append(b);
    });
  };

  // the query the graph is at, written to the address only on the graph's own page
  CallGraph.prototype.remember = function (search) {
    this.search = search;
    if (this.own) history.replaceState(null, '', location.pathname + search);
  };

  // a checkbox on the in and out lines for whether that side is drawn, the last one drawn kept on
  CallGraph.prototype.sides = function () {
    var self = this, side = new URLSearchParams(this.search).get('side') || 'both';
    ['up', 'down'].forEach(function (s) {
      var head = self.g.pages.querySelector('.tkt-graph-group[data-type="' + s + '"] .tkt-graph-group-head');
      if (!head) return;
      var box = document.createElement('input');
      box.type = 'checkbox';
      box.className = 'tkt-callgraph-side';
      box.checked = side === 'both' || side === s;
      box.disabled = side === s;
      box.title = box.disabled ? 'One side stays drawn' : (box.checked ? 'Hide' : 'Show') + ' this side';
      box.addEventListener('change', function () {
        var other = s === 'up' ? 'down' : 'up', q = new URLSearchParams(self.search);
        if (box.checked) q.delete('side');
        else q.set('side', other);
        self.trace = self.trace.put('?' + q);
        self.go('?' + q, false);
      });
      var icon = head.querySelector('.tkt-graph-swatch');
      if (icon) icon.after(box);
      else head.prepend(box);
      // its count after its label, and its ellipsis made the toggle for its whole list in the drawer
      var list = (self.g.lists || {})[s], count = document.createElement('span');
      count.className = 'tkt-callgraph-count';
      count.textContent = '(' + (list ? list.items.length : 0) + ' total)';
      head.append(count);
      var more = head.parentElement.querySelector('.tkt-graph-more');
      if (more) {
        more.textContent = '';
        more.classList.add('tkt-callgraph-expand');
        more.setAttribute('aria-label', 'Show all');
        if (s === 'up') head.prepend(more);
        else head.append(more);
      }
    });
    this.centerbar();
  };

  // the center's bar over the canvas's top: its icon and its symbol chip
  CallGraph.prototype.centerbar = function () {
    var g = this.g, n = g.graph.nodes.find(function (x) { return x.type === 'center'; });
    if (!this.top) {
      this.top = document.createElement('div');
      this.top.className = 'tkt-callgraph-center';
      g.canvas.prepend(this.top);
    }
    var top = this.top;
    top.innerHTML = '';
    top.hidden = !n;
    if (!n) return;
    var head = document.createElement('span');
    head.className = 'tkt-callgraph-center-head';
    head.title = (g.typeHints || {}).center || '';
    head.innerHTML = '<span class="tkt-graph-swatch is-icon"></span>Center:';
    head.firstChild.style.setProperty('--icon', 'url("' + ICONS.center + '")');
    var chip = symbolChip(n, 'full'), mid = document.createElement('span');
    chip.classList.add('tkt-callgraph-center-chip');
    chip.title = 'Read ' + n.title;
    chip.addEventListener('click', function (e) { if (!e.target.closest('a')) g.focus(n.id); });
    mid.className = 'tkt-callgraph-center-mid';
    mid.append(head, chip);
    // incoming floated to its left and outgoing to its right, moved here from the pages' bar
    var side = function (t) {
      var slot = document.createElement('span'), group = g.pages.querySelector('.tkt-graph-bar .tkt-graph-group[data-type="' + t + '"]');
      slot.className = 'tkt-callgraph-center-side';
      slot.dataset.side = t;
      if (group) slot.append(group);
      return slot;
    };
    top.append(side('up'), mid, side('down'));
  };

  // the graph at a query, loaded in place, the panel dim meanwhile
  CallGraph.prototype.go = function (search, focus) {
    var self = this;
    this.remember(search);
    this.sync();
    this.panel.classList.add('tkt-busy');
    return this.g.load(this.source + search).then(function () { self.settle(focus); }).catch(function () {}).finally(function () {
      self.panel.classList.remove('tkt-busy');
    });
  };

  // the graph centered on a node, a new step of the trace, whatever was ahead of this one dropped
  CallGraph.prototype.recenter = function (n) {
    var at = place(n);
    if (!at) return;
    var q = new URLSearchParams(this.search);
    q.set('path', at.path);
    if (at.name) q.set('symbol', at.name);
    else q.delete('symbol');
    if ('?' + q === this.search) return;
    this.trace = this.trace.add('?' + q);
    this.go('?' + q, true);
  };

  // a trace step's name: its symbol, else its file's name
  function crumb(search) {
    var q = new URLSearchParams(search);
    return q.get('symbol') || (q.get('path') || '').replace(/^.*\//, '') || 'center';
  }

  // the trace bar at the canvas's foot: back, the trace's steps as breadcrumbs, next
  CallGraph.prototype.tracebar = function () {
    var bar = document.createElement('nav'), self = this;
    bar.className = 'tkt-callgraph-trace';
    bar.setAttribute('aria-label', 'Trace');
    bar.innerHTML = '<button type="button" class="tkt-callgraph-step" data-step="-1" disabled>Back</button>' +
      '<div class="tkt-callgraph-crumbs"></div><button type="button" class="tkt-callgraph-step" data-step="1" disabled>Next</button>';
    bar.querySelectorAll('.tkt-callgraph-step').forEach(function (b) {
      b.addEventListener('click', function () { self.step(+b.dataset.step); });
    });
    return bar;
  };

  // a step back or forward along the trace
  CallGraph.prototype.step = function (by) {
    var to = this.trace.step(by);
    if (to === this.trace) return;
    this.trace = to;
    this.go(to.here, true);
  };

  // the center pinned, and the reader on it when asked to focus there, or when nothing is read
  CallGraph.prototype.settle = function (focus) {
    var g = this.g, center = g.graph.nodes.find(function (n) { return n.type === 'center'; });
    g.graph.nodes.forEach(function (n) {
      n.fx = n.type === 'center' ? 0 : undefined;
      n.fy = n.type === 'center' ? 0 : undefined;
    });
    g.anchorId = center ? center.id : null;
    if (center && (focus || !g.readerId)) g.select(center.id);
  };

  // the reader's head one line: the symbol's chip, its name a link to the symbol in the symbolist, then its hops
  CallGraph.prototype.read = function (n) {
    var r = this.g.reader, at = n && place(n), title = r.querySelector('.tkt-graph-title');
    var chipped = n && /^`[^`]+?:\d+(?:-\d+)?`\s+\S+/.test(String(n.body || ''));
    r.classList.toggle('is-chipped', !!chipped);
    if (chipped && title && !title.querySelector('.tkt-callgraph-chip')) {
      var chip = symbolChip(n, 'full'), name = chip.querySelector('.tkt-callgraph-name');
      if (at) {
        var link = document.createElement('a');
        link.href = '/symbolist/' + encodeURI(at.path) + (at.name ? '?symbol=' + encodeURIComponent(at.name) : '');
        link.title = 'Open in the symbolist';
        name.replaceWith(link);
        link.append(name);
      }
      title.replaceChildren(chip);
    } else if (at && title && !title.querySelector('a')) {
      var a = document.createElement('a');
      a.href = '/symbolist/' + encodeURI(at.path) + (at.name ? '?symbol=' + encodeURIComponent(at.name) : '');
      a.title = 'Open in the symbolist';
      a.append.apply(a, Array.from(title.childNodes));
      title.append(a);
    }
    // every list in its place, one with nothing in it shown dimmed with its chevron disabled
    var links = r.querySelector('.tkt-graph-links'), labels = this.g.linkLabels;
    if (links && n && n.type !== undefined) Object.keys(LINK_HINTS).forEach(function (key) {
      var have = links.querySelector(':scope > .tkt-graph-group[data-type="' + key + '"]');
      if (!have) {
        have = document.createElement('div');
        have.className = 'tkt-graph-group is-empty';
        have.dataset.type = key;
        have.innerHTML = '<div class="tkt-graph-group-head"></div><div class="tkt-graph-group-items"></div><button type="button" class="tkt-graph-more" disabled></button>';
        have.firstChild.textContent = labels[key];
      }
      links.append(have);
    });
    var who = (at && at.name) || (n && n.label), body = r.querySelector('.tkt-graph-body');
    var rail = links && links.closest('.tkt-callgraph-links-rail');
    if (links && !rail && window.tktUi && window.tktUi.rails) rail = window.tktUi.rails(links, { wrapClass: 'tkt-callgraph-links-rail', fromTop: true });
    if (body && (rail || links) && (rail || links).nextElementSibling !== body) body.before(rail || links);
    if (rail && rail._tktRailDraw) rail._tktRailDraw();
    // each list of links a head with its count and a chevron that opens the whole list beneath it
    r.querySelectorAll('.tkt-graph-links .tkt-graph-group').forEach(function (group) {
      var head = group.querySelector('.tkt-graph-group-head'), more = group.querySelector('.tkt-graph-more');
      if (!head || head.querySelector('.tkt-callgraph-count')) return;
      head.title = (LINK_HINTS[group.dataset.type] || '').replace(/this (definition|one)/, who ? who : 'this $1') + (group.classList.contains('is-empty') ? ': none here' : '');
      var count = document.createElement('span');
      count.className = 'tkt-callgraph-count';
      count.textContent = '(' + group.querySelectorAll('.tkt-graph-group-items > a').length + ' total)';
      head.append(count);
      if (!more) return;
      more.textContent = '';
      more.classList.add('tkt-callgraph-expand');
      more.setAttribute('aria-label', 'Show all');
      head.append(more);
    });
  };

  document.addEventListener('tkt-graph:loaded', function (e) {
    var g = e.detail.graph;
    if (g.callgraph || !SOURCE.test(g.src.split('?')[0])) return;
    g.callgraph = new CallGraph(g);
  });
})();
