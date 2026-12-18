// a target from the data api as a chip: its play button unless it is parametric, its name, and its favorite, source and docs buttons, the docs under it
function mkTarget(t) {
  var ui = window.tktUi, item = document.createElement('div'), chip = document.createElement('span'), lhs = document.createElement('span');
  var kind = document.createElement('span'), label = document.createElement('code'), fav = document.createElement('button'), cut = t.name.lastIndexOf('/');
  item.className = 'tkt-mk-target tkt-newspaper-item';
  item.dataset.mkHome = t.group;
  item.dataset.mkLine = t.line || 0;
  chip.className = 'tkt-wgt tkt-action-chip tkt-mk-chip tkt-no-ref';
  lhs.className = 'tkt-wgt-lhs';
  if (!t.parametric) {
    var play = ui.iconButton('player-play', 'Run: make ' + t.name);
    play.replaceChildren(ui.icon('player-play', 'services'));
    play.classList.add('tkt-action-run', 'tkt-mk-play');
    play.dataset.mkRun = t.name;
    lhs.append(play);
  }
  kind.className = 'tkt-mk-kind';
  kind.title = 'make target';
  kind.append(ui.icon('hexagon-letter-m', 'project'));
  label.className = 'tkt-wgt-label';
  label.title = t.name + '\n' + (t.prereqs.length ? 'Needs:\n' + t.prereqs.join('\n') : 'No prerequisites');
  // a path's folders stand apart from its file name, which a narrow column keeps whole
  if (cut < 0) label.textContent = t.name;
  else label.append(Object.assign(document.createElement('span'), { className: 'tkt-mk-dir', textContent: t.name.slice(0, cut + 1) }), Object.assign(document.createElement('span'), { className: 'tkt-mk-leaf', textContent: t.name.slice(cut + 1) }));
  fav.type = 'button';
  fav.className = 'tkt-mk-fav';
  fav.dataset.mkFav = t.name;
  fav.setAttribute('aria-pressed', String(!!t.favorite));
  fav.title = t.favorite ? 'Unfavorite' : 'Favorite';
  fav.append(ui.icon(t.favorite ? 'heart-filled' : 'heart', 'project'));
  lhs.append(kind, label, fav);
  if (t.href) {
    var src = ui.iconButton('file-code', 'View source, line ' + t.line, t.href);
    src.classList.add('tkt-mk-src');
    lhs.append(src);
  }
  chip.append(lhs);
  item.append(chip);
  if (t.docs) {
    var docs = document.createElement('button'), doc = document.createElement('p');
    docs.type = 'button';
    docs.className = 'tkt-mk-docs';
    docs.title = 'Show Docs';
    docs.setAttribute('aria-expanded', 'false');
    docs.append(ui.icon('info-circle'));
    doc.className = 'tkt-mk-doc';
    doc.hidden = true;
    doc.textContent = t.docs;
    lhs.append(docs);
    item.append(doc);
  }
  return item;
}
// the page's data drawn into its box: the Makefile's chip, then each group in order, an empty one there but hidden so a favorite can move into it
function mkDraw(root, d) {
  var ui = window.tktUi, head = document.createElement('p'), out = [head];
  head.className = 'tkt-mk-head';
  if (d.makefile) {
    var src = document.createElement('span');
    src.className = 'tkt-src-chip';
    src.dataset.src = JSON.stringify(d.makefile);
    head.append(src);
  }
  if (d.error) out.push(Object.assign(document.createElement('pre'), { className: 'tkt-mk-error', textContent: d.error }));
  (d.groups || []).forEach(function (g) {
    var box = document.createElement('section'), list = document.createElement('div');
    var mine = d.targets.filter(function (t) { return (t.favorite ? 'favorites' : t.group) === g.key; });
    box.className = 'tkt-mk-group tkt-newspaper-group';
    box.dataset.mkGroup = g.key;
    box.hidden = !mine.length;
    list.className = 'tkt-mk-targets';
    list.append.apply(list, mine.map(mkTarget));
    box.append(Object.assign(document.createElement('h4'), { className: 'tkt-mk-group-head tkt-newspaper-head', textContent: g.label }), list);
    out.push(box);
  });
  root.replaceChildren.apply(root, out);
  if (ui.srcChips) ui.srcChips();
  root.dispatchEvent(new CustomEvent('tkt-mk-drawn', { bubbles: true }));
}
// each box not yet drawn asks the data api for its page's json; the page's own and, later, one a tab's panel brings in
function mkLoad() {
  [].forEach.call(document.querySelectorAll('.tkt-mk[data-mk-api]:not([data-mk-asked])'), function (root) {
    root.dataset.mkAsked = '1';
    fetch(root.dataset.mkApi + '?format=json', { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (d) { mkDraw(root, d); }, function (e) { mkDraw(root, { error: 'The targets did not load: ' + e.message }); });
  });
}
document.addEventListener('tkt-panel', mkLoad);
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mkLoad); else mkLoad();

