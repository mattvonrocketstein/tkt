// planner's guess-empties action-manager, planner.guess-empties: always offered as an indicator, its tip naming the page's empty metadata fields
(function () {
  var asked = {};
  function empties(urn) {
    var ui = window.tktUi, load = window.tkt && window.tkt.urn && window.tkt.urn.load;
    if (!ui || !ui.metadataOf || !load) return Promise.resolve([]);
    asked[urn] = asked[urn] || ui.metadataOf(load(urn)).then(function (m) { return m.values == null ? [] : m.empty; }, function () { return []; });
    return asked[urn];
  }
  function init() {
    var ui = window.tktUi;
    if (!ui || !ui.actionman) return;
    ui.actionman('planner.guess-empties', {
      when: function (urn) {
        return empties(String(urn)).then(function (names) {
          return names.length ? 'Guess Empties: ' + names.map(function (f) { return '@' + f; }).join(' ') : 'Guess Empties: Metadata-Complete';
        });
      },
      callback: function (urn, a, el) {
        if (window.tktJobRun && window.tktJobRun('guess-empties', el)) return;
        if (ui.toast) ui.toast('Guess Empties needs the jobs plugin on this page', 'danger');
      },
    });
  }
  if (document.readyState === 'complete') init(); else window.addEventListener('load', init);
})();
