// the prompts and roles views: tkt.mcp.selector on each slot's branch of prompts, a pick opening that prompt's channel in irc's page
(function () {
  'use strict';
  function start() {
    var mcp = window.tkt && window.tkt.mcp;
    if (!mcp) return;
    document.querySelectorAll('.tkt-harness-prompts').forEach(function (slot) {
      // the branch's prompts as top-level leaves, with no branch row to fold them away
      var name = slot.dataset.branch || 'Prompts';
      var items = mcp.branches.filter(function (b) { return b.label === name; })[0].load();
      mcp.selector({ into: slot, branches: items, pick: function (v) {
        location.href = slot.dataset.irc + '/p-' + v.item.name;
      } });
    });
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
