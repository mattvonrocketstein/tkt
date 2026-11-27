// shared page pieces, loaded on every page, fossil's own and the plugins'
(function () {
  'use strict';
  var ui = window.tktUi = window.tktUi || {};
  window.tkt = window.tkt || {};
  window.tkt.ui = ui;
  // this plugin's web folder, where its icons are served
  var script = document.currentScript, FILES = script ? script.src.replace(/\/ui\.js(\?.*)?$/, '') : '';
  // ui.css draws chips not yet built as empty placeholders only while this script runs, so without it their fallback text shows
  document.documentElement.classList.add('tkt-ui-js');

  // whether the omnibus serves rich display; a remembered yes answers at once while the slow cgi call refreshes it
  var RICH = 'tkt-rich', richAnswer, remembered;
  try { remembered = localStorage.getItem(RICH); } catch (e) {}
  ui.rich = function () {
    if (richAnswer) return richAnswer;
    var asked = fetch(FILES + '/rich').then(function (r) { return r.ok ? r.json() : null; }, function () { return null; })
      .then(function (j) { var on = !!(j && j.rich); if (j) try { localStorage.setItem(RICH, on ? '1' : '0'); } catch (e) {} return on; });
    richAnswer = remembered === '1' ? new Promise(function (ok) {
      function go() { setTimeout(ok, 0, true); }
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
    }) : asked;
    return richAnswer;
  };
  // a page a view upgrades stays hidden until the upgrade lands, so it draws once; a failsafe shows the plain page if it never does
  var WAIT = 'tkt-rich-wait', holds = 1, waitTimer;
  function release() {
    if (--holds > 0) return;
    clearTimeout(waitTimer);
    document.documentElement.classList.remove(WAIT);
  }
  ui.richHold = function () {
    var done = false;
    holds++;
    return function () { if (!done) { done = true; release(); } };
  };
  (function () {
    if (remembered === '0' || !/\/(rptview|tktview|tktnew|search)\b/.test(location.pathname)) { holds = 0; document.documentElement.classList.remove(WAIT); return; }
    document.documentElement.classList.add(WAIT);
    waitTimer = setTimeout(function () { holds = 1; release(); }, 1500);
    var ready = new Promise(function (ok) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ok); else ok(); });
    Promise.all([ui.rich(), ready]).then(function () { setTimeout(release, 0); });
  })();

  // the element with this id pulses, or stops with false; no second argument flips it. returns whether it now pulses
  ui.pulse = function (id, on) {
    var el = document.getElementById(id);
    if (!el) return false;
    return el.classList.toggle('tkt-pulse', on === undefined ? undefined : !!on);
  };

  // the site logo turns to its pulsing thinking icon while the page works, and back with false; no argument flips it
  ui.thinking = function (on) {
    var title = document.getElementById('page-title');
    if (!title) return false;
    var now = title.classList.toggle('tkt-thinking', on === undefined ? undefined : !!on);
    ui.pulse('page-title', now);
    return now;
  };

  // tabbed cards: shows the named tab of a card, or its default with no name, and returns the tab now shown; see the README
  ui.tab = function (card, name) {
    if (typeof card === 'string') card = document.getElementById(card);
    card = card && card.closest('.tkt-card');
    if (!card) return null;
    var tabs = [].slice.call(card.querySelectorAll('.tkt-tab[data-tab]'));
    var pick = tabs.filter(function (t) { return t.dataset.tab === name; })[0]
      || tabs.filter(function (t) { return t.hasAttribute('data-tab-default'); })[0] || tabs[0];
    if (!pick) return null;
    var now = pick.dataset.tab;
    tabs.forEach(function (t) {
      var on = t === pick;
      t.classList.toggle('tkt-tab-active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
    });
    [].forEach.call(card.querySelectorAll('.tkt-tab-panel, [data-tab-for]'), function (el) {
      el.hidden = (el.dataset.tabFor || el.dataset.tab) !== now;
    });
    card.dispatchEvent(new CustomEvent('tkt-tab', { bubbles: true, detail: { tab: now } }));
    return now;
  };
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('.tkt-tab[data-tab]');
    if (!t) return;
    e.preventDefault();
    var now = ui.tab(t, t.dataset.tab);
    // a tab other than the default is kept in the hash, so a reload or a shared link opens it
    var dflt = t.closest('.tkt-card').querySelector('.tkt-tab[data-tab-default]');
    // full paths, since fossil's base tag would resolve a bare hash against another page
    var here = location.pathname + location.search;
    history.replaceState(null, '', dflt && dflt.dataset.tab === now ? here : here + '#' + now);
  });
  function tabFromHash() {
    var name = decodeURIComponent(location.hash.slice(1));
    if (!name) return;
    [].forEach.call(document.querySelectorAll('.tkt-tab'), function (t) {
      if (t.dataset.tab === name) ui.tab(t, name);
    });
  }
  // a tab row with data-more hides the tabs that overflow its card's label, keeping the active one, and shows a More link instead
  function fitTabs(row) {
    var label = row.closest('.tkt-card-label'), more = row.querySelector('.tkt-tabs-more');
    if (!label) return;
    if (!more) {
      more = document.createElement('a');
      more.className = 'tkt-tabs-more';
      more.href = row.dataset.more;
      more.textContent = '( More )';
      row.appendChild(more);
    }
    var tabs = [].slice.call(row.querySelectorAll('.tkt-tab'));
    tabs.forEach(function (t) { t.hidden = false; });
    more.hidden = true;
    var cs = getComputedStyle(label), others = 0;
    [].forEach.call(label.children, function (el) { if (el !== row) others += el.getBoundingClientRect().width; });
    var room = label.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - others - 24;
    if (row.scrollWidth <= room) return;
    more.hidden = false;
    var gap = parseFloat(getComputedStyle(row).columnGap) || 0, used = more.getBoundingClientRect().width;
    var active = tabs.filter(function (t) { return t.classList.contains('tkt-tab-active'); })[0];
    if (active) used += active.getBoundingClientRect().width + gap;
    tabs.forEach(function (t) {
      if (t === active) return;
      var w = t.getBoundingClientRect().width + gap;
      if (used + w <= room) used += w; else t.hidden = true;
    });
  }
  function fitAll() { [].forEach.call(document.querySelectorAll('.tkt-tabs[data-more]'), fitTabs); }
  ui.fitTabs = fitAll;
  window.addEventListener('resize', fitAll);
  function tabsReady() { tabFromHash(); fitAll(); }
  window.addEventListener('hashchange', tabFromHash);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', tabsReady); else tabsReady();

  // a logo naming groups gathers those main-menu entries into its own dropdown, in its order, and again as late entries appear
  function logoMenu() {
    var wrap = document.querySelector('header .logo .tkt-logo-wrap[data-tkt-logo-group]'), ul = document.querySelector('.mainmenu ul');
    if (!wrap || !ul || !ul.classList.contains('tkt-grouped')) return;
    var b = wrap.querySelector('.tkt-logo'), built = wrap.querySelector(':scope > nav.tkt-drop'), nav = built || document.createElement('nav');
    nav.className = 'tkt-drop'; nav.title = b.getAttribute('aria-label') || 'Site';
    var order = wrap.getAttribute('data-tkt-logo-group').split('|').filter(Boolean).map(function (k, i) { return /^-+$/.test(k) ? '-' + i : k; });
    function place(row, k) {
      row.setAttribute('data-tkt-logo-k', k);
      var at = order.indexOf(k), next = [].filter.call(nav.children, function (c) { return order.indexOf(c.getAttribute('data-tkt-logo-k')) > at; })[0];
      nav.insertBefore(row, next || null);
    }
    order.forEach(function (k) {
      if (/^-\d+$/.test(k)) {
        if (!nav.querySelector(':scope > [data-tkt-logo-k="' + k + '"]')) place(document.createElement('hr'), k);
        return;
      }
      var lis = [].slice.call(ul.querySelectorAll('li[data-tkt-drop="' + k + '"], li[data-tkt-group="' + k + '"]'));
      if (k === 'display') lis = lis.concat([].slice.call(ul.querySelectorAll('li.tkt-displayli')));
      if (!lis.length) lis = [].filter.call(ul.children, function (li) { var a = li.querySelector('a'); return a && (a.getAttribute('aria-label') || '').indexOf(k) === 0; });
      lis.forEach(function (li) {
        var drop = li.querySelector('nav.tkt-drop');
        if (drop && k === 'admin') {
          [].slice.call(drop.children).forEach(function (row) { place(row, k); });
          li.remove(); return;
        }
        if (drop) {
          var sub = document.createElement('div'), t = li.querySelector('a[aria-haspopup]'), label = document.createElement('span');
          sub.className = 'tkt-subdrop';
          label.textContent = t.getAttribute('aria-label') || drop.title; t.appendChild(label);
          sub.appendChild(t); sub.appendChild(drop); place(sub, k); li.remove(); return;
        }
        var src = li.querySelector('a'); if (!src) return;
        var row = document.createElement('a'), text = document.createElement('span');
        row.href = src.getAttribute('href'); row.innerHTML = src.innerHTML;
        text.textContent = src.getAttribute('aria-label') || src.textContent; row.appendChild(text);
        place(row, k); li.remove();
      });
    });
    // separators left with nothing between them go too
    [].slice.call(ul.children).forEach(function (li) {
      if (!li.classList.contains('tkt-menusep')) return;
      var p = li.previousElementSibling, n = li.nextElementSibling;
      if (!p || !n || n.classList.contains('tkt-menusep')) li.remove();
    });
    // a divider shows only between two sections that have entries
    var prev = null;
    [].forEach.call(nav.children, function (c) {
      if (c.tagName !== 'HR') { prev = c; return; }
      c.hidden = !prev || prev.tagName === 'HR';
      if (!c.hidden) prev = c;
    });
    if (prev && prev.tagName === 'HR') prev.hidden = true;
    if (built || !nav.querySelector(':scope > :not(hr)')) return;
    b.setAttribute('aria-haspopup', 'true'); b.setAttribute('aria-expanded', 'false');
    wrap.appendChild(nav);
    function show(on) { nav.style.display = on ? 'block' : ''; b.setAttribute('aria-expanded', on ? 'true' : 'false'); }
    b.addEventListener('click', function (e) { e.preventDefault(); show(nav.style.display !== 'block'); });
    document.addEventListener('click', function (e) { if (!wrap.contains(e.target)) show(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') show(false); });
  }
  // a tick after DOMContentLoaded, once the skin's dropdowns exist; till then the logo's placeholder link stays put
  var early = document.querySelector('header .logo .tkt-logo-wrap[data-tkt-logo-group] .tkt-logo');
  if (early) early.addEventListener('click', function (e) { e.preventDefault(); });
  document.addEventListener('DOMContentLoaded', function () { setTimeout(logoMenu); });
  if (document.readyState !== 'loading') setTimeout(logoMenu);
  window.addEventListener('load', function () { setTimeout(logoMenu); });

  // a script added to the page once per src, resolving when it has run
  var scripts = {};
  ui.script = function (src) {
    if (!scripts[src]) {
      scripts[src] = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = function () { delete scripts[src]; reject(new Error('could not load ' + src)); };
        document.head.appendChild(s);
      });
    }
    return scripts[src];
  };

  // the shared react, loaded on first call only, resolving to its parts: React, ReactDOM, createRoot, jsxRuntime, html, and the tkt.events hooks useEvents and useEvent
  ui.react = function () {
    return ui.script(FILES + '/vendor/react/react.js').then(function () {
      if (!window.TktReact) throw new Error('react is not built; make deps.react');
      return window.TktReact;
    });
  };

  // json from url every few seconds to onTick until it says it is done, onTick returns false or stop is called; see the README
  ui.poll = function (url, onTick, opts) {
    opts = opts || {};
    var every = opts.interval || 2000, tries = opts.tries || 5;
    var until = opts.until || function (data) { return data && data.running === false; };
    var timer = null, stopped = false, failed = 0, last = null, settle, fail;
    var done = new Promise(function (resolve, reject) { settle = resolve; fail = reject; });
    function finish() { stopped = true; clearTimeout(timer); settle(last); }
    function tick() {
      if (stopped) return;
      fetch(url, { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
        .then(function (r) {
          return r.json().then(function (j) { if (!r.ok) throw new Error(j && j.error || 'http ' + r.status); return j; });
        })
        .then(function (data) {
          if (stopped) return;
          failed = 0;
          last = data;
          if (onTick && onTick(data) === false || until(data)) finish();
          else timer = setTimeout(tick, every);
        }, function (e) {
          if (stopped) return;
          // each failure in a row waits twice as long, and enough of them end the poll
          if (++failed >= tries) { stopped = true; fail(e); return; }
          timer = setTimeout(tick, every * Math.pow(2, failed));
        });
    }
    tick();
    return { stop: finish, done: done };
  };

  // one of ui's icons as a span drawn by a mask, so it takes the text color
  ui.icon = function (name) {
    var mask = document.createElement('span');
    mask.className = 'tkt-ui-icon';
    mask.setAttribute('aria-hidden', 'true');
    mask.style.setProperty('--tkt-icon', 'url("' + FILES.replace('/ext/tkt/plugin/', '/uv/plugin/') + '/icons/' + name + '.svg")');
    return mask;
  };

  // a sprite that cross-fades a cycle of icon names, one step each
  ui.sprite = function (steps, size, secsPerStep) {
    var el = document.createElement('span'), n = steps.length, step = (secsPerStep || 1.2) * 1000, s = 1 / n, f = s * 0.35;
    el.className = 'tkt-ui-sprite';
    el.setAttribute('aria-hidden', 'true');
    if (size) el.style.setProperty('--tkt-sprite-size', typeof size === 'number' ? size + 'px' : size);
    el.style.setProperty('--tkt-sprite-period', (step * n / 1000) + 's');
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    steps.forEach(function (name, i) {
      var layer = ui.icon(name);
      el.append(layer);
      if (still) { if (i === 0) layer.style.opacity = 1; return; }
      layer.animate([
        { offset: 0, opacity: 0 },
        { offset: f, opacity: .85 },
        { offset: s, opacity: .85 },
        { offset: s + f, opacity: 0 },
        { offset: 1, opacity: 0 }
      ], { duration: step * n, iterations: Infinity, easing: 'ease-in-out', delay: -((n - i) % n) * step });
    });
    return el;
  };
  // a stack of two, three or four layers in an uneven order, so the loop is hard to spot
  var STACKS = ['stack', 'stack-2', 'stack-3', 'stack-2', 'stack-3', 'stack', 'stack-2', 'stack', 'stack-3', 'stack-2', 'stack', 'stack-3'];
  ui.stack = function (size, secsPerStep) { return ui.sprite(STACKS, size, secsPerStep); };

  // a borderless button showing one icon, its label the tooltip; with href it is a link instead
  ui.iconButton = function (name, label, href) {
    var el = document.createElement(href ? 'a' : 'button');
    if (href) el.href = href; else el.type = 'button';
    el.className = 'tkt-ui-iconbtn';
    el.title = label;
    el.setAttribute('aria-label', label);
    el.append(ui.icon(name));
    return el;
  };

  // every card gets an id, from its label unless it has one, and a permalink to it first among its label's controls
  ui.permalinks = function () {
    var taken = {};
    document.querySelectorAll('.tkt-card').forEach(function (card) {
      var label = card.querySelector(':scope > .tkt-card-label');
      if (!label || label.querySelector('.tkt-card-permalink') || card.closest('dialog')) return;
      if (!card.id) {
        var bare = label.cloneNode(true);
        bare.querySelectorAll('.tkt-tabs, .tkt-card-meta, .tkt-card-ctl, button, label, input').forEach(function (el) { el.remove(); });
        var name = bare.textContent.trim() || [].map.call(label.querySelectorAll('.tkt-tab'), function (t) { return t.dataset.tab || t.textContent; }).join(' ');
        var slug = 'card-' + (name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'n'), id = slug, i = 2;
        while (taken[id] || document.getElementById(id)) id = slug + '-' + i++;
        card.id = id;
      }
      taken[card.id] = true;
      // full paths, since fossil's base tag would resolve a bare hash against another page
      var a = ui.iconButton('hash', 'Permalink', location.pathname + location.search + '#' + card.id);
      a.classList.add('tkt-card-permalink');
      a.removeAttribute('title');
      // a plain click copies the full address and puts it in the address bar; a modified click still opens the link
      a.addEventListener('click', function (e) {
        if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        history.replaceState(null, '', a.getAttribute('href'));
        ui.copy(a.href).then(function (ok) { ui.toast(ok ? 'Permalink copied' : 'Could not copy the permalink', ok ? 'success' : 'warning', 2000); });
      });
      var ctl = label.querySelector(':scope > .tkt-card-ctl');
      if (!ctl) { ctl = document.createElement('span'); ctl.className = 'tkt-card-ctl'; label.append(ctl); }
      ctl.prepend(a);
    });
    var want = decodeURIComponent(location.hash.slice(1)), hit = want && document.getElementById(want);
    if (hit && hit.classList.contains('tkt-card')) hit.scrollIntoView();
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.permalinks); else ui.permalinks();

  // copy text, resolving true once done; call inside a click, since the textarea copy (in the open dialog, as a modal leaves the page inert) must run there before the async api
  ui.copy = function (text) {
    var host = (document.activeElement && document.activeElement.closest && document.activeElement.closest('dialog[open]')) || document.body;
    var x = document.createElement('textarea'), ok = false;
    x.value = text;
    x.style.position = 'fixed';
    x.style.opacity = '0';
    host.appendChild(x);
    x.select();
    try { ok = document.execCommand('copy'); } catch (e) {}
    x.remove();
    if (ok) return Promise.resolve(true);
    if (!navigator.clipboard) return Promise.resolve(false);
    return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return false; });
  };

  // a clipboard button that copies text, or what a function gives at click time, showing a check for a moment
  ui.copyButton = function (text, label) {
    label = label || 'Copy';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tkt-ui-iconbtn tkt-ui-copy';
    function face(name, tip) { btn.replaceChildren(ui.icon(name)); btn.title = tip; btn.setAttribute('aria-label', tip); }
    face('clipboard', label);
    btn.addEventListener('click', function () {
      var value = typeof text === 'function' ? text() : text;
      ui.copy(value).then(function (ok) {
        if (!ok) { ui.toast('Could not copy ' + value, 'danger'); return; }
        face('clipboard-check', 'Copied');
        clearTimeout(btn._t);
        btn._t = setTimeout(function () { face('clipboard', label); }, 1500);
      });
    });
    return btn;
  };

  // a card as libtkt.ui.card draws one, from the same spec: label (html), kind, tabs (key, label, count), active, meta (html), tools (nodes), attrs, body (a node or html)
  ui.card = function (spec) {
    spec = spec || {};
    var card = document.createElement('div'), label = document.createElement('div'), body = document.createElement('div');
    var tabs = (spec.tabs || []).map(function (t) {
      return Array.isArray(t) ? { key: t[0], label: t[1] || t[0], count: t[2] } : typeof t === 'string' ? { key: t, label: t } : t;
    });
    card.className = 'tkt-card' + (spec.kind ? ' ' + spec.kind : '');
    Object.keys(spec.attrs || {}).forEach(function (k) { card.setAttribute(k, spec.attrs[k]); });
    card.dataset.tktCard = JSON.stringify({ label: spec.label || '', kind: spec.kind || '', tabs: tabs, active: spec.active || null, meta: spec.meta || '', spa: spec.spa || undefined });
    label.className = 'tkt-card-label';
    label.innerHTML = spec.label || '';
    if (tabs.length) {
      var row = document.createElement('span'), on = tabs.some(function (t) { return t.key === spec.active; }) ? spec.active : tabs[0].key;
      row.className = 'tkt-tabs';
      row.setAttribute('role', 'tablist');
      tabs.forEach(function (t, i) {
        var a = document.createElement('a');
        a.href = '#' + t.key;
        a.className = 'tkt-tab' + (t.key === on ? ' tkt-tab-active' : '');
        a.setAttribute('role', 'tab');
        a.dataset.tab = t.key;
        if (!i) a.setAttribute('data-tab-default', '');
        a.setAttribute('aria-selected', t.key === on ? 'true' : 'false');
        a.textContent = t.label;
        if (t.count != null) { var n = document.createElement('span'); n.className = 'tkt-card-meta'; n.textContent = t.count; a.append(' ', n); }
        row.append(a);
      });
      label.append(row);
    }
    if (spec.meta) { var meta = document.createElement('span'); meta.className = 'tkt-card-meta'; meta.innerHTML = spec.meta; label.append(meta); }
    if (spec.tools && spec.tools.length) {
      var tools = document.createElement('span');
      tools.className = 'tkt-card-ctl tkt-card-tools';
      tools.append.apply(tools, spec.tools);
      label.append(tools);
    }
    body.className = 'tkt-card-body';
    if (typeof spec.body === 'string') body.innerHTML = spec.body; else if (spec.body) body.append(spec.body);
    card.append(label, body);
    card.body = body;
    return card;
  };

  // a modal dialog that closes on a click on its backdrop; given a card spec, the dialog holds that card with a close tool, else it is bare for replaceChildren, opened with showModal
  ui.modal = function (spec) {
    if (typeof spec !== 'object' || !spec) spec = { className: spec };
    var dialog = document.createElement('dialog');
    dialog.className = 'tkt-modal' + (spec.className ? ' ' + spec.className : '');
    dialog.addEventListener('click', function (e) { if (e.target === dialog) dialog.close(); });
    document.body.appendChild(dialog);
    if ('label' in spec || spec.tabs) {
      var shut = ui.iconButton('x', 'Close');
      shut.addEventListener('click', function () { dialog.close(); });
      dialog.card = ui.card(Object.assign({}, spec, { tools: (spec.tools || []).concat([shut]) }));
      dialog.classList.add('tkt-modal-card');
      dialog.append(dialog.card);
    }
    return dialog;
  };

  // a modal's header row: opts.lead nodes, then the title, filling the row, then an open link for opts.href and a close button
  ui.modalHeader = function (dialog, title, opts) {
    opts = opts || {};
    var head = document.createElement('header'), tools = document.createElement('span'), shut = ui.iconButton('x', 'Close');
    head.className = 'tkt-modal-head';
    tools.className = 'tkt-modal-tools';
    title.classList.add('tkt-modal-title');
    shut.addEventListener('click', function () { dialog.close(); });
    head.append.apply(head, (opts.lead || []).concat([title]));
    tools.append.apply(tools, opts.tools || []);
    if (opts.href) tools.append(ui.iconButton('external-link', opts.hrefLabel || 'Open', opts.href));
    tools.append(shut);
    head.append(tools);
    return head;
  };

  // the spa options: footer false drops the page footer; from the spec, else from the card's data-tkt-card spa
  function spaOpts(spec, card) {
    var own = spec && !spec.nodeType ? spec : {}, json = {};
    try { json = (JSON.parse((card && card.dataset.tktCard) || '{}').spa) || {}; } catch (e) {}
    return Object.assign({}, json, 'footer' in own ? { footer: own.footer } : {});
  }

  // a spa card's header moves into the page's submenu: its label, then tabs that click the card's own, then its meta and tools
  function spaSubmenu(content, card) {
    // a tab is named by its data-tab, or by its href when it links to another page
    var tabs = card ? [].slice.call(card.querySelectorAll('.tkt-card-label .tkt-tab')) : [];
    var head = card && card.querySelector('.tkt-card-label');
    var label = head ? [].filter.call(head.childNodes, function (n) { return n.nodeType === 3; }).map(function (n) { return n.data; }).join('').trim().replace(/:$/, '') : '';
    ui.submenu({ label: label, lhs: tabs.map(function (t) {
      return { className: 'tkt-spa-tab', href: t.getAttribute('href') || '#' + t.dataset.tab, tab: t.dataset.tab, html: t.innerHTML, onClick: function () { t.click(); } };
    }).concat(head ? [].slice.call(head.querySelectorAll(':scope > .tkt-card-meta, :scope > .tkt-card-tools')) : []) });
    if (!tabs.length) return;
    function mark() {
      var on = card.querySelector('.tkt-card-label .tkt-tab-active');
      ui.submenu.active(on && (on.dataset.tab || on.getAttribute('href')));
    }
    card.addEventListener('tkt-tab', mark);
    mark();
  }

  // the main display between navbar and footer, repainted with a card from a spec, an existing card moved in with its tabs, or bare
  ui.spa = function (spec) {
    var card = spec && spec.nodeType ? spec.closest('.tkt-card') : null;
    if (!card && (typeof spec !== 'object' || !spec)) spec = { className: spec };
    if (ui.hoistSubmenu) ui.hoistSubmenu();
    var content = document.querySelector('.middle .content') || document.body, root = document.documentElement;
    var view = document.createElement('section');
    if (!card && ('label' in spec || spec.tabs)) card = ui.card(spec);
    view.className = 'tkt-spa' + (card ? ' tkt-spa-card' : '') + (!spec.nodeType && spec.className ? ' ' + spec.className : '');
    if (card) { view.append(card); view.card = card; }
    var styles = [].slice.call(content.querySelectorAll('link[rel="stylesheet"], style'));
    content.replaceChildren.apply(content, styles.concat([view]));
    spaSubmenu(content, card);
    root.setAttribute('data-tkt-spa', '');
    // a console's card gives its frame the whole display: no page gutters, card border or padding
    root.toggleAttribute('data-tkt-spa-frame', !!(card && card.classList.contains('tkt-card-frame')));
    root.toggleAttribute('data-tkt-spa-nofooter', spaOpts(spec, card).footer === false);
    if (!ui.spa.fit) {
      ui.spa.fit = function () {
        var v = document.querySelector('.tkt-spa'), foot = document.querySelector('body > footer'), mid = document.querySelector('.middle');
        if (!v) return;
        var tail = (foot ? foot.getBoundingClientRect().height : 0) + (mid ? parseFloat(getComputedStyle(mid).paddingBottom) || 0 : 0);
        root.style.setProperty('--tkt-spa-h', Math.max(240, innerHeight - (v.getBoundingClientRect().top + scrollY) - tail) + 'px');
      };
      addEventListener('resize', ui.spa.fit);
      // the submenu filling or wrapping, or the footer's keys, can move the view after it was fit
      if (window.ResizeObserver) {
        var watch = new ResizeObserver(ui.spa.fit);
        ['header', '.middle > .container > .submenu', 'body > footer'].forEach(function (s) { var e = document.querySelector(s); if (e) watch.observe(e); });
      }
    }
    ui.spa.fit();
    requestAnimationFrame(ui.spa.fit);
    return view;
  };
  // a card whose spa options set auto becomes the page's spa as soon as the page is parsed
  function spaAuto() {
    var card = [].filter.call(document.querySelectorAll('.middle .content .tkt-card[data-tkt-card]'), function (c) { return spaOpts(null, c).auto; })[0];
    if (card) ui.spa(card);
  }

  // a text editor put in place of host until saved or cancelled; assign ui.editor.make to swap in another with the same contract
  ui.editor = function (host, text, opts) { return ui.editor.make(host, text, opts || {}); };
  // the save option takes the text and returns a promise, the editor staying open if it rejects; it returns its value and close
  ui.editor.make = function (host, text, opts) {
    var box = document.createElement('div'), area = document.createElement('textarea'), bar = document.createElement('div');
    var save = document.createElement('button'), cancel = document.createElement('button');
    box.className = 'tkt-editor';
    bar.className = 'tkt-editor-bar';
    area.className = 'tkt-editor-text';
    area.value = text;
    area.spellcheck = true;
    area.rows = Math.min(30, Math.max(8, text.split('\n').length + 2));
    save.type = cancel.type = 'button';
    save.textContent = 'Save';
    cancel.textContent = 'Cancel';
    save.title = 'Save (Ctrl+Enter)';
    cancel.title = 'Cancel (Escape)';
    bar.append(save, cancel);
    box.append(area, bar);
    host.hidden = true;
    host.after(box);
    function close() { box.remove(); host.hidden = false; }
    function doSave() {
      save.disabled = cancel.disabled = area.readOnly = true;
      Promise.resolve(opts.save ? opts.save(area.value) : null)
        .then(close, function () { save.disabled = cancel.disabled = area.readOnly = false; area.focus(); });
    }
    function doCancel() { close(); if (opts.cancel) opts.cancel(); }
    save.addEventListener('click', doSave);
    cancel.addEventListener('click', doCancel);
    area.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); doSave(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); doCancel(); }
    });
    area.focus();
    return { value: function () { return area.value; }, close: close };
  };

  // edits a ticket's description in place of body through the jsonrpc plugin; done hears once it is saved
  ui.editDescription = function (code, body, done) {
    var rpc = window.tkt && window.tkt.rpc, id = String(code).replace(/[^0-9a-f]/g, '');
    if (!rpc || !body || body.hidden) return;
    rpc.call('tkt.sql', { query: "select description from ticket where tkt_uuid like '" + id + "%'" }).then(function (rows) {
      if (!rows || rows.length !== 1) throw new Error('no single ticket ' + id);
      ui.editor(body, rows[0].description || '', {
        save: function (want) {
          if (!want.trim()) { ui.toast('A description cannot be empty', 'warning'); return Promise.reject(new Error('empty')); }
          return rpc.call('tkt.edit', { id: id, description: want }, { success: id.slice(0, 10) + ' description saved', error: 'Could not save the description' })
            .then(function () { if (done) done(want); });
        }
      });
    }).catch(function (e) { ui.toast('Could not load the description: ' + e.message, 'danger'); });
  };

  // a slim progress bar with its count inside; set takes a value and max, or a progress object's message and meta
  ui.progress = function (value, max, opts) {
    opts = opts || {};
    var el = document.createElement('div'), fill = document.createElement('div'), count = document.createElement('span');
    el.className = 'tkt-progress' + (opts.className ? ' ' + opts.className : '');
    el.setAttribute('role', 'progressbar');
    el.setAttribute('aria-valuemin', '0');
    if (opts.title) el.setAttribute('aria-label', opts.title);
    fill.className = 'tkt-progress-fill';
    count.className = 'tkt-progress-count';
    el.append(fill, count);
    function set(v, m) {
      var message = null;
      el.classList.remove('tkt-progress-busy');
      if (v && typeof v === 'object') {
        message = v.message || null;
        m = (v.meta || {}).total;
        v = (v.meta || {}).done;
      }
      if (m != null) max = m;
      value = Math.max(0, Number(v) || 0);
      var top = Math.max(0, Number(max) || 0), part = top ? Math.min(1, value / top) : 0;
      fill.style.width = (part * 100) + '%';
      count.textContent = message || (opts.label ? opts.label(value, top) : value + ' / ' + top);
      el.setAttribute('aria-valuemax', String(top));
      el.setAttribute('aria-valuenow', String(Math.min(value, top)));
      el.setAttribute('aria-valuetext', count.textContent);
      el.classList.toggle('tkt-progress-done', top > 0 && value >= top);
    }
    // open-ended work with no count: a moving bar and a message, until the next set gives it an end
    function busy(message) {
      el.classList.add('tkt-progress-busy');
      el.classList.remove('tkt-progress-done');
      count.textContent = message || 'working';
      el.removeAttribute('aria-valuenow');
      el.setAttribute('aria-valuetext', count.textContent);
    }
    if (opts.busy) busy(typeof opts.busy === 'string' ? opts.busy : null); else set(value, max);
    return { el: el, set: set, busy: busy };
  };

  // the page's events, shaped as libtkt.event's: emit hands one to every listener whose filter matches, here and now
  var events = window.tkt.events = window.tkt.events || {}, listeners = [], seen = [], ORIGIN = Math.random().toString(36).slice(2, 10), serial = 0;
  function matches(filter, e) {
    if (typeof filter === 'function') return filter(e);
    return Object.keys(filter || {}).every(function (k) {
      var want = filter[k], have = k in e ? e[k] : (e.context || {})[k];
      if (typeof want === 'function') return want(have, e);
      return Array.isArray(want) ? want.indexOf(have) >= 0 : have === want;
    });
  }
  // filter is an object matched against the event's own fields then its context, each value one wanted, a list of them, or a test; returns the unsubscribe
  events.on = function (filter, fn) {
    var entry = { filter: filter, fn: fn };
    listeners.push(entry);
    return function () { var i = listeners.indexOf(entry); if (i >= 0) listeners.splice(i, 1); };
  };
  // emit(kind, message, context, display) or emit(event); an event already seen, by its id, is dropped; returns the event
  events.emit = function (kind, message, context, display) {
    var e = typeof kind === 'object' ? kind : { kind: kind, message: message, context: context, display: display };
    e.kind = e.kind || 'note';
    e.sink = e.sink || 'page';
    e.context = e.context || {};
    e.origin = e.origin || ORIGIN;
    e.time = e.time || Date.now();
    e.id = e.id || e.origin + '-' + (++serial);
    if (seen.indexOf(e.id) >= 0) return e;
    seen.push(e.id);
    if (seen.length > 500) seen.shift();
    listeners.slice().forEach(function (l) {
      if (!matches(l.filter, e)) return;
      try { l.fn(e); } catch (err) { if (window.console) console.error('tkt.events listener failed', err); }
    });
    return e;
  };
  events.origin = ORIGIN;

  // events from irc's events channels arrive through one shared worker, or a worker of this page's own without one
  events.state = { up: false, channels: [] };
  (function () {
    var url = FILES + '/events-worker.js', port;
    try {
      if (typeof SharedWorker !== 'undefined') { port = new SharedWorker(url, { name: 'tkt-events' }).port; port.start(); }
      else if (typeof Worker !== 'undefined') port = new Worker(url);
    } catch (err) { return; }
    if (!port) return;
    port.onmessage = function (m) {
      var d = m.data || {};
      if (d.type === 'state') events.state = d.state;
      else if (d.type === 'event') { d.event.remote = true; events.emit(d.event); }
    };
    // the worker can't always fetch, so the page reads the session plugin's config for it; with no session plugin there are no events
    var home = FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    fetch(home + '/ext/tkt/plugin/session/config.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (c) { if (c && c.server) port.postMessage({ type: 'config', server: c.server }); }, function () {});
  })();

  // a short notice in a corner stack; config is a variant name or an object with variant, duration and position, and a zero duration stays until closed
  var stacks = {}, glyphs = { info: 'info-circle', success: 'circle-check', warning: 'alert-triangle', danger: 'alert-circle' };
  var positions = /^(top|bottom)-(left|center|right)$/, variants = { fail: 'danger', finish: 'success' };
  // the toast listener: every event of this page's but a quiet one or an unasked start, its kind choosing the variant unless display names one
  events.on(function (e) { return !e.remote && !e.context.quiet && (e.kind !== 'start' || e.display); }, function (e) {
    var d = e.display || {};
    e.toast = showToast(e.message, { variant: d.variant || variants[e.kind] || 'info', duration: d.duration, position: d.position });
  });
  // a ticket shown anywhere carries the marker, class tkt-ticket and data-tkt-id; a report row takes it from its ticket link
  function markRows() {
    Array.prototype.forEach.call(document.querySelectorAll('table.report tr:not(.tkt-ticket)'), function (tr) {
      var a = tr.querySelector('a[href*="/tktview/"]'), m = a && a.getAttribute('href').match(/\/tktview\/([0-9a-f]{4,40})/i);
      if (!m) return;
      tr.classList.add('tkt-ticket');
      tr.setAttribute('data-tkt-id', m[1].toLowerCase());
    });
  }
  // two ids name one ticket when either is a prefix of the other, so a short code matches a full uuid
  function sameTicket(a, b) {
    a = String(a).toLowerCase();
    b = String(b).toLowerCase();
    return !!a && !!b && (a.indexOf(b) === 0 || b.indexOf(a) === 0);
  }
  // the marked elements on the page, or only those for one ticket
  ui.tickets = function (id) {
    markRows();
    var all = Array.prototype.slice.call(document.querySelectorAll('.tkt-ticket[data-tkt-id]'));
    return id == null ? all : all.filter(function (el) { return sameTicket(el.getAttribute('data-tkt-id'), id); });
  };

  // the tickets each job has in hand: an event's focus list, else its tkt_id, held from start or note until finish or fail
  var holding = {};
  function idsOf(c) {
    var f = c.focus != null ? c.focus : c.tkt_id;
    return f == null ? [] : [].concat(f).map(String);
  }
  ui.focused = function (id) {
    return Object.keys(holding).some(function (k) { return holding[k].some(function (h) { return sameTicket(h, id); }); });
  };
  // the events that change what is focused, for a page that renders focus itself, as a react board does
  events.FOCUS = function (e) { return e.context.focus != null || e.context.tkt_id != null || !!holding[e.context.job || e.origin]; };
  events.on(events.FOCUS, function (e) {
    var key = e.context.job || e.origin, ids = idsOf(e.context);
    if (e.kind === 'finish' || e.kind === 'fail' || !ids.length) delete holding[key]; else holding[key] = ids;
    ui.tickets().forEach(function (el) {
      var id = el.getAttribute('data-tkt-id');
      el.classList.toggle('tkt-agent-focus', ui.focused(id));
      if (ids.some(function (i) { return sameTicket(i, id); })) el.dispatchEvent(new CustomEvent('tkt-event', { detail: e }));
    });
  });

  // the old call, now an event with its config as display; returns the toast shown, if one was
  ui.toast = function (msg, config, duration) {
    var display = typeof config === 'string' ? { variant: config } : Object.assign({}, config);
    if (duration != null) display.duration = duration;
    return events.emit('note', msg, {}, display).toast;
  };
  // a floating surface eases in once it is in the page, two frames on so its start state is drawn first
  function floatIn(el) { requestAnimationFrame(function () { requestAnimationFrame(function () { el.classList.add('tkt-float-show'); }); }); }
  function setTone(el, tone) {
    el.className = el.className.replace(/\btkt-tone-\w+/g, '').trim() + ' tkt-tone-' + tone;
  }
  function showToast(msg, config, duration) {
    var opts = typeof config === 'string' ? { variant: config } : (config || {});
    var ms = duration != null ? duration : (opts.duration != null ? opts.duration : 4000);
    var variant = glyphs[opts.variant] ? opts.variant : 'info';
    var position = positions.test(opts.position) ? opts.position : 'bottom-right';
    var stack = stacks[position];
    if (!stack || !stack.isConnected) {
      stack = stacks[position] = document.createElement('div');
      stack.className = 'tkt-toasts tkt-toasts-' + position;
      stack.setAttribute('aria-live', 'polite');
      document.body.appendChild(stack);
    }
    var el = document.createElement('div'), icon = ui.icon(glyphs[variant]);
    var text = document.createElement('span'), shut = document.createElement('button');
    el.className = 'tkt-float tkt-float-accent tkt-toast tkt-toast-' + variant + ' tkt-tone-' + variant;
    el.setAttribute('role', variant === 'danger' ? 'alert' : 'status');
    icon.classList.add('tkt-toast-icon');
    text.className = 'tkt-toast-text';
    if (msg instanceof Node) text.append(msg); else text.textContent = msg;
    shut.type = 'button';
    shut.className = 'tkt-toast-close';
    shut.setAttribute('aria-label', 'Dismiss');
    shut.append(ui.icon('x'));
    el.append(icon, text, shut);
    var timer = null, gone = false;
    function dismiss() {
      if (gone) return;
      gone = true;
      clearTimeout(timer);
      el.classList.remove('tkt-float-show');
      setTimeout(function () { el.remove(); }, 220);
    }
    function arm() { if (ms > 0 && !gone) timer = setTimeout(dismiss, ms); }
    shut.addEventListener('click', dismiss);
    el.addEventListener('mouseenter', function () { clearTimeout(timer); });
    el.addEventListener('mouseleave', arm);
    if (position.indexOf('top') === 0) stack.prepend(el); else stack.append(el);
    floatIn(el);
    arm();
    return { el: el, dismiss: dismiss };
  }

  // the period key shows and hides .shy elements, outside text fields; the choice lasts for the browser tab
  var SHY = 'tkt-shy-shown';
  try { if (sessionStorage.getItem(SHY)) document.documentElement.classList.add(SHY); } catch (e) {}
  ui.toggleShy = function () {
    var on = document.documentElement.classList.toggle(SHY);
    try { if (on) sessionStorage.setItem(SHY, '1'); else sessionStorage.removeItem(SHY); } catch (e) {}
    return on;
  };
  // the slash key opens a search box that submits to fossil's search page
  ui.search = function () {
    var dialog = ui.search.dialog;
    if (!dialog) {
      var title = document.createElement('h2'), form = document.createElement('form'), input = document.createElement('input');
      dialog = ui.search.dialog = ui.modal('tkt-search');
      title.textContent = 'Search';
      form.method = 'get';
      form.action = FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '') + '/search';
      input.type = 'search'; input.name = 's'; input.placeholder = 'Search…'; input.autocomplete = 'off';
      form.append(input);
      dialog.replaceChildren(ui.modalHeader(dialog, title), form);
    }
    if (dialog.open) return;
    dialog.showModal();
    var box = dialog.querySelector('input'); box.select(); box.focus();
  };
  // an iframe.tkt-frame in the first screen reaches the window's bottom, one further down nearly a window's height
  ui.fitFrames = function () {
    document.querySelectorAll('iframe.tkt-frame:not(.tkt-quake-frame)').forEach(function (f) {
      var below = parseInt(f.getAttribute('data-below') || '24', 10);
      var top = f.getBoundingClientRect().top + window.scrollY;
      var room = window.innerHeight - (top < window.innerHeight * 0.6 ? top : 80) - below;
      f.style.height = Math.max(240, room) + 'px';
    });
  };
  // the spinning logo over a frame until it is ready: its load, or with a ready mode of message the framed page's own word, or ten seconds
  ui.frameLoader = function (frame) {
    if (frame.hasAttribute('data-loader') || !frame.parentElement) return;
    frame.setAttribute('data-loader', '');
    var box = frame.parentElement, spin = document.createElement('div');
    spin.className = 'tkt-frame-loader';
    spin.append(ui.stack(36));
    box.classList.add('tkt-frame-box', 'tkt-frame-loading');
    box.append(spin);
    frame._tktReady = function () { box.classList.remove('tkt-frame-loading'); spin.remove(); };
    function said() { try { return frame.contentDocument.documentElement.hasAttribute('data-tkt-ready'); } catch (e) { return false; } }
    function check() { if (frame.dataset.ready !== 'message' || said()) frame._tktReady(); }
    frame.addEventListener('load', check);
    try { if (frame.contentDocument.readyState === 'complete' && frame.contentWindow.location.href !== 'about:blank') check(); } catch (e) {}
    setTimeout(frame._tktReady, 10000);
  };
  ui.frameReady = function (frame) { if (frame && frame._tktReady) frame._tktReady(); };
  ui.frameLoaders = function () { document.querySelectorAll('iframe.tkt-frame:not([data-loader])').forEach(ui.frameLoader); };
  // a framed page of this origin says it is ready by posting a frame-ready message to its parent
  window.addEventListener('message', function (e) {
    if (e.origin !== location.origin || !e.data || e.data.tkt !== 'frame-ready') return;
    document.querySelectorAll('iframe[data-loader]').forEach(function (f) { if (f.contentWindow === e.source) ui.frameReady(f); });
  });
  // a card around an iframe of src, in opts.into or after the page's last card; a card of the same key is replaced, not doubled; a ready option of message waits for the framed page's word, and a sandbox option is the frame's sandbox attribute
  ui.frameCard = function (label, src, opts) {
    opts = opts || {};
    var key = opts.key || label, old = document.querySelector('.tkt-card-frame[data-frame-key="' + CSS.escape(key) + '"]');
    var card = document.createElement('div'), head = document.createElement('div'), body = document.createElement('div');
    var frame = document.createElement('iframe');
    card.className = 'tkt-card tkt-card-frame';
    card.setAttribute('data-frame-key', key);
    head.className = 'tkt-card-label';
    if (opts.back) {
      var back = document.createElement('a'), tip = opts.backTitle || 'Back';
      back.className = 'tkt-card-back';
      back.href = opts.back;
      back.title = tip;
      back.setAttribute('aria-label', tip);
      back.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + '<path d="M5 12l14 0"/><path d="M5 12l6 6"/><path d="M5 12l6 -6"/></svg>';
      head.appendChild(back);
    }
    head.appendChild(document.createTextNode(label));
    body.className = 'tkt-card-body';
    frame.className = 'tkt-frame';
    frame.src = src;
    frame.title = label;
    frame.setAttribute('allow', 'clipboard-write');
    if (opts.sandbox != null) frame.setAttribute('sandbox', opts.sandbox);
    if (opts.ready) frame.dataset.ready = opts.ready;
    body.appendChild(frame);
    ui.frameLoader(frame);
    card.appendChild(head);
    card.appendChild(body);
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    if (old && (!into || into.contains(old))) old.replaceWith(card);
    else if (into) into.append(card);
    else {
      var cards = document.querySelectorAll('.tkt-card'), last = cards[cards.length - 1];
      if (last) last.after(card); else (document.querySelector('.content') || document.body).appendChild(card);
    }
    ui.fitFrames();
    // fitFrames sizes a frame to fill the window below 80px, so that is where the frame's top goes
    if (!into) window.scrollTo({ top: frame.getBoundingClientRect().top + window.scrollY - 80, behavior: 'smooth' });
    // the framed input (opts.focus, else the first text field) keeps the focus for a few seconds, as gamja takes it on join
    var want = opts.focus || 'textarea, input[type=text], input:not([type])', tries = 0;
    if (!into) frame.addEventListener('load', function look() {
      var doc, el, at;
      try { doc = frame.contentDocument; } catch (e) { return; }
      el = doc && doc.querySelector(want);
      at = doc && doc.activeElement;
      if (el && at !== el && !(at && /^(INPUT|TEXTAREA)$/.test(at.tagName))) { frame.focus(); el.focus(); }
      if (++tries < 30) setTimeout(look, 150);
    });
    return card;
  };
  // frame.js, once a page has a gamja frame: tkt's skin on it, its theme, grips and arrow keys
  function ircFrameJs() {
    if (window.tktIrcFrame || document.getElementById('tkt-irc-frame-js')) return;
    var s = document.createElement('script');
    s.id = 'tkt-irc-frame-js';
    s.src = FILES + '/frame.js';
    s.setAttribute('data-css', FILES + '/gamja.css');
    document.head.append(s);
  }

  // gamja in a frame card on the irc plugin's server: a channel target joins it, a nick opens a direct chat with it
  ui.chat = function (target, opts) {
    opts = opts || {};
    var params = { nick: opts.nick };
    ircFrameJs();
    if (/^[#&]/.test(target)) params.channels = target; else params.open = 'irc:///' + encodeURIComponent(target) + ',isuser';
    return fetch(opts.irc + '/config.json', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (c) {
      if (c) params.config = JSON.stringify(c);
      return ui.frameCard(target, FILES + '/vendor/gamja/index.html?' + new URLSearchParams(params), { key: 'tkt-ui-chat', ready: 'message' });
    });
  };
  // the in-page console server, console.js, loaded once; it must be on the page before a gamja frame pointed at it connects
  var consoleJs = null;
  function consoleReady() {
    if (window.tktConsole) return Promise.resolve(window.tktConsole);
    if (!consoleJs) {
      consoleJs = new Promise(function (ok, fail) {
        var s = document.createElement('script');
        s.src = FILES + '/console.js';
        s.onload = function () { ok(window.tktConsole); };
        s.onerror = function () { consoleJs = null; fail(new Error('could not load the console')); };
        document.head.append(s);
      });
    }
    return consoleJs;
  }

  // a console's own channel list, opts.side, given a section that stands in for gamja's in the frame, each time gamja loads
  function mountSide(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    if (!frame._tktSide || !doc || !doc.body || doc.URL === 'about:blank' || doc.getElementById('tkt-side')) return;
    var sec = doc.createElement('section');
    sec.id = 'tkt-side';
    sec.tabIndex = 0;
    doc.documentElement.setAttribute('data-tkt-side', '');
    doc.body.append(sec);
    frame._tktSide(sec, doc);
  }

  // a console's composer above or below its buffer, as opts.composer said, and its timestamps hidden when opts.timestamps is false
  function placeComposer(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    if (!doc || !doc.documentElement) return;
    doc.documentElement.setAttribute('data-tkt-composer', frame._tktComposer || 'bottom');
    doc.documentElement.setAttribute('data-tkt-timestamps', frame._tktTimestamps || 'on');
  }

  // gamja on the in-page console joined to opts.channel, or at opts.src, a gamja address on a real server: in a new frame card (into opts.into), else bare in opts.into when it is a card or opts.bare
  var irc = window.tkt.irc = window.tkt.irc || {};
  irc.console = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console', key = opts.key || 'tkt-console-' + channel.replace(/^#/, '');
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    var named = (into && into.dataset && into.dataset.nick) || (document.querySelector('[data-nick]') || { dataset: {} }).dataset.nick;
    var nick = String(opts.nick || named || 'guest').replace(/[^A-Za-z0-9_-]/g, '') || 'guest';
    // a console needs none of irc's config, so a stand-in on this host saves gamja its config.json fetch; server= still wins
    var stand = { server: { url: 'ws://' + location.hostname + '/', autoconnect: true, auth: 'disabled' } };
    var src = opts.src || FILES + '/vendor/gamja/index.html?' + new URLSearchParams({ server: 'tkt:console', nick: nick, channels: channel, config: JSON.stringify(stand) });
    return consoleReady().then(function (con) {
      if (opts.handle) con.channel(channel, opts.handle, { topic: opts.topic, complete: opts.complete, nick: opts.as, keep: opts.keep });
      ircFrameJs();
      var bare = opts.bare, card = into && into.classList && into.classList.contains('tkt-card') && into;
      if (card) { into = card.querySelector('.tkt-card-body') || card; bare = true; }
      var frame = into && (into.tagName === 'IFRAME' ? into : into.querySelector('iframe[data-console-key="' + CSS.escape(key) + '"]'));
      if (!frame && bare) {
        frame = document.createElement('iframe');
        frame.className = 'tkt-frame ' + (opts.className || '');
        frame.title = opts.title || channel;
        frame.dataset.ready = 'message';
        into.append(frame);
      } else if (!frame) {
        frame = ui.frameCard(opts.title || channel, src, { key: key, ready: 'message', into: into }).querySelector('iframe');
      }
      frame.dataset.consoleKey = key;
      if (opts.side) frame._tktSide = opts.side;
      frame._tktComposer = opts.composer === 'top' || opts.composer === 'none' ? opts.composer : 'bottom';
      frame._tktTimestamps = opts.timestamps === false ? 'off' : 'on';
      if (!frame.tktConsole) frame.addEventListener('load', function () { con.style(frame); mountSide(frame); placeComposer(frame); });
      frame.tktConsole = true;
      mountSide(frame);
      placeComposer(frame);
      if (frame.getAttribute('src') !== src) frame.src = src;
      ui.frameLoader(frame);
      return { frame: frame, channel: channel, run: function (text) { con.run(channel, text); } };
    });
  };

  ui.console = irc.console;

  // markdown as fossil draws it, made safe, from the ui plugin
  ui.markdown = function (text) {
    return fetch(FILES + '/md', { method: 'POST', body: text, credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('markdown: ' + r.status);
      return r.text();
    });
  };

  // a branch's name in a nav: its key, else its label in lowercase with dashes for spaces
  function branchKey(b) { return b.key || String(b.label).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }

  // a tree of opts.branches, each a label and a load giving leaves of label, title, value, run, fill, pick, className and actions (icon, title, click); opts.nav names the branch to open first, opts.act gets a leaf acted on, opts.say an error
  ui.tree = function (opts) {
    opts = opts || {};
    var side = null, at = null, nav = opts.nav, seen = null;
    // branches may be a promise, so the frame is up while a slow listing finishes
    var branches = [], pending = true;
    var ready = Promise.resolve(opts.branches || []).then(function (list) {
      pending = false;
      branches = list.map(function (b) { return Object.assign({ open: false, kids: null }, b); });
      if (side) start();
    }, function (e) { pending = false; say(String(e.message || e)); render(); });
    // the first selection: the nav's branch, opened, else the first branch
    function start() {
      if (at || pending) return render();
      if (nav && go(nav)) return;
      if (branches[0]) select(branches[0]); else render();
    }
    // a branch by its nav name, selected and opened with every other branch closed; before the tree is up, it is kept for start
    function go(name) {
      if (!side || !branches.length) { nav = name; return true; }
      var hit = branches.filter(function (b) { return branchKey(b) === String(name).toLowerCase(); })[0];
      nav = null;
      if (!hit) return false;
      branches.forEach(function (b) { if (b !== hit) b.open = false; });
      at = hit;
      if (hit.open) render(); else right();
      return true;
    }
    function say(value) { if (opts.say) opts.say(value); }
    // an open branch shows at most limit leaves, opts.limit else 10; the rest are only counted
    var limit = opts.limit || 10;
    // the rows drawn, an open branch's kids under it at any depth; with marks, each cut branch adds a count after its rows
    function rows(marks) {
      var out = [];
      function add(n) {
        out.push(n);
        if (!n.open || !n.kids) return;
        // past the limit, an open branch or the cursor's row still shows, so a revealed path is never hidden
        var kids = shown(n), drawn = kids.filter(function (k, i) { return i < limit || k.open || k === at; });
        drawn.forEach(add);
        if (marks && kids.length > drawn.length) out.push({ more: kids.length - drawn.length, parent: n });
      }
      branches.forEach(add);
      return out;
    }
    function visible() { return rows(false); }
    // a branch's kids whose label holds its filter, in any case; all of them with no filter
    function shown(n) {
      var f = (n.filter || '').toLowerCase();
      return f ? n.kids.filter(function (k) { return String(k.label).toLowerCase().indexOf(f) >= 0; }) : n.kids;
    }
    function depth(n) { var d = 0; while (n.parent) { d++; n = n.parent; } return d; }
    // a branch still loading glows faintly, as a spinner would turn; it runs from script so it works inside a frame with none of the skin's css
    function glow(a) {
      if (!a.animate) return;
      var still = a.ownerDocument.defaultView.matchMedia('(prefers-reduced-motion: reduce)').matches;
      // every glow keeps the document's one phase, so a redraw doesn't restart it
      a.animate(still ? [{ opacity: 1 }, { opacity: 0.7 }, { opacity: 1 }]
        : [{ offset: 0, backgroundColor: 'rgba(64, 140, 255, 0)', boxShadow: '0 0 0 rgba(64, 140, 255, 0)', easing: 'ease-in' },
          { offset: 0.6, backgroundColor: 'rgba(64, 140, 255, 0.16)', boxShadow: '0 0 8px rgba(64, 140, 255, 0.45)' },
          { offset: 0.7, backgroundColor: 'rgba(64, 140, 255, 0.16)', boxShadow: '0 0 8px rgba(64, 140, 255, 0.45)', easing: 'ease-in-out' },
          { offset: 1, backgroundColor: 'rgba(64, 140, 255, 0)', boxShadow: '0 0 0 rgba(64, 140, 255, 0)' }],
        { duration: 3600, iterations: Infinity }).startTime = 0;
    }
    function more(doc, n, d) {
      var li = doc.createElement('li');
      li.className = 'tkt-tree-more';
      li.textContent = '… and ' + n + ' more';
      li.style.cssText = 'font-size: .8em; opacity: .6; padding: .1em 0 .1em ' + (d + 0.2) + 'em; list-style: none; cursor: default;';
      return li;
    }
    // a branch is drawn as gamja's server row and a leaf as its channel chip
    function render() {
      if (!side) return;
      var doc = side.ownerDocument, ul = doc.createElement('ul');
      rows(true).forEach(function (n) {
        if (n.more) return ul.append(more(doc, n.more, depth(n.parent) + 1));
        var li = doc.createElement('li'), a = doc.createElement('a'), branch = !!n.load;
        // below the first level each row steps in by its depth
        if (depth(n) > 1) li.style.paddingLeft = (depth(n) - 1) + 'em';
        li.className = (branch ? 'type-server' : 'type-channel') + (n === at ? ' active' : '');
        if (branch) a.textContent = (n.open ? '▾ ' : '▸ ') + n.label + (n.filter ? ' “' + n.filter + '”' : '')
          + (n.kids ? ' (' + (n.filter ? shown(n).length + '/' : '') + n.kids.length + ')' : '');
        else { a.textContent = n.label; a.className = 'tkt-wgt tkt-irc-chan-chip' + (n.className ? ' ' + n.className : ''); a.title = n.title || n.label; }
        // a leaf's actions are icon buttons at the chip's right end, each its own click
        (branch ? [] : n.actions || []).forEach(function (act) {
          var b = ui.iconButton(act.icon, act.title);
          b.classList.add('tkt-notebook-act');
          b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); act.click(n); });
          a.append(b);
        });
        // one click acts: a leaf as Enter does, a branch opens or closes
        a.addEventListener('click', function (e) { e.preventDefault(); at = n; if (branch && n.open) left(); else right(); render(); side.focus(); });
        li.append(a);
        ul.append(li);
        if (n.loading) glow(a);
        if (n === at) setTimeout(function () { li.scrollIntoView({ block: 'nearest' }); }, 0);
      });
      // the top level still on its way shows one glowing row in its place
      if (pending) {
        var wait = doc.createElement('li'), label = doc.createElement('a');
        wait.className = 'type-server tkt-tree-pending';
        label.textContent = 'loading…';
        wait.append(label);
        ul.append(wait);
        glow(label);
      }
      side.replaceChildren(ul);
      // opts.focus hears each node the cursor lands on
      if (opts.focus && at && at !== seen) { seen = at; opts.focus(at); }
    }
    function select(n) {
      at = n;
      render();
    }
    // a branch opened, as a promise of its kids, loading them the first time; loading holds that promise meanwhile
    function open(n) {
      n.open = true;
      if (n.kids) { render(); return Promise.resolve(n.kids); }
      if (!n.loading) {
        n.loading = Promise.resolve().then(n.load).then(function (kids) {
          kids.forEach(function (k) { k.parent = n; });
          n.kids = kids;
          n.loading = false;
          render();
          return kids;
        }, function (e) { n.open = false; n.loading = false; say(String(e.message || e)); render(); throw e; });
      }
      render();
      return n.loading;
    }
    // the deepest branch whose path starts target, each on the way opened; then its kids narrowed by the rest of target, the cursor on the first, or on the leaf target names
    function reveal(target) {
      target = String(target);
      function walk(list) {
        var hit = list.filter(function (n) { return n.load && n.path && target.indexOf(n.path) === 0; })
          .sort(function (a, b) { return b.path.length - a.path.length; })[0];
        if (!hit) return Promise.resolve(null);
        return open(hit).then(function (kids) { return walk(kids).then(function (deeper) { return deeper || hit; }); });
      }
      return ready.then(function () { return walk(branches); }).then(function (b) {
        if (!b) return false;
        var top = b;
        while (top.parent) top = top.parent;
        branches.forEach(function (x) { if (x !== top) x.open = false; });
        b.filter = target.slice(b.path.length);
        var kids = shown(b);
        select(kids.filter(function (k) { return k.path === target; })[0] || kids[0] || b);
        return true;
      }, function () { return false; });
    }
    function right() {
      if (!at) return;
      var n = at;
      if (n.load && !n.open) { open(n).catch(function () {}); return; }
      if (n.load && n.kids && shown(n).length) return select(shown(n)[0]);
      if (n.load) return;
      if (opts.act) opts.act(n);
    }
    function left() {
      if (!at) return;
      if (at.load && at.open) { at.open = false; return render(); }
      if (at.parent) select(at.parent);
    }
    function step(by) {
      var list = visible(), frame = side && side.ownerDocument.defaultView.frameElement;
      if (by < 0 && list.indexOf(at) <= 0 && frame && ui.keys && ui.keys.bar) return ui.keys.bar(frame);
      var next = list[Math.max(0, Math.min(list.length - 1, list.indexOf(at) + by))];
      if (next) select(next);
    }
    var keys = { ArrowUp: function () { step(-1); }, ArrowDown: function () { step(1); }, ArrowRight: right, ArrowLeft: left, Enter: right };
    function mount(sec) {
      side = sec;
      sec.addEventListener('keydown', function (e) {
        if (!keys[e.key] || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        e.preventDefault();
        keys[e.key]();
      });
      start();
      sec.focus();
    }
    return { mount: mount, go: go, reveal: reveal, render: render, get side() { return side; } };
  };

  // in a tabbed card, the active tab names the branch, and a tab picked later opens its branch
  function tabsOpen(card, go) {
    if (!card) return;
    var active = card.querySelector('.tkt-tab-active[data-tab]');
    if (active) go(active.dataset.tab);
    card.addEventListener('tkt-tab', function (e) { go(e.detail.tab); });
  }

  // a leaf's fill goes into gamja's message box, ready for the rest of the line
  function compose(doc, text, stay) {
    var box = doc && doc.querySelector('#composer input, #composer textarea');
    if (!box) return;
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(box), 'value').set.call(box, text);
    box.dispatchEvent(new Event('input', { bubbles: true }));
    if (stay) return;
    box.focus();
    box.setSelectionRange(text.length, text.length);
  }

  // a console whose channel list is a ui.tree: a leaf's run goes to the channel, its fill to the message box, else its value is said; opts.nav, else the page's ?nav= outside a modal, names the branch to open first
  ui.notebook = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console';
    function say(value) {
      if (window.tktConsole) window.tktConsole.say(channel, typeof value === 'string' ? value : '```json\n' + JSON.stringify(value, null, 2) + '\n```');
    }
    var tree = ui.tree({
      branches: opts.branches, say: say,
      // a node's path, as the cursor reaches it, goes into the message box
      focus: function (n) { if (n.path) compose(tree.side.ownerDocument, n.path, true); },
      nav: 'nav' in opts ? opts.nav : (opts.make ? null : new URLSearchParams(location.search).get('nav')),
      act: function (n) {
        if (n.run && window.tktConsole) window.tktConsole.run(channel, n.run);
        else if (!n.fill) say(n.value !== undefined ? n.value : n.label);
        if (n.fill) compose(tree.side.ownerDocument, n.fill);
      },
    });
    function mount(sec) {
      sec.ownerDocument.documentElement.setAttribute('data-tkt-notebook', '');
      tree.mount(sec);
    }
    return irc.console(Object.assign({}, opts, { side: mount })).then(function (con) {
      tabsOpen(con.frame.closest('.tkt-card'), tree.go);
      con.nav = tree.go;
      return con;
    });
  };
  ui.notebook.modal = function (opts) { return irc.console.modal(Object.assign({}, opts, { notebook: true })); };

  // a ui.tree with no buffer or composer, in opts.into or a new card: a leaf picked fires tkt-pick with its pick field, else the leaf, and calls opts.pick with it
  ui.selector = function (opts) {
    opts = opts || {};
    var into = opts.into || ui.card(cardSpec(opts, 'tkt-ui-selector-card'));
    var body = into.querySelector(':scope > .tkt-card-body') || into.body || into;
    var sec = document.createElement('section');
    sec.className = 'tkt-selector';
    sec.tabIndex = 0;
    var tree = ui.tree({
      branches: opts.branches, nav: opts.nav, focus: opts.focus,
      say: function (v) { ui.toast(String(v), 'danger'); },
      act: function (n) {
        var v = n.pick !== undefined ? n.pick : n;
        sec.dispatchEvent(new CustomEvent('tkt-pick', { bubbles: true, detail: v }));
        if (opts.pick) opts.pick(v, n);
      },
    });
    body.append(sec);
    tree.mount(sec);
    tabsOpen(sec.closest('.tkt-card'), tree.go);
    return { el: sec, card: into, nav: tree.go, reveal: tree.reveal, focus: function () { sec.focus(); } };
  };

  // a selector in a modal, reused by key as a console's is
  ui.selector.modal = function (opts) {
    opts = opts || {};
    var key = opts.key || 'tkt-ui-selector';
    var dialog = document.querySelector('dialog.tkt-ui-selector-modal[data-selector-key="' + CSS.escape(key) + '"]');
    if (!dialog) {
      dialog = ui.modal(cardSpec(opts, 'tkt-ui-selector-modal'));
      dialog.dataset.selectorKey = key;
      dialog.tktSelector = ui.selector(Object.assign({}, opts, { into: dialog.card }));
    }
    if (!dialog.open) dialog.showModal();
    dialog.tktSelector.focus();
    return Object.assign({ dialog: dialog }, dialog.tktSelector);
  };
  ui.selector.spa = function (opts) {
    opts = opts || {};
    var view = ui.spa(cardSpec(opts, 'tkt-ui-selector-spa'));
    return Object.assign({ view: view }, ui.selector(Object.assign({}, opts, { into: view.card })));
  };

  // a selector modal as a promise: the leaf picked, as tkt-pick carries it, else null when it closes with none
  var picking = {};
  ui.selector.pick = function (opts) {
    opts = opts || {};
    var key = opts.key || 'tkt-ui-pick';
    return new Promise(function (ok) {
      if (picking[key]) picking[key](null);
      var settle = picking[key] = function (v) { if (picking[key] === settle) delete picking[key]; ok(v); };
      settle.focus = opts.focus;
      // a reused dialog keeps its first pick and focus handlers, so they look up whichever call is waiting now
      var s = ui.selector.modal(Object.assign({}, opts, { key: key, focus: function (n) {
        if (picking[key] && picking[key].focus) picking[key].focus(n);
      }, pick: function (v) {
        if (picking[key]) picking[key](v);
        document.querySelector('dialog[data-selector-key="' + CSS.escape(key) + '"]').close();
      } }));
      if (!s.dialog._tktPickClose) s.dialog.addEventListener('close', function () { if (picking[key]) picking[key](null); });
      s.dialog._tktPickClose = true;
    });
  };
  ui.notebook.pick = ui.selector.pick;

  // irc.console in a modal, or ui.notebook with opts.notebook; opts.dialogClass and opts.frameClass are added to the dialog's and the frame's classes. a second call with the same key opens the same dialog again rather than adding one
  irc.console.modal = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console', key = opts.key || 'tkt-console-' + channel.replace(/^#/, '');
    var dialog = document.querySelector('dialog.tkt-ui-console-modal[data-console-key="' + CSS.escape(key) + '"]');
    if (!dialog) {
      dialog = ui.modal(cardSpec(opts, 'tkt-ui-console-modal ' + (opts.dialogClass || '')));
      dialog.dataset.consoleKey = key;
      dialog.tktConsole = (opts.make || (opts.notebook ? ui.notebook : irc.console))(Object.assign({}, opts, { key: key, into: dialog.card, bare: true, className: 'tkt-ui-console-frame ' + (opts.frameClass || '') }));
    }
    if (!dialog.open) dialog.showModal();
    return dialog.tktConsole.then(function (c) { return Object.assign({ dialog: dialog }, c); });
  };

  // irc.console as the page's whole main display: the same card spec as the modal, in a ui.spa view
  irc.console.spa = function (opts) {
    opts = opts || {};
    var view = ui.spa(cardSpec(opts, 'tkt-ui-console-spa'));
    return (opts.make || irc.console)(Object.assign({}, opts, { into: view.card, bare: true, className: 'tkt-ui-console-frame' }))
      .then(function (c) { return Object.assign({ view: view }, c); });
  };
  // a console's card spec: its title as the label, with the card options a caller gave
  function cardSpec(opts, className) {
    return { className: className, kind: 'tkt-card-frame ' + (opts.kind || ''), label: opts.label || esc(opts.title || opts.channel || '#console'),
             tabs: opts.tabs, active: opts.active, meta: opts.meta, tools: opts.tools, attrs: opts.attrs };
  }
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
  // a notebook modal in small type, its tree closed to a thin edge that drags it open; Esc, or a backslash in an empty composer, closes it. opts.opacity, 0.92 unless given, is how solid its backgrounds are
  irc.console.min = function (opts) {
    opts = opts || {};
    return irc.console.modal(Object.assign({ notebook: true }, opts)).then(function (con) { return minFrame(con, opts); });
  };
  // a console's frame in small type with its side closed to a thin edge; in a modal, Esc or a backslash in an empty composer closes the dialog
  function minFrame(con, opts) {
    var frame = con.frame;
    function setup() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement || doc.tktMin) return;
      doc.tktMin = true;
      doc.documentElement.setAttribute('data-tkt-min', '');
      doc.documentElement.style.setProperty('--tkt-min-opacity', opts.opacity === undefined ? 0.92 : opts.opacity);
      doc.documentElement.style.removeProperty('--tkt-lhs');
      if (!con.dialog) return;
      doc.addEventListener('keydown', function (e) {
        var blank = e.key === '\\' && e.target.matches && e.target.matches('#composer :is(input, textarea)') && !e.target.value;
        if (blank) e.preventDefault();
        if ((e.key === 'Escape' || blank) && con.dialog.open) con.dialog.close();
      });
    }
    if (!frame.tktMinFrame) { frame.tktMinFrame = true; frame.addEventListener('load', setup); }
    setup();
    if (con.dialog) focusComposer(frame);
    return con;
  }
  function focusComposer(frame) {
    var input;
    try { input = frame.contentDocument.querySelector('#composer input, #composer textarea'); } catch (e) { return; }
    if (input) input.focus(); else frame.addEventListener('load', function () { focusComposer(frame); }, { once: true });
  }

  // a console.modal on the irc server joined to #all, in console.min's small type, its composer on top and no timestamps; a second call opens the same dialog again
  irc.console.quake = function (opts) {
    var given = Object.assign({}, QUAKE, irc.console.quake.opts, opts);
    if (!given.src && !given.handle) given.src = ircAddress(given.channel);
    return irc.console.modal(Object.assign({ dialogClass: 'tkt-quake-modal', frameClass: 'tkt-quake-frame' }, given)).then(function (con) {
      return quakeFrame(minFrame(con, given), given);
    });
  };
  // irc.console.quake in a card rather than a modal: opts.into, else a new card after the page's content; a second call with the same key reuses its frame
  irc.console.quake.card = function (opts) {
    var given = Object.assign({}, QUAKE, irc.console.quake.opts, opts);
    if (!opts || !opts.key) given.key = 'tkt-quake-card-' + given.channel.replace(/^#/, '');
    if (!given.src && !given.handle) given.src = ircAddress(given.channel);
    var card = typeof given.into === 'string' ? document.querySelector(given.into) : given.into;
    if (!card) {
      card = ui.card(cardSpec(given));
      (document.querySelector('.container > .content') || document.body).append(card);
    }
    card.classList.add('tkt-card-frame');
    var make = Object.assign({}, given, { into: card, bare: true, className: 'tkt-ui-console-frame tkt-quake-frame ' + (given.frameClass || '') });
    return irc.console(make).then(function (con) {
      return quakeFrame(minFrame(Object.assign({ card: card }, con), given), given);
    });
  };
  // the quake frame's ways, in a modal or a card: its height following its lines, and the bottom kept in view while the reader is there
  function quakeFrame(con, given) {
    var frame = con.frame;
    // in a modal, the page title pulses while the console is open with focus inside it
    function think() {
      if (con.dialog) setTimeout(function () { ui.thinking(con.dialog.open && document.activeElement === frame); });
    }
    function mark() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.body || doc.tktQuake) return;
      doc.tktQuake = true;
      doc.documentElement.setAttribute('data-tkt-quake', '');
      doc.documentElement.toggleAttribute('data-tkt-topic', !!given.topic);
      doc.addEventListener('load', function () { grow(frame); }, true);
      doc.addEventListener('focusin', think);
      doc.addEventListener('focusout', think);
      think();
      doc.addEventListener('scroll', function (e) {
        var b = e.target;
        if (b.id === 'buffer') doc.tktAtFoot = b.scrollHeight - b.scrollTop - b.clientHeight < 4;
      }, true);
      var sized = new doc.defaultView.ResizeObserver(function () { grow(frame); }), seen = [];
      function watch() {
        [doc.querySelector('#buffer .logline-list'), doc.getElementById('composer')].forEach(function (el) {
          if (el && seen.indexOf(el) < 0) { seen.push(el); sized.observe(el); }
        });
        grow(frame);
      }
      new doc.defaultView.MutationObserver(watch).observe(doc.body, { childList: true, subtree: true });
      watch();
    }
    if (!frame.tktQuake) {
      frame.tktQuake = true;
      frame.addEventListener('load', mark);
      if (con.dialog) con.dialog.addEventListener('close', think);
    }
    mark();
    grow(frame);
    return con;
  }
  // the quake frame's height follows its lines, from its css floor up to its css ceiling, past which the buffer scrolls
  function grow(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    var list = doc && doc.querySelector('#buffer .logline-list'), composer = doc && doc.getElementById('composer');
    if (!list || !composer || !frame.offsetParent) return;
    var input = composer.querySelector('textarea');
    if (input) { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, Math.round(window.innerHeight / 3)) + 'px'; }
    var shown = [].some.call(list.children, function (c) { return c.offsetHeight > 0; });
    var header = doc.getElementById('buffer-header'), dialog = doc.querySelector('.dialog .dialog-body');
    var want = (shown ? list.scrollHeight : 0) + composer.offsetHeight + (header ? header.offsetHeight : 0) + 2;
    // a gamja dialog, as /help opens, gets room for all of itself
    if (dialog) want = Math.max(want, dialog.scrollHeight + 48);
    frame.style.setProperty('--tkt-quake-h', want + 'px');
    var buffer = doc.getElementById('buffer');
    if (buffer && doc.tktAtFoot !== false) buffer.scrollTop = buffer.scrollHeight;
  }
  var QUAKE = { channel: '#all', key: 'tkt-quake', title: 'Console', composer: 'top', timestamps: false, topic: true };
  // gamja on the irc server joined to channel as a fresh nick, from what the ui plugin's init put in the skin header; null without it
  function ircAddress(channel) {
    var wrap = document.querySelector('[data-tkt-irc]'), info;
    try { info = JSON.parse(wrap.getAttribute('data-tkt-irc')); } catch (e) { return null; }
    var nick = info.nick + '-' + Math.random().toString(16).slice(2, 6);
    var server = { auth: 'disabled', nick: 'tkt-*', autoconnect: true, url: 'ws://' + location.hostname + ':' + info.port + '/irc', autojoin: [] };
    return FILES + '/vendor/gamja/index.html?' + new URLSearchParams({ nick: nick, channels: channel, config: JSON.stringify({ server: server }) });
  }
  // shows the quake console, or hides it with false; no argument flips it. returns whether it is now shown
  irc.console.quake.toggle = function (on) {
    var dialog = quakeDialog(), show = on === undefined ? !(dialog && dialog.open) : !!on;
    if (!show) { irc.console.quake.close(); return false; }
    irc.console.quake();
    return true;
  };
  irc.console.quake.close = function () {
    var dialog = quakeDialog();
    if (dialog && dialog.open) { dialog.close(); ui.thinking(false); }
  };
  function quakeDialog() {
    var key = Object.assign({}, QUAKE, irc.console.quake.opts).key;
    return document.querySelector('dialog.tkt-ui-console-modal[data-console-key="' + CSS.escape(key) + '"]');
  }
  ui.notebook.spa = function (opts) { return irc.console.spa(Object.assign({}, opts, { make: ui.notebook })); };

  // a chat icon button for target, its label the tooltip; irc and nick are the irc plugin's address and the user's nick
  ui.chatButton = function (target, label, irc, nick) {
    var b = ui.iconButton('message-circle', label);
    b.classList.add('tkt-ui-chat');
    b.dataset.chat = target;
    b.dataset.irc = irc;
    b.dataset.nick = nick;
    return b;
  };
  // a server drawn button.tkt-ui-chat gets its icon here, and every one opens its chat on a click
  function chatsReady() {
    document.querySelectorAll('button.tkt-ui-chat:empty').forEach(function (b) {
      b.classList.add('tkt-ui-iconbtn');
      b.setAttribute('aria-label', b.title);
      b.append(ui.icon('message-circle'));
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.tkt-ui-chat[data-chat]');
    if (b) ui.chat(b.dataset.chat, { irc: b.dataset.irc, nick: b.dataset.nick });
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chatsReady); else chatsReady();

  // a service's state as a colored dot, its tooltip saying what the state means
  var STATES = { up: 'State: up, the service is running', down: 'State: down, the service is enabled but not running',
    off: 'State: off, the service is disabled and not running' };
  ui.serviceDot = function (state) {
    var s = document.createElement('span'), tip = STATES[state] || 'State: ' + state;
    s.className = 'tkt-service-dot tkt-service-' + state;
    s.setAttribute('role', 'img');
    s.setAttribute('aria-label', tip);
    s.title = tip;
    return s;
  };
  // whether a service is enabled, as a fixed check or cross
  ui.serviceMark = function (on) {
    var s = document.createElement('span'), tip = on ? 'Enabled in the config' : 'Disabled in the config';
    s.className = 'tkt-service-mark tkt-service-mark-' + (on ? 'on' : 'off');
    s.setAttribute('role', 'img');
    s.setAttribute('aria-label', tip);
    s.title = tip;
    return s;
  };
  // a slot a page can keep current, holding the value it shows
  function slot(cls, key, child) {
    var s = document.createElement('span');
    s.className = cls;
    s.setAttribute('data-v', key);
    if (child) s.append(child);
    return s;
  }
  // a chip's two sides: what it is on the left, its marks and buttons on the right, so chips widened to match line up alike
  function sides(el, lhs, rhs) {
    var l = document.createElement('span'), r = document.createElement('span');
    l.className = 'tkt-wgt-lhs';
    r.className = 'tkt-wgt-rhs';
    l.append.apply(l, lhs);
    r.append.apply(r, rhs);
    el.replaceChildren(l);
    if (rhs.length) el.append(r);
    return el;
  }
  var SVC_TYPES = { managed: ['settings', 'Managed: tkt starts and stops it'], monitored: ['eye', 'Monitored: tkt only watches it'] };
  // a server drawn span.tkt-service becomes the service chip, from its data attributes: name, href, state, enabled, switch, type, plugin, plugin-own, plugin-href, chat, irc, nick
  ui.service = function (el) {
    var d = el.dataset, name = d.name, label = document.createElement(d.href ? 'a' : 'code'), parts = [];
    label.className = 'tkt-wgt-label';
    label.textContent = name;
    if (d.href) label.href = d.href;
    if (d.state) parts.push(slot('tkt-service-state', d.state, ui.serviceDot(d.state)));
    if (d.enabled) parts.push(d.switch !== undefined ? slot('tkt-service-enabled', '') : slot('tkt-service-enabled', d.enabled, ui.serviceMark(d.enabled === 'on')));
    if (SVC_TYPES[d.type]) {
      var t = ui.icon(SVC_TYPES[d.type][0]), ttip = SVC_TYPES[d.type][1];
      t.removeAttribute('aria-hidden'); t.setAttribute('role', 'img'); t.setAttribute('aria-label', ttip); t.title = ttip;
      t.classList.add('tkt-service-type');
      parts.push(t);
    }
    if (d.plugin !== undefined) {
      var own = d.pluginOwn !== undefined, tip = own ? 'The ' + d.plugin + " plugin's own service"
        : d.plugin ? 'Contributed by the ' + d.plugin + ' plugin' : 'Contributed config';
      var p = d.pluginHref ? ui.iconButton(own ? 'plug' : 'puzzle', tip, d.pluginHref) : document.createElement('span');
      if (!d.pluginHref) { p.title = tip; p.setAttribute('role', 'img'); p.setAttribute('aria-label', tip); p.append(ui.icon(own ? 'plug' : 'puzzle')); }
      p.classList.add('tkt-service-plugin');
      parts.push(p);
    }
    if (d.chat) parts.push(ui.chatButton(d.chat, d.chatLabel || 'All Models', d.irc, d.nick));
    el.classList.add('tkt-wgt');
    sides(el, [label], parts);
    el.setAttribute('data-built', '');
    return el;
  };
  // builds every service chip not yet built; a page script that runs before the page has loaded calls it itself
  ui.services = function () {
    document.querySelectorAll('span.tkt-service[data-name]:not([data-built])').forEach(ui.service);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.services); else ui.services();

  var PARTS = { cli: ['terminal', 'CLI'], web: ['world-www', 'Web page'], skin: ['brush', 'Skin'], rpc: ['api', 'RPC'] };
  var ORIGINS = { 'search path': 'folder-search', 'project config': 'folder-cog', builtin: 'components' };
  // a server drawn span.tkt-plugin becomes the plugin chip, from its data attributes: name, href, enabled, switch, parts (json pairs of kind and file), docs, schema, page, origin, folder
  ui.plugin = function (el) {
    var d = el.dataset, label = document.createElement(d.href ? 'a' : 'code'), parts = [];
    label.className = 'tkt-wgt-label';
    label.textContent = d.name;
    if (d.href) label.href = d.href;
    if (d.enabled) parts.push(d.switch !== undefined ? slot('tkt-plugin-enabled', '') : slot('tkt-plugin-enabled', d.enabled, ui.serviceMark(d.enabled === 'on')));
    var kinds = document.createElement('span'), page = null;
    kinds.className = 'tkt-plugin-parts';
    JSON.parse(d.parts || '[]').forEach(function (p) {
      var k = PARTS[p[0]]; if (!k) return;
      var s = ui.icon(k[0]), tip = k[1] + ': ' + p[1];
      s.removeAttribute('aria-hidden'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', tip); s.title = tip;
      if (p[0] === 'web' && d.page) { page = ui.iconButton(k[0], tip, d.page); return; }
      kinds.append(s);
    });
    if (kinds.childNodes.length) parts.push(kinds);
    if (d.origin && ORIGINS[d.origin]) {
      var o = ui.icon(ORIGINS[d.origin]), otip = d.origin + (d.folder ? ': ' + d.folder : '');
      o.removeAttribute('aria-hidden'); o.setAttribute('role', 'img'); o.setAttribute('aria-label', otip); o.title = otip;
      o.classList.add('tkt-plugin-origin');
      parts.push(o);
    }
    if (page) parts.push(page);
    if (d.docs) { var doc = ui.iconButton('file-type-doc',d.name + ' docs', d.docs); doc.target = '_blank'; doc.rel = 'noopener'; parts.push(doc); }
    if (d.schema) parts.push(ui.iconButton('braces', d.name + ' config schema', d.schema));
    el.classList.add('tkt-wgt');
    sides(el, [label], parts);
    el.setAttribute('data-built', '');
    return el;
  };
  ui.plugins = function () {
    document.querySelectorAll('span.tkt-plugin[data-name]:not([data-built])').forEach(ui.plugin);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.plugins); else ui.plugins();

  // a model chip from an object: id, and chat, irc, nick for its chat button
  ui.model = function (o) {
    var el = document.createElement('span'), label = document.createElement('code');
    el.className = 'tkt-wgt tkt-model';
    label.className = 'tkt-wgt-label';
    label.textContent = o.id;
    return sides(el, [label], o.chat ? [ui.chatButton(o.chat, o.chatLabel || 'Chat with model', o.irc, o.nick)] : []);
  };
  // a chip of any kind from its object: model, ticket, job, wiki and forum take their json; service and plugin take their data attributes, in either case
  ui.chip = function (kind, o) {
    if (kind === 'model') return ui.model(o);
    if (kind === 'ticket') return ui.ticket(o);
    if (kind === 'job') return ui.job(o);
    if (kind === 'wiki') return ui.wiki(o);
    if (kind === 'forum') return ui.forum(o);
    var build = { service: ui.service, plugin: ui.plugin }[kind];
    if (!build) throw new Error('tkt.ui.chip: unknown kind ' + kind);
    var el = document.createElement('span');
    el.className = 'tkt-' + kind;
    Object.keys(o).forEach(function (k) {
      var v = o[k];
      if (v === false || v === null || v === undefined) return;
      el.dataset[k.replace(/-([a-z])/g, function (m, c) { return c.toUpperCase(); })] = v === true ? '' : typeof v === 'object' ? JSON.stringify(v) : v;
    });
    return build(el);
  };
  ui.svc = function (o) { return ui.chip('service', o); };
  function statusDot(status) {
    var dot = document.createElement('span'), tip = 'Status: ' + (status || 'none');
    dot.className = 'tkt-ticket-status';
    dot.setAttribute('data-v', String(status || '').toLowerCase());
    dot.setAttribute('role', 'img');
    dot.setAttribute('aria-label', tip);
    dot.title = tip;
    return dot;
  }
  // the tags as a text box that reads as plain tags until clicked, saved on enter
  function tagsEditor(id, tags, spec) {
    var box = document.createElement('input'), was = [].concat(tags || []).join(' ').split(/\s+/).filter(Boolean).join(' ');
    box.className = 'tkt-ticket-tags tkt-ticket-tags-edit';
    box.value = was;
    box.placeholder = 'no tags';
    box.title = 'Tags: click to edit, Enter to save, Esc to cancel';
    box.setAttribute('aria-label', 'Tags');
    box.spellcheck = false;
    ['click', 'pointerdown'].forEach(function (t) { box.addEventListener(t, function (e) { e.stopPropagation(); }); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); box.blur(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); box.value = was; box.blur(); }
    });
    box.addEventListener('change', function () {
      var want = box.value.split(/\s+/).filter(Boolean), rpc = window.tkt && window.tkt.rpc;
      box.disabled = true;
      var saving = spec.save ? Promise.resolve(spec.save(want, 'tags', id))
        : rpc ? rpc.call('tkt.tag', { id: id, tags: want }, { success: id.slice(0, 10) + ' tags saved', error: 'Could not set tags' }).then(function (r) { return r.tags; })
        : Promise.reject(new Error('no jsonrpc'));
      saving.then(function (got) { was = [].concat(got || want).join(' '); box.value = was; }, function () { box.value = was; })
        .then(function () { box.disabled = false; });
    });
    return box;
  }
  // a read-only field's part as a link to its filter url, the value put in the url's placeholder; without a url the part stays as it is
  function filtered(part, f, v, url) {
    if (!url) return part;
    var a = document.createElement('a'), name = f[0].toUpperCase() + f.slice(1);
    a.className = 'tkt-ticket-filter';
    a.href = String(url).replace('{v}', encodeURIComponent(v));
    part.title = name + ' ' + String(v).replace(/_/g, ' ') + ': click for the tickets with it';
    a.setAttribute('aria-label', part.title);
    ['click', 'pointerdown'].forEach(function (t) { a.addEventListener(t, function (e) { e.stopPropagation(); }); });
    a.append(part);
    return a;
  }
  // a ticket's open blockers, each with an id and title, as one small red mark whose tooltip lists them
  ui.blockedMark = function (list) {
    var tip = [].concat(list || []).filter(function (b) { return b && b.id; }).map(function (b) {
      var bt = String(b.title || '');
      if (bt.length > 60) bt = bt.slice(0, 59) + '…';
      return 'Blocker::' + String(b.id).toLowerCase().slice(0, 6) + (bt ? ': ' + bt : '');
    }).join('\n');
    if (!tip) return null;
    var m = document.createElement('span');
    m.className = 'tkt-mark tkt-blocked';
    m.title = tip;
    m.append(ui.icon('alert-triangle'));
    return m;
  };
  // a ticket chip from a ticket's json: id (or tkt_id, tkt_uuid), title, tags, status, severity, type, subsystem, foundin, blocked, copy, edit, filter, label; it carries the ticket marker unless mark is false
  ui.ticket = function (o) {
    var id = String(o.id || o.tkt_id || o.tkt_uuid || '').toLowerCase(), el = document.createElement('span');
    var home = o.home != null ? o.home : FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    var link = document.createElement('a'), mark = o.mark !== false;
    el.className = mark ? 'tkt-wgt tkt-ticket tkt-ticket-chip' : 'tkt-wgt tkt-ticket-chip';
    if (mark) el.setAttribute('data-tkt-id', id);
    link.className = 'tkt-wgt-label';
    link.href = home + '/tktview/' + id;
    link.textContent = id.slice(0, 10);
    // the id, then severity, type, any other field and status, then the title; the tags sit at the far right
    var lhs = id ? [link] : [], rhs = [];
    // with copy set, a clipboard button before the id copies it in full
    if (id && o.copy) {
      var cb = ui.copyButton(id, 'Copy ticket id');
      cb.classList.add('tkt-ticket-copy');
      ['click', 'pointerdown'].forEach(function (t) { cb.addEventListener(t, function (e) { e.stopPropagation(); }); });
      lhs.unshift(cb);
    }
    var bm = ui.blockedMark(o.blocked);
    if (bm) lhs.splice(lhs.indexOf(link), 0, bm);
    var edit = o.edit || {}, filter = o.filter || {}, sev = o.severity || o.priority;
    // a field in edit is a dropdown; one in filter, and not in edit, links to the tickets that share its value
    if (sev && !edit.severity && !edit.priority) {
      var s = document.createElement('span'), sf = o.severity ? 'severity' : 'priority';
      s.className = 'tkt-ticket-severity';
      s.setAttribute('data-v', String(sev).toLowerCase());
      s.textContent = sev;
      lhs.push(filtered(s, sf, sev, filter[sf]));
    }
    if (o.type && !edit.type) {
      var ty = document.createElement('span');
      ty.className = 'tkt-ticket-tint tkt-ticket-pick-type';
      ty.setAttribute('data-v', String(o.type).toLowerCase());
      ty.textContent = String(o.type).replace(/_/g, ' ');
      lhs.push(filtered(ty, 'type', o.type, filter.type));
    }
    if (o.subsystem && !edit.subsystem) {
      var ss = document.createElement('span');
      ss.className = 'tkt-ticket-tint tkt-ticket-pick-subsystem';
      ss.setAttribute('data-v', String(o.subsystem).toLowerCase());
      ss.textContent = String(o.subsystem).replace(/_/g, ' ');
      lhs.push(filtered(ss, 'subsystem', o.subsystem, filter.subsystem));
    }
    var rank = function (f) { return f === 'severity' || f === 'priority' ? 0 : f === 'type' ? 1 : f === 'status' ? 3 : 2; };
    // each field in edit becomes a dropdown of its choices, saved by its save function or else through the jsonrpc plugin
    Object.keys(edit).filter(function (f) { return f !== 'tags'; }).sort(function (a, b) { return rank(a) - rank(b); }).forEach(function (f) {
      var spec = edit[f], now = o[f] || '', pick = document.createElement('select');
      // every dropdown is a tinted label in its current value's color, as the read-only severity label is
      var sev = f === 'severity' || f === 'priority';
      function paint(v) {
        if (v) pick.setAttribute('data-v', String(v).toLowerCase()); else pick.removeAttribute('data-v');
      }
      pick.className = 'tkt-ticket-field tkt-ticket-tint ' + (sev ? 'tkt-ticket-severity' : 'tkt-ticket-pick-' + f);
      pick.dataset.field = f;
      paint(now);
      pick.setAttribute('aria-label', f[0].toUpperCase() + f.slice(1));
      pick.title = pick.getAttribute('aria-label') + ': click to change';
      if (!now) pick.add(new Option('—', '', true, true));
      [].concat(spec.choices || []).concat(now && (spec.choices || []).indexOf(now) < 0 ? [now] : []).forEach(function (s) {
        pick.add(new Option(String(s).replace(/_/g, ' '), s, s === now, s === now));
      });
      ['click', 'pointerdown'].forEach(function (t) { pick.addEventListener(t, function (e) { e.stopPropagation(); }); });
      pick.addEventListener('change', function () {
        var want = pick.value, set = { id: id };
        set[f] = want;
        pick.disabled = true;
        paint(want);
        var rpc = window.tkt && window.tkt.rpc;
        var saving = spec.save ? Promise.resolve(spec.save(want, f, id))
          : rpc ? rpc.call('tkt.set', set, { success: id.slice(0, 10) + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
          : Promise.reject(new Error('no jsonrpc'));
        saving.then(function () { now = want; }, function () { pick.value = now; paint(now); })
          .then(function () { pick.disabled = false; });
      });
      lhs.push(pick);
    });
    // the status as a colored dot with its name in the tooltip, or a tinted label when label names it; status false or absent leaves it out
    var st = o.status && [].concat(o.label || []).indexOf('status') >= 0 && document.createElement('span');
    if (st) { st.className = 'tkt-ticket-tint tkt-ticket-pick-status'; st.setAttribute('data-v', String(o.status).toLowerCase()); st.textContent = String(o.status).replace(/_/g, ' '); }
    if (o.status && !edit.status) lhs.push(filtered(st || statusDot(o.status), 'status', o.status, filter.status));
    if (o.title) { var t = document.createElement('span'); t.className = 'tkt-ticket-title'; t.textContent = o.title; lhs.push(t); }
    // the commit it was found in, as a small icon that copies the full hash
    if (o.foundin) {
      var fi = String(o.foundin), fb = ui.iconButton('git-branch', 'Found in ' + fi.slice(0, 10));
      fb.classList.add('tkt-ticket-foundin');
      fb.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      fb.addEventListener('click', function (e) {
        e.stopPropagation();
        e.preventDefault();
        ui.copy(fi).then(function (ok) { ui.toast(ok ? 'Copied ' + fi.slice(0, 10) : 'Could not copy ' + fi, ok ? 'success' : 'danger', 2000); });
      });
      rhs.push(fb);
    }
    if (edit.tags || [].concat(o.tags || []).join('').trim()) {
      var ti = ui.icon('tags');
      ti.classList.add('tkt-ticket-tags-icon');
      rhs.push(ti);
    }
    if (edit.tags) rhs.push(tagsEditor(id, o.tags, edit.tags));
    else if (o.tags) {
      var g = document.createElement('span'), words = [].concat(o.tags).join(' ').split(/\s+/).filter(Boolean);
      g.className = 'tkt-ticket-tags';
      if (!filter.tags) g.textContent = words.join(' ');
      else words.forEach(function (w, i) {
        var tg = document.createElement('span');
        tg.textContent = w;
        g.append(i ? ' ' : '', filtered(tg, 'tag', w, filter.tags));
      });
      rhs.push(g);
    }
    sides(el, lhs, rhs);
    // a chip of one part, as a report cell's status or severity, draws no box around it
    if (lhs.length + rhs.length === 1) el.classList.add('tkt-wgt-solo');
    if (mark && ui.focused && ui.focused(id)) el.classList.add('tkt-agent-focus');
    return el;
  };
  // a server drawn span.tkt-ticket-chip with the ticket's json in data-ticket becomes the chip; its own link is the fallback
  function jsonChips(sel, key, build) {
    document.querySelectorAll(sel + '[data-' + key + ']:not([data-built])').forEach(function (el) {
      var chip;
      try { chip = build(JSON.parse(el.dataset[key])); } catch (e) { return; }
      chip.setAttribute('data-built', '');
      el.replaceWith(chip);
    });
  }
  ui.ticketChips = function () { jsonChips('span.tkt-ticket-chip', 'ticket', ui.ticket); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.ticketChips); else ui.ticketChips();

  // a wiki chip from a page's json: name, and title, date, href, home; the icon is left out when icon is false
  ui.wiki = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [];
    var home = o.home != null ? o.home : FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    el.className = 'tkt-wgt tkt-wiki-chip';
    el.setAttribute('data-wiki-name', o.name);
    if (o.icon !== false) { var i = ui.icon('file-type-doc'); i.classList.add('tkt-wiki-icon'); lhs.push(i); }
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/wiki?name=' + encodeURIComponent(o.name);
    link.textContent = o.name;
    lhs.push(link);
    if (o.title && o.title !== o.name) { var t = document.createElement('span'); t.className = 'tkt-wiki-title'; t.textContent = o.title; lhs.push(t); }
    if (o.date) { var d = document.createElement('span'); d.className = 'tkt-wiki-date'; d.textContent = o.date; rhs.push(d); }
    return sides(el, lhs, rhs);
  };
  // a forum chip from a post's json: id, and title, reply, author, date, href, home; the icon is left out when icon is false
  ui.forum = function (o) {
    var id = String(o.id || '').toLowerCase(), el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [];
    var home = o.home != null ? o.home : FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    el.className = 'tkt-wgt tkt-forum-chip';
    el.setAttribute('data-forum-id', id);
    if (o.icon !== false) { var i = ui.icon(o.reply ? 'message-circle' : 'messages'); i.classList.add('tkt-forum-icon'); i.title = o.reply ? 'Reply' : 'Post'; lhs.push(i); }
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/forumpost/' + id;
    link.textContent = id.slice(0, 10);
    lhs.push(link);
    if (o.title) { var t = document.createElement('span'); t.className = 'tkt-forum-title'; t.textContent = (o.reply ? 'Re: ' : '') + o.title; lhs.push(t); }
    if (o.author) { var a = document.createElement('span'); a.className = 'tkt-forum-author'; a.textContent = o.author; rhs.push(a); }
    if (o.date) { var d = document.createElement('span'); d.className = 'tkt-forum-date'; d.textContent = o.date; rhs.push(d); }
    return sides(el, lhs, rhs);
  };
  ui.forumChips = function () { jsonChips('span.tkt-forum-chip', 'forum', ui.forum); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.forumChips); else ui.forumChips();
  // a server drawn span.tkt-wiki-chip with the page's json in data-wiki becomes the chip
  ui.wikiChips = function () { jsonChips('span.tkt-wiki-chip', 'wiki', ui.wiki); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.wikiChips); else ui.wikiChips();

  // fossil's one ranked list of results splits into a list per kind, each under a heading with its count, keeping rank within it
  var SEARCH_KINDS = [['tickets', 'Tickets', 'a[href*="/tktview/"], .tkt-ticket-chip'], ['wiki', 'Wiki pages', 'a[href*="/wiki?name="], .tkt-wiki-chip'], ['forum', 'Forum posts', 'a[href*="/forumpost/"], .tkt-forum-chip'], ['commits', 'Commits', '.tkt-commit-chip'], ['other', 'Other', '*']];
  function searchGroups(commits) {
    var list = document.querySelector('.content ol:has(> li .snippet), .content ol:has(> li.tkt-search-hit)');
    if (list && list.classList.contains('tkt-search-grouped')) return;
    if (commits && commits.length) {
      var empty = document.querySelector('.content p.searchEmpty');
      if (!list) { list = document.createElement('ol'); (empty || document.querySelector('.content form') || document.querySelector('.content')).after(list); }
      if (empty) empty.remove();
      commits.forEach(function (row) { var li = document.createElement('li'); li.className = 'tkt-search-hit'; li.append(window.tkt.git.chip(row)); list.append(li); });
    }
    if (!list) return;
    var items = Array.prototype.slice.call(list.children), box = document.createElement('div');
    box.className = 'tkt-search-groups';
    SEARCH_KINDS.forEach(function (k) {
      var mine = items.filter(function (li) { return li.parentNode === list && li.querySelector(k[2]); });
      if (!mine.length) return;
      var ol = document.createElement('ol');
      ol.className = 'tkt-search-grouped';
      ol.append.apply(ol, mine);
      box.append(ui.card({ label: k[1], meta: String(mine.length), kind: 'tkt-search-group', attrs: { 'data-kind': k[0] }, body: ol }));
    });
    list.replaceWith(box);
  }
  // on fossil's search page, a ticket result's link becomes its chip when the jsonrpc plugin can read the fields; otherwise the link stays
  ui.searchChips = function () {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc || !/\/search$/.test(location.pathname)) return;
    document.querySelectorAll('li a[href*="/wiki?name="]').forEach(function (a) {
      var li = a.closest('li'), name = new URL(a.href).searchParams.get('name'), when = li && li.querySelector('.snippet small');
      if (!li || !name) return;
      li.classList.add('tkt-search-hit');
      a.replaceWith(ui.wiki({ name: name, href: a.href, date: when ? when.textContent.replace(/[()]/g, '') : '' }));
    });
    document.querySelectorAll('li a[href*="/forumpost/"]').forEach(function (a) {
      var li = a.closest('li'), id = (a.getAttribute('href').match(/\/forumpost\/([0-9a-f]{4,64})/i) || [])[1];
      if (!li || !id) return;
      var m = a.textContent.match(/^Forum (Post|Reply):\s*(.*)$/), snip = li.querySelector('.snippet'), when = snip && snip.querySelector('small');
      var by = snip && (snip.textContent.match(/From ([^:\n]+):/) || [])[1];
      li.classList.add('tkt-search-hit');
      a.replaceWith(ui.forum({ id: id, href: a.href, title: m ? m[2] : a.textContent, reply: !!m && m[1] === 'Reply', author: by || '', date: when ? when.textContent.replace(/[()]/g, '') : '' }));
    });
    var links = Array.prototype.filter.call(document.querySelectorAll('li a[href*="/tktview/"]'), function (a) { return /\/tktview\/[0-9a-f]{4,40}$/i.test(a.getAttribute('href')); });
    var ids = links.map(function (a) { return a.getAttribute('href').match(/([0-9a-f]+)$/i)[1].toLowerCase(); });
    var git = window.tkt.git, term = new URLSearchParams(location.search).get('s') || '';
    var commits = git && git.search && term.trim() ? git.search(term.trim()).catch(function () { return []; }) : Promise.resolve([]);
    var hold = ui.richHold(), done = function () { commits.then(function (rows) { searchGroups(rows); hold(); }); };
    if (!ids.length) return done();
    var q = 'select tkt_uuid, title, status, severity, priority, type, tags from ticket where ' + ids.map(function (i) { return "tkt_uuid like '" + i + "%'"; }).join(' or ');
    rpc.call('tkt.sql', { query: q }).then(function (rows) {
      links.forEach(function (a, i) {
        var r = (rows || []).filter(function (row) { return sameTicket(row.tkt_uuid, ids[i]); })[0];
        if (!r) return;
        var li = a.closest('li');
        if (li) li.classList.add('tkt-search-hit');
        a.replaceWith(ui.ticket(r));
      });
    }, function () {}).then(done);
  };
  // deferred scripts run before DOMContentLoaded, so waiting for it lets the jsonrpc plugin's script load first
  if (document.readyState === 'complete') ui.searchChips(); else document.addEventListener('DOMContentLoaded', ui.searchChips);

  // the ticket preview: one modal for the page, its title, chip and fields edited in place through the jsonrpc plugin
  var preview = { dialog: null, changed: false, onClose: null };
  function previewChanged() { preview.changed = true; }
  // the preview's heading edited in place: enter or leaving it saves the title, escape puts it back
  function titleEditor(title, code) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return;
    var was = title.textContent;
    title.contentEditable = 'plaintext-only';
    title.spellcheck = true;
    title.classList.add('tkt-preview-title-edit');
    title.title = 'Title: click to edit';
    title.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); title.blur(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); title.textContent = was; title.blur(); }
    });
    title.addEventListener('blur', function () {
      var want = title.textContent.replace(/\s+/g, ' ').trim();
      if (!want) { title.textContent = was; return; }
      if (want === was) return;
      title.textContent = want;
      title.contentEditable = 'false';
      rpc.call('tkt.set', { id: code, title: want }, { success: code + ' title saved', error: 'Could not set title' })
        .then(function () { was = want; previewChanged(); }, function () { title.textContent = was; })
        .then(function () { title.contentEditable = 'plaintext-only'; });
    });
  }
  // the ticket's fields: those the chip edits go to it, the rest to a row of labeled dropdowns, then the actions plugin's menu
  var PREVIEW_FIELDS = ['status', 'type', 'severity', 'subsystem'], CHIP_FIELDS = ['type', 'severity', 'subsystem', 'status'];
  // a ticket's fields and tags, and each field's choices: those fossil's ticket setup lists, then any value in use that it leaves out
  ui.ticketFields = function (code, fields) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return Promise.reject(new Error('no jsonrpc'));
    var id = String(code).replace(/[^0-9a-f]/g, '');
    fields = fields || PREVIEW_FIELDS;
    return rpc.batch([
      ['tkt.sql', { query: "select value from config where name = 'ticket-common'" }],
      ['tkt.sql', { query: 'select ' + fields.join(', ') + ", tags from ticket where tkt_uuid like '" + id + "%'" }]
    ].concat(fields.map(function (f) {
      return ['tkt.sql', { query: 'select distinct ' + f + ' as v from ticket where ' + f + " is not null and " + f + " <> ''" }];
    }))).then(function (out) {
      if (out[1].error || out[1].result.length !== 1) throw new Error('no single ticket ' + code);
      var row = out[1].result[0], setup = !out[0].error && out[0].result[0] ? out[0].result[0].value : '', choices = {};
      fields.forEach(function (f, i) {
        var listed = new RegExp(f + '_choices\\s*\\{([^}]*)\\}').exec(setup);
        var names = listed ? listed[1].split(/\s+/).filter(Boolean) : [];
        (out[i + 2].result || []).map(function (r) { return r.v; }).concat(row[f] ? [row[f]] : []).forEach(function (s) {
          if (names.indexOf(s) < 0) names.push(s);
        });
        choices[f] = names;
      });
      return { row: row, choices: choices };
    });
  };
  function metaEditor(meta, code, home, onChip, onActions) {
    var rpc = window.tkt && window.tkt.rpc;
    return ui.ticketFields(code).then(function (got) {
      var row = got.row;
      function labeled(name, control) {
        var box = document.createElement('label'), tag = document.createElement('span');
        box.className = 'tkt-preview-fieldbox';
        tag.className = 'tkt-preview-fieldname';
        tag.textContent = name;
        box.append(tag, control);
        meta.append(box);
      }
      meta.replaceChildren();
      PREVIEW_FIELDS.forEach(function (f) {
        var names = got.choices[f], now = row[f] || '';
        if (!names.length) return;
        if (CHIP_FIELDS.indexOf(f) >= 0) { onChip(f, names, now); return; }
        var pick = document.createElement('select');
        pick.className = 'tkt-preview-field';
        pick.setAttribute('aria-label', f[0].toUpperCase() + f.slice(1));
        pick.title = pick.getAttribute('aria-label') + ': click to change';
        if (!now) pick.add(new Option('—', '', true, true));
        names.forEach(function (s) { pick.add(new Option(s.replace(/_/g, ' '), s, s === now, s === now)); });
        pick.addEventListener('change', function () {
          var want = pick.value, set = { id: code };
          set[f] = want;
          pick.disabled = true;
          rpc.call('tkt.set', set, { success: code + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
            .then(function () { now = want; previewChanged(); }, function () { pick.value = now; })
            .then(function () { pick.disabled = false; });
        });
        labeled(pick.getAttribute('aria-label'), pick);
      });
      onChip('tags', null, (row.tags || '').split(/\s+/).filter(Boolean).join(' '));
      // the ticket's action buttons from the actions plugin, kept hidden and run from a dropdown so its script still handles each submit
      return fetch(home + '/ext/tkt/plugin/actions/buttons?ticket=' + code, { credentials: 'same-origin' })
        .then(function (r) { return r.ok ? r.text() : ''; })
        .then(function (t) {
          var held = document.createElement('div');
          held.hidden = true;
          held.innerHTML = t;
          var forms = held.querySelectorAll('.tkt-ui-actions form');
          if (!forms.length || !window.tktActionsMenu) return;
          onActions(window.tktActionsMenu(forms, { label: 'Run', align: 'right', className: 'tkt-preview-field' }));
          meta.append(held);
        }, function () {});
    });
  }
  // opens the preview for a ticket's json: id, and title, tags, severity, status to show while it loads; onClose hears whether anything was saved
  ui.ticketPreview = function (o) {
    var code = String(o.id || '').toLowerCase().slice(0, 10), home = o.home != null ? o.home : FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    if (!preview.dialog) {
      preview.dialog = ui.modal('tkt-preview');
      preview.dialog.addEventListener('close', function () {
        var hear = preview.onClose, changed = preview.changed;
        preview.onClose = null;
        preview.changed = false;
        if (hear) hear(changed);
      });
    }
    var dialog = preview.dialog;
    preview.onClose = o.onClose || null;
    preview.changed = false;
    var title = document.createElement('h3'), meta = document.createElement('p'), body = document.createElement('div');
    body.className = 'tkt-preview-body';
    title.textContent = o.title || code;
    meta.className = 'tkt-preview-meta';
    body.textContent = 'Loading…';
    var chipOpts = { id: code, tags: o.tags, severity: o.severity, status: o.status, home: home, mark: false, edit: {} };
    var chip = ui.ticket(chipOpts);
    // a field the chip edits is redrawn into it once its choices are known
    function onChip(f, names, now) {
      chipOpts[f] = now;
      chipOpts.edit[f] = {
        choices: names,
        save: function (want) {
          var set = { id: code };
          set[f] = want;
          if (f === 'tags') {
            return window.tkt.rpc.call('tkt.tag', { id: code, tags: want }, { success: code + ' tags saved', error: 'Could not set tags' })
              .then(function (r) { chipOpts.tags = (r.tags || want).join(' '); previewChanged(); return r.tags || want; });
          }
          return window.tkt.rpc.call('tkt.set', set, { success: code + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
            .then(function () {
              chipOpts[f] = want; previewChanged();
              // closing the ticket is done with it, so the preview goes too
              if (f === 'status' && want === 'Closed') dialog.close();
            });
        }
      };
      var next = ui.ticket(chipOpts);
      chip.replaceWith(next);
      chip = next;
    }
    var titleRow = document.createElement('div');
    titleRow.className = 'tkt-preview-titlerow';
    titleRow.append(title);
    var tools = [ui.copyButton(code, 'Copy id')];
    if (window.tkt && window.tkt.rpc) {
      var pen = ui.iconButton('pencil', 'Edit description');
      pen.addEventListener('click', function () { ui.editDescription(code, body, function () { previewChanged(); load(); }); });
      tools.unshift(pen);
    }
    var head = ui.modalHeader(dialog, titleRow, {
      tools: tools,
      lead: [chip],
      href: home + '/tktview/' + code,
      hrefLabel: 'Open ticket'
    });
    dialog.replaceChildren(head, meta, body);
    dialog.showModal();
    // the site logo thinks until both the ticket and its editable fields have arrived, or loading failed
    function fetchTicket() {
      return fetch(home + '/ext/tkt/plugin/ui/ticket/' + code, { credentials: 'same-origin' })
        .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || r.statusText); return j; }); });
    }
    // the server sends the description as fossil drew it from markdown, already made safe; the plain text is the fallback
    function drawBody(j) {
      if (j.html) { body.innerHTML = j.html; ui.toc(body, { levels: 'h1, h2, h3, h4', compact: 1, improve: sectionImprover({ ticket: code }) }); } else body.textContent = j.body || '(no description)';
      if (window.tktMermaid) window.tktMermaid(body);
      if (window.Prism && window.Prism.highlightAllUnder) window.Prism.highlightAllUnder(body);
    }
    function load() { fetchTicket().then(drawBody, function (e) { ui.toast('Could not reload ' + code + ': ' + e.message, 'danger'); }); }
    ui.thinking(true);
    fetchTicket()
      .then(function (j) {
        title.textContent = j.title || o.title || code;
        titleEditor(title, code);
        drawBody(j);
        // without the jsonrpc plugin the row stays read-only: show's line less the title, which the header already holds
        return metaEditor(meta, code, home, onChip, function (menu) { titleRow.append(menu); }).catch(function () {
          meta.textContent = (j.meta || '').split(' | ').filter(function (s) { return s !== title.textContent && s !== code; }).join(' · ');
        });
      }, function (e) {
        // a modal sits above any toast, so the empty preview closes for the toast to be seen
        dialog.close();
        ui.toast('Could not load ' + code + ': ' + e.message, 'danger', 8000);
      })
      .then(function () { ui.thinking(false); }, function () { ui.thinking(false); });
    return dialog;
  };

  // a job's state as a colored dot: exit 0 passed, another exit failed, running, or died
  var JOB_STATES = { ok: 'passed', bad: 'failed', run: 'running', dead: 'died' };
  function jobClass(state) {
    state = String(state || '');
    return state === 'exit 0' ? 'ok' : /^exit/.test(state) ? 'bad' : state === 'running' ? 'run' : 'dead';
  }
  // a job chip from the actions plugin's job json: id, state, and action and scope, shown when label is not false
  ui.job = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), dot = document.createElement('span');
    var home = o.home != null ? o.home : FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
    var cls = jobClass(o.state), tip = 'State: ' + (o.state || 'unknown') + ', ' + JOB_STATES[cls];
    el.className = 'tkt-wgt tkt-job-chip';
    el.setAttribute('data-job-id', o.id);
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/ext/tkt/plugin/actions/job/' + encodeURIComponent(o.id);
    link.textContent = o.id;
    dot.className = 'tkt-job-dot tkt-job-' + cls;
    dot.setAttribute('role', 'img');
    dot.setAttribute('aria-label', tip);
    dot.title = tip;
    var lhs = [link], rhs = [dot];
    if (o.action && o.label !== false) { var a = document.createElement('span'); a.className = 'tkt-job-action'; a.textContent = o.action; lhs.push(a); }
    if (o.scope && o.label !== false) { var sc = document.createElement('span'); sc.className = 'tkt-job-action tkt-job-scope'; sc.textContent = o.scope; lhs.push(sc); }
    if (o.stream !== false) {
      var b = ui.iconButton('terminal', 'Stream the log');
      b.classList.add('tkt-job-stream');
      b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); ui.streamJob(o.id); });
      rhs.unshift(b);
    }
    return sides(el, lhs, rhs);
  };

  // the hub's one websocket for this page, opened on first use; it resolves to the mux, or fails when the hub is down
  var HUB = FILES.replace(/\/ui$/, '/hub'), hubMux = null;
  ui.hub = function () {
    if (hubMux) return hubMux;
    hubMux = fetch(HUB + '/state').then(function (r) { return r.json(); }).then(function (o) {
      if (!o.websocketd.up) throw new Error('the hub is down; tkt services start hub');
      return window.tktMux ? o : new Promise(function (ok, fail) {
        var s = document.createElement('script');
        s.src = HUB + '/mux.js';
        s.onload = function () { ok(o); };
        s.onerror = function () { fail(new Error('could not load the hub client')); };
        document.head.append(s);
      });
    }).then(function (o) {
      var mux = window.tktMux('ws://' + location.hostname + ':' + o.websocketd.port + '/'), down = null, leaving = false;
      // a browser may close the socket as the page navigates away, which is not the hub going down
      window.addEventListener('beforeunload', function () { leaving = true; setTimeout(function () { leaving = false; }, 5000); });
      window.addEventListener('pageshow', function () { leaving = false; });
      // one toast that stays while the hub is down, however many times the mux retries, and a brief one when it is back
      mux.watchers.push(function (state) {
        if (state === 'closed' && !down && !leaving) down = ui.toast('The hub is unreachable; retrying', 'warning', 0) || {};
        else if (state === 'open' && down) {
          if (down.dismiss) down.dismiss();
          down = null;
          ui.toast('The hub is back', 'success', 2000);
        }
      });
      return mux;
    });
    hubMux.catch(function () { hubMux = null; });
    return hubMux;
  };
  // a floating card for a stream when the page has none of its own; a second stream reuses it
  function streamPopup(label) {
    var pop = document.querySelector('.tkt-stream-pop');
    if (!pop) {
      pop = document.createElement('div');
      pop.className = 'tkt-float tkt-float-accent tkt-stream-pop';
      pop.innerHTML = '<div class="tkt-stream-head"><span class="tkt-stream-dot"></span><span class="tkt-stream-title"></span></div><pre></pre>';
      pop._tktProgress = ui.progress(0, 0, { title: 'Job progress' });
      var close = ui.iconButton('x', 'Close'), head = pop.querySelector('.tkt-stream-head');
      // a click elsewhere on the page folds it down to its header, and a click on the header opens it again
      function outside(e) { if (!pop.contains(e.target) && !e.target.closest('.tkt-job-stream')) pop.classList.add('tkt-stream-collapsed'); }
      function dismiss() {
        if (pop._tktStream && pop._tktStream.readyState !== 3) pop._tktEnd();
        clearTimeout(pop._tktPoll);
        clearTimeout(pop._tktFade);
        document.removeEventListener('pointerdown', outside);
        pop.classList.remove('tkt-float-show');
        setTimeout(function () { pop.remove(); }, 220);
      }
      // once the stream has ended, it fades away after its timeout, held while the pointer is over it
      pop._tktArm = function (ms) {
        pop._tktFadeMs = ms;
        clearTimeout(pop._tktFade);
        if (ms > 0) pop._tktFade = setTimeout(dismiss, ms);
      };
      pop.addEventListener('mouseenter', function () { clearTimeout(pop._tktFade); });
      pop.addEventListener('mouseleave', function () { if (pop._tktFadeMs) pop._tktArm(pop._tktFadeMs); });
      close.addEventListener('click', function (e) { e.stopPropagation(); dismiss(); });
      head.addEventListener('click', function () { pop.classList.remove('tkt-stream-collapsed'); });
      document.addEventListener('pointerdown', outside);
      head.append(pop._tktProgress.el, close);
      document.body.append(pop);
      floatIn(pop);
    }
    clearTimeout(pop._tktPoll);
    pop._tktArm(0);
    pop.classList.remove('tkt-stream-collapsed');
    pop._tktProgress.el.hidden = true;
    setTone(pop, 'info');
    pop.querySelector('.tkt-stream-title').textContent = label;
    return pop;
  }
  // polls a job's json into the popup's bar: a count for a batch, a busy bar otherwise, and the popup's tone when it ends
  function followJob(id, pop) {
    var bar = pop._tktProgress, url = FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '') + '/ext/tkt/plugin/actions/job/' + encodeURIComponent(id) + '.json?tail=0';
    function tick() {
      if (!pop.isConnected) return;
      fetch(url, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (!j || !pop.isConnected) return;
        var counted = j.progress && j.progress.meta.total > 0;
        if (j.running) {
          if (counted) bar.set(j.progress);
          pop._tktPoll = setTimeout(tick, 2000);
          return;
        }
        bar.set({ message: counted ? j.progress.message : j.state, meta: counted ? j.progress.meta : { done: 1, total: 1 } });
        setTone(pop, j.state === 'exit 0' ? 'success' : 'danger');
        // the log's last lines may still be in flight, so the stream ends a moment after the job
        var sock = pop._tktStream;
        setTimeout(function () { if (sock && pop._tktStream === sock) pop._tktEnd(); }, 1500);
      }, function () { pop._tktPoll = setTimeout(tick, 5000); });
    }
    tick();
  }
  // how long a popup lingers once its stream ends, in ms; opts.timeout overrides it per stream, and zero keeps it open
  ui.streamTimeout = 8000;
  // follows a log under .tkt through ui's socket on the hub, into opts.channel of the in-page console, else opts.into (a pre, or a card with one), else a popup
  ui.stream_file = function (path, opts) {
    opts = opts || {};
    var box = opts.into || streamPopup(opts.label || path), pre = null;
    if (!opts.channel) pre = box.tagName === 'PRE' ? box : box.querySelector('pre') || box.appendChild(document.createElement('pre'));
    if (box._tktStream) box._tktStream.close();
    return ui.hub().then(function (mux) {
      var sock = mux.open('ui', path), fresh = true, recent = [], replay = null;
      box._tktStream = sock;
      box.classList.add('tkt-streaming');
      var bar = box._tktProgress;
      if (bar) { bar.el.hidden = false; bar.busy('streaming'); }
      function line(text) {
        if (opts.channel) { if (window.tktConsole) window.tktConsole.say(opts.channel, text); return; }
        if (fresh) { pre.textContent = ''; fresh = false; }
        var end = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 4;
        pre.append(text + '\n');
        if (pre.childNodes.length > 5000) pre.removeChild(pre.firstChild);
        if (end) pre.scrollTop = pre.scrollHeight;
      }
      // after a reconnect the server sends its last lines again, so those already shown are skipped
      sock.onmessage = function (e) {
        if (replay) {
          if (replay.at < 0) replay.at = replay.lines.indexOf(e.data);
          if (replay.at >= 0 && replay.lines[replay.at] === e.data) { if (++replay.at >= replay.lines.length) replay = null; return; }
          replay = null;
        }
        recent.push(e.data);
        if (recent.length > 200) recent.shift();
        line(e.data);
      };
      sock.onerror = function (e) { ui.toast(e.message, 'error'); };
      // the mux fires no close for a socket the page shuts, so a local end runs the same steps itself
      function ended() {
        if (opts.ended) opts.ended();
        box.classList.remove('tkt-streaming');
        if (bar && bar.el.classList.contains('tkt-progress-busy')) bar.set({ message: 'ended', meta: { done: 1, total: 1 } });
        if (box._tktArm) box._tktArm(opts.timeout != null ? opts.timeout : ui.streamTimeout);
      }
      sock.onclose = function (e) {
        if (e.reconnecting) replay = { lines: recent.slice(), at: -1 }; else ended();
      };
      box._tktEnd = function () { sock.close(); ended(); };
      return sock;
    }, function (err) { ui.toast('Could not stream ' + path + ': ' + err.message, 'error'); throw err; });
  };
  // a log under .tkt as a quake console of its own read-only channel, in opts.into (a card) or a modal; a job's log is followed to its outcome, and a later call into the same card follows there
  var ACTIONS = FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '') + '/ext/tkt/plugin/actions';
  irc.console.log_stream = function (path, opts) {
    opts = opts || {};
    var job = opts.job || (/^jobs\/([^/]+)\/log$/.exec(path) || [])[1];
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    if (into && into._tktLog) return into._tktLog.then(function (c) { c.follow(path, job); return c; });
    var channel = '#' + path.replace(/^jobs\/([^/]+)\/log$/, 'job-$1').replace(/\.log$/, '').replace(/[^\w.-]/g, '-');
    var given = Object.assign({ channel: channel, key: 'tkt-log-' + channel.slice(1), title: opts.label || path, composer: 'none', topic: false,
                                handle: function () { return 'this log is read-only'; }, as: 'log', keep: 5000 }, opts, { into: into });
    var made = consoleReady().then(function (con) {
      con.channel(given.channel, given.handle, { nick: given.as, keep: given.keep });
      var shown = into ? irc.console.quake.card(given)
        : irc.console.modal(Object.assign({ dialogClass: 'tkt-quake-modal', frameClass: 'tkt-quake-frame' }, given)).then(function (c) { return quakeFrame(minFrame(c, given), given); });
      return shown.then(function (c) { return logRuns(c, con, given); });
    });
    if (into) into._tktLog = made;
    return made.then(function (c) { c.follow(path, job); return c; });
  };
  // a log console's runs: each follow streams one log into the channel, a newer run silencing an older one
  function logRuns(c, con, given) {
    var card = c.card || (c.dialog && c.dialog.card), run = 0, sink = null, poller = null;
    var label = card && card.querySelector(':scope > .tkt-card-label');
    var meta = label && (label.querySelector(':scope > .tkt-card-meta') || label.appendChild(Object.assign(document.createElement('span'), { className: 'tkt-card-meta' })));
    function jobLink(id) { return Object.assign(document.createElement('a'), { href: ACTIONS + '/job/' + encodeURIComponent(id), textContent: 'job ' + id }); }
    // the title's status, pulsing slowly while live, and the card's edge and the frame's side edge in the state's tone
    function status(parts, state) {
      if (meta) { meta.replaceChildren.apply(meta, parts); meta.classList.toggle('tkt-log-live', state === 'running'); }
      if (card) { card.classList.remove('tkt-log-running', 'tkt-log-ok', 'tkt-log-failed'); if (state) card.classList.add('tkt-log-' + state); }
      c.frame._tktLogState = state || '';
      edge();
    }
    function edge() {
      var doc;
      try { doc = c.frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement) return;
      doc.documentElement.setAttribute('data-tkt-logview', '');
      if (c.frame._tktLogState) doc.documentElement.setAttribute('data-tkt-log', c.frame._tktLogState); else doc.documentElement.removeAttribute('data-tkt-log');
    }
    c.frame.addEventListener('load', edge);
    function stop() {
      clearInterval(ticker);
      if (sink && sink._tktEnd) sink._tktEnd();
      if (poller) poller.stop();
      poller = null;
    }
    // the run's elapsed time, ticking each second from the job's start while it runs
    var clock = document.createElement('span'), ticker = null;
    clock.className = 'tkt-log-clock';
    function since(secs) {
      secs = Math.max(0, Math.round(secs));
      var h = Math.floor(secs / 3600), m = Math.floor(secs % 3600 / 60), s = secs % 60, pad = function (v) { return (v < 10 ? '0' : '') + v; };
      return h ? h + 'h ' + pad(m) + 'm' : m ? m + 'm ' + pad(s) + 's' : s + 's';
    }
    function tick(started) {
      clearInterval(ticker);
      var t0 = started ? started * 1000 : Date.now();
      function show() { clock.textContent = since((Date.now() - t0) / 1000); }
      show();
      ticker = setInterval(show, 1000);
    }
    c.follow = function (path, id) {
      var mine = ++run;
      stop();
      if (mine > 1) con.say(given.channel, '--- ' + (id ? 'job ' + id : path) + ' ---');
      var here = sink = document.createElement('div');
      // a card the server drew already finished keeps its status until the job's json says the same
      var settled = mine === 1 && card && /\btkt-log-(ok|failed)\b/.test(card.className);
      if (!settled) {
        tick(null);
        status(id ? ['streaming… · ', clock, ' · ', jobLink(id)] : ['streaming… · ', clock], 'running');
      }
      ui.stream_file(path, { channel: given.channel, into: here, ended: function () { if (mine === run && !id) { clearInterval(ticker); status(['finished · ', clock]); } } }).catch(function () {});
      if (!id) { c.done = Promise.resolve(null); return c.done; }
      var timed = false;
      poller = ui.poll(ACTIONS + '/job/' + encodeURIComponent(id) + '.json?tail=0', function (j) {
        if (!timed && mine === run && j && j.started) { timed = true; tick(j.started); }
      }, { interval: 700 });
      c.done = poller.done.then(function (info) {
        info = info || {};
        if (mine !== run) return info;
        var ok = info.exit === 0 && !(info.verdict && info.verdict.word === 'failed'), n = info.lines;
        clearInterval(ticker);
        if (info.started && info.finished) clock.textContent = since(info.finished - info.started);
        // the log's last lines may still be in flight, so the stream ends a moment after the job
        setTimeout(function () { if (here._tktEnd) here._tktEnd(); }, 400);
        var parts = [(ok ? 'exit 0' : 'failed (' + (info.state || '?') + ')') + (n == null ? '' : ' · ' + n + ' line' + (n === 1 ? '' : 's')) + ' · ', clock, ' · ', jobLink(id)];
        // past the 200 lines the stream starts from, the whole log is a page of its own
        if (n > 200) parts.push(' · ', Object.assign(document.createElement('a'), { href: ACTIONS + '/job/' + encodeURIComponent(id) + '?full=1', textContent: 'full log' }));
        status(parts, ok ? 'ok' : 'failed');
        if (given.onEnd) given.onEnd(info, id);
        return info;
      });
      return c.done;
    };
    // a restart, from the icon or a caller: callback_restart may answer with the new job, or its id, which then streams here in place
    c.restart = function () {
      if (!given.callback_restart) return Promise.resolve(null);
      var mine = run;
      status(['starting'], 'running');
      return Promise.resolve().then(function () { return given.callback_restart(given.channel); }).then(function (res) {
        var id = res && (typeof res === 'string' ? res : res.job);
        if (mine !== run) return res;
        if (id) c.follow('jobs/' + id + '/log', id); else status(['restart sent']);
        return res;
      }, function (e) {
        if (mine === run) status(['did not start: ' + (e && e.message || e)], 'failed');
      });
    };
    if (given.callback_restart) {
      var tip = given.restart_title || 'Run again as a new job';
      channelAction(c.frame, given.channel, 'refresh', tip, function () { c.restart(); });
      // the same restart as a tool in the card's title
      if (label && !label.querySelector('.tkt-log-restart')) {
        var tools = label.querySelector(':scope > .tkt-card-tools') || label.appendChild(Object.assign(document.createElement('span'), { className: 'tkt-card-ctl tkt-card-tools' }));
        var b = ui.iconButton('refresh', tip);
        b.classList.add('tkt-log-restart');
        b.addEventListener('click', function (e) { e.preventDefault(); c.restart(); });
        tools.prepend(b);
      }
    }
    return c;
  }
  // an icon button on a channel's row in gamja's channel list, put back each time gamja draws the list again
  function channelAction(frame, channel, icon, title, fn) {
    function place() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.body) return;
      [].forEach.call(doc.querySelectorAll('#buffer-list li.type-channel > a'), function (a) {
        if (a.textContent.trim() !== channel || a.querySelector('.tkt-notebook-act')) return;
        var b = ui.iconButton(icon, title);
        b.classList.add('tkt-notebook-act');
        b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); fn(channel); });
        a.append(b);
      });
      if (!doc.tktChannelActs) {
        doc.tktChannelActs = true;
        new doc.defaultView.MutationObserver(place).observe(doc.body, { childList: true, subtree: true });
      }
    }
    frame.addEventListener('load', place);
    place();
  }
  // a live tail of a log file on the server, in a modal
  ui.log_tail = function (path) { return irc.console.log_stream(path, { label: path }); };
  // a job's log: into the job page's own log card, which then stops reloading, or else a popup
  ui.streamJob = function (id, opts) {
    var here = new RegExp('/job/' + id.replace(/[^\w.-]/g, '') + '$').test(location.pathname);
    var card = here && document.querySelector('.tkt-card-log');
    if (card) {
      var meta = document.querySelector('meta[name="tkt-reload"]');
      if (meta) meta.remove();
      var body = card.querySelector('.tkt-card-body');
      // the server's lines stay until the console shows its own, or has loaded with none, so the swap moves nothing
      return irc.console.log_stream('jobs/' + id + '/log', Object.assign({ into: card, label: 'Job ' + id }, opts)).then(function (con) {
        var t0 = Date.now(), loaded = 0;
        con.frame.addEventListener('load', function () { loaded = Date.now(); });
        (function swap() {
          var pre = body && body.querySelector(':scope > pre'), doc;
          if (!pre) return;
          try { doc = con.frame.contentDocument; } catch (e) {}
          var shown = doc && doc.querySelector('#buffer .logline');
          if (shown || (loaded && Date.now() - loaded > 1500) || Date.now() - t0 > 10000) { pre.remove(); return; }
          setTimeout(swap, 30);
        })();
        return con;
      });
    }
    var done = ui.stream_file('jobs/' + id + '/log', Object.assign({ label: 'Job ' + id }, opts));
    var pop = !card && document.querySelector('.tkt-stream-pop');
    return pop ? done.then(function (sock) { followJob(id, pop); return sock; }) : done;
  };
  // a server drawn span.tkt-job-chip with the job's json in data-job becomes the chip
  ui.jobChips = function () { jsonChips('span.tkt-job-chip', 'job', ui.job); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.jobChips); else ui.jobChips();

  // chips that share a parent take the width of the widest of them; a page that changes chips in place can call it itself
  ui.alignChips = function () {
    var groups = new Map();
    document.querySelectorAll('.tkt-wgt').forEach(function (el) {
      var p = el.parentElement;
      if (!p) return;
      if (!groups.has(p)) groups.set(p, []);
      groups.get(p).push(el);
    });
    // siblings share two columns: every left side as wide as the widest, every right side too, so labels and marks line up
    function column(parts) {
      parts = parts.filter(Boolean);
      parts.forEach(function (p) { p.style.width = ''; });
      if (parts.length < 2) return;
      var w = Math.max.apply(null, parts.map(function (p) { return p.getBoundingClientRect().width; }));
      parts.forEach(function (p) { p.style.width = Math.ceil(w) + 'px'; });
    }
    groups.forEach(function (els) {
      var pick = function (sel) { return els.map(function (el) { return el.querySelector(':scope > ' + sel); }); };
      els.forEach(function (el) { el.style.width = ''; });
      if (els.length < 2) { column(pick('.tkt-wgt-lhs')); column(pick('.tkt-wgt-rhs')); return; }
      column(pick('.tkt-wgt-lhs'));
      column(pick('.tkt-wgt-rhs'));
      column(els);
    });
  };
  // chips come and go as pages build them; the observer runs before the next paint, so they never show unaligned
  function watchChips() {
    ui.alignChips();
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var t = list[i].target;
        if (t.nodeType === 1 && (t.closest('.tkt-wgt') || t.querySelector('.tkt-wgt'))) { ui.alignChips(); return; }
      }
    }).observe(document.body, { childList: true, subtree: true });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(ui.alignChips);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchChips); else watchChips();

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
  // a submenu's right side, where the related plugins go, made when the submenu has none
  function submenuRight(m) {
    var right = m.querySelector(':scope > .tkt-submenu-rhs');
    if (!right) { right = document.createElement('span'); right.className = 'tkt-submenu-rhs'; m.append(right); }
    return right;
  }
  // a divider stands between what the page drew and the entries after it, while the right side holds both
  function submenuDivide(right) {
    var old = right.querySelector(':scope > .tkt-submenu-divider'), own = right.querySelectorAll(':scope > .tkt-submenu-own');
    if (old) old.remove();
    var last = own[own.length - 1];
    if (!last || !last.nextElementSibling) return;
    var d = document.createElement('span');
    d.className = 'tkt-submenu-divider';
    d.setAttribute('aria-hidden', 'true');
    last.after(d);
  }
  // the page's own submenu: lhs replaces its left side, led by a label when one is given, and rhs adds to its right side
  ui.submenu = function (sides) {
    ui.hoistSubmenu();
    var c = document.querySelector('.container > .content');
    var m = document.querySelector('.container > .submenu') || (c && c.querySelector('.submenu'));
    if (!m) {
      m = document.createElement('div');
      m.className = 'submenu tkt-submenu-hoisted';
      if (c) c.parentNode.insertBefore(m, c); else document.body.prepend(m);
    }
    if (!sides) return m;
    var right = submenuRight(m);
    if (sides.lhs) {
      var els = [].concat(sides.lhs).map(submenuItem);
      // what the page drew itself leads the right side, and an earlier left side goes
      var own = [].filter.call(m.children, function (n) { return n !== right && !n.classList.contains('tkt-submenu-lhs') && !n.classList.contains('tkt-submenu-more'); });
      own.forEach(function (n) { n.classList.add('tkt-submenu-own'); });
      right.prepend.apply(right, own);
      if (sides.label) {
        var l = document.createElement('label');
        l.className = 'tkt-submenu-preamble';
        l.textContent = sides.label + ':';
        els.unshift(l);
      }
      els.forEach(function (e) { e.classList.add('tkt-submenu-lhs'); });
      m.replaceChildren.apply(m, els.concat([right]));
    }
    if (sides.rhs) right.append.apply(right, [].concat(sides.rhs).map(submenuItem));
    submenuDivide(right);
    m.classList.remove('tkt-bare');
    m.hidden = !m.querySelector('a, button, label');
    ui.fitSubmenu();
    return m;
  };
  // whether a submenu laid out in full runs past one line, by where its shown entries sit
  function submenuWraps(m, right) {
    var tops = [].concat([].slice.call(m.children), [].slice.call(right.children))
      .filter(function (n) { return n !== right && n.getClientRects().length; })
      .map(function (n) { return n.offsetTop; });
    return tops.some(function (t) { return Math.abs(t - tops[0]) > 4; });
  }
  // the submenu's right side folds into a dropdown under a More button only when the whole of it would wrap
  ui.fitSubmenu = function () {
    var m = document.querySelector('.container > .submenu'), right = m && m.querySelector(':scope > .tkt-submenu-rhs');
    if (!m || !right) return;
    var more = m.querySelector(':scope > .tkt-submenu-more'), open = m.classList.contains('tkt-submenu-open');
    m.classList.remove('tkt-submenu-folded', 'tkt-submenu-open');
    if (more) more.hidden = true;
    var wraps = [].some.call(right.children, function (n) { return n.getClientRects().length; }) && submenuWraps(m, right);
    if (!wraps) { if (more) more.remove(); return; }
    if (!more) {
      more = document.createElement('button');
      more.type = 'button';
      more.className = 'label tkt-submenu-more';
      more.title = 'More';
      more.setAttribute('aria-label', 'More');
      more.setAttribute('aria-haspopup', 'menu');
      more.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l0 .01"/><path d="M12 12l0 .01"/><path d="M19 12l0 .01"/></svg>';
      more.addEventListener('click', function () {
        more.setAttribute('aria-expanded', String(m.classList.toggle('tkt-submenu-open')));
      });
    }
    more.hidden = false;
    m.append(more);
    m.classList.add('tkt-submenu-folded');
    m.classList.toggle('tkt-submenu-open', open);
    more.setAttribute('aria-expanded', String(open));
  };
  // an open dropdown closes on a click outside it, on a pick from it, and on Escape
  function submenuShut(e) {
    var m = document.querySelector('.container > .submenu.tkt-submenu-open');
    if (!m || (e.type === 'keydown' && e.key !== 'Escape')) return;
    if (e.type === 'mousedown' && (m.querySelector(':scope > .tkt-submenu-more').contains(e.target) || m.querySelector(':scope > .tkt-submenu-rhs').contains(e.target))) return;
    if (e.type === 'click' && !(e.target.closest && e.target.closest('.tkt-submenu-rhs a, .tkt-submenu-rhs button'))) return;
    m.classList.remove('tkt-submenu-open');
    m.querySelector(':scope > .tkt-submenu-more').setAttribute('aria-expanded', 'false');
  }
  ['mousedown', 'click', 'keydown'].forEach(function (t) { document.addEventListener(t, submenuShut); });
  window.addEventListener('resize', function () { ui.fitSubmenu(); });
  window.addEventListener('load', function () { ui.fitSubmenu(); });
  // marks the submenu entry whose href (or data-tab) matches key as the active one
  ui.submenu.active = function (key) {
    [].forEach.call(ui.submenu().querySelectorAll('a, button'), function (a) {
      a.classList.toggle('tkt-submenu-active', a.getAttribute('href') === key || a.dataset.tab === key);
    });
  };
  // an empty group submenu fills with the other entries of the main-menu group holding this page
  ui.groupSubmenu = function (last) {
    var m = document.querySelector('.submenu.tkt-submenu-group:not([data-built])');
    if (!m) return true;
    var here = null, best = 0;
    document.querySelectorAll('nav.tkt-drop a').forEach(function (a) {
      var h = a.getAttribute('href') || '#', p = /^#/.test(h) ? '' : a.pathname.replace(/\/$/, ''), score = p.length + (a.hash ? 0 : .5);
      if (p && location.pathname.indexOf(p) === 0 && score > best) { here = a; best = score; }
    });
    var others = here ? [].filter.call(here.parentNode.querySelectorAll(':scope > a:not([aria-haspopup])'), function (a) { return a !== here; }) : [];
    if (!here && !last) return false;
    if (!others.length) { m.remove(); return true; }
    others.forEach(function (a) {
      var l = document.createElement('a');
      l.className = 'label tkt-submenu-link'; l.href = a.getAttribute('href'); l.innerHTML = a.innerHTML;
      submenuRight(m).appendChild(l);
    });
    submenuDivide(submenuRight(m));
    m.classList.remove('tkt-bare'); m.setAttribute('data-built', '');
    return true;
  };
  // waits for the skin to build the main menu's groups
  function submenus(tries) {
    if (!ui.groupSubmenu(tries >= 50)) return setTimeout(submenus, 40, tries + 1);
    ui.hoistSubmenu();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { submenus(0); }); else submenus(0);
  window.addEventListener('resize', ui.fitFrames);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.fitFrames); else ui.fitFrames();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.frameLoaders); else ui.frameLoaders();

  // expanding breadcrumbs over a tree of labelled nodes, each with an optional link, go handler and children: one unwrapped line that ends long entries in an ellipsis, unfolding to the full nested list
  ui.crumbs = function (tree, opts) {
    opts = opts || {};
    var auto = opts.compact == null, compact = auto ? 1 : opts.compact;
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
      label.textContent = opts.title || 'Contents:';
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
      if (nav.classList.contains('tkt-crumbs-compact') && li.scrollWidth > li.clientWidth) li.title = li.querySelector('a').textContent; else li.removeAttribute('title');
    });
    // once placed, and left to choose, it stays the line only when that shows every entry whole
    nav.fit = function () {
      if (!auto) return;
      var fits = list.getClientRects().length && [].every.call(list.children, function (li) { return li.scrollWidth <= li.clientWidth; });
      if (!fits) { compact = 0; folded(false); }
    };
    return nav;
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
  // a table of contents for root's headings as expanding breadcrumbs, after its first h1 or at its top; opts: levels, min, title, into, first to lead into rather than end it, improve called with a heading's id from its wand, compact
  ui.toc = function (root, opts) {
    opts = opts || {};
    var levels = opts.levels || 'h2, h3, h4', min = opts.min || 1, used = {};
    if (!root || root.hasAttribute('data-tkt-toc')) return null;
    var hs = [].filter.call(root.querySelectorAll(levels), function (h) { return !h.closest('nav.tkt-crumbs') && h.textContent.trim(); });
    if (hs.length < min) return null;
    var top = Math.min.apply(null, hs.map(function (h) { return +h.tagName[1]; }));
    var tree = [], stack = [{ depth: top, kids: tree }];
    hs.forEach(function (h) {
      if (!h.id) {
        var base = h.textContent.trim().toLowerCase().replace(/[^\w]+/g, '-').replace(/^-|-$/g, '') || 'section', id = base, n = 1;
        while (used[id] || document.getElementById(id)) id = base + '-' + ++n;
        h.id = id;
      }
      used[h.id] = true;
      var depth = +h.tagName[1];
      while (stack.length > 1 && depth < stack[stack.length - 1].depth) stack.pop();
      var cur = stack[stack.length - 1], last = cur.kids[cur.kids.length - 1];
      if (depth > cur.depth && last) { cur = { depth: depth, kids: last.children }; stack.push(cur); }
      // the link scrolls to its own heading, which in a dialog may share its id with one on the page beneath
      cur.kids.push({ label: h.textContent.trim(), href: '#' + encodeURIComponent(h.id), heading: h, children: [], go: function (e) {
        h.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (!root.closest('dialog')) history.replaceState(null, '', e.currentTarget.hash);
      } });
    });
    var nav = ui.crumbs(tree, {
      title: opts.title, compact: opts.compact, className: 'tkt-toc', label: 'Table of contents',
      decorate: opts.improve && function (li, n, a) {
        var w = ui.iconButton('wand', 'Improve section: ' + n.label);
        w.classList.add('tkt-toc-improve');
        w.addEventListener('click', function () { opts.improve(n.heading.id, n.heading); });
        a.after(w);
      }
    });
    var h1 = !opts.into && top > 1 && root.querySelector(':scope > h1');
    if (opts.into) opts.into[opts.first ? 'prepend' : 'append'](nav); else if (h1) h1.after(nav); else root.prepend(nav);
    root.setAttribute('data-tkt-toc', '');
    nav.fit();
    return nav;
  };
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
    var row = [].filter.call(document.querySelectorAll('.tkt-card-fields table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === name + ':'; })[0];
    if (!row || !row.cells[1] || row.hidden) return null;
    var tree = [].map.call(row.cells[1].querySelectorAll('a.tkt-tktitle'), function (a) {
      var line = a.closest('.tkt-subtask') || a, id = (a.getAttribute('href').match(/tktview\/([0-9a-f]+)/) || [])[1] || '';
      return { label: a.textContent.trim(), href: a.getAttribute('href'), line: line, id: line.dataset.tktId || id };
    });
    if (!tree.length) return null;
    if (extend) tree = extend(tree);
    var nav = ui.crumbs(tree, {
      title: (title || name) + ':', compact: 1, className: 'tkt-subtasks', label: title || name,
      decorate: function (li, n, a) {
        // a title's lead is what comes before its first colon, when that is short enough to stand for it
        var cut = n.label.indexOf(': '), lead = cut > 0 && cut <= 40 ? n.label.slice(0, cut) : n.label, mark = n.line.querySelector('.tkt-mark');
        var short = document.createElement('span'), rest = document.createElement('span');
        short.className = 'tkt-subtask-lead'; short.textContent = lead;
        rest.className = 'tkt-subtask-rest'; rest.textContent = n.label.slice(lead.length);
        a.className = 'tkt-tktitle';
        a.replaceChildren(short, rest);
        li.className = 'tkt-subtask tkt-ticket' + (n.icon ? ' tkt-series' : '') + (n.side ? ' tkt-series-side' : '');
        li.dataset.tktId = n.id;
        if (n.icon) { a[n.trail ? 'append' : 'prepend'](n.icon); a.title = n.tip; n.lead = short; }
        if (mark) li.prepend(mark.cloneNode(true));
      }
    });
    row.hidden = true;
    return nav;
  }
  // the card label's series arrows, taken out of it: up marks the parent, prev and next become entries around it, each titled with its ticket once that is fetched
  function seriesAround(card) {
    return function (tree) {
      var ctl = card && card.querySelector('.tkt-card-label > .tkt-card-ctl'), out = tree.slice(), got = [], arrows = {};
      [].slice.call(ctl ? ctl.children : []).forEach(function (e) {
        var m = (e.getAttribute('aria-label') || '').match(/^(?:(First|Last|Prev|Next) in Series|(Up) to parent)$/);
        if (m) { arrows[m[1] || m[2]] = e; e.remove(); }
      });
      if (arrows.Up && out[0]) { out[0].icon = arrows.Up.querySelector('svg'); out[0].tip = 'Parent'; }
      [['Prev', 'unshift'], ['Next', 'push']].forEach(function (p) {
        var a = arrows[p[0]];
        if (!a) return;
        var id = (a.getAttribute('href').match(/tktview\/([0-9a-f]+)/) || [])[1] || '', icon = a.querySelector('svg');
        var n = { label: p[0] + ' in series', href: a.getAttribute('href'), line: a, id: id, icon: icon, tip: p[0] + ' in series', side: true, trail: p[0] === 'Next' };
        out[p[1]](n);
        got.push(n);
      });
      var rpc = window.tkt && window.tkt.rpc, ids = got.map(function (n) { return n.id; }).filter(function (i) { return /^[0-9a-f]+$/.test(i); });
      if (rpc && ids.length) rpc.call('tkt.sql', { query: "select substr(tkt_uuid,1,10) as id, title from ticket where substr(tkt_uuid,1,10) in ('" + ids.join("','") + "')" }).then(function (rows) {
        [].concat(rows || []).forEach(function (r) {
          got.forEach(function (n) {
            if (n.id !== r.id || !n.lead) return;
            n.lead.textContent = r.title;
            n.lead.closest('a').title = n.tip + ': ' + r.title;
          });
        });
      }, function () {});
      return out;
    };
  }
  // the Parent row, with the series arrows from the card's label, becomes the Sequence crumbs at the top of the Details card; Blocked by and Subtasks follow its fields
  ui.ticketSubtasks = function () {
    var table = document.querySelector('.tkt-card-fields table.label-value'), at = table, body = table && table.closest('.tkt-card-body');
    if (!table) return;
    var seq = ticketList('Parent', seriesAround(table.closest('.tkt-card')), 'Sequence');
    if (seq) { seq.classList.add('tkt-sequence'); body.prepend(seq); }
    ['Blocked by', 'Subtasks'].forEach(function (name) {
      var nav = ticketList(name);
      if (!nav) return;
      at.after(nav);
      at = nav;
    });
    if (seq || at !== table) body.hidden = false;
  };
  // a wiki page's markdown gets its contents; a ticket's description gets them in its Details card
  ui.pageToc = function () {
    if (/\/wiki$/.test(location.pathname)) {
      var page = new URLSearchParams(location.search).get('name');
      document.querySelectorAll('.content > .markdown').forEach(function (md) { ui.toc(md, { improve: sectionImprover(page && { kind: 'wiki', id: page }) }); });
    }
    if (!/\/tktview\b/.test(location.pathname)) return;
    ui.ticketSubtasks();
    var md =document.querySelector('.tkt-card-desc .tkt-card-body > .markdown'), fields = document.querySelector('.tkt-card-fields'), into = fields && fields.querySelector(':scope > .tkt-card-body');
    var opts = { levels: 'h1, h2, h3, h4', into: into || undefined, first: true, improve: sectionImprover(fields && { kind: 'ticket', id: fields.getAttribute('data-tkt-id') }) };
    if (md && ui.toc(md, opts) && into) into.hidden = false;
    var seq = into && into.querySelector(':scope > nav.tkt-sequence');
    if (seq) into.prepend(seq);
  };
  // a toc's wand opens this ticket's or wiki page's irc channel on a section, when the session plugin is here
  function sectionImprover(of) {
    var session = window.tkt && window.tkt.session;
    return of && session && session.improveSection ? function (slug) { session.improveSection(of, slug); } : undefined;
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
})();
