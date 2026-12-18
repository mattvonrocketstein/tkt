// the graph page's demo: a posted graph, else its landing graph, a path and its parameters, built by tkt.ui.graph; a query on the address overrides them
(function () {
  'use strict';

  function demo() {
    var given = document.querySelector('.tkt-graph-demo > script.tkt-graph-data');
    if (given && !given.parentElement.dataset.started) {
      given.parentElement.dataset.started = '1';
      var q = new URLSearchParams(location.search);
      window.tkt.ui.graph(given.parentElement, { data: JSON.parse(given.textContent), layout: q.get('layout') || undefined, label: q.get('label') || undefined, tuning: true });
      return;
    }
    var at = document.querySelector('.tkt-graph-demo[data-landing]');
    if (!at || at.dataset.started) return;
    at.dataset.started = '1';
    var landing = at.dataset.landing, path = landing.split('?')[0];
    var query = new URLSearchParams(location.search.length > 1 ? location.search : landing.split('?')[1] || '');
    query.delete('layout');
    var strip = document.createElement('div');
    strip.className = 'tkt-graph-demo-bar';
    at.before(strip);
    window.tkt.ui.graph.bar(strip, { data: BAR });
    var wide = document.createElement('div');
    wide.className = 'tkt-graph-demo-bar';
    at.before(wide);
    window.tkt.ui.graph.bar(wide, { data: TREE, height: 160 });
    window.tkt.ui.graph(at, { src: '/' + path + (String(query) ? '?' + query : ''), tuning: true });
  }

  // the bigger bar's graph: a binary tree of 31 nodes, typed by level
  var TREE = { nodes: [], edges: [] };
  for (var i = 1; i < 32; i++) {
    TREE.nodes.push({ id: 'n' + i, title: 'n' + i, type: 'level' + Math.floor(Math.log2(i)) });
    if (i > 1) TREE.edges.push({ source: 'n' + Math.floor(i / 2), target: 'n' + i });
  }

  // the bar's demo graph: the complete bipartite graph k2,3, each of two nodes joined to each of three
  var LEFT = ['a1', 'a2'], RIGHT = ['b1', 'b2', 'b3'];
  var BAR = {
    nodes: LEFT.map(function (id) { return { id: id, title: id, type: 'a' }; }).concat(RIGHT.map(function (id) { return { id: id, title: id, type: 'b' }; })),
    edges: [].concat.apply([], LEFT.map(function (a) { return RIGHT.map(function (b) { return { source: a, target: b }; }); })),
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', demo);
  else demo();
})();
