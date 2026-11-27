// cpydemo's ticket lists: each list's json becomes a column of ui's ticket chips, leaving the plain links where ui.js is missing
(function () {
  function build() {
    if (!(window.tkt && tkt.ui && tkt.ui.ticket)) return;
    document.querySelectorAll('ul.tkt-cpydemo-list[data-tickets]').forEach(function (ul) {
      var col = document.createElement('div');
      col.className = 'tkt-cpydemo-chips';
      col.append.apply(col, JSON.parse(ul.dataset.tickets).map(tkt.ui.ticket));
      ul.replaceWith(col);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
