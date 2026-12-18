// the hub page's one card: the skin's content title left empty, and the json view on the submenu's right
(function () {
  function ready() {
    var card = document.querySelector('.tkt-card-hub'), ui = window.tktUi;
    if (!card) return;
    document.querySelectorAll('h2.content-title').forEach(function (h) { h.textContent = ''; });
    if (!ui || !ui.submenu) return;
    var base = card.dataset.base || '';
    // a shy tab's entry in the submenu is shy too
    card.querySelectorAll('.tkt-card-label .tkt-tab.shy').forEach(function (t) {
      ui.submenu().querySelectorAll('a.tkt-spa-tab').forEach(function (a) {
        if (a.getAttribute('href') === t.getAttribute('href')) a.classList.add('shy');
      });
    });
    ui.submenu({ rhs: [
      { href: base + '/?format=json', icon: 'json', label: 'json', title: 'This page as json' },
    ] });
    handle(ui);
  }
  // the submenu's handle as a dropdown, as a board's is: the resource icon and the page's name, holding its permalink; what the handle held goes far right
  function handle(ui) {
    var bar = ui.submenu.group && ui.submenu.bar();
    if (!bar) return;
    ui.submenu.handle({ className: 'tkt-hub-handle', label: 'Hub', permalink: { href: location.pathname, title: 'Copy the hub’s address' } });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();
})();
