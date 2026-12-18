// the tufte demo page: each card's text under its own lamp, drawn in two columns on load, or under a lamp over one section
(function () {
  function start() {
    var ui = window.tkt && window.tkt.ui;
    if (!ui || !ui.tufteLamp) return;
    document.querySelectorAll('.tkt-tufte-demo').forEach(function (md) {
      var kids = [].slice.call(md.children), heads = kids.filter(function (n) { return n.tagName === 'H2'; });
      var nodes = md.dataset.demo === 'section' ? function () { return kids.slice(kids.indexOf(heads[1])); } : function () { return kids; };
      if (md.dataset.demo === 'on') ui.tufte.two(nodes());
      md.before(ui.tufteLamp(nodes, { on: md.dataset.demo === 'on' }));
    });
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
