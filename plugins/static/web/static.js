// tkt.static: registers static's service worker and opens a site in a sandboxed card or as the page's spa; on its fallback page, boots the worker
(function () {
  var script = document.currentScript, FILES = script.src.replace(/\/static\.js(\?.*)?$/, '');
  var ns = window.tkt = window.tkt || {};
  ns = ns.static = ns.static || {};
  var SANDBOX = 'allow-scripts allow-same-origin allow-forms allow-popups';
  // the page's urn, kept on the spa's card since the spa drops the script that named it
  var URN = script.getAttribute('data-tkt-subtitle-urn') || '';

  // the worker, active: an outside page is not in its scope, so the worker's own state says when it is ready
  ns.ready = function () {
    if (!('serviceWorker' in navigator)) return Promise.reject(new Error('this page cannot run a service worker; it needs https or localhost'));
    return navigator.serviceWorker.register(FILES + '/sw.js', { scope: FILES + '/site/' }).then(function (reg) {
      var w = reg.active || reg.installing || reg.waiting;
      if (!w || w.state === 'activated') return reg;
      return new Promise(function (ok) {
        w.addEventListener('statechange', function () { if (w.state === 'activated') ok(reg); });
      });
    });
  };

  // a site in a card, its frame sandboxed but for scripts, forms and its own origin, which the worker needs to serve it
  ns.open = function (name, label, path, back, backTitle) {
    return ns.ready().then(function () {
      return window.tkt.ui.frameCard(label || name, FILES + '/site/' + encodeURIComponent(name) + '/' + (path || ''), {
        key: 'tkt-static', sandbox: SANDBOX, back: back, backTitle: backTitle,
      });
    }, function (err) { if (window.tkt.ui.toast) window.tkt.ui.toast('Could not open ' + name + ': ' + err.message, 'error'); });
  };

  // a site as the page's whole main display: the same frame, its card made off the page so the frame loads once
  ns.spa = function (name, label, path, back, backTitle) {
    return ns.ready().then(function () {
      var ui = window.tkt.ui, title = label || name;
      var card = ui.frameCard(title, FILES + '/site/' + encodeURIComponent(name) + '/' + (path || ''), {
        key: 'tkt-static', sandbox: SANDBOX, into: document.createElement('div'),
      });
      if (URN) card.setAttribute('data-tkt-subtitle-urn', URN);
      ui.spa(card);
      if (back) ui.submenu({ label: title, lhs: [{ href: back, icon: 'chevron-left', label: backTitle || 'Back', title: 'Back to ' + (backTitle || 'the last page') }] });
      return card;
    }, function (err) { if (window.tkt.ui.toast) window.tkt.ui.toast('Could not open ' + name + ': ' + err.message, 'error'); });
  };

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-static-open]');
    if (b) { e.preventDefault(); ns.open(b.dataset.staticOpen, b.dataset.label); }
  });

  // a site's own page becomes its spa once the page and tkt.ui are in
  var preload = script.getAttribute('data-static-preload'), at = script.getAttribute('data-static-path') || '';
  var back = script.getAttribute('data-static-back') || '', backTitle = script.getAttribute('data-static-back-title') || '';
  function first() { ns.spa(preload, null, at + location.hash, back, backTitle).then(track); }

  // the site's own page keeps its address on the framed page, so a reload or a copied link lands where the reader is
  function track() {
    var frame = document.querySelector('.tkt-card-frame[data-frame-key="tkt-static"] iframe'), home = new URL(FILES).pathname, site = home + '/site/';
    if (!frame) return;
    function sync() {
      var loc;
      try { loc = frame.contentWindow.location; } catch (e) { return; }
      if (loc.origin !== location.origin || loc.pathname.indexOf(site) !== 0) return;
      history.replaceState(history.state, '', home + '/' + loc.pathname.slice(site.length) + location.search + loc.hash);
    }
    frame.addEventListener('load', function () {
      sync();
      try { frame.contentWindow.addEventListener('hashchange', sync); } catch (e) { }
    });
  }
  if (preload) {
    if (document.readyState === 'complete') first();
    else window.addEventListener('load', first);
  }

  // the fallback page fossil serves when the worker missed a request: boot the worker and try once more
  if (script.hasAttribute('data-boot')) {
    var tried = /[?&]booted=1/.test(location.search);
    ns.ready().then(function () {
      if (!tried) location.replace(location.pathname + (location.search ? location.search + '&' : '?') + 'booted=1');
      else document.body.textContent = 'static: the service worker is running but did not answer for this page.';
    }, function (err) { document.body.textContent = 'static: ' + err.message; });
  }
})();
