// the demo page: one pipeliner for each kind of left side
(function () {
var GRAPH = {
  nodes: [{ id: 'a', urn: 'urn:tkt:plugin:git', x: 20, y: 50 }, { id: 'b', urn: 'urn:tkt:plugin:planner', x: 280, y: 130 }],
  edges: [{ from: 'a', to: 'b' }]
};
var ITEMS = [
  'urn:tkt:plugin:git', 'urn:tkt:plugin:kanban', 'urn:tkt:plugin:jobs',
  { label: 'plan → board', nodes: [{ id: 'p', urn: 'urn:tkt:plugin:planner', x: 20, y: 0 }, { id: 'k', urn: 'urn:tkt:plugin:kanban', x: 260, y: 0 }], edges: [{ from: 'p', to: 'k' }] }
];
var SPECS = {
  tree: function () { return { graph: GRAPH, tree: 'urn:tkt:wiki:' }; },
  items: function () { return { items: ITEMS }; },
  // the prompts and roles branches of the mcp tree, as the harness's roles page shows them
  prompts: function () {
    var mcp = window.tkt.mcp, branches = mcp.branches.filter(function (b) { return b.label === 'Prompts' || b.label === 'Roles'; });
    return { toolbox: function (into, add) { return mcp.selector({ into: into, branches: branches, pick: function (v) { add(v.ref); } }); } };
  }
};
function boot() {
  var ui = window.tktUi;
  if (!ui || !ui.pipeliner) return;
  document.querySelectorAll('.tkt-pipeliner-demo').forEach(function (host) {
    var make = SPECS[host.dataset.demo];
    if (!make || (host.dataset.demo === 'prompts' && !(window.tkt.mcp && window.tkt.mcp.selector))) return;
    ui.pipeliner(Object.assign({ into: host, height: 360 }, make())).ready.catch(function (e) { ui.toast('Pipeliner: ' + e.message, 'warning'); });
  });
}
if (document.readyState === 'complete') boot(); else window.addEventListener('load', boot);
})();
