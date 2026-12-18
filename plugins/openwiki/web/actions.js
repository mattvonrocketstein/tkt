// openwiki's urn action-managers: openwiki.search, not built yet, which a toast says; openwiki.update, a page's own run on the steps tab
(function () {
  var PLAY = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4v16l13 -8z"/></svg>';

  // the run button that updates a page: its repair when it holds openwiki's notes, else the step whose pages list it, generated or named by the plan
  function runFor(id) {
    var esc = window.CSS && CSS.escape ? CSS.escape(id) : id;
    var fix = document.querySelector('.tkt-openwiki-fix .tkt-openwiki-page[data-id="' + esc + '"]');
    if (fix) return fix.closest('.tkt-openwiki-fix').querySelector('.tkt-openwiki-run');
    var listed = document.querySelector('tr[data-step]:not([data-step=repair]) :is(.tkt-openwiki-page, .tkt-openwiki-gap)[data-id="' + esc + '"]');
    return listed ? listed.closest('tr').querySelector('.tkt-openwiki-run') : null;
  }
  function start() {
    var ui = window.tkt && window.tkt.ui;
    if (!ui || !ui.actionman) return;
    ui.actionman('openwiki.search', { callback: function () { ui.toast('not implemented yet', 'warning', 3000); } });
    ui.actionman('openwiki.update', {
      when: function (urn) {
        var u = window.tkt.urn.parse(urn);
        return !!(u && runFor(u.id));
      },
      render: function () {
        var b = ui.iconButton('player-play', 'Page: Update');
        b.replaceChildren(document.createRange().createContextualFragment(PLAY));
        return b;
      },
      callback: function (urn) {
        var u = window.tkt.urn.parse(urn), run = u && runFor(u.id);
        if (!run) ui.toast('Page: Update: no step lists ' + (u ? u.id : urn), 'danger');
        else if (run.disabled) ui.toast('Page: Update: ' + (run.title || 'a run holds the wiki'), 'warning', 4000);
        else run.click();
      },
    });
  }
  if (document.readyState === 'complete') start(); else document.addEventListener('DOMContentLoaded', start);
})();
