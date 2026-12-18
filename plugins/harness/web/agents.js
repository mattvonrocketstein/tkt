// the harness page's agents and classifiers: each drawn read-only by Jedison from its json, with a toggle to the json
(function () {
  var me = document.currentScript, BASE = me ? me.src.replace(/\/agents\.js.*$/, '') : '';
  var PLUGMAN = BASE.replace(/\/harness$/, '/plugman');

  function load(src) {
    return new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = src;
      s.onload = ok;
      s.onerror = fail;
      document.head.append(s);
    });
  }

  function stylesheet(href) {
    if (document.querySelector('link[href="' + href + '"]')) return;
    var css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = href;
    document.head.append(css);
  }

  // the value as it reads: a list of plain values joined into one line, objects kept as objects
  function flat(v) {
    if (Array.isArray(v)) return v.every(function (x) { return !x || typeof x !== 'object'; }) ? v.join(', ') : JSON.stringify(v);
    if (v && typeof v === 'object') {
      var o = {};
      Object.keys(v).forEach(function (k) { o[k] = flat(v[k]); });
      return o;
    }
    return v === null || v === undefined ? '' : String(v);
  }

  // the plainest schema that draws a value: its own shape, every leaf a string
  function schemaOf(v) {
    if (v && typeof v === 'object') {
      var props = {};
      Object.keys(v).forEach(function (k) { props[k] = schemaOf(v[k]); });
      return { type: 'object', properties: props };
    }
    return { type: 'string' };
  }

  // each read-only field's control becomes its text, so a long command wraps instead of scrolling a box
  function plain(box) {
    box.querySelectorAll('[data-type="string"] > input, [data-type="string"] > textarea').forEach(function (c) {
      var t = document.createElement('code');
      t.className = 'tkt-harness-value';
      t.textContent = c.value;
      c.replaceWith(t);
    });
  }

  function toggle(card) {
    var ctl = card.querySelector('.tkt-card-label .tkt-bar-frhs'), spa = false;
    try { spa = !!JSON.parse(card.dataset.tktCard || '{}').spa; } catch (e) { /* no spec */ }
    if (!card.querySelector('.tkt-harness-view') || !card.querySelector('.tkt-harness-json') || !(ctl || spa) || !window.tktUi || !window.tktUi.iconButton) return;
    var b = window.tktUi.iconButton('json', 'Show the json', location.pathname + location.search);
    b.classList.add('tkt-harness-toggle');
    b.setAttribute('role', 'button');
    b.setAttribute('aria-pressed', 'false');
    // every view and json now in the card follows the toggle, a tab's filled in later too
    function show() {
      var on = b.getAttribute('aria-pressed') === 'true';
      card.querySelectorAll('.tkt-harness-view').forEach(function (v) { v.hidden = on; });
      card.querySelectorAll('.tkt-harness-json').forEach(function (j) { j.hidden = !on; });
    }
    b.addEventListener('click', function (e) {
      e.preventDefault();
      b.setAttribute('aria-pressed', String(b.getAttribute('aria-pressed') !== 'true'));
      show();
    });
    card.addEventListener('tkt-panel', show);
    // a spa card's controls go with its header, so the toggle sits on the submenu's right instead
    if (spa && window.tktUi.submenu) { window.tktUi.submenu({ rhs: [b] }); handle(window.tktUi); } else ctl.prepend(b);
  }

  // the submenu's handle as a dropdown, as the hub's is: the resource icon and the page's name, holding its permalink; what the handle held goes far right
  function handle(ui) {
    var bar = ui.submenu.group && ui.submenu.bar();
    if (!bar) return;
    ui.submenu.handle({ className: 'tkt-harness-handle', label: 'Harness', permalink: { href: location.pathname, title: 'Copy the harness’s address' } });
  }

  // each form not drawn yet, by Jedison; without Jedison the json shows instead
  function forms() {
    return (window.Jedison ? Promise.resolve() : load(PLUGMAN + '/vendor/jedison/jedison.umd.js')).then(function () {
      document.querySelectorAll('.tkt-harness-form:not([data-drawn])').forEach(function (box) {
        var data = flat(JSON.parse(box.dataset.json || 'null'));
        box.setAttribute('data-drawn', '');
        new window.Jedison.Create({ container: box, theme: new window.Jedison.Theme(), schema: schemaOf(data), data: data, readOnly: true });
        plain(box);
        // jedison draws again once it is ready, so each drawing is made plain in turn
        new MutationObserver(function () { plain(box); }).observe(box, { childList: true, subtree: true });
      });
    }).catch(function () {
      document.querySelectorAll('.tkt-harness-toggle[aria-pressed="false"]').forEach(function (b) { b.click(); });
    });
  }

  function draw() {
    var cards = document.querySelectorAll('.tkt-card-harness');
    // the card names the page, so the skin's content title is left empty and hidden
    if (cards.length) document.querySelectorAll('h2.content-title').forEach(function (h) { h.textContent = ''; });
    cards.forEach(toggle);
    if (window.tktUi && window.tktUi.agentChips) window.tktUi.agentChips();
    stylesheet(PLUGMAN + '/detail.css');
    stylesheet(BASE + '/agents.css');
    forms().then(function () {
      var at = location.hash && document.getElementById(location.hash.slice(1));
      if (at) at.scrollIntoView();
      if (window.tktHarnessAnchor) window.tktHarnessAnchor();
    });
    // a tab's view that arrives later is drawn as it lands
    document.addEventListener('tkt-panel', forms);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', draw); else draw();
})();
