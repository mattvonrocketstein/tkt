// a graph's tuning knobs, for a graph that asks for them: layout, size thresholds, forces and drawing, applied live
(function () {
  'use strict';

  var LAYOUTS = ['auto', 'force', 'lr', 'td', 'radialout', 'rings'];
  var KNOBS = [
    { label: 'Layout', choices: LAYOUTS, tip: 'Auto: the layouts the page chose for small and large graphs; or one layout for any size',
      get: function (g) { return g.forced || 'auto'; },
      set: function (g, v) {
        g.forced = v === 'auto' ? '' : v;
        var one = v === 'force' ? null : v;
        g.layouts = v === 'auto' ? g.chosen : { small: one, large: one };
      } },
    { label: 'Large nodes', min: 20, max: 1000, step: 10, tip: 'Node count past which the graph is drawn as large',
      get: function (g) { return g.largeAt.nodes; }, set: function (g, v) { g.largeAt.nodes = v; } },
    { label: 'Large edges', min: 50, max: 3000, step: 50, tip: 'Edge count past which the graph is drawn as large',
      get: function (g) { return g.largeAt.edges; }, set: function (g, v) { g.largeAt.edges = v; } },
    { label: 'Charge', min: -600, max: -10, step: 10, tip: 'How hard nodes push each other apart',
      get: function (g) { return g.G.d3Force('charge').strength()(); }, set: function (g, v) { g.G.d3Force('charge').strength(v); } },
    { label: 'Link length', min: 5, max: 200, step: 5, tip: 'The length each edge pulls toward',
      get: function (g) { return g.G.d3Force('link').distance()(); }, set: function (g, v) { g.G.d3Force('link').distance(v); } },
    { label: 'Ring gap', min: 40, max: 400, step: 10, tip: 'Distance between hops, for rings',
      get: function (g) { return g.ringGap; }, set: function (g, v) { g.ringGap = v; } },
    { label: 'Level gap', min: 20, max: 300, step: 10, tip: 'Distance between hops, for lr, td and radialout',
      get: function (g) { return g.G.dagLevelDistance() || 90; }, set: function (g, v) { g.G.dagLevelDistance(v); } },
    { label: 'Friction', min: 0.1, max: 0.9, step: 0.05, tip: 'How quickly motion dies away',
      get: function (g) { return g.G.d3VelocityDecay(); }, set: function (g, v) { g.G.d3VelocityDecay(v); } },
    { label: 'Curvature', min: 0, max: 0.6, step: 0.02, tip: 'How much edges bow',
      get: function (g) { return g.G.linkCurvature(); }, set: function (g, v) { g.G.linkCurvature(v); } },
    { label: 'Labels', min: 0, max: 200, step: 5, tip: 'In a large graph, how many of the largest neighbors of the read node are labelled',
      get: function (g) { return g.labelTop; }, set: function (g, v) { g.labelTop = v; } },
    { label: 'Blips', choices: ['auto', 'on', 'off'], tip: 'Blips on edges: auto drops them on unlit edges of a large graph',
      get: function (g) { return g.particles; }, set: function (g, v) { g.particles = v; } },
  ];

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }

  function readout(g, r) {
    r.textContent = g.graph.nodes.length + ' nodes, ' + g.graph.edges.length + ' edges, ' + (g.large ? 'large' : 'small') + ', ' +
      (g.G.dagMode() || (g.G.d3Force('ring') ? 'rings' : 'force'));
  }

  // the knobs' toggle, a Configure lamp in a card's header or an addon's tuningSlot, the knobs under the slot or above the box; it joins the graph's menu while shown
  function tuning(g) {
    if (g.tuned) return;
    g.tuned = true;
    g.chosen = g.layouts;
    var ui = window.tktUi, toggle = ui.iconButton('adjustments-horizontal', 'Configure: layout and drawing settings for this page, kept until it is reloaded');
    var knobs = document.createElement('div'), slot = g.tuningSlot, head = g.headSlot;
    toggle.classList.add('tkt-mode-lamp', 'tkt-graph-tune-toggle');
    toggle.setAttribute('aria-pressed', 'false');
    knobs.className = 'tkt-graph-knobs';
    knobs.innerHTML = '<div class="tkt-graph-readout"></div>';
    knobs.hidden = true;
    toggle.addEventListener('click', function () {
      knobs.hidden = !knobs.hidden;
      toggle.classList.toggle('tkt-on', !knobs.hidden);
      toggle.setAttribute('aria-pressed', String(!knobs.hidden));
    });
    g.el.addEventListener('tkt-graph:menu', function (e) {
      if (toggle.isConnected && toggle.checkVisibility()) e.detail.items.push(ui.menu.item(toggle));
    });
    if (head) {
      head.insertBefore(toggle, head.querySelector(':scope > :is(.tkt-graph-layouts, .tkt-graph-dock)'));
      if (slot) slot.after(knobs);
      else g.el.before(knobs);
    } else if (slot) {
      slot.append(toggle);
      slot.after(knobs);
    } else {
      var strip = document.createElement('div');
      strip.className = 'tkt-graph-tune';
      strip.append(toggle, knobs);
      g.el.before(strip);
    }
    var r = knobs.querySelector('.tkt-graph-readout');
    KNOBS.forEach(function (k) {
      var row = document.createElement('label'), now = k.get(g), input, out = document.createElement('output');
      row.title = k.tip;
      row.innerHTML = '<span>' + esc(k.label) + '</span>';
      if (k.choices) {
        input = document.createElement('select');
        input.innerHTML = k.choices.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('');
      } else {
        input = document.createElement('input');
        input.type = 'range';
        input.min = k.min;
        input.max = k.max;
        input.step = k.step;
        out.textContent = now;
      }
      input.value = now;
      input.addEventListener('input', function () {
        var v = k.choices ? input.value : +input.value;
        if (!k.choices) out.textContent = v;
        k.set(g, v);
        g.retune();
        readout(g, r);
      });
      row.append(input, out);
      knobs.append(row);
    });
    readout(g, r);
    g.el.addEventListener('tkt-graph:loaded', function () { readout(g, r); });
  }

  // tuning for a box that asks for it, once its first load has let the page's own scripts set it up
  document.addEventListener('tkt-graph:loaded', function (e) {
    var g = e.detail.graph;
    if (g.el.dataset.tuning) setTimeout(function () { tuning(g); });
  });
})();
