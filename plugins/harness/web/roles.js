// the roles page: tkt.mcp.selector on the role prompts, a pick opening that prompt's channel in irc's page
(function () {
  'use strict';
  function start() {
    var slot = document.querySelector('.tkt-harness-roles'), mcp = window.tkt && window.tkt.mcp;
    if (!slot || !mcp) return;
    // the roles as top-level leaves, with no branch row to fold them away
    var roles = mcp.branches.filter(function (b) { return b.label === 'Roles'; })[0].load();
    mcp.selector({ into: slot, branches: roles, pick: function (v) {
      location.href = slot.dataset.irc + '/p-' + v.item.name;
    } });
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
