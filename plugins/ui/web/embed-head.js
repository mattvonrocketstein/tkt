// runs in a lean embedded page's head before its first paint: the framing page's theme, else the one this browser chose, and its zoom, as the skin sets them; framed, its links leave the frame
(function () {
  var root = document.documentElement, theme = null, zoom = null;
  try { theme = window.parent !== window && parent.document.documentElement.getAttribute('data-theme'); } catch (e) {}
  try { theme = theme || localStorage.getItem('tkt-theme'); zoom = parseInt(localStorage.getItem('tkt-zoom'), 10); } catch (e) {}
  root.setAttribute('data-theme', theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  if (zoom && zoom !== 100) { if ('zoom' in root.style) root.style.zoom = zoom / 100; else root.style.fontSize = zoom + '%'; }
  // framed, its links open in the window, not as a site page nested in the frame
  if (window.parent !== window) {
    var base = document.createElement('base');
    base.target = '_top';
    document.head.appendChild(base);
  }
})();
