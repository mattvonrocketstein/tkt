// the mcp menu icon lights as a lamp while the gateway and every server behind it answer
(function () {
  var script = document.currentScript, BASE = script ? script.src.replace(/\/lamp\.js(\?.*)?$/, '') : '/ext/tkt/plugin/mcp';
  function lamp() {
    fetch(BASE + '/ready', { credentials: 'same-origin', cache: 'no-store' }).then(function (r) {
      return r.ok ? r.json() : null;
    }).then(function (got) {
      var page = BASE.replace(/^https?:\/\/[^/]+/, ''), ready = !!(got && got.ready);
      document.querySelectorAll('.mainmenu a, nav.tkt-drop a').forEach(function (a) {
        if ((a.getAttribute('href') || '').replace(/^https?:\/\/[^/]+/, '') === page) a.classList.toggle('tkt-lamp-ready', ready);
      });
    }, function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', lamp);
  else lamp();
})();
