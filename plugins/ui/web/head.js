// runs in gamja's head before its first paint: the site's theme and the remembered channel column width, so nothing shifts once tkt's styles apply
(function () {
  var root = document.documentElement, theme = null, lhs = null;
  try { theme = window.parent !== window && parent.document.documentElement.getAttribute('data-theme'); } catch (e) {}
  root.setAttribute('data-theme', theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  [['tkt-irc-lhs', '--tkt-lhs'], ['tkt-irc-split', '--tkt-split']].forEach(function (kv) {
    try { lhs = localStorage.getItem(kv[0]); } catch (e) { lhs = null; }
    // a channel column remembered narrower than a full frame allows came from a small-type frame's drag
    if (lhs && !(kv[0] === 'tkt-irc-lhs' && parseFloat(lhs) < 80)) root.style.setProperty(kv[1], lhs);
  });
  // a frame on the page's own console wears the console's sheet from its first paint
  if (/^tkt:/.test(new URLSearchParams(location.search).get('server') || '')) {
    var sheet = document.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = '../../console.css';
    sheet.setAttribute('data-tkt-console', '');
    document.head.appendChild(sheet);
  }
  // ready once gamja shows a buffer or an error, not its connect form, which it also shows while connecting; the embedding page's frame loader waits for this
  var seen = new MutationObserver(function () {
    if (!document.querySelector('#buffer-list li, #error-msg')) return;
    seen.disconnect();
    root.setAttribute('data-tkt-ready', '');
    if (window.parent !== window) parent.postMessage({ tkt: 'frame-ready' }, location.origin);
  });
  seen.observe(root, { childList: true, subtree: true });
})();