document.addEventListener('click', function (e) {
  var run = e.target.closest && e.target.closest('[data-mk-run]');
  if (run) {
    var jobs = window.tktActions, target = run.dataset.mkRun, ui = window.tktUi;
    e.preventDefault();
    if (!jobs || !jobs.start) { if (ui && ui.toast) ui.toast('make needs the jobs plugin', 'danger'); return; }
    run.disabled = true;
    jobs.start('make', { label: 'make ' + target, ctx: { target: target } }).catch(function () {}).then(function () { run.disabled = false; });
    return;
  }
  var fav = e.target.closest && e.target.closest('[data-mk-fav]');
  if (fav) {
    e.preventDefault();
    favorite(fav, fav.getAttribute('aria-pressed') !== 'true');
    return;
  }
  var b = e.target.closest && e.target.closest('.tkt-mk-docs');
  if (b) {
    var doc = b.closest('.tkt-mk-target').querySelector('.tkt-mk-doc'), open = doc.hidden;
    doc.hidden = !open;
    b.setAttribute('aria-expanded', String(open));
    b.title = open ? 'Hide Docs' : 'Show Docs';
  }
});

// the newspaper lamp on the far right of the card's label, over every list of chips in the card's tabs
function mkLamps() {
  var ui = window.tktUi, at = document.querySelector('.tkt-tab-panel[data-tab=makefile], .tkt-mk');
  var card = at && at.closest('.tkt-card'), label = card && card.querySelector(':scope > .tkt-card-label');
  if (!ui || !ui.newspaperToggle || !label || label.querySelector('.tkt-newspaper-toggle')) return;
  var lamps = ui.newspaperToggle({ key: 'tkt-project-view', lists: function () { return card.querySelectorAll('.tkt-mk-targets'); } });
  ui.cardBar(label).frhs.prepend(lamps);
  // a tab's list may be drawn after the lamp: the Makefile's when its panel loads, the tools when their actions come
  card.addEventListener('tkt-panel', lamps.apply);
  card.addEventListener('tkt-mk-drawn', lamps.apply);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mkLamps); else mkLamps();

// a target marked favorite or not in the tracker, moved between the favorites and its own group, each kept in the Makefile's order
function favorite(btn, on) {
  var root = btn.closest('[data-mk-api]'), api = root.dataset.mkApi, row = btn.closest('.tkt-mk-target'), ui = window.tktUi;
  btn.disabled = true;
  fetch(api + '/favorite', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target: btn.dataset.mkFav, on: on }) })
    .then(function (r) { if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.error || r.status + ' ' + r.statusText); }); })
    .then(function () {
      var icon = btn.querySelector('.tkt-ui-icon');
      btn.setAttribute('aria-pressed', String(on));
      btn.title = on ? 'Unfavorite' : 'Favorite';
      icon.style.setProperty('--tkt-icon', icon.style.getPropertyValue('--tkt-icon').replace(/heart(-filled)?\.svg/, on ? 'heart-filled.svg' : 'heart.svg'));
      var list = root.querySelector('[data-mk-group="' + (on ? 'favorites' : row.dataset.mkHome) + '"] > .tkt-mk-targets'), line = +row.dataset.mkLine || Infinity;
      // a chip standing outside the groups, as in a dboard's pane of favorites, goes once it is no favorite
      if (!list) {
        var gone = row.closest('tr') || row, from = gone.parentNode;
        if (on) return;
        gone.remove();
        from.dispatchEvent(new CustomEvent('tkt-mk-gone', { bubbles: true, detail: { all: row.dataset.mkAll } }));
        return;
      }
      var next = [].filter.call(list.children, function (r) { return (+r.dataset.mkLine || Infinity) > line; })[0];
      list.insertBefore(row, next || null);
      root.querySelectorAll('.tkt-mk-group').forEach(function (g) { g.hidden = !g.querySelector('.tkt-mk-target'); });
    })
    .catch(function (err) { if (ui && ui.toast) ui.toast('favorite: ' + err.message, 'danger'); })
    .then(function () { btn.disabled = false; });
}
