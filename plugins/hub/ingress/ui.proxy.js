// the one script the hub's ingress adds to each fossil page it passes through, so a page seen through the hub reads as such
(function () {
  var ROUTES = window.TKT_ROUTES || {};

  function lamp() {
    // the hub's own menu icon lights, and shows though it is shy
    var li = document.querySelector('.mainmenu li[data-tkt-menu="hub"]');
    if (li) li.classList.remove('shy'), li.classList.add('tkt-lamp-ready');
    // its copy in a group's dropdown lights too
    var hub = new RegExp('(/ext/tkt/plugin/hub|' + (ROUTES.hub || '/hub') + ')$');
    document.querySelectorAll('nav.tkt-drop a').forEach(function (a) {
      if (hub.test(a.getAttribute('href') || '')) a.classList.add('tkt-lamp-ready');
    });
  }

  // links the page's scripts build get the short routes the ingress gives the links it serves
  function shorten(root) {
    var route = window.tkt && window.tkt.route;
    if (!route || !root.querySelectorAll) return;
    [].concat(root.matches && root.matches('a[href]') ? [root] : [], [].slice.call(root.querySelectorAll('a[href]'))).forEach(function (a) {
      var h = a.getAttribute('href'), s = route(h);
      if (s !== h) a.setAttribute('href', s);
    });
  }

  function start() {
    // after the skin's own load handlers, which build the dropdowns
    setTimeout(lamp, 0);
    shorten(document);
    new MutationObserver(function (list) {
      list.forEach(function (m) {
        if (m.type === 'attributes') shorten(m.target);
        else m.addedNodes.forEach(function (n) { if (n.nodeType === 1) shorten(n); });
      });
    }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['href'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
