// a harness subpage's hash names one of its rows: that row is scrolled to and marked, again when the hash changes
(function () {
  function go() {
    var want = decodeURIComponent(location.hash.slice(1));
    document.querySelectorAll('.tkt-harness-at').forEach(function (el) { el.classList.remove('tkt-harness-at'); });
    var hit = want && [].filter.call(document.querySelectorAll('[data-harness-anchor]'), function (el) { return el.dataset.harnessAnchor === want; })[0];
    if (!hit) return;
    hit.classList.add('tkt-harness-at');
    hit.scrollIntoView({ block: 'center' });
  }
  window.tktHarnessAnchor = go;
  window.addEventListener('hashchange', go);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();
