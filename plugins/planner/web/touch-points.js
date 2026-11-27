// a ticket's Touch Points section: its json records drawn read-only by Jedison, by kind, with a toggle back to the json
(function () {
  var script = document.currentScript;
  var BASE = script ? script.src.replace(/\/touch-points\.js(\?.*)?$/, '') : '/ext/tkt/plugin/planner';
  var PLUGMAN = BASE.replace(/\/planner$/, '/plugman');
  var HEADING = 'Touch Points', loaded = {};
  var LEGACY = { K1: 'change', K2: 'caller', K3: 'contract', K4: 'deploy', K5: 'test', K6: 'doc', K7: 'reference' };

  function load(src) {
    loaded[src] = loaded[src] || new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = src;
      s.onload = ok;
      s.onerror = fail;
      document.head.appendChild(s);
    });
    return loaded[src];
  }

  function stylesheet(href) {
    if (document.querySelector('link[href="' + href + '"]')) return;
    var css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = href;
    document.head.appendChild(css);
  }

  // the section in the description: its heading, its nodes up to the next heading, and the first pre among them
  function section() {
    var h = [].find.call(document.querySelectorAll('.tkt-card-desc h1, .tkt-card-desc h2, .tkt-card-desc h3'), function (e) {
      return e.textContent.trim() === HEADING;
    });
    var nodes = [], pre = null;
    for (var el = h && h.nextElementSibling; el && !/^H[1-2]$/.test(el.tagName); el = el.nextElementSibling) {
      nodes.push(el);
      pre = pre || (el.tagName === 'PRE' ? el : el.querySelector('pre'));
    }
    return pre && { heading: h, nodes: nodes, pre: pre };
  }

  function byKind(a, b) {
    return String(a.kind).localeCompare(String(b.kind)) || String(a.at).localeCompare(String(b.at));
  }

  // the columns a point's row shows, its kind, confidence and note on its chip; the JSON tab has every field
  var COLUMNS = ['at'];

  // where a point is, as a urn: its at, with its line when at is a file that names none
  function where(point) {
    var urn = window.tkt && window.tkt.urn, at = String(point.at || ''), u = urn && urn.parse(at);
    if (u && u.kind === 'src' && point.line && !urn.lines(urn.split(u.id)[2])[1]) u = urn.parse(at + '#' + point.line) || u;
    return u;
  }

  // goes to a page with the point posted to it as json, in a form's point field
  function postPoint(action, point) {
    var form = document.createElement('form'), field = document.createElement('input');
    form.method = 'post';
    form.action = action;
    form.hidden = true;
    field.type = 'hidden';
    field.name = 'point';
    field.value = JSON.stringify(point);
    form.append(field);
    document.body.append(form);
    form.submit();
  }

  // a point's chip: its kind first unless opts.kind is false, then its urn chip, site and confidence dot
  function touchPointChip(point, opts) {
    var u = where(point), ref = window.tkt && window.tkt.ref;
    if (!u || !ref || !ref.urnChip) return Promise.resolve(null);
    return ref.urnChip(u).then(function (c) {
      var chip = document.createElement('span'), dot = document.createElement('span'), conf = point.confidence || 'unknown';
      chip.className = 'tkt-touch-point-chip tkt-touch-point-' + conf;
      dot.className = 'tkt-touch-point-dot';
      chip.append(c);
      if (point.site) {
        var site = document.createElement('a');
        site.className = 'tkt-touch-point-site';
        site.href = BASE + '/symbolist';
        site.textContent = point.site;
        site.addEventListener('click', function (e) { e.preventDefault(); postPoint(site.href, point); });
        var box = document.createElement('span');
        box.className = 'tkt-touch-point-site-box';
        box.append(site);
        chip.append(box);
      }
      chip.append(dot);
      if (point.note) {
        var note = document.createElement('span');
        note.className = 'tkt-touch-points-value tkt-touch-point-note';
        note.textContent = note.title = String(point.note);
        chip.append(note);
      }
      var kind = (opts || {}).kind === false ? '' : String(point.kind || '');
      if (kind) {
        var tag = document.createElement('span');
        tag.className = 'tkt-touch-point-kind';
        tag.dataset.kind = kind;
        tag.textContent = kind;
        chip.prepend(tag);
      }
      chip.title = c.title + (point.site ? ' · ' + point.site : '') + ' · ' + conf + (kind ? ' · ' + kind : '');
      return chip;
    });
  }

  // each field as plain text, so urns in it can be chipped, and each at as its point's chip
  function plain(view) {
    view.querySelectorAll('[data-type="string"]').forEach(function (field) {
      var control = field.querySelector(':scope > input, :scope > select, :scope > textarea');
      if (!control) return;
      var text = document.createElement('span'), box = field.closest('.tkt-touch-points-group');
      var m = /^#\/(\d+)\/at$/.exec(field.dataset.path || ''), point = m && box && box.points[+m[1]];
      text.className = 'tkt-touch-points-value';
      text.textContent = control.value;
      control.replaceWith(text);
      if (point) touchPointChip(point).then(function (c) { if (c) text.replaceChildren(c); });
    });
  }

  var TAB = 'touch-points-', KIND_ORDER = ['change', 'caller', 'contract', 'deploy', 'test', 'doc', 'reference'];

  function kindOrder(k) { var i = KIND_ORDER.indexOf(k); return i < 0 ? KIND_ORDER.length : i; }

  function esc(s) { var d = document.createElement('span'); d.textContent = s; return d.innerHTML; }

  // a lit icon button that swaps the drawn view for the json, as the console's markdown switch does
  function jsonToggle(view, json) {
    var b = window.tktUi.iconButton('braces', 'Show the json', location.pathname + location.search + '#touch-points-json');
    b.classList.add('tkt-touch-points-toggle');
    b.setAttribute('role', 'button');
    b.setAttribute('aria-pressed', 'false');
    b.addEventListener('click', function (e) {
      e.preventDefault();
      var on = b.getAttribute('aria-pressed') !== 'true';
      b.setAttribute('aria-pressed', String(on));
      view.hidden = on;
      json.hidden = !on;
    });
    return b;
  }

  // a microscope among the title's jump icons, to the card, once the skin has made its own
  function jump() {
    var tt = document.getElementById('ticket-title');
    if (!tt || !document.getElementById('touch-points') || tt.querySelector('.tkt-jump-touch-points')) return;
    var box = tt.querySelector('.tkt-jumps');
    if (!box) {
      box = document.createElement('small');
      box.className = 'tkt-jumps';
      tt.append(box);
    }
    var sep = document.createElement('span'), a = document.createElement('a');
    sep.className = 'tkt-jump-sep';
    sep.textContent = '|';
    a.className = 'tkt-jump-touch-points';
    a.href = location.pathname + location.search + '#touch-points';
    a.setAttribute('aria-label', 'Touch Points');
    a.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
      + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 21h14"/><path d="M6 18h2"/>'
      + '<path d="M7 18v3"/><path d="M9 11l3 3l6 -6l-3 -3z"/><path d="M10.5 12.5l-1.5 1.5"/><path d="M17 3l3 3"/>'
      + '<path d="M12 21a6 6 0 0 0 3.715 -10.712"/></svg>';
    a.addEventListener('click', function (e) {
      var card = document.getElementById('touch-points');
      if (!card) return;
      e.preventDefault();
      history.replaceState(null, '', a.getAttribute('href'));
      card.scrollIntoView();
    });
    box.append(sep, a);
  }

  // the section lifted out of the description into its own card after it, with a View tab and a JSON tab
  function draw() {
    var found = section(), desc = document.querySelector('.tkt-card-desc'), ui = window.tktUi, points;
    if (!found || !desc || !ui || !ui.card || document.querySelector('.tkt-card-touch-points')) return;
    try { points = JSON.parse(found.pre.textContent); } catch (e) { return; }
    if (!Array.isArray(points)) return;
    // a record written before the keywords holds its kind by index, read here as planner's library reads it
    points = points.map(function (p) { return p && LEGACY[p.kind] ? Object.assign({}, p, { kind: LEGACY[p.kind] }) : p; });
    var view = document.createElement('div'), json = document.createElement('div');
    view.className = 'tkt-jedison-form tkt-touch-points';
    json.className = 'tkt-touch-points-json';
    json.hidden = true;
    var some = document.createElement('pre');
    some.className = found.pre.className;
    some.hidden = true;
    json.append(found.pre, some);
    var counts = {};
    points.forEach(function (p) { var k = KIND_ORDER.indexOf(p && p.kind) < 0 ? '' : p.kind; counts[k] = (counts[k] || 0) + 1; });
    var kinds = Object.keys(counts).sort(function (a, b) { return kindOrder(a || '~') - kindOrder(b || '~'); });
    var toggle = jsonToggle(view, json);
    var card = ui.card({
      label: '<span class="tkt-touch-points-title">' + esc(HEADING) + '</span>'
        + '<span class="tkt-touch-points-count">(' + points.length + ')<span class="tkt-touch-points-colon">:</span></span>',
      kind: 'tkt-card-touch-points',
      tabs: [[TAB + 'all', 'all']].concat(kinds.map(function (k) { return [TAB + (k || 'other'), k || 'other', counts[k]]; })),
      body: view,
    });
    card.addEventListener('tkt-tab', function (e) {
      var k = e.detail.tab.slice(TAB.length);
      view.querySelectorAll('.tkt-touch-points-section').forEach(function (s) { s.hidden = k !== 'all' && s.dataset.kind !== k; });
      // the json shows the records as written for all, else just that kind's
      found.pre.hidden = k !== 'all';
      some.hidden = k === 'all';
      if (k !== 'all') {
        some.textContent = JSON.stringify(points.filter(function (p) {
          return (KIND_ORDER.indexOf(p && p.kind) < 0 ? 'other' : p.kind) === k;
        }), null, 2);
      }
      var src = card.querySelector(':scope > .tkt-card-src');
      if (src) src.textContent = (k === 'all' ? found.pre : some).textContent;
    });
    card.id = 'touch-points';
    card.body.append(json);
    var anchor = document.getElementById('touch-points');
    if (anchor && anchor !== card) anchor.remove();
    found.nodes.forEach(function (n) { if (n.isConnected) n.remove(); });
    found.heading.remove();
    var short = document.createElement('a');
    short.id = 'touch';
    desc.after(short, card);
    if (ui.permalinks) ui.permalinks();
    var ctl = card.querySelector('.tkt-card-ctl');
    ctl.prepend(toggle);
    ['.tkt-fold', '.tkt-copy'].forEach(function (s) { var std = desc.querySelector(s); if (std) ctl.append(std.cloneNode(true)); });
    // the copy control copies the json the card shows, all of it or the selected kind's
    var src = document.createElement('div');
    src.className = 'tkt-card-src';
    src.hidden = true;
    src.textContent = found.pre.textContent;
    card.append(src);
    if (location.hash === '#touch' || location.hash === '#touch-points') card.scrollIntoView();
    if (location.hash === '#touch-points-json') toggle.click();
    if (location.hash.indexOf('#' + TAB) === 0) ui.tab(card, location.hash.slice(1));
    stylesheet(PLUGMAN + '/detail.css');
    stylesheet(BASE + '/touch-points.css');
    Promise.all([
      window.Jedison ? null : load(PLUGMAN + '/vendor/jedison/jedison.umd.js'),
      fetch(BASE + '/touch-points.schema.json').then(function (r) { return r.json(); }),
    ]).then(function (got) {
      var props = got[1].items.properties, names = {}, columns = {};
      // each kind's name, as the schema's description of kind gives them
      String(props.kind.description || '').split(/;\s*/).forEach(function (s) { names[s.split(' ')[0]] = s; });
      COLUMNS.forEach(function (c) { columns[c] = props[c]; });
      var sorted = points.slice().sort(byKind);
      props.kind.enum.concat(['']).forEach(function (k) {
        var rows = sorted.filter(function (p) { return k ? p.kind === k : props.kind.enum.indexOf(p.kind) < 0; });
        if (!rows.length) return;
        var part = document.createElement('div'), head = document.createElement('div'), box = document.createElement('div');
        part.className = 'tkt-touch-points-section';
        part.dataset.kind = k || 'other';
        var active = card.querySelector('.tkt-tab-active'), on = active ? active.dataset.tab.slice(TAB.length) : 'all';
        part.hidden = on !== 'all' && on !== part.dataset.kind;
        head.className = 'tkt-touch-points-kind';
        box.className = 'tkt-touch-points-group';
        box.points = rows;
        head.textContent = (k ? names[k] || k : 'Other') + ' (' + rows.length + ')';
        part.append(head, box);
        view.append(part);
        new window.Jedison.Create({
          container: box,
          theme: new window.Jedison.Theme(),
          schema: { type: 'array', format: 'table-object', 'x-format': 'table-object', items: { type: 'object', properties: columns } },
          data: rows.map(function (p) { var r = {}; COLUMNS.forEach(function (c) { r[c] = p[c] || ''; }); return r; }),
          readOnly: true,
        });
      });
      plain(view);
      // jedison draws again once it is ready, so each drawing is made plain in turn
      new MutationObserver(function () { plain(view); }).observe(view, { childList: true, subtree: true });
    }).catch(function () {
      if (toggle.getAttribute('aria-pressed') !== 'true') toggle.click();
    });
  }

  // for planner's other pages, as symbolist draws its one point
  window.tkt = window.tkt || {};
  window.tkt.touchPoints = { chip: touchPointChip, jsonToggle: jsonToggle, legacy: LEGACY };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', draw); else draw();
  if (document.readyState === 'complete') jump(); else window.addEventListener('load', jump);
})();
