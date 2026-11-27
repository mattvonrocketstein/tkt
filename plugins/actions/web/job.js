// a job page's submenu leads back to all actions and jobs
(function () {
  var ui = window.tkt && window.tkt.ui, el = document.querySelector('.tkt-job-submenu');
  if (!ui || !ui.submenu || !el) return;
  ui.submenu({ lhs: [{ label: 'All actions and jobs', href: el.dataset.href }] });
})();
