// a resource's Topology row in its Metadata card, crumbs as its Sequence row is: its graph's neighbors by relation, read from its graph data api
(function () {
  var SAMPLE = 3;
  var ORDER =['parent', 'child', 'blocker', 'sibling', 'related'];
  var TIPS = { parent: 'Parent', child: 'Child', blocker: 'Blocker', sibling: 'Sibling', related: 'Related' };

  function site() { return (window.tkt && window.tkt.urn && window.tkt.urn.site) || ''; }

  function topoHref(u) {
    var made = window.tkt && window.tkt.urn && new window.tkt.urn.Urn(u.kind, u.id, 'topo').href();
    return made || site() + '/ext/tkt/plugin/' + u.kind + '/' + u.id.split('/').map(encodeURIComponent).join('/') + '/topo';
  }

  function pageHref(n) {
    var made = window.tkt && window.tkt.urn && new window.tkt.urn.Urn(n.kind, n.id).href();
    return made || n.href;
  }

  // each neighbor once, typed by the nearest relation that reaches it, parents first; its kind and id from its urn
  function neighbors(graph) {
    return graph.nodes.filter(function (n) { return n.type in TIPS; }).map(function (n) {
      var u = /^urn:tkt:([^:;]+):([^;]+)/.exec(n.id) || [];
      return { relation: n.type, title: n.title, urn: n.id, kind: u[1] || '', id: u[2] || n.id, href: (n.body.match(/\]\(([^)]*)\)/) || [])[1] || '' };
    }).sort(function (a, b) { return ORDER.indexOf(a.relation) - ORDER.indexOf(b.relation); });
  }

  // a resource's topology in a graph's modal: its panes as rows, the graph given most of the height
  var zooms = [[1, 'Lineage', 'Its parent, children and blockers'], [2, 'Nearby', 'Its siblings too'], [3, 'Similar', 'What shares its tags too'], [4, 'Microscope', 'Where its microscope found it meets the code too, where one has run']];

  // a zoom asked for is drawn from the start, its src asked at that zoom
  function topoGraph(opts) {
    opts = Object.assign({}, opts);
    var root = opts.zoom && !opts.src && opts.data && /^urn:tkt:([^:;]+):([^;]+)/.exec(opts.data.root || '');
    if (root) { opts.src = topoHref({ kind: root[1], id: root[2] }) + '.json'; opts.data = null; }
    if ((opts.zoom || opts.hops) && opts.src) opts.src = opts.src.replace(/[?].*$/, '') + '?zoom=' + (opts.zoom || 4) + '&hops=' + (opts.hops || 1);
    var graph = window.tkt.ui.graph, base = { label: 'Topo', layout: 'horizontal', cardKind: ['tkt-topo-card', 'stack-2', 'Neighborhood'] }, card = !!opts.into;
    // the card in a page keeps its key line and reader drawer; the window is openwiki's specimen, its own graph floated as a minimap
    var made = card ? graph.card(opts.into, Object.assign(base, { panes: [18, 67, 15], readerDrawer: true }, opts))
      : graph.modal(Object.assign(base, { pop: 'out', panes: [2, 5, 3], pagesDrawer: { rest: 56, open: 0.6, start: 0.75 }, minimap: 'on', mini: { at: 'se', within: 'dialog', geometry: ['44.8%', '50.4%'] }, geometry: ['66vw', 'calc(66vw / 1.618)'] }, opts));
    return made.then(function (g) {
      if (opts.zoom) g.topoZoom = +opts.zoom;
      if (opts.hops) g.topoHops = +opts.hops;
      g.el.classList.add(card ? 'is-stacked' : 'tkt-topo-window');
      var tagLine = { color: '#d08770', width: 0.6, dash: [3, 3] };
      g.linkStyles = { blocker: { color: '#bf616a', width: 2 }, tag: tagLine, tagged: tagLine, trace: { color: '#ebcb8b', width: 1.4, dash: [4, 2] }, sibling: { dash: [1, 2] }, parent: { width: 3, dash: [1.5, 2.5] } };
      // a ticket node as its ticket chip, in the key, its drawer and the reader's headline; any other kind as its title
      g.chip = function (n, where) {
        var m = /^urn:tkt:ticket:([0-9a-f]+)/.exec(n.id), ui = window.tkt.ui, o = { id: m && m[1], title: n.title, home: '', open: where === 'drawer' };
        if (!m) return pointChips(n, where) || (ui.chip.urn ? ui.chip.urn(n.id) : null);
        if (!ui.ticket) return null;
        (n.tags || []).forEach(function (t) { var i = t.indexOf(':'); if (i > 0) o[t.slice(0, i)] = t.slice(i + 1); });
        return ui.ticket(o);
      };
      // a node the microscope found as its points' chips, filled in as they are made; its own page by an icon first in the drawer
      function pointChips(n, where) {
        var scope = window.tkt.microscope, ui = window.tkt.ui, recs = (n.points || []).filter(function (p) { return !p.name; });
        if (!scope || !scope.chip || !recs.length) return null;
        var box = document.createElement('span'), href = (/\]\(([^)]+)\)/.exec(n.body || '') || [])[1];
        box.className = 'tkt-topo-points';
        if (href && where === 'drawer' && ui.iconButton) {
          var out = ui.iconButton('external-link', 'Open ' + n.title + ' on its own page', href);
          out.classList.add('tkt-ticket-open');
          out.addEventListener('click', function (e) { e.stopPropagation(); });
          box.append(out);
        }
        recs.forEach(function (p) {
          scope.chip(p, { kind: false }).then(function (c) {
            if (!c) return;
            c.querySelectorAll('a[href]:not(.tkt-ui-iconbtn)').forEach(function (a) {
              var s = document.createElement('span');
              s.className = a.className;
              s.append.apply(s, [].slice.call(a.childNodes));
              a.replaceWith(s);
            });
            box.append(c);
          });
        });
        return box;
      }
      // a ticket read is its ticket preview, as the kanban board opens it, drawn in the reader
      g.el.addEventListener('tkt-graph:read', function (e) {
        var n = e.detail.node, m = /^urn:tkt:ticket:([0-9a-f]+)/.exec(n.id), ui = window.tkt.ui;
        if (!g.readKeep) { g.readTrail = new window.tkt.urn.Trace([{ node: n }]); g.follow = false; }
        g.lastRead = n;
        navButtons();
        if (m && ui.ticketPreview) return ui.ticketPreview({ id: m[1], title: n.title, home: '', into: g.reader });
        var s = srcOf(n), chip = s ? srcChip(n, s) : g.chip(n), h = g.reader.querySelector('.tkt-graph-title');
        if (chip && h) h.replaceChildren(chip);
        g.reader.querySelectorAll('.tkt-graph-tags .tkt-graph-tag').forEach(function (t) { if (t.textContent.indexOf(':') > 0 || s && s.symbol && t.textContent === 'symbol') t.remove(); });
        // a group that only leads back to the center says no more than the tag and chip already do, so it goes
        var root = g.graph && g.graph.root;
        g.reader.querySelectorAll('.tkt-graph-links .tkt-graph-group').forEach(function (grp) {
          var to = [].map.call(grp.querySelectorAll('[data-id]'), function (a) { return a.dataset.id; });
          if (to.length && to.every(function (id) { return id === root; })) grp.remove();
        });
        if (s) srcPreview(n, s);
        else if (/^urn:tkt:wiki:/.test(n.id)) wikiPreview(n);
      });
      // a wiki page read is its rendered text, as its own page draws it
      function wikiPreview(n) {
        var body = g.reader.querySelector('.tkt-graph-body'), href = (/\]\(([^)]+)\)/.exec(n.body || '') || [])[1], route = window.tkt.route;
        if (!body || !href) return;
        body.className = 'tkt-graph-body tkt-topo-preview';
        body.textContent = 'Loading…';
        fetch(route ? route(href) : href, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.text() : ''; }).then(function (html) {
          if (g.readerId !== n.id) return;
          var md = new DOMParser().parseFromString(html, 'text/html').querySelector('.content > .markdown');
          if (!md) return void (body.textContent = '');
          var text = document.createElement('div'), inner = document.createElement('div');
          text.className = 'tkt-topo-preview-text';
          text.dataset.tktCardUrn = n.id.replace(/[#;].*$/, '');
          inner.className = 'tkt-card-body';
          inner.append(document.adoptNode(md));
          text.append(inner);
          body.replaceChildren(text);
          if (window.tktMermaid) window.tktMermaid(text);
        }, function () { body.textContent = ''; });
      }
      // a src node's provider, path and the symbol after its hash
      function srcOf(n) {
        var m = /^urn:tkt:src:(([a-z]+):[^:]*:([^#;]*))(?:#(.+))?$/.exec(n.id);
        return m && { id: m[1], provider: m[2], path: m[3], symbol: m[4] || '', point: (n.points || [])[0] || {} };
      }
      function fileHref(s, line) {
        var sym = window.tkt.symbolist;
        return sym && sym.srcHref ? sym.srcHref(s.id, line) : '/ext/tkt/plugin/src/?id=' + encodeURIComponent(s.id) + (line ? '#L' + line : '');
      }
      // a file as its src chip; a symbol as its scope dimmed before its name, then an at sign and its file at its lines
      function srcChip(n, s) {
        var ui = window.tkt.ui;
        if (!s.symbol) return ui.src ? ui.src({ id: s.id, path: s.path, provider: s.provider, href: fileHref(s) }) : null;
        var p = s.point;
        return ui.symbol({ name: s.symbol, kind: p.symbol_kind, path: s.path, line: p.line, end: p.end, href: fileHref(s, p.line) });
      }
      // the body card's label in the reader's head, its fold and copy acting on the reader's body
      function cardLabel(label, body) {
        var fold = label.querySelector('.tkt-fold'), copy = label.querySelector('.tkt-copy');
        label.classList.add('tkt-topo-preview-label');
        if (fold) fold.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          body.hidden = !body.hidden;
          (fold.closest('.tkt-topo-preview-ctl') || label).classList.toggle('tkt-collapsed', body.hidden);
        });
        if (copy) copy.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          navigator.clipboard.writeText(body.innerText).then(function () {
            copy.classList.add('tkt-copied');
            setTimeout(function () { copy.classList.remove('tkt-copied'); }, 1200);
          });
        });
        return label;
      }
      // the label's handle goes: its menu's items and the file's view modes stand in a row instead, as the actions they are
      function inlineActions(card, s) {
        var ui = window.tktUi, label = card.querySelector(':scope > .tkt-card-label'), handle = label && label.querySelector(':scope > .tkt-bar-handle');
        var row = label && label.querySelector('.tkt-bar-frhs'), list = handle && handle.querySelector('.tkt-card-iconmenu-list');
        if (!row) return;
        if (list) [].slice.call(list.children).forEach(function (item) { if (!item.matches('.tkt-card-permalink')) row.prepend(item); });
        if (ui && ui.srcModes) {
          var modes = ui.srcModes('urn:tkt:src:' + s.id, true);
          if (ui.modeBeside) ui.modeBeside(card, modes);
        }
        var md = !s.symbol && /\.(md|markdown)$/i.test(s.path), pre = g.reader.querySelector(md ? '.tkt-topo-preview-text .tkt-card-body > .markdown' : '.tkt-topo-preview-text pre.tkt-src-text');
        if (pre && ui && ui.easymde && ui.easymde.code) row.insertBefore(editButton(pre, s, md), row.querySelector(':scope > .tkt-fold'));
      }
      // a pencil that opens the file over the preview, as the page's wysiwyg does: markdown in the rich editor, any other in the code editor; a save reads the preview again
      function editButton(pre, s, md) {
        // a symbol edits only its own lines, as a range of its file, so a save writes just them
        var p = s.point, lines = s.symbol && p.line ? '#L' + p.line + (p.end && p.end !== p.line ? '-L' + p.end : '') : '';
        var ui = window.tktUi, urn = 'urn:tkt:src:' + s.id + lines, pen = ui.iconButton('pencil', 'Edit'), open = md && !s.symbol ? ui.easymde.inplace : ui.easymde.code;
        pen.classList.add('tkt-mode-lamp', 'tkt-topo-preview-edit');
        pen.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          if (pre._tktEasymde) return void pre._tktEasymde.then(function (ed) { if (ed) ed.close(); });
          pen.classList.add('tkt-on');
          open(urn, pre, { closed: function (saved) {
            pen.classList.remove('tkt-on');
            if (saved && g.readerId) g.select(g.readerId);
          } }).catch(function (err) { pen.classList.remove('tkt-on'); ui.toast('Editor: ' + err.message, 'danger', 0); });
        });
        return pen;
      }
      // a place a name leads to read in the reader, its file at its line, staying in the window
      function readPlace(here, code, d) {
        var id = here.replace(/^urn:tkt:src:/, '').replace(/[^:]*$/, '') + d.path, n = { id: 'urn:tkt:src:' + id, title: d.path, type: 'file', points: [{ line: d.line }] };
        var box = scroller(code), from = g.readerId;
        var next = traced(from, n, d);
        g.readTrail = (g.lastRead ? g.readTrail.put({ node: g.lastRead, top: box ? box.scrollTop : 0 }) : g.readTrail).add({ node: next });
        readAgain(next);
      }
      // the trace as graph data, merged with fill so the neighborhood's own nodes keep their kind and only gain the mark, and kept over any reload
      g.keep = { nodes: [], edges: [] };
      // a jump as data: the file it lands in, the symbol hung from that file, and an edge from the node read
      function traced(from, n, d) {
        var at = d.in || d.name && d.kind && d, sym = at && at.name && n.id + '#' + (at.scope ? at.scope + '.' : '') + at.name;
        var step = { nodes: [{ id: n.id, title: d.path, type: 'trace', traced: true, body: '', tags: [], points: [] }], edges: [] };
        if (sym) {
          step.nodes.push({ id: sym, title: (at.scope ? at.scope + '.' : '') + at.name, type: 'trace', traced: true, body: '', tags: [], points: [{ line: at.line, end: at.end, name: at.name, symbol_kind: at.kind }] });
          step.edges.push({ source: n.id, target: sym, relation: 'symbol' });
        }
        var to = sym || n.id;
        if (from && from !== to) step.edges.push({ source: from, target: to, relation: 'trace' });
        step.nodes.forEach(function (x) { g.keep.nodes.push(Object.assign({}, x)); });
        step.edges.forEach(function (x) { g.keep.edges.push(Object.assign({}, x)); });
        g.merge(step, { fill: true });
        // a file reached keeps the line it was reached at, a symbol is read as its own node
        var hit = g.nodeById.get(to);
        return sym ? hit : Object.assign({}, hit, { points: n.points });
      }
      // where the reader scrolls the code it shows
      function scroller(el) {
        for (; el && el !== g.reader.parentNode; el = el.parentElement) if (el.scrollHeight > el.clientHeight && /auto|scroll/.test(getComputedStyle(el).overflowY)) return el;
        return null;
      }
      // a read that keeps the trail back, where a pick in the graph starts it afresh
      function readAgain(n) {
        g.readKeep = true;
        g.readerId = n.id;
        g.read(n);
        g.readKeep = false;
        var id = n.id;
        if (!g.nodeById.has(id)) return;
        // the graph follows the reader: the node lit with its neighbors and centered, again as a new one settles
        g.near = g.neighbors(id);
        g.pages.querySelectorAll('.tkt-graph-page').forEach(function (a) { a.classList.toggle('is-on', a.dataset.id === id); });
        g.focused = id;
        g.follow = true;
        g.hold(true);
        [0, 400, 1200].forEach(function (ms) {
          setTimeout(function () {
            var at = g.nodeById.get(id);
            if (g.readerId === id && at && at.x != null) g.G.centerAt(at.x, at.y, ms ? 400 : 500);
          }, ms);
        });
      }
      g.readTrail = new window.tkt.urn.Trace();
      // back and forward first in the reader's head, each a step along the trail of reads, dim where the trail ends
      function navButtons() {
        var head = g.reader.querySelector('.tkt-graph-head'), ui = window.tktUi;
        if (!head || !ui) return;
        var nav = document.createElement('span');
        nav.className = 'tkt-topo-nav';
        nav.setAttribute('role', 'group');
        nav.setAttribute('aria-label', 'Reader history');
        [['chevron-left', 'Trace: Back', -1, 'behind', 'tkt-topo-back', 'Not inside a trace yet'], ['chevron-right', 'Trace: Forward', 1, 'ahead', 'tkt-topo-fwd', 'Nothing ahead in the trace']].forEach(function (s) {
          var by = s[2], next = g.readTrail[s[3]];
          var b = ui.iconButton(s[0], next ? s[1] : s[1] + ': ' + s[5]);
          b.classList.add(s[4]);
          // off but still hovered, so its tooltip says why
          b.setAttribute('aria-disabled', next ? 'false' : 'true');
          b.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            if (!g.readTrail[s[3]]) return;
            var code = g.reader.querySelector('pre.tkt-src-text > code'), box = code && scroller(code);
            g.readTrail = g.readTrail.put({ node: g.lastRead, top: box ? box.scrollTop : 0 }).step(by);
            var was = g.readTrail.here;
            g.readTop = was.top;
            readAgain(was.node);
          });
          nav.append(b);
        });
        head.prepend(nav);
      }
      // a file read is its page's body card, as its page draws it; a symbol is its lines from that card
      function srcPreview(n, s) {
        var body = g.reader.querySelector('.tkt-graph-body');
        if (!body) return;
        body.className = 'tkt-graph-body tkt-topo-preview';
        body.textContent = 'Loading…';
        fetch(fileHref(s), { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.text() : ''; }).then(function (text) {
          if (g.readerId !== n.id) return;
          var card = new DOMParser().parseFromString(text, 'text/html').querySelector('.tkt-card-rsrc');
          if (!card) return void (body.textContent = '');
          card = document.adoptNode(card);
          var code = card.querySelector('pre.tkt-src-text > code'), p = s.point;
          if (s.symbol && code && p.line) code.textContent = code.textContent.split('\n').slice(p.line - 1, p.end || p.line).join('\n');
          var label = card.querySelector(':scope > .tkt-card-label'), inner = card.querySelector(':scope > .tkt-card-body'), head = g.reader.querySelector('.tkt-graph-head');
          // the text where a mode drawn for the file's urn finds a card's text, so its view modes act here
          var text = document.createElement('div'), textBody = document.createElement('div');
          text.className = 'tkt-topo-preview-text';
          text.dataset.tktCardUrn = 'urn:tkt:src:' + s.id;
          textBody.className = 'tkt-card-body';
          textBody.append.apply(textBody, inner ? [].slice.call(inner.childNodes) : [card]);
          text.append(textBody);
          body.replaceChildren(text);
          if (label && inner && head) {
            inner.remove();
            card.id = 'card-body';
            card.dataset.tktPermalink = fileHref(s).replace(/#.*$/, '') + '#card-body';
            card.classList.add('tkt-topo-preview-card');
            cardLabel(label, body);
            head.append(card);
            if (window.tktUi && window.tktUi.cardPermalink) window.tktUi.cardPermalink(card);
            inlineActions(card, s);
            // only the controls stay in the head, at its right, not the emptied card around them
            var ctl = label.querySelector('.tkt-bar-frhs');
            if (ctl) { ctl.classList.add('tkt-topo-preview-ctl'); card.replaceWith(ctl); }
          }
          var hl = window.tkt.srcCode;
          // its names lead on as on the file's page, each place read here; a whole file read at a line is shown from that line
          if (code && hl) hl.highlight(code, s.path).catch(function () {}).then(function () {
            if (hl.wire) hl.wire('urn:tkt:src:' + s.id, code, readPlace, s.symbol ? p.line : 1, { edited: function (saved) { if (saved && g.readerId) g.select(g.readerId); } });
            var at = !s.symbol && p.line > 1 && code.querySelector('.tkt-sym-mark[data-line="' + p.line + '"]');
            var top = g.readTop, box = top != null && scroller(code);
            g.readTop = null;
            if (box) box.scrollTop = top;
            else if (at) at.scrollIntoView({ block: 'center' });
          });
          if (window.tktMermaid) window.tktMermaid(card);
        }, function () { body.textContent = ''; });
      }
      if (card) Object.assign(g.pages.style, { flex: '0 0 auto', maxHeight: '40%' });
      var POINTS = {
        change: ['Changes', 'what the ticket is about', 'edit'],
        caller: ['Callers', 'what uses what changes', 'arrow-merge-right'],
        contract: ['Contracts', 'what others depend on', 'gavel'],
        deploy: ['Deploys', 'what the change needs to show up', 'components'],
        test: ['Tests', 'what pins the behavior', 'flask'],
        doc: ['Docs', 'what shows the behavior', 'file-text'],
        reference: ['References', 'what the text leans on', 'external-link'],
        symbol: ['Symbols', 'what the file defines; each opens its call graph', 'braces']
      };
      var LAYER = { blocker: -1, parent: -1, center: 0, sibling: 0, child: 1, tag: 2, related: 3, trace: 0 };
      Object.keys(POINTS).forEach(function (k) { LAYER[k] = 0; });
      g.typeOrder = ['center', 'parent', 'sibling', 'child', 'blocker', 'tag', 'related'].concat(Object.keys(POINTS));
      g.typeLabels = { center: 'Center', parent: 'Parent', child: 'Children', blocker: 'Blockers', sibling: 'Siblings', tag: 'Tags', related: 'Related', trace: 'Trace' };
      Object.keys(POINTS).forEach(function (k) { g.typeLabels[k] = POINTS[k][0]; });
      g.typeHints = {
        center: 'Center: the item this graph is drawn around',
        parent: 'Parent: the item this one belongs under',
        child: 'Children: items that belong under this one',
        blocker: 'Blockers: items that must close before this one can proceed',
        sibling: 'Siblings: other items under the same parent',
        tag: 'Tags: the tags this item shares with others',
        related: 'Related: other items that share a tag with this one',
        trace: 'Trace: places reading has reached outside this neighborhood'
      };
      Object.keys(POINTS).forEach(function (k) { g.typeHints[k] = POINTS[k][0] + ': ' + POINTS[k][1]; });
      // each type its own color whatever else is drawn, tags the amber of their edges, points one color for all
      var COLORS = { center: '#ebcb8b', parent: '#a3be8c', child: '#5e81ac', blocker: '#bf616a', sibling: '#88c0d0', tag: '#d08770', related: '#79b8d6', trace: '#ebcb8b' };
      Object.keys(POINTS).forEach(function (k) { COLORS[k] = '#b48ead'; });
      Object.keys(COLORS).forEach(function (k) { g.el.style.setProperty('--tkt-graph-type-' + k, COLORS[k]); });
      if (g.recolor) g.recolor();
      if (g.sidebar) g.sidebar();
      g.layouts = { small: null, large: null };
      var GAP = 90;
      // each node pulled to its relation's layer, a hop past the first a layer further the same way, points in a column to the right
      function layers(alpha) {
        (g.graph ? g.graph.nodes : []).forEach(function (n) {
          if (n.fy != null) return;
          var hops = (n.tags || []).reduce(function (h, t) { return /^hops:\d+$/.test(t) ? +t.slice(5) : h; }, 1);
          var base = n.type in LAYER ? LAYER[n.type] : 3, y = (base + Math.sign(base) * Math.max(0, hops - 1)) * GAP;
          n.vy += (y - n.y) * alpha * 0.5;
          if (n.type in POINTS) n.vx += (GAP * 4 - n.x) * alpha * 0.3;
        });
      }
      g.G.d3Force('layer', layers).d3Force('center', null);
      g.G.d3Force('charge').strength(-120);
      g.G.d3Force('link').distance(50).strength(0.05);
      // every node framed, with a margin of a share of the short side
      g.framing = { pad: function (w, h) { return Math.max(12, Math.round(Math.min(w, h) * 0.06)); }, whole: true };
      function drawn() {
        g.labelAll = g.graph.nodes.length <= 12;
        requestAnimationFrame(function () { if (g.clipped) g.clipped(); });
        g.tactics();
        var center = g.nodeById.get(g.graph.root);
        if (center) { center.fx = 0; center.fy = 0; }
        if (card && center && !g.readerId) g.select(center.id);
        g.G.cooldownTicks(120).d3ReheatSimulation();
        [1500, 4000].forEach(function (ms) { setTimeout(function () { g.autofit(); }, ms); });
      }
      var icons = { center: 'gps', parent: 'arrow-bar-up', child: 'arrow-bar-down', blocker: 'hourglass', sibling: 'arrows-split', tag: 'tags', related: 'star', trace: 'arrow-merge-right' };
      Object.keys(POINTS).forEach(function (k) { icons[k] = POINTS[k][2]; });
      g.topoZoom = g.topoZoom || 4;
      g.topoHops = g.topoHops || 1;
      // each relation's head as its icon, label and dimmed count, and under the key the zoom it is drawn at
      function keyed() {
        var ui = window.tkt.ui;
        if (!card) { capped(); return void toolbar(); }
        g.el.classList.add('tkt-topo-key');
        g.pages.querySelectorAll('.tkt-graph-bar .tkt-graph-group').forEach(function (group) {
          var head = group.querySelector('.tkt-graph-group-head'), t = group.dataset.type;
          var n = group.querySelectorAll('.tkt-graph-group-items > *').length, count = document.createElement('span');
          var toggle = document.createElement('button');
          if (icons[t] && ui.icon) head.prepend(ui.icon(icons[t]));
          if (t === 'center') return void titled(group);
          group.classList.add('tkt-newspaper-group');
          head.classList.add('tkt-newspaper-head');
          toggle.type = 'button';
          toggle.className = 'tkt-topo-toggle';
          toggle.setAttribute('aria-label', 'Show or hide the ' + head.textContent.trim() + ' list');
          if (ui.icon) toggle.append(ui.icon('chevron-down'));
          head.prepend(toggle);
          count.className = 'tkt-topo-count';
          count.textContent = ' (' + n + ')';
          head.append(count);
          // the head opens its list in the drawer under the key, and shuts it when it is the one open
          head.addEventListener('click', function (e) {
            if (e.target.closest('a')) return;
            unpeek();
            g.drawer(g.drawerType === t ? null : t);
            g.fit();
          });
        });
        toolbar();
        if (newspaperLamp()) newspaperLamp().apply();
      }
      // the groups of a few items on one line, the rest in whole columns under it; each group past its first few items shows those, then a row to show the rest, which shows fewer again
      var CAP = 8, FEW = 3;
      function capped() {
        var bar = g.pages.querySelector('.tkt-graph-bar');
        if (!bar) return;
        var center = bar.querySelector(':scope > .tkt-graph-group[data-type="center"]');
        if (center) titled(center);
        var few = document.createElement('div'), many = document.createElement('div');
        few.className = 'tkt-topo-few';
        many.className = 'tkt-topo-many tkt-newspaper-whole';
        [].slice.call(bar.querySelectorAll(':scope > .tkt-graph-group')).forEach(function (group) {
          var n = group.querySelectorAll('.tkt-graph-group-items > *').length;
          (n && n <= FEW ? few : many).append(group);
        });
        bar.replaceChildren(few, many);
        if (newspaperLamp()) newspaperLamp().apply();
        many.querySelectorAll(':scope > .tkt-graph-group').forEach(function (group) {
          var items = group.querySelectorAll('.tkt-graph-group-items > *'), rest = items.length - CAP;
          group.classList.add('tkt-newspaper-group');
          group.querySelector('.tkt-graph-group-head').classList.add('tkt-newspaper-head');
          items.forEach(function (i) { i.classList.add('tkt-newspaper-item'); });
          if (rest <= 0 || group.querySelector('.tkt-topo-rest')) return;
          [].slice.call(items, CAP).forEach(function (i) { i.classList.add('is-over'); });
          var row = document.createElement('button');
          row.type = 'button';
          row.className = 'tkt-topo-rest';
          row.textContent = '+' + rest + ' more';
          row.addEventListener('click', function () {
            var all = group.classList.toggle('is-all');
            row.textContent = all ? 'fewer' : '+' + rest + ' more';
            g.fit();
          });
          group.append(row);
        });
      }
      // the lamp that lays the larger groups out in newspaper columns or as lists, made once and lit until it is put out
      function newspaperLamp() {
        var ui = window.tktUi;
        if (g.topoLamp || !ui || !ui.newspaperToggle) return g.topoLamp;
        g.topoLamp = ui.newspaperToggle({ key: 'tkt-topo-newspaper', on: true, lists: function () { return g.pages.querySelectorAll(card ? '.tkt-graph-bar, .tkt-graph-drawer-items' : '.tkt-topo-many'); } });
        // the drawer's list is made again each time it opens, so it takes the lamp's layout then
        var opened = g.drawer;
        if (card && opened) g.drawer = function () { var r = opened.apply(g, arguments); g.topoLamp.apply(); return r; };
        g.topoLamp.addEventListener('click', function () { g.fit(); });
        return g.topoLamp;
      }
      // a part of the card's head, in the card or, popped out, in the window's bar
      function headPart(sel) {
        var win = g.frame && (g.frame.closest('dialog') || g.frame);
        return win && win.querySelector('.tkt-card-label > ' + sel);
      }
      // the center as the card's title, in place of its row in the key; a click on it reads it, as a click on its row did
      function titled(group) {
        var handle = headPart('.tkt-bar-handle'), item = group.querySelector('.tkt-graph-group-items > *');
        if (!handle || !item) return void group.classList.add('tkt-topo-inline');
        var n = g.nodeById && g.nodeById.get(item.dataset.id), m = n && /^urn:tkt:ticket:([0-9a-f]+)/.exec(n.id), chips = window.tkt.ui;
        // a ticket's title chip is its id alone, the page's heading already naming it
        if (m && chips.ticket) {
          var chip = chips.ticket({ id: m[1], title: n.title, home: '', icon: true }), lhs = chip.querySelector('.tkt-wgt-lhs');
          [].slice.call(chip.children).forEach(function (c) { if (c !== lhs) c.remove(); });
          if (lhs) [].slice.call(lhs.children).forEach(function (c) { if (!c.classList.contains('tkt-wgt-label') && !c.classList.contains('tkt-ticket-icon')) c.remove(); });
          detailLink(chip.querySelector('a.tkt-wgt-label'));
          item.replaceChildren(chip);
        }
        var s = !m && n && srcOf(n), sc = s && srcChip(n, s);
        if (sc) {
          detailLink(sc.querySelector('a.tkt-wgt-label'));
          item.replaceChildren(sc);
        }
        var title = handle.querySelector('.tkt-topo-title');
        if (!title) {
          title = document.createElement('span');
          title.className = 'tkt-topo-title';
          title.addEventListener('click', g.picks);
          [].slice.call(handle.childNodes).forEach(function (n) { if (n.nodeType === 3) n.remove(); });
          handle.append(title);
        }
        title.replaceChildren(Object.assign(document.createElement('span'), { className: 'tkt-topo-title-word', textContent: (opts.label || 'Topo') + ':' }), item);
        group.remove();
      }
      // the center's id links to its detail page, unless that page is the one open
      function detailLink(a) {
        if (!a) return;
        if (new URL(a.href, location.href).pathname === location.pathname) {
          var s = document.createElement('span');
          s.className = a.className;
          s.append.apply(s, [].slice.call(a.childNodes));
          return void a.replaceWith(s);
        }
        a.title = 'Visit Detail';
        a.addEventListener('click', function (e) { e.stopPropagation(); });
      }
      var hopChoices = [[1, '', 'its neighbors alone'], [2, '', 'their neighbors too'], [3, '', 'and theirs; the most it walks']];
      // zoom and hops as the call graph's toolbar of selects, over the panes, each change reloading at both
      function toolbar() {
        // a trace walks no neighborhood, so it has no hops or zoom to pick
        if (g.topoBar || opts.walks === false) return;
        var bar = g.topoBar = document.createElement('div'), modes = document.createElement('div');
        bar.className = 'tkt-callgraph-panel';
        bar.innerHTML = '<div class="tkt-callgraph-toolbar" role="toolbar" aria-label="Neighborhood"></div>';
        modes.className = 'tkt-callgraph-modes';
        bar.firstChild.append(modes);
        [['hops', 'Hops', 'Hops: how many times it walks out, each walk from those the last found', hopChoices, 'topoHops'],
          ['zoom', 'Zoom', 'Zoom: which relations the neighborhood takes in', zooms, 'topoZoom']].forEach(function (d) {
          var label = document.createElement('label'), name = document.createElement('span'), pick = document.createElement('select');
          label.dataset.mode = d[0];
          label.title = [d[2]].concat(d[3].map(function (c) { return c[0] + ': ' + c[2]; })).join('\n');
          name.textContent = d[1];
          d[3].forEach(function (c) {
            var o = document.createElement('option');
            o.value = c[0];
            o.textContent = c[1] || c[0];
            o.title = c[2];
            o.selected = c[0] === g[d[4]];
            pick.append(o);
          });
          pick.addEventListener('change', function () {
            var m = /^urn:tkt:([^:;]+):([^;]+)/.exec(g.graph.root);
            g[d[4]] = +pick.value;
            if (!m) return;
            // the pick shows it is busy, and takes no other, until the neighborhood it asked for is drawn
            label.classList.add('is-loading');
            pick.disabled = true;
            g.load(topoHref({ kind: m[1], id: m[2] }) + '.json?zoom=' + g.topoZoom + '&hops=' + g.topoHops).catch(function () {}).then(function () {
              label.classList.remove('is-loading');
              pick.disabled = false;
            });
          });
          label.append(name, pick);
          modes.append(label);
        });
        if (newspaperLamp()) modes.append(newspaperLamp());
        // hops and zoom in the card's title bar, ahead of its tools on the right, else in a toolbar over the panes
        var rhs = headPart('.tkt-bar-rhs');
        if (rhs) { modes.classList.add('tkt-topo-modes'); rhs.prepend(modes); }
        else g.el.prepend(bar);
      }
      g.el.addEventListener('tkt-graph:sidebar', keyed);
      // the floated graph's title as a card's handle, its menu's permalink the center's page as view=topo at these hops and zoom
      function titleLink() {
        var m = g.graph && /^urn:tkt:([^:;]+):([^;#]+)/.exec(g.graph.root), ui = window.tktUi, box = g.float && g.float.el;
        var title = box && box.querySelector(':scope > .tkt-toolbox-bar > .tkt-toolbox-title');
        var center = g.graph && g.graph.nodes.filter(function (n) { return n.type === 'center'; })[0];
        var page = center && (/\]\(([^)]+)\)/.exec(center.body || '') || [])[1], route = window.tkt.route;
        if (!m || !title || !ui || !ui.cardPermalink || !page) return;
        var href = (route ? route(page) : page) + '?view=topo&hops=' + g.topoHops + '&zoom=' + g.topoZoom;
        var urn = String(new window.tkt.urn.Urn(m[1], m[2], 'topo', { hops: g.topoHops, zoom: g.topoZoom }));
        var made = title.querySelector(':scope > .tkt-topo-titlecard');
        if (!made) {
          made = document.createElement('div');
          made.className = 'tkt-card tkt-topo-titlecard';
          made.innerHTML = '<div class="tkt-card-label tkt-bar"><span class="tkt-bar-handle"></span></div>';
          var icon = ui.icon('stack-2');
          icon.classList.add('tkt-card-icon');
          made.querySelector('.tkt-bar-handle').append(icon, title.textContent);
          made.dataset.tktPermalink = href;
          title.replaceChildren(made);
          ui.cardPermalink(made);
          var list = made.querySelector('.tkt-card-iconmenu-list'), out = ui.iconButton('external-link', 'Open neighborhood page', href);
          out.classList.add('tkt-topo-graphpage');
          out.setAttribute('role', 'menuitem');
          out.setAttribute('data-tkt-menu-name', 'Open neighborhood page');
          var clip = ui.iconButton('clipboard', 'Clip: URN');
          clip.setAttribute('role', 'menuitem');
          clip.setAttribute('data-tkt-menu-name', 'Clip: URN');
          clip.addEventListener('click', function () {
            var text = made.dataset.tktGraphUrn;
            ui.copy(text).then(function (ok) { ui.toast(ok ? 'Clipped ' + text : 'Could not copy the urn', ok ? 'success' : 'warning', 2000); });
          });
          if (list) list.append(clip, out);
        }
        made.dataset.tktGraphUrn = urn;
        made.querySelector('.tkt-card-iconmenu-btn').title = urn;
        made.dataset.tktPermalink = href;
        made.querySelectorAll('.tkt-card-permalink, .tkt-topo-graphpage').forEach(function (a) { a.href = href; });
      }
      // the Neighborhood card's menu, on a page or in the window: its permalink at these hops and zoom, its urn to clip, and the graph alone or the center's page to open
      function cardMenu() {
        var m = g.graph && /^urn:tkt:([^:;]+):([^;#]+)/.exec(g.graph.root), ui = window.tktUi, win = !card && g.el.closest('dialog');
        var made = card ? g.el.closest('.tkt-topo-card') : win && win.querySelector('.tkt-card-label').parentNode;
        var list = made && made.querySelector('.tkt-card-iconmenu-list');
        var center = g.graph && g.graph.nodes.filter(function (n) { return n.type === 'center'; })[0], route = window.tkt.route;
        var page = card ? location.pathname : center && (/\]\(([^)]+)\)/.exec(center.body || '') || [])[1];
        if (!m || !list || !ui || !page) return;
        if (!card && route) page = route(page);
        var at = '&hops=' + g.topoHops + '&zoom=' + g.topoZoom;
        var href = page + '?view=topo' + at, urn = String(new window.tkt.urn.Urn(m[1], m[2], 'topo', { hops: g.topoHops, zoom: g.topoZoom }));
        function item(icon, name, link) {
          var b = ui.iconButton(icon, name, link);
          b.setAttribute('role', 'menuitem');
          b.setAttribute('data-tkt-menu-name', name);
          return b;
        }
        if (!list.querySelector('.tkt-topo-clip')) {
          var body = list.querySelector('.tkt-copy');
          if (body) body.remove();
          var clip = item('clipboard', 'Clip: URN'), graphOnly = item('poly-stella-octangula', 'Open graph alone', '#'), own = item('external-link', 'Open page', page);
          clip.classList.add('tkt-topo-clip');
          graphOnly.classList.add('tkt-topo-graphonly');
          own.classList.add('tkt-topo-ownpage');
          clip.addEventListener('click', function () {
            var text = made.dataset.tktGraphUrn;
            ui.copy(text).then(function (ok) { ui.toast(ok ? 'Clipped ' + text : 'Could not copy the urn', ok ? 'success' : 'warning', 2000); });
          });
          list.append(clip, graphOnly, own);
        }
        made.dataset.tktGraphUrn = urn;
        made.dataset.tktPermalink = href;
        list.querySelector('.tkt-card-permalink').href = href;
        list.querySelector('.tkt-topo-graphonly').href = page + '?view=graph' + at;
        list.querySelector('.tkt-topo-ownpage').href = page;
      }
      g.el.addEventListener('tkt-graph:sidebar', cardMenu);
      cardMenu();
      g.el.addEventListener('tkt-graph:sidebar', titleLink);
      g.el.addEventListener('tkt-graph:minimap', titleLink);
      titleLink();
      // a pick draws the open list back under the key's line of buttons, giving the rest of its room to the graph and the reader; the pointer on it draws it out again
      function peek() {
        var pages = g.pages, key = pages.querySelector('.tkt-graph-bar');
        if (!card || !g.drawerType || !key) return;
        var cs = getComputedStyle(pages), foot = key.getBoundingClientRect().bottom - pages.getBoundingClientRect().top + pages.scrollTop;
        pages.scrollTop = 0;
        pages.style.setProperty('--tkt-drawer-rest', Math.ceil(foot + parseFloat(cs.paddingBottom)) + 'px');
        g.pagesFlex = pages.style.flex;
        pages.style.flex = '';
        pages.classList.add('tkt-drawer-auto');
        g.fit();
      }
      function unpeek() {
        if (!g.pages.classList.contains('tkt-drawer-auto')) return;
        g.pages.classList.remove('tkt-drawer-auto');
        g.pages.style.flex = g.pagesFlex || '';
      }
      g.el.addEventListener('tkt-graph:select', peek, true);
      if (card) g.pages.addEventListener('pointerenter', function () {
        if (!g.pages.classList.contains('tkt-drawer-auto')) return;
        unpeek();
        g.fit();
      });
      if (g.graph) keyed();
      g.el.addEventListener('tkt-graph:loaded', drawn);
      if (g.graph) drawn();
      return g;
    });
  }
  // the neighborhood's graph, a specialized tkt.ui.graph: as a card in a target or as a window, and the zoom levels it is drawn at
  var tktUi = window.tktUi = window.tktUi || {};
  tktUi.topo = tktUi.topo || {};
  tktUi.topo.graph = {
    card: function (target, opts) { return topoGraph(Object.assign({}, opts, { into: target })); },
    modal: function (opts) { return topoGraph(Object.assign({}, opts, { into: null })); },
    zooms: zooms
  };

  // the relations a trace's moves are typed by, as the jobs plugin's trace types them
  var MOVES = { trace: 1, tool: 1, file: 1 };
  // a trace's graph, grown as it goes: its root alone, then each move and the node it reaches, in order, a pace apart
  function traceGraph(opts) {
    var got = opts.data ? Promise.resolve(opts.data) : fetch(opts.src, { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); });
    return got.then(function (data) {
      var byId = {}, root = null;
      (data.nodes || []).forEach(function (n) { byId[n.id] = n; if (n.id === data.root) root = n; });
      // each node pinned on one line down the canvas, in the order the trace first reaches it, so no layout moves it
      var gap = opts.gap || 60, order = {}, placed = 0;
      function pinned(n) {
        order[n.id] = placed++;
        var t = String(n.title || '');
        return Object.assign({}, n, t.length > 36 ? { label: t.slice(0, 34).trimEnd() + '…' } : {});
      }
      function repin(g) { g.graph.nodes.forEach(function (n) { if (n.id in order) { n.x = n.fx = 0; n.y = n.fy = gap * order[n.id]; } }); }
      var seed = { root: data.root, types: data.types, nodes: root ? [pinned(root)] : [], edges: [] };
      // as a card, the reader opens to 40% of the trace at most, so the steps stay readable beside what is read
      return topoGraph(Object.assign(opts.into ? { readerDrawer: { share: 0.4 } } : {}, opts, { label: 'Trace', src: null, data: seed, zoom: null, hops: null, walks: false, pinned: true })).then(function (g) {
        g.layouts = { small: null, large: null };
        g.linkStyles = Object.assign({}, g.linkStyles, { tool: { color: '#b48ead', width: 1.4 }, file: { color: '#a3be8c', width: 0.9 } });
        g.linkLabels = Object.assign({}, g.linkLabels, { 'trace:out': 'Steps', 'tool:out': 'Tools used', 'file:out': 'Files read' });
        g.typeLabels = Object.assign({}, g.typeLabels, { trace: 'Steps', tool: 'Tools', file: 'Files' });
        // a node as its kind's own chip, else its urn's, with the mark that opens its own graph when its kind has one; a ticket's chip as it is
        var own = g.chip;
        g.chip = function (n, where) {
          var c = own && own(n, where), ref = window.tkt && window.tkt.ref, ui = window.tkt.ui, u = window.tkt.urn.parse(n.id);
          if (c && u && u.kind === 'ticket' || !c && (!ref || !ref.chip)) return c;
          var chip = c || ref.chip(n.id, 'compact'), routes = u && (window.tkt.urn.routes()[u.kind] || {}).routes;
          // the root's mark would open the very view it is drawn in
          var page = n.id !== data.root && routes && routes.topo && new window.tkt.urn.Urn(u.kind, u.id, 'topo').href().replace(/\/topo$/, '');
          var mark = page && ui.topo && ui.topo.mark && ui.topo.mark(u.kind, u.id, page);
          if (!mark) return chip;
          var box = document.createElement('span');
          box.className = 'tkt-topo-trace-chip';
          box.append(chip, mark);
          return box;
        };
        // under a step's body in the reader, the lines of its log that name it, found as the console finds them
        var source = window.tkt.urn.parse(data.root || ''), log = null;
        function logLines() {
          if (!source || source.kind !== 'job') return Promise.resolve([]);
          return log = log || fetch(source.href() + '.json?tail=1000000', { headers: { Accept: 'application/json' } })
            .then(function (r) { return r.json(); }).then(function (j) { return String(j.tail || '').split('\n'); }, function () { return []; });
        }
        // docked in a console's side, a step read is also found in the console's log: its first place, then the next on each read again
        var docked = null, last = { id: null, at: -1 };
        try { docked = window.frameElement && window.parent.document.getElementById('buffer'); } catch (e) { docked = null; }
        if (docked) g.el.addEventListener('tkt-graph:read', function (ev) {
          var id = ev.detail.node.id, found = [].filter.call(docked.querySelectorAll('[data-urn]'), function (a) { return a.dataset.urn.split('#')[0] === id; });
          // a urn the log names only as text is found by the line that says it
          var lines = [].filter.call(docked.querySelectorAll('.logline .message, .logline'), function (l) { return !l.querySelector('.message'); });
          [id, id.split(':').pop()].forEach(function (said) { if (!found.length && said) found = lines.filter(function (l) { return l.textContent.indexOf(said) >= 0; }); });
          if (!found.length) return;
          last = { id: id, at: last.id === id ? (last.at + 1) % found.length : 0 };
          var hit = found[last.at];
          // the log alone scrolled, since scrolling into view would move every page that holds the console too
          var at = hit.getBoundingClientRect().top - docked.getBoundingClientRect().top;
          docked.scrollTo({ top: docked.scrollTop + at - (docked.clientHeight - hit.offsetHeight) / 2, behavior: 'smooth' });
          docked.querySelectorAll('.tkt-trace-found').forEach(function (e) { e.classList.remove('tkt-trace-found'); });
          void hit.offsetWidth;
          hit.classList.add('tkt-trace-found');
        });
        g.el.addEventListener('tkt-graph:read', function (ev) {
          var n = ev.detail.node;
          logLines().then(function (lines) {
            var body = g.reader.querySelector('.tkt-graph-body'), hits = [];
            lines.forEach(function (t, i) { if (window.tkt.urn.find(t).some(function (u) { return String(u) === n.id; })) hits.push([i + 1, t]); });
            if (g.readerId !== n.id || !body || !hits.length || g.reader.querySelector('.tkt-trace-lines')) return;
            var box = document.createElement('section'), head = document.createElement('p'), pre = document.createElement('pre'), code = document.createElement('code');
            box.className = 'tkt-trace-lines';
            head.textContent = 'Named on line' + (hits.length > 1 ? 's ' : ' ') + hits.map(function (h) { return h[0]; }).join(', ') + ' of the log';
            code.className = 'language-log';
            code.textContent = hits.map(function (h) { return h[1]; }).join('\n');
            pre.append(code);
            box.append(head, pre);
            body.after(box);
          });
        });
        // the log lines a step's reader shows are highlighted as the console's, their urns as chips
        new MutationObserver(function () {
          var ui = window.tktUi;
          if (ui && ui.highlightLog) g.reader.querySelectorAll('code.language-log:not([data-tkt-logged])').forEach(function (c) { c.dataset.tktLogged = '1'; ui.highlightLog(c); });
        }).observe(g.reader, { childList: true, subtree: true });
        var moves = (data.edges || []).slice(), pace = opts.pace == null ? 450 : opts.pace, seen = moves.length, stepping = false;
        repin(g);
        // a fade at the canvas's top or foot while steps lie past it
        g.G.onZoom(function (t) {
          var box = g.G.getGraphBbox(), half = g.G.height() / 2 / t.k, edge = 12 / t.k;
          g.canvas.classList.toggle('tkt-more-above', !!box && box.y[0] < t.y - half + edge);
          g.canvas.classList.toggle('tkt-more-below', !!box && box.y[1] > t.y + half - edge);
        });
        // framed below the tools, never so far out its steps crowd their labels; taller than that, on what is read, the newest step while playing, else the start
        g.framing = { pad: function () { return 0; }, inset: { top: 28, bottom: 56, side: 40 }, clear: true, cap: 4, whole: true, least: 26 / gap, foot: function () { return stepping; } };
        // a node framed is the whole column kept, scrolled to it
        g.frameOn = function (id) { g.fitView(600, id); };
        function step() {
          var e = moves.shift(), to = e && byId[e.target];
          stepping = !!e;
          if (!e) return;
          var fresh = to && !g.nodeById.has(to.id);
          g.merge({ nodes: fresh ? [pinned(to)] : [], edges: [Object.assign({}, e)] }, { fill: true });
          repin(g);
          g.fitView(pace);
          setTimeout(step, pace);
        }
        step();
        // while its job runs, the trace is read again and its new moves play on after those drawn
        function grow() {
          var src = opts.src || source.href() + '/topo.json';
          Promise.all([
            fetch(src, { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }),
            fetch(source.href() + '.json?tail=0', { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); })
          ]).then(function (got) {
            var more = got[0], job = got[1] || {};
            (more.nodes || []).forEach(function (n) { byId[n.id] = byId[n.id] || n; });
            var fresh = (more.edges || []).slice(seen);
            if (fresh.length) { seen += fresh.length; log = null; moves.push.apply(moves, fresh); if (!stepping) step(); }
            if (job.running) setTimeout(grow, 3000);
          }, function () { setTimeout(grow, 6000); });
        }
        if (source && source.kind === 'job') setTimeout(grow, 3000);
        return g;
      });
    });
  }
  tktUi.topo.trace = {
    card: function (target, opts) { return traceGraph(Object.assign({}, opts, { into: target })); },
    modal: function (opts) { return traceGraph(Object.assign({}, opts, { into: null })); },
    // whether a graph is a trace: one whose nodes past its root are its steps
    is: function (g) { return !!g && (g.types || []).some(function (t) { return t in MOVES; }) && !neighbors(g).length; },
    steps: function (g) { return (g.nodes || []).filter(function (n) { return n.type in MOVES; }).length; }
  };

  function crumbs(ui, kind, title, nodes) {
    var total = nodes.filter(function (n) { return n.total != null; })[0];
    return ui.crumbRow(title, nodes, {
      kind: kind, chips: true, count: total ? total.total : null, className: 'tkt-topology tkt-spread' + (kind === 'wiki' ? ' tkt-wiki-lineage' : ''),
      decorate: function (li, n, a) {
        if (n.total == null) return;
        var chip = ui.chip('topology', { total: n.total, depth: n.depth, urn: n.urn, graph: n.graph }), at = slot();
        if (at) {
          at.replaceChildren(chip);
          return void setTimeout(function () { li.remove(); });
        }
        li.className = 'tkt-subtask tkt-topology-total';
        li.removeAttribute('data-tkt-id');
        a.replaceWith(chip);
      }
    });
  }

  // the page's neighborhood asked once, however often its strip is drawn
  var asked = {};
  function neighborhood(href) {
    return asked[href] = asked[href] || fetch(href, { headers: { Accept: 'application/json' } }).then(function (res) { return res.json(); });
  }
  function place(body) {
    var ui = window.tktUi;
    if (!ui || !ui.pageUrn || !ui.crumbs) return void window.addEventListener('load', function () { place(body); }, { once: true });
    var u = ui.pageUrn();
    if (!u || !u.id || (u.kind !== 'ticket' && u.kind !== 'wiki' && u.kind !== 'src') || body.querySelector(':scope > nav.tkt-topology')) return;
    var held = crumbs(ui, u.kind, 'Topology', [{ label: '…', none: true }]);
    body.prepend(held);
    body.hidden = false;
    function swap(nav) { held.replaceWith(nav); held = nav; }
    // asked once the page has loaded, so it does not compete with the page's own requests
    if (document.readyState !== 'complete') return void window.addEventListener('load', fill, { once: true });
    fill();
    function fill() { neighborhood(topoHref(u)).then(function (g) {
      var near = g && Array.isArray(g.nodes) ? neighbors(g) : [];
      if (!near.length) return swap(crumbs(ui, u.kind, 'Topology', [{ label: 'No neighborhood', none: true }]));
      swap(crumbs(ui, u.kind, 'Topology', near.slice(0, SAMPLE).map(function (n) {
        var label = n.title || n.id;
        return { id: n.id, kind: n.kind, folder: n.kind === 'src' && n.relation === 'parent', href: pageHref(n), label: label, title: (TIPS[n.relation] || n.relation) + ': ' + label };
      }).concat([{ label: 'Total: ' + near.length, none: true, total: near.length, depth: 1, urn: g.root, graph: g }])));
    }, function () { swap(crumbs(ui, u.kind, 'Topology', [{ label: 'unavailable', none: true }])); }); }
  }

  // as soon as the Metadata card's body exists, so its row's line is held before the data lands
  function watch() {
    var found = document.querySelector('.tkt-card-metadata > .tkt-card-body');
    if (found) return place(found);
    var mo = new MutationObserver(function () {
      var body = document.querySelector('.tkt-card-metadata > .tkt-card-body');
      if (body) { mo.disconnect(); place(body); }
    });
    mo.observe(document.documentElement, { childList: true, subtree: true });
    window.addEventListener('load', function () { setTimeout(function () { mo.disconnect(); }, 5000); });
  }

  // the strip kept first in the Metadata card when its rows are drawn again, as it was built
  document.addEventListener('tkt-redrawn', function (e) {
    var body = e.target.matches('table.label-value') && e.target.closest('.tkt-card-metadata > .tkt-card-body'), old = body && body.querySelector(':scope > nav.tkt-topology');
    if (old && body.firstElementChild !== old) body.prepend(old);
  });
  // a page asked as view=topo is its neighborhood in three panes, and as view=graph that neighborhood's graph alone, either in a card where its content was
  function paged() {
    var ui = window.tktUi, u = ui && ui.pageUrn && ui.pageUrn(), at = document.querySelector('.content');
    if (!u || !u.id || !at || !/^(ticket|wiki|src|job)$/.test(u.kind) || !(window.tkt && window.tkt.ui && window.tkt.ui.graph)) return;
    [].forEach.call(at.children, function (c) { c.hidden = true; });
    var q = new URLSearchParams(location.search), zoom = q.get('zoom') || '', hops = q.get('hops') || '';
    // a job's topo is its trace, drawn as it grows
    if (view === 'topo' && u.kind === 'job') return void window.tkt.ui.topo.trace.card(at, { src: topoHref(u) + '.json', minHeight: 480 });
    if (view === 'topo') return void window.tkt.ui.topo.graph.card(at, { src: topoHref(u) + '.json', minHeight: 480, zoom: zoom, hops: hops });
    var src = topoHref(u) + '.json' + (zoom || hops ? '?zoom=' + (zoom || 4) + '&hops=' + (hops || 1) : '');
    window.tkt.ui.graph.card(at, { src: src, label: 'Graph', layout: 'horizontal', minHeight: 480 }).then(function (g) {
      g.pages.hidden = true;
      g.reader.hidden = true;
      g.panes([0, 1, 0]);
      g.labelAll = g.graph.nodes.length <= 12;
      g.framing = { pad: function () { return 40; }, whole: true, cap: Infinity };
    });
  }
  var view = new URLSearchParams(location.search).get('view'), graphed = view === 'topo' || view === 'graph';
  // the ui's scripts load after this one, and every deferred script has run by DOMContentLoaded
  var ui = window.tktUi;
  // the main menu's place for the page's topology chip, made on first ask
  function slot() {
    var lhs = document.querySelector('header .mainmenu ul.mainmenu-lhs'), li = lhs && lhs.querySelector(':scope > li.tkt-topologyli');
    if (lhs && !li) { li = document.createElement('li'); li.className = 'tkt-topologyli'; lhs.append(li); }
    return li;
  }
  function played(chip) {
    var m = chip.querySelector('.tkt-wgt-lhs > *');
    if (m && m.play) m.play();
  }
  // the main menu's chip is the page's own: live where the page serves a topo.json beside it, disabled where it does not
  function start() {
    var ui = window.tktUi, li = slot();
    if (!li || !ui || !ui.chip) return void (document.readyState !== 'complete' && window.addEventListener('load', start, { once: true }));
    if (li.firstChild) return;
    // a urn chip dropped on it opens that resource's topology, as a click opens the page's
    if (ui.urnDrop) ui.urnDrop(li, function (urn) {
      var u = window.tkt.urn.load(urn), t = ui.topo && ui.topo.graph, open = t && t.modal || ui.graph && ui.graph.modal;
      if (!u || !u.id || !open) return ui.toast && ui.toast('Topology does not take ' + urn, 'warning');
      open({ src: topoHref(u) + '.json', label: 'Topo' });
    });
    var chip = ui.chip('topology', { disabled: true, play: false }), at = location.pathname.replace(/\/$/, ''), src = at + '/topo.json';
    li.append(chip);
    window.addEventListener('load', function () {
      // the site's home is another page shown at the root, with no address of its own to ask under
      if (!at) return played(chip);
      fetch(src, { headers: { Accept: 'application/json' } }).then(function (res) {
        return /json/.test(res.headers.get('content-type') || '') ? res.json() : null;
      }).then(function (g) {
        if (g && Array.isArray(g.nodes)) {
          var t = ui.topo.trace, traced = t.is(g);
          var live = ui.chip('topology', traced ? { total: t.steps(g), depth: 1, urn: g.root, graph: g, src: src, play: false, draw: t.modal, zooms: false }
            : { total: neighbors(g).length, depth: 1, urn: g.root, graph: g, src: src, play: false });
          chip.replaceWith(live);
          chip = live;
        }
        // only the chip that stays plays its icon, once
        played(chip);
      }, function () { played(chip); });
    }, { once: true });
  }
  // a page that is a trace alone, as a console's side frames one: the trace card fills it, the reader in its drawer
  function embedded() {
    var at = document.querySelector('.tkt-trace-embed[data-src]');
    if (!at || !window.tkt.ui.topo.trace) return;
    // ready once its card is drawn, said as a framed page says it, to whoever frames it
    window.tkt.ui.topo.trace.card(at, { src: at.dataset.src }).then(function () {
      document.documentElement.setAttribute('data-tkt-ready', '');
      if (window.parent !== window) parent.postMessage({ tkt: 'frame-ready' }, location.origin);
    });
  }
  // a trace alone is drawn once its page is parsed, not held for the page's last load
  if (document.querySelector('.tkt-trace-embed')) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', embedded, { once: true }); else embedded(); }
  else if (graphed) window.addEventListener('load', paged, { once: true });
  else if (ui && ui.crumbs && ui.pageUrn) { watch(); start(); } else document.addEventListener('DOMContentLoaded', function () { watch(); start(); });
})();
