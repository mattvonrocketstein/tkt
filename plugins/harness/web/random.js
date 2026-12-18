// tkt.ui.randomRole: lands at a harness role picked at random, open in the mcp browser
(function () {
  var me = document.currentScript, BASE = me ? me.src.replace(/\/harness\/random\.js.*$/, '') : '/ext/tkt/plugin';

  function randomRole() {
    var ui = tkt.ui;
    fetch(BASE + '/harness/roles?format=json', { headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) throw new Error('roles: ' + r.status);
      return r.json();
    }).then(function (d) {
      var rows = d.roles || [];
      if (!rows.length) { ui.toast('No roles yet', 'warning'); return; }
      var name = rows[Math.floor(Math.random() * rows.length)].name;
      location.href = tkt.route(BASE + '/mcp/roles/' + name.split('/').map(encodeURIComponent).join('/'));
    }).catch(function (e) { ui.toast('Could not pick a role: ' + e.message, 'danger'); });
  }

  // done once the ui plugin's scripts are in, whichever of them this one ran ahead of
  function register() {
    var ui = window.tkt && tkt.ui;
    if (!ui || ui.randomRole) return;
    ui.randomRole = randomRole;
  }

  register();
  document.addEventListener('DOMContentLoaded', register);
  window.addEventListener('load', register);
})();
