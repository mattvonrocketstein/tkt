// the roles action-manager, mcp.roles: a menu of the harness's roles, one flat row each, its role chip carrying the sinks that run it, by its tool's bot when it is bound to one, else by the tkt bot, and its clip
(function () {
  var script = document.currentScript, BASE = script ? script.src.replace(/\/mcp\/roles\.js(\?.*)?$/, '') : '/ext/tkt/plugin';
  var listed = null;
  // the harness's roles as its json lists them: name, urn, src, plugin, description, summary, and bot when a tool is framed by it; asked once a page
  function roles() {
    if (listed) return listed;
    listed = fetch(BASE + '/harness/roles?format=json', { headers: { Accept: 'application/json' } }).then(function (r) {
      if (!r.ok) throw new Error('roles: ' + r.status);
      return r.json();
    }).then(function (d) { return d.roles; });
    listed.catch(function () { listed = null; });
    return listed;
  }
  globalThis.tktRoles = roles;

  function start() {
    var ui = window.tkt && window.tkt.ui;
    if (!ui || !ui.actionman) return;
    ui.actionman('mcp.roles', {
      callback: null,
      when: function () { return true; },
      render: function (urn, a) {
        var wanted = this.sinks, box = ui.flyout(a.label, ui.icon(a.icon), []), menu = box.querySelector(':scope > .tkt-urn-actions-submenu');
        box.setAttribute('aria-busy', 'true');
        // a submenu takes the menu into a dropdown of its own, so the state goes on whatever holds the menu then
        roles().then(function (found) {
          var host = menu.parentNode || box;
          // a tree of rows by plugin, then by each folder of the role's path under roles/
          var tree = { rows: [], subs: {}, order: [] };
          found.forEach(function (p) {
            var row = ui.chip.menuRow(ui.chip.role(p.urn, { base: urn, sinks: wanted, clip: true, description: p.summary, bot: p.bot }));
            row.classList.add('tkt-role');
            var at = tree, path = [p.plugin].concat(p.name.split('/').slice(1, -1));
            path.forEach(function (k) {
              if (!at.subs[k]) { at.subs[k] = { rows: [], subs: {}, order: [] }; at.order.push(k); }
              at = at.subs[k];
            });
            at.rows.push(row);
          });
          function items(node) {
            return node.order.map(function (k) {
              var fly = ui.flyout(k, ui.icon(a.icon), items(node.subs[k]));
              fly.classList.add('tkt-roles-plugin');
              return fly;
            }).concat(node.rows);
          }
          // the plugin level is skipped when only one plugin has roles
          var top = tree.order.length === 1 ? tree.subs[tree.order[0]] : tree;
          items(top).forEach(function (it) { menu.append(it); });
          host.removeAttribute('aria-busy');
          if (!found.length) host.title = 'No roles';
        }, function () {
          var host = menu.parentNode || box;
          host.removeAttribute('aria-busy');
          host.title = 'Roles could not be listed';
          host.setAttribute('aria-disabled', 'true');
        });
        return box;
      },
    });
  }
  if (document.readyState === 'complete') start(); else document.addEventListener('DOMContentLoaded', start);
})();
