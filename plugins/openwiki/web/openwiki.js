// the card's graph button shows or hides the graph, its canvas and any minimap window it floats in, leaving its pages and reader, its lamp lit while it shows
(function () {
  var box = document.querySelector('.tkt-openwiki-viz'), graph = document.querySelector('.tkt-openwiki-graph');
  if (!box || !graph) return;
  graph.addEventListener('click', function () {
    var g = box.tktGraph, on = box.classList.contains('tkt-openwiki-nograph');
    box.classList.toggle('tkt-openwiki-nograph', !on);
    g.canvas.hidden = !on;
    if (g.float && g.float.el) g.float.el.style.display = on ? '' : 'none';
    graph.classList.toggle('tkt-on', on);
    graph.querySelector('svg').style.color = on ? 'var(--tkt-logo-lamp)' : '';
    graph.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
})();
// the MCP tab's browser, opened at openwiki's server once the skin's ui.js is there
window.addEventListener('load', function () {
  var slot = document.querySelector('.tkt-openwiki-mcp');
  if (slot && window.tkt && window.tkt.mcp) window.tkt.mcp.browser({ into: slot, nav: slot.dataset.nav, prefix: slot.dataset.prefix });
});

// the submenu's run button, Step or Provision, goes into the handle's dropdown once the skin has drawn the handle; then the main card becomes the page's spa, its header in the submenu
window.addEventListener('load', function () {
  var bar = document.querySelector('.container > .submenu'), menu = bar && bar.querySelector('.tkt-bar-handle .tkt-submenu-group-menu');
  if (menu) bar.querySelectorAll('.tkt-bar-lhs > .tkt-openwiki-run').forEach(function (b) {
    b.classList.remove('tkt-submenu-own');
    b.classList.add('tkt-submenu-link');
    menu.append(b);
  });
  var card = document.querySelector('.tkt-card-openwiki-viz'), ui = window.tkt && window.tkt.ui;
  if (card && ui && ui.spa) ui.spa(card);
});

// the visualizer's pages pane as the wiki's table of contents: a chapter per folder, headed by its index page, its pages and folders under it
(function () {
  var box = document.querySelector('.tkt-openwiki-viz');
  if (!box) return;
  function make(tag, cls) { var e = document.createElement(tag); e.className = cls; return e; }
  function entry(g, n, cls, type) {
    var a = g.item(n, 'tkt-graph-page' + (cls ? ' ' + cls : ''), 'toc'), dot = make('span', 'tkt-graph-swatch');
    if (window.tkt && window.tkt.urn) window.tkt.urn.mark(a, 'openwiki', n.id, false);
    dot.style.background = g.colors[type || n.type] || g.colorOf(n);
    dot.title = type || n.type;
    // the swatch leads the chip itself, so the newspaper flow never breaks a line between them
    (a.querySelector(':scope > .tkt-ref-chip') || a).prepend(dot);
    return a;
  }
  // a page as its urn's compact chip, unlinked, as a click on it reads it here; named by its own title where that is known
  function pageChip(id, title) {
    var c = window.tkt.ref.chip(String(new window.tkt.urn.Urn('openwiki', id)), 'compact', { home: false }), leaf = title && c.querySelector(':scope > .tkt-ref-leaf');
    if (leaf) {
      c.classList.add('tkt-openwiki-chip');
      leaf.textContent = title;
    }
    return c;
  }
  // the pages in the contents and in the reader's lists are their chips
  function tocChip(g) {
    var own = g.chip, ref = window.tkt && window.tkt.ref;
    if (!ref || !ref.chip || g.chip && g.chip.openwiki) return;
    g.chip = function (n, where) {
      var c = own && own(n, where);
      return c || (where !== 'toc' && where !== 'line') ? c : pageChip(n.id, n.title);
    };
    g.chip.openwiki = true;
  }
  // a page the wiki names but has not got, its chip a dull red one that says so
  function ngyChip(id) {
    var c = pageChip(id);
    c.classList.add('tkt-openwiki-ngy');
    c.title = 'NGY: Not generated yet';
    return c;
  }
  // what an href in a page's body names: a page of the wiki, one it has not got yet, a page of the tracker's wiki or a ticket; null for any other
  function linked(g, from, href) {
    var Urn = window.tkt.urn.Urn, m = /^\/(?:wiki\?name|w\?id)=([^&#]+)/.exec(href || ''), path;
    try {
      if (m) return { urn: String(new Urn('wiki', decodeURIComponent(m[1]))) };
      if (/^[0-9a-f]{10,40}$/i.test(href || '')) return { urn: String(new Urn('ticket', href.toLowerCase())) };
      if (!href || /^([a-z][a-z0-9+.-]*:|[#/])/i.test(href)) return null;
      path = decodeURIComponent(new URL(href, 'http://wiki/' + from).pathname.slice(1).replace(/\/$/, '/index'));
    } catch (e) { return null; }
    if (g.nodeById.has(path.replace(/\.md$/, ''))) return { id: path.replace(/\.md$/, '') };
    // a markdown file the wiki has not got, but for the seed's folders, which only a run's working copy holds
    return /\.md$/.test(path) && !/^tkt_(wiki|tickets)\//.test(path) ? { id: path.replace(/\.md$/, ''), ngy: true } : null;
  }
  // the links in the body read that name a page or a tracker resource become its chip, the link's text its tip
  function bodyChips(g, from) {
    var body = g.reader.querySelector('.tkt-graph-body');
    if (!body || !window.tkt || !window.tkt.ref || !window.tkt.ref.chip) return;
    noteFixes(body, from.replace(/\.md$/, ''));
    body.querySelectorAll('a[href]:not(.tkt-ref-chip a)').forEach(function (a) {
      var to = linked(g, from, a.getAttribute('href'));
      if (!to) return;
      var box = make('span', 'tkt-openwiki-link'), text = a.textContent.trim();
      if (to.urn) box.append(window.tkt.ref.chip(to.urn, 'compact'));
      else if (to.ngy) box.append(ngyChip(to.id), updateButton(to.id));
      else { box.dataset.id = to.id; box.append(pageChip(to.id, text || g.nodeById.get(to.id).title)); }
      if (text && !to.ngy) box.title = text;
      a.replaceWith(box);
    });
    // a ticket linked by its bare id, as the markdown leaves it: its id in brackets, as text
    var walk = document.createTreeWalker(body, NodeFilter.SHOW_TEXT), texts = [], t;
    while ((t = walk.nextNode())) if (/\[[0-9a-f]{10,40}\]/i.test(t.data) && !t.parentElement.closest('code, pre, .tkt-ref-chip')) texts.push(t);
    texts.forEach(function (t) {
      var parts = t.data.split(/\[([0-9a-f]{10,40})\]/i), out = document.createDocumentFragment();
      parts.forEach(function (p, i) {
        if (i % 2 === 0) { if (p) out.append(p); return; }
        var box = make('span', 'tkt-openwiki-link');
        box.append(window.tkt.ref.chip(String(new window.tkt.urn.Urn('ticket', p.toLowerCase())), 'compact'));
        out.append(box);
      });
      t.replaceWith(out);
    });
  }
  // the play button that runs Page: Update on a page: its repair when it holds notes, else the step that plans it
  function updateButton(id) {
    var b = make('button', 'tkt-ui-iconbtn tkt-openwiki-update'), urn = String(new window.tkt.urn.Urn('openwiki', id));
    b.type = 'button';
    b.title = 'Page: Update';
    b.setAttribute('aria-label', 'Page: Update');
    b.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4v16l13 -8z"/></svg>';
    b.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      window.tkt.ui.actionman.ready('openwiki.update').then(function (m) { return m.callback(urn, { name: 'openwiki.update', label: 'Page: Update' }, null); });
    });
    return b;
  }
  // each note openwiki left in the page read, shown as its text by the markdown, becomes a dull red mark with Page: Update beside it
  function noteFixes(body, from) {
    var walk = document.createTreeWalker(body, NodeFilter.SHOW_TEXT), nodes = [], text = '', t;
    while ((t = walk.nextNode())) { nodes.push({ node: t, at: text.length }); text += t.data; }
    var re = /<!--\s*openwiki:\s*([\s\S]*?)\s*-->/g, found = [], m;
    while ((m = re.exec(text))) found.push({ start: m.index, end: m.index + m[0].length, said: m[1] });
    function spot(i, end) {
      for (var k = nodes.length - 1; k >= 0; k--) if (nodes[k].at < i || (!end && nodes[k].at === i)) return [nodes[k].node, i - nodes[k].at];
      return [nodes[0].node, 0];
    }
    found.reverse().forEach(function (f) {
      var r = document.createRange(), a = spot(f.start), z = spot(f.end, true);
      r.setStart(a[0], a[1]);
      r.setEnd(z[0], z[1]);
      r.deleteContents();
      var mark = make('span', 'tkt-openwiki-note'), what = make('span', 'tkt-openwiki-note-what');
      what.textContent = (/^([a-z][a-z ]*?)(?= \[| and |$)/.exec(f.said) || [, 'openwiki note'])[1];
      what.title = f.said;
      mark.append(what, updateButton(from));
      r.insertNode(mark);
    });
  }
  // the pages a step's plan names that the wiki has not got are their dull red chips
  function gapChips(root) {
    if (!window.tkt || !window.tkt.ref || !window.tkt.ref.chip) return;
    (root || document).querySelectorAll('.tkt-openwiki-gap[data-id]:not(.tkt-openwiki-gap-chipped)').forEach(function (s) {
      s.classList.add('tkt-openwiki-gap-chipped');
      s.replaceChildren(ngyChip(s.dataset.id));
      s.removeAttribute('title');
    });
  }
  window.addEventListener('load', function () { gapChips(); });
  document.addEventListener('tkt-openwiki:steps', function () { gapChips(); });
  box.addEventListener('tkt-graph:read', function (e) {
    var g = e.detail.graph, n = e.detail.node, body = g.reader.querySelector('.tkt-graph-body');
    if (!body) return;
    bodyChips(g, n.id);
    // the body's markdown lands after the read, so its links and notes are taken once it comes
    new MutationObserver(function (records, seen) {
      if (g.readerId !== n.id || !body.isConnected) return seen.disconnect();
      if (body.firstElementChild) { seen.disconnect(); bodyChips(g, n.id); }
    }).observe(body, { childList: true });
  });
  function toc(g) {
    var heads = {}, pages = {}, under = {};
    tocChip(g);
    g.graph.nodes.forEach(function (n) {
      var parts = n.id.split('/'), leaf = parts.pop(), dir = parts.join('/');
      if (leaf === 'index') heads[dir] = n;
      else (pages[dir] = pages[dir] || []).push(n);
      for (; dir; dir = up) {
        var up = dir.split('/').slice(0, -1).join('/');
        under[up] = under[up] || [];
        if (under[up].indexOf(dir) < 0) under[up].push(dir);
      }
    });
    // the type most of a chapter's pages have, its nested chapters' pages counted when it has none of its own
    function kind(dir) {
      var held = pages[dir] || [].concat.apply([], (under[dir] || []).map(function (d) { return pages[d] || []; })), count = {};
      held.forEach(function (n) { count[n.type] = (count[n.type] || 0) + 1; });
      return Object.keys(count).sort(function (a, b) { return count[b] - count[a]; })[0];
    }
    function chapter(dir, nested) {
      var c = make('section', 'tkt-openwiki-toc-chapter tkt-newspaper-group'), head = heads[dir];
      if (head) c.append(entry(g, head, 'tkt-openwiki-toc-head tkt-newspaper-head', kind(dir)));
      else c.append(Object.assign(make('span', 'tkt-openwiki-toc-head tkt-newspaper-head'), { textContent: dir.split('/').pop() }));
      (pages[dir] || []).sort(function (a, b) { return a.title.localeCompare(b.title); }).forEach(function (n) {
        var a = entry(g, n);
        a.classList.add('tkt-newspaper-item');
        c.append(a);
      });
      if (nested) (under[dir] || []).sort().forEach(function (d) { c.append(chapter(d, true)); });
      return c;
    }
    var list = make('div', 'tkt-openwiki-toc');
    if (heads[''] || pages['']) list.append(chapter('', false));
    (under[''] || []).sort().forEach(function (d) { list.append(chapter(d, true)); });
    g.pages.replaceChildren(list);
    if (views) views.apply();
  }
  // the contents as a list or in newspaper columns, by a lamp among the card's controls, lit until it is put out
  var ui = window.tktUi, ctl = document.querySelector('.tkt-openwiki-ctl');
  var views = ui && ui.newspaperToggle && ui.newspaperToggle({ key: 'tkt-openwiki-toc-view', on: true, lists: function () { return box.querySelectorAll('.tkt-openwiki-toc'); } });
  if (views && ctl) ctl.prepend(views);
  box.addEventListener('tkt-graph:sidebar', function (e) { toc(e.detail.graph); });
  // the floated minimap and the contents' lamp show only while the visualizer's tab is open, the minimap keeping whether it floats
  function minimapHere() {
    var g = box.tktGraph, panel = box.closest('.tkt-tab-panel');
    if (g && g.float && g.float.el) g.float.el.style.display = panel && panel.hidden || box.classList.contains('tkt-openwiki-nograph') ? 'none' : '';
    if (views) views.hidden = !!(panel && panel.hidden);
  }
  document.addEventListener('tkt-tab', minimapHere);
  // the graph itself, built into the tab's box in rows, its panes shared as contents, graph and reader, the contents a drawer; it starts floated as a minimap
  window.addEventListener('load', function () {
    window.tkt.ui.graph.into(box, { src: box.dataset.src, layout: 'horizontal', panes: [2, 5, 3], pagesDrawer: { rest: 56, open: 0.6, start: 0.75 }, minimap: 'on' }).then(function (g) {
      box.tktGraph = g;
      minimapHere();
      var asked = box.dataset.page, read = function () { g.focus(asked); };
      if (asked && g.nodeById.size) read();
      else if (asked) box.addEventListener('tkt-graph:loaded', function () { setTimeout(read); }, { once: true });
    });
  });
  // the page read is the page's resource: its urn the subtitle's, its address the urn's own, and the submenu its actions
  box.addEventListener('tkt-graph:select', function (e) {
    var tkt = window.tkt, n = e.detail && e.detail.node;
    if (!n || !tkt || !tkt.urn) return;
    var urn = String(new tkt.urn.Urn('openwiki', n.id));
    if (box.getAttribute('data-tkt-subtitle-urn') === urn) return;
    box.dataset.page = n.id;
    box.setAttribute('data-tkt-subtitle-urn', urn);
    var to = tkt.ref && tkt.ref.href(urn);
    if (to) history.replaceState(history.state, '', tkt.route(to));
    if (tkt.ui && tkt.ui.submenuActions) tkt.ui.submenuActions();
  });
})();

// a step's page link shows the visualizer tab and reads that page there
document.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('.tkt-openwiki-page'), box = document.querySelector('.tkt-openwiki-viz');
  if (!a || !box || !box.tktGraph) return;
  e.preventDefault();
  window.tktUi.tab(box, 'viz');
  box.tktGraph.focus(a.dataset.id);
});

// a step's page-list toggle shows or hides the pages under its count
function tktOpenwikiList(b, on) {
  b.setAttribute('aria-expanded', on ? 'true' : 'false');
  b.title = on ? 'Hide Page-List' : 'Show Page-List';
  b.closest('.tkt-openwiki-mapped').querySelector('.tkt-openwiki-pages').hidden = !on;
}
document.addEventListener('click', function (e) {
  var b = e.target.closest && e.target.closest('.tkt-openwiki-listbtn');
  if (b) tktOpenwikiList(b, b.getAttribute('aria-expanded') !== 'true');
});

// a step's prompt toggle shows or hides the row beneath it that holds its focus
function tktOpenwikiPrompt(b, on) {
  var tr = b.closest('tr'), row = tr.parentNode.querySelector('tr.tkt-openwiki-prompt[data-for="' + tr.dataset.step + '"]');
  b.setAttribute('aria-expanded', on ? 'true' : 'false');
  b.title = on ? 'Hide Prompt' : 'View Prompt';
  if (row) row.hidden = !on;
}
document.addEventListener('click', function (e) {
  var b = e.target.closest && e.target.closest('.tkt-openwiki-promptbtn');
  if (b) tktOpenwikiPrompt(b, b.getAttribute('aria-expanded') !== 'true');
});

(function () {
  var live = document.querySelector('.tkt-openwiki-live'), slot = document.querySelector('.tkt-openwiki-held-slot');
  var script = document.currentScript, at = (script ? script.src.replace(/\/openwiki\.js(\?.*)?$/, '') : location.pathname.replace(/\/$/, '')) + '/live.json', every = 10000;
  // started is a run this page began and still follows; ran is whether the backend last said a run holds the lock
  var started = false, ran = !!(slot && slot.firstElementChild), steps = null, notice = slot ? slot.innerHTML : '', good = null;

  function buttons() { return [].slice.call(document.querySelectorAll('.tkt-openwiki-run')); }
  function hold(on) { buttons().forEach(function (o) { o.disabled = on; }); }
  function clock(d) { return d.toLocaleTimeString(); }
  function stamp(text, stale) {
    var s = live && live.querySelector('.tkt-openwiki-asof');
    if (!s) return;
    s.textContent = text;
    s.classList.toggle('is-stale', !!stale);
  }
  function chips() { if (window.tktUi && window.tktUi.jobChips) window.tktUi.jobChips(); }
  // each time on the page said as how long ago it was, its full stamp on hover
  function ages() {
    document.querySelectorAll('.fossil-doc time.tkt-ago[datetime]').forEach(function (t) {
      var d = new Date(t.getAttribute('datetime')), s = Math.max(0, (Date.now() - d) / 1000);
      if (isNaN(d)) return;
      t.textContent = s < 90 ? Math.round(s) + 's ago' : s < 5400 ? Math.round(s / 60) + 'm ago' : s < 129600 ? Math.round(s / 3600) + 'h ago' : Math.round(s / 86400) + 'd ago';
      t.setAttribute('aria-label', d.toLocaleString());
    });
  }
  ages();

  // the steps tab and the notice drawn again from the backend's answer, the focus texts left open as they were
  function draw(s) {
    if (live && s.steps !== steps) {
      var key = function (d) { return d.closest('tr').dataset.step + ' ' + d.className; };
      var open = [].map.call(live.querySelectorAll('tr[data-step] details[open]'), key);
      var lists = [].map.call(live.querySelectorAll('tr[data-step] .tkt-openwiki-listbtn[aria-expanded=true]'), key);
      var prompts = [].map.call(live.querySelectorAll('tr[data-step] .tkt-openwiki-promptbtn[aria-expanded=true]'), key);
      live.innerHTML = steps = s.steps;
      live.querySelectorAll('tr[data-step] details').forEach(function (d) { if (open.indexOf(key(d)) >= 0) d.open = true; });
      live.querySelectorAll('tr[data-step] .tkt-openwiki-listbtn').forEach(function (b) { if (lists.indexOf(key(b)) >= 0) tktOpenwikiList(b, true); });
      live.querySelectorAll('tr[data-step] .tkt-openwiki-promptbtn').forEach(function (b) { if (prompts.indexOf(key(b)) >= 0) tktOpenwikiPrompt(b, true); });
      chips();
      document.dispatchEvent(new CustomEvent('tkt-openwiki:steps'));
    }
    // a run this page just began may not hold the lock yet, so its notice stays until the backend has one
    if (slot && (s.running || !started) && s.held !== notice) { slot.innerHTML = notice = s.held; chips(); }
    hold(s.running || started);
    ages();
  }

  // asks the backend where it stands; a run that ended since the last answer draws the whole page again
  function ask() {
    if (document.hidden) return Promise.resolve();
    return fetch(at, { headers: { Accept: 'application/json' }, cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (s) {
        if (ran && !s.running && !started) { location.reload(); return; }
        ran = s.running;
        draw(s);
        good = new Date();
        stamp('as of ' + clock(good));
      })
      .catch(function () { stamp(good ? 'backend not answering; shown as of ' + clock(good) : 'backend not answering; shown as first drawn', true); });
  }
  ask();
  setInterval(ask, every);
  document.addEventListener('visibilitychange', ask);

  // each run button starts its action's job and follows its log in a console toast, the page drawn again once it ends
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.tkt-openwiki-run');
    if (!b || b.disabled) return;
    var ui = window.tktUi, label = b.dataset.label, home = b.dataset.home, action = b.dataset.action, step = b.dataset.step;
    var form = new URLSearchParams({ format: 'json' });
    if (step) form.set('ctx_step', step);
    if (b.dataset.page) form.set('ctx_page', b.dataset.page);
    var now = step && b.closest('tr').querySelector('.tkt-openwiki-now');
    started = true;
    hold(true);
    if (now) now.innerHTML = document.querySelector('.tkt-openwiki-going-mark').innerHTML;
    fetch(home + '/ext/tkt/plugin/jobs/run/' + action, { method: 'POST', headers: { Accept: 'application/json' }, body: form })
      .then(function (res) { return res.json().catch(function () { return {}; }).then(function (r) { if (!res.ok || !r.job) throw new Error(r.error || res.status); return r.job; }); })
      .then(function (job) {
        var blank = document.querySelector('.tkt-openwiki-held-mark'), held = blank.content.firstElementChild.cloneNode(true), chip = document.createElement('span');
        chip.className = 'tkt-job-chip';
        chip.dataset.job = JSON.stringify({ id: job, state: 'running', href: home + '/jobs/job/' + job, action: action, plugin: 'openwiki', kind: 'command', label: true });
        if (step) held.querySelector('.tkt-openwiki-held-who').innerHTML = 'step <b></b> ';
        if (step) held.querySelector('b').textContent = step;
        held.querySelector('.tkt-openwiki-held-who').append(chip);
        slot.replaceChildren(held);
        notice = slot.innerHTML;
        chips();
        var log = ui.log('openwiki'), t = ui.console.toast(null, { label: label, key: 'tkt-openwiki-' + job, action: action, plugin: 'openwiki', ceiling: 7200000 }, 8000);
        t.say(log.info(label + ' running as job ' + job, { job: job }));
        return t.follow('jobs/' + job + '/log').then(function (info) {
          var ok = !info || info.exit === 0;
          t.say(log[ok ? 'info' : 'error'](label + (ok ? ' finished' : ' failed'), info ? { exit: info.exit } : undefined));
          t.end(ok, !ok);
          location.reload();
        });
      })
      .catch(function (e) {
        started = false;
        steps = null;
        hold(false);
        ask();
        ui.toast(label + ' did not start: ' + (e && e.message || e), 'danger');
      });
  });
})();
