// ui.js's crumbs, contents, indicators and resource cards, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var HOME = _.HOME;
  function dataOf() { return _.dataOf.apply(this, arguments); }
  function fieldActions() { return _.fieldActions.apply(this, arguments); }
  function longHref() { return _.longHref.apply(this, arguments); }
  function mdSections() { return _.mdSections.apply(this, arguments); }
  function pageUrn() { return _.pageUrn.apply(this, arguments); }
  function sectionShown() { return _.sectionShown.apply(this, arguments); }
  function spaAuto() { return _.spaAuto.apply(this, arguments); }
  function tformChip() { return _.tformChip.apply(this, arguments); }
  function ticketShown() { return _.ticketShown.apply(this, arguments); }
  function urnActionsMenu() { return _.urnActionsMenu.apply(this, arguments); }
  function wikiHref() { return _.wikiHref.apply(this, arguments); }
  function wikiPage() { return _.wikiPage.apply(this, arguments); }
  function wysiwygLamp() { return _.wysiwygLamp.apply(this, arguments); }

  // expanding breadcrumbs over a tree of labelled nodes, each with an optional link, go handler and children: one unwrapped line that ends long entries in an ellipsis, unfolding to the full nested list
  ui.crumbs = function (tree, opts) {
    opts = opts || {};
    var auto = opts.compact == null, compact = auto ? 1 : opts.compact;
    // its entries' count for the head, but the placeholder ones; none when it has only those
    var count = opts.count != null ? opts.count : (function live(ns) { return (ns || []).reduce(function (s, n) { return s + (n.none ? 0 : 1) + live(n.children); }, 0); })(tree) || null;
    var nav = document.createElement('nav');
    nav.className = 'tkt-crumbs' + (opts.className ? ' ' + opts.className : '');
    nav.setAttribute('aria-label', opts.label || 'Contents');
    var head = document.createElement('div'), label = document.createElement('span'), fold = document.createElement('button');
    head.className = 'tkt-subcard-head';
    label.className = 'tkt-subcard-title';
    fold.type = 'button'; fold.className = 'tkt-subcard-fold';
    fold.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6 -6l6 6"/></svg>';
    // a twin of the toggle leads the label, so either end of the line folds it
    var lead = fold.cloneNode(true), folds = [lead, fold];
    lead.classList.add('tkt-subcard-fold-lead');
    // the toggle moves between the full list and the line, which keeps compact's levels or else one
    function folded(on) {
      nav.classList.toggle('tkt-crumbs-compact', on);
      nav.classList.toggle('tkt-subcard', !on);
      nav.setAttribute('data-compact', compact || 1);
      label.textContent = (opts.title || 'Contents:').replace(/:$/, '');
      if (count != null) {
        var n = document.createElement('span');
        n.className = 'tkt-subcard-count';
        n.textContent = ' (' + count + ')';
        label.append(n);
      }
      folds.forEach(function (b) {
        b.setAttribute('aria-expanded', String(!on));
        b.setAttribute('aria-label', on ? 'Expand contents' : 'Collapse contents');
      });
    }
    folds.forEach(function (b) { b.addEventListener('click', function () { folded(fold.getAttribute('aria-expanded') === 'true'); }); });
    folded(!!compact);
    head.append(lead, label, fold);
    function build(nodes) {
      var ol = document.createElement('ol');
      nodes.forEach(function (n) {
        var li = document.createElement('li'), a = document.createElement('a');
        a.href = n.href || '#'; a.textContent = n.label;
        if (n.title) a.title = n.title;
        if (n.go) a.addEventListener('click', function (e) {
          if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
          e.preventDefault(); n.go(e, n);
        });
        li.append(a);
        if (opts.decorate) opts.decorate(li, n, a);
        if (n.children && n.children.length) li.append(build(n.children));
        ol.append(li);
      });
      return ol;
    }
    var list = build(tree || []);
    nav.append(head, list);
    // an entry the line cuts short shows its whole title on hover
    list.addEventListener('mouseover', function (e) {
      var li = e.target.closest && e.target.closest('li');
      while (li && li.parentNode !== list) li = li.parentNode.closest('li');
      if (!li) return;
      if (nav.classList.contains('tkt-crumbs-compact') && li.scrollWidth > li.clientWidth) li.title = (li.querySelector('a') || li).textContent; else li.removeAttribute('title');
    });
    // once placed, and left to choose, it stays the line only when that shows every entry whole
    nav.fit = function () {
      if (!auto) return;
      var fits = list.getClientRects().length && [].every.call(list.children, function (li) { return li.scrollWidth <= li.clientWidth; });
      if (!fits) { compact = 0; folded(false); }
    };
    return nav;
  };
  // a row of related resources as crumbs, under Sequence, Blockers, Subtasks, Topology and a wiki page's lineage: each entry with its icon, side and none marks, a ticket by its title's lead on the line and its whole title unfolded
  function crumbChip(kind, n) {
    var src = kind === 'src' && String(n.id).split(':'), chip = null;
    if (kind === 'ticket') chip = ui.chip('ticket', { id: n.id, title: n.label, mark: false, label: false, jump: true, copy: true });
    else if (kind === 'wiki') chip = ui.chip('wiki', { name: n.id, href: n.href, title: n.label || String(n.id).split('/').pop(), label: false, jump: true, copy: true });
    else if (src) chip = ui.chip('src', { id: n.id, provider: src[0], path: n.path || src.slice(2).join(':'), href: n.href, folder: n.folder });
    if (chip) { chip.classList.add('tkt-wgt-compact'); chip.title = n.title || ''; }
    return chip;
  }
  // with opts.chips, an entry of a kind that has a chip is drawn as it, its title on hover
  ui.crumbRow = function (title, nodes, opts) {
    opts = opts || {};
    var ticket = opts.kind === 'ticket';
    return ui.crumbs(nodes, {
      title: title + ':', compact: 1, count: opts.count, className: 'tkt-subtasks' + (opts.className ? ' ' + opts.className : ''), label: title,
      decorate: function (li, n, a) {
        li.className = 'tkt-subtask' + (ticket ? ' tkt-ticket' : '') + (n.icon ? ' tkt-series' : '') + (n.side ? ' tkt-series-side' : '') + (n.none ? ' tkt-series-none' : '');
        if (n.none) { a.removeAttribute('href'); a.setAttribute('aria-disabled', 'true'); }
        if (ticket) {
          // a title's lead is what comes before its first colon, when that is short enough to stand for it
          var cut = n.none ? -1 : n.label.indexOf(': '), lead = cut > 0 && cut <= 40 ? n.label.slice(0, cut) : n.label;
          var short = document.createElement('span'), rest = document.createElement('span');
          short.className = 'tkt-subtask-lead'; short.textContent = lead;
          rest.className = 'tkt-subtask-rest'; rest.textContent = n.label.slice(lead.length);
          a.className = 'tkt-tktitle';
          a.replaceChildren(short, rest);
          li.dataset.tktId = n.id || '';
          n.lead = short;
        }
        if (n.icon) a[n.trail ? 'append' : 'prepend'](n.icon);
        if (n.mark) li.prepend(n.mark);
        var chip = opts.chips && !n.none && crumbChip(n.kind || opts.kind, n);
        if (chip) {
          li.classList.add('tkt-crumb-chip');
          // a series entry's arrow stays its link, the chip beside it
          if (n.icon) { a.replaceChildren(n.icon); a[n.trail ? 'before' : 'after'](chip); } else a.replaceWith(chip);
        }
        if (opts.decorate) opts.decorate(li, n, a);
      }
    });
  };
  // a card's name, from its label less its tabs, meta and controls, or else its tabs' names
  function cardName(card) {
    var label = card.querySelector(':scope > .tkt-card-label');
    if (!label) return '';
    var bare = label.cloneNode(true);
    bare.querySelectorAll('.tkt-tabs, .tkt-card-meta, .tkt-card-ctl, button, label, input').forEach(function (el) { el.remove(); });
    return bare.textContent.trim() || [].map.call(label.querySelectorAll('.tkt-tab'), function (t) { return t.dataset.tab || t.textContent; }).join(' ');
  }
  // a mini-toc of the page's cards as expanding breadcrumbs, each card's tabs under it; placed in opts.into, else before the first card
  ui.cardToc = function (opts) {
    opts = Object.assign({ title: 'Cards:', label: 'Cards on this page', compact: 1 }, opts);
    var root = opts.root || document.querySelector('.content') || document.body;
    ui.permalinks();
    var cards = [].filter.call(root.querySelectorAll(opts.cards || '.tkt-card'), function (c) { return c.id && !c.closest('dialog, nav.tkt-crumbs'); });
    if (!cards.length) return null;
    var here = location.pathname + location.search;
    function show(card) { card.scrollIntoView({ behavior: 'smooth', block: 'start' }); history.replaceState(null, '', here + '#' + card.id); }
    var tree = cards.map(function (card) {
      var tabs = [].filter.call(card.querySelectorAll(':scope > .tkt-card-label .tkt-tab[data-tab]'), function (t) { return !t.closest('.tkt-tabs-more'); });
      return {
        label: cardName(card) || card.id, href: here + '#' + card.id, go: function () { show(card); },
        children: tabs.length > 1 ? tabs.map(function (t) { return { label: t.textContent.trim() || t.dataset.tab, href: here + '#' + card.id, go: function () { t.click(); show(card); } }; }) : []
      };
    });
    var nav = ui.crumbs(tree, opts);
    if (opts.into) opts.into.append(nav); else cards[0].before(nav);
    nav.fit();
    return nav;
  };
  // a heading's own text: its section chip's title once it is one, without the chip's menus
  function headText(h) { return (h.querySelector('.tkt-section-title') || h).textContent.trim(); }
  // the contents behind a toggle: the normal widget, made at the first showing in a hidden box under the toggle, opts.into else the row after the toggle's own; returns the toggle
  function tocToggle(root, opts) {
    var btn = ui.iconButton('toc', 'TOC'), holder = document.createElement('div'), made = false;
    holder.className = 'tkt-toc-holder';
    holder.hidden = true;
    btn.title = 'TOC';
    btn.setAttribute('aria-pressed', 'false');
    if (opts.into) opts.into.append(holder);
    btn._tktTocHolder = holder;
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (!holder.isConnected && btn.parentElement) btn.parentElement.after(holder);
      if (!made) {
        var node = typeof root === 'function' ? root() : root;
        made = !!(node && ui.toc(node, Object.assign({}, opts, { mode: null, compact: 0, into: holder, first: true })));
        if (!made) holder.replaceChildren(Object.assign(document.createElement('span'), { className: 'shy', textContent: 'No headings' }));
      }
      holder.hidden = !holder.hidden;
      btn.classList.toggle('tkt-on', !holder.hidden);
      btn.setAttribute('aria-pressed', String(!holder.hidden));
      btn.dispatchEvent(new CustomEvent('tkt-toc-toggle', { bubbles: true, detail: { shown: !holder.hidden } }));
    });
    return btn;
  }
  // a table of contents for root's headings as expanding breadcrumbs, after its first h1 or at its top; opts: levels, min, title, into, first to lead into rather than end it, improve giving each entry's menu from its heading's id, compact, go to follow an entry in place of scrolling to its heading, mode dropdown for it hidden behind a toggle, root then a node or a function giving one
  ui.toc = function (root, opts) {
    opts = opts || {};
    if (opts.mode === 'dropdown') return tocToggle(root, opts);
    var levels = opts.levels || 'h2, h3, h4', min = opts.min || 1, used = {};
    if (!root || root.hasAttribute('data-tkt-toc')) return null;
    var hs = [].filter.call(root.querySelectorAll(levels), function (h) { return !h.closest('nav.tkt-crumbs') && headText(h); });
    if (hs.length < min) return null;
    var top = Math.min.apply(null, hs.map(function (h) { return +h.tagName[1]; }));
    var tree = [], stack = [{ depth: top, kids: tree }];
    hs.forEach(function (h) {
      if (!h.id) {
        var base = headText(h).toLowerCase().replace(/[^\w]+/g, '-').replace(/^-|-$/g, '') || 'section', id = base, n = 1;
        while (used[id] || document.getElementById(id)) id = base + '-' + ++n;
        h.id = id;
      }
      used[h.id] = true;
      var depth = +h.tagName[1];
      while (stack.length > 1 && depth < stack[stack.length - 1].depth) stack.pop();
      var cur = stack[stack.length - 1], last = cur.kids[cur.kids.length - 1];
      if (depth > cur.depth && last) { cur = { depth: depth, kids: last.children }; stack.push(cur); }
      // the link scrolls to its own heading, which in a dialog may share its id with one on the page beneath
      cur.kids.push({ label: headText(h), href: '#' + encodeURIComponent(h.id), heading: h, children: [], go: function (e) {
        if (opts.go) return opts.go(h, e);
        // an editor standing in for the body, as easymde does, takes the jump by cancelling this
        if (!h.dispatchEvent(new CustomEvent('tkt-toc-go', { bubbles: true, cancelable: true, detail: { root: root } }))) return;
        h.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (!root.closest('dialog')) history.replaceState(null, '', e.currentTarget.hash);
      } });
    });
    (function number(kids, pre) { kids.forEach(function (n, i) { n.num = pre + (i + 1); number(n.children, n.num + '.'); }); })(tree, '');
    var nav = ui.crumbs(tree, {
      title: opts.title, compact: opts.compact, className: 'tkt-toc', label: 'Table of contents',
      decorate: function (li, n, a) {
        li.setAttribute('data-tkt-at', n.heading.id);
        var num = document.createElement('span');
        num.className = 'tkt-toc-num';
        num.textContent = n.num;
        a.before(num);
        var menu = opts.improve && opts.improve(n.heading.id, n.heading);
        if (!menu) return;
        menu.classList.add('tkt-toc-improve');
        a.after(menu);
      }
    });
    var h1 = !opts.into && top > 1 && root.querySelector(':scope > h1');
    if (opts.into) opts.into[opts.first ? 'prepend' : 'append'](nav); else if (h1) h1.after(nav); else root.prepend(nav);
    root.setAttribute('data-tkt-toc', '');
    if (opts.urn) tocSwipe(nav, root, opts.urn);
    nav.fit();
    // the outline is drawn again in its place each time the body's sections are moved or the body is redrawn
    root._tktToc = nav;
    if (!root._tktTocWatched) {
      root._tktTocWatched = true;
      root.addEventListener('tkt-redrawn', function () {
        var old = root._tktToc;
        if (!old || !old.isConnected) return;
        root.removeAttribute('data-tkt-toc');
        var made = ui.toc(root, Object.assign({}, opts, { into: document.createElement('div'), first: false }));
        if (!made) { root.setAttribute('data-tkt-toc', ''); return; }
        old.replaceWith(made);
        if (old.classList.contains('tkt-crumbs-compact') !== made.classList.contains('tkt-crumbs-compact')) made.querySelector(':scope > .tkt-subcard-head > .tkt-subcard-fold').click();
        made.fit();
      });
    }
    return nav;
  };
  // the contents' wysiwyg mode: expanded, each entry drags by its grip to beside any entry outside its own, each drop saved through the body's sections and pulsed where it lands with the view left alone; a refused drop puts the entry back
  function tocSwipe(nav, md, urn) {
    var dragged = null, from = '', home = null, secs = mdSections(md, urn);
    // an entry's parent section: the entry it is nested in, else the section holding it in the body, as a title heading holds the top entries
    function parentOf(li) {
      var p = li.parentNode.closest('li[data-tkt-at]'), at = li.getAttribute('data-tkt-at');
      if (p) return p.getAttribute('data-tkt-at');
      return (function find(n) {
        if (n.children.some(function (c) { return c.id === at; })) return n.id;
        for (var i = 0; i < n.children.length; i++) { var f = find(n.children[i]); if (f != null) return f; }
        return null;
      })(ui.md.tree(md)) || '';
    }
    var btn = wysiwygLamp(function () { return []; }, {
      follower: true,
      apply: function (on) { nav.classList.toggle('tkt-toc-swipe', on); },
      reveal: function () { if (nav.classList.contains('tkt-crumbs-compact')) nav.querySelector(':scope > .tkt-subcard-head > .tkt-subcard-fold').click(); }
    });
    btn.classList.add('tkt-wysiwyg-toggle', 'tkt-toc-swipe-toggle', 'shy');
    btn._tktSet(true);
    nav._tktSwipe = btn;
    nav.querySelector(':scope > .tkt-subcard-head > .tkt-subcard-fold:not(.tkt-subcard-fold-lead)').before(btn);
    function order(ol) { return [].filter.call(ol.children, function (li) { return li.hasAttribute('data-tkt-at'); }).map(function (li) { return li.getAttribute('data-tkt-at'); }); }
    nav.querySelectorAll('li[data-tkt-at]').forEach(function (li) {
      // a grip at each side of the entry, either one drags it
      var grip = document.createElement('span'), lead = document.createElement('span');
      grip.className = 'tkt-toc-grip';
      grip.title = 'Drag to move';
      grip.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 5h.01M9 12h.01M9 19h.01M15 5h.01M15 12h.01M15 19h.01"/></svg>';
      lead.className = 'tkt-toc-grip tkt-toc-grip-lead';
      lead.title = grip.title;
      lead.innerHTML = grip.innerHTML;
      var sub = li.querySelector(':scope > ol');
      if (sub) sub.before(grip); else li.append(grip);
      li.prepend(lead);
      [grip, lead].forEach(function (g) { g.addEventListener('pointerdown', function () { li.draggable = true; }); });
      li.addEventListener('dragstart', function (e) {
        if (!li.draggable) return;
        e.stopPropagation();
        dragged = li; from = parentOf(li) + '\n' + order(li.parentNode).join(); home = { ol: li.parentNode, next: li.nextSibling };
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/plain', li.getAttribute('data-tkt-at'));
        li.classList.add('tkt-toc-dragging');
      });
      li.addEventListener('dragover', function (e) {
        if (!dragged || dragged === li || dragged.contains(li)) return;
        e.preventDefault();
        e.stopPropagation();
        var r = li.getBoundingClientRect(), after = e.clientY > r.top + Math.min(r.height, 24) / 2;
        if (after ? li.nextSibling !== dragged : li.previousSibling !== dragged) li[after ? 'after' : 'before'](dragged);
      });
      li.addEventListener('dragend', function (e) {
        if (dragged !== li) return;
        e.stopPropagation();
        li.draggable = false;
        li.classList.remove('tkt-toc-dragging');
        dragged = null;
        var now = order(li.parentNode), parent = parentOf(li), back = home;
        if (parent + '\n' + now.join() === from) return;
        var at = li.getAttribute('data-tkt-at'), moved = from.split('\n')[0] !== parent ? at : null;
        secs.change({ parent: parent, order: now, moved: moved }).then(function () { sectionShown(md, at, true); }, function () { back.ol.insertBefore(li, back.next); });
      });
    });
  }
  // a subcard: a titled box for inside a card, its body the given nodes, folded and unfolded by the chevron in its head
  ui.subcard = function (title, nodes, opts) {
    opts = opts || {};
    var box = document.createElement('div'), head = document.createElement('div'), label = document.createElement('span'), fold = document.createElement('button'), body = document.createElement('div');
    box.className = 'tkt-subcard' + (opts.className ? ' ' + opts.className : '');
    head.className = 'tkt-subcard-head';
    label.className = 'tkt-subcard-title'; label.textContent = title;
    fold.type = 'button'; fold.className = 'tkt-subcard-fold';
    fold.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6 -6l6 6"/></svg>';
    function folded(on) {
      box.classList.toggle('tkt-subcard-folded', on);
      fold.setAttribute('aria-expanded', String(!on));
      fold.setAttribute('aria-label', (on ? 'Expand ' : 'Collapse ') + title.replace(/:$/, ''));
    }
    fold.addEventListener('click', function () { folded(fold.getAttribute('aria-expanded') === 'true'); });
    folded(!!opts.folded);
    body.className = 'tkt-subcard-body';
    body.append.apply(body, [].slice.call(nodes));
    head.append(label, fold);
    box.append(head, body);
    return box;
  };
  // a ticket's related-ticket row as a line of crumbs, each ticket by the lead of its title, unfolding to the whole titles; null when the row is absent or empty
  function ticketList(name, extend, title) {
    var row = [].filter.call(document.querySelectorAll('.tkt-card-metadata table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === name + ':'; })[0];
    if (!row || !row.cells[1] || row.hidden) return null;
    var tree = [].map.call(row.cells[1].querySelectorAll('a.tkt-tktitle'), function (a) {
      var line = a.closest('.tkt-subtask') || a, id = (longHref(a).match(/tktview\/([0-9a-f]+)/) || [])[1] || '';
      return { label: a.textContent.trim(), href: a.getAttribute('href'), line: line, id: line.dataset.tktId || id };
    });
    if (!tree.length) return null;
    if (extend) tree = extend(tree);
    tree.forEach(function (n) {
      var mark = n.line.querySelector('.tkt-mark');
      if (mark) n.mark = mark.cloneNode(true);
      if (n.icon) n.title = n.tip;
    });
    var nav = ui.crumbRow(title || name, tree, { kind: 'ticket' });
    row.hidden = true;
    return nav;
  }
  // the skin's Parent row and the series arrows in the card's label, which the shared Sequence row stands for
  function dropSeries(card) {
    var ctl = card && card.querySelector('.tkt-card-label .tkt-bar-frhs');
    [].slice.call(ctl ? ctl.children : []).forEach(function (e) {
      if (/^(?:(First|Last|Prev|Next) in Series|Up to parent)$/.test(e.getAttribute('aria-label') || '')) e.remove();
    });
    [].forEach.call(card.querySelectorAll('table.label-value tr'), function (r) { if (r.cells[0] && r.cells[0].textContent.trim() === 'Parent:') r.hidden = true; });
  }
  // a resource's Sequence row, from the json view at api, put first in body once it comes
  ui.placeSequence = function (api, body, opts) {
    // the json view by its own address, so the browser never keeps it as the page's own and shows it on back
    var u = new URL(api, location.href);
    u.searchParams.set('format', 'json');
    return fetch(u, { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }).then(function (d) {
      var nav = ui.sequenceRow(d, opts);
      if (opts && opts.also) opts.also(d);
      if (!nav || !body) return null;
      var old = body.querySelector(':scope > nav.tkt-sequence');
      if (old) old.replaceWith(nav); else body.prepend(nav);
      body.hidden = false;
      return nav;
    }, function () { return null; });
  };
  // the ticket's Sequence row, as any resource's, at the top of the Metadata card; Blocked by and Subtasks follow its fields
  ui.ticketSubtasks = function () {
    var table = document.querySelector('.tkt-card-metadata table.label-value'), at = table, body = table && table.closest('.tkt-card-body'), u = pageUrn();
    if (!table) return;
    dropSeries(table.closest('.tkt-card'));
    var seq = !!(u && u.kind === 'ticket');
    var blockers = ticketList('Blocked by', null, 'Blockers');
    if (blockers) { blockers.classList.add('tkt-spread'); at.after(blockers); at = blockers; }
    // its Subtasks come with the same json view, and stand in for the skin's own row
    function subtasks(d) {
      var nav = ui.subtasksRow(d);
      if (!nav) return;
      [].forEach.call(table.rows, function (r) { if (r.cells[0] && r.cells[0].textContent.trim() === 'Subtasks:') r.hidden = true; });
      var old = body.querySelector(':scope > nav.tkt-subtasks-kids');
      nav.classList.add('tkt-subtasks-kids');
      if (old) old.replaceWith(nav); else at.after(nav);
      body.hidden = false;
    }
    if (seq) ui.placeSequence(HOME + '/ext/tkt/plugin/ticket/' + encodeURIComponent(u.id), body, { also: subtasks });
    if (seq || at !== table) body.hidden = false;
  };
  // a card's label controls as the skin draws them: history and attachment links, then fold and copy
  function cardControls(history, attach) {
    var svg = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
    var clip = '<path d="M9 5h-2a2 2 0 0 0 -2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-12a2 2 0 0 0 -2 -2h-2"/><path d="M9 3m0 2a2 2 0 0 1 2 -2h2a2 2 0 0 1 2 2v0a2 2 0 0 1 -2 2h-2a2 2 0 0 1 -2 -2z"/>';
    var box = document.createElement('span'), links = '';
    if (attach) links += '<a href="' + attach + '" class="tkt-card-attach" aria-label="Attachments">' + svg + '><path d="M15 7l-6.5 6.5a1.5 1.5 0 0 0 3 3l6.5 -6.5a3 3 0 0 0 -6 -6l-6.5 6.5a4.5 4.5 0 0 0 9 9l6.5 -6.5"/></svg></a>';
    if (history) links += '<a href="' + history + '" class="tkt-card-history" aria-label="History">' + svg + '><path d="M12 8l0 4l2 2"/><path d="M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5"/></svg></a>';
    box.innerHTML = links + '<a href="#" class="tkt-fold" aria-label="Collapse">' + svg + ' class="tkt-fold-up"><path d="M6 15l6 -6l6 6"/></svg>' + svg + ' class="tkt-fold-down"><path d="M6 9l6 6l6 -6"/></svg></a>'
      + '<a href="#" class="tkt-copy" aria-label="Copy contents">' + svg + ' class="tkt-clip">' + clip + '</svg>' + svg + ' class="tkt-clipped">' + clip + '<path d="M9 14l2 2l4 -4"/></svg></a>';
    return [].slice.call(box.childNodes);
  }
  ui.cardControls = cardControls;

  // all of the page but its toasts stops taking input, dimmed, while the site logo thinks
  function locked(on) {
    [].forEach.call(document.body.children, function (c) { if (!c.classList.contains('tkt-toasts')) c.inert = on; });
    document.documentElement.classList.toggle('tkt-page-locked', on);
    ui.thinking(on, 'locked');
  }

  // a part a structural operator changed, pulsed once the page it went to has drawn: a section by its heading, a comment by its card
  var PULSE = 'tkt-structure-pulse';
  function pulseKept() {
    var at = sessionStorage.getItem(PULSE);
    sessionStorage.removeItem(PULSE);
    sectionShown(document, at);
  }
  // a move's result as a run gives it: the page it landed on shown, drawn again when it is this one, with the part it moved pulsed there
  function landed(res) {
    var url = new URL(HOME + res.href + (res.anchor ? '#' + res.anchor : ''), location.href);
    if (url.pathname + url.search === location.pathname + location.search) { history.replaceState(null, '', url.href); return ui.pageWritten(res.anchor); }
    if (res.anchor) sessionStorage.setItem(PULSE, res.anchor);
    location.assign(url.href);
  }
  // once the jobs plugin has drawn its entries, which it fetches after the page loads, or after a few seconds without them
  function jobsDrawn() {
    return new Promise(function (ok) {
      if (document.querySelector('.tkt-submenu-job')) return ok();
      var seen = new MutationObserver(function () { if (document.querySelector('.tkt-submenu-job')) { seen.disconnect(); ok(); } });
      seen.observe(document.body, { childList: true, subtree: true });
      setTimeout(function () { seen.disconnect(); ok(); }, 4000);
    });
  }
  // an indicator among the body card's, lit with a jump to what the resource has, else dimmed and running the job that writes it
  var RAN = 'tkt-indicator-ran';
  ui.indicator = function (o) {
    var box = o.box || document.querySelector('.tkt-card-rsrc > .tkt-card-label .tkt-rsrc-indicators'), a = document.createElement('a'), target = o.target;
    var lit = o.lit != null ? !!o.lit : !!target;
    if (!box || box.querySelector('.tkt-rsrc-indicator-' + o.name)) return null;
    a.className = 'tkt-rsrc-indicator tkt-rsrc-indicator-' + o.name + ' ' + (lit ? o.litTone || 'tkt-tone-success' : (o.wantTone || 'tkt-tone-danger') + ' tkt-rsrc-indicator-wanted');
    a.title = lit ? o.has : o.lacks + (o.job && o.hint !== false ? '; click to write it' : '');
    a.setAttribute('aria-label', a.title);
    a.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
      + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (lit && o.litPaths || o.paths) + '</svg>';
    a.href = location.pathname + location.search + (target ? '#' + target.id : '');
    a.addEventListener('click', function (e) {
      e.preventDefault();
      if (lit) { if (target) { history.replaceState(null, '', a.getAttribute('href')); target.scrollIntoView(); } return; }
      if (!o.job || !window.tktJobRun || !window.tktJobRun(o.job, a)) return;
      try { sessionStorage.setItem(RAN, o.name); } catch (err) {}
    });
    if (lit ? !target : !o.job) a.setAttribute('aria-disabled', 'true');
    box.append(a);
    // after the run that wrote it, the reloaded page shows the spot it wrote
    if (target && sessionStorage.getItem(RAN) === o.name) {
      sessionStorage.removeItem(RAN);
      ui.focus(target, { pulse: true });
    }
    if (o.job && window.tktJobFace) window.tktJobFace(o.job, a);
    return a;
  };
  // the metadata-complete indicator: a green check once every field named, else every field the kind has, is set; else a yellow keyframe that runs the job guessing the empty ones
  var KEYFRAME = '<path d="M13.225 18.412a1.595 1.595 0 0 1 -1.225 .588c-.468 0 -.914 -.214 -1.225 -.588l-4.361 -5.248a1.844 1.844 0 0 1 0 -2.328l4.361 -5.248a1.595 1.595 0 0 1 1.225 -.588c.468 0 .914 .214 1.225 .588l4.361 5.248a1.844 1.844 0 0 1 0 2.328l-4.361 5.248z"/>';
  // the indicator box inside the Metadata card's resource chip, once the ticket or wiki script has drawn that chip: its box for views or jobs where it splits them
  function chipMarks(which) {
    function box() { var at = '.tkt-card-label .tkt-card-chip .tkt-rsrc-indicators'; return document.querySelector(at + '.tkt-marks-' + which) || document.querySelector(at); }
    return new Promise(function (ok) {
      if (box()) return ok(box());
      var seen = new MutationObserver(function () { if (box()) { seen.disconnect(); ok(box()); } });
      seen.observe(document.body, { childList: true, subtree: true });
      setTimeout(function () { seen.disconnect(); ok(box()); }, 4000);
    });
  }
  // a wiki page's json from the data api, one fetch shared by all who ask while it is under way
  var wikiAsked = {};
  function wikiData(page) {
    var href = wikiHref(HOME, page);
    function done() { delete wikiAsked[href]; }
    if (!wikiAsked[href]) (wikiAsked[href] = dataOf(href)).then(done, done);
    return wikiAsked[href];
  }
  // a resource's metadata values and its empty fields: a whole wiki page's from its json, any other's by rpc
  ui.metadataOf = function (urn, fields) {
    var rpc = window.tkt && window.tkt.rpc, whole = urn.kind === 'wiki' && !fields && !urn.view && urn.id.indexOf('#') < 0 && !Object.keys(urn.params || {}).length;
    if (whole) return wikiData(urn.id).then(function (d) { return { urn: String(urn), values: d.metadata, empty: d.empties }; });
    return rpc ? rpc.call('ui.metadata', { urn: String(urn), fields: fields || undefined }) : Promise.reject(new Error('no rpc'));
  };
  ui.metadataIndicator = function (o) {
    o = o || {};
    var urn = o.urn || pageUrn(), rpc = window.tkt && window.tkt.rpc;
    if (!urn || !urn.id || !rpc || urn.kind === 'src') return Promise.resolve(null);
    return Promise.all([ui.metadataOf(urn, o.fields), chipMarks('jobs')]).then(function (got) {
      if (got[0].values == null) return null;
      var m = got[0], at = m.empty.map(function (f) { return '@' + f; }).join(' '), a = ui.indicator({
        box: got[1], name: 'metadata', job: o.job || 'guess-empties', lit: !m.empty.length, hint: false,
        paths: KEYFRAME, litPaths: '<path d="M4 6h16"/><path d="M6 12h12"/><path d="M9 18h2"/><path d="M15 19l2 2l4 -4"/>', wantTone: 'tkt-tone-warning',
        has: 'Metadata-Complete', lacks: 'Guess Empties: ' + at
      });
      if (a) a.dataset.tktSay = 'guessing ' + at;
      return a;
    }, function () { return null; });
  };
  // the related view of the page's resource, where its kind routes one, a star in its chip; its count asked of its api on first hover
  ui.viewMarks = function () {
    var urn = pageUrn(), api = urn && urn.id && new tkt.urn.Urn(urn.kind, urn.id, 'related').href();
    if (!api) return Promise.resolve(null);
    return chipMarks('views').then(function (box) {
      if (!box || box.querySelector('.tkt-view-related')) return null;
      var sb = ui.iconButton('star', 'Related Resources', api);
      sb.classList.add('tkt-view-related');
      sb.dataset.api = api;
      sb.addEventListener('mouseenter', function () {
        if (sb.dataset.count) return;
        sb.dataset.count = '…';
        fetch(api + '?limit=500', { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }).then(function (rep) {
          var n = (rep.items || []).filter(function (r) { return r.page ? r.page !== urn.id : urn.id.indexOf(r['#']) !== 0; }).length;
          sb.dataset.count = n;
          sb.title = n + ' related';
          sb.setAttribute('aria-label', sb.title);
        }, function () { delete sb.dataset.count; });
      });
      box.append(sb);
      var nb = urn.kind === 'ticket' && ui.topo && ui.topo.mark(urn.kind, urn.id);
      if (nb) sb.after(nb);
      return sb;
    }, function () { return null; });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.viewMarks); else ui.viewMarks();
  var SEQ_ICONS = { Up:'M12 5l0 14M18 11l-6 -6M6 11l6 -6', Prev: 'M11 17h6l-4 -5l4 -5h-6l-4 5z', Next: 'M13 7h-6l4 5l-4 5h6l4 -5z' };
  function seqIcon(name) {
    var box = document.createElement('span');
    box.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + SEQ_ICONS[name] + '"/></svg>';
    return box.firstChild;
  }
  function byName(a, b) { return a.localeCompare(b, undefined, { numeric: true }); }
  // a row of wiki pages as crumbs, styled as a ticket's related-ticket rows are
  function wikiList(title, nodes, home) {
    return ui.crumbRow(title, nodes.map(function (n) {
      return Object.assign({ id: n.page, href: n.none ? null : wikiHref(home, n.page), label: n.none ? n.tip : n.page, title: n.tip ? n.tip + ': ' + n.page : n.page }, n, { icon: n.icon && seqIcon(n.icon) });
    }), { kind: 'wiki', chips: title === 'Sequence', className: 'tkt-wiki-lineage' });
  }
  // the Prev and Next slots beside a page among the pages that share its up link, in their given order
  function around(page, all) {
    var i = all.indexOf(page);
    if (all.length < 2 || i < 0) return [[], []];
    var side = function (p, name) { return { page: p || '', icon: name, tip: name + ' page' + (p ? '' : ': None Set'), side: true, trail: name === 'Next', none: !p }; };
    return [[side(all[i - 1], 'Prev')], [side(all[i + 1], 'Next')]];
  }
  // any resource's Sequence row from its json view, as the spine gives every kind with a lineage: Prev, its parent as Up, then Next, in its kind's order; opts.chain, briefs of the parent's own ancestors root first, leads the parent
  function seqName(n) { return n.title || String(n.path || n.id).split('/').pop() || n.id; }
  function seqNode(n, extra) { return Object.assign({ id: n.id, kind: n.kind, path: n.path, folder: n.folder, label: seqName(n), href: n.href, title: seqName(n) }, extra); }
  // one with children and no parent heads its own sequence: nothing before it, its first child next
  ui.sequenceRow = function (d, opts) {
    var kids = (d && d.children) || [];
    if (!d || !(d.parent || kids.length)) return null;
    var seq = d.parent ? d.sequence || {} : { next: kids[0] }, chain = (opts && opts.chain) || [];
    function side(n, dir) {
      var at = { icon: seqIcon(dir), side: true, trail: dir === 'Next' };
      return n ? seqNode(n, Object.assign(at, { title: dir + ': ' + seqName(n) })) : Object.assign(at, { id: '', label: dir + ': None Set', title: dir + ': None Set', none: true });
    }
    var line = chain.map(function (n) { return seqNode(n); }).concat(d.parent ? [seqNode(d.parent, { icon: seqIcon('Up'), title: 'Parent: ' + seqName(d.parent) })] : []);
    var ends = (seq.prev || seq.next) ? [[side(seq.prev, 'Prev')], [side(seq.next, 'Next')]] : [[], []];
    var nav = ui.crumbRow('Sequence', ends[0].concat(line, ends[1]), { kind: d.kind, chips: true });
    nav.classList.add('tkt-sequence');
    return nav;
  };
  // any resource's Subtasks row from the same json view: its children in its kind's order, drawn as the Sequence row's chips
  ui.subtasksRow = function (d) {
    var kids = (d && d.children) || [];
    if (!kids.length) return null;
    var nav = ui.crumbRow('Subtasks', kids.map(function (n) { return seqNode(n); }), { kind: d.kind, chips: true });
    nav.classList.add('tkt-spread');
    return nav;
  };
  // a wiki page's Sequence, Template, and Children or Instances rows, from every page's parent and template metadata
  function wikiLineage(home, page, into, lineage) {
    _.allOf(home + '/ext/tkt/plugin/wiki').then(function (rows) {
      var up = {}, tpl = {}, kids = {}, out = [];
      [].concat(rows || []).forEach(function (r) {
        var l = r.lineage || {};
        if (l.parent) up[r.page] = l.parent;
        if (l.template) tpl[r.page] = l.template;
        if (l.children && l.children.length) kids[r.page] = l.children;
      });
      // a parent's children in the order its metadata lists them, any it misses after them by name; others by name
      var pointing = function (map, v) {
        var all = Object.keys(map).filter(function (p) { return map[p] === v; }).sort(byName), given = map === up ? (kids[v] || []).filter(function (p) { return all.indexOf(p) >= 0; }) : [];
        return given.concat(all.filter(function (p) { return given.indexOf(p) < 0; }));
      };
      var by = up[page] ? up : tpl[page] ? tpl : null;
      if (by) {
        var chain = [], seen = {}, at = by[page];
        // a parent's own parents lead the line, root first
        while (at && !seen[at]) { seen[at] = 1; chain.unshift({ page: at }); at = by === up ? up[at] : null; }
        Object.assign(chain[chain.length - 1], { icon: 'Up', tip: by === up ? 'Parent' : 'Template' });
        var sides = around(page, pointing(by, by[page]));
        if (by === up) ui.placeSequence(home + '/ext/tkt/plugin/wiki/?id=' + encodeURIComponent(page), into, { chain: chain.slice(0, -1).map(function (c) { return { id: c.page, href: wikiHref(home, c.page) }; }) });
        else out.push(['Sequence', sides[0].concat(chain, sides[1])]);
      }
      if (up[page] && tpl[page]) out.push(['Template', [{ page: tpl[page], icon: 'Up', tip: 'Template' }]]);
      var below = /^templates\//.test(page) ? ['Instances', pointing(tpl, page)] : ['Children', pointing(up, page)];
      if (below[1].length) out.push([below[0], below[1].map(function (p) { return { page: p }; })]);
      var last = null;
      out.forEach(function (r) {
        var nav = wikiList(r[0], r[1], home);
        nav.classList.add(r[0] === 'Sequence' ? 'tkt-sequence' : 'tkt-spread');
        if (last) last.after(nav); else into.prepend(nav);
        last = nav;
      });
      if (out.length) into.hidden = false;
      var under = pointing(up, page);
      if (lineage) lineage(tpl[page], up[page], under.concat(pointing(tpl, page).filter(function (p) { return under.indexOf(p) < 0; })).length);
    }, function () {});
  }
  var LINEAGE_ICONS = {
    template: '<path d="M4 6a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"/><path d="M4 12h8"/><path d="M12 15h8"/><path d="M12 9h8"/><path d="M12 4v16"/>',
    parent: '<path d="M10 5a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M3 19a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M17 19a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"/><path d="M6.5 17.5l5.5 -4.5l5.5 4.5"/><path d="M12 7l0 6"/>'
  };
  // a wiki page's template and parent as indicators: a dim blue link to the page when set, else dimmed
  function lineageMarks(home, template, parent, name, kids) {
    return [['Template', template, 'template'], ['Parent', parent, 'parent']].map(function (r) {
      var a = document.createElement('a'), parentMark = r[2] === 'parent', lit = r[1] || (parentMark && kids);
      a.className = 'tkt-rsrc-indicator tkt-rsrc-indicator-' + r[2] + (lit ? (parentMark ? ' tkt-tone-success' : ' tkt-tone-info') + ' tkt-rsrc-indicator-set' : ' tkt-rsrc-indicator-unset');
      a.title = r[0] + ': ' + (r[1] || 'None') + (parentMark && kids ? '\n' + kids + ' children and instances; click to list them' : '');
      a.setAttribute('aria-label', a.title);
      a.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
        + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + LINEAGE_ICONS[r[2]] + '</svg>';
      if (parentMark && kids) {
        a.append(Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicator-count', textContent: kids }));
        a.href = home + '/ext/tkt/plugin/wiki/?of=' + encodeURIComponent(name);
      } else if (r[1]) a.href = wikiHref(home, r[1]);
      else a.setAttribute('aria-disabled', 'true');
      return a;
    });
  }
  // a wiki page's template lamp: red when the page is a template, yellow linking to the one it follows, else dim
  function templateLamp(home, name, template) {
    var is = /^templates\//.test(name), a = document.createElement('a');
    a.className = 'tkt-wiki-tlamp ' + (is ? 'tkt-wiki-tlamp-is' : template ? 'tkt-wiki-tlamp-set' : 'tkt-wiki-tlamp-unset');
    a.title = is ? 'Page is a Template!' : 'Template: ' + (template || 'None');
    a.setAttribute('aria-label', a.title);
    a.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
      + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
      + '<path d="M19.875 6.27a2.225 2.225 0 0 1 1.125 1.948v7.284c0 .809 -.443 1.555 -1.158 1.948l-6.75 4.27a2.269 2.269 0 0 1 -2.184 0l-6.75 -4.27a2.225 2.225 0 0 1 -1.158 -1.948v-7.285c0 -.809 .443 -1.554 1.158 -1.947l6.75 -3.98a2.33 2.33 0 0 1 2.25 0l6.75 3.98h-.033z"/>'
      + '<path d="M10 8h4"/><path d="M12 8v8"/></svg>';
    if (!is && template) a.href = wikiHref(home, template);
    else a.setAttribute('aria-disabled', 'true');
    return a;
  }
  // a template's copies mark: lit while it may start many pages, dim and struck while a singleton; with a save, a click flips it
  function singletonMark(on, edit) {
    var a = document.createElement('a');
    a.className = 'tkt-wiki-single' + (on ? '' : ' on');
    a.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
      + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
      + '<path d="M7 9.667a2.667 2.667 0 0 1 2.667 -2.667h8.666a2.667 2.667 0 0 1 2.667 2.667v8.666a2.667 2.667 0 0 1 -2.667 2.667h-8.666a2.667 2.667 0 0 1 -2.667 -2.667z"/>'
      + '<path d="M4.012 16.737a2.005 2.005 0 0 1 -1.012 -1.737v-10c0 -1.1 .9 -2 2 -2h10c.75 0 1.158 .385 1.5 1"/>'
      + (on ? '<path d="M3 3l18 18"/>' : '') + '</svg>';
    a.title = on ? 'Singleton: starts one page' : 'Copies allowed: starts many pages';
    if (edit) a.title += on ? '; click to allow copies' : '; click to make it a singleton';
    a.setAttribute('aria-label', a.title);
    a.setAttribute('aria-pressed', on ? 'false' : 'true');
    if (!edit) { a.setAttribute('aria-disabled', 'true'); return a; }
    a.href = '#';
    a.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); edit.save(!on); });
    return a;
  }
  ui.wikiSingleton = singletonMark;
  // a wiki page copied beside itself as its next free <page>-<n>, which the browser then opens
  function wikiClone(home, page) {
    var note = ui.toast('Cloning ' + page + '…', 'info', 0);
    locked(true);
    window.tkt.rpc.call('wiki.clone', { page: page }, { error: 'Could not clone ' + page }).then(function (made) {
      location.assign(wikiHref(home, made));
    }, function () {
      locked(false);
      if (note) note.dismiss();
    });
  }
  // a resource renamed in the locbar by its kind's editor, a chip and its field; defined only on that kind's own page, so elsewhere the key passes through
  ui.rsrc = ui.rsrc || {};
  ui.rsrc.renamer = function (kind, editor) {
    var u = ui.pageUrn();
    if (!u || u.kind !== kind) return;
    ui.rsrc.rename = function () {
      var at = document.querySelector('#page-title .page-subtitle small') || document.querySelector('#page-title .page-subtitle');
      if (!at) return;
      var open = at.querySelector('[data-rsrc-rename]');
      if (open) return open.focus();
      var was = [].slice.call(at.childNodes), got = editor(u.id), field = got.field, before = field.textContent;
      field.setAttribute('data-rsrc-rename', '');
      got.chip.classList.add('tkt-locbar');
      at.replaceChildren(got.chip);
      field.addEventListener('blur', function () {
        setTimeout(function () { if (field.textContent === before && got.chip.isConnected) at.replaceChildren.apply(at, was); });
      });
      field.focus();
      getSelection().selectAllChildren(field);
    };
  };

  // the field a resource's title is in, by kind, for the urn actions that rewrite it; a wiki page's title is its name
  var TITLE_FIELD = { ticket: 'title' };
  // a resource's title before its Metadata card, the same for each kind: its chip, the title edited in place, then a menu of the actions that rewrite it
  ui.rsrcTitle = function (kind, id, chip, into) {
    var h = into || document.createElement('h2');
    h.id = 'rsrc-title';
    h.classList.add('content-title', 'tkt-rsrc-title');
    h.dataset.kind = kind;
    h.replaceChildren(chip);
    if (!chip.editTitle && !(TITLE_FIELD[kind] && window.tkt.urn)) return h;
    var box = urnActionsMenu('field');
    if (chip.editTitle) {
      var pencil = ui.iconButton('pencil', 'Click to edit');
      _.labelled(pencil, 'Edit');
      pencil.addEventListener('click', function (e) { e.preventDefault(); chip.editTitle(); });
      box.add(pencil);
    }
    if (TITLE_FIELD[kind] && window.tkt.urn) {
      var u = new tkt.urn.Urn(kind, id, null, { field: TITLE_FIELD[kind] });
      // the field's urn goes on the title's own text, so a run's value replaces the text and leaves the chip and menu standing
      var text = chip.querySelector('.tkt-' + kind + '-title') || h;
      text.setAttribute('data-urn', String(u));
      text.setAttribute('data-urn-menu', '');
      fieldActions(box, u);
    }
    h.append(box);
    return h;
  };
  function ticketTitle() {
    var h = document.querySelector('#rsrc-title[data-kind=ticket]:not(.tkt-rsrc-title-built)'), src = h && h.querySelector('[data-urn]');
    var u = src && tkt.urn.load(src.getAttribute('data-urn'));
    if (!u) return;
    var jumps = h.querySelector(':scope > .content-jumps');
    h.classList.add('tkt-rsrc-title-built');
    ui.rsrcTitle('ticket', u.id, ui.ticket({ id: u.id, title: src.textContent.trim(), label: false, mark: false, edit: { title: { byHand: true } } }), h);
    if (jumps) h.append(jumps);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ticketTitle); else ticketTitle();
  // a src page's chip in its Metadata card's label, as a ticket's is, its indicators a graph link and a folder's count
  function srcChip() {
    var h = document.querySelector('#rsrc-title[data-kind=src]:not(.tkt-rsrc-title-built)'), u = h && pageUrn();
    var label = document.querySelector('.tkt-src-fields > .tkt-card-label');
    if (!u || !label) return;
    h.classList.add('tkt-rsrc-title-built');
    var parts = tkt.urn.split(u.id) || [], marks = Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-views' });
    var graph = ui.topo.mark('src', u.id);
    graph.classList.add('tkt-rsrc-indicator', 'tkt-rsrc-indicator-graph');
    marks.append(graph);
    var cgit = document.querySelector('[data-tkt-src-cgit]');
    if (cgit) {
      var view = ui.iconButton('external-link', 'View in CGit', cgit.getAttribute('data-tkt-src-cgit'));
      view.classList.add('tkt-rsrc-indicator', 'tkt-rsrc-indicator-cgit');
      marks.append(view);
    }
    var meta = document.createElement('span');
    meta.className = 'tkt-card-meta tkt-card-chip';
    var count = h.getAttribute('data-tkt-src-count'), size = h.getAttribute('data-tkt-src-size');
    meta.append(': ', ui.src({ id: u.id, provider: parts[0], path: parts[2], href: location.pathname, marks: marks, count: count == null ? null : +count, size: size == null ? null : +size,
      jobMarks: Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-jobs' }) }));
    ui.cardBar(label).handle.append(meta);
    // its Sequence row from the page's own json view, at the top of the Metadata card
    ui.placeSequence(location.pathname + location.search, label.parentNode.querySelector(':scope > .tkt-card-body'));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', srcChip); else srcChip();
  // a folder's entries as a list or in newspaper columns, by a lamp among its Directory card's controls, lit until it is put out
  function srcFlow() {
    var card = document.querySelector('.tkt-src-list'), label = card && card.querySelector(':scope > .tkt-card-label');
    if (!label || !ui.newspaperToggle || label.querySelector('.tkt-newspaper-toggle')) return;
    ui.cardBar(label).frhs.prepend(ui.newspaperToggle({ key: 'tkt-src-list-view', on: true, lists: function () { return card.querySelectorAll('.tkt-src-entries'); } }));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', srcFlow); else srcFlow();
  // a wiki page's markdown in a card as a ticket's description is, under a Metadata card that names it in place of its leading title
  function wikiCard(md, page) {
    if (md.closest('.tkt-card')) return null;
    var home = HOME, q = encodeURIComponent(page || ''), tools = cardControls();
    if (page) tools.unshift(ui.iconButton('edit', 'Edit page', home + '/wikiedit?name=' + q));
    var icon = ui.kindIcon('wiki');
    icon.classList.add('tkt-card-icon');
    var card = ui.card({ kind: 'tkt-card-rsrc tkt-card-wiki', attrs: { id: 'card-rsrc' }, tools: tools });
    // the label is the ref that reads this body: the page's urn, dereferenced
    var ref = window.tkt && window.tkt.ref, Urn = window.tkt && window.tkt.urn && window.tkt.urn.Urn;
    var name = page && ref && Urn ? ui.cardName('Body', ref.chip(String(new Urn('wiki', page)), null, { clip: true, dereference: true })) : 'Wiki Page Body';
    var marks = document.createElement('span');
    marks.className = 'tkt-rsrc-indicators';
    ui.cardBar(card.querySelector('.tkt-card-label')).handle.prepend(icon, name, marks);
    if (page && md.firstElementChild && md.firstElementChild.tagName === 'H1') md.firstElementChild.remove();
    md.before(card);
    card.body.append(md);
    if (!page) return null;
    var details = ui.card({ kind: 'tkt-card-metadata tkt-card-wiki-fields', attrs: { id: 'card-metadata' }, tools: cardControls(home + '/whistory?name=' + q, home + '/attachlist?page=' + q) });
    // as a ticket's, the page's facts are a chip in the label row: its name and last edit, then who and how many versions
    var rpc = window.tkt && window.tkt.rpc;
    // renaming the page here leaves a retired name behind, so the page stays locked until the browser is on the new one
    var edit = rpc ? { name: { save: function (want) {
      var note = ui.toast('Renaming ' + page + ' to ' + want + '…', 'info', 0);
      locked(true);
      return ui.wikiMove(page, want).then(function () { location.replace(wikiHref(home, want)); }, function (e) {
        locked(false);
        if (note) note.dismiss();
        throw e;
      });
    } }, tags: { save: function (want) { return ui.wikiTags(page, want).then(function (t) { opts.tags = t; return t; }); } } } : {};
    // the name, renamed in place, is the page's title above its Metadata card; the card's chip has its lineage and tags
    var opts = { name: page, icon: false, home: home, templateLamp: true, copy: true, edit: { tags: edit.tags }, marks: Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-views' }), jobMarks: Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-jobs' }) };
    if (rpc && /^templates\//.test(page)) {
      opts.singleton = true;
      opts.edit.singleton = { save: function (want) {
        return rpc.call('wiki.meta_set', { page: page, meta: { singleton: want } }, { error: 'Could not change ' + page }).then(function (m) {
          opts.singleton = m.singleton !== false;
          chip.replaceWith(chip = ui.wiki(opts));
        });
      } };
    }
    // archiving moves the page under Archive/, so the browser follows it; deleting leaves nothing, so it goes to the wiki's index
    if (rpc) {
      opts.archive = function (name) {
        var urn = String(new Urn('wiki', name, null, { tool: 'self:archive' }));
        return ui.dialog({ label: 'Archive Page', text: 'Archive ' + name + '?', warn: 'It moves under Archive/, where it can be deleted.', go: 'Archive' }).then(function (said) {
          if (!said) return false;
          return rpc.call('ui.run', { urn: urn }, { success: name + ' archived', error: 'Could not archive ' + name }).then(function (r) { location.replace((window.tkt.urn.site || '') + r.href); });
        });
      };
      opts.remove = function (name) {
        return ui.wikiDelete(name).then(function (done) { if (done) location.replace(home + '/ext/tkt/plugin/wiki/'); return done; });
      };
    }
    var dlabel = details.querySelector('.tkt-card-label'), meta = document.createElement('span'), chip = ui.wiki(opts);
    meta.className = 'tkt-card-meta tkt-card-chip';
    meta.append(': ', chip);
    var dicon = ui.icon('list-details');
    dicon.classList.add('tkt-card-icon');
    ui.cardBar(dlabel).handle.prepend(dicon, 'Metadata', meta);
    card.before(details);
    details.before(ui.rsrcTitle('wiki', page, ui.wiki({ name: page, icon: false, home: home, edit: { name: edit.name && Object.assign({ byHand: true }, edit.name) } })));
    wikiLineage(home, page, details.body, function (template, parent, kids) {
      opts.lineage = { template: template, parent: parent, kids: kids };
      chip.replaceWith(chip = ui.wiki(opts));
    });
    var data = wikiData(page);
    data.then(function (d) {
      var tags = d.metadata && d.metadata.tags;
      if (!(tags && tags.length)) return;
      opts.tags = tags;
      chip.replaceWith(chip = ui.wiki(opts));
    }).catch(function () {});
    // a template's singleton is not among a page's metadata fields, so it is still asked for
    if (rpc && opts.singleton != null) rpc.call('wiki.meta', { page: page }).then(function (m) {
      if (!m || m.singleton !== false) return;
      opts.singleton = false;
      chip.replaceWith(chip = ui.wiki(opts));
    }).catch(function () {});
    data.then(function (d) {
      var rows = d.history;
      if (!rows || !rows.length) return;
      var first = rows[0], last = rows[rows.length - 1], who = document.createElement('span'), a = document.createElement('a');
      opts.date = last.time.slice(0, 16);
      chip.replaceWith(chip = ui.wiki(opts));
      who.className = 'tkt-wiki-who shy';
      who.textContent = ' by ' + last.who + (first.who !== last.who ? ', made by ' + first.who + ' ' + first.time.slice(0, 10) : '') + ' · ';
      a.href = home + '/whistory?name=' + q; a.textContent = rows.length + (rows.length > 1 ? ' versions' : ' version');
      who.append(a);
      meta.append(who);
    }).catch(function () {});
    return details;
  }
  // a src file's markdown, as the src page draws it for md_edit, in a body card with its contents
  function srcCard(held) {
    var urn = held.getAttribute('data-tkt-src-urn'), md = held.querySelector('.markdown'), ref = window.tkt.ref, icon = ui.kindIcon('src', String(urn || '').split('::').pop());
    if (!md) return;
    held.replaceWith(md);
    md.setAttribute('data-tkt-src-urn', urn);
    var card = ui.card({ kind: 'tkt-card-rsrc tkt-card-src', attrs: { id: 'card-rsrc' }, tools: cardControls() });
    icon.classList.add('tkt-card-icon');
    ui.cardBar(card.querySelector('.tkt-card-label')).handle.prepend(icon, ui.cardName('Body', ref ? ref.chip(urn, null, { clip: true, dereference: true }) : urn));
    md.before(card);
    card.body.append(md);
    ui.toc(md, { compact: 0, first: true, urn: urn });
    ui.urnMenus(md);
  }
  // reader mode: the page's resource body card, the live one with its view modes, moved into a full-screen modal and put back when it closes
  ui.reader = function () {
    var open = document.querySelector('dialog.tkt-reader[open]');
    if (open) return open.tktLeave();
    var card = [].filter.call(document.querySelectorAll('.tkt-card-rsrc'), function (c) { return c.offsetParent && !c.closest('dialog'); })[0];
    if (!card) return;
    var dialog = ui.modal('tkt-reader tkt-modal-card'), mark = document.createElement('div'), still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    // the card's place keeps its height, so the page under the reader holds still
    mark.style.height = card.offsetHeight + 'px';
    // the reader has no fold of its own, so a collapsed card opens for it and folds again when it leaves
    var fold = card.classList.contains('tkt-collapsed') && card.querySelector(':scope > .tkt-card-label .tkt-fold');
    if (fold) fold.click();
    card.before(mark);
    dialog.append(card);
    // the dialog grows from the card's place on the page to full screen, and shrinks back there when it leaves
    function start() {
      var r = mark.getBoundingClientRect(), top = Math.max(0, r.top), h = Math.min(innerHeight, r.bottom) - top;
      return { transform: 'translate(' + r.left + 'px, ' + top + 'px)', clipPath: 'inset(0px ' + Math.max(0, innerWidth - r.width) + 'px ' + Math.max(0, innerHeight - h) + 'px 0px round 8px)' };
    }
    function morph(out) {
      if (still || !dialog.animate) return Promise.resolve();
      var frames = [start(), { transform: 'translate(0px, 0px)', clipPath: 'inset(0px 0px 0px 0px round 0px)' }], shade = [{ opacity: 0 }, { opacity: 1 }];
      var timing = { duration: 280, easing: 'cubic-bezier(0.2, 0, 0, 1)', fill: 'forwards' };
      dialog.animate(out ? shade.reverse() : shade, Object.assign({ pseudoElement: '::backdrop' }, timing));
      return dialog.animate(out ? frames.reverse() : frames, timing).finished;
    }
    var leaving = false;
    dialog.tktLeave = function () {
      if (leaving) return;
      leaving = true;
      morph(true).then(function () { dialog.close(); });
    };
    dialog.addEventListener('cancel', function (e) { e.preventDefault(); dialog.tktLeave(); });
    dialog.addEventListener('close', function () { mark.replaceWith(card); dialog.remove(); if (fold && !card.classList.contains('tkt-collapsed')) fold.click(); });
    dialog.showModal();
    morph(false);
    // the toast is moved into the dialog, since the page under a modal is hidden behind it
    var note = ui.toast && ui.toast('Reader Mode: hit ; again to exit', { variant: 'info', duration: 3500, position: 'top-center' });
    if (note && note.el) {
      var stack = document.createElement('div');
      stack.className = 'tkt-toasts tkt-toasts-top-center tkt-reader-toasts';
      stack.append(note.el);
      dialog.append(stack);
    }
    return dialog;
  };
  // the page's Mode menu for a src handle: the mode actions that fit the urn, the page-wide ones as faces of the lamps the locbar shows too
  ui.srcModes = function (urn, own) {
    var group = ui.flyout('View Mode', ui.icon('eye'), []), menu = group.querySelector('.tkt-urn-actions-submenu');
    group.classList.add('tkt-card-sub', 'tkt-card-mode');
    function put(b, a) {
      b.setAttribute('role', 'menuitem');
      b.tabIndex = -1;
      if (!b.querySelector('.tkt-urn-action-label')) _.labelled(b, (a.label || a.name).replace(_.GROUPS.mode.prefix, ''));
      menu.insertBefore(b, menu.querySelector(':scope > .tkt-git-cgit'));
    }
    // own: the modes over the urn's own text, as a preview of it shows, not the page's
    if (urn) (own ? ui.modeLamps(urn, put) : ui.modeFaces(urn, put, true));
    return group;
  };
  // a src or job page's submenu handle: the resource icon and its urn, holding the permalink, with the plugin's chip far right; a markdown file's wysiwyg toggle beside it goes to the editor's view and back
  function srcSubmenu(urn) {
    var bar = ui.submenu.group && ui.submenu.bar();
    if (!bar || bar.handle.querySelector(':scope > .tkt-src-handle')) return;
    var modes = ui.srcModes(urn), at = document.querySelector('[data-tkt-src-cgit]');
    // a git file's link out to cgit, last in the handle's view mode menu as the git page has it
    if (at) {
      var out = ui.submenu.item({ href: at.getAttribute('data-tkt-src-cgit'), icon: 'external-link', label: 'View in CGit', title: 'View in CGit', className: 'tkt-git-cgit' });
      out.target = '_blank';
      out.setAttribute('role', 'menuitem');
      modes.querySelector('.tkt-urn-actions-submenu').append(out);
    }
    ui.submenu.handle({ className: 'tkt-src-handle', kept: true, label: urn.replace(/^urn:tkt:/, ''), title: urn, items: [modes] });
    ui.submenu().hidden = false;
    if (ui.fitSubmenu) ui.fitSubmenu();
    // the urn actions were drawn before this submenu was, so they are drawn again into it
    if (ui.submenuActions) ui.submenuActions();
  }
  // a wiki page's markdown gets its contents; a ticket's description gets them in its Metadata card
  ui.pageToc = function () {
    document.querySelectorAll('.tkt-src-md[data-tkt-src-urn]').forEach(srcCard);
    var src = document.querySelector('[data-tkt-src-urn]');
    if (src) srcSubmenu(src.getAttribute('data-tkt-src-urn'));
    // a src file's rendered markdown is a resource body, dressed as a ticket's is
    var srcMd = src && document.querySelector('.tkt-src-body > .tkt-card-body > .markdown'), srcUrn = srcMd && tkt.urn.load(src.getAttribute('data-tkt-src-urn'));
    if (srcUrn) {
      srcMd.setAttribute('data-tkt-src-urn', String(srcUrn));
      ui.toc(srcMd, { compact: 0, into: document.querySelector('.tkt-src-fields > .tkt-card-body') || undefined, first: true, urn: String(srcUrn) });
      ui.urnMenus(srcMd);
    }
    var job = document.querySelector('[data-tkt-subtitle-urn^="urn:tkt:job:"]');
    if (job) srcSubmenu(job.getAttribute('data-tkt-subtitle-urn'));
    // a wiki page's or ticket's body is a resource body, which the core styling treats alike
    var page = wikiPage();
    if (page || ticketShown()) document.querySelectorAll('.content').forEach(function (c) { c.classList.add('tkt-rsrc-body'); });
    if (page) {
      document.querySelectorAll('.content > .markdown').forEach(function (md) {
        var details = wikiCard(md, page);
        ui.toc(md, { compact: 0, into: details ? details.body : undefined, first: true, urn: page && window.tkt.urn && String(new window.tkt.urn.Urn('wiki', page)), improve: sectionImprover(page && { kind: 'wiki', id: page }) });
        if (details) details.body.hidden = !details.body.children.length;
      });
      ui.permalinks();
      pulseKept();
    }
    // the body card stands for its resource's urn, so a run on the whole resource has it to aim at
    var own = (page || ticketShown()) && pageUrn();
    if (own) document.querySelectorAll('.tkt-card-rsrc').forEach(function (c) { tkt.urn.mark(c, own.kind, own.id, false); });
    if (!ticketShown()) return;
    ui.ticketSubtasks();
    var md =document.querySelector('.tkt-card-rsrc .tkt-card-body > .markdown'), fields = document.querySelector('.tkt-card-metadata'), into = fields && fields.querySelector(':scope > .tkt-card-body');
    var tid = fields && fields.getAttribute('data-tkt-id');
    var opts = { levels: 'h1, h2, h3, h4', into: into || undefined, first: true, urn: tid && window.tkt.urn && String(new window.tkt.urn.Urn('ticket', tid)), improve: sectionImprover(fields && { kind: 'ticket', id: fields.getAttribute('data-tkt-id') }) };
    if (md && ui.toc(md, opts) && into) into.hidden = false;
    var seq = into && into.querySelector(':scope > nav.tkt-sequence');
    if (seq) into.prepend(seq);
    pulseKept();
  };
  // each toc entry of a ticket or wiki page gets its section's tform chip, the same as its heading's
  function sectionImprover(of) {
    var kind = of && (of.kind || (of.ticket ? 'ticket' : '')), id = of && (of.id || of.ticket);
    return kind && id && tkt.urn ? function (slug) { return slug ? tformChip(kind, id, slug) : null; } : undefined;
  }
  // started here, once everything a spa calls is defined
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', spaAuto); else spaAuto();

  // after the other deferred scripts, as the irc plugin's, have run
  if (document.readyState === 'complete') ui.pageToc(); else { document.addEventListener('DOMContentLoaded', ui.pageToc); window.addEventListener('load', ui.pageToc); }

  // a link to fossil's search page opens the search box instead
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('header a[href$="/search"], .mainmenu a[href$="/search"]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault(); ui.search();
  });
  Object.assign(_, { jobsDrawn: jobsDrawn, landed: landed, lineageMarks: lineageMarks, locked: locked, sectionImprover: sectionImprover, templateLamp: templateLamp, wikiClone: wikiClone });
})();
