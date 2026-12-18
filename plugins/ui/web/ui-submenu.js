// ui.js's the submenu and its handles, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var FILES = _.FILES;
  function markUrn() { return _.markUrn.apply(this, arguments); }
  function pageUrn() { return _.pageUrn.apply(this, arguments); }
  // whether this is a resource's own page, a wiki page's or a ticket's, whose cards take what the submenu would hold
  function rsrcPage() { return /(^|\s)cpage-(wiki|tktview)(\s|$)/.test(document.body.className); }

  // a plugin page's submenu, written in its content, moves up to where fossil draws its own
  ui.hoistSubmenu = function () {
    var c = document.querySelector('.container > .content'), m = c && c.querySelector('.submenu');
    if (!m || c.parentNode.querySelector(':scope > .submenu')) return;
    m.classList.add('tkt-submenu-hoisted');
    c.parentNode.insertBefore(m, c);
  };
  // one submenu entry from its spec, a link when it has an href and a button when not; a node is taken as it is
  function submenuItem(it) {
    if (it.nodeType) return it;
    var a = document.createElement(it.href ? 'a' : 'button');
    if (it.href) a.href = it.href; else a.type = 'button';
    a.className = 'label tkt-submenu-link' + (it.icon ? ' tkt-subicon' : '') + (it.active ? ' tkt-submenu-active' : '') + (it.className ? ' ' + it.className : '');
    if (it.title) a.title = it.title;
    if (it.tab) a.dataset.tab = it.tab;
    if (it.icon) a.append(ui.icon(it.icon));
    if (it.html) a.insertAdjacentHTML('beforeend', it.html); else a.append(document.createTextNode(it.label || ''));
    if (it.onClick) a.addEventListener('click', function (e) { if (!it.href || !(e.metaKey || e.ctrlKey || e.shiftKey)) { e.preventDefault(); it.onClick(e); } });
    return a;
  }
  // the submenu as a bar: the plugin's chip its handle, the page's actions left, related pages right, dropdowns far right; what the page drew itself is marked its own
  function submenuBar(m) {
    return ui.bar(m, { watch: true, stray: function (n) { if (!n.classList.contains('tkt-submenu-kept')) n.classList.add('tkt-submenu-own'); } });
  }
  // nodes into the far right slot, ahead of the Fx and More dropdowns
  function submenuFar(bar, nodes) {
    var at = bar.frhs.querySelector(':scope > .tkt-submenu-fx, :scope > .tkt-bar-more');
    nodes = [].concat(nodes);
    if (at) at.before.apply(at, nodes); else bar.frhs.append.apply(bar.frhs, nodes);
  }
  // a divider stands between what the page drew and the entries after it, while the right side holds both
  function submenuDivide(bar) {
    var old = bar.rhs.querySelector(':scope > .tkt-submenu-divider'), own = bar.rhs.querySelectorAll(':scope > .tkt-submenu-own');
    if (old) old.remove();
    var last = own[own.length - 1];
    if (!last || !last.nextElementSibling || last.nextElementSibling === bar.frhs) return;
    var d = document.createElement('span');
    d.className = 'tkt-submenu-divider';
    d.setAttribute('aria-hidden', 'true');
    last.after(d);
  }
  // the Fx dropdown: the links fossil's page drew itself, which are not actions, under one button
  function fxMenu(links) { return submenuGroup('Fx', links, 'tkt-submenu-fx'); }
  // fossil's own Check-ins, History and Timeline, each with its icon, go under a Fossil dropdown of their own instead
  var FOSSIL_LINKS = {
    'sml-check-ins': '<path d="M9 12a3 3 0 1 0 6 0a3 3 0 1 0 -6 0"/><path d="M12 3l0 6"/><path d="M12 15l0 6"/>',
    'sml-history': '<path d="M12 8l0 4l2 2"/><path d="M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5"/>',
    'sml-timeline': '<path d="M4 16l6 -7l5 5l5 -6"/><path d="M14 14a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M9 9a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M3 16a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M19 8a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/>'
  };
  function fossilKind(n) { return Object.keys(FOSSIL_LINKS).filter(function (k) { return n.classList && n.classList.contains(k); })[0]; }
  function fossilMenu(links) {
    links.forEach(function (a) {
      if (a.querySelector('svg')) return;
      a.classList.add('tkt-subicon');
      a.insertAdjacentHTML('afterbegin', '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + FOSSIL_LINKS[fossilKind(a)] + '</svg>');
    });
    var box = submenuGroup('Fossil', links, 'tkt-submenu-fossil');
    box.querySelector('.tkt-submenu-group-btn').prepend(ui.icon('fossil'));
    return box;
  }
  // on a wiki page or a ticket the Fx entries go into the Metadata card's menu instead, and the dropdown goes
  function fxToCard() {
    var fx = rsrcPage() && document.querySelector('.container > .submenu .tkt-submenu-fx');
    var list = fx && _.cardMenuList('.tkt-card-metadata');
    if (!list) return;
    function same(a, b) { a = decodeURIComponent(a); b = decodeURIComponent(b); return a.indexOf(b) === 0 || b.indexOf(a) === 0; }
    [].slice.call(fx.querySelector('.tkt-submenu-group-menu').children).forEach(function (el) {
      // an entry the skin hides, or one the menu already has by its address, is not moved
      if (getComputedStyle(el).display === 'none') return;
      if (el.href && [].some.call(list.querySelectorAll(':scope > a[href]'), function (a) { return same(a.href, el.href); })) return;
      var icon = el.querySelector('svg, .tkt-ui-icon') || document.createElement('span');
      icon.classList.add('tkt-card-fx-icon');
      el.setAttribute('role', 'menuitem');
      el.setAttribute('data-tkt-menu-name', el.textContent.trim());
      el.classList.remove('label', 'tkt-submenu-link', 'tkt-subicon', 'tkt-submenu-own');
      el.classList.add('tkt-card-fx', 'tkt-ui-iconbtn', 'tkt-menu-builtin');
      el.replaceChildren(icon);
      list.append(el);
    });
    fx.remove();
  }
  document.addEventListener('tkt-card-menu', fxToCard);
  window.addEventListener('load', fxToCard);
  // on a wiki page or a ticket the Metadata card's menu copies the resource's address, urn and json view
  function clipsToCard() {
    var list = rsrcPage() && _.cardMenuList('.tkt-card-metadata'), u = list && pageUrn();
    if (!u || list.querySelector(':scope > .tkt-card-clip')) return;
    var perm = list.querySelector(':scope > .tkt-card-permalink'), rsrc = new tkt.urn.Urn(u.kind, u.id);
    function api() { return new URL(_.HOME + '/ext/tkt/plugin/' + u.kind + '/' + String(u.id).split('/').map(encodeURIComponent).join('/') + '?format=json', location.href).href; }
    [['url', 'Clip: URL', function () { return new URL(perm ? perm.getAttribute('href') : location.href, location.href).href; }],
      ['urn', 'Clip: URN', String(rsrc)],
      ['api', 'Clip: API', api]].forEach(function (c) {
      var b = ui.copyButton(c[2], c[1]);
      b.classList.add('tkt-card-clip', 'tkt-card-clip-' + c[0]);
      b.setAttribute('role', 'menuitem');
      b.setAttribute('data-tkt-menu-name', c[1]);
      list.append(b);
    });
  }
  document.addEventListener('tkt-card-menu', clipsToCard);
  window.addEventListener('load', clipsToCard);
  // on a wiki page or a ticket the body card's menu holds the Metadata card's as a Metadata submenu right after its permalink, each entry clicking its original, and the Resource submenu inside it
  function metaToBody() {
    var src = rsrcPage() && _.cardMenuList('.tkt-card-metadata'), dst = src && _.cardMenuList('.tkt-card-rsrc');
    if (!dst) return;
    function proxies() {
      return [].map.call(src.children, function (el) {
        var b = document.createElement('button'), icon = el.querySelector('svg, .tkt-ui-icon');
        b.type = 'button';
        b.className = 'tkt-ui-iconbtn tkt-card-meta-proxy';
        b.title = el.getAttribute('data-tkt-menu-name') || el.title || el.textContent.trim();
        if (icon) b.append(icon.cloneNode(true));
        b.addEventListener('click', function (e) { e.preventDefault(); el.click(); });
        return b;
      });
    }
    var fly = dst.querySelector(':scope > .tkt-card-metadata-sub');
    if (fly) {
      var sub = fly.querySelector(':scope > .tkt-urn-actions-submenu'), made = ui.flyout('', null, proxies()), kept = sub.querySelector(':scope > .tkt-card-rsrc');
      sub.replaceChildren.apply(sub, [].slice.call(made.querySelector(':scope > .tkt-urn-actions-submenu').children));
      if (kept) sub.append(kept);
      return;
    }
    fly = ui.flyout('Metadata', ui.icon('list-details'), proxies());
    fly.classList.add('tkt-card-sub', 'tkt-card-metadata-sub', 'tkt-menu-builtin');
    var perm = dst.querySelector(':scope > .tkt-card-permalink');
    dst.insertBefore(fly, perm ? perm.nextElementSibling : dst.firstElementChild);
    var rsrc = dst.querySelector(':scope > .tkt-card-rsrc');
    if (rsrc) fly.querySelector(':scope > .tkt-urn-actions-submenu').append(rsrc);
    if (!src._tktMetaWatch) {
      src._tktMetaWatch = new MutationObserver(metaToBody);
      src._tktMetaWatch.observe(src, { childList: true });
    }
  }
  document.addEventListener('tkt-card-menu', metaToBody);
  window.addEventListener('load', metaToBody);
  // on a wiki page or a ticket these dropdowns go whole into the body card's menu, as submenus there, each with the icon it lacks; on a src or job page the prompts go into its handle's menu
  var CARD_SUBS = [['.tkt-submenu-fossil', null], ['.tkt-submenu-group-prompts', 'message-2-ai'], ['.tkt-submenu-group-lab', 'flask']];
  function promptsToCard() {
    var list = rsrcPage() && _.cardMenuList('.tkt-card-rsrc');
    var subs = CARD_SUBS;
    if (!list) {
      list = document.querySelector('.container > .submenu .tkt-src-handle > .tkt-submenu-group-menu');
      subs = CARD_SUBS.slice(1, 2);
    }
    if (!list) return;
    subs.forEach(function (s) {
      var group = document.querySelector('.container > .submenu ' + s[0] + ':not(.tkt-card-sub)'), had = list.querySelector(':scope > ' + s[0]);
      if (!group) return;
      var btn = group.querySelector(':scope > .tkt-submenu-group-btn'), items = [].slice.call(group.querySelector(':scope > .tkt-submenu-group-menu').children);
      var fly = ui.flyout(btn.textContent, s[1] ? ui.icon(s[1]) : null, items);
      fly.classList.add('tkt-card-sub', s[0].slice(1));
      if (s[0] === '.tkt-submenu-fossil') _.builtin(fly);
      group.remove();
      if (had) had.replaceWith(fly); else list.append(fly);
    });
  }
  // a dropdown may be drawn, or drawn again, after the card's menu is made, so it is moved whenever it appears
  function promptsWatch() {
    var bar = document.querySelector('.container > .submenu');
    promptsToCard();
    if (bar && !bar._tktPrompts) {
      bar._tktPrompts = new MutationObserver(function () { if (bar.querySelector(CARD_SUBS.map(function (s) { return s[0] + ':not(.tkt-card-sub)'; }).join(', '))) promptsToCard(); });
      bar._tktPrompts.observe(bar, { childList: true, subtree: true });
    }
  }
  document.addEventListener('tkt-card-menu', promptsWatch);
  window.addEventListener('load', promptsWatch);
  // a dropdown of submenu entries under one named button, shut by a pick, a click outside or Escape
  function submenuGroup(name, links, className) {
    var box = document.createElement('span'), btn = document.createElement('button'), menu = document.createElement('span');
    box.className = 'tkt-submenu-group' + (className ? ' ' + className : '');
    btn.type = 'button';
    btn.className = 'label tkt-submenu-group-btn';
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    btn.textContent = name;
    btn.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6l6 -6"/></svg>');
    menu.className = 'tkt-submenu-group-menu';
    menu.setAttribute('role', 'menu');
    menu.append.apply(menu, links);
    function shut() { box.classList.remove('tkt-submenu-group-open'); btn.setAttribute('aria-expanded', 'false'); }
    btn.addEventListener('click', function () { btn.setAttribute('aria-expanded', String(box.classList.toggle('tkt-submenu-group-open'))); });
    // a pick shuts it; the button of an action's sink flyout inside is no pick
    menu.addEventListener('click', function (e) { var hit = e.target.closest('button, a'); if (hit && !hit.classList.contains('tkt-submenu-group-btn')) shut(); });
    document.addEventListener('mousedown', function (e) { if (!box.contains(e.target)) shut(); });
    // hovering a menu item takes focus, so a flyout held open by focus collapses
    menu.addEventListener('mouseover', function (e) { var it = e.target.closest('[role=menuitem]'); if (it && it.parentNode === menu) it.focus({ preventScroll: true }); });
    // a click in a frame reaches no listener here, but takes the focus from this window
    window.addEventListener('blur', shut);
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') shut(); });
    box.append(btn, menu);
    return box;
  }
  // the page's own submenu: lhs replaces its left side and its far right dropdowns, led by a label when one is given; flhs, rhs and frhs add to those parts
  ui.submenu = function (sides) {
    ui.hoistSubmenu();
    var c = document.querySelector('.container > .content');
    var m = document.querySelector('.container > .submenu') || (c && c.querySelector('.submenu'));
    if (!m) {
      m = document.createElement('div');
      m.className = 'submenu tkt-submenu-hoisted';
      if (c) c.parentNode.insertBefore(m, c); else document.body.prepend(m);
    }
    var bar = submenuBar(m);
    if (!sides) return m;
    submenuUnfold(bar);
    if (sides.lhs) {
      var els = [].concat(sides.lhs).map(submenuItem);
      els.forEach(function (e) { e.classList.remove('tkt-submenu-own'); });
      // what the page drew itself goes under Fx, and an earlier left side goes with its dropdowns
      var was = bar.frhs.querySelectorAll(':scope > :is(.tkt-submenu-fx, .tkt-submenu-fossil)');
      var own = [].filter.call(bar.lhs.children, function (n) { return n.classList.contains('tkt-submenu-own'); })
        .concat([].concat.apply([], [].map.call(was, function (w) { return [].slice.call(w.querySelector('.tkt-submenu-group-menu').children); })))
        .filter(function (n) { return els.indexOf(n) < 0; });
      var fossil = own.filter(fossilKind);
      own = own.filter(function (n) { return !fossilKind(n); });
      // an entry a plugin's page drew and marked kept is no link of fossil's, so it stays on the left, after the new left side
      var kept = [].filter.call(bar.lhs.children, function (n) { return n.classList.contains('tkt-submenu-kept'); });
      bar.lhs.replaceChildren.apply(bar.lhs, [bar.flhs].concat(els, kept));
      [].forEach.call(bar.frhs.querySelectorAll(':scope > :not(.tkt-submenu-kept)'), function (n) { n.remove(); });
      [].forEach.call(bar.flhs.querySelectorAll(':scope > .tkt-submenu-preamble'), function (n) { n.remove(); });
      if (sides.label) {
        var l = document.createElement('label');
        l.className = 'tkt-submenu-preamble';
        l.textContent = sides.label + ':';
        bar.flhs.append(l);
      }
      if (fossil.length) bar.frhs.append(fossilMenu(fossil));
      if (own.length) bar.frhs.append(fxMenu(own));
    }
    if (sides.flhs) bar.put('flhs', [].concat(sides.flhs).map(submenuItem));
    if (sides.rhs) bar.put('rhs', [].concat(sides.rhs).map(submenuItem));
    if (sides.frhs) submenuFar(bar, [].concat(sides.frhs).map(submenuItem));
    submenuDivide(bar);
    fxToCard();
    m.classList.remove('tkt-bare');
    m.hidden = !m.querySelector('a, button, label');
    ui.fitSubmenu();
    return m;
  };
  // the page's submenu as its bar, for placing an entry in one of its parts
  ui.submenu.bar = function () { return submenuBar(ui.submenu()); };
  // whether a bar's shown entries sit on more than one line, by where their middles are
  function barWraps(bar) {
    var mids = [bar.handle].concat([].slice.call(bar.flhs.children), [].slice.call(bar.lhs.children), [].slice.call(bar.rhs.children), [].slice.call(bar.frhs.children))
      .filter(function (n) { return n !== bar.flhs && n !== bar.frhs && n.getClientRects().length; })
      .map(function (n) { var r = n.getBoundingClientRect(); return (r.top + r.bottom) / 2; });
    return mids.some(function (y) { return Math.abs(y - mids[0]) > 8; });
  }
  // the right side's entries, back out of the More dropdown when they are folded into it
  function submenuUnfold(bar) {
    var more = bar.el._tktMore;
    if (more && more.parentNode) { bar.put('rhs', [].slice.call(more.menu.children)); more.remove(); }
    if (more) more.classList.remove('tkt-submenu-group-open');
    bar.el.classList.remove('tkt-bar-folded');
  }
  // the More dropdown, far right: its button the three dots, led by fossil's logo when what it holds are fossil's own links
  function submenuMore(builtins) {
    var label = builtins ? 'Fossil Builtins' : 'More', more = submenuGroup(label, [], 'tkt-bar-more' + (builtins ? ' tkt-submenu-builtins' : ''));
    var btn = more.querySelector('.tkt-submenu-group-btn');
    btn.title = label;
    btn.setAttribute('aria-label', label);
    btn.replaceChildren.apply(btn, builtins ? [ui.icon('fossil')] : []);
    btn.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l0 .01"/><path d="M12 12l0 .01"/><path d="M19 12l0 .01"/></svg>');
    more.menu = more.querySelector('.tkt-submenu-group-menu');
    return more;
  }
  // the submenu's right side folds into the More dropdown only when the whole of it would wrap
  ui.fitSubmenu = function () {
    var m = document.querySelector('.container > .submenu.tkt-bar');
    if (!m) return;
    var bar = submenuBar(m), more = m._tktMore, open = !!(more && more.parentNode && more.classList.contains('tkt-submenu-group-open'));
    submenuUnfold(bar);
    var items = [].filter.call(bar.rhs.children, function (n) { return n !== bar.frhs; });
    // a wiki page's or report's right side, fossil's own links, always folds, under a button marked with fossil's logo
    var builtins = /(^|\s)cpage-(wiki|rptview)(\s|$)/.test(document.body.className);
    if (!items.some(function (n) { return n.getClientRects().length; }) || !(builtins || barWraps(bar))) return;
    if (!more) more = m._tktMore = submenuMore(builtins);
    more.menu.append.apply(more.menu, items);
    bar.frhs.append(more);
    m.classList.add('tkt-bar-folded');
    more.classList.toggle('tkt-submenu-group-open', open);
    more.querySelector('.tkt-submenu-group-btn').setAttribute('aria-expanded', String(open));
  };
  window.addEventListener('resize', function () { ui.fitSubmenu(); });
  window.addEventListener('load', function () { ui.fitSubmenu(); });
  ui.submenu.item = submenuItem;
  ui.submenu.group = submenuGroup;
  // a handle dropdown's Permalink entry: a plain click copies the address, href by default this page's path and query as they are when it is used
  ui.submenu.permalink = function (o) {
    o = o || {};
    function now() { return o.href || location.pathname + location.search; }
    var perm = submenuItem({ href: now(), icon: 'hash', label: 'Permalink', title: o.title || 'Copy this address', className: 'tkt-permalink' + (o.className ? ' ' + o.className : '') });
    ['pointerenter', 'focus'].forEach(function (on) { perm.addEventListener(on, function () { perm.setAttribute('href', now()); }); });
    perm.addEventListener('click', function (e) {
      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      ui.copy(new URL(now(), location.href).href).then(function (ok) { ui.toast(ok ? 'Permalink copied' : 'Could not copy the permalink', ok ? 'success' : 'warning', 2000); });
    });
    return perm;
  };
  // the submenu's handle as a dropdown: the resource icon and a label, holding the permalink and then items; what the handle held goes far right, or into handleHolds with chips; a page's own handle replaces the default one
  ui.submenu.handle = function (o) {
    var bar = ui.submenu.bar(), cls = o.className || 'tkt-default-handle', box = bar.handle.querySelector(':scope > .' + cls.split(' ')[0]);
    if (box) return box;
    var dflt = cls !== 'tkt-default-handle' && bar.handle.querySelector(':scope > .tkt-default-handle');
    if (dflt) dflt.remove();
    var held = [].slice.call(bar.handle.children);
    held.forEach(function (n) { n.classList.add('tkt-submenu-kept'); });
    if (!o.chips && held.length) bar.put(o.far || 'frhs', held);
    box = submenuGroup('', [], cls + ' tkt-submenu-handle-own' + (o.kept ? ' tkt-submenu-kept' : ''));
    var btn = box.querySelector('.tkt-submenu-group-btn'), label = document.createElement('span'), mark = ui.icon('background'), menu = box.querySelector('.tkt-submenu-group-menu');
    label.className = 'tkt-handle-label' + (o.labelClass ? ' ' + o.labelClass : '');
    label.textContent = o.label || '';
    mark.classList.add('tkt-rsrc-icon');
    btn.prepend(mark, label);
    btn.title = o.title || o.label || '';
    bar.handle.append(box);
    if (o.chips) handleHolds(bar, box, o.links || [], o.chips); else menu.append(ui.submenu.permalink(o.permalink));
    menu.append.apply(menu, o.items || []);
    if (ui.fitSubmenu) ui.fitSubmenu();
    return box;
  };
  // marks the submenu entry whose href (or data-tab) matches key as the active one
  ui.submenu.active = function (key) {
    [].forEach.call(ui.submenu().querySelectorAll('a, button'), function (a) {
      a.classList.toggle('tkt-submenu-active', a.getAttribute('href') === key || a.dataset.tab === key);
    });
  };
  // an empty group submenu fills with the other entries of the main-menu group holding this page
  ui.groupSubmenu = function (last) {
    var m = document.querySelector('.submenu.tkt-submenu-group:not([data-built])');
    if (!m || m.querySelector('.tkt-submenu-handle-own, .tkt-submenu-plugin')) return true;
    var here = null, best = 0;
    document.querySelectorAll('nav.tkt-drop a').forEach(function (a) {
      var h = a.getAttribute('href') || '#', p = /^#/.test(h) ? '' : a.pathname.replace(/\/$/, ''), score = p.length + (a.hash ? 0 : .5);
      if (p && location.pathname.indexOf(p) === 0 && score > best) { here = a; best = score; }
    });
    var others = here ? [].filter.call(here.parentNode.querySelectorAll(':scope > a:not([aria-haspopup])'), function (a) { return a !== here; }) : [];
    if (!here && !last) return false;
    if (!others.length) { m.remove(); return true; }
    var bar = submenuBar(m);
    others.forEach(function (a) {
      var l = document.createElement('a');
      l.className = 'label tkt-submenu-link'; l.href = a.getAttribute('href'); l.innerHTML = a.innerHTML;
      bar.put('rhs', l);
    });
    submenuDivide(bar);
    m.classList.remove('tkt-bare'); m.setAttribute('data-built', '');
    return true;
  };
  // fossil's own pages that a plugin stands behind, by the page's name, each with where that plugin's chip leads when not to its own page
  var OWNED = [[/^(w|wiki|wikiedit|wikinew|whistory|wcontent|wdiff|wfind|winfo)$/, 'wiki'], [/^(ticket|tktnew)$/, 'ticket'], [/^forum/, 'forum'], [/^chat$/, 'chat']];
  // the plugin behind this page and where its chip leads: the one whose page it is, else the one behind fossil's page, as the wiki's are; null for neither
  function pagePlugin() {
    var home = new URL(FILES.replace(/\/ui$/, '')).pathname, site = home.replace(/\/ext\/tkt\/plugin$/, ''), at = tkt.urn.longPath(location.pathname, site);
    if (at.indexOf(home + '/') === 0) {
      var segs = at.slice(home.length + 1).split('/').map(decodeURIComponent), name = segs[0];
      if (!name) return null;
      if (name === 'report' && segs[1] === 'wiki-pages') return { name: OWNED[0][1], href: home + '/' + OWNED[0][1] };
      var found = { name: name, href: home + '/' + encodeURIComponent(name) }, held = document.querySelector('[data-tkt-concerns]'), of = {};
      try { of = held ? JSON.parse(held.dataset.tktConcerns) : {}; } catch (e) {}
      if (segs[1] && (of[name] || []).indexOf(segs[1]) >= 0) found.concern = segs[1];
      return found;
    }
    var page = at.slice(site.length).split('/')[1] || '';
    var own = OWNED.filter(function (o) { return o[0].test(page); })[0];
    return own ? { name: own[1], href: site + (own[2] || '/ext/tkt/plugin/' + own[1]) } : null;
  }
  // a ticket's or wiki page's own page is led by the resource instead: its short id or its name's last part, as the dropdown of the rsrc group's actions
  function rsrcButton() {
    var u = rsrcPage() && pageUrn(), wiki = u && u.kind === 'wiki';
    if (!u || (!wiki && u.kind !== 'ticket')) return null;
    var name = wiki ? String(u.id).split('/').pop() : String(u.id).toLowerCase().slice(0, 5);
    var box = submenuGroup(name, [], 'tkt-rsrc tkt-' + u.kind + '-rsrc'), btn = box.querySelector('.tkt-submenu-group-btn'), mark = ui.icon('background');
    mark.classList.add('tkt-rsrc-icon');
    btn.prepend(mark);
    btn.title = 'Resource Transforms';
    box.setAttribute('data-group', 'rsrc');
    return markUrn(box, u.kind, u.id, false);
  }
  // a page of a plugin with panes, as kanban's boards, leads with their tabs ahead of the plugin's chip
  function panesPlugin() {
    var mark = document.querySelector('[data-tkt-panes]'), name = mark && mark.dataset.tktPanes;
    return name ? { name: name, href: new URL(FILES.replace(/\/ui$/, '')).pathname + '/' + encodeURIComponent(name) } : null;
  }
  function panesChip(chip) {
    var mark = document.querySelector('[data-tkt-panes]'), tabs = mark && mark.querySelector('.tkt-tabs');
    if (!tabs) return chip;
    var box = document.createElement('span');
    box.className = 'tkt-panes-chip tkt-submenu-plugin';
    tabs.removeAttribute('data-more');
    box.append(tabs, chip);
    return box;
  }
  // a plugin's page, or a page of fossil's that a plugin stands behind, has that plugin's chip as its submenu's handle
  ui.pluginSubmenu = function () {
    var own = rsrcButton(), found = !own && (pagePlugin() || panesPlugin());
    if (!found && !own) return null;
    var m = ui.submenu(), bar = submenuBar(m), chip = bar.el.querySelector('.tkt-submenu-plugin');
    if (chip) return chip;
    chip = own || ui.chip('plugin', found.concern ? { name: found.name, href: found.href, concern: found.concern } : { name: found.name, href: found.href });
    chip.classList.add('tkt-submenu-plugin');
    if (!own) chip = panesChip(chip);
    // a page that set its own handle keeps it, and the plugin's chip goes far right
    if (bar.handle.querySelector(':scope > .tkt-submenu-handle-own')) bar.put('frhs', chip); else bar.handle.replaceChildren(chip);
    // a resource's handle holds fossil's entries for it, as a report's does, and its plugin's chip goes far right
    if (own) {
      var at = pagePlugin(), sml = [].filter.call(bar.lhs.children, function (n) { return /(^|\s)sml-/.test(n.className); });
      var pc = at && ui.chip('plugin', { name: at.name, href: at.href });
      if (pc) pc.classList.add('tkt-submenu-plugin');
      handleHolds(bar, own, sml, pc ? [pc] : []);
    }
    m.classList.remove('tkt-bare');
    m.hidden = false;
    ui.fitSubmenu();
    return chip;
  };
  // waits for the skin to build the main menu's groups
  function submenus(tries) {
    if (!ui.groupSubmenu(tries >= 50)) return setTimeout(submenus, 40, tries + 1);
    ui.hoistSubmenu();
    ui.pluginSubmenu();
    reportSubmenu();
    ticketSubmenu();
    listSubmenu();
    defaultHandle();
  }
  // a kind's list page, its urn the kind's root, is led as the wiki's list is: a dropdown named by its title holding its permalink, the plugin's chip far right
  function listSubmenu() {
    var el = document.querySelector('[data-tkt-subtitle-urn]'), u = el && window.tkt.urn && window.tkt.urn.parse(el.getAttribute('data-tkt-subtitle-urn'));
    if (!u || !(u.root() || (u.kind && !u.id))) return;
    var bar = submenuBar(ui.submenu());
    if (bar.handle.querySelector(':scope > .tkt-submenu-handle-own')) return;
    var chips = [].slice.call(bar.handle.querySelectorAll(':scope > .tkt-submenu-plugin'));
    var title = document.querySelector('h2.content-title'), name = (title && title.firstChild && title.firstChild.nodeValue) || document.title.replace(/^[^:]*:\s*/, '');
    ui.submenu.handle({ className: 'tkt-list-handle', kept: true, label: name.trim(), chips: chips });
  }
  // every other plugin view's handle, unless the page set its own: its urn in short form, else its title, holding the permalink
  function defaultHandle() {
    if (!pagePlugin() && !panesPlugin()) return;
    var bar = submenuBar(ui.submenu());
    if (bar.handle.querySelector(':scope > .tkt-submenu-handle-own, :scope > .tkt-submenu-group')) return;
    var el = document.querySelector('[data-tkt-subtitle-urn]'), urn = el && el.getAttribute('data-tkt-subtitle-urn');
    var name = urn ? urn.replace(/^urn:tkt:/, '') : document.title.replace(/^[^:]*:\s*/, '').trim();
    var box = ui.submenu.handle({ label: name, title: urn || name });
    // the handle follows the page's urn as it changes, as the subtitle does
    new MutationObserver(function () {
      var at = document.querySelector('[data-tkt-subtitle-urn]'), now = at && at.getAttribute('data-tkt-subtitle-urn');
      if (!now) return;
      box.querySelector('.tkt-handle-label').textContent = now.replace(/^urn:tkt:/, '');
      box.querySelector('.tkt-submenu-group-btn').title = now;
    }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['data-tkt-subtitle-urn'] });
    ui.submenu().classList.remove('tkt-bare');
    ui.submenu().hidden = false;
  }
  // fossil's ticket page as the tickets' list is led as the wiki's list is: a Tickets dropdown holding fossil's other entries, New left, the plugin's chip far right
  function ticketSubmenu() {
    var m = document.body.classList.contains('cpage-ticket') && document.querySelector('.container > .submenu');
    if (!m || m.querySelector('.tkt-ticket-handle')) return;
    var bar = submenuBar(m), chips = [].slice.call(bar.handle.querySelectorAll(':scope > .tkt-submenu-plugin'));
    var links = [].filter.call(bar.lhs.children, function (n) { return /(^|\s)sml-/.test(n.className) && !/(^|\s)sml-new(\s|$)/.test(n.className); });
    ui.submenu.handle({ className: 'tkt-ticket-handle', kept: true, label: 'Tickets', links: links, chips: chips });
  }
  // a report's submenu keeps tkt's entries on its left, and fossil's own, the sml ones, go right under Fossil Builtins
  function reportSubmenu() {
    var m = document.body.classList.contains('cpage-rptview') && document.querySelector('.container > .submenu');
    if (!m) return;
    var bar = submenuBar(m), own = [].slice.call(bar.lhs.querySelectorAll(':scope > .tkt-submenu-own'));
    // a left side some plugin has set already stands
    if (bar.lhs.children.length > own.length + 1 || bar.rhs.children.length > 1 || bar.frhs.children.length) return;
    ui.submenu({ lhs: own.filter(function (n) { return !/(^|\s)sml-/.test(n.className); }) });
    reportHandle(bar);
  }
  // a report's handle as a dropdown, as a git page's is: the resource icon and the report's name, holding fossil's own entries; the plugin chip goes far right
  function reportHandle(bar) {
    var fx = bar.frhs.querySelector(':scope > .tkt-submenu-fx'), links = fx ? [].slice.call(fx.querySelector('.tkt-submenu-group-menu').children) : [];
    var name = (document.querySelector('.content .tkt-card-label h2, #page-title .page-title') || {}).textContent || document.title.replace(/^[^:]*:\s*/, '');
    var chips = [].slice.call(bar.handle.querySelectorAll(':scope > .tkt-submenu-plugin'));
    if (fx) fx.remove();
    ui.submenu.handle({ className: 'tkt-report-handle', kept: true, labelClass: 'tkt-report-handle-name', label: name.trim(), title: 'Report: ' + name.trim(), links: links, chips: chips });
  }
  // a handle dropdown holds fossil's own entries, and the plugin chips it stands in for go far right
  function handleHolds(bar, box, links, chips) {
    var menu = box.querySelector('.tkt-submenu-group-menu');
    chips.forEach(function (chip) { chip.classList.add('tkt-submenu-kept'); submenuFar(bar, chip); });
    menu.prepend.apply(menu, links);
    if (!menu.querySelector('.tkt-permalink')) menu.prepend(ui.submenu.permalink());
    // a back param, a path on this site, is an entry back to it after the permalink, as a git page's is
    var q = new URLSearchParams(location.search), to = q.get('back') || '', title = q.get('back_title') || 'Back';
    if (/^\/(?!\/)/.test(to) && !menu.querySelector('.tkt-back')) menu.querySelector('.tkt-permalink').after(ui.submenu.item({ href: to, icon: 'chevron-left', label: title, title: 'Back to ' + title, className: 'tkt-back' }));
    if (ui.fitSubmenu) ui.fitSubmenu();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { submenus(0); }); else submenus(0);
  // again once the page is whole, for a page whose submenu comes late; each step leaves one already built alone
  window.addEventListener('load', function () { submenus(50); });
  window.addEventListener('resize', ui.fitFrames);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.fitFrames); else ui.fitFrames();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.frameLoaders); else ui.frameLoaders();
  Object.assign(_, { submenuGroup: submenuGroup });
})();
