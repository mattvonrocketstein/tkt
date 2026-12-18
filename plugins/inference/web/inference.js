// the inference page: each server's tab fetches its models the first time it is shown
(function () {
  var card = document.getElementById('tkt-inference');
  if (!card) return;
  var base = card.getAttribute('data-base');

  function el(tag, text, cls) {
    var e = document.createElement(tag);
    if (text != null) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }

  function size(n) {
    if (typeof n !== 'number') return '';
    var units = ['B', 'KB', 'MB', 'GB'], i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
    return i ? n.toFixed(1) + ' ' + units[i] : n + ' B';
  }

  function table(models, nicks, b) {
    var cols = [['Model', 'id'], ['Family', 'family'], ['Parameters', 'parameters'], ['Quantization', 'quantization'], ['Size', 'size']];
    var t = el('table', null, 'report tkt-wgt-table'), head = el('tr');
    cols.forEach(function (c) { head.append(el('th', c[0])); });
    t.append(el('thead'));
    t.tHead.append(head);
    var body = el('tbody');
    models.forEach(function (m) {
      var tr = el('tr');
      cols.forEach(function (c) {
        var v = c[1] === 'size' ? size(m.size) : m[c[1]];
        var td = el('td');
        if (c[1] === 'id') {
          var who = b && nicks[m.id];
          td.append(tkt.ui.model({ id: v, chat: who, irc: who && b.dataset.irc, nick: who && b.dataset.nick }));
        } else td.append(v ? document.createTextNode(v) : el('span', '—', 'tkt-card-meta'));
        tr.append(td);
      });
      body.append(tr);
    });
    t.append(body);
    return t;
  }

  function load(name) {
    var p = card.querySelector('.tkt-tab-panel[data-models="' + CSS.escape(name) + '"]');
    if (!p || p.dataset.loaded) return;
    p.dataset.loaded = '1';
    var slot = p.querySelector('.tkt-inf-models');
    fetch(base + '/models?server=' + encodeURIComponent(name), { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.json(); })
      .then(function (j) {
        var s = (j.servers || [])[0];
        if (!s) slot.replaceChildren(el('p', 'not found', 'tkt-card-meta'));
        else if (s.error) slot.replaceChildren(el('p', 'not answering: ' + s.error, 'tkt-card-meta'));
        else if (!s.models.length) slot.replaceChildren(el('p', 'no models', 'tkt-card-meta'));
        else slot.replaceChildren(table(s.models, JSON.parse(p.dataset.nicks || '{}'), p.querySelector('.tkt-ui-chat')));
      }, function (e) {
        delete p.dataset.loaded;
        slot.replaceChildren(el('p', 'could not load: ' + e.message, 'tkt-card-meta'));
      });
  }

  card.addEventListener('tkt-tab', function (e) { load(e.detail.tab); });
  var shown = card.querySelector('.tkt-tab-panel:not([hidden])');
  if (shown) load(shown.dataset.tab);

  // the submenu's handle as a dropdown, as the hub's is: the resource icon and the page's name, holding its permalink; what the handle held goes far right
  function handle() {
    var ui = window.tktUi, bar = ui && ui.submenu && ui.submenu.group && ui.submenu.bar();
    if (!bar || bar.handle.querySelector(':scope > .tkt-inference-handle')) return;
    document.querySelectorAll('h2.content-title').forEach(function (h) { h.textContent = ''; });
    ui.submenu.handle({ className: 'tkt-inference-handle', label: 'Inference', permalink: { href: location.pathname, title: 'Copy the inference page’s address' } });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', handle); else handle();
  window.addEventListener('load', handle);
})();
