// the openspec action-manager, openspec.openspec: a flyout of its jobs param's verbs, each run through the jobs plugin's own button, its log streamed and its document landing on the ticket as a comment
(function () {
  var VERBS = { 'spec-propose': ['Propose', 'bulb'], 'spec-design': ['Design', 'ruler-2'], 'spec-tasks': ['Tasks', 'list-check'] };
  function start() {
    var ui = window.tkt && window.tkt.ui;
    if (!ui || !ui.actionman) return;
    ui.actionman('openspec.openspec', { callback: null, render: function (urn, a) {
      var label = a.label, rows = (this.jobs || []).map(function (job) {
        var v = VERBS[job] || [job, 'player-play'], b = ui.iconButton(v[1], v[0]);
        var img = document.querySelector('.tkt-submenu-job.tkt-job-' + job + ' img.tkt-action-icon'), was = b.querySelector('.tkt-ui-icon');
        if (img && was) was.replaceWith(img.cloneNode());
        b.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          var run = document.querySelector('.tkt-submenu-job.tkt-job-' + job);
          if (run) run.click(); else ui.toast(label + ': ' + v[0] + ' is not on this page', 'danger');
        });
        return b;
      });
      return ui.flyout(label, ui.icon(a.icon, 'openspec'), rows);
    } });
    // openspec's own comments start in tufte mode; their lamps turn it off
    if (ui.tufte) document.querySelectorAll('.tkt-card-comment[data-tkt-author="plugin:openspec"] > .tkt-card-body > .markdown').forEach(function (md) { ui.tufte.two(md); });
  }
  if (document.readyState === 'complete') start(); else document.addEventListener('DOMContentLoaded', start);
})();
