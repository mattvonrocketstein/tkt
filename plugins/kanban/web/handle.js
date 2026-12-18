// the submenu's handle as ui draws every view's, holding the board's permalink and the board index too
(function () {
  function handle() {
    var ui = window.tkt && window.tkt.ui, card = document.querySelector('.tkt-card[data-tkt-kanban-urn]');
    if (!ui || !ui.submenu || !ui.submenu.handle || !card) return;
    var urn = card.getAttribute('data-tkt-kanban-urn');
    var boards = ui.submenu.item({ href: card.getAttribute('data-tkt-kanban-boards'), icon: 'list-details', label: 'All boards', title: 'Every board' });
    var box = ui.submenu.handle({ className: 'tkt-kanban-handle', labelClass: 'tkt-kanban-handle-urn', permalink: { href: location.pathname, title: 'Copy the board’s address', className: 'tkt-kanban-permalink' }, items: [boards] });
    box.querySelector('.tkt-kanban-handle-urn').textContent = urn.replace(/^urn:tkt:/, '');
    box.querySelector('.tkt-submenu-group-btn').title = urn;
    box.querySelector('.tkt-kanban-permalink').href = location.pathname;
  }
  window.tkt = window.tkt || {};
  window.tkt.kanban = Object.assign(window.tkt.kanban || {}, { handle: handle });
  // after ui's submenu is built, which waits for the skin's menu groups
  function start() { setTimeout(handle, 0); window.addEventListener('load', handle); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
