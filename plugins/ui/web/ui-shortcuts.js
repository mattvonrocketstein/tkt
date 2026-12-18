// the keyboard: the plugins' shortcut keys, and the arrow keys over the page's items, the header bar and its menus
(function () {
  'use strict';
  var ui = window.tktUi = window.tktUi || {};
  window.tkt = window.tkt || {};
  window.tkt.ui = ui;
  var keys = ui.keys = {};

  // helpers, for this file and for pages that build their own key handling on them

  // whether keys at el are typed text, which no shortcut or arrow handler takes
  keys.typing = function (el) {
    return !!el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
  };
  keys.visible = function (el) { return !!el && el.getClientRects().length > 0; };
  // focus the entry step places from el in list, wrapping at the ends when wrap is set; from outside the list, the first or last
  keys.move = function (list, el, step, wrap) {
    var n = list.length, at = list.indexOf(el);
    if (!n) return null;
    var to = at < 0 ? (step > 0 ? 0 : n - 1) : wrap ? (at + step + n) % n : Math.max(0, Math.min(n - 1, at + step));
    list[to].focus();
    return list[to];
  };
  // of els, the one whose left edge is nearest x
  keys.nearestX = function (els, x) {
    return els.slice().sort(function (a, b) { return Math.abs(a.getBoundingClientRect().left - x) - Math.abs(b.getBoundingClientRect().left - x); })[0];
  };

  // ctrl and shift with a key runs that key's shortcut, from a console's frame too, but never from typed text; true when it did
  keys.chord = function (e) {
    if (!e.ctrlKey || !e.shiftKey || e.metaKey || e.altKey || e.key.length !== 1 || keys.typing(e.target)) return false;
    if (!ui.shortcut(e.key) && !ui.shortcut(e.key.toLowerCase())) return false;
    e.preventDefault(); e.stopPropagation();
    return true;
  };
  // a bare key runs its shortcut unless it is typed text, from a console's frame too; true when it did
  keys.plain = function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || keys.typing(e.target)) return false;
    if (e.key.length === 1 && !e.repeat && sequence(e.key)) { e.preventDefault(); e.stopPropagation(); return true; }
    if (!ui.shortcut(e.key)) return false;
    e.preventDefault(); e.stopPropagation();
    return true;
  };
  // a key sequence such as "r w": a key that starts one waits briefly for the next, then runs alone if none follows
  var pending = null, pendingTimer = null;
  keys.sequenceWait = 600;
  function sequence(key) {
    var map = ui.shortcuts(), was = pending;
    clearTimeout(pendingTimer); pending = null;
    if (was && map[was + ' ' + key]) return ui.shortcut(was + ' ' + key) || true;
    if (!Object.keys(map).some(function (k) { return k.indexOf(key + ' ') === 0; })) return false;
    pending = key;
    pendingTimer = setTimeout(function () { pending = null; ui.shortcut(key); }, keys.sequenceWait);
    return true;
  }

  // one keydown listener runs the layers in order until one takes the key; a layer returns true when it did
  var layers = [], sections = [];
  // help is the layer's lines for the key reference, each a list of key caps and what they do
  keys.layer = function (name, fn, help) { layers.push({ name: name, fn: fn, help: help || [] }); };
  // a section of its own in the key reference, for keys handled outside the layers
  keys.help = function (title, rows) { sections.push({ title: title, rows: rows }); };
  document.addEventListener('keydown', function (e) {
    if (e.metaKey || e.altKey || e.defaultPrevented) return;
    if (e.ctrlKey) { keys.chord(e); return; }
    // an open urn actions menu, its submenus included, walks its own entries
    if (document.activeElement && document.activeElement.closest('.tkt-urn-actions-open')) return;
    // an element naming keys in data-tkt-keys handles those itself
    var own = document.activeElement && document.activeElement.closest('[data-tkt-keys]');
    if (own && own.dataset.tktKeys.split(' ').indexOf(e.key) >= 0) return;
    for (var i = 0; i < layers.length; i++) {
      if (layers[i].fn(e)) { e.preventDefault(); e.stopPropagation(); return; }
    }
  }, true);

  // shortcut keys: each plugin's shortcut list, gathered by the ui plugin's init into the skin header as key to target and label

  ui.shortcuts = function () {
    var wrap = document.querySelector('[data-tkt-shortcuts]');
    try { return JSON.parse(wrap.getAttribute('data-tkt-shortcuts')) || {}; } catch (err) { return {}; }
  };
  // a url shortcut's link on this page: its path, and its query when the url has one, ends the same
  function urlLink(url) {
    var m = /^\/ext\/tkt\/plugin\/([^/?#]+)(.*)$/.exec(url), routes = window.TKT_ROUTES || {};
    var urls = m && routes[m[1]] ? [url, routes[m[1]] + m[2]] : [url];
    return [].filter.call(document.querySelectorAll('a[href]'), function (a) {
      var u = new URL(a.href, location.href), at = url.indexOf('?') < 0 ? u.pathname : u.pathname + u.search;
      return urls.some(function (v) { return at.slice(-v.length) === v; });
    })[0];
  }
  // a call shortcut's function: a bare name is a ui function, a dotted one a path under window.tkt
  function callFunction(name) {
    var fn = name.indexOf('.') < 0 ? ui[name] : name.split('.').reduce(function (o, k) { return o && o[k]; }, window.tkt);
    return typeof fn === 'function' ? fn : null;
  }
  // what a key does here, as its label and a run function, or null when it does nothing on this page
  function resolve(key) {
    var s = ui.shortcuts()[key];
    if (s && s.group) {
      var g = groupTarget(s.group);
      return g && { label: s.label || g.getAttribute('aria-label') || s.group, run: function () { ui.menuGroup(s.group); } };
    }
    if (s && s.call) {
      var fn = callFunction(s.call);
      return fn && { label: s.label || s.call, run: fn };
    }
    var link = s && s.url && !document.querySelector('dialog[open]') && urlLink(s.url);
    return link ? { label: s.label || link.getAttribute('aria-label') || s.url, run: function () { link.click(); } } : null;
  }
  // every shortcut runs through here, a toast saying what it does first; false when the key does nothing on this page
  ui.shortcut = function (key) {
    var r = resolve(key);
    if (!r) return false;
    var said = ui.locbar && ui.locbar.toast(key + ': ' + r.label, true, 'shortcut');
    if (!said && ui.toast) ui.toast('shortcut ' + key + ': ' + r.label, { variant: 'info', duration: 1500 });
    r.run();
    return true;
  };

  // the key reference: every shortcut, those that do nothing on this page dimmed, then each layer's keys, the page's first
  ui.keysHelp = function () {
    var dialog = ui.keysHelp.dialog;
    if (!dialog) {
      dialog = ui.keysHelp.dialog = ui.modal('tkt-keys-help');
      var title = document.createElement('h2');
      title.textContent = 'Keyboard';
      dialog.append(ui.modalHeader(dialog, title), document.createElement('div'));
    }
    var body = dialog.lastElementChild, map = ui.shortcuts();
    function table(head, rows) {
      var h = document.createElement('h3'), t = document.createElement('table');
      h.textContent = head;
      rows.forEach(function (row) {
        var tr = t.insertRow(), caps = tr.insertCell(), text = tr.insertCell();
        row[0].forEach(function (c) { var kbd = document.createElement('kbd'); kbd.textContent = c; caps.appendChild(kbd); });
        text.textContent = row[1];
        if (row[3]) { var hint = document.createElement('div'); hint.className = 'tkt-keys-hint'; hint.textContent = row[3]; text.appendChild(hint); }
        if (row[2]) tr.className = 'tkt-keys-off';
      });
      var sec = document.createElement('section');
      sec.append(h, t);
      body.appendChild(sec);
    }
    body.replaceChildren();
    table('Shortcuts', Object.keys(map).map(function (k) {
      var s = map[k], r = resolve(k);
      return [k.split(' '), r ? r.label : s.label || s.call || s.url, !r, s.hint];
    }));
    table('Moving around', layers.slice().reverse().reduce(function (rows, l) { return rows.concat(l.help); }, []));
    sections.forEach(function (s) { table(s.title, s.rows); });
    if (!dialog.open) dialog.showModal();
  };

  // the footer's right side: the keys that do something on this page, help first, clipped to an ellipsis linking help; fossil's version link is dropped
  function footerHint() {
    var box = document.querySelector('footer .container');
    if (!box || box.querySelector('.tkt-footer-right')) return;
    var right = document.createElement('div'), hint = document.createElement('div'), rest = document.createElement('span');
    right.className = 'tkt-footer-right'; hint.className = 'pull-right tkt-shortcuts'; rest.className = 'tkt-shortcuts-rest';
    function item(into, caps, text) {
      var span = document.createElement('span');
      caps.forEach(function (c) { var kbd = document.createElement('kbd'); kbd.textContent = c; span.appendChild(kbd); });
      span.appendChild(document.createTextNode(' ' + text));
      into.appendChild(span);
      return span;
    }
    function helpLink(text) {
      var a = document.createElement('a');
      a.href = '#'; a.textContent = text; a.title = 'All keys';
      a.addEventListener('click', function (e) { e.preventDefault(); ui.keysHelp(); });
      return a;
    }
    var map = ui.shortcuts(), help = Object.keys(map).filter(function (k) { return map[k].call === 'keysHelp'; })[0];
    if (help) item(hint, [help], '').appendChild(helpLink('help'));
    Object.keys(ui.shortcuts()).forEach(function (k) { var r = k !== help && resolve(k); if (r) item(rest, k.split(' '), r.label); });
    var more = helpLink('…'), moving = false;
    more.className = 'tkt-shortcuts-more';
    hint.append(rest, more);
    // the arrows' line, added once, also later by a widget such as a treegrid drawn after load
    keys.hintMove = function () {
      if (moving) return;
      moving = true;
      item(rest, ['←', '↑', '↓', '→'], 'move'); item(rest, ['↵'], 'select');
      if (!hint.parentNode) right.appendChild(hint);
      clip();
    };
    if (cursorItems().length || document.querySelector('table.tkt-treegrid')) keys.hintMove();
    [].slice.call(box.querySelectorAll(':scope > .pull-right')).forEach(function (p) {
      if (p.querySelector('a[href*="fossil-scm.org"]')) p.remove(); else right.appendChild(p);
    });
    if (rest.children.length || help) right.appendChild(hint);
    box.insertBefore(right, box.firstChild);
    function clip() { more.hidden = rest.scrollWidth <= rest.clientWidth; }
    clip();
    window.addEventListener('resize', clip);
  }

  // menus: the header's dropdowns, the logo's and the main menu groups', each opened by its button

  function menuOf(button) { return button.parentElement.querySelector(':scope > nav.tkt-drop'); }
  function menuOpen(nav) { return nav.style.display === 'block'; }
  function menuEntries(nav) {
    return [].filter.call(nav.querySelectorAll(':scope > a, :scope > .tkt-subdrop > a'), keys.visible);
  }
  // the innermost open menu, or null
  function menuCurrent() {
    var open = [].filter.call(document.querySelectorAll('nav.tkt-drop'), menuOpen);
    return open.filter(function (n) { return !open.some(function (m) { return m !== n && n.contains(m); }); })[0] || null;
  }
  // open the button's menu, if shut, with focus on its first entry
  function menuEnter(button) {
    var nav = menuOf(button);
    if (!nav) return;
    if (!menuOpen(nav)) button.click();
    var first = menuEntries(nav)[0];
    (first || button).focus({ preventScroll: true });
  }
  // a main menu group's dropdown button, the one link of a group with a single entry, or the logo menu's submenu button for the group
  function groupTarget(key) {
    var k = CSS.escape(key);
    return [].filter.call(document.querySelectorAll('.mainmenu li[data-tkt-drop="' + k + '"] > a[aria-haspopup], .mainmenu li[data-tkt-group="' + k + '"] > a'), keys.visible)[0]
      || document.querySelector('header .logo .tkt-subdrop[data-tkt-logo-k="' + k + '"] > a[aria-haspopup]');
  }
  // a main menu group opened with the focus on its first entry; a group of one entry has its link focused, not followed
  ui.menuGroup = function (key) {
    var b = groupTarget(key);
    if (!b) return;
    if (b.closest('.tkt-subdrop')) { ui.siteMenu(); menuEnter(b); return; }
    var r = b.getBoundingClientRect();
    if (r.top < 0 || r.bottom > window.innerHeight) window.scrollTo({ top: 0, behavior: 'instant' });
    if (b.getAttribute('aria-haspopup')) menuEnter(b); else b.focus({ preventScroll: true });
  };

  // the logo's menu, the page jumping to the top first when the logo is out of view
  ui.siteMenu = function () {
    var b = document.querySelector('header .logo .tkt-logo[aria-haspopup]');
    if (!b || !menuOf(b)) return;
    var r = b.getBoundingClientRect();
    if (r.top < 0 || r.bottom > window.innerHeight) window.scrollTo({ top: 0, behavior: 'instant' });
    menuEnter(b);
  };

  // in an open menu the arrows move over its entries, right opens a submenu, left and up past the first entry go back out
  keys.layer('menu', function (e) {
    var b = document.activeElement;
    if (e.key === 'Enter' && b && b.matches('header a[aria-haspopup]')) { menuEnter(b); return true; }
    var nav = /^Arrow/.test(e.key) && !e.shiftKey && menuCurrent();
    if (!nav) return false;
    var items = menuEntries(nav), at = items.indexOf(b), parent = nav.parentElement;
    var sub = parent.classList.contains('tkt-subdrop'), button = parent.querySelector(':scope > a[aria-haspopup]');
    if (e.key === 'ArrowUp' && at === 0 && !sub && button) { button.click(); button.focus(); }
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') keys.move(items, b, e.key === 'ArrowDown' ? 1 : -1, true);
    else if (e.key === 'ArrowRight' && at >= 0 && items[at].getAttribute('aria-haspopup')) menuEnter(items[at]);
    else if (e.key === 'ArrowLeft' && sub && button) { button.click(); button.focus(); }
    return true;
  }, [[['↵'], 'open a header menu'], [['↑', '↓', '→', '←'], 'walk a menu, into and out of submenus']]);

  // the bar: the logo and the main menu's buttons, left to right; up from the page's top item reaches it, down goes back

  function barItems() {
    return [].filter.call(document.querySelectorAll('header .logo .tkt-logo, .mainmenu > ul > li > a'), keys.visible);
  }
  // the submenu row under the bar, when the page has one: up from the page stops there first
  function subItems() {
    // in the order shown, which css order sets apart from the page's own, as for an action's flyout among the groups
    return [].filter.call(document.querySelectorAll('.container > .submenu a[href], .container > .submenu button'), function (el) {
      return keys.visible(el) && !el.closest('.tkt-submenu-group-menu');
    }).sort(function (a, b) {
      var p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
      return Math.abs(p.top - q.top) > p.height / 2 ? p.top - q.top : p.left - q.left;
    });
  }
  // a submenu group's dropdown, and an action's sink flyout inside one: its button, its menu and whether it is open
  var GROUP = 'tkt-submenu-group', GROUP_OPEN = 'tkt-submenu-group-open';
  function groupBtn(box) { return box.querySelector(':scope > .tkt-submenu-group-btn'); }
  function groupEntries(box) {
    var menu = box.querySelector(':scope > .tkt-submenu-group-menu');
    return menu ? [].filter.call(menu.children, keys.visible).map(function (el) { return el.classList.contains(GROUP) ? groupBtn(el) : el; }) : [];
  }
  function groupOpen(box, on) {
    if (box.classList.contains(GROUP_OPEN) === on) return;
    box.classList.toggle(GROUP_OPEN, on);
    groupBtn(box).setAttribute('aria-expanded', String(on));
    ui.groupFit(box);
  }
  // a flyout opens on the right always, as right is the key that enters it; its parent menu moves left to make room
  ui.groupFit = function (box) {
    var parent = box.parentElement && box.parentElement.closest('.tkt-submenu-group-menu');
    if (!parent) return;
    parent.style.transform = '';
    var menu = box.querySelector(':scope > .tkt-submenu-group-menu');
    if (!box.classList.contains(GROUP_OPEN) || !menu) return;
    var over = menu.getBoundingClientRect().right - (document.documentElement.clientWidth - 8);
    if (over > 0) parent.style.transform = 'translateX(' + -Math.ceil(over) + 'px)';
  };
  function groupsShut() { document.querySelectorAll('.container > .submenu .' + GROUP_OPEN).forEach(function (b) { groupOpen(b, false); }); }
  var barFrom = null;
  function barEnter(from) {
    var items = subItems().length ? subItems() : barItems();
    if (!items.length) return;
    barFrom = from; cursorMark(null);
    keys.nearestX(items, from.getBoundingClientRect().left).focus();
  }
  keys.bar = barEnter;
  // down out of the header rows: back to where the page was, else its first item in view, else a frame
  function barLeave(b) {
    var page = cursorItems(), cards = navCards();
    var back = page.indexOf(barFrom) >= 0 || (cards && cards.indexOf(barFrom) >= 0) ? barFrom : cards ? cardInView(cards) : firstInView(page);
    groupsShut();
    b.blur();
    if (barFrom && barFrom.tagName === 'IFRAME' && barFrom._tktEnter) barFrom._tktEnter();
    else if (back) cursorMark(back); else frameEnter();
  }
  // a frame or treegrid that takes the arrows itself, as an irc console does, entered when the page has no items of its own
  function frameEnter() {
    var f = [].filter.call(document.querySelectorAll('iframe.tkt-frame, table.tkt-treegrid'), function (x) { return x._tktEnter && keys.visible(x); })[0];
    if (f) f._tktEnter();
    return !!f;
  }
  keys.layer('bar', function (e) {
    var items = barItems(), b = document.activeElement;
    if (!/^Arrow/.test(e.key) || e.shiftKey || items.indexOf(b) < 0) return false;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') keys.move(items, b, e.key === 'ArrowLeft' ? -1 : 1, true);
    else if (e.key === 'ArrowDown') {
      var sub = subItems();
      if (sub.length) keys.nearestX(sub, b.getBoundingClientRect().left).focus(); else barLeave(b);
    }
    return true;
  }, [[['←', '→'], 'walk the header bar; ↓ to the submenu or back to the page']]);
  // in a submenu group's dropdown the arrows walk its entries: right opens a sink flyout, left and Escape go back out a level
  keys.layer('group', function (e) {
    var b = document.activeElement, box = b && b.closest && b.closest('.container > .submenu .' + GROUP);
    if (e.shiftKey || !/^(Arrow|Escape$)/.test(e.key)) return false;
    // from a chip's inline button, up and down go on from its menu row
    b = (b && b.closest && b.closest('.tkt-chip-menurow')) || b;
    // a dropdown opened without taking focus, as a click leaves it in some browsers, takes the keys while it is open
    var open = !box && document.querySelector('.container > .submenu :is(.tkt-bar-handle, .tkt-bar-flhs, .tkt-bar-lhs, .tkt-bar-rhs, .tkt-bar-frhs) > .' + GROUP_OPEN);
    if (open) {
      if (e.key === 'Escape') { groupsShut(); groupBtn(open).focus(); return true; }
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return false;
      var ends = groupEntries(open);
      cursorMark(null);
      if (ends.length) ends[e.key === 'ArrowDown' ? 0 : ends.length - 1].focus();
      return true;
    }
    if (!box) return false;
    var own = b === groupBtn(box), inner = own ? box.parentElement.closest('.' + GROUP) : box;
    if (own && !inner) {
      if (e.key !== 'ArrowDown' && !(e.key === 'Escape' && box.classList.contains(GROUP_OPEN))) return false;
      if (e.key === 'Escape') { groupOpen(box, false); return true; }
      cursorMark(null);
      groupOpen(box, true);
      var first = groupEntries(box)[0];
      if (first) first.focus();
      return true;
    }
    var items = groupEntries(inner), sub =b.parentElement.classList.contains(GROUP) && b.parentElement !== inner ? b.parentElement : null;
    var outer = inner.parentElement.closest('.' + GROUP);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') keys.move(items, b, e.key === 'ArrowDown' ? 1 : -1, true);
    else if (e.key === 'ArrowRight' && sub) { groupOpen(sub, true); var f = groupEntries(sub)[0]; if (f) f.focus(); }
    else if (e.key === 'ArrowLeft' && outer) { groupOpen(inner, false); groupBtn(inner).focus(); }
    else if (e.key === 'Escape' && outer) { groupOpen(inner, false); groupBtn(inner).focus(); }
    else if (e.key !== 'ArrowRight' || !outer) { groupsShut(); groupBtn(outer || inner).focus(); }
    return true;
  }, [[['↓'], 'open a submenu group'], [['↑', '↓', '→', '←'], 'walk its entries, into and out of an action\'s sinks'], [['Esc'], 'close it']]);
  keys.layer('submenu', function (e) {
    var items = subItems(), b = document.activeElement;
    if (!/^Arrow/.test(e.key) || e.shiftKey || items.indexOf(b) < 0) return false;
    groupsShut();
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') keys.move(items, b, e.key === 'ArrowLeft' ? -1 : 1, true);
    else if (e.key === 'ArrowUp') { var bar = barItems(); if (bar.length) keys.nearestX(bar, b.getBoundingClientRect().left).focus(); }
    else barLeave(b);
    return true;
  }, [[['←', '→'], 'walk the submenu; ↑ to the header bar, ↓ back to the page']]);

  // a table of contents: from a focused link, the arrows walk its shown links, and Home and End jump to its ends; past an end, out to the page
  keys.layer('toc', function (e) {
    var b = document.activeElement, nav = b && b.closest && b.closest('nav.tkt-toc');
    if (!nav || e.shiftKey || !/^(Arrow|Home$|End$)/.test(e.key)) return false;
    var links = [].filter.call(nav.querySelectorAll('ol a'), keys.visible);
    if (e.key === 'Home' || e.key === 'End') { var to = links[e.key === 'Home' ? 0 : links.length - 1]; if (to) to.focus(); return true; }
    var step = e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? -1 : 1, at = links.indexOf(b) + step;
    if (at >= 0 && at < links.length) { links[at].focus(); return true; }
    var page = cursorItems();
    b.blur();
    if (page.length) cursorMark(cursorCurrent(page) || firstInView(page)); else frameEnter();
    return true;
  }, [[['↑', '↓', '←', '→'], 'walk a table of contents'], [['Home', 'End'], 'its first or last entry']]);

  // a treegrid: from a focused row, its own keys walk, open and close its rows
  keys.layer('treegrid', function (e) {
    var b = document.activeElement, t = b && b.closest && b.closest('table.tkt-treegrid');
    if (!t || !t._tktKey || e.shiftKey || b.tagName !== 'TR') return false;
    return t._tktKey(e, b);
  }, [
    [['↑', '↓'], 'in a tree table, previous / next row; ↑ from the top to the header bar'], [['Home', 'End'], 'its first or last row'],
    [['→'], 'open a folder, or into it'], [['←'], 'close a folder, or up to its parent'], [['Space'], 'open or close a folder'],
    [['↵'], 'open the row\'s page'], [['*', '-'], 'open or close every folder']
  ]);

  // the cursor: over the page's items, laid out in columns by where they sit; on a table row, a stop cursor walks its cells

  // a container of class tkt-nav opts its children in as items; class tkt-nav-skip keeps one out
  var ITEMS = '.tkt-ticket[data-tkt-id], table.report tbody tr, table.report tr:has(> td), li.tkt-search-hit, .content ol > li:has(> p > a), .tkt-nav > *';
  var cursorEl = null, cursorId = null, stopAt = -1;
  function cursorItems() {
    return [].filter.call(document.querySelectorAll(ITEMS), function (el) {
      var r = el.getBoundingClientRect(), up = el.parentElement && el.parentElement.closest(ITEMS);
      return r.width && r.height && !el.closest('dialog') && !up && !el.classList.contains('tkt-nav-skip');
    });
  }
  function firstInView(items) { return items.filter(function (el) { return el.getBoundingClientRect().top >= 0; })[0] || items[0]; }
  // the cursor's item, found again by its ticket id when the page has redrawn it
  function cursorCurrent(items) {
    if (cursorEl && items.indexOf(cursorEl) >= 0) return cursorEl;
    return cursorId ? items.filter(function (el) { return el.getAttribute('data-tkt-id') === cursorId; })[0] || null : null;
  }
  function columns(items) {
    var cols = [];
    items.forEach(function (el) {
      var r = el.getBoundingClientRect(), col = cols.filter(function (c) { return Math.abs(c.x - r.left) < 24; })[0];
      if (!col) cols.push(col = { x: r.left, items: [] });
      col.items.push(el);
    });
    cols.sort(function (a, b) { return a.x - b.x; });
    cols.forEach(function (c) { c.items.sort(function (a, b) { return a.getBoundingClientRect().top - b.getBoundingClientRect().top; }); });
    return cols;
  }
  // a row's stops: each cell, or each of its links and buttons when it holds several
  function rowStops(tr) {
    var out = [];
    [].forEach.call(tr.cells, function (c) {
      var own = [].filter.call(c.querySelectorAll('a[href], button'), keys.visible);
      if (own.length > 1) out.push.apply(out, own); else out.push(c);
    });
    return out;
  }
  // the stop under the stop cursor, which keeps its place as the cursor moves between rows
  function stopCurrent() {
    var stops = cursorEl && cursorEl.tagName === 'TR' ? rowStops(cursorEl) : [];
    if (stopAt >= stops.length) stopAt = stops.length - 1;
    return stopAt >= 0 ? stops[stopAt] : null;
  }
  function stopMark() {
    [].forEach.call(document.querySelectorAll('.tkt-nav-cell'), function (c) { c.classList.remove('tkt-nav-cell'); });
    var stop = stopCurrent();
    if (stop) { stop.classList.add('tkt-nav-cell'); stop.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  }
  function cursorMark(el) {
    [].forEach.call(document.querySelectorAll('.tkt-nav-cursor'), function (c) { if (c !== el) c.classList.remove('tkt-nav-cursor'); });
    if (cardIn) { cardIn.classList.remove('tkt-nav-in'); cardIn = null; }
    cursorEl = el; cursorId = el ? el.getAttribute('data-tkt-id') : null;
    if (!el) stopAt = -1;
    stopMark();
    if (!el) return;
    el.classList.add('tkt-nav-cursor');
    document.dispatchEvent(new CustomEvent('tkt-nav-cursor', { detail: el }));
    var r = el.getBoundingClientRect();
    // a card taller than the window shows its top, where its label is
    if (el.classList.contains('tkt-card') && r.height > window.innerHeight) { if (r.top < 0 || r.top > window.innerHeight - 48) el.scrollIntoView({ block: 'start' }); }
    else if (r.top < 0 || r.bottom > window.innerHeight || r.left < 0 || r.right > window.innerWidth) el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  // stacked cards: top-level cards in one column work like menu entries; entered, a card walks its items, then scrolls to its end
  var CARD_SKIP = '.tkt-spa-card, .tkt-nav, dialog, .tkt-quake-modal';
  function navCards() {
    var cards = [].filter.call(document.querySelectorAll('.tkt-card'), function (c) {
      var r = c.getBoundingClientRect();
      return r.width && r.height && !(c.parentElement && c.parentElement.closest('.tkt-card')) && !c.closest(CARD_SKIP);
    });
    if (cards.length < 2) return null;
    var x = cards[0].getBoundingClientRect().left;
    if (cards.some(function (c) { return Math.abs(c.getBoundingClientRect().left - x) >= 24; })) return null;
    return cards.sort(function (a, b) { return a.getBoundingClientRect().top - b.getBoundingClientRect().top; });
  }
  function cardItems(card, items) { return items.filter(function (el) { return el !== card && card.contains(el); }); }
  function cardInView(cards) { return cards.filter(function (c) { return c.getBoundingClientRect().bottom > 48; })[0] || cards[0]; }
  // the card entered with no item under the cursor, which the arrows scroll through
  var cardIn = null;
  function cardEnter(card) { cursorMark(card); cardIn = card; card.classList.add('tkt-nav-in'); }
  function cardStep() { return Math.max(80, Math.round(window.innerHeight * 0.4)); }
  // down past the last item: scroll while the card's end is below the fold, then the next card
  function cardDown(card, cards) {
    if (card.getBoundingClientRect().bottom > window.innerHeight - 8) { window.scrollBy(0, cardStep()); return; }
    var next = cards[cards.indexOf(card) + 1];
    if (next) cursorMark(next);
  }
  // a card's lines: its focusables grouped by the heading, list item, row or paragraph each sits in, in page order
  var FOCUSABLE = ':is(a[href], button, summary, [tabindex]):not([tabindex="-1"])';
  var LINE = 'h1, h2, h3, h4, h5, h6, li, tr, p, dt, dd, summary, .tkt-card-label';
  function cardLines(card) {
    var lines = [], at = new Map();
    [].forEach.call(card.querySelectorAll(FOCUSABLE), function (f) {
      if (!keys.visible(f) || f.disabled || f.closest(CARD_SKIP)) return;
      var b = f.parentElement.closest(LINE);
      if (!b || !card.contains(b)) b = f;
      if (!at.has(b)) { at.set(b, []); lines.push(at.get(b)); }
      at.get(b).push(f);
    });
    return lines;
  }
  function lineFocus(f) { f.focus({ preventScroll: true }); focusMark(f); f.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  // from the card level into its lines, at the first one in view
  function linesEnter(card) {
    var lines = cardLines(card), first = lines.filter(function (l) { return l[0].getBoundingClientRect().top >= 0; })[0] || lines[0];
    cardEnter(card);
    if (first) lineFocus(first[0]);
    return !!first;
  }
  // the entered card's dashed outline moves to whatever takes focus inside it
  function focusMark(el) {
    [].forEach.call(document.querySelectorAll('.tkt-nav-focus'), function (x) { if (x !== el) x.classList.remove('tkt-nav-focus'); });
    if (el && cardIn && cardIn !== el && cardIn.contains(el)) el.classList.add('tkt-nav-focus');
  }
  document.addEventListener('focusin', function (e) { focusMark(e.target); });
  document.addEventListener('focusout', function (e) { if (e.target.classList) e.target.classList.remove('tkt-nav-focus'); });
  function linesLeave(card) { if (document.activeElement) document.activeElement.blur(); focusMark(null); cursorMark(card); }
  keys.layer('card', function (e) {
    var f = document.activeElement, card = cardIn;
    if (!card || !f || f === document.body || !card.contains(f) || e.shiftKey || !/^(Arrow|Escape$)/.test(e.key)) return false;
    if (document.querySelector('dialog[open]')) return false;
    var lines = cardLines(card), li = -1, fi = -1;
    lines.forEach(function (l, i) { var j = l.indexOf(f); if (j >= 0) { li = i; fi = j; } });
    if (li < 0) return false;
    var line = lines[li];
    if (e.key === 'Escape' || (e.key === 'ArrowLeft' && fi === 0)) linesLeave(card);
    else if (e.key === 'ArrowLeft') lineFocus(line[fi - 1]);
    else if (e.key === 'ArrowRight') { if (fi < line.length - 1) lineFocus(line[fi + 1]); }
    else if (e.key === 'ArrowUp') { if (li > 0) lineFocus(lines[li - 1][0]); else linesLeave(card); }
    else if (e.key === 'ArrowDown') {
      var next = lines[li + 1];
      if (next && next[0].getBoundingClientRect().top > window.innerHeight + cardStep()) window.scrollBy(0, cardStep());
      else if (next) lineFocus(next[0]);
      else { f.blur(); focusMark(null); cardDown(card, navCards() || [card]); }
    }
    return true;
  }, [[['↑', '↓'], 'in an entered card, step between its lines'], [['←', '→'], 'along a line\'s links and buttons; ← from its first leaves the card']]);
  // the card-level keys; false leaves the key to the item cursor
  function cardKeys(e, cards, items, cur) {
    var card = cursorEl && cards.indexOf(cursorEl) >= 0 ? cursorEl : null;
    if (card && cardIn === card) {
      var top = card.getBoundingClientRect().top;
      if (e.key === 'ArrowDown') cardDown(card, cards);
      else if (e.key === 'ArrowUp') {
        var line = cardLines(card).filter(function (l) { var t = l[0].getBoundingClientRect().top; return t >= 0 && t < window.innerHeight; }).slice(-1)[0];
        if (line) { lineFocus(line[0]); return true; }
        var last = cardItems(card, items).slice(-1)[0];
        if (top < 0 && !(last && last.getBoundingClientRect().top >= 0)) window.scrollBy(0, -Math.min(cardStep(), -top));
        else cursorMark(last || card);
      }
      else if (e.key === 'ArrowLeft' || e.key === 'Escape') cursorMark(card);
      else if (e.key === 'Enter') return false;
      return true;
    }
    if (card) {
      var at = cards.indexOf(card);
      if (e.key === 'ArrowUp') { if (at === 0) barEnter(card); else cursorMark(cards[at - 1]); }
      else if (e.key === 'ArrowDown') cursorMark(cards[Math.min(cards.length - 1, at + 1)]);
      else if (e.key === 'ArrowRight' || e.key === 'Enter') { var own0 = cardItems(card, items)[0]; if (own0) cursorMark(own0); else if (!linesEnter(card)) cardEnter(card); }
      else if (e.key === 'Escape') { cursorMark(null); return false; }
      return true;
    }
    var inside = cur && cards.filter(function (c) { return c.contains(cur); })[0];
    if (!inside) {
      if (cur || e.key === 'Escape' || e.key === 'Enter') return false;
      cursorMark(cardInView(cards));
      return true;
    }
    var own = cardItems(inside, items), ri = own.indexOf(cur), stops = cur.tagName === 'TR' && stopAt >= 0;
    if (e.key === 'Escape' && !stops) { cursorMark(inside); return true; }
    if (e.key === 'ArrowLeft' && !stops) { cursorMark(inside); return true; }
    if (e.key === 'ArrowUp') { cursorMark(ri > 0 ? own[ri - 1] : inside); return true; }
    if (e.key === 'ArrowDown') {
      if (ri < own.length - 1) cursorMark(own[ri + 1]);
      else { cardEnter(inside); cardDown(inside, cards); }
      return true;
    }
    return false;
  }
  // enter on an item: a click on it, which a board's card takes, else its first link
  function select(el) {
    var target = el.querySelector('.tkt-kanban-svg-body') || el;
    var ev = new MouseEvent('click', { bubbles: true, cancelable: true, view: window });
    target.dispatchEvent(ev);
    if (ev.defaultPrevented || el instanceof SVGElement) return;
    var link = el.querySelector('a[href]');
    if (link) link.click();
  }
  var pressed = null;
  document.addEventListener('pointerdown', function (e) { pressed = e.target.closest && e.target.closest('button, a'); }, true);
  keys.layer('cursor', function (e) {
    var t = e.target;
    if (!/^(Arrow|Enter$|Escape$)/.test(e.key) || e.shiftKey) return false;
    // a link or button keeps the arrows only when the keys put the focus there, not a click
    if (keys.typing(t) || /^(BUTTON|A)$/.test(t.tagName) && t !== pressed || document.querySelector('dialog[open]')) return false;
    var items = cursorItems(), cur = cursorCurrent(items), cards = navCards();
    if (cards && cardKeys(e, cards, items, cur)) return true;
    var stop = cur === cursorEl ? stopCurrent() : null;
    // escape steps out, the stop cursor first, and is left for the page's other escape handlers too
    if (e.key === 'Escape') { if (stop) { stopAt = -1; stopMark(); } else if (cur) cursorMark(null); return false; }
    if (e.key === 'Enter') {
      if (!cur) return false;
      var own = stop && (stop.matches('a[href], button') ? stop : stop.querySelector('a[href], button'));
      if (own) own.click(); else select(cur);
      return true;
    }
    if (!items.length) return e.key === 'ArrowDown' && frameEnter();
    if (!cur) { cursorMark(firstInView(items)); return true; }
    if (cur.tagName === 'TR' && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
      stopAt = Math.max(-1, Math.min(rowStops(cur).length - 1, stopAt + (e.key === 'ArrowLeft' ? -1 : 1)));
      stopMark();
      return true;
    }
    var cols = columns(items), ci = 0, ri = 0;
    cols.forEach(function (c, i) { var j = c.items.indexOf(cur); if (j >= 0) { ci = i; ri = j; } });
    var col = cols[ci].items;
    if (e.key === 'ArrowUp') { if (ri === 0) barEnter(cur); else cursorMark(col[ri - 1]); return true; }
    if (e.key === 'ArrowDown') { cursorMark(col[Math.min(col.length - 1, ri + 1)]); return true; }
    var step = e.key === 'ArrowLeft' ? -1 : 1, y = cur.getBoundingClientRect().top;
    for (var k = ci + step; k >= 0 && k < cols.length; k += step) {
      var near = cols[k].items.slice().sort(function (a, b) { return Math.abs(a.getBoundingClientRect().top - y) - Math.abs(b.getBoundingClientRect().top - y); })[0];
      if (near) { cursorMark(near); break; }
    }
    return true;
  }, [
    [['↑', '↓', '←', '→'], 'move over tickets, rows and cards; ↑ from the top to the header bar'],
    [['↑', '↓', '→', '←'], 'on a page of stacked cards, step between them; → enters one, ↓ walks and scrolls it, ← steps back out'],
    [['←', '→'], 'on a row, walk its cells and buttons'],
    [['↵', 'Esc'], 'open what the cursor is on; step back out']
  ]);
  document.addEventListener('pointerdown', function () { if (cursorEl) cursorMark(null); });

  // the shortcut keys come last, so a menu, the bar or the cursor keeps the keys it uses
  keys.layer('shortcuts', keys.plain);
  keys.help('Chords', [[['Ctrl', 'Shift', 'key'], 'any shortcut above, even where a menu or the cursor holds the key; never while typing']]);

  // after every deferred script, so the functions other plugins' shortcuts name are there to find
  if (document.readyState === 'complete') footerHint(); else window.addEventListener('load', footerHint);
})();
