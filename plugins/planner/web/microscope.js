// a ticket's microscope_data field: its json records drawn read-only by Jedison, by kind, with a toggle back to the json
(function () {
  var script = document.currentScript;
  var BASE = script ? script.src.replace(/\/microscope\.js(\?.*)?$/, '') : '/ext/tkt/plugin/planner';
  var PLUGMAN = BASE.replace(/\/planner$/, '/plugman');
  var HEADING = 'Microscope', loaded = {};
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

  // the ticket a page is about, by its urn mark or its tktview path
  function pageCode() {
    var mark = document.querySelector('meta[name="tkt-urn"]'), m = mark && /^urn:tkt:ticket:([0-9a-f]+)/i.exec(mark.content);
    return m ? m[1].toLowerCase() : (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1];
  }

  // a ticket's records, from its microscope_data field; none when it is empty or not a json list
  function points(code) {
    var ui = window.tktUi;
    if (!code || !ui || !ui.ticketFields) return Promise.resolve(null);
    return ui.ticketFields(code, ['microscope_data']).then(function (got) {
      var list = JSON.parse(got.row.microscope_data || 'null');
      return Array.isArray(list) && list.length ? list : null;
    }).catch(function () { return null; });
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

  // a point's chip: its kind first unless opts.kind is false, then its urn chip, site and confidence dot
  function pointChip(point, opts) {
    var u = where(point), ref = window.tkt && window.tkt.ref;
    if (!u || !ref || !ref.urnChip) return Promise.resolve(null);
    return ref.urnChip(u).then(function (c) {
      var chip = document.createElement('span'), dot = document.createElement('span'), conf = point.confidence || 'unknown';
      chip.className = 'tkt-microscope-point-chip tkt-microscope-point-' + conf;
      dot.className = 'tkt-microscope-point-dot';
      chip.append(c);
      var sym = window.tkt.symbolist;
      if (point.site) {
        var site = document.createElement(sym ? 'a' : 'span');
        site.className = 'tkt-microscope-point-site';
        site.textContent = point.site;
        var drawn = sym && sym.graph && sym.graph(point);
        if (drawn) {
          site.href = drawn;
          site.title = 'Call graph around ' + point.site;
        } else if (sym) {
          site.href = ref.href(sym.page);
          site.addEventListener('click', function (e) { e.preventDefault(); sym.post(point); });
        }
        var box = document.createElement('span');
        box.className = 'tkt-microscope-point-site-box';
        box.append(site);
        chip.append(box);
      }
      chip.append(dot);
      if (point.note) {
        var note = document.createElement('span');
        note.className = 'tkt-microscope-value tkt-microscope-point-note';
        note.textContent = note.title = String(point.note);
        chip.append(note);
      }
      var kind = (opts || {}).kind === false ? '' : String(point.kind || '');
      if (kind) {
        var tag = document.createElement('span');
        tag.className = 'tkt-microscope-point-kind';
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
      var text = document.createElement('span'), box = field.closest('.tkt-microscope-group');
      var m = /^#\/(\d+)\/at$/.exec(field.dataset.path || ''), point = m && box && box.points[+m[1]];
      text.className = 'tkt-microscope-value';
      text.textContent = control.value;
      control.replaceWith(text);
      if (point) pointChip(point).then(function (c) { if (c) text.replaceChildren(c); });
    });
  }

  var TAB = 'microscope-', KIND_ORDER = ['change', 'caller', 'contract', 'deploy', 'test', 'doc', 'reference'];

  function kindOrder(k) { var i = KIND_ORDER.indexOf(k); return i < 0 ? KIND_ORDER.length : i; }

  function esc(s) { var d = document.createElement('span'); d.textContent = s; return d.innerHTML; }

  // a lit icon button that swaps the drawn view for the json, as the console's markdown switch does
  function jsonToggle(view, json) {
    var b = window.tktUi.iconButton('json', 'Show the json', location.pathname + location.search + '#microscope-json');
    b.classList.add('tkt-microscope-toggle');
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

  // a trash button that empties the ticket's field once confirmed, as a comment's delete asks, then takes its card off the page
  function deleteButton(card, code) {
    var ui = window.tktUi, b = ui.iconButton('trash', 'Delete ' + HEADING);
    var urn = String(new window.tkt.urn.Urn('ticket', code, null, { field: 'microscope_data' }));
    b.classList.add('tkt-microscope-delete');
    b.addEventListener('click', function (e) {
      e.preventDefault();
      ui.actionman.ready('ui.run').then(function (m) {
        return m.callback(urn, { name: 'delete', label: 'Delete', what: 'the microscope' }, b, e);
      }).then(function (ok) { if (ok) card.remove(); });
    });
    return b;
  }

  // what the card's view needs, asked for once and as early as the page has a section
  var needs = null;
  function preload() {
    if (!needs) {
      stylesheet(PLUGMAN + '/detail.css');
      stylesheet(BASE + '/microscope.css');
      needs = Promise.all([
        window.Jedison ? null : load(PLUGMAN + '/vendor/jedison/jedison.umd.js'),
        fetch(BASE + '/microscope.schema.json').then(function (r) { return r.json(); }),
      ]);
    }
    return needs;
  }

  // the ticket's field drawn as its own card after the description, with a View tab and a JSON tab
  function draw(root, code) {
    root = root && root.querySelector ? root : document;
    points(code).then(function (list) { if (list) build(root, list, code); });
  }

  function build(root, points, code) {
    var page = root === document;
    var desc = root.querySelector('.tkt-card-rsrc'), ui = window.tktUi;
    if (!desc || !ui || !ui.card || root.querySelector('.tkt-card-microscope')) return;
    if (ui.cardKinds) ui.cardKinds['tkt-card-microscope'] = [null, HEADING + ': where this ticket meets files, config, pages and other tickets'];
    // a record written before the keywords holds its kind by index, read here as planner's library reads it
    points = points.map(function (p) { return p && LEGACY[p.kind] ? Object.assign({}, p, { kind: LEGACY[p.kind] }) : p; });
    var view = document.createElement('div'), json = document.createElement('div');
    view.className = 'tkt-jedison-form tkt-microscope';
    json.className = 'tkt-microscope-json';
    json.hidden = true;
    var all = document.createElement('pre'), some = document.createElement('pre');
    all.textContent = JSON.stringify(points, null, 2);
    some.hidden = true;
    json.append(all, some);
    var counts = {};
    points.forEach(function (p) { var k = KIND_ORDER.indexOf(p && p.kind) < 0 ? '' : p.kind; counts[k] = (counts[k] || 0) + 1; });
    var kinds = Object.keys(counts).sort(function (a, b) { return kindOrder(a || '~') - kindOrder(b || '~'); });
    var toggle = jsonToggle(view, json);
    var card = ui.card({
      label: '<svg class="tkt-card-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        + 'stroke-linejoin="round" aria-hidden="true"><path d="M8 9h8"/><path d="M8 13h6"/><path d="M13.5 18h-.5l-5 3v-3h-2a3 3 0 0 1 -3 -3v-8a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v4.5"/>'
        + '<path d="M14 21v-4a2 2 0 1 1 4 0v4"/><path d="M14 19h4"/><path d="M21 15v6"/></svg>'
        + HEADING + '<span class="tkt-card-meta tkt-microscope-by"></span>'
        + '<span class="tkt-microscope-count">(' + points.length + ')<span class="tkt-microscope-colon">:</span></span>',
      kind: 'tkt-card-vbody tkt-card-field-magic tkt-card-microscope',
      tabs: [[TAB + 'all', 'all']].concat(kinds.map(function (k) { return [TAB + (k || 'other'), k || 'other', counts[k]]; })),
      body: view,
    });
    card.addEventListener('tkt-tab', function (e) {
      var k = e.detail.tab.slice(TAB.length);
      view.querySelectorAll('.tkt-microscope-section').forEach(function (s) { s.hidden = k !== 'all' && s.dataset.kind !== k; });
      // the json shows the records as written for all, else just that kind's
      all.hidden = k !== 'all';
      some.hidden = k === 'all';
      if (k !== 'all') {
        some.textContent = JSON.stringify(points.filter(function (p) {
          return (KIND_ORDER.indexOf(p && p.kind) < 0 ? 'other' : p.kind) === k;
        }), null, 2);
      }
      var src = card.querySelector(':scope > .tkt-card-src');
      if (src) src.textContent = (k === 'all' ? all : some).textContent;
    });
    card.id = 'microscope';
    if (page && window.tktJobCard) window.tktJobCard(card, 'ticket-microscope', HEADING + ': where this ticket meets files, config, pages and other tickets');
    // its author as a comment card's is: the tool in a bot-shaped chip led by its plugin's chip, with its own icon
    var by = card.querySelector('.tkt-microscope-by');
    if (by && ui.bot) {
      var chip = ui.bot({ nick: 'microscope', plugin: 'planner' }), icon = chip.querySelector('.tkt-bot-icon');
      chip.classList.add('tkt-microscope-tool');
      chip.title = HEADING + ', written by the planner tool microscope';
      if (icon) icon.replaceWith(ui.icon('wand'));
      by.append(chip);
    }
    var rhs = card.querySelector(':scope > .tkt-card-label > .tkt-bar-rhs > .tkt-bar-frhs');
    if (by && rhs) rhs.prepend(by);
    card.body.append(json);
    desc.after(card);
    if (ui.permalinks) ui.permalinks();
    var ctl = ui.cardBar(card.querySelector(':scope > .tkt-card-label')).frhs;
    ctl.prepend(toggle);
    ['.tkt-fold', '.tkt-copy'].forEach(function (s) { var std = desc.querySelector(s); if (std) ctl.append(std.cloneNode(true)); });
    if (ui.actionman && window.tkt.urn) ctl.append(deleteButton(card, code));
    // the copy control copies the json the card shows, all of it or the selected kind's
    var src = document.createElement('div');
    src.className = 'tkt-card-src';
    src.hidden = true;
    src.textContent = all.textContent;
    card.append(src);
    if (page && (location.hash === '#microscope')) card.scrollIntoView();
    if (page && location.hash === '#microscope-json') toggle.click();
    if (page && location.hash.indexOf('#' + TAB) === 0) ui.tab(card, location.hash.slice(1));
    // the view holds about the height of its rows until they are drawn, so the page below it does not jump
    view.style.minHeight = (points.length * 28 + kinds.length * 26) + 'px';
    preload().then(function (got) {
      view.style.minHeight = '';
      var props = got[1].items.properties, names = {}, columns = {};
      // each kind's name, as the schema's description of kind gives them
      String(props.kind.description || '').split(/;\s*/).forEach(function (s) { names[s.split(' ')[0]] = s; });
      COLUMNS.forEach(function (c) { columns[c] = props[c]; });
      var sorted = points.slice().sort(byKind);
      props.kind.enum.concat(['']).forEach(function (k) {
        var rows = sorted.filter(function (p) { return k ? p.kind === k : props.kind.enum.indexOf(p.kind) < 0; });
        if (!rows.length) return;
        var part = document.createElement('div'), head = document.createElement('div'), box = document.createElement('div');
        part.className = 'tkt-microscope-section';
        part.dataset.kind = k || 'other';
        var active = card.querySelector('.tkt-tab-active'), on = active ? active.dataset.tab.slice(TAB.length) : 'all';
        part.hidden = on !== 'all' && on !== part.dataset.kind;
        head.className = 'tkt-microscope-kind';
        box.className = 'tkt-microscope-group';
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
    }).catch(function (e) {
      if (window.console) console.warn('microscope: drawn as json', e);
      view.style.minHeight = '';
      if (toggle.getAttribute('aria-pressed') !== 'true') toggle.click();
    });
  }

  // for planner's other pages, as symbolist draws its one point
  window.tkt = window.tkt || {};
  window.tkt.microscope = { chip: pointChip, jsonToggle: jsonToggle, legacy: LEGACY };

  function start() {
    // the skin's scripts may come after this one; the card waits for the ui's
    if (!(window.tktUi && window.tktUi.ticketFields) && document.readyState !== 'complete') { window.addEventListener('load', start, { once: true }); return; }
    var code = pageCode();
    if (code) draw(document, code);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // the submenu's Microscope goes to the card when the ticket has one, whose own run icon runs it again; a click from code, as that icon's, still runs it
  document.addEventListener('click', function (e) {
    var b = e.isTrusted && e.target.closest && e.target.closest('.tkt-submenu-job.tkt-job-ticket-microscope'), card = b && document.getElementById('microscope');
    if (!card) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    history.replaceState(null, '', location.pathname + location.search + '#microscope');
    card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, true);
  // cards drawn elsewhere on the page, as the ticket preview draws a ticket's, get theirs too
  document.addEventListener('tkt-cards', function (e) { draw(e.detail.root, e.detail.ticket); });
})();
