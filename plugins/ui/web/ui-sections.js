// ui.js's section handles, rails and lamps, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var GROUPS = _.GROUPS;
  var HEADS = _.HEADS;
  var PILCROW = _.PILCROW;
  var SUBMENU_AT = _.SUBMENU_AT;
  var TFORM_TAGS = _.TFORM_TAGS;
  function actionLabel() { return _.actionLabel.apply(this, arguments); }
  function cardUrn() { return _.cardUrn.apply(this, arguments); }
  function editText() { return _.editText.apply(this, arguments); }
  function fieldActions() { return _.fieldActions.apply(this, arguments); }
  function firstTag() { return _.firstTag.apply(this, arguments); }
  function fitting() { return _.fitting.apply(this, arguments); }
  function hasTag() { return _.hasTag.apply(this, arguments); }
  function mdSections() { return _.mdSections.apply(this, arguments); }
  function pageUrn() { return _.pageUrn.apply(this, arguments); }
  function retitleSection() { return _.retitleSection.apply(this, arguments); }
  function sectionShown() { return _.sectionShown.apply(this, arguments); }
  function sectionUrns() { return _.sectionUrns.apply(this, arguments); }
  function stepActions() { return _.stepActions.apply(this, arguments); }
  function submenuSvg() { return _.submenuSvg.apply(this, arguments); }
  function tformChip() { return _.tformChip.apply(this, arguments); }
  function urnActionsMenu() { return _.urnActionsMenu.apply(this, arguments); }
  // a menu entry whose own menu opens beside it, on hover or the right arrow, its arrow keys moving within and back out; icon an svg's markup or an element
  ui.flyout = function (name, icon, items) {
    var sub = document.createElement('span'), subMenu = document.createElement('span'), label = document.createElement('span');
    sub.className = 'tkt-urn-actions-sub';
    label.className = 'tkt-urn-actions-sub-label';
    if (typeof icon === 'string') label.innerHTML = icon; else if (icon) label.append(icon);
    label.append(actionLabel(name));
    // the tooltip on the label, since one on the entry would show over its whole submenu
    label.title = name;
    subMenu.className = 'tkt-urn-actions-menu tkt-urn-actions-submenu';
    subMenu.setAttribute('role', 'menu');
    sub.append(label, subMenu);
    sub.setAttribute('role', 'menuitem');
    sub.setAttribute('aria-haspopup', 'menu');
    sub.tabIndex = -1;
    function subItems() { return [].slice.call(subMenu.children); }
    sub.addEventListener('keydown', function (e) {
      if (e.target !== sub || ['ArrowRight', 'Enter', ' '].indexOf(e.key) < 0) return;
      e.preventDefault(); e.stopPropagation();
      if (subItems().length) subItems()[0].focus();
    });
    subMenu.addEventListener('keydown', function (e) {
      var list = subItems(), i = list.indexOf(document.activeElement), k = e.key;
      if (k === 'ArrowDown' || k === 'ArrowUp') list[(i + (k === 'ArrowDown' ? 1 : -1) + list.length) % list.length].focus();
      else if (k === 'Home' || k === 'End') list[k === 'Home' ? 0 : list.length - 1].focus();
      else if (k === 'ArrowLeft' || k === 'Escape') sub.focus();
      else return;
      e.preventDefault(); e.stopPropagation();
    });
    // hovering a flyout takes focus, so a sibling held open by focus collapses
    sub.addEventListener('mouseenter', function () { if (!sub.contains(document.activeElement)) sub.focus({ preventScroll: true }); });
    subMenu.addEventListener('mouseover', function (e) { var it = e.target.closest('[role=menuitem]'); if (it && it.parentNode === subMenu) it.focus({ preventScroll: true }); });
    items.forEach(function (it) {
      it.tabIndex = -1;
      it.setAttribute('role', 'menuitem');
      if (it.title && !it.querySelector(':scope > :is(.tkt-urn-action-label, .tkt-urn-actions-sub-label)')) _.labelled(it, it.title);
      subMenu.append(it);
    });
    return sub;
  };
  // a section's handle: a pilcrow that opens its menu, its permalink first, then Structure, Content and Annotate submenus
  function sectionHandle(el, u) {
    var box = urnActionsMenu('handle'), btn = box.querySelector('.tkt-urn-actions-btn'), menu = box.querySelector('.tkt-urn-actions-menu');
    box.classList.add('tkt-section-handle');
    var ref = ui.sectionRef(u.kind, u.params.at);
    box.ref = ' ' + ref;
    btn.innerHTML = PILCROW;
    btn.title = 'Section';
    btn.setAttribute('aria-label', 'Section');
    // full paths, since fossil's base tag would resolve a bare hash against another page
    var href = location.pathname + location.search + '#' + el.id, perm = ui.iconButton('hash', 'Permalink', href);
    perm.classList.add('tkt-section-permalink');
    // a plain click copies the full address and puts it in the address bar; a modified click still opens the link
    perm.addEventListener('click', function (e) {
      if (e.target.closest('.tkt-section-ref')) { e.preventDefault(); e.stopPropagation(); return; }
      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      history.replaceState(null, '', href);
      ui.copy(perm.href).then(function (ok) { ui.toast(ok ? 'Permalink copied' : 'Could not copy the permalink', ok ? 'success' : 'warning', 2000); });
    });
    box.add(perm);
    var remark = Object.assign(document.createElement('span'), { className: 'tkt-section-ref' });
    remark.dataset.ref = '(' + ref + ')';
    perm.append(remark);
    _.builtin(perm);
    // a session item leads the local ones, after the builtin entries
    box.session = function (item) {
      box.add(item);
      if (item.parentNode !== menu) return;
      var at = menu.firstElementChild;
      while (at && at.classList.contains('tkt-menu-builtin')) at = at.nextElementSibling;
      if (at !== item) menu.insertBefore(item, at);
    };
    // a named submenu entry, hidden until its first item, whose arrow keys go in from the entry, move within it, and come back out
    function submenu(name, kind, at) {
      var sub = ui.flyout(name, submenuSvg(kind), []), subMenu = sub.querySelector('.tkt-urn-actions-submenu');
      sub.hidden = true;
      subMenu.classList.add('tkt-urn-actions-' + kind);
      menu.append(sub);
      var items = [];
      return function (item) {
        item.tabIndex = -1;
        item.setAttribute('role', 'menuitem');
        box.unrefLabels(item);
        if (item.title && !item.querySelector(':scope > :is(.tkt-urn-action-label, .tkt-urn-actions-sub-label)')) _.labelled(item, box.unref(item.title));
        items.push(item);
        var nested = items.length >= (at || SUBMENU_AT);
        items.forEach(function (it) { if (nested) subMenu.append(it); else sub.before(it); });
        sub.hidden = !nested;
      };
    }
    box.structure = submenu('Structure', 'structure');
    box.topology = submenu('Topology', 'topology');
    box.content = box.add;
    box.tools = submenu('Tools', 'tools', 1);
    box.prompts = submenu('Prompts', 'prompts');
    box.roles = box.add;
    return box;
  }
  // a section's Structure items as icon buttons, kept in step with its menu, which may fill after the chip is drawn
  function sectionActs(handle) {
    var out = document.createElement('span'), sub = handle.querySelector('.tkt-urn-actions-structure');
    out.className = 'tkt-dtree-acts tkt-section-acts';
    function fill() {
      out.replaceChildren();
      [].forEach.call(sub ? sub.querySelectorAll(':scope > :not(.tkt-section-nudge-item)') : [], function (item) {
        var label = item.title || item.textContent.trim(), icon = item.querySelector('.tkt-ui-icon, img'), btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'tkt-ui-iconbtn tkt-dtree-act';
        btn.title = label;
        btn.setAttribute('aria-label', label);
        if (icon) btn.append(icon.cloneNode(true));
        btn.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); item.click(); });
        out.append(btn);
      });
    }
    fill();
    if (sub) new MutationObserver(fill).observe(sub, { childList: true });
    return out;
  }
  // a section's grip: drags it anywhere in its body, saved with a toast
  var sectionDragged = null;
  function sectionGrip(el, u) {
    var grip = document.createElement('span');
    grip.className = 'tkt-dtree-grip tkt-section-grip';
    grip.title = 'Drag to move: Section';
    grip.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 5h.01M9 12h.01M9 19h.01M15 5h.01M15 12h.01M15 19h.01"/></svg>';
    grip.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); });
    grip.addEventListener('pointerdown', function (e) {
      if (e.button !== 0 || !el.parentElement._tktDrops) return;
      e.preventDefault();
      e.stopPropagation();
      var md = el.parentElement, drops = md._tktDrops, span = sectionSpan(el), mr = md.getBoundingClientRect();
      var src = document.createElement('div'), ghost = document.createElement('div'), dx = e.clientX - span.left, dy = e.clientY - span.top;
      src.className = 'tkt-section-source';
      src.style.cssText = 'top:' + (span.top - mr.top) + 'px;height:' + span.height + 'px';
      md.append(src);
      ghost.className = 'tkt-section-ghost';
      ghost.style.cssText = 'width:' + span.width + 'px;height:' + Math.min(span.height, 220) + 'px';
      ghost.append(el.querySelector('.tkt-section-title').cloneNode(true));
      document.body.append(ghost);
      function place(ev) { ghost.style.transform = 'translate(' + (ev.clientX - dx) + 'px,' + (ev.clientY - dy) + 'px)'; }
      place(e);
      sectionDragged = el;
      el.classList.add('tkt-section-dragging');
      document.documentElement.classList.add('tkt-section-dragging-on');
      function move(ev) { place(ev); drops.over(ev); }
      function up(ev) { end(); if (ev.type === 'pointerup') drops.drop(ev); else drops.clear(); sectionDragged = null; }
      function end() {
        src.remove();
        ghost.remove();
        document.removeEventListener('pointermove', move);
        document.removeEventListener('pointerup', up);
        document.removeEventListener('pointercancel', up);
        el.classList.remove('tkt-section-dragging');
        document.documentElement.classList.remove('tkt-section-dragging-on');
      }
      document.addEventListener('pointermove', move);
      document.addEventListener('pointerup', up);
      document.addEventListener('pointercancel', up);
    });
    sectionDrops(el.parentElement, u);
    sectionEdits(el.parentElement, u);
    return grip;
  }
  // in wysiwyg mode a click on a section's own text edits it in place as its markdown, saved through its section and the body drawn again
  function sectionEdits(md, u) {
    if (md._tktEdits) return;
    md._tktEdits = true;
    var secs = function () { return mdSections(md, String(new window.tkt.urn.Urn(u.kind, u.id))); };
    ui.md.edits(md, {
      read: function (chip) { return secs().read(chip); },
      write: function (chip, text) { return secs().write(chip, text); }
    }, {
      active: function (top) { return top.classList.contains('tkt-wysiwyg'); },
      skip: '.tkt-section-chip, .tkt-rail-ends, nav, .tkt-section-own',
      cells: 'table.tkt-md-table:not(.tkt-md-table-shut) :is(td, th)',
      items: 'li:not(.tkt-md-list-shut *)',
      wraps: '.tkt-md-cell, .tkt-fold-line',
      chrome: '.tkt-md-table-acts, .tkt-fold-more'
    });
  }
  function sectionSpan(h) { return ui.md.span(h); }
  // the whole body takes a dragged section: it lands at the chip boundary nearest the pointer, ahead of that chip or after the last
  function sectionDrops(md, u) {
    if (md._tktDrops) return;
    var line = document.createElement('div');
    line.className = 'tkt-section-drop-line';
    function clear() { line.remove(); [].forEach.call(md.querySelectorAll(':scope > .tkt-section-drop-into'), function (c) { c.classList.remove('tkt-section-drop-into'); delete c.dataset.dropLabel; }); }
    function within(d, c) { for (var n = d.nextElementSibling; n && !(n.matches(HEADS) && +n.tagName[1] <= +d.tagName[1]); n = n.nextElementSibling) if (n === c) return true; return false; }
    function spot(e) {
      var d = sectionDragged;
      if (!d || d.parentElement !== md) return null;
      var box = md.getBoundingClientRect();
      if (e.clientX < box.left - 40 || e.clientX > box.right + 40 || e.clientY < box.top - 40 || e.clientY > box.bottom + 40) return null;
      var cands = [].filter.call(md.querySelectorAll(':scope > .tkt-section-chip'), function (c) { return c !== d && c.offsetParent && !within(d, c); });
      if (!cands.length) return null;
      // over a section's pill, the drop goes into that section, last among its subsections
      var onto = cands.filter(function (c) { var r = c.querySelector(':scope > .tkt-pill').getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; })[0];
      if (onto && +onto.tagName[1] < 6) {
        var below = {};
        (function walk(n) { n.children.forEach(function (k) { below[k.id] = k; walk(k); }); })(mdSections(md, '').tree());
        return { chip: onto, into: true, onto: true, parent: below[onto.id] };
      }
      var at = 0, y = e.clientY, gap = Infinity, ends = cands.map(function (c) { return c.getBoundingClientRect().top - 6; }).concat([box.bottom]);
      ends.forEach(function (b, i) { if (Math.abs(y - b) < gap) { gap = Math.abs(y - b); at = i; } });
      // a boundary can close several sections at once: the pointer's distance in from the body's left picks how deep the drop lands
      var c = cands[at], p = cands[at - 1], parents = {}, nodes = {}, opts = [];
      (function walk(n) { n.children.forEach(function (k) { parents[k.id] = n; nodes[k.id] = k; walk(k); }); })(mdSections(md, '').tree());
      if (c) opts.push({ chip: c, below: false });
      for (var id = p && p.id; id; id = parents[id] && parents[id].id) {
        var hx = md.querySelector(':scope > [id="' + CSS.escape(id) + '"]');
        if (!hx || (c && +c.tagName[1] > +hx.tagName[1]) || (c && parents[id] === parents[c.id])) continue;
        opts.push({ chip: hx, below: true });
      }
      // a section with no subsections of its own takes the drop as its last, ahead of its end marker
      var kids = p && nodes[p.id] && nodes[p.id].children.filter(function (k) { return k.id !== d.id; });
      if (kids && !kids.length && +p.tagName[1] < 6) opts.push({ chip: p, into: true });
      var rank = function (o) { return +o.chip.tagName[1] + (o.into ? 1 : 0); };
      opts.sort(function (a, b) { return rank(a) - rank(b); });
      if (!opts.length) return null;
      var pick = Math.max(0, Math.min(opts.length - 1, Math.floor((e.clientX - box.left) / 48)));
      return Object.assign(opts[pick], { y: ends[at], depth: pick, parent: opts[pick].into ? nodes[opts[pick].chip.id] : parents[opts[pick].chip.id] });
    }
    function over(e) {
      var s = spot(e);
      clear();
      if (!s) return;
      var mr = md.getBoundingClientRect(), title = function (id) { var h = md.querySelector(':scope > [id="' + CSS.escape(id) + '"] .tkt-section-title'); return h ? h.textContent.trim() : id; };
      if (s.onto) {
        s.chip.classList.add('tkt-section-drop-into');
        s.chip.dataset.dropLabel = 'Move into: ' + title(s.chip.id) + ', last';
        return;
      }
      line.style.top = (s.y - mr.top) + 'px';
      line.style.left = (s.depth * 48) + 'px';
      line.dataset.label = 'Move here: ' + (s.into ? 'last in ' + title(s.chip.id) : (s.below ? 'after ' : 'before ') + title(s.chip.id) + (s.parent && s.parent.id ? ', in ' + title(s.parent.id) : ', top level'));
      if (line.parentElement !== md) md.append(line);
    }
    function drop(e) {
      var s = spot(e), d = sectionDragged;
      clear();
      if (!s) return;
      var secs = mdSections(md, String(new window.tkt.urn.Urn(u.kind, u.id))), parents = {};
      (function walk(n) { n.children.forEach(function (c) { parents[c.id] = n; walk(c); }); })(secs.tree());
      var nodes = {};
      (function walk(n) { n.children.forEach(function (c) { nodes[c.id] = c; walk(c); }); })(secs.tree());
      var parent = s.into ? nodes[s.chip.id] : parents[s.chip.id], from = parents[d.id];
      if (!parent || !from) return;
      var order = parent.children.map(function (c) { return c.id; }).filter(function (id) { return id !== d.id; });
      if (s.into) order.push(d.id); else order.splice(order.indexOf(s.chip.id) + (s.below ? 1 : 0), 0, d.id);
      if (parent === from && order.join() === from.children.map(function (c) { return c.id; }).join()) return;
      secs.change({ parent: parent.id, order: order, moved: d.id }).then(function () { sectionLanded(md, d.id); }, function () {});
    }
    md._tktDrops = { over: over, drop: drop, clear: clear };
  }
  // a moved section brought to the middle of the view, flashed, and its arrow, else its grip, focused so the next press goes on moving it
  function sectionLanded(md, id, arrow) {
    var h = md.querySelector(':scope > [id="' + CSS.escape(id) + '"]');
    if (!h) return;
    h.scrollIntoView({ behavior: 'smooth', block: 'center' });
    sectionShown(md, id, true);
    var to = arrow == null ? h.querySelector('.tkt-section-grip') : h.querySelectorAll('.tkt-section-nudge > button')[arrow];
    if (to) { if (!to.hasAttribute('tabindex') && to.tagName !== 'BUTTON') to.tabIndex = -1; to.focus({ preventScroll: true }); }
  }
  // a section's up and down arrows: urn actions running its urn;tool=self:move;n=-1 or n=1, labelled by its ref as compact is
  function sectionNudge(el, u) {
    var box = document.createElement('span'), ref = ui.sectionRef(u.kind, el.id, u.params.field);
    box.className = 'tkt-section-nudge';
    [['Up', 'chevron-up', -1], ['Down', 'chevron-down', 1]].forEach(function (d) {
      var urn = String(new window.tkt.urn.Urn(u.kind, u.id, null, Object.assign({}, u.params, { at: el.id, tool: 'self:move', n: String(d[2]) })));
      var b = ui.urnAction(urn, { icon: d[1], label: 'Move ' + d[0].toLowerCase() + ' ' + ref });
      // a chevron cropped to the stacked pair's 11 by 7 boxes, in place of the masked icon
      b.innerHTML = '<svg viewBox="4 6 16 12" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="' + (d[2] < 0 ? 'M6 15l6 -6l6 6' : 'M6 9l6 6l6 -6') + '"/></svg>';
      b.addEventListener('click', function (e) { e.stopPropagation(); });
      box.append(b);
    });
    return box;
  }
  // a section heading as a chip, its pill a bar: its handle, a pilcrow menu, the pencil that edits its title, then its title; its fold far right
  function sectionChip(el, a) {
    var name = document.createElement('span'), u = tkt.urn.load(el.getAttribute('data-urn') || ''), editable = u && window.tkt.rpc;
    name.className = 'tkt-section-title';
    name.title = 'Collapse or expand' + (editable ? ', or drag to move' : '') + ': Section';
    while (el.firstChild) name.append(el.firstChild);
    var pill = document.createElement('span'), bar = ui.bar(pill);
    bar.put('lhs', name);
    if (editable) {
      var pencil = ui.iconButton('pencil', 'Edit: Section title'), edit = editText(name, 'Section title', function (want) { return retitleSection(u, want); }, true);
      pencil.classList.add('tkt-section-pencil');
      pencil.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); edit(); });
      bar.put('flhs', pencil);
    }
    // a press on the title that moves becomes the grip's drag; one that stays put folds the section
    var press = null, dragged = false;
    name.addEventListener('pointerdown', function (e) {
      if (name.isContentEditable) return e.stopPropagation();
      e.stopPropagation();
      press = e.button === 0 && e;
      dragged = false;
    });
    name.addEventListener('pointermove', function (e) {
      var grip = el.querySelector('.tkt-section-grip');
      if (!press || !grip || Math.hypot(e.clientX - press.clientX, e.clientY - press.clientY) < 5) return;
      grip.dispatchEvent(new PointerEvent('pointerdown', { button: 0, clientX: press.clientX, clientY: press.clientY, bubbles: true }));
      press = null;
      dragged = true;
    });
    name.addEventListener('pointerup', function () { press = null; });
    name.addEventListener('click', function (e) {
      e.stopPropagation();
      if (name.isContentEditable) return;
      e.preventDefault();
      if (!dragged) fold.click();
      dragged = false;
    });
    pill.classList.add('tkt-pill');
    var fold = sectionFold(el);
    name.before(sectionToggle(fold));
    bar.put('handle', a);
    if (u && window.tkt.rpc) {
      var nudge = sectionNudge(el, u);
      bar.handle.prepend(sectionGrip(el, u));
      bar.put('rhs', sectionActs(a)).put('frhs', nudge);
      // the pilcrow's Structure menu offers the nudge buttons too, each item clicking its button
      [].forEach.call(nudge.children, function (b) {
        var item = document.createElement('button');
        item.type = 'button';
        item.className = 'tkt-ui-iconbtn tkt-section-nudge-item';
        item.title = b.title;
        item.append(ui.icon(/down/i.test(b.title) ? 'chevron-down' : 'chevron-up'));
        item.addEventListener('click', function (e) { e.preventDefault(); b.click(); });
        a.structure(item);
      });
    }
    bar.put('frhs', fold);
    el.append(pill);
  }
  // a heading as a section that folds, with its rail and the outline's reach, and nothing else: the chip adds its bar and menus over this
  function sectionFold(el) {
    var fold = document.createElement('button');
    fold.type = 'button'; fold.className = 'tkt-subcard-fold tkt-section-fold'; fold.title = 'Collapse: Section';
    fold.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6 -6l6 6"/></svg>';
    fold.setAttribute('aria-expanded', 'true');
    // the section runs to the next heading of its own level or higher; the rail's bullet stops at any heading
    fold.addEventListener('click', function (e) {
      e.preventDefault();
      var on = fold.getAttribute('aria-expanded') === 'true', lvl = e.detail === -1 ? 9 : +el.tagName[1], inner = 0;
      // unfolding leaves the body of a folded inner section hidden
      for (var n = el.nextElementSibling; n && !(n.matches(HEADS) && +n.tagName[1] <= lvl); n = n.nextElementSibling) {
        var head = n.matches(HEADS) ? +n.tagName[1] : 0;
        if (head && inner && head <= inner) inner = 0;
        n.classList.toggle('tkt-section-folded', on || !!inner);
        if (!on && !inner && head && n.classList.contains('tkt-section-chip-folded')) inner = head;
      }
      el.classList.toggle('tkt-section-chip-folded', on);
      var folds = el.parentElement._tktFolds = el.parentElement._tktFolds || {};
      if (on) folds[el.id] = e.detail === -1 ? -1 : 1; else delete folds[el.id];
      fold.setAttribute('aria-expanded', String(!on));
      fold.title = (on ? 'Expand' : 'Collapse') + ': Section';
      if (el.parentElement._tktRail) el.parentElement._tktRail();
    });
    el.classList.add('tkt-section-chip');
    return fold;
  }
  // the chevron a section's name leads with in the minimal rail mode, folding it as its fold does
  function sectionToggle(fold) {
    var t = document.createElement('button');
    t.type = 'button';
    t.className = 'tkt-section-toggle';
    t.tabIndex = -1;
    t.contentEditable = 'false';
    t.title = fold.title;
    t.innerHTML = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6l-6 6"/></svg>';
    t.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
    t.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); fold.click(); t.title = fold.title; });
    return t;
  }
  // a comment's headings fold, so the outline and rails reach them, but carry no bar, menus or editing
  function commentSections(root) {
    (root || document).querySelectorAll('.tkt-card-comment > .tkt-card-body > .markdown > :is(' + HEADS + '):not(.tkt-section-chip)').forEach(plainSection);
  }
  function plainSection(h) {
    var fold = sectionFold(h);
    fold.hidden = true;
    h.classList.add('tkt-section-plain');
    h.prepend(sectionToggle(fold));
    h.append(fold);
  }
  // a markdown body not bound to a page, as an editor's preview: its headings fold as a comment's do, under the standard rail
  ui.plainSections = function (md) {
    md.querySelectorAll(':scope > :is(' + HEADS + '):not(.tkt-section-chip)').forEach(plainSection);
    if (md.querySelector(':scope > .tkt-section-chip')) sectionRail(md);
  };
  // the outline lamp of any handle's menu, remembered nowhere and shown only over something foldable: lit, it shuts the open cards, sections and folds in its scope; put out, it opens just those again
  ui.outlineLamp = outlineLamp;
  function outlineLamp(nodes, o) {
    o = o || {};
    var by = 'outline:' + (outlineLamp.n = (outlineLamp.n || 0) + 1);
    var btn = modeLamp('outline', nodes, { icon: 'skull', label: 'View Mode: Outline', apply: apply });
    // with o.title, a lone top heading stays open as the title over the rest
    function titled(all) {
      if (!o.title || !all.length) return all;
      var top = Math.min.apply(null, all.map(function (c) { return +c.tagName[1]; })), tops = all.filter(function (c) { return +c.tagName[1] === top; });
      return tops.length === 1 ? all.filter(function (c) { return c !== tops[0]; }) : all;
    }
    // the texts standing in for what a card shows, as an editor's preview: outline over the card folds their sections in place of the card
    function texts() {
      if (!o.texts) return [];
      var out = [];
      nodes().forEach(function (n) { [].forEach.call((n.closest('.tkt-card') || n).querySelectorAll('[data-tkt-text]'), function (t) { if (out.indexOf(t) < 0) out.push(t); }); });
      return out;
    }
    function chips() {
      return [].concat.apply(titled(nodes().filter(function (n) { return n.classList.contains('tkt-section-chip'); })), texts().map(function (t) { return titled([].slice.call(t.querySelectorAll(':scope > .tkt-section-chip'))); }));
    }
    // a card holding a stand-in text stays open, since folding it would hide the editor the text belongs to
    function cards() { return nodes().filter(function (n) { return n.classList.contains('tkt-card') && n.querySelector(':scope > .tkt-card-label .tkt-fold') && !n.querySelector('[data-tkt-text]'); }); }
    function foldChip(chip, on) {
      var fold = chip.querySelector('.tkt-section-fold'), open = fold && fold.getAttribute('aria-expanded') === 'true';
      if (!fold) return;
      if (on && open) { fold.dispatchEvent(new MouseEvent('click', { detail: -1 })); chip.dataset.tktOutlined = by; }
      if (!on && chip.dataset.tktOutlined === by) { if (!open) fold.dispatchEvent(new MouseEvent('click', { detail: -1 })); delete chip.dataset.tktOutlined; }
    }
    var seen = null, late = null;
    function foldCards(on) {
      cards().forEach(function (card) {
        var open = !card.classList.contains('tkt-collapsed'), fold = card.querySelector(':scope > .tkt-card-label .tkt-fold');
        if (on && !seen.has(card)) { seen.add(card); if (open) { fold.click(); card.dataset.tktOutlined = by; } }
        if (!on && card.dataset.tktOutlined === by) { if (!open) fold.click(); delete card.dataset.tktOutlined; }
      });
    }
    function apply(on) {
      ui.railFolds(nodes(), on, by);
      seen = on ? new WeakSet() : null;
      foldCards(on);
      if (late) late.disconnect();
      late = null;
      // a card drawn after the lamp lit, as one parsed out of a body, folds once when it first turns up, and so does a section of a text drawn afresh, as a preview is at each edit
      if (on && (cards().length || texts().length)) {
        late = new MutationObserver(function () {
          foldCards(true);
          texts().forEach(function (t) { titled([].slice.call(t.querySelectorAll(':scope > .tkt-section-chip'))).forEach(function (c) { if (!seen.has(c)) { seen.add(c); foldChip(c, true); } }); });
        });
        late.observe(document.body, { childList: true, subtree: true });
      }
      chips().forEach(function (chip) { if (on) seen.add(chip); foldChip(chip, on); });
    }
    btn.hidden = true;
    btn._tktShow = function () { btn.hidden = !cards().length && !chips().length && !ui.railFolds.hosts(nodes()).length; };
    if (outlineLamp.n === 1) ['pointerdown', 'keydown'].forEach(function (t) {
      document.addEventListener(t, function () { document.querySelectorAll('.tkt-outline-lamp').forEach(function (l) { if (l._tktShow) l._tktShow(); }); }, true);
    });
    return btn;
  }
  // a mode's lamps, those on the page and those kept off it whose faces show them, each drawn again whenever one of its mode is set
  var lamps = [];
  // what a lamp shows: its own state alone, else true or false when its subs all agree with it, and mixed when they do not; one that covers nothing of its own shows its subs alone; each lamp is worked out once a pass
  function lampState(l, memo) {
    memo = memo || new Map();
    if (memo.has(l)) return memo.get(l);
    memo.set(l, l._tktOn);
    var subs = l._tktSubs().map(function (s) { return lampState(s, memo); });
    var all = l._tktBare && subs.length ? subs : [l._tktOn].concat(subs);
    var state = all.every(function (x) { return x === true; }) ? true : all.every(function (x) { return x === false; }) ? false : 'mixed';
    memo.set(l, state);
    return state;
  }
  function redraw(mode) {
    // a lamp drawn before it is placed stays; one placed and then taken off the page goes
    lamps = lamps.filter(function (l) { if (l.isConnected) l._tktPlaced = true; return l.isConnected || l._tktKeep || !l._tktPlaced; });
    var memo = new Map();
    lamps.forEach(function (l) { if (l.dataset.tktMode === mode) l._tktShowState(lampState(l, memo)); });
    if (mode === 'outline') lamps.forEach(function (l) { if (l._tktShow) l._tktShow(); });
  }
  // a redraw of the mode once the lamps drawn just now are all in, rather than one for each
  var queued = {};
  function redrawSoon(mode) {
    if (queued[mode]) return;
    queued[mode] = true;
    setTimeout(function () { queued[mode] = false; redraw(mode); });
  }
  // how deep a set is in the sets it makes of its subs; only the outermost redraws
  var setting = 0;
  ui.modeLamp = modeLamp;
  ui.modeLamp.redraw = redraw;
  // a mode's lamp over the nodes in its scope: a click first opens the cards and section around it, so it is always seen, then sets it; the same mode's lamps inside its scope, and any its subs name, follow it down, and it shows mixed while they differ from it
  function modeLamp(mode, nodes, o) {
    var btn = ui.iconButton(o.icon, o.label);
    btn.classList.add('tkt-mode-lamp', 'tkt-' + mode + '-lamp');
    btn.dataset.tktMode = mode;
    btn._tktShowState = function (state) {
      btn.classList.toggle('tkt-on', state === true);
      btn.classList.toggle('tkt-mixed', state === 'mixed');
      btn.setAttribute('aria-pressed', String(state));
      if (o.title) btn.title = o.title(state === true);
    };
    // the lamps under it: those of its mode inside its scope, but not inside a part of the page set apart from its modes
    btn._tktSubs = function () {
      var inner = lamps.filter(function (l) {
        return l !== btn && l.isConnected && l.dataset.tktMode === mode && !l._tktFollower && !l.closest('[data-tkt-no-modes]') && nodes().some(function (n) { return n.contains(l); });
      });
      return o.subs ? inner.concat(o.subs().filter(function (l) { return l && l._tktSet && inner.indexOf(l) < 0; })) : inner;
    };
    // those it sets along with its subs, whose own state it does not show
    function follows() { return o.follows ? o.follows().filter(function (l) { return l && l._tktSet; }) : []; }
    btn._tktSet = function (on) {
      setting++;
      try {
        btn._tktSubs().concat(follows()).forEach(function (l) { if (l._tktOn !== on) l._tktSet(on); });
        btn._tktOn = on;
        o.apply(on);
      } finally { setting--; }
      if (!setting) redraw(mode);
    };
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      for (var c = btn.closest('.tkt-card.tkt-collapsed'); c; c = c.parentElement.closest('.tkt-card.tkt-collapsed')) { var f = c.querySelector(':scope > .tkt-card-label .tkt-fold'); if (f) f.click(); }
      var chip = btn.closest('.tkt-section-chip'), fold = chip && chip.querySelector('.tkt-section-fold');
      if (fold && fold.getAttribute('aria-expanded') === 'false') fold.dispatchEvent(new MouseEvent('click', { detail: -1 }));
      if (o.reveal) o.reveal();
      btn._tktSet(lampState(btn) !== true);
    });
    btn._tktOn = !!o.on;
    btn._tktBare = !!o.bare;
    // a lamp only some other lamp sets, whose state no lamp around it shows
    btn._tktFollower = !!o.follower;
    btn._tktShowState(btn._tktOn);
    lamps.push(btn);
    // once it is placed, its own state and those around it are drawn again with it among them
    redrawSoon(mode);
    return btn;
  }
  function sectionNodes(h) { return ui.md.nodes(h); }
  // the wysiwyg lamp over a body's nodes or a section's: on, the sections in scope show their editing controls and their text edits in place on a click
  function wysiwygLamp(nodes, o) {
    o = o || {};
    return modeLamp('wysiwyg', nodes, {
      icon: 'swipe', label: 'View Mode: WYSIWYG', on: o.on, subs: o.subs, follows: o.follows, follower: o.follower, reveal: o.reveal, bare: o.bare,
      title: function (on) { return on ? 'WYSIWYG: on, sections show their editing controls' : 'WYSIWYG: off'; },
      apply: o.apply || function (on) { nodes().forEach(function (n) { n.classList.toggle('tkt-wysiwyg', on); }); }
    });
  }
  // the tufte concern's painters, loaded on first use: basic sets an element as a tufte.css body, two draws markdown nodes in tufte's two columns; the wish is kept at once, for a lamp drawn before the paint
  function tufteVia(name) {
    return function (it, on) {
      [].concat(it instanceof Element && name === 'two' ? [].slice.call(it.children) : it).forEach(function (n) { n._tktTufte = on !== false; });
      return ui.script(_.FILES + '/tufte/ui.js').then(function () { return ui._tufte[name](it, on); });
    };
  }
  ui.tufte = { basic: tufteVia('basic'), two: tufteVia('two') };
  // the tufte lamp over a body's nodes or a section's: on, they are drawn again in tufte's two columns, text beside its margin notes
  function tufteLamp(nodes, o) {
    o = o || {};
    return modeLamp('tufte', nodes, {
      icon: 'layout-2', label: 'View Mode: Tufte (2 column)', on: o.on, subs: o.subs,
      apply: o.apply || function (on) { ui.tufte.two(nodes(), on); }
    });
  }
  ui.tufteLamp = tufteLamp;
  // each field-backed element ends with a menu of the urn actions that fit it; a section's heading ends with its tform chip
  ui.urnMenus = function (root) {
    sectionUrns(root);
    (root || document).querySelectorAll('[data-urn]:not([data-urn-menu])').forEach(function (el) {
      var u = tkt.urn.load(el.getAttribute('data-urn'));
      if (!u || !(u.params.field || (u.params.at && el.matches(HEADS)))) return;
      el.setAttribute('data-urn-menu', '');
      if (el.matches(HEADS) && u.params.at && !u.params.field) { var handle = sectionHandle(el, u); tformChip(u.kind, u.id, u.params.at, { content: handle.content, structure: handle.structure, topology: handle.topology, tools: handle.tools, prompts: handle.prompts, roles: handle.roles, related: handle.session, other: handle.session, session: handle.session, handle: handle.session }); sectionChip(el, handle); return; }
      var box = urnActionsMenu(el.matches(HEADS) ? 'section' : 'field');
      fieldActions(box, u);
      el.append(box);
    });
    commentSections(root);
    new Set([].map.call((root || document).querySelectorAll('.tkt-section-chip'), function (chip) { return chip.parentElement; })).forEach(sectionRail);
    // a body drawn again keeps the folds it had, by section id
    (root || document).querySelectorAll('.tkt-section-chip:not(.tkt-section-chip-folded)').forEach(function (chip) {
      var how = (chip.parentElement._tktFolds || {})[chip.id], fold = how && chip.querySelector('.tkt-section-fold');
      if (fold) fold.dispatchEvent(new MouseEvent('click', { detail: how }));
    });
  };
  // the rail as one run per section, from its chip down past the section's last block
  function sectionRail(md) {
    if (!md) return;
    if ('rail' in md.dataset) { if (md._tktRail) md._tktRail(); return; }
    md.dataset.rail = '';
    var ends = document.createElement('div');
    ends.className = 'tkt-rail-ends';
    ends.contentEditable = 'false';
    function draw() {
      var top = md.getBoundingClientRect().top, runs = [];
      if (ends.parentElement !== md) md.prepend(ends);
      ends.replaceChildren();
      // a deeper section, its chip and its blocks, stands in a step per level
      var all = md.querySelectorAll(':scope > .tkt-section-chip');
      [].forEach.call(all, function (chip) {
        var indent = (ui.railDepth(md, +chip.tagName[1]) - 1) * ui.railRun.step;
        for (var n = chip; n && (n === chip || !n.matches('.tkt-section-chip')); n = n.nextElementSibling) {
          if (n === ends) continue;
          if (indent) n.style.setProperty('--tkt-sec-in', indent + 'px'); else n.style.removeProperty('--tkt-sec-in');
        }
      });
      // in the minimal mode a section shows its toggle and draws no run
      if (ui.rails.modeOf(md) === 'minimal') { md.style.paddingBottom = ''; return; }
      var chips = [].filter.call(all, function (c) { return !c.classList.contains('tkt-section-folded') && c.offsetParent; });
      var boxes = chips.map(function (c) { return c.getBoundingClientRect(); });
      chips.forEach(function (chip, i) {
        var r = boxes[i], from = r.top - top + r.height / 2 + 2, lvl = +chip.tagName[1], depth = ui.railDepth(md, lvl);
        var span = [chip];
        // a section's run reaches past its own subsections, to the next heading of its level or higher
        for (var n = chip.nextElementSibling; n && n !== ends && !(n.matches('.tkt-section-chip') && +n.tagName[1] <= lvl); n = n.nextElementSibling) if (n.offsetParent && !n.matches('.tkt-section-source, .tkt-section-drop-line')) span.push(n);
        var fold = chip.querySelector('.tkt-section-fold'), cols = ui.railCols(md, span), below = boxes[i + 1] ? boxes[i + 1].top - top - 2 : 0;
        // a section showing only its heading holds it mid-bracket, the run reaching a little past it and clear of its neighbours
        if (span.length === 1 && cols.length === 1) {
          var over = boxes[i - 1] ? r.top - boxes[i - 1].bottom : Infinity, under = boxes[i + 1] ? boxes[i + 1].top - r.bottom : Infinity;
          var pad = Math.max(0, Math.min(6, over / 2 - 1, under / 2 - 1));
          from = r.top - top - pad;
          below = cols[0].bottom += pad;
        }
        // in columns, a run is drawn once per column the section runs through, each beside its own column
        runs.push.apply(runs, ui.railRuns(ends, from, cols, {
          chip: chip,
          depth: depth,
          indent: (depth - 1) * ui.railRun.step,
          below: below,
          open: function () { return !fold || fold.getAttribute('aria-expanded') !== 'false'; },
          title: function (kind) { return fold && fold.getAttribute('aria-expanded') === 'false' ? 'Expand: Section' : kind === 'tail' ? 'Collapse Upwards' : 'Collapse: Section'; },
          click: function (kind) { if (fold) fold.dispatchEvent(new MouseEvent('click', { detail: kind === 'tail' ? -1 : 0 })); }
        }, function (c) { return c.step; }));
      });
      ui.railPaint(md, runs, ends);
    }
    md._tktRail = draw;
    document.addEventListener('tkt-rails-mode', function () { draw(); });
    draw();
    // a resize the rail's own drawing caused is not drawn again, so a layout its runs move cannot feed itself
    function size() { return md.offsetWidth + 'x' + md.offsetHeight; }
    var drawn = size();
    if (window.ResizeObserver) new ResizeObserver(function () { if (size() !== drawn) { draw(); drawn = size(); } }).observe(md);
    // sections moved in place, as a reorder drop does, keep the body's size, so its children changing draws the rail again too
    var queued = false;
    new MutationObserver(function (list) {
      if (queued || !list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n !== ends; }); })) return;
      queued = true;
      requestAnimationFrame(function () { queued = false; draw(); });
    }).observe(md, { childList: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { ui.urnMenus(); }); else ui.urnMenus();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { ui.mdTables(); ui.mdCodes(); ui.mdLists(); ui.mdImages(); }); else { ui.mdTables(); ui.mdCodes(); ui.mdLists(); ui.mdImages(); }

  // the page actions a body card's Metadata submenu already gives
  var MIRRORED = ['clip-urn', 'history'];
  // the urn actions that fit a card's urn, in its handle menu, grouped by tag; a comment's only those for its author, or for any when one names none
  ui.cardActions = function (root) {
    var cards = [].filter.call((root || document).querySelectorAll('.tkt-card:not([data-card-actions])'), function (c) { return _.cardMenuList(c) && cardUrn(c); });
    if (!cards.length) return;
    stepActions().then(function (list) {
      cards.forEach(function (card) {
        var menu = _.cardMenuList(card), urn = cardUrn(card), by = card.dataset.tktAuthor, groups = {};
        // a body card beside a Metadata card leaves out what its Metadata submenu holds
        var mirrored = card.matches('.tkt-card-rsrc') && !!document.querySelector('.tkt-card-metadata');
        if (!menu || card.hasAttribute('data-card-actions')) return;
        card.setAttribute('data-card-actions', '');
        card.setAttribute('data-tkt-card-urn', urn);
        // each action once, in its first tag's group; a submenu or main menu action is the page's unless its first tag names a group here
        var mine = fitting(list, urn).filter(function (a) {
          var grouped = GROUPS[firstTag(a)] || TFORM_TAGS.indexOf(firstTag(a)) >= 0;
          return !((a.by && [].concat(a.by).indexOf(by) < 0) || ((hasTag(a, 'submenu') || hasTag(a, 'mainmenu')) && !grouped) || (mirrored && MIRRORED.indexOf(a.name) >= 0));
        });
        _.drawAll(mine, urn).then(function (drawn) {
        drawn.forEach(function (d) {
          var a = d[0], run = d[1];
          if (a.ui === 'ui.body') card.setAttribute('data-clip-body', '');
          run.setAttribute('role', 'menuitem');
          run.setAttribute('data-tkt-menu-name', a.label || a.name);
          var tag = firstTag(a) || 'other';
          (groups[tag] = groups[tag] || []).push(run);
        });
        TFORM_TAGS.concat(Object.keys(groups).filter(function (t) { return TFORM_TAGS.indexOf(t) < 0; })).forEach(function (tag) {
          if (!groups[tag]) return;
          var g = GROUPS[tag];
          if (tag === 'other' && !g) return groups[tag].forEach(function (run) { menu.insertBefore(run, menu.querySelector(':scope > .tkt-card-metadata-sub')); });
          groups[tag].forEach(function (run) { run.title = run.getAttribute('data-tkt-menu-name').replace(g ? g.prefix : '', ''); });
          var icon = g ? ui.icon(g.icon) : submenuSvg(tag);
          var group = ui.flyout(g ? g.label : tag[0].toUpperCase() + tag.slice(1), icon, groups[tag]);
          group.classList.add('tkt-card-sub', 'tkt-card-' + tag);
          var meta = tag === 'resource' && menu.querySelector(':scope > .tkt-card-metadata-sub > .tkt-urn-actions-submenu');
          if (meta) meta.append(group); else if (tag === 'clip' || tag === 'mode') _.leadBuiltin(menu, group); else menu.insertBefore(group, menu.querySelector(':scope > .tkt-card-metadata-sub'));
          if (tag === 'mode') modeBeside(card, group);
        });
        });
      });
    });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { ui.cardActions(); }); else ui.cardActions();

  // a card's Mode submenu again as an icon left of its fold, or of the control given, each entry clicking its original
  function modeBeside(card, group, before) {
    var fold = before || card.querySelector(':scope > .tkt-card-label .tkt-fold'), src = group.querySelector(':scope > .tkt-urn-actions-submenu');
    if (!fold || !src || fold.parentNode.querySelector(':scope > .tkt-card-mode-ctl')) return;
    var box = urnActionsMenu('mode'), btn = box.querySelector('.tkt-urn-actions-btn'), menu = box.querySelector('.tkt-urn-actions-menu');
    var tip = group.title || 'View Mode';
    box.classList.add('tkt-card-mode-ctl');
    btn.title = tip;
    btn.setAttribute('aria-label', tip);
    btn.replaceChildren(ui.icon(GROUPS.mode.icon));
    function fill() {
      menu.replaceChildren.apply(menu, [].map.call(src.children, function (el) {
        var c = el.cloneNode(true);
        c.tabIndex = -1;
        c.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); el.click(); box.shut(); });
        return c;
      }));
    }
    btn.addEventListener('click', fill, true);
    btn.addEventListener('keydown', fill, true);
    fold.parentNode.insertBefore(box, fold);
  }
  ui.modeBeside = modeBeside;
  document.addEventListener('tkt-card-menu', function () { ui.cardActions(); });
  // a flyout action as a submenu dropdown, keeping its own menu so what fills it later still lands there
  function submenuDrop(fly, a) {
    var sub = fly.querySelector(':scope > .tkt-urn-actions-submenu'), icon = fly.querySelector(':scope > .tkt-urn-actions-sub-label > .tkt-ui-icon');
    var box = ui.submenu.group(a.label || a.name, [], 'tkt-urn-action-' + a.name), menu = box.querySelector('.tkt-submenu-group-menu');
    sub.className = menu.className;
    menu.replaceWith(sub);
    if (icon) box.querySelector('.tkt-submenu-group-btn').prepend(icon);
    if (fly.title) box.title = fly.title;
    if (fly.hasAttribute('aria-disabled')) box.setAttribute('aria-disabled', fly.getAttribute('aria-disabled'));
    return box;
  }
  // the urn actions tagged submenu that fit the page's resource, or every one but a handle's or a tool's for a urn given by a page with no card menu, each a link at the far left of its submenu; drawn afresh on each call
  ui.submenuActions = function (given) {
    var page = given ? tkt.urn.load(given) : pageUrn();
    if (!page || !page.id) return;
    var urn = given || String(new tkt.urn.Urn(page.kind, page.id));
    stepActions().then(function (list) {
      if (!ui.submenu) return [[], [], []];
      var mine = fitting(list, urn).filter(function (a) { return given ? _.HANDLE_TAGS.indexOf(firstTag(a)) < 0 && !isTool(a) : hasTag(a, 'submenu'); });
      var tools = fitting(list, urn).filter(isTool);
      var main = given ? [] : fitting(list, urn).filter(function (a) { return hasTag(a, 'mainmenu'); });
      return Promise.all([_.drawAll(mine, urn), _.drawAll(tools, urn), _.drawAll(main, urn)]);
    }).then(function (drawn) {
      mainmenuActions(drawn[2]);
      // what an earlier call drew goes only once this one's are ready, so two calls in a row leave one set
      ui.submenu().querySelectorAll('.tkt-submenu-urn-action').forEach(function (n) { n.remove(); });
      drawn[0].forEach(function (d) {
        var a = d[0], b = d[1], m = ui.submenu();
        if (b.classList.contains('tkt-urn-actions-sub')) b = submenuDrop(b, a);
        else {
          b.classList.add('label', 'tkt-submenu-link', 'tkt-submenu-action');
          b.append(Object.assign(document.createElement('span'), { textContent: b.title || a.label || a.name }));
        }
        b.classList.add('tkt-submenu-urn-action', 'tkt-submenu-kept');
        if (a.hint) b.title = a.hint;
        SUBMENU_LEAD.forEach(function (t) { if (hasTag(a, t) || a.name === t) b.classList.add('tkt-submenu-lead-' + t); });
        // a page's own urn keeps its own widgets first, as a ticket's chat comes first, and its actions after them in order
        if (given) ui.submenu.bar().flhs.append(b); else ui.submenu.bar().flhs.prepend(b);
        m.hidden = false;
        if (ui.fitSubmenu) ui.fitSubmenu();
      });
      toolsMenu(drawn[1]);
    });
  };
  // the look of a mark in the main menu, as its topology chip and docs link have theirs
  var MAINMENU_LOOK = { size: 20, fit: 18, color: 'currentColor', glow: 'bright hover', shade: 'pencil' };
  // the page's urn actions tagged mainmenu, each an icon on the main menu's left, at rest until hovered; drawn afresh on each call
  function mainmenuActions(drawn) {
    var lhs = document.querySelector('header .mainmenu ul.mainmenu-lhs');
    if (!lhs) return;
    lhs.querySelectorAll(':scope > li.tkt-mainmenu-drawn').forEach(function (n) { n.remove(); });
    drawn.forEach(function (d) {
      var li = document.createElement('li'), was = d[1].querySelector(':scope > .tkt-ui-icon'), mark = d[0].icon && was && ui.icon(d[0].icon, MAINMENU_LOOK);
      li.className = 'tkt-mainmenu-urn-action tkt-mainmenu-drawn';
      if (mark) {
        if (mark.stop) mark.stop();
        was.replaceWith(mark);
        d[1].addEventListener('mouseenter', function () { if (mark.play) mark.play(); });
      }
      d[1].classList.add('tkt-mainmenu-action');
      // a urn chip dropped on it runs the action on that urn, where the action's own guards take it
      if (ui.urnDrop) ui.urnDrop(li, function (urn) {
        ui.actionman.ready(d[0].ui).then(function (m) {
          return Promise.resolve(m.guard(urn, d[0])).then(function (got) {
            if (got) return m.callback(urn, d[0], d[1]);
            ui.toast((d[0].label || d[0].name) + ' does not take ' + urn, 'warning');
          });
        }).catch(function (e) { ui.toast((d[0].label || d[0].name) + ' failed on ' + urn + ': ' + (e && e.message || e), 'danger'); });
      });
      li.append(d[1]);
      lhs.append(li);
    });
  }
  // the tags or names of the submenu actions that stand right after the tools dropdown, in this order
  var SUBMENU_LEAD = ['roles', 'openspec', 'diagram'];
  // a tool action: one tagged tools, or one whose step urn has a tool param
  function isTool(a) {
    return hasTag(a, 'tools') || [].concat(a.steps || []).some(function (s) { return /;tool=/.test((s && s.urn) || ''); });
  }
  // the tool actions that fit the urn, each drawn, as a promise of action and element pairs
  ui.toolActions = function (urn) {
    return stepActions().then(function (list) { return _.drawAll(fitting(list, urn).filter(isTool), urn); });
  };
  // every tool action drawn for the urn, in one Tools dropdown at the far left of the submenu: those tagged tools as they are, the rest in a flyout per first tag, as a card's menu groups them
  function toolsMenu(drawn) {
    var items = [], groups = {};
    drawn.forEach(function (d) {
      var a = d[0], b = d[1], tag = firstTag(a), grouped = tag !== 'tools' && (GROUPS[tag] || TFORM_TAGS.indexOf(tag) >= 0);
      b.setAttribute('role', 'menuitem');
      if (!b.classList.contains('tkt-urn-actions-sub') && !b.querySelector('.tkt-urn-action-label')) _.labelled(b, a.label || a.name);
      if (grouped) (groups[tag] = groups[tag] || []).push(b); else items.push(b);
    });
    TFORM_TAGS.forEach(function (tag) {
      if (!groups[tag]) return;
      var g = GROUPS[tag], fly = ui.flyout(g ? g.label : tag[0].toUpperCase() + tag.slice(1), g ? ui.icon(g.icon) : submenuSvg(tag), groups[tag]);
      fly.classList.add('tkt-submenu-tools-' + tag);
      items.push(fly);
    });
    if (!items.length) return;
    var box = ui.submenu.group('Tools', items, 'tkt-submenu-urn-action tkt-submenu-kept tkt-submenu-tools');
    box.title = 'Tools that run on this page';
    box.querySelector('.tkt-submenu-group-btn').insertAdjacentHTML('afterbegin', _.submenuSvg('tools'));
    var flhs = ui.submenu.bar().flhs, at = box;
    flhs.prepend(box);
    SUBMENU_LEAD.forEach(function (t) {
      var n = flhs.querySelector(':scope > .tkt-submenu-lead-' + t);
      if (n) { at.after(n); at = n; }
    });
    ui.submenu().hidden = false;
    if (ui.fitSubmenu) ui.fitSubmenu();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.submenuActions); else ui.submenuActions();
  Object.assign(_, { outlineLamp: outlineLamp, sectionNodes: sectionNodes, tufteLamp: tufteLamp, wysiwygLamp: wysiwygLamp });
})();
