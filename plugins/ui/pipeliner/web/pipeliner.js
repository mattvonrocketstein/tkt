// the pipeliner: a urn selector on the left whose picks become nodes in an editor on the right; the editor's state is the json graph itself
(function () {
var ui = window.tktUi = window.tktUi || {};
var HOME = location.pathname.replace(/\/ext\/tkt\/plugin\/.*$/, '');
var OWN = HOME + '/ext/tkt/plugin/ui/pipeliner';
var DRAGOLOGY = HOME + '/ext/tkt/plugin/kanban/vendor/dragology/dragology.js';
var NODE_W = 170, NODE_H = 34, PAD = 14, HEAD = 44, GAP_X = 70, GAP_Y = 22, PORT_R = 5, COLS = 3;

function rid() { return Math.random().toString(36).slice(2, 10); }
function copy(s) { return JSON.parse(JSON.stringify(s)); }
function label(urn) { var s = String(urn).replace(/^urn:tkt:/, ''); return s.length > 22 ? '…' + s.slice(-21) : s; }
function loose(end) { return typeof end !== 'string'; }
function nodeOf(s, id) { return s.nodes.filter(function (n) { return n.id === id; })[0]; }

// the first grid cell no node overlaps
function spot(nodes) {
  for (var k = 0; ; k++) {
    var x = PAD + (k % COLS) * (NODE_W + GAP_X), y = HEAD + Math.floor(k / COLS) * (NODE_H + GAP_Y);
    var taken = nodes.some(function (n) { return Math.abs(n.x - x) < NODE_W + 10 && Math.abs(n.y - y) < NODE_H + 10; });
    if (!taken) return { x: x, y: y };
  }
}

// a graph at rest: whole positions, and no edge with an unplugged or missing end
function settled(s) {
  var n = copy(s), ids = {};
  n.nodes.forEach(function (m) { m.x = Math.round(m.x); m.y = Math.round(m.y); ids[m.id] = true; });
  n.edges = n.edges.filter(function (e) { return ids[e.from] && ids[e.to]; });
  return n;
}

// the caller's graph as the editor holds it: every node with an id and a place, every edge with an id
function stateOf(graph) {
  var s = { nodes: [], edges: [] };
  (graph.nodes || []).forEach(function (m) {
    var at = typeof m.x === 'number' && typeof m.y === 'number' ? m : spot(s.nodes);
    s.nodes.push({ id: m.id || rid(), urn: m.urn, x: at.x, y: at.y });
  });
  (graph.edges || []).forEach(function (e) { s.edges.push({ id: e.id || rid(), from: e.from, to: e.to }); });
  return settled(s);
}

// a urn goes in the first free cell; a subgraph goes below everything, with fresh ids and its own arrangement
function added(s, what) {
  var n = copy(s);
  if (typeof what === 'string') { n.nodes.push(Object.assign({ id: rid(), urn: what }, spot(n.nodes))); return n; }
  var sub = stateOf(what), ids = {}, top = HEAD, up = Infinity;
  s.nodes.forEach(function (m) { top = Math.max(top, m.y + NODE_H + GAP_Y); });
  sub.nodes.forEach(function (m) { up = Math.min(up, m.y); });
  sub.nodes.forEach(function (m) {
    ids[m.id] = rid();
    n.nodes.push({ id: ids[m.id], urn: m.urn, x: m.x, y: m.y - up + top });
  });
  sub.edges.forEach(function (e) { n.edges.push({ id: rid(), from: ids[e.from], to: ids[e.to] }); });
  return n;
}

function removed(s, id) {
  var n = copy(s);
  n.nodes = n.nodes.filter(function (m) { return m.id !== id; });
  n.edges = n.edges.filter(function (e) { return e.from !== id && e.to !== id; });
  return n;
}

// a toolbox leaf for a urn, or for a subgraph under its label
function leaf(what) {
  if (typeof what === 'string') return { label: label(what), title: what, pick: what };
  var name = what.label || (what.nodes || []).map(function (m) { return label(m.urn); }).join(' → ');
  return { label: name, title: name, pick: what };
}

// the left side: the caller's own widget given the add function, a flat list of urns and subgraphs, or the urn tree opened at a parent urn
function toolbox(spec, into, add) {
  if (spec.toolbox) return spec.toolbox(into, add);
  if (spec.items) return ui.selector({ into: into, branches: Promise.resolve(spec.items.map(leaf)), pick: add });
  var sel = window.tkt.urn.selector(Object.assign({}, spec.select, { into: into, pick: function (v) { add(v.ref || v.path); } }));
  if (spec.tree) sel.reveal(spec.tree);
  return sel;
}

// the editor's switch between the drawing and the graph as json, kept per viewer as the console's switches are
function jsonSwitch(main, pre) {
  var b = document.createElement('button'), key = 'tkt-pipeliner-json';
  b.type = 'button';
  b.className = 'tkt-pipeliner-toggle';
  b.title = 'As JSON';
  b.style.setProperty('--tkt-icon', 'url("' + HOME + '/uv/plugin/ui/icons/json.svg")');
  function set(on) {
    main.classList.toggle('tkt-pipeliner-as-json', on);
    b.setAttribute('aria-pressed', String(on));
    try { localStorage.setItem(key, on ? '1' : '0'); } catch (e) { /* storage refused */ }
  }
  var was = null;
  try { was = localStorage.getItem(key); } catch (e) { /* storage refused */ }
  b.addEventListener('click', function () { set(!main.classList.contains('tkt-pipeliner-as-json')); });
  set(was === '1');
  main.append(b, pre);
}

// where an edge's end is drawn: at its node's port, or where it was let loose
function endAt(s, end, key) {
  if (loose(end)) return end;
  var n = nodeOf(s, end);
  return { x: n.x + (key === 'from' ? NODE_W : 0), y: n.y + NODE_H / 2 };
}
function curve(a, b) {
  var dx = Math.max(30, Math.abs(b.x - a.x) * 0.4);
  return 'M' + a.x + ',' + a.y + ' C' + (a.x + dx) + ',' + a.y + ' ' + (b.x - dx) + ',' + b.y + ' ' + b.x + ',' + b.y;
}
function extent(s) {
  var w = 0, h = 0;
  s.nodes.forEach(function (n) { w = Math.max(w, n.x + NODE_W + PAD); h = Math.max(h, n.y + NODE_H + PAD); });
  return { width: w, height: h };
}

// after dragology's nodes-and-noodles demo: nodes vary freely, and an edge's end is plugged into a node or loose under the pointer
function makeDraggable(D, html) {
  var translate = D.translate, param = D.param;
  return function (p) {
    var state = p.state, d = p.d, dragged = p.draggedId || '';

    // an end over a node plugs into it; let go anywhere else, the edge is gone
    function endSpec(i, key) {
      var edge = state.edges[i], other = edge[key === 'to' ? 'from' : 'to'], at = endAt(state, edge[key], key);
      function plugged(end) { var n = copy(state); n.edges[i][key] = end; return n; }
      var targets = state.nodes.filter(function (n) {
        return n.id !== other && !state.edges.some(function (e, j) {
          return j !== i && e[key] === n.id && e[key === 'to' ? 'from' : 'to'] === other;
        });
      }).map(function (n) { return d.dropTarget('drop-' + n.id, plugged(n.id)); });
      var free = d.vary(plugged({ x: at.x, y: at.y }), [param('edges', i, key, 'x'), param('edges', i, key, 'y')]);
      return (targets.length ? d.closest(targets).whenFar(free) : free).onDrop(settled);
    }

    // a port pulled away starts an edge, and the drag carries on with the edge's loose end
    function pulled(id, key) {
      var next = copy(state), eid = rid(), far = key === 'from' ? 'to' : 'from', edge = { id: eid };
      edge[key] = id;
      edge[far] = endAt(state, id, key);
      next.edges.push(edge);
      return d.switchToStateAndFollow(next, 'end-' + eid + '-' + far).withInitContext({ anchorPos: D.Vec2(0) });
    }

    // a node moves freely inside the editor; let go over the bin, it leaves with its edges
    function nodeSpec(i) {
      var move = d.vary(state, [param('nodes', i, 'x'), param('nodes', i, 'y')], {
        constraint: function (s) { return D.and(D.moreThan(s.nodes[i].x, 0), D.moreThan(s.nodes[i].y, HEAD)); }
      });
      return d.dropTarget('bin', removed(state, state.nodes[i].id)).whenFar(move).onDrop(settled);
    }

    function handle(e, i, key) {
      var at = endAt(state, e[key], key), free = loose(e[key]), sunk = !free && key === 'from';
      return html`<circle id=${'end-' + e.id + '-' + key} class="tkt-pipeliner-end" transform=${translate(at.x, at.y)} r=${PORT_R + 1}
        fillOpacity=${free ? 0.3 : sunk ? 0 : 1} strokeWidth=${free ? 2 : 0} style=${sunk ? { pointerEvents: 'none' } : undefined}
        dragologyOnDrag=${function () { return endSpec(i, key); }} />`;
    }

    var edges = state.edges.map(function (e, i) {
      return html`<g id=${'edge-' + e.id} dragologyZIndex=${1}>
        <path class="tkt-pipeliner-wire" d=${curve(endAt(state, e.from, 'from'), endAt(state, e.to, 'to'))} />
        ${handle(e, i, 'from')}
        ${handle(e, i, 'to')}
      </g>`;
    });

    var nodes = state.nodes.map(function (n, i) {
      var fed = state.edges.some(function (e) { return e.to === n.id; });
      return html`<g id=${'node-' + n.id} class="tkt-pipeliner-node" transform=${translate(n.x, n.y)}
          dragologyZIndex=${dragged === 'node-' + n.id ? '/1' : false}
          dragologyOnDrag=${function () { return nodeSpec(i); }}>
        <title>${n.urn}</title>
        <rect id=${'drop-' + n.id} class="tkt-pipeliner-target" dragologyZIndex=${-1}
          x="-16" y="-10" width=${NODE_W + 32} height=${NODE_H + 20} />
        <rect width=${NODE_W} height=${NODE_H} rx="5" />
        <text x="12" y=${NODE_H / 2 + 4}>${label(n.urn)}</text>
        <circle id=${'in-' + n.id} class="tkt-pipeliner-port" transform=${translate(0, NODE_H / 2)} r=${PORT_R}
          dragologyOnDrag=${fed ? false : function () { return pulled(n.id, 'to'); }} />
        <circle id=${'out-' + n.id} class="tkt-pipeliner-port" transform=${translate(NODE_W, NODE_H / 2)} r=${PORT_R}
          dragologyOnDrag=${function () { return pulled(n.id, 'from'); }} />
      </g>`;
    });

    return html`<g>
      <g id="bin" class="tkt-pipeliner-bin" transform=${translate(PAD, 8)} dragologyZIndex=${-1}>
        <rect width="92" height="24" rx="5" fillOpacity=${dragged.indexOf('node-') === 0 ? 0.2 : 0} />
        <text x="46" y="16">remove</text>
      </g>
      <g id="nodes">${nodes}</g>
      <g id="edges">${edges}</g>
    </g>`;
  };
}

function css() {
  if (document.querySelector('link[data-tkt-pipeliner]')) return;
  var l = document.createElement('link');
  l.rel = 'stylesheet';
  l.href = OWN + '/pipeliner.css';
  l.setAttribute('data-tkt-pipeliner', '');
  document.head.appendChild(l);
}

// the spec names the host element, the left side's source, a starting graph, a height and a change callback; the result adds urns or subgraphs and resolves once drawn
ui.pipeliner = function (spec) {
  var host = spec.into, side = document.createElement('div'), main = document.createElement('div');
  var canvas = document.createElement('div'), pre = document.createElement('pre');
  var live = { state: stateOf(spec.graph || {}), set: null, height: spec.height || 420 };
  host.classList.add('tkt-pipeliner');
  side.className = 'tkt-pipeliner-side';
  main.className = 'tkt-pipeliner-main';
  side.style.height = live.height + 'px';
  canvas.className = 'tkt-pipeliner-canvas';
  canvas.style.height = live.height + 'px';
  pre.className = 'tkt-pipeliner-json';
  pre.style.height = live.height + 'px';
  main.append(canvas);
  jsonSwitch(main, pre);
  host.replaceChildren(side, main);
  css();
  function changed(next) {
    live.state = next;
    pre.textContent = JSON.stringify(next, null, 2);
    if (spec.onChange) spec.onChange(copy(next));
  }
  function update(f) { if (live.set) live.set(f); else changed(f(live.state)); }
  var api = {
    graph: function () { return copy(live.state); },
    set: function (graph) { var s = stateOf(graph); update(function () { return s; }); },
    add: function (what) { update(function (s) { return added(s, typeof what === 'object' ? what : String(what)); }); }
  };
  api.selector = toolbox(spec, side, api.add);
  api.ready = ui.react().then(function (TR) { return ui.script(DRAGOLOGY).then(function () { return TR; }); }).then(function (TR) {
    var R = TR.React, D = window.Dragology, draggable = makeDraggable(D, TR.html);
    function Editor() {
      var s = R.useState(live.state), state = s[0], setState = s[1];
      var w = R.useState(canvas.clientWidth || 600), width = w[0], setWidth = w[1];
      R.useEffect(function () {
        live.set = function (f) { var next = f(live.state); changed(next); setState(next); };
        var ro = new ResizeObserver(function () { if (canvas.clientWidth) setWidth(canvas.clientWidth); });
        ro.observe(canvas);
        return function () { ro.disconnect(); live.set = null; };
      }, []);
      var fit = extent(state);
      return R.createElement(D.DraggableRenderer, {
        draggable: draggable, state: state, width: Math.max(width, fit.width), height: Math.max(live.height - 4, fit.height),
        onDropState: function (next) { changed(next); setState(next); }
      });
    }
    TR.createRoot(canvas).render(R.createElement(Editor));
    changed(live.state);
    return api;
  });
  return api;
};
})();
