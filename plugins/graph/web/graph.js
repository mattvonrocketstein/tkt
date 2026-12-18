// a graph json drawn by force-graph, with its pages by type beside it and a reader for the one selected; it knows only the json
(function () {
  'use strict';
  var PALETTE = ['#88c0d0', '#a3be8c', '#b48ead', '#ebcb8b', '#d08770', '#81a1c1', '#8fbcbb', '#bf616a'];

  var LABEL_FONT = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif';

  function css(box, name, fallback) {
    return getComputedStyle(box).getPropertyValue(name).trim() || fallback;
  }
  // a hex color at an alpha, as rgba
  function hexA(hex, a) {
    var h = hex.replace('#', '');
    if (h.length === 3) h = h.replace(/./g, '$&$&');
    var v = parseInt(h.slice(0, 6), 16);
    return isNaN(v) ? hex : 'rgba(' + (v >> 16 & 255) + ',' + (v >> 8 & 255) + ',' + (v & 255) + ',' + a + ')';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }
  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  function Graph(box) {
    var api = this;
    api.el = box;
    // the frame holds the box and whatever an addon puts before it, so a dock moves them together
    api.frame = box.closest('.tkt-graph-frame') || el('div', 'tkt-graph-frame');
    if (!api.frame.isConnected) { box.before(api.frame); api.frame.append(box); }
    // a card's header tools, where the layout and dock controls go
    api.headSlot = api.frame.querySelector('.tkt-graph-head');
    api.docked = 'page';
    box.addEventListener('tkt-graph:loaded', function () { setTimeout(function () { api.dockable(); api.fittable(); }); }, { once: true });
    api.src = box.dataset.src;
    api.data = box.tktData || null;
    api.pages = box.querySelector('.tkt-graph-pages');
    api.canvas = box.querySelector('.tkt-graph-canvas');
    api.reader = box.querySelector('.tkt-graph-reader');
    api.graph = { nodes: [], edges: [], types: [] };
    api.nodeById = new Map();
    api.readerId = null;
    api.hoverId = null;
    api.near = new Set();
    api.anchorId = null;
    api.click = function (n) { api.focus(n.id); };
    // past either count a graph is large; each size's layout a dag mode, rings, or none for the plain force, an addon's to set
    api.largeAt = { nodes: 150, edges: 400 };
    api.layouts = { small: null, large: null };
    api.ringGap = 140;
    api.labelTop = 20;
    api.particles = 'auto';
    api.large = false;
    api.prominent = new Set();
    api.G = ForceGraph()(api.canvas)
      .nodeId('id')
      .backgroundColor(css(box, '--tkt-graph-bg', '#242933'))
      .nodeRelSize(4)
      .nodeLabel(function (n) { return esc(n.title); })
      .nodeCanvasObjectMode(function () { return 'replace'; })
      .nodeCanvasObject(function (n, ctx, scale) { api.paint(n, ctx, scale); })
      .nodePointerAreaPaint(function (n, color, ctx) {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(n.x || 0, n.y || 0, api.radius(n) + 3, 0, 2 * Math.PI);
        ctx.fill();
      })
      .linkColor(function (l) {
        var s = (api.linkStyles || {})[l.relation];
        if (s && s.color) return hexA(s.color, api.lit(l) ? 1 : 0.85);
        return api.lit(l) ? hexA(api.blip(), 0.8) : hexA(css(box, '--tkt-graph-edge', '#434c5e'), api.large ? 0.3 : 0.7);
      })
      .linkWidth(function (l) {
        var s = (api.linkStyles || {})[l.relation], w = api.lit(l) ? 2 : api.large ? 0.4 : 0.7;
        return s && s.width ? (s.width < 1 && !api.lit(l) ? s.width : Math.max(w, s.width)) : w;
      })
      .linkLineDash(function (l) { var s = (api.linkStyles || {})[l.relation]; return s && s.dash || null; })
      .linkCurvature(0.12)
      .linkDirectionalParticles(function (l) {
        if (api.particles === 'off') return 0;
        return api.lit(l) ? 4 : api.large && api.particles !== 'on' ? 0 : 2;
      })
      .linkDirectionalParticleWidth(function (l) { return api.lit(l) ? 2.6 : 1.7; })
      .linkDirectionalParticleSpeed(0.003)
      .linkDirectionalParticleColor(function () { return api.blip(); })
      .onNodeHover(function (n) { api.hover(n); })
      .onNodeClick(function (n, ev) { api.click(n, ev); })
      .warmupTicks(80)
      .cooldownTime(4000)
      .d3AlphaDecay(0.05)
      .d3VelocityDecay(0.55);
    // a double click zooms in twice over at the point clicked, out with shift, and holds the view there
    api.canvas.addEventListener('dblclick', function (e) {
      var r = api.canvas.getBoundingClientRect(), k = api.G.zoom(), f = e.shiftKey ? 0.5 : 2;
      var p = api.G.screen2GraphCoords(e.clientX - r.left, e.clientY - r.top), c = api.G.screen2GraphCoords(r.width / 2, r.height / 2);
      e.preventDefault();
      api.hold(true);
      api.G.centerAt(p.x + (c.x - p.x) / f, p.y + (c.y - p.y) / f, 300);
      api.G.zoom(k * f, 300);
    });
    // the browser's context menu event, since the engine drops a right click that moved at all; a node under the pointer is left to its own
    api.canvas.addEventListener('contextmenu', function (e) {
      e.preventDefault();
      if (!api.canvas.classList.contains('tkt-graph-over')) api.menu(e);
    });
    api.G.d3Force('charge').strength(-140);
    api.G.onEngineStop(function () { api.autofit(); });
    var sized = null;
    new ResizeObserver(function () {
      api.G.pauseAnimation().width(api.canvas.clientWidth).height(api.canvas.clientHeight).resumeAnimation();
      clearTimeout(sized);
      sized = setTimeout(function () { api.autofit(); }, 200);
    }).observe(api.canvas);
    // the user's own zoom or pan holds the view; heard on the way down, since the engine keeps these events to itself
    api.canvas.addEventListener('wheel', function (e) { if (!e.target.closest('button, a')) { api.focused = null; api.hold(true); } }, { capture: true, passive: true });
    api.canvas.addEventListener('pointerdown', function (e) {
      if (e.target.closest('button, a')) return;
      var x = e.clientX, y = e.clientY;
      function move(m) {
        if (Math.abs(m.clientX - x) + Math.abs(m.clientY - y) < 5) return;
        api.focused = null;
        api.hold(true);
        done();
      }
      function done() {
        removeEventListener('pointermove', move, true);
        removeEventListener('pointerup', done, true);
      }
      addEventListener('pointermove', move, true);
      addEventListener('pointerup', done, true);
    }, true);
    addEventListener('resize', function () { api.fit(); });
    // the canvas's background follows the skin's theme when it flips; its other colors are read at each paint
    new MutationObserver(function () { api.G.backgroundColor(css(box, '--tkt-graph-bg', '#242933')); if (api.graph.types) api.recolor(); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    var fits = new ResizeObserver(function () { api.clipped(); });
    fits.observe(api.pages);
    fits.observe(api.reader);
    api.layout(new URLSearchParams(location.search).get('layout') || box.dataset.layout || 'vertical');
  }

  // the box down to the window's foot from wherever it starts; when that leaves it under its least, a whole window tall, to be scrolled to; longer by an open drawer, so the drawer pushes the rest down
  Graph.prototype.fit = function () {
    if (this.el.dataset.frame === 'bar') return;
    if (this.docked !== 'page' || this.el.dataset.frame === 'parent') { this.el.style.height = this.el.style.minHeight = ''; return; }
    var least = this.minHeight || 320, room = innerHeight - (this.el.getBoundingClientRect().top + window.scrollY) - 12;
    this.el.style.minHeight = Math.min(least, innerHeight - 24) + 'px';
    var drawer = this.pages && this.pages.querySelector('.tkt-graph-drawer');
    var extra = drawer && !drawer.hidden && this.orientation === 'horizontal' && !this.pages.classList.contains('tkt-drawer-auto') ? drawer.offsetHeight + 8 : 0;
    this.el.style.height = (room >= least ? room : innerHeight - 24) + extra + 'px';
  };

  // the whole box in the window, scrolled to if it is not, so a drawer opening at its foot is seen
  Graph.prototype.reveal = function () {
    var r = this.el.getBoundingClientRect();
    if (this.docked === 'page' && (r.bottom > innerHeight + 1 || r.top < 0)) this.el.scrollIntoView({ block: r.height <= innerHeight ? 'end' : 'start', behavior: 'smooth' });
  };

  // where the frame sits: in the page, centered in a modal, or over the whole window; Escape or the modal's close returns it
  Graph.prototype.dock = function (mode) {
    var api = this, ui = window.tktUi, frame = api.frame, was = api.docked;
    mode = mode === 'modal' && ui && ui.modal ? 'modal' : mode === 'full' ? 'full' : 'page';
    if (mode === was) return;
    if (!api.spot) { api.spot = document.createComment('tkt-graph'); frame.before(api.spot); }
    api.docked = mode;
    frame.classList.toggle('is-full', mode === 'full');
    if (mode === 'modal') {
      if (!api.modal) {
        api.modal = ui.modal('tkt-graph-modal');
        api.modal.addEventListener('close', function () { if (api.docked === 'modal') api.dock('page'); });
      }
      api.modal.append(frame);
      api.closer();
      if (!api.modal.open) api.modal.showModal();
    } else {
      if (frame.parentElement !== api.spot.parentElement) api.spot.after(frame);
      if (api.modal && api.modal.open) api.modal.close();
    }
    if (api.shut) {
      var off = mode === 'page';
      api.shut.setAttribute('aria-disabled', off ? 'true' : 'false');
      api.shut.title = off ? 'Close: Already in the page' : 'Close';
    }
    if (api.docks) api.docks.set(mode);
    api.fit();
    api.emit('dock', { mode: mode });
  };

  // the close button beside the dock, returning the frame to the page; shown off while it is already there
  Graph.prototype.closer = function () {
    var api = this, ui = window.tktUi;
    if (!api.shut && ui && ui.iconButton) {
      api.shut = ui.iconButton('x', 'Close');
      api.shut.classList.add('tkt-graph-close');
      api.shut.addEventListener('click', function (e) {
        e.preventDefault();
        if (api.docked === 'modal') api.modal.close();
        else if (api.docked === 'full') api.dock('page');
      });
    }
    if (!api.shut) return null;
    if (api.docks && api.docks.parentElement) api.docks.after(api.shut);
    else (api.headSlot || api.frame).append(api.shut);
    return api.shut;
  };

  // the dock dropdown, in an addon's dockSlot or else at the frame's corner, once the ui's dock menu is there
  Graph.prototype.dockable = function () {
    var api = this, ui = window.tktUi;
    if (api.docks || !ui || !ui.iconmenu) return;
    var places = [['page', 'layout-2', 'Dock: In Page'], ['modal', 'box-align-center', 'Dock: Centered'], ['full', 'window-maximize', 'Dock: Full Screen']];
    api.docks = ui.iconmenu(places, api.docked, function (m) { api.dock(m); }, 'Dock');
    api.docks.classList.add('tkt-graph-dock');
    api.docks.set(api.docked);
    if (api.headSlot || api.dockSlot) (api.headSlot || api.dockSlot).append(api.docks);
    else { api.docks.classList.add('is-corner'); api.frame.append(api.docks); }
    api.closer();
    if (api.shut) {
      api.shut.setAttribute('aria-disabled', api.docked === 'page' || !api.docked ? 'true' : 'false');
      if (api.shut.getAttribute('aria-disabled') === 'true') api.shut.title = 'Close: Already in the page';
    }
    addEventListener('keydown', function (e) { if (e.key === 'Escape' && api.docked === 'full') api.dock('page'); });
  };

  // the nodes that make up the graph's body: those within reach of its middle, a far straggler left out so it cannot shrink the rest; more than a tenth of the nodes out there is a group of the graph, and stays in
  Graph.prototype.body = function () {
    var nodes = this.graph.nodes.filter(function (n) { return n.x != null; });
    function mid(vals) { return vals.sort(function (a, b) { return a - b; })[Math.floor(vals.length / 2)] || 0; }
    var cx = mid(nodes.map(function (n) { return n.x; })), cy = mid(nodes.map(function (n) { return n.y; }));
    var far = nodes.map(function (n) { return Math.hypot(n.x - cx, n.y - cy); }), sorted = far.slice().sort(function (a, b) { return a - b; });
    var reach = 2 * (sorted[Math.floor(sorted.length * 0.75)] || 0);
    var near = nodes.filter(function (n, i) { return far[i] <= reach; });
    return new Set(nodes.length - near.length > nodes.length / 10 ? nodes : near);
  };

  // a graph's framing, set per graph: pad, inset per side, clear of the controls over the canvas, cap and least zooms, whole or body, and foot for where a too-tall graph rests
  Graph.prototype.framing = {
    pad: function (w, h) { return Math.max(8, Math.min(60, Math.round(Math.min(w, h) * 0.08))); },
    inset: null, clear: false, cap: 2.5, whole: false, least: 0, foot: null
  };

  // how far the controls placed over the canvas reach in from its top and its foot; none while they ride in the minimap's bar
  Graph.prototype.overlap = function () {
    var c = this.canvas.getBoundingClientRect(), o = { top: 0, bottom: 0 };
    [].forEach.call(this.canvas.children, function (e) {
      if (e.hidden || getComputedStyle(e).position !== 'absolute') return;
      var r = e.getBoundingClientRect();
      if (!r.height) return;
      if (r.top - c.top < c.height / 2) o.top = Math.max(o.top, r.bottom - c.top);
      else o.bottom = Math.max(o.bottom, c.bottom - r.top);
    });
    return o;
  };

  // the view framed as the graph's framing says, eased over ms; a graph too tall for its least zoom stays on the node at, what is read, else its head or foot
  Graph.prototype.fitView = function (ms, at) {
    var c = this.canvas, f = Object.assign({}, Graph.prototype.framing, this.framing), G = this.G, W = G.width(), H = G.height();
    if (!c.clientWidth || !c.clientHeight) return;
    var body = f.whole ? null : this.body();
    if (body && !body.size) return;
    var box = body ? G.getGraphBbox(function (n) { return body.has(n); }) : G.getGraphBbox();
    if (!box) return;
    var p = f.pad(W, H), i = f.inset || {}, o = f.clear ? this.overlap() : {};
    var top = p + (i.top || 0) + (o.top || 0), bottom = p + (i.bottom || 0) + (o.bottom || 0), side = p + (i.side || 0);
    var k = Math.min((W - 2 * side) / (box.x[1] - box.x[0]), (H - top - bottom) / (box.y[1] - box.y[0]), f.cap);
    var y = (box.y[0] + box.y[1]) / 2 - (top - bottom) / 2 / k;
    if (k < f.least) {
      k = f.least;
      var read = this.nodeById.get(at || this.readerId), head = box.y[0] + (H / 2 - top) / k, foot = box.y[1] - (H / 2 - bottom) / k;
      y = Math.min(Math.max(read && read.y != null ? read.y : f.foot && f.foot() ? foot : head, head), foot);
    }
    ms = ms == null ? 300 : ms;
    G.centerAt((box.x[0] + box.x[1]) / 2, y, ms);
    G.zoom(k, ms);
  };

  // framed as the layout rests or the canvas changes size, unless the user holds the view; held on a node it frames it, or only centers it while following the reader
  Graph.prototype.autofit = function () {
    var n = this.held && this.focused && this.nodeById.get(this.focused);
    if (n && this.follow && n.x != null) this.G.centerAt(n.x, n.y, 400);
    else if (n) this.frameOn(this.focused);
    else if (!this.held) this.fitView();
  };

  // whether the user's view is held against the automatic fit, shown on the fit control: lit while the fit follows
  Graph.prototype.hold = function (on) {
    this.held = on;
    if (this.fitter) this.fitter.classList.toggle('tkt-on', !on);
  };

  // framed on demand, any hold let go
  Graph.prototype.refit = function () {
    this.focused = null;
    this.hold(false);
    this.fitView();
  };

  // the fit control, on the graph beside the minimap's lamp
  Graph.prototype.fittable = function () {
    var api = this, ui = window.tktUi;
    if (api.fitter || api.el.dataset.frame === 'bar') return;
    api.fitter = ui && ui.iconButton ? ui.iconButton('focus-centered', 'Fit') : el('button', 'tkt-ui-iconbtn', '⤢');
    api.fitter.classList.add('tkt-mode-lamp', 'tkt-graph-fitter');
    api.fitter.classList.toggle('tkt-on', !api.held);
    api.fitter.addEventListener('click', function () { api.refit(); });
    // fit, then the layout's menu beside the dock's, and none for a graph whose caller pins its nodes
    var strip = el('div', 'tkt-graph-layouts');
    strip.append(api.fitter);
    if (ui && ui.iconmenu && !api.el.dataset.pinned) strip.append(api.layoutMenu(ui));
    api.strip = strip;
    api.canvas.append(strip);
    api.toolsTo(api.mini);
  };

  // the layout's icon menu, its picks lamps: auto the page's own choice for small and large graphs
  var LAYOUT_PICKS = [['auto', 'wand', 'Auto layout'], ['force', 'affiliate', 'Force layout'], ['lr', 'layout-columns', 'Left to right'],
    ['td', 'layout-rows', 'Top down'], ['radialout', 'circles-dots', 'Radial'], ['rings', 'chart-bubble', 'Rings']];
  Graph.prototype.layoutMenu = function (ui) {
    var api = this, menu = ui.iconmenu(LAYOUT_PICKS, api.forced || 'auto', function (key) {
      api.chosen = api.chosen || api.layouts;
      api.forced = key === 'auto' ? '' : key;
      var one = key === 'force' ? null : key;
      api.layouts = key === 'auto' ? api.chosen : { small: one, large: one };
      menu.set(key);
      api.retune();
      api.refit();
    }, 'Layout', { lamps: true });
    return api.layoutDrop = menu;
  };

  // the graph's canvas as the ui's minimap, made once; each flip gives the box's room to the pages and reader, or takes it back
  Graph.prototype.floater = function () {
    var api = this;
    return api.float = api.float || window.tktUi.minimap(api.canvas, {
      title: 'Graph',
      icon: 'poly-icosahedron',
      at: (api.miniPlace || {}).at,
      geometry: (api.miniPlace || {}).geometry,
      within: function () { return (api.miniPlace || {}).within ? api.el.closest((api.miniPlace || {}).within) : null; },
      kind: 'tkt-graph-minimap',
      pick: function () { api.minimap(); },
      shut: function () { (api.miniShut || function () { api.minimap(false); })(); },
      flip: function (on) {
        api.mini = on;
        api.toolsTo(on);
        api.el.classList.toggle('is-minimap', on);
        api.hold(false);
        api.fit();
        api.emit('minimap', { on: on });
      },
    });
  };

  // the graph alone floated as a minimap, or back in its pane; a graph in a modal that pops out is popped out first, one docked elsewhere returns to the page
  Graph.prototype.minimap = function (on) {
    var m = this.floater();
    on = on === undefined ? !m.shown : !!on;
    if (on && !m.shown && this.popper) this.popper.pop(true);
    else if (on && !m.shown && this.docked !== 'page') this.dock('page');
    return m.toggle(on);
  };

  // the minimap's lamp, on the graph itself so it goes where the graph goes: lit while the graph is in its pane, dim while it floats
  Graph.prototype.minimappable = function () {
    var api = this;
    if (api.lamp) return;
    api.lamp = api.floater().lamp('Minimap: float the graph over the page, or return it to its pane', true);
    api.lamp.classList.add('tkt-graph-minilamp');
    api.canvas.append(api.lamp);
    api.toolsTo(api.mini);
  };

  // the layout buttons and the minimap's lamp in the floated minimap's bar, before its close; on the canvas otherwise
  Graph.prototype.toolsTo = function (floated) {
    var api = this, bar = floated && api.float && api.float.el.querySelector(':scope > .tkt-toolbox-bar');
    // floated, in the float's bar; else beside the dock's menu in the head, where there is one, else on the canvas
    var docked = api.docks && api.docks.parentNode === api.headSlot && api.docks;
    [api.strip, api.lamp].forEach(function (n) {
      if (!n) return;
      if (bar) bar.insertBefore(n, bar.querySelector(':scope > .tkt-toolbox-shut'));
      else if (docked) docked.before(n);
      else api.canvas.append(n);
    });
  };

  // vertical lays pages, graph and reader out as columns; horizontal as rows, with handles to size the outer two
  Graph.prototype.layout = function (chosen) {
    this.orientation = chosen === 'horizontal' ? 'horizontal' : 'vertical';
    this.el.classList.toggle('is-rows', this.orientation === 'horizontal');
    [this.pages, this.reader].forEach(function (p) { if (p) p.style.flex = p.style.maxHeight = p.style.maxWidth = ''; });
    this.splitters();
    this.fit();
    return this.orientation;
  };

  // the three panes sized as shares of the box, pages, graph and reader, as 10, 80, 10; a handle's drag sizes them after
  Graph.prototype.panes = function (shares) {
    var total = shares[0] + shares[1] + shares[2], api = this;
    [[this.pages, shares[0]], [this.canvas, shares[1]], [this.reader, shares[2]]].forEach(function (p) {
      if (!p[0]) return;
      p[0].style.flex = p[1] + ' ' + p[1] + ' 0';
      if (p[0] !== api.canvas) Object.assign(p[0].style, { maxHeight: 'none', maxWidth: 'none', minHeight: '0', minWidth: '0', overflow: 'auto' });
    });
    this.shares = shares.map(function (s) { return s / total; });
  };

  // a handle beside the graph on each side, dragged to size the pane there: its height in rows, its width in columns
  Graph.prototype.splitters = function () {
    var api = this, box = this.el;
    if (box.querySelector('.tkt-graph-split')) return;
    [[this.canvas, this.pages, 1], [this.reader, this.reader, -1]].forEach(function (s) {
      var before = s[0], pane = s[1], sign = s[2], handle = el('div', 'tkt-graph-split');
      handle.title = 'Drag to resize';
      handle.addEventListener('pointerdown', function (e) {
        e.preventDefault();
        handle.setPointerCapture(e.pointerId);
        var rows = api.orientation === 'horizontal', at0 = rows ? e.clientY : e.clientX, rect = pane.getBoundingClientRect();
        var size0 = rows ? rect.height : rect.width, room = rows ? box.clientHeight : box.clientWidth;
        function move(m) {
          var size = Math.max(rows ? 32 : 120, Math.min(room - 120, size0 + sign * ((rows ? m.clientY : m.clientX) - at0)));
          if (rows && pane === api.pages && api.pagesDrawerOpts) { api.pagesDrawerOpts.rest = size; pane.style.setProperty('--tkt-drawer-rest', size + 'px'); return; }
          if (rows && pane === api.reader && api.readerDrawerOpts) {
            api.readerDrawerOpts.open = size;
            pane.style.setProperty('--tkt-drawer-open', size + 'px');
            pane.classList.add('tkt-drawer-open');
            return;
          }
          pane.style.flex = '0 0 ' + size + 'px';
          pane.style[rows ? 'maxHeight' : 'maxWidth'] = 'none';
        }
        function up() {
          handle.removeEventListener('pointermove', move);
          handle.removeEventListener('pointerup', up);
        }
        handle.addEventListener('pointermove', move);
        handle.addEventListener('pointerup', up);
      });
      box.insertBefore(handle, before);
    });
  };

  // in rows, the pages above the graph as a drawer: about rest px tall, cut at a whole line, drawn out on hover to its contents up to open of the box, put back by a selection until the pointer leaves; before any selection it stands at start of the box
  Graph.prototype.pagesDrawer = function (o) {
    var api = this, box = this.el, pages = this.pages, timer = 0, held = false, fresh = !api.readerId;
    api.pagesDrawerOpts = o = Object.assign({ rest: 56, open: 0.6, start: 0.66 }, o);
    pages.classList.add('tkt-drawer-auto');
    pages.style.setProperty('--tkt-drawer-rest', o.rest + 'px');
    pages.style.flex = pages.style.maxHeight = '';
    // the foot of the last line that ends within rest, else of the first line, so the shut drawer shows no half line
    function rest() {
      var top = pages.getBoundingClientRect().top - pages.scrollTop, pad = parseFloat(getComputedStyle(pages).paddingBottom) || 0, best = 0, first = 0;
      var lines = [].map.call(pages.querySelectorAll('a, [class*="-head"]'), function (e) {
        var r = e.getBoundingClientRect();
        return e.offsetParent ? { head: r.top - top, foot: r.bottom - top } : null;
      }).filter(function (l) { return l && l.foot > 0; });
      lines.forEach(function (l) {
        if (!first || l.foot < first) first = l.foot;
        if (l.foot + pad <= o.rest && l.foot > best) best = l.foot;
      });
      var end = best || first || o.rest - pad, next = Infinity;
      lines.forEach(function (l) { if (l.head >= end - 1 && l.head < next) next = l.head; });
      return Math.floor(Math.min(end + pad, next));
    }
    function draw(on, now) {
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (on) pages.style.setProperty('--tkt-drawer-open', Math.min(contentHeight(pages), box.clientHeight * o.open) + 'px');
        else pages.style.setProperty('--tkt-drawer-rest', rest() + 'px');
        if (!on) pages.scrollTop = 0;
        pages.classList.toggle('tkt-drawer-open', on);
      }, now ? 0 : on ? 120 : 260);
    }
    // its first share measured when the box has a size, which a box built before it is shown has not yet
    function start() { if (fresh) pages.style.setProperty('--tkt-drawer-open', box.clientHeight * o.start + 'px'); }
    // drawn out to its first share again, as when the graph was first shown, for a graph loaded with nothing in the reader
    api.pagesFresh = function () {
      fresh = true;
      held = false;
      start();
      pages.classList.add('tkt-drawer-open');
    };
    if (fresh) {
      start();
      pages.classList.add('tkt-drawer-open');
      var sized = new ResizeObserver(function () { if (!fresh) return sized.disconnect(); start(); });
      sized.observe(box);
    }
    pages.addEventListener('pointerenter', function () { if (!held && !fresh) draw(true); });
    pages.addEventListener('pointerleave', function () { held = false; if (!fresh) draw(false); });
    pages.addEventListener('transitionend', function (e) { if (e.propertyName === 'flex-basis') api.fit(); });
    box.addEventListener('tkt-graph:select', function () { fresh = false; held = true; draw(false, true); });
  };

  // what a drawer pane's contents need, so an open drawer is never taller than what it holds
  function contentHeight(pane) {
    var cs = getComputedStyle(pane), top = pane.getBoundingClientRect().top - pane.scrollTop, foot = 0;
    [].forEach.call(pane.children, function (c) {
      if (c.offsetParent) foot = Math.max(foot, c.getBoundingClientRect().bottom - top + (parseFloat(getComputedStyle(c).marginBottom) || 0));
    });
    var h = Math.ceil((foot || parseFloat(cs.paddingTop)) + parseFloat(cs.paddingBottom) + parseFloat(cs.borderBottomWidth));
    return pane.scrollHeight > pane.clientHeight ? Math.max(h, pane.scrollHeight + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth)) : h;
  }

  // in rows, the reader under the graph as a drawer: open at its remembered size, open px or share of the box, while something is read, a drag of its handle the size it remembers; shrunk to its headline by a click on the graph's empty ground, giving the graph the room; at load it peeks at start of the box if given, else at peek
  Graph.prototype.readerDrawer = function (o) {
    var api = this, box = this.el, reader = this.reader;
    api.readerDrawerOpts = o = Object.assign({ share: 0.8, peek: 0.12 }, o);
    // its size, leaving the graph a strip of at least 100px beside everything else in the box
    function open() {
      var others = [].reduce.call(box.children, function (s, c) { return c === reader || c === api.canvas ? s : s + c.getBoundingClientRect().height; }, 0);
      return Math.min(o.open || Math.round(box.clientHeight * o.share), box.clientHeight - others - 100, contentHeight(reader));
    }
    reader.classList.add('tkt-drawer-auto');
    reader.style.flex = reader.style.maxHeight = '';
    // the foot of the reader's first line of text, so the shut drawer keeps what is read named
    function rest() {
      var cs = getComputedStyle(reader), walk = document.createTreeWalker(reader, NodeFilter.SHOW_TEXT), t, foot = 0, range = document.createRange();
      while (!foot && (t = walk.nextNode())) {
        if (!t.textContent.trim() || !t.parentElement.offsetParent) continue;
        range.selectNodeContents(t);
        var r = range.getClientRects()[0];
        if (r) foot = r.bottom - reader.getBoundingClientRect().top + reader.scrollTop;
      }
      return Math.ceil((foot || 24) + parseFloat(cs.paddingBottom) + parseFloat(cs.borderBottomWidth));
    }
    // shut to its headline, peeking a little way open, or open to its full size
    var state = '';
    function draw(how) {
      var on = how !== 'shut';
      state = reader.dataset.drawer = how;
      if (how === 'open') { reader.style.setProperty('--tkt-drawer-open', open() + 'px'); api.reveal(); }
      if (how === 'peek') reader.style.setProperty('--tkt-drawer-open', Math.max(rest(), Math.round(box.clientHeight * (fresh && o.start ? o.start : o.peek))) + 'px');
      if (!on) { reader.scrollTop = 0; reader.style.setProperty('--tkt-drawer-rest', rest() + 'px'); }
      reader.classList.toggle('tkt-drawer-open', on);
    }
    // until something other than the center is picked, the peek is start of the box when given
    var fresh = true;
    draw('peek');
    // once entered, leaving it northward for the graph draws it back to a peek
    var entered = false;
    reader.addEventListener('pointerenter', function () { entered = true; });
    reader.addEventListener('pointerleave', function (e) {
      if (!entered || e.buttons) return;
      entered = false;
      if (e.clientY < reader.getBoundingClientRect().top && reader.classList.contains('tkt-drawer-open')) draw('peek');
    });
    reader.addEventListener('transitionend', function (e) { if (e.propertyName === 'flex-basis') api.fit(); });
    // what is read arrives after the pick, so the open drawer sizes again to it
    var later = 0;
    new MutationObserver(function () {
      clearTimeout(later);
      later = setTimeout(function () { if (state === 'open') draw('open'); }, 60);
    }).observe(reader, { childList: true, subtree: true });
    this.el.addEventListener('tkt-graph:select', function (e) {
      var center = e.detail.node && e.detail.node.id === (api.graph && api.graph.root);
      if (!center) fresh = false;
      draw(center ? 'peek' : 'open');
    });
    api.G.onBackgroundClick(function () { api.focused = null; api.hold(false); draw('shut'); });
  };

  // the graph's menu at a right-click on its background: its own controls, a submenu per group, each item standing for a control shown; a listener of its menu event adds to the items before it opens
  Graph.prototype.menu = function (ev) {
    var api = this, ui = window.tktUi;
    if (!ui || !ui.menu) return;
    var items = [
      ui.menu.group(api.layoutDrop ? api.layoutDrop.button : { label: 'Layout' }, [[api.layoutDrop], [api.fitter]]),
      ui.menu.group(api.docks ? api.docks.button : { label: 'Dock' }, [[api.docks], [api.lamp, api.shut]]),
    ].filter(Boolean);
    this.emit('menu', { event: ev, items: items });
    if (items.length) ui.menu(ev.clientX, ev.clientY, items);
  };

  // an event from the graph's box that bubbles, so a script anywhere on the page can take the graph up
  Graph.prototype.emit = function (name, detail) {
    detail.graph = this;
    this.el.dispatchEvent(new CustomEvent('tkt-graph:' + name, { bubbles: true, detail: detail }));
  };

  // each type's color from css by its name, else by its slot, else the palette; kept on the box as its key variable
  Graph.prototype.recolor = function () {
    var api = this, box = api.el, colors = api.colors = {};
    (api.graph.types || []).forEach(function (t, i) {
      var slot = i % PALETTE.length;
      colors[t] = css(box, '--tkt-graph-type-' + keyOf(t), '') || css(box, '--tkt-graph-type-' + slot, '') || PALETTE[slot];
      box.style.setProperty('--tkt-graph-key-' + keyOf(t), colors[t]);
    });
  };

  Graph.prototype.colorOf = function (n) {
    return (this.colors || {})[n.type] || PALETTE[0];
  };

  // a type's name as it may stand in a css variable's name
  function keyOf(t) { return String(t).replace(/[^A-Za-z0-9_-]/g, '_'); }

  Graph.prototype.blip = function () {
    return css(this.el, '--tkt-graph-blip', '#81a1c1');
  };

  // a node's radius from its size, the anchor drawn larger
  Graph.prototype.radius = function (n) {
    return 4 + Math.min(7, (n.size || 0) / 480) + (n.id === this.anchorId ? 4 : 0);
  };

  Graph.prototype.lit = function (l) {
    var s = l.source.id || l.source, t = l.target.id || l.target, on = this.readerId || this.hoverId;
    return !!on && (s === on || t === on);
  };

  // a node as a soft glow round a solid core, labelled when it is read, hovered, the anchor, or next to the one read
  Graph.prototype.paint = function (n, ctx, scale) {
    if (n.x == null || n.y == null) return;
    var sel = n.id === this.readerId, hot = this.near.has(n.id), r = this.radius(n), color = this.colorOf(n);
    var select = css(this.el, '--tkt-graph-select', '#d8dee9'), bg = css(this.el, '--tkt-graph-bg', '#242933');
    var gr = r * (sel ? 3.4 : hot ? 2.8 : 2.2), glow = ctx.createRadialGradient(n.x, n.y, r * 0.5, n.x, n.y, gr);
    glow.addColorStop(0, hexA(color, sel ? 0.3 : hot ? 0.24 : 0.12));
    glow.addColorStop(1, hexA(color, 0));
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(n.x, n.y, gr, 0, 2 * Math.PI);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(n.x, n.y, r, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
    // a node a trace reached: hollow where the trace alone brought it, else ringed with a dash in the trace's color
    if (n.traced) {
      var trace = css(this.el, '--tkt-graph-trace', '#ebcb8b');
      ctx.beginPath();
      if (n.type === 'trace') {
        ctx.arc(n.x, n.y, r * 0.55, 0, 2 * Math.PI);
        ctx.fillStyle = bg;
        ctx.fill();
      } else {
        ctx.setLineDash([2 / scale, 2 / scale]);
        ctx.arc(n.x, n.y, r + 2.5 / scale + 1.5, 0, 2 * Math.PI);
        ctx.lineWidth = 1.4 / scale;
        ctx.strokeStyle = trace;
        ctx.stroke();
        ctx.setLineDash([]);
      }
    }
    if (sel || hot) {
      ctx.lineWidth = 1.6 / scale;
      ctx.strokeStyle = hexA(select, 0.6);
      ctx.stroke();
    }
    var anchor = n.id === this.anchorId, near = this.readerId && hot && (!this.large || this.prominent.has(n.id));
    if (sel || anchor || n.id === this.hoverId || near || this.labelAll) {
      var fs = Math.max(10 / scale, 3.2), y = n.y + r + 2.5 / scale;
      ctx.font = (sel || anchor ? 700 : 600) + ' ' + fs + 'px ' + LABEL_FONT;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.lineWidth = 3.5 / scale;
      ctx.strokeStyle = hexA(bg, 0.9);
      var text = n.label || n.title;
      ctx.strokeText(text, n.x, y);
      ctx.fillStyle = sel ? select : css(this.el, '--tkt-graph-label', '#7b88a1');
      ctx.fillText(text, n.x, y);
    }
    ctx.globalAlpha = 1;
  };

  // the tactics for the graph's size: its layout, a longer warmup, and the largest nodes the only near ones labelled
  Graph.prototype.tactics = function () {
    var g = this.graph;
    if (!g) return;
    this.large = g.nodes.length > this.largeAt.nodes || g.edges.length > this.largeAt.edges;
    this.el.classList.toggle('is-large', this.large);
    this.prominent = new Set(this.large ? g.nodes.slice().sort(function (a, b) { return (b.size || 0) - (a.size || 0); }).slice(0, this.labelTop).map(function (n) { return n.id; }) : []);
    var chosen = this.layouts[this.large ? 'large' : 'small'], rings = chosen === 'rings';
    this.G.warmupTicks(this.large ? 200 : 80).dagMode(rings ? null : chosen).d3Force('ring', rings ? ringForce(this) : null);
  };

  // the tactics again for settings changed in place, the layout let run from where it is
  Graph.prototype.retune = function () {
    this.tactics();
    this.G.d3ReheatSimulation();
  };

  // rings: each node pulled to the ring an addon's ringOf gives, and to the half its halfOf gives, left -1 or right 1
  function ringForce(api) {
    var nodes = [];
    function force(alpha) {
      nodes.forEach(function (n) {
        var k = api.ringOf ? api.ringOf(n) : null, h = api.halfOf ? api.halfOf(n) : 0;
        if (k == null || n.fx != null) return;
        var d = Math.hypot(n.x, n.y) || 1, s = (k * api.ringGap - d) / d * alpha * 0.5;
        n.vx += n.x * s + h * api.ringGap * alpha * 0.08;
        n.vy += n.y * s;
      });
    }
    force.initialize = function (ns) { nodes = ns; };
    return force;
  }

  // flat: each node pulled toward the middle line, so a graph spreads along the width of a thin strip
  function flatForce(pull, aspect) {
    var nodes = [];
    function force(alpha) {
      var xs = nodes.map(function (n) { return n.x || 0; }), band = aspect ? (Math.max.apply(null, xs) - Math.min.apply(null, xs)) * aspect() * 0.2 : 0;
      nodes.forEach(function (n) {
        var over = Math.abs(n.y) > band ? n.y - Math.sign(n.y) * band : 0;
        if (n.fy == null) n.vy -= over * alpha * (pull || 0.6);
      });
    }
    force.initialize = function (ns) { nodes = ns; };
    return force;
  }

  Graph.prototype.neighbors = function (id) {
    var n = this.nodeById.get(id), out = new Set();
    if (!n) return out;
    out.add(id);
    (n.links || []).concat(n.backlinks || []).forEach(function (x) { out.add(x); });
    return out;
  };

  Graph.prototype.hover = function (n) {
    this.canvas.classList.toggle('tkt-graph-over', !!n);
    if (this.readerId) return;
    this.hoverId = n ? n.id : null;
    this.near = this.neighbors(this.hoverId);
  };

  // the page whose id is given read beside the graph, its neighbors lit; the camera stays where it is
  Graph.prototype.select = function (id) {
    var n = this.nodeById.get(id);
    if (!n) return;
    this.readerId = id;
    this.near = this.neighbors(id);
    this.pages.querySelectorAll('.tkt-graph-page').forEach(function (a) { a.classList.toggle('is-on', a.dataset.id === id); });
    this.read(n);
    this.emit('select', { node: n });
  };

  // selected and framed with its neighbors, the view then held on it, framed again as the canvas changes size
  Graph.prototype.focus = function (id) {
    this.select(id);
    if (!this.nodeById.get(id)) return;
    this.focused = id;
    this.hold(true);
    this.frameOn(id);
  };

  // the view framed on one node and its neighbors
  Graph.prototype.frameOn = function (id) {
    var api = this, n = this.nodeById.get(id), c = this.canvas;
    if (!n || n.x == null || !c.clientWidth || !c.clientHeight) return;
    var near = this.neighbors(id), pad = Math.max(24, Math.round(Math.min(c.clientWidth, c.clientHeight) * 0.15));
    if (near.size > 1) this.G.zoomToFit(600, pad, function (m) { return near.has(m.id); });
    else { this.G.centerAt(n.x, n.y, 600); this.G.zoom(3, 600); }
    setTimeout(function () { if (api.G.zoom() > 4) api.G.zoom(4, 300); }, 620);
  };

  // one node's link in a list, its content the addon's chip for where it sits, line or drawer, else its title
  Graph.prototype.item = function (n, cls, where) {
    var a = el('a', cls), made = this.chip && this.chip(n, where);
    a.href = '#';
    a.dataset.id = n.id;
    a.title = 'Select ' + n.title + ' in the graph and read it' + (n.description ? '\n' + n.description : '');
    if (!made) { a.textContent = n.title; return a; }
    // the chip's own link made plain, so a click on the chip selects and reads it here; its page then an icon at the end, unless the chip brings an icon for it
    var link = made.querySelector('a[href]:not([href="#"]):not(.tkt-ui-iconbtn)'), ui = window.tktUi, own = made.querySelector('a.tkt-ui-iconbtn[href]');
    if (link) {
      var span = el('span', link.className);
      span.append.apply(span, [].slice.call(link.childNodes));
      link.replaceWith(span);
    }
    if (link && !own) {
      var out = ui && ui.iconButton ? ui.iconButton('external-link', 'Open ' + n.title + ' on its own page', link.getAttribute('href')) : el('a', '', '↗');
      if (!out.getAttribute('href')) out.href = link.getAttribute('href');
      out.classList.add('tkt-graph-out');
    }
    a.append(made);
    if (out) a.append(out);
    return a;
  };

  // a labelled list of nodes, one line in rows with an ellipsis that opens the rest; open names it open, color its swatch
  Graph.prototype.line = function (key, label, nodes, cls, color, open) {
    var api = this, group = el('div', 'tkt-graph-group' + (open ? ' is-open' : ''));
    group.dataset.type = key;
    var head = el('div', 'tkt-graph-group-head', (color ? '<span class="tkt-graph-swatch"></span>' : '') + esc(label));
    if (color) head.firstChild.style.background = color;
    var names = el('div', 'tkt-graph-group-items');
    nodes.forEach(function (n) { names.append(api.item(n, cls, 'line')); });
    var more = el('button', 'tkt-graph-more', '…');
    more.type = 'button';
    more.title = open ? 'Show one line' : 'Show all ' + nodes.length;
    more.addEventListener('click', function () {
      var on = group.classList.toggle('is-open');
      more.title = on ? 'Show one line' : 'Show all ' + nodes.length;
      api.fit();
    });
    group.append(head, names, more);
    return group;
  };

  // the reader's lists of the read node's links each way, labelled by linkLabels where an addon gives them
  Graph.prototype.links = function (n, open) {
    var api = this, labels = api.linkLabels || {}, out = [], lists = {};
    if (api.graph.edges.some(function (e) { return e.relation; })) {
      // by relation and direction, keyed relation:out and relation:in, in the order the labels give and then as found
      api.graph.edges.forEach(function (e) {
        var key = e.source === n.id ? (e.relation || 'link') + ':out' : e.target === n.id ? (e.relation || 'link') + ':in' : '';
        var other = e.source === n.id ? e.target : e.source;
        if (key && (lists[key] = lists[key] || []).indexOf(other) < 0) lists[key].push(other);
      });
    } else {
      lists = { links: n.links || [], backlinks: n.backlinks || [] };
    }
    var fallback = { links: 'Links to', backlinks: 'Linked from' };
    var keys = Object.keys(labels).filter(function (k) { return lists[k]; });
    keys = keys.concat(Object.keys(lists).filter(function (k) { return keys.indexOf(k) < 0; }));
    keys.forEach(function (k) {
      var nodes = lists[k].map(function (id) { return api.nodeById.get(id); }).filter(Boolean);
      var label = labels[k] || fallback[k] || k.replace(/:out$/, '').replace(/^(.*):in$/, '$1 from');
      if (nodes.length) out.push(api.line(k, label, nodes, 'tkt-graph-chip', '', open[k]));
    });
    return out;
  };

  Graph.prototype.read = function (n) {
    var api = this, r = api.reader, open = {};
    r.querySelectorAll('.tkt-graph-group.is-open').forEach(function (x) { open[x.dataset.type] = true; });
    var tags = [n.type].concat(n.tags || []).map(function (t) { return '<span class="tkt-graph-tag">' + esc(t) + '</span>'; }).join('');
    r.innerHTML =
      '<header class="tkt-graph-head"><div class="tkt-graph-headline"><h2 class="tkt-graph-title">' + esc(n.title) + '</h2>' +
      '<div class="tkt-graph-tags">' + tags + '</div></div>' +
      (n.description ? '<p class="tkt-graph-desc">' + esc(n.description) + '</p>' : '') + '</header>' +
      '<div class="tkt-graph-body markdown"></div><section class="tkt-graph-links"></section>';
    r.querySelector('.tkt-graph-links').append.apply(r.querySelector('.tkt-graph-links'), api.links(n, open));
    api.clipped();
    var body = r.querySelector('.tkt-graph-body'), md = window.tktUi && window.tktUi.markdown;
    if (n.body && md) {
      md(n.body).then(function (html) {
        if (api.readerId !== n.id) return;
        body.innerHTML = html;
        if (window.tktMermaid) window.tktMermaid(body);
        if (window.Prism && window.Prism.highlightAllUnder) window.Prism.highlightAllUnder(body);
      }).catch(function () { body.textContent = n.body; });
    } else body.textContent = n.body || '';
    api.emit('read', { node: n });
  };

  // the types in the order an addon gives in typeOrder, the rest after them as they come
  Graph.prototype.ordered = function () {
    var types = this.graph.types, first = this.typeOrder || [];
    return first.concat(types.filter(function (t) { return first.indexOf(t) < 0; }));
  };

  // the pages by type, labelled by typeLabels; in rows one line each, its ellipsis opening the whole list
  Graph.prototype.sidebar = function () {
    var api = this, g = api.graph, lists = {};
    api.pages.innerHTML = '';
    var bar = el('div', 'tkt-graph-bar'), drawer = el('div', 'tkt-graph-drawer');
    var named = api.typeOrder || [], icons = api.typeIcons || {}, hints = api.typeHints || {};
    api.ordered().forEach(function (t) {
      var items = g.nodes.filter(function (n) { return n.type === t; }).sort(function (a, b) { return a.title.localeCompare(b.title); });
      if (!items.length && named.indexOf(t) < 0) return;
      var label = (api.typeLabels || {})[t] || t, group = api.line(t, label, items, 'tkt-graph-page', 'var(--tkt-graph-key-' + keyOf(t) + ')');
      var head = group.querySelector('.tkt-graph-group-head'), swatch = head.querySelector('.tkt-graph-swatch');
      if (icons[t]) {
        swatch.classList.add('is-icon');
        swatch.style.setProperty('--icon', 'url("' + icons[t] + '")');
      }
      if (hints[t]) head.title = hints[t];
      lists[t] = { label: label, items: items };
      var more = group.querySelector('.tkt-graph-more'), fresh = more.cloneNode(true);
      fresh.addEventListener('click', function () { api.drawer(api.drawerType === t ? null : t); });
      more.replaceWith(fresh);
      bar.append(group);
    });
    api.lists = lists;
    api.pages.append(bar, drawer);
    api.drawer(lists[api.drawerType] ? api.drawerType : null);
    api.clipped();
    api.emit('sidebar', {});
  };

  // the drawer under the bar: one type's whole list, or shut; its type's ellipsis marked while it is open
  Graph.prototype.drawer = function (t) {
    var api = this, box = api.pages.querySelector('.tkt-graph-drawer'), list = t && api.lists[t];
    api.drawerType = list ? t : null;
    api.el.querySelectorAll('.tkt-graph-group[data-type]:not(.tkt-graph-links *)').forEach(function (g) {
      if (!api.lists[g.dataset.type]) return;
      var on = g.dataset.type === api.drawerType, more = g.querySelector('.tkt-graph-more');
      g.classList.toggle('is-drawn', on);
      more.title = on ? 'Hide the list' : 'Show all ' + api.lists[g.dataset.type].items.length;
    });
    box.innerHTML = '';
    box.hidden = !list;
    if (list) {
      box.append(el('div', 'tkt-graph-drawer-head', esc(list.label) + ' <span>' + list.items.length + '</span>'));
      var names = el('div', 'tkt-graph-drawer-items');
      list.items.forEach(function (n) { names.append(api.item(n, 'tkt-graph-page', 'drawer')); });
      box.append(names);
    }
    api.fit();
  };

  // the ellipsis offered on a group only where its names run past its line
  Graph.prototype.clipped = function () {
    this.el.querySelectorAll('.tkt-graph-group').forEach(function (group) {
      var names = group.querySelector('.tkt-graph-group-items');
      var keep = group.classList.contains('is-open') || group.classList.contains('is-drawn');
      group.classList.toggle('is-clipped', keep || names.scrollWidth > names.clientWidth + 1);
    });
  };

  // more nodes and edges drawn alongside those there: a node already there takes the new fields, or with fill only those it lacks
  Graph.prototype.merge = function (data, o) {
    var api = this, g = api.graph || (api.graph = { nodes: [], edges: [], types: [] }), seed = o && o.seed, fill = o && o.fill, fresh = [];
    var own = /^(x|y|vx|vy|fx|fy|index|links|backlinks|__.*)$/;
    (data.nodes || []).forEach(function (n) {
      var had = api.nodeById.get(n.id);
      if (had) return Object.keys(n).forEach(function (k) { if (!own.test(k) && (!fill || had[k] == null)) had[k] = n[k]; });
      var s = seed && seed.get(n.id);
      if (s) { n.x = s.x; n.y = s.y; n.vx = s.vx; n.vy = s.vy; }
      g.nodes.push(n);
      api.nodeById.set(n.id, n);
      if (n.x == null) fresh.push(n);
    });
    function key(e) { return e.source + '\n' + e.target + '\n' + (e.relation || ''); }
    var seen = new Set(g.edges.map(key));
    (data.edges || []).forEach(function (e) {
      if (seen.has(key(e)) || !api.nodeById.has(e.source) || !api.nodeById.has(e.target)) return;
      seen.add(key(e));
      g.edges.push(e);
    });
    g.nodes.forEach(function (n) { n.links = []; n.backlinks = []; });
    g.edges.forEach(function (e) {
      api.nodeById.get(e.source).links.push(e.target);
      api.nodeById.get(e.target).backlinks.push(e.source);
    });
    // a new node starts beside a neighbor already placed, so the layout grows from where it joins
    fresh.forEach(function (n) {
      var by = n.links.concat(n.backlinks).map(function (id) { return api.nodeById.get(id); }).filter(function (m) { return m.x != null; })[0];
      if (by) { n.x = by.x + 24; n.y = by.y + 24; }
    });
    g.types = (g.types || []).concat(Array.from(new Set(g.nodes.map(function (n) { return n.type; }))).filter(function (t) { return (g.types || []).indexOf(t) < 0; }).sort());
    api.recolor();
    api.tactics();
    var pairs = new Map(), styles = api.linkStyles || {};
    g.edges.forEach(function (e) {
      var k = e.source + '\n' + e.target, had = pairs.get(k);
      if (!had || (styles[e.relation] && !styles[had.relation])) pairs.set(k, { source: e.source, target: e.target, relation: e.relation || '' });
    });
    api.G.graphData({ nodes: g.nodes, links: Array.from(pairs.values()) });
    if (o && o.quiet) return api;
    api.sidebar();
    api.emit('merged', { data: data });
    return api;
  };

  // the json at url drawn in place, nodes still present kept where they were, and what keep holds merged back over it
  Graph.prototype.load = function (url) {
    var api = this;
    if (url) { api.src = url; api.data = null; }
    api.el.classList.add('tkt-graph-loading');
    var ui = window.tktUi, think = !api.data && ui && ui.thinking;
    if (think) ui.thinking(true, api);
    // a graph given whole is drawn as it is, a copy each time so a reload starts it fresh
    var got = api.data ? Promise.resolve(JSON.parse(JSON.stringify(api.data))) : fetch(api.src, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) throw new Error(r.status + ' ' + r.statusText);
      return r.json();
    });
    return got.then(function (g) {
      var was = api.nodeById;
      api.graph = Object.assign({}, g, { nodes: [], edges: [], types: (g.types || []).slice() });
      api.nodeById = new Map();
      api.merge(g, { seed: was, quiet: true });
      if (api.keep) api.merge(api.keep, { fill: true, quiet: true });
      api.sidebar();
      api.hold(false);
      setTimeout(function () { api.autofit(); }, 600);
      if (!api.nodeById.has(api.readerId)) {
        api.readerId = null;
        api.near = new Set();
        api.reader.innerHTML = '<p class="tkt-graph-hint">Select a page to read it, or explore the graph.</p>';
        if (api.pagesFresh) api.pagesFresh();
      } else api.select(api.readerId);
      api.emit('loaded', {});
      return api;
    }).catch(function (e) {
      api.reader.innerHTML = '<p class="tkt-graph-error">Could not load the graph: ' + esc(e.message) + '</p>';
      throw e;
    }).finally(function () {
      if (think) ui.thinking(false, api);
      setTimeout(function () {
        api.el.classList.remove('tkt-graph-loading');
        api.el.classList.add('tkt-graph-ready');
      }, 150);
    });
  };

  function start(box) {
    var api = new Graph(box);
    box.tktGraph = api;
    api.picks = function (ev) {
      var a = ev.target.closest('[data-id]');
      if (!a || !ev.currentTarget.contains(a) || a.closest('.tkt-graph-canvas')) return;
      // a link of its own inside an item, such as a chip's file, goes where it points
      var own = ev.target.closest('a[href]');
      if (own && own !== a && a.contains(own)) return;
      ev.preventDefault();
      api.focus(a.dataset.id);
    };
    box.addEventListener('click', api.picks);
    api.load().catch(function () {});
    return api;
  }

  // force-graph from this script's own folder, fetched only once a page holds a graph
  var HERE = (document.currentScript && document.currentScript.src || '').replace(/[^/]*$/, ''), engine = null;
  function forceGraph() {
    if (window.ForceGraph) return Promise.resolve();
    return engine || (engine = new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = HERE + 'vendor/force-graph.min.js';
      s.onload = ok;
      s.onerror = function () { fail(new Error('could not load ' + s.src)); };
      document.head.append(s);
    }));
  }

  // a graph built into target from opts: src or data, layout, tuning, pinned for nodes its caller places so it offers no layout, label, pagesDrawer and readerDrawer for the pages and reader as drawers in rows, keyWrap for the pages' key to wrap onto more lines and its pane to grow to hold them, minimap for its lamp or on to start floated, mini for that minimap's at and geometry, and frame, a card by default, or spa or parent; a promise of it
  function graph(target, opts) {
    opts = opts || {};
    var ui = window.tktUi, bare = ['spa', 'parent', 'bar'], framed = bare.indexOf(opts.frame) < 0;
    // a card needs the ui, whose script may come later in the page
    if (framed && !(ui && ui.card) && document.readyState !== 'complete') {
      return new Promise(function (done) { addEventListener('load', done, { once: true }); }).then(function () { return graph(target, opts); });
    }
    var at = typeof target === 'string' ? document.querySelector(target) : target, box = el('div', 'tkt-graph');
    box.dataset.src = opts.src || '';
    if (opts.data) box.tktData = opts.data;
    if (opts.layout) box.dataset.layout = opts.layout;
    if (opts.tuning) box.dataset.tuning = '1';
    if (opts.pinned) box.dataset.pinned = '1';
    var frame = framed ? (ui && ui.card ? 'card' : 'spa') : opts.frame;
    box.dataset.frame = frame;
    if (frame === 'bar') box.style.height = (opts.height || 120) + 'px';
    box.innerHTML = '<nav class="tkt-graph-pages"></nav><div class="tkt-graph-canvas"></div><aside class="tkt-graph-reader"></aside>';
    if (frame === 'card') {
      var tools = el('span', 'tkt-graph-head'), controls = ui.cardControls ? ui.cardControls() : [];
      var own = opts.cardKind, card = ui.card({ label: esc(opts.label || 'Graph'), kind: 'tkt-graph-card tkt-graph-frame' + (own ? ' ' + own[0] : ''), tools: [tools].concat(controls) });
      card.body.append(box);
      at.append(card);
      // its handle's icon and menu, permalink first, as the page's own cards got theirs at load; o.cardKind, a class, icon and title, over the graph's own
      if (ui.cardKinds) ui.cardKinds['tkt-graph-card'] = ui.cardKinds['tkt-graph-card'] || ['poly-stella-octangula', 'Graph'];
      if (ui.cardKinds && own) ui.cardKinds[own[0]] = ui.cardKinds[own[0]] || [own[1], own[2]];
      if (ui.cardIcons) ui.cardIcons(at);
      if (ui.permalinks) ui.permalinks();
    } else at.append(box);
    return forceGraph().then(function () { return box.tktGraph || start(box); }).then(function (g) {
      if (opts.panes) g.panes(opts.panes);
      if (opts.pagesDrawer) g.pagesDrawer(opts.pagesDrawer === true ? {} : opts.pagesDrawer);
      if (opts.readerDrawer) g.readerDrawer(opts.readerDrawer === true ? {} : opts.readerDrawer);
      g.el.classList.toggle('is-key-wrap', !!opts.keyWrap);
      g.minHeight = opts.minHeight || 640;
      g.miniPlace = opts.mini;
      if (opts.minimap) g.minimappable();
      if (opts.minimap === 'on') g.minimap(true);
      g.fit();
      return g;
    });
  }

  function framed(frame) {
    return function (target, opts) { return graph(target, Object.assign({}, opts, { frame: frame })); };
  }
  graph.card = framed('card');
  graph.spa = framed('spa');
  graph.into = framed('parent');
  // a wide thin strip: the graph alone, flattened along its width and fitted to it, its height opts.height or 120px
  graph.bar = function (target, opts) {
    return framed('bar')(target, opts).then(function (g) {
      g.labelAll = true;
      g.G.d3Force('charge').strength(-900);
      g.G.d3Force('link').distance(90);
      g.framing = { pad: function () { return 28; }, whole: true };
      g.G.d3Force('flat', flatForce(1.5, function () { return g.canvas.clientHeight / (g.canvas.clientWidth || 1); })).d3ReheatSimulation();
      return g;
    });
  };
  // a card of its own centered in a modal, gone when the modal closes; opts.pop gives its head a lamp that pops the modal out as a minimap, where it starts if opts.pop is out, placed by opts.at and opts.geometry; a promise of it
  graph.modal = function (opts) {
    var host = el('div', 'tkt-graph-modal-host'), ui = window.tktUi;
    opts = opts || {};
    host.hidden = true;
    document.body.append(host);
    return graph.card(host, opts).then(function (g) {
      g.dock('modal');
      if (g.modal) g.modal.addEventListener('close', function () {
        if (g.float && g.float.shown) g.minimap(false);
        g.frame.remove();
        host.remove();
      }, { once: true });
      // popped out, the card's head is the window's own bar and the card no frame of its own; back, its head returns
      function bare(out) {
        var bar = g.modal.querySelector('.tkt-toolbox-bar'), head = g.modal.querySelector('.tkt-card-label');
        if (!bar || !head) return;
        if (out) bar.append(head);
        else g.frame.prepend(head);
        bar.classList.toggle('tkt-graph-headbar', out);
        g.frame.classList.toggle('is-bare', out);
      }
      if (g.modal && g.shut && opts.pop) {
        var lamp = ui.popLamp('Minimap: float this over the page, or return it', function () { g.popper.pop(); });
        g.popper = ui.modal.pops(g.modal, { at: opts.at, geometry: opts.geometry, flip: function (out) { lamp.light(out); bare(out); g.fit(); } });
        g.shut.before(lamp);
        if (opts.pop === 'out') g.popper.pop(true);
      }
      // a minimap floated while the graph was still being built floats again, now that the window it is to float in holds it
      if (g.float && g.float.shown && (opts.mini || {}).within) { g.float.toggle(false); g.float.toggle(true); }
      return g;
    });
  };

  // a graph that is only a minimap, with no box on the page: its reader put into opts.reader if given, its corner button its end
  graph.minimap = function (opts) {
    opts = opts || {};
    var host = el('div', 'tkt-graph-minimap-host');
    host.hidden = true;
    document.body.append(host);
    return graph.into(host, Object.assign({}, opts, { minimap: false })).then(function (g) {
      var to = typeof opts.reader === 'string' ? document.querySelector(opts.reader) : opts.reader;
      if (to) {
        to.append(g.reader);
        g.reader.addEventListener('click', g.picks);
      }
      g.miniShut = function () { g.float.el.remove(); g.reader.remove(); host.remove(); };
      g.minimap(true);
      return g;
    });
  };

  window.tktGraph = { start: start, Graph: Graph, PALETTE: PALETTE, graph: graph };
  var tkt = window.tkt = window.tkt || {}, ui = window.tktUi = window.tktUi || {};
  ui.graph = graph;
  (tkt.ui = tkt.ui || ui).graph = graph;
  function boot() {
    var boxes = [].filter.call(document.querySelectorAll('.tkt-graph[data-src]'), function (b) { return !b.tktGraph; });
    if (!boxes.length) return;
    forceGraph().then(function () { boxes.forEach(function (b) { if (!b.tktGraph) start(b); }); }).catch(function (e) {
      boxes.forEach(function (b) { b.textContent = e.message; });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
