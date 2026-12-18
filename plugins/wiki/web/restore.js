// a wiki version's info page: a Restore entry in its submenu makes this version the page's current text
(function () {
  function start() {
    var ui = window.tkt && window.tkt.ui, rpc = window.tkt && window.tkt.rpc;
    if (!document.body.classList.contains('winfo') || !ui || !ui.submenu || !rpc) return;
    var link = document.querySelector('.content a[href*="whistory?name="]'), m = location.pathname.match(/\/info\/([0-9a-f]{4,64})/);
    if (!link || !m) return;
    var page = new URLSearchParams(link.getAttribute('href').split('?')[1]).get('name'), version = m[1];
    var bar = ui.submenu.bar();
    if (bar.lhs.querySelector('.tkt-wiki-restore')) return;
    var item = ui.submenu.item({ href: '#', icon: 'refresh', label: 'Restore', title: 'Make this version the current text of ' + page, className: 'tkt-submenu-action tkt-wiki-restore' });
    item.addEventListener('click', function (e) {
      e.preventDefault();
      if (!confirm('Restore ' + page + ' to version ' + version.slice(0, 10) + '?')) return;
      rpc.call('wiki.show', { page: page, version: version }, { error: 'Could not read this version' })
        .then(function (r) { return rpc.call('wiki.put', { page: page, text: r.text }, { success: 'Restored', error: 'Could not restore the page' }); })
        .then(function () { location.href = (ui._ && ui._.HOME || '') + '/wiki?name=' + encodeURIComponent(page); });
    });
    bar.put('lhs', item);
    ui.submenu().hidden = false;
    if (ui.fitSubmenu) ui.fitSubmenu();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
