// an openwiki page's chip, compact or the subtitle's, led by the openwiki hexagon: a button that copies its urn
(function () {
  var CHIPS = '.tkt-ref-chip[data-urn^="urn:tkt:openwiki:"]';

  function face(b, ui, name, tip, plugin) {
    b.replaceChildren(ui.icon(name, plugin));
    b.title = tip;
    b.setAttribute('aria-label', tip);
  }
  // a page's name as a compact chip shows it: its last segment title-cased, a folder's index page by its folder
  function named(urn) {
    var segs = urn.slice('urn:tkt:openwiki:'.length).split(/[;#]/)[0].split('/'), last = segs.pop();
    if (last === 'index' && segs.length) last = segs.pop();
    return last.split(/[-_\s]+/).filter(Boolean).map(function (w) { return w[0].toUpperCase() + w.slice(1); }).join(' ');
  }
  function lead(c) {
    var leaf = c.classList.contains('tkt-ref-chip-compact') && c.querySelector(':scope > .tkt-ref-leaf');
    if (leaf && !c.classList.contains('tkt-openwiki-chip')) {
      c.classList.add('tkt-openwiki-chip');
      leaf.textContent = named(c.dataset.urn);
    }
    var ui = window.tkt && window.tkt.ui, kind = c.querySelector(':scope > .tkt-ref-kind');
    if (!ui || !ui.copy || !kind || c.querySelector(':scope > .tkt-openwiki-clip')) return;
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-ui-iconbtn tkt-openwiki-clip';
    face(b, ui, 'hexagon-letter-o', 'Clip: URN', 'openwiki');
    // a click copies, and is none of the chip's, which may be a link
    b.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      ui.copy(c.dataset.urn).then(function (ok) {
        if (!ok) { ui.toast('Could not copy ' + c.dataset.urn, 'danger'); return; }
        face(b, ui, 'clipboard-check', 'Copied');
        clearTimeout(b._t);
        b._t = setTimeout(function () { face(b, ui, 'hexagon-letter-o', 'Clip: URN', 'openwiki'); }, 1500);
      });
    });
    kind.before(b);
  }
  function each(n) {
    if (n.nodeType !== 1) return;
    if (n.matches(CHIPS)) lead(n);
    n.querySelectorAll(CHIPS).forEach(lead);
  }
  function start() {
    each(document.body);
    new MutationObserver(function (records) {
      records.forEach(function (r) { r.addedNodes.forEach(each); });
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
