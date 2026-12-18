// shared page pieces, loaded on every page, fossil's own and the plugins'
(function () {
  'use strict';
  var ui = window.tktUi = window.tktUi || {};
  var _ = ui._ = ui._ || {};
  function asked() { return _.asked.apply(this, arguments); }
  function dataOf() { return _.dataOf.apply(this, arguments); }
  function figureSource() { return _.figureSource.apply(this, arguments); }
  function longHref() { return _.longHref.apply(this, arguments); }
  function markUrn() { return _.markUrn.apply(this, arguments); }
  function pageUrn() { return _.pageUrn.apply(this, arguments); }
  function ticketHref() { return _.ticketHref.apply(this, arguments); }
  function ticketLinks() { return _.ticketLinks.apply(this, arguments); }
  function urnAction() { return _.urnAction.apply(this, arguments); }
  function wikiHref() { return _.wikiHref.apply(this, arguments); }
  window.tkt = window.tkt || {};
  window.tkt.ui = ui;
  // a link to a plugin's long address, or to fossil's ticket or wiki page, as the short route the hub's ingress serves
  window.tkt.route = function (href) {
    var r = window.TKT_ROUTES, h = String(href || ''), o = location.origin, pre = h.indexOf(o + '/') === 0 ? o : '', p = h.slice(pre.length), m;
    if (!r) return h;
    // a page's id that starts with a subroute's name and has no meta is that subroute's path
    if ((m = /^(?:\/ext\/tkt\/plugin)?(\/[^/?#]+)\/\?id=([^&#]*)(.*)$/.exec(p))) {
      var plugin = Object.keys(r).filter(function (k) { return k.indexOf('/') < 0 && (m[1] === '/' + k || m[1] === r[k]); })[0], id = '';
      try { id = decodeURIComponent(m[2]); } catch (e) {}
      // an id's lines, as #L10-L20, ride in the short address's fragment
      var lines = /#L\d+(?:-L?\d+)?$/i.exec(id), sub = id.split('::')[0], at = plugin && id.indexOf('::') > 0 && r[plugin + '/' + sub];
      if (lines) id = id.slice(0, lines.index);
      if (at) return pre + at + '/' + id.slice(sub.length + 2).split('/').map(encodeURIComponent).join('/') + (m[3].charAt(0) === '&' ? '?' + m[3].slice(1) : m[3]) + (lines ? lines[0] : '');
    }
    if ((m = /^\/ext\/tkt\/plugin\/([^/?#]+\/[^/?#]+)([/?#].*)?$/.exec(p)) && r[m[1]]) return pre + r[m[1]] + (m[2] || '');
    if ((m = /^\/ext\/tkt\/plugin\/([^/?#]+)(.*)$/.exec(p)) && r[m[1]]) return pre + r[m[1]] + m[2];
    if (r.ticket && p.indexOf('/tktview/') === 0) return pre + r.ticket + '/' + p.slice(9);
    if (r.wiki && p.indexOf('/wiki?name=') === 0) return pre + r.wiki + '?id=' + p.slice(11);
    return h;
  };
  // this plugin's web folder, where its icons are served
  var script = document.currentScript, FILES = script ? script.src.replace(/\/ui\.js(\?.*)?$/, '') : '';
  // the site's home, where every urn's address starts
  var HOME = FILES.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');
  if (window.tkt && window.tkt.urn) window.tkt.urn.site = HOME;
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
    if (remembered === '0' || !/\/(plugin\/report\/.|plugin\/ticket\/.|tktview|tktnew|search\b)/.test(location.pathname)) { holds = 0; document.documentElement.classList.remove(WAIT); return; }
    document.documentElement.classList.add(WAIT);
    waitTimer = setTimeout(function () { holds = 1; release(); }, 1500);
    var ready = new Promise(function (ok) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ok); else ok(); });
    Promise.all([ui.rich(), ready]).then(function () { setTimeout(release, 0); });
  })();

  // every pulse on the page, by mode: a one-shot mode plays once and clears itself, a held one stays until turned off
  var PULSES = { breath: 'tkt-pulse', written: 'tkt-section-written', arrive: 'tkt-nav-arrive', agent: 'tkt-agent-focus', aim: 'tkt-agent-aim' };
  var ONE_SHOT = { written: true, arrive: true };
  function pulseTarget(t) { return typeof t === 'string' ? document.getElementById(t) : t; }
  // an element or id pulses in a mode, breath by default, optionally focused first; a held mode is set, cleared or flipped by on
  ui.pulse = function (target, opts) {
    var el = pulseTarget(target);
    if (!el) return false;
    if (opts === null || typeof opts !== 'object') opts = { on: opts };
    var mode = opts.mode || 'breath', cls = PULSES[mode];
    if (opts.focus) ui.focus(el, { smooth: opts.smooth, block: opts.block });
    if (!ONE_SHOT[mode]) return el.classList.toggle(cls, opts.on === undefined ? undefined : !!opts.on);
    el.classList.remove(cls);
    void el.offsetWidth;
    el.classList.add(cls);
    el.addEventListener('animationend', function done(e) {
      if (e.target !== el) return;
      el.removeEventListener('animationend', done);
      el.classList.remove(cls);
    });
    return true;
  };
  // an element or id scrolled into view unless still, and pulsed once when asked: true for arrive, or a mode's name
  ui.focus = function (target, opts) {
    var el = pulseTarget(target);
    if (!el) return null;
    opts = opts || {};
    if (!opts.still) el.scrollIntoView({ behavior: opts.smooth ? 'smooth' : 'auto', block: opts.block || 'start' });
    if (opts.pulse) ui.pulse(el, { mode: opts.pulse === true ? 'arrive' : opts.pulse });
    return el;
  };

  // the page's loading bar along the header's lower edge: every task counted until it ends, its color the most severe tone among them
  var LOADING_TONES = ['', 'info', 'thinking', 'warning', 'danger'], loadingTasks = [], loadingShow = null, loadingEnd = null, loadingFailed = '';
  function loadingDraw() {
    var html = document.documentElement, live = loadingTasks.length, bar = document.querySelector('body > header > .container');
    if (live) {
      clearTimeout(loadingEnd); loadingEnd = null;
      html.classList.remove('tkt-loading-done', 'tkt-loading-fail');
      var tone = 0, sum = 0, known = 0;
      loadingTasks.forEach(function (t) { tone = Math.max(tone, LOADING_TONES.indexOf(t.tone)); if (t.part != null) { sum += t.part; known++; } });
      html.dataset.tktLoadingTone = LOADING_TONES[tone] || 'neutral';
      html.style.setProperty('--tkt-loading-progress', known ? sum / live : 0);
      html.classList.toggle('tkt-loading-pulse', known < live);
      html.setAttribute('aria-busy', 'true');
      if (bar) bar.title = loadingTasks.map(function (t) { return t.label; }).filter(Boolean).join(', ');
      if (!html.classList.contains('tkt-loading') && !loadingShow) loadingShow = setTimeout(function () { loadingShow = null; if (loadingTasks.length) html.classList.add('tkt-loading'); }, 150);
      return;
    }
    clearTimeout(loadingShow); loadingShow = null;
    html.removeAttribute('aria-busy');
    if (!html.classList.contains('tkt-loading') && !loadingFailed) { if (bar) bar.title = ''; return; }
    var failed = loadingFailed;
    loadingFailed = '';
    html.classList.remove('tkt-loading-pulse');
    html.style.setProperty('--tkt-loading-progress', 1);
    html.dataset.tktLoadingTone = failed ? 'danger' : 'success';
    html.classList.add('tkt-loading', failed ? 'tkt-loading-fail' : 'tkt-loading-done');
    if (bar) bar.title = failed;
    loadingEnd = setTimeout(function () { html.classList.remove('tkt-loading', 'tkt-loading-done', 'tkt-loading-fail'); if (bar) bar.title = ''; }, failed ? 2000 : 400);
  }
  // a promise counted on the bar until it settles, a failure flashed red; the promise itself comes back unchanged
  ui.loading = function (promise, o) {
    var t = ui.loading.start(o);
    Promise.resolve(promise).then(function () { t.done(); }, function (e) { t.fail(e && e.message || String(e || '')); });
    return promise;
  };
  // a task held open by hand: progress from 0 to 1, a new tone, and done or fail to end it; a task past its slow time turns to warning
  ui.loading.start = function (o) {
    o = typeof o === 'string' ? { label: o } : o || {};
    var t = { label: o.label || '', tone: o.tone || '', part: null };
    var slow = o.slow === 0 ? null : setTimeout(function () { if (LOADING_TONES.indexOf(t.tone) < 3) { t.tone = 'warning'; loadingDraw(); } }, o.slow || 4000);
    function end(msg) {
      var i = loadingTasks.indexOf(t);
      if (i < 0) return;
      clearTimeout(slow);
      loadingTasks.splice(i, 1);
      if (msg !== undefined) loadingFailed = loadingFailed || (t.label ? t.label + ': ' : '') + (msg || 'failed');
      loadingDraw();
    }
    loadingTasks.push(t);
    loadingDraw();
    return {
      progress: function (f) { t.part = Math.max(0, Math.min(1, +f || 0)); loadingDraw(); return this; },
      tone: function (name) { t.tone = name || ''; loadingDraw(); return this; },
      done: function () { end(); },
      fail: function (msg) { end(msg || ''); }
    };
  };
  ui.loading.count = function () { return loadingTasks.length; };

  // every request the page makes counts on the loading bar until its headers arrive, unless asked with quiet; a plain read asked again while the same one is out shares it
  if (window.fetch && !window.fetch.tktLoading) {
    var bareFetch = window.fetch, inFlight = {};
    var loudFetch = function (input, init) {
      init = init || {};
      var req = input instanceof Request ? input : null, method = (init.method || (req && req.method) || 'GET').toUpperCase();
      var url = new URL(req ? req.url : String(input), location.href);
      if (init.quiet) { init = Object.assign({}, init); delete init.quiet; return bareFetch.call(window, input, init); }
      var key = method === 'GET' && !req && !init.body && !init.signal && init.cache !== 'no-store'
        ? url.href + '\n' + JSON.stringify(init.headers || {}) + '\n' + (init.credentials || '') : null;
      if (key && inFlight[key]) return inFlight[key].then(function (r) { return r.clone(); });
      var asked = ui.loading(bareFetch.call(window, input, init), { label: url.pathname.replace(/^\/ext\/tkt\/plugin\//, '') });
      if (!key) return asked;
      inFlight[key] = asked;
      var gone = function () { delete inFlight[key]; };
      asked.then(gone, gone);
      return asked.then(function (r) { return r.clone(); });
    };
    loudFetch.tktLoading = true;
    window.fetch = loudFetch;
  }

  // the site logo turns to its pulsing thinking icon while any caller holds it, by its own name or object or the page's with none given; false lets go, no argument flips; the loading bar thinks with it
  var thinkingTask = null, thinkingHolds = new Set();
  ui.thinking = function (on, who) {
    var title = document.getElementById('page-title');
    if (who == null) who = 'page';
    if (on === undefined ? !thinkingHolds.has(who) : on) thinkingHolds.add(who); else thinkingHolds.delete(who);
    var now = thinkingHolds.size > 0;
    // asked again for the state it is already in, the logo's loop runs on undisturbed
    if (now === !!thinkingTask) return now;
    if (now && !thinkingTask) thinkingTask = ui.loading.start({ label: 'thinking', tone: 'thinking', slow: 0 });
    if (!now && thinkingTask) { thinkingTask.done(); thinkingTask = null; }
    if (!title) return now;
    title.classList.toggle('tkt-thinking', now);
    var mark = title.querySelector('.tkt-logo-icon-think') || title.querySelector('.tkt-logo-icon');
    if (mark) {
      // a ui icon logo thinks by looping in the warm color, and rests on its still when done
      if (now) { mark.dataset.color = mark.style.color; mark.style.color = 'var(--tkt-thinking-warm)'; mark.loop(); }
      else if ('color' in mark.dataset) { mark.style.color = mark.dataset.color; delete mark.dataset.color; mark.stop(); }
      return now;
    }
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
      if (!el.hidden) panelFill(el);
    });
    card.dispatchEvent(new CustomEvent('tkt-tab', { bubbles: true, detail: { tab: now } }));
    return now;
  };
  // a panel that names a page in data-src stays empty until first shown, then takes that page's card body and has its chips built
  function panelFill(panel) {
    var src = panel.dataset && panel.dataset.src;
    if (!src || panel.dataset.loaded) return;
    panel.dataset.loaded = 'loading';
    panel.setAttribute('aria-busy', 'true');
    panel.innerHTML = '<p class="tkt-card-meta">Loading…</p>';
    // a stalled fetch gives up, so the panel says so and a later click on its tab tries again
    var stop = new AbortController(), late = setTimeout(function () { stop.abort(); }, 30000);
    fetch(src, { credentials: 'same-origin', cache: 'no-store', signal: stop.signal })
      .then(function (r) { if (!r.ok) throw new Error(r.statusText); return r.text(); })
      .then(function (text) {
        var body = new DOMParser().parseFromString(text, 'text/html').querySelector('.tkt-card .tkt-card-body');
        if (!body) throw new Error('no card');
        panel.replaceChildren.apply(panel, [].slice.call(document.importNode(body, true).childNodes));
        panel.dataset.loaded = 'done';
        ['services', 'engines', 'plugins', 'pluginChips', 'botChips', 'agentChips', 'modelChips', 'ticketChips', 'jobChips', 'wikiChips', 'forumChips', 'srcChips'].forEach(function (n) { if (ui[n]) ui[n](); });
        panel.dispatchEvent(new CustomEvent('tkt-panel', { bubbles: true, detail: { tab: panel.dataset.tab } }));
      })
      .catch(function () {
        var p = document.createElement('p'), a = document.createElement('a');
        delete panel.dataset.loaded;
        p.className = 'tkt-card-meta';
        a.href = src;
        a.textContent = 'open its page';
        p.append('This tab did not load: ', a);
        panel.replaceChildren(p);
      })
      .then(function () { clearTimeout(late); panel.removeAttribute('aria-busy'); });
  }
  ui.panelFill = panelFill;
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
  function tabsReady() { tabFromHash(); fitAll(); [].forEach.call(document.querySelectorAll('.tkt-tab-panel[data-src]:not([hidden])'), panelFill); }
  window.addEventListener('hashchange', tabFromHash);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', tabsReady); else tabsReady();

  // a logo naming groups gathers those main-menu entries into its own dropdown, in its order, and again as late entries appear
  function logoMenu() {
    var wrap = document.querySelector('header .logo .tkt-logo-wrap[data-tkt-logo-group]'), ul = document.querySelector('.mainmenu ul.tkt-grouped');
    if (!wrap || !ul) return;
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
        row.href = window.tkt.route(src.getAttribute('href')); row.innerHTML = src.innerHTML;
        // a tooltip that leads with the entry's own name is its tooltip here too, and the row reads that name
        var aria = src.getAttribute('aria-label') || '';
        text.textContent = aria.indexOf(k + ':') === 0 ? k : aria || src.textContent; row.appendChild(text);
        if (aria) row.title = aria;
        place(row, k); li.remove();
      });
    });
    // a divider shows only between two sections that have entries
    var prev = null;
    [].forEach.call(nav.children, function (c) {
      if (c.tagName !== 'HR') { prev = c; return; }
      c.hidden = !prev || prev.tagName === 'HR';
      if (!c.hidden) prev = c;
    });
    if (prev && prev.tagName === 'HR') prev.hidden = true;
    document.documentElement.classList.add('tkt-logo-menu-set');
    if (built || !nav.querySelector(':scope > :not(hr)')) return;
    b.setAttribute('aria-haspopup', 'true'); b.setAttribute('aria-expanded', 'false');
    wrap.appendChild(nav);
    function show(on) { nav.style.display = on ? 'block' : ''; b.setAttribute('aria-expanded', on ? 'true' : 'false'); }
    b.addEventListener('click', function (e) { e.preventDefault(); show(nav.style.display !== 'block'); });
    document.addEventListener('click', function (e) { if (!wrap.contains(e.target)) show(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') show(false); });
  }
  // a logo that names a ui icon shows it in place of its mask, played once on load and again on hover
  function logoIcon() {
    var logo = document.querySelector('header .logo .tkt-logo[data-tkt-logo-icon]');
    if (!logo || logo.querySelector('.tkt-ui-icon')) return;
    var o = JSON.parse(logo.getAttribute('data-tkt-logo-icon')), name = o.name, think = o.thinking;
    delete o.name;
    delete o.thinking;
    var mark = ui.icon(name, o);
    mark.classList.add('tkt-logo-icon');
    mark.stop();
    logo.classList.add('tkt-logo-ui');
    logo.append(mark);
    // a thinking icon of its own stands in for the logo while it thinks, laid over it from the same corner
    if (think) {
      var alt = ui.icon(think.name, Object.assign({}, o, think));
      alt.classList.add('tkt-logo-icon', 'tkt-logo-icon-think');
      alt.stop();
      logo.append(alt);
    }
    // the title lit in step with a play, brightest at its middle, where the swell passes under it
    var title = document.querySelector('header .logo h1#page-title a.tkt-home');
    // the title raised by half its descender, so a code like epi sits by its ink where tkt does
    if (title) document.fonts.ready.then(function () {
      var pen = document.createElement('canvas').getContext('2d');
      pen.font = getComputedStyle(title).font;
      var drop = Math.max(0, pen.measureText(title.textContent).actualBoundingBoxDescent);
      title.style.setProperty('--tkt-home-lift', (drop / 2).toFixed(1) + 'px');
    });
    function play() {
      mark.play();
      if (title) mark.duration().then(function (ms) {
        title.style.setProperty('--tkt-logo-pass', ms + 'ms');
        title.classList.remove('tkt-logo-passing');
        void title.offsetWidth;
        title.classList.add('tkt-logo-passing');
      });
    }
    if (title) title.addEventListener('animationend', function () { title.classList.remove('tkt-logo-passing'); });
    play();
    logo.addEventListener('mouseenter', function () { if (!logo.closest('.tkt-thinking')) play(); });
  }
  setTimeout(logoIcon);
  document.addEventListener('DOMContentLoaded', logoIcon);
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

  // a draggable tree of bars, grip as handle, urn chip as lhs, and with opts.body a fold on frhs that opens what it gives below the bar; opts.onMove gets a move's parent, its new order, and the id of a node that changed parent; opts.maxDepth bounds how deep a drop may go
  var DTREE = { row: 30, gap: 3, indent: 22 };
  var FOLD_UP = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6 -6l6 6"/></svg>';
  ui.dtree = function (into, tree, opts) {
    opts = opts || {};
    var mount = document.createElement('div'), root = null, bars = {}, open = {}, redraw = function () {}, reset = function () {}, ref = window.tkt && window.tkt.ref, width = Math.max(240, into.clientWidth - 4);
    mount.className = 'tkt-dtree';
    into.append(mount);
    function rowH(node) { return DTREE.row + (open[node.id] || 0); }
    // a node's body opened below its bar, measured at the width it will have, or closed again
    function fold(node, btn) {
      var item = bars[node.id], had = item.querySelector(':scope > .tkt-dtree-box');
      if (had) {
        had.remove();
        delete open[node.id];
      } else {
        var box = document.createElement('div'), content = opts.body(node, function resize() {
          var h = box.offsetHeight + DTREE.gap;
          if (!box.isConnected || open[node.id] === h) return;
          open[node.id] = h;
          redraw();
        });
        box.className = 'tkt-dtree-box';
        box.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
        if (content) box.append(content);
        item.style.width = (width - (node.depth || 0) * DTREE.indent) + 'px';
        item.append(box);
        into.append(item);
        open[node.id] = box.offsetHeight + DTREE.gap;
      }
      btn.setAttribute('aria-expanded', String(!had));
      btn.title = (had ? 'Expand' : 'Collapse') + ': Section';
      item.classList.toggle('tkt-dtree-open', !had);
      redraw();
    }
    function bar(node) {
      if (bars[node.id]) return bars[node.id];
      var item = document.createElement('div'), el = document.createElement('div'), b = ui.bar(el), grip = document.createElement('span');
      item.className = 'tkt-dtree-item';
      item.append(el);
      el.className = 'tkt-pill tkt-dtree-row';
      grip.className = 'tkt-dtree-grip';
      grip.title = 'Drag to move';
      grip.innerHTML = '<svg viewBox="0 0 8 14" width="8" height="14" fill="currentColor" aria-hidden="true">' + [0, 1, 2].map(function (r) { return [0, 1].map(function (c) { return '<circle cx="' + (1.5 + c * 5) + '" cy="' + (2 + r * 5) + '" r="1.3"/>'; }).join(''); }).join('') + '</svg>';
      var chip = node.urn && ref ? ref.chip(node.urn, null, { clip: true }) : document.createTextNode(node.label || node.id);
      if (chip.classList) chip.classList.add('tkt-locbar', 'tkt-dtree-chip');
      b.put('handle', grip).put('lhs', chip);
      if (opts.lhs) b.put('lhs', opts.lhs(node));
      if (opts.rhs) b.put('rhs', opts.rhs(node));
      if (opts.body) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'tkt-subcard-fold tkt-dtree-fold';
        btn.innerHTML = FOLD_UP;
        btn.title = 'Expand: Section';
        btn.setAttribute('aria-expanded', 'false');
        btn.addEventListener('click', function (e) { e.preventDefault(); fold(node, btn); });
        b.put('frhs', btn);
      }
      // only the grip starts a drag; the rest of the row and its body keep their own clicks
      [b.lhs, b.rhs, b.frhs].forEach(function (part) { part.addEventListener('pointerdown', function (e) { e.stopPropagation(); }); });
      return (bars[node.id] = item);
    }
    function height(node) { return node.children.reduce(function (h, c) { return h + DTREE.gap + rowH(c) + height(c); }, 0); }
    function find(node, id, parent) {
      if (node.id === id) return { node: node, parent: parent };
      for (var i = 0; i < node.children.length; i++) { var f = find(node.children[i], id, node); if (f) return f; }
      return null;
    }
    function rebuild(node, parentId, children) {
      return Object.assign({}, node, { children: node.id === parentId ? children : node.children.map(function (c) { return rebuild(c, parentId, children); }) });
    }
    function depth(node, n) { return Object.assign({}, node, { depth: n, children: node.children.map(function (c) { return depth(c, n + 1); }) }); }
    function tall(node) { return 1 + node.children.reduce(function (m, c) { return Math.max(m, tall(c)); }, 0); }
    function without(node, id) { return Object.assign({}, node, { children: node.children.filter(function (c) { return c.id !== id; }).map(function (c) { return without(c, id); }) }); }
    // every place the node may go: each slot under each other node, its own subtree aside, within opts.maxDepth
    function placements(state, id) {
      var moved = find(state, id).node, rest = without(state, id), out = [], deep = tall(moved);
      (function walk(p) {
        if (opts.maxDepth == null || p.depth + deep < opts.maxDepth) {
          for (var j = 0; j <= p.children.length; j++) {
            var next = p.children.slice();
            next.splice(j, 0, moved);
            out.push(depth(rebuild(rest, p.id, next), -1));
          }
        }
        p.children.forEach(walk);
      })(rest);
      return out;
    }
    function parents(node, out) { node.children.forEach(function (c) { out[c.id] = node.id; parents(c, out); }); return out; }
    function changed(was, now) {
      var a = was.children.map(function (c) { return c.id; }), b = now.children.map(function (c) { return c.id; });
      if (a.join('\n') !== b.join('\n')) return { parent: now.id, order: b };
      for (var i = 0; i < now.children.length; i++) {
        var w = find(was, now.children[i].id), got = w && changed(w.node, now.children[i]);
        if (got) return got;
      }
      return null;
    }
    var ready = ui.react().then(function (TR) {
      return ui.script(FILES.replace(/[^/]+$/, 'kanban/vendor/dragology/dragology.js')).then(function () { return TR; });
    }).then(function (TR) {
      var R = TR.React, D = window.Dragology, html = TR.html;
      // dragology takes html inside a foreignObject only from a component
      function Row(p) {
        return html`<div ref=${function (el) {
          if (!el) return;
          var item = bar(p.node);
          item.firstChild.classList.toggle('tkt-dtree-hot', !!p.hot);
          item.style.width = '';
          if (el.firstChild !== item) el.replaceChildren(item);
        }} />`;
      }
      function draw(node, top, dragged, d, isRoot) {
        var indent = isRoot ? 0 : DTREE.indent, y = isRoot ? 0 : rowH(node), kids = [], hot = node.id === dragged;
        node.children.forEach(function (c) {
          y += DTREE.gap;
          var r = draw(c, top, dragged, d, false);
          kids.push({ elem: r.elem, y: y, id: c.id });
          y += r.h;
        });
        var w = width - (node.depth || 0) * DTREE.indent;
        var lines = !isRoot && kids.length ? html`<g id=${'dt-l-' + node.id}>
          <line x1=${DTREE.indent / 2} y1=${rowH(node)} x2=${DTREE.indent / 2} y2=${kids[kids.length - 1].y + DTREE.row / 2} stroke="currentColor" stroke-opacity="0.25" />
          ${kids.map(function (k) { return html`<line id=${'dt-l-' + node.id + '-' + k.id} x1=${DTREE.indent / 2} y1=${k.y + DTREE.row / 2} x2=${DTREE.indent - 2} y2=${k.y + DTREE.row / 2} stroke="currentColor" stroke-opacity="0.25" />`; })}
        </g>` : null;
        var row = !isRoot && html`<foreignObject class="tkt-dtree-fo" width=${w} height=${rowH(node)}><${Row} node=${node} hot=${hot} /></foreignObject>`;
        return {
          h: y,
          elem: html`<g id=${'dt-' + (node.id || 'root')} dragologyZIndex=${hot ? 1 : 0}
              dragologyOnDrag=${isRoot ? undefined : function () { return d.closest(placements(top, node.id)).withFloating(); }}>
            ${row}${lines}
            ${kids.map(function (k) { return html`<g id=${'dt-p-' + k.id} transform=${D.translate(indent, k.y)}>${k.elem}</g>`; })}
          </g>`
        };
      }
      function draggable(p) { return draw(p.state, p.state, (p.draggedId || '').replace(/^dt-/, ''), p.d, true).elem; }
      // the tree's state lives here, so a drop and an opened or closed body each draw it afresh
      function Tree() {
        var s = R.useState(function () { return depth(tree, -1); }), state = s[0], setState = s[1];
        redraw = function () { setState(function (now) { return Object.assign({}, now); }); };
        reset = function (t) { bars = {}; open = {}; setState(depth(t, -1)); };
        return R.createElement(D.DraggableRenderer, {
          draggable: draggable, state: state, width: width, height: height(state) + DTREE.row,
          onDropState: function (next) {
            var was = parents(state, {}), now = parents(next, {}), id = Object.keys(now).find(function (k) { return was[k] !== now[k]; });
            var c = id != null ? { parent: now[id], order: find(next, now[id]).node.children.map(function (k) { return k.id; }), moved: id } : changed(state, next);
            setState(next);
            if (c && opts.onMove) opts.onMove(c.parent, c.order, c.moved);
          }
        });
      }
      root = TR.createRoot(mount);
      root.render(R.createElement(Tree));
    });
    function off() {
      ready.then(function () { if (root) root.unmount(); });
      mount.remove();
    }
    // the tree drawn again from a new one, bodies closed, as after a refused save
    off.reset = function (t) { ready.then(function () { reset(t); }); };
    return off;
  };
  // the places a chip may be dropped by its urn, each an element and what it does with the urn; none until a page asks for one
  var urnDrops = [];
  // el takes a urn chip dropped on it and fn gets the urn; the first call starts the watch for a chip being dragged, ahead of any part of a chip that keeps its presses to itself
  ui.urnDrop = function (el, fn) {
    if (!urnDrops.length) document.addEventListener('pointerdown', urnGrab, true);
    urnDrops = urnDrops.filter(function (d) { return d.el.isConnected; }).concat({ el: el, fn: fn });
  };
  // the press in a same-origin frame, while it is held: its pointer events come to the page at the page's coordinates
  var bridged = null;
  // where a same-origin frame's view sits on the page, through every frame it is nested in
  function pageOffset(win) {
    var o = { left: 0, top: 0 };
    for (var w = win; w && w !== window && w.frameElement; w = w.parent) {
      var r = w.frameElement.getBoundingClientRect();
      o.left += r.left;
      o.top += r.top;
    }
    return o;
  }
  // a same-origin frame's urn chips drag as the page's own do, onto the page's drops
  ui.urnDragFrom = function (doc) {
    var fe = doc.defaultView && doc.defaultView.frameElement;
    if (!fe || doc.tktUrnDragFrom) return;
    doc.tktUrnDragFrom = true;
    function lift(type, e) {
      var r = pageOffset(doc.defaultView);
      return new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: e.pointerId, isPrimary: true, button: e.button, buttons: e.buttons, clientX: e.clientX + r.left, clientY: e.clientY + r.top });
    }
    doc.addEventListener('pointerdown', function (e) {
      if (!urnDrops.length || !urnGrab(e, lift('pointerdown', e))) return;
      bridged = doc;
    }, true);
    ['pointermove', 'pointerup', 'pointercancel'].forEach(function (type) {
      doc.addEventListener(type, function (e) {
        if (bridged !== doc) return;
        if (type !== 'pointermove') bridged = null;
        document.dispatchEvent(lift(type, e));
      }, true);
    });
    ['dragstart', 'selectstart'].forEach(function (type) {
      doc.addEventListener(type, function (e) { if (bridged === doc) e.preventDefault(); }, true);
    });
  };
  // a press on a urn chip that then moves is a drag of it; the browser's own drag of its link and its selecting are held off meanwhile; a press in a frame comes with its place on the page
  function urnGrab(e, page) {
    var chip = e.button === 0 && e.target.closest && e.target.closest('.tkt-wgt[data-urn], .tkt-ref[data-urn], .tkt-ref-chip[data-urn], .tkt-role-chip[data-urn]');
    if (!chip || e.target.closest('input, select, textarea, [contenteditable], .tkt-urn-drag')) return false;
    var p = page || e;
    function held(d) { d.preventDefault(); }
    function stop() {
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerup', stop);
      document.removeEventListener('dragstart', held);
      document.removeEventListener('selectstart', held);
    }
    function move(m) {
      if (Math.hypot(m.clientX - p.clientX, m.clientY - p.clientY) < 6) return;
      stop();
      urnDrag(chip, p, m);
    }
    document.addEventListener('pointermove', move);
    document.addEventListener('pointerup', stop);
    document.addEventListener('dragstart', held);
    document.addEventListener('selectstart', held);
    return true;
  }
  // the chip lifted into a dragology layer over the page, loaded on the first drag, and the press handed to it: it floats with the pointer, lands on the drop it is let go near, else goes home
  function urnDrag(chip, down, at) {
    var drops = urnDrops.filter(function (d) { return d.el.isConnected && d.el.getClientRects().length; }), urn = chip.getAttribute('data-urn');
    if (!drops.length) return;
    // a chip in a frame has its home on the page where the frame shows it
    var box = chip.getBoundingClientRect(), off = pageOffset(chip.ownerDocument.defaultView);
    var mount = document.createElement('div'), home = { left: box.left + off.left, top: box.top + off.top, width: box.width, height: box.height }, root = null, pressed = true, taken = false, timer = 0;
    function held(d) { d.preventDefault(); }
    function track(m) { at = m; }
    // the layer goes after a wait that lets the chip land; a later call sets the wait again
    function end(wait) {
      document.removeEventListener('pointermove', track);
      document.removeEventListener('selectstart', held);
      document.removeEventListener('dragstart', held);
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (root) root.unmount();
        root = null;
        mount.remove();
        chip.classList.remove('tkt-urn-dragging');
      }, wait);
    }
    var ghost = chip.cloneNode(true);
    mount.className = 'tkt-urn-drag';
    document.body.append(mount);
    chip.classList.add('tkt-urn-dragging');
    document.addEventListener('pointermove', track);
    document.addEventListener('selectstart', held);
    document.addEventListener('dragstart', held);
    // a release the layer never saw, as one before it loaded, still ends the drag
    function released(e) {
      document.removeEventListener('pointerup', released);
      document.removeEventListener('pointercancel', released);
      pressed = false;
      end(taken ? 900 : 0);
      // let go before the layer took the press, the chip still drops where the pointer is
      var on = !taken && e.type === 'pointerup' && drops.filter(function (d) {
        var r = d.el.getBoundingClientRect();
        return e.clientX >= r.left - 12 && e.clientX <= r.right + 12 && e.clientY >= r.top - 12 && e.clientY <= r.bottom + 12;
      })[0];
      if (on) on.fn(urn);
    }
    document.addEventListener('pointerup', released);
    document.addEventListener('pointercancel', released);
    ui.react().then(function (TR) {
      return ui.script(FILES.replace(/[^/]+$/, 'kanban/vendor/dragology/dragology.js')).then(function () { return TR; });
    }).then(function (TR) {
      if (!pressed) return;
      var R = TR.React, D = window.Dragology, html = TR.html, look = chip.ownerDocument.defaultView.getComputedStyle(chip.parentNode);
      var rects = drops.map(function (d) { return d.el.getBoundingClientRect(); });
      // dragology takes html inside a foreignObject only from a component
      function Ghost() {
        return html`<div style=${{ font: look.font, color: look.color }} ref=${function (el) { if (el && el.firstChild !== ghost) el.replaceChildren(ghost); }} />`;
      }
      // on a drop the chip lies with the point it was pressed at on the drop's middle, so the pointer over a drop is the chip on it
      function spot(on) {
        var r = rects[on];
        return on == null ? [home.left, home.top] : [r.left + r.width / 2 - (down.clientX - home.left), r.top + r.height / 2 - (down.clientY - home.top)];
      }
      function draggable(p) {
        var xy = spot(p.state.on);
        return html`<g>
          ${rects.map(function (r, i) {
            return html`<rect id=${'urn-drop-' + i} class="tkt-urn-drop" fillOpacity=${p.state.on === i ? 0.18 : 0} strokeOpacity=${p.state.on === i ? 1 : 0.45} transform=${D.translate(r.left - 4, r.top - 4)} width=${r.width + 8} height=${r.height + 8} rx="6" />`;
          })}
          <g id="urn-chip" dragologyZIndex="/1" transform=${D.translate(xy[0], xy[1])}
              dragologyOnDrag=${function () { return p.d.closest(rects.map(function (r, i) { return { on: i }; })).whenFar({ on: null }).withFloating(); }}>
            <foreignObject class="tkt-urn-drag-fo" width=${home.width} height=${home.height}><${Ghost} /></foreignObject>
          </g>
        </g>`;
      }
      root = TR.createRoot(mount);
      root.render(R.createElement(D.DraggableRenderer, {
        draggable: draggable, initialState: { on: null }, width: innerWidth, height: innerHeight, dragThreshold: 0,
        onDragStatus: function (s) {
          if (s.type !== 'dragging' || taken) return;
          taken = true;
          setTimeout(function () { if (pressed) document.dispatchEvent(ev('pointermove', at)); }, 0);
        },
        onDropState: function (s) {
          end(350);
          if (s.on != null) drops[s.on].fn(urn);
        }
      }));
      function ev(type, m) { return new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: down.pointerId, isPrimary: true, button: 0, buttons: 1, clientX: m.clientX, clientY: m.clientY }); }
      // the press that began on the page is given to the lifted chip, again until the layer has taken it, then the pointer's latest place
      var tries = 0;
      (function hand() {
        if (taken || !pressed || tries++ > 40) return;
        if (ghost.isConnected) ghost.dispatchEvent(ev('pointerdown', down));
        setTimeout(hand, 50);
      })();
    }, function (e) {
      end(0);
      ui.toast('Drag: ' + e.message, 'warning');
    });
  }
  // a markdown body's sections, from ui.md, bound to the tracker: a drop or an edit saved through rpc, and a refused one draws the body again as the tracker has it, then rejects
  var MD_KEEP = '.tkt-dtree-layer, nav.tkt-crumbs';
  // a body's children made again from src, else from the body in doc that holds its first heading; the draggers' own nodes kept where they were
  function redrawBody(md, doc, src) {
    var first = !src && ui.md.heads(md)[0];
    src = src || (first && [].find.call(doc.querySelectorAll('.markdown'), function (m) { return m.querySelector('[id="' + CSS.escape(first.id) + '"]'); }));
    if (!src) return false;
    var nodes = [].slice.call(src.childNodes);
    if (!md.querySelector(':scope > h1') && src.firstElementChild && src.firstElementChild.tagName === 'H1') nodes.splice(nodes.indexOf(src.firstElementChild), 1);
    var kept = [].filter.call(md.children, function (n) { return n.matches(MD_KEEP); }).map(function (n) { var p = n.previousElementSibling; return { n: n, h1: !!p && p.tagName === 'H1' }; });
    [].slice.call(md.childNodes).forEach(function (n) { if (!(n.nodeType === 1 && n.matches(MD_KEEP))) n.remove(); });
    nodes.forEach(function (n) { md.append(document.importNode(n, true)); });
    kept.forEach(function (k) { var h1 = k.h1 && md.querySelector(':scope > h1'); if (h1) h1.after(k.n); });
    return true;
  }
  // parts of the page drawn again as the server now renders it, then made up as at load: each body, an element or a selector's matches in turn, keeps its element, and cards come and go by id; false when a body has no match
  ui.redraw = function (bodies, cards, url) {
    return fetch(url || location.href, { cache: 'no-store', credentials: 'same-origin' }).then(function (r) { return r.text(); }).then(function (t) {
      var doc = new DOMParser().parseFromString(t, 'text/html'), here = function (n) { return !n.closest('dialog'); }, mds = [];
      var ok = bodies.every(function (b) {
        var live = typeof b === 'string' ? [].filter.call(document.querySelectorAll(b), here) : [b], all = typeof b === 'string' ? doc.querySelectorAll(b) : [];
        mds = mds.concat(live);
        return (b === live[0] || all.length === live.length) && live.every(function (md, i) { return redrawBody(md, doc, all[i]); });
      });
      if (!ok) return false;
      [].filter.call(cards ? document.querySelectorAll(cards) : [], here).forEach(function (c) { if (c.id && !doc.getElementById(c.id)) c.remove(); });
      var made = [].filter.call(cards ? doc.querySelectorAll(cards) : [], function (c) { return c.id && !document.getElementById(c.id); }).map(function (c) {
        var last = [].filter.call(document.querySelectorAll('.tkt-card.tkt-card-rsrc, ' + cards), here).pop();
        return last && last.insertAdjacentElement('afterend', document.adoptNode(c));
      }).filter(Boolean);
      [ui.urnMenus, ui.mdTables, ui.mdCodes, ui.mdLists, ui.mdImages, ui.commentAuthors, ui.cardIcons, ui.permalinks, ui.commentChips, ui.cardActions, ui.agoTimes, ui.ticketChips, ui.wikiChips].forEach(function (dress) { dress(); });
      mds.concat(made).forEach(function (root) {
        if (window.tktMermaid) window.tktMermaid(root);
        if (window.Prism && window.Prism.highlightAllUnder) window.Prism.highlightAllUnder(root);
      });
      mds.forEach(function (md) { md.dispatchEvent(new CustomEvent('tkt-redrawn', { bubbles: true })); });
      return true;
    });
  };
  function mdSections(md, urn) {
    var rpc = window.tkt.rpc, top = ui.md.top(md);
    function tree() { return ui.md.tree(md); }
    function resync() { return ui.redraw([md], null, md.getAttribute('data-tkt-page')); }
    // a change saved as one shift of the moved section, run as the page's move action
    function change(c) {
      var s = ui.md.shift(md, c), U = window.tkt.urn.Urn, page = window.tkt.urn.parse(urn);
      if (!s) return Promise.resolve(null);
      var run = urnAction(new U(page.kind, page.id, null, { at: s.at }), 'move', { to: String(new U(page.kind, page.id, null, s.where)) });
      return rpc.call('ui.run', { urn: run }, { success: 'Section moved', error: 'Could not move the section' }).then(resync, function (e) { return resync().then(function () { throw e; }); });
    }
    // a section's markdown by its urn, from a tree node or a heading chip, read and saved through the ui.section rpc
    function urnOf(x) { return x.urn || x.getAttribute('data-urn'); }
    function read(x) {
      return rpc ? rpc.call('ui.section', { urn: urnOf(x) }, { error: 'Could not read the section' }).then(function (r) { return r.text; }) : Promise.reject(new Error('no rpc'));
    }
    function write(x, text) {
      return rpc.call('ui.section', { urn: urnOf(x), text: text }, { success: 'Section saved', error: 'Could not save the section' }).then(resync);
    }
    // a tree node's buttons: its heading's Structure menu items, each passing its click to that item as the body now has it, found again after a redraw by its label
    function acts(node) {
      var out = document.createElement('span');
      function items() {
        var h = md.querySelector(':scope > [id="' + CSS.escape(node.id) + '"]');
        return h ? [].slice.call(h.querySelectorAll('.tkt-urn-actions-structure > *')) : [];
      }
      function labelOf(item) { return item.title || item.textContent.trim(); }
      out.className = 'tkt-dtree-acts';
      items().forEach(function (item) {
        var label = labelOf(item), icon = item.querySelector('.tkt-ui-icon, img'), btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'tkt-ui-iconbtn tkt-dtree-act';
        btn.title = label;
        btn.setAttribute('aria-label', label);
        if (icon) btn.append(icon.cloneNode(true));
        btn.addEventListener('click', function (e) {
          e.preventDefault();
          var now = item.isConnected ? item : items().find(function (i) { return labelOf(i) === label; });
          if (now) now.click(); else ui.toast('That action is no longer on this section', 'warning', 3000);
        });
        out.append(btn);
      });
      return out;
    }
    return { tree: tree, top: top, resync: resync, change: change, move: change, read: read, write: write, acts: acts };
  }
  ui.dtree.markdown = function (md, urn, opts) { return ui.md.outline(md, mdSections(md, urn), opts); };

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
      fetch(url, { credentials: 'same-origin', cache: 'no-store', quiet: true, headers: { Accept: 'application/json' } })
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

  // a masked span in the text color; options (plugin, size, aspect, color, tone, glow, shade, breathe, delay) wrap it to carry effects
  ui.icon = function (name, plugin) {
    var o = plugin && typeof plugin === 'object' ? plugin : { plugin: plugin };
    var mask = document.createElement('span'), dir = FILES.replace('/ext/tkt/plugin/', '/uv/plugin/');
    if (o.plugin) dir = dir.replace(/[^/]+$/, encodeURIComponent(o.plugin));
    mask.className = 'tkt-ui-icon';
    mask.setAttribute('aria-hidden', 'true');
    mask.style.setProperty('--tkt-icon', 'url("' + dir + '/icons/' + name + '.svg")');
    if (o.size) mask.style.width = mask.style.height = o.size + 'px';
    if (o.size && o.aspect) mask.style.width = o.size * o.aspect + 'px';
    // a glow may name several, such as a level with hover
    var glows = String(o.glow || '').split(/\s+/).filter(Boolean).map(function (g) { return 'tkt-glow-' + g; });
    // a shade may name both, pencil and shade
    var shades = String(o.shade || '').split(/\s+/).filter(Boolean).map(function (s) { return 'tkt-' + s; });
    var cls = [o.tone && 'tkt-tone-' + o.tone, o.breathe && 'tkt-lamp'].concat(shades, glows).filter(Boolean);
    var el = mask;
    if (cls.length || o.color) {
      el = document.createElement('span');
      el.className = cls.join(' ');
      el.style.display = 'inline-flex';
      el.style.color = o.color || (o.tone ? 'var(--tkt-accent)' : '');
      if (o.delay) el.style.animationDelay = o.delay;
      if (o.color || o.tone) mask.style.color = 'inherit';
      el.append(mask);
    }
    // fit: the layout keeps only that many pixels, and the rest of the icon draws over its neighbors
    if (o.fit && o.size > o.fit) { el.style.margin = -(o.size - o.fit) / 2 + 'px'; el.style.position = 'relative'; el.style.zIndex = 1; }
    iconMotion(el, mask, dir, name);
    // disabled: dimmed, at rest on its still, with no glow and nothing played on hover
    el.disable = function (on) { el.classList.toggle('tkt-ui-icon-off', on !== false); if (on !== false && el.stop) el.stop(); return el; };
    if (o.disabled) el.disable();
    return el;
  };
  // an animated icon is named shape-motion-speed and stops on its still, shape-motion, the frame its loop starts and ends on
  var ICON_SPEEDS = /^(.+-[a-z]+)-(lazy|slow|fast|rapid)$/;
  function iconMotion(el, mask, dir, name) {
    var m = ICON_SPEEDS.exec(name), timer = 0, dur = null;
    if (m) el.classList.add('tkt-ui-icon-anim');
    function show(file, fresh) {
      mask.style.setProperty('--tkt-icon', 'url("' + dir + '/icons/' + file + '.svg' + (fresh ? '?t=' + Date.now() : '') + '")');
    }
    // the icon's animation run once and frozen on its last frame, the still's pose, with its length; read once
    function once() {
      dur = dur || fetch(dir + '/icons/' + name + '.svg').then(function (r) { return r.text(); }).then(function (t) {
        var d = /dur="([\d.]+)s"/.exec(t);
        return { ms: d ? parseFloat(d[1]) * 1000 : 0, svg: t.replace(/repeatCount="indefinite"/g, 'repeatCount="1" fill="freeze"') };
      });
      return dur;
    }
    // the length of one play, in ms, for anything timed to it
    el.duration = function () { return m ? once().then(function (o) { return o.ms; }) : Promise.resolve(0); };
    // a play still waiting on its file gives way to whatever was asked after it
    var asked = 0;
    el.stop = function () { asked++; clearTimeout(timer); if (m) show(m[1]); return el; };
    // a fresh url restarts the loop at its first frame; the browser shares one clock between copies of a url
    el.loop = function () { asked++; clearTimeout(timer); if (m && !el.classList.contains('tkt-ui-icon-off')) show(name, true); return el; };
    el.play = function () {
      if (!m || el.classList.contains('tkt-ui-icon-off')) return Promise.resolve(el);
      var mine = ++asked;
      return once().then(function (o) {
        if (mine !== asked) return el;
        clearTimeout(timer);
        mask.style.setProperty('--tkt-icon', 'url("data:image/svg+xml,' + encodeURIComponent(o.svg + '<!--' + Date.now() + '-->') + '")');
        // the frozen last frame already draws the still, so this swap is unseen and can wait out a late start
        return new Promise(function (done) { timer = setTimeout(function () { el.stop(); done(el); }, o.ms + 600); });
      });
    };
  }
  // a kind's icon, named by its plugin's kinds entry in config, from the icons of the plugin its icon_plugin names, else ui's; drawn blank until the config comes, then filled in place
  var kindIcons = null, kindIconPlugins = {}, kindFileIcons = {}, kindIconsAsk = null, kindIconsWaiting = [];
  // a kind with an icons map names an icon by a file's whole name, else its last extension, else the kind's own
  ui.fileIconName = function (kind, path) {
    var map = kindFileIcons[kind] || {}, name = String(path || '').replace(/\/+$/, '').split('/').pop(), bare = name.replace(/^\.+/, '');
    var ext = bare.lastIndexOf('.') < 0 ? '' : bare.slice(bare.lastIndexOf('.')).toLowerCase();
    return name && (map[name] || ext && map[ext]) || '';
  };
  function kindIconFill(el) {
    var kind = el.dataset.tktKindIcon, known = el.dataset.tktKindPath != null && ui.fileIconName(kind, el.dataset.tktKindPath), name = known || kindIcons && kindIcons[kind];
    // a file whose type has no icon of its own gets its kind's, and its tooltip, where it has one, says so
    if (el.dataset.tktKindPath != null && !known && el.title && !('tktKindUnknown' in el.dataset)) {
      el.dataset.tktKindUnknown = '';
      el.title += ' (unknown type)';
      if (el.hasAttribute('aria-label')) el.setAttribute('aria-label', el.title);
    }
    if (name) el.style.setProperty('--tkt-icon', ui.icon(name, !known && kindIconPlugins[kind]).style.getPropertyValue('--tkt-icon'));
  }
  function kindIconsLoad() {
    if (kindIcons || kindIconsAsk || !(window.tkt && window.tkt.rpc)) return;
    kindIconsAsk = window.tkt.rpc.call('tkt.config', { path: 'plugins' }).then(function (all) {
      kindIcons = {};
      Object.keys(all || {}).forEach(function (p) {
        var ks = all[p] && all[p].kinds;
        if (ks && !Array.isArray(ks)) Object.keys(ks).forEach(function (k) {
          if (ks[k] && ks[k].icon) kindIcons[k] = ks[k].icon;
          if (ks[k] && ks[k].icon_plugin) kindIconPlugins[k] = ks[k].icon_plugin;
          if (ks[k] && ks[k].icons) kindFileIcons[k] = ks[k].icons;
        });
      });
      kindIconsWaiting.splice(0).forEach(kindIconFill);
    }, function () { kindIconsAsk = null; });
  }
  ui.kindIcon = function (kind, path, title) {
    var el = document.createElement('span');
    el.className = 'tkt-ui-icon';
    el.setAttribute('aria-hidden', 'true');
    el.dataset.tktKindIcon = kind;
    if (path != null) el.dataset.tktKindPath = path;
    if (title) { el.title = title; el.setAttribute('aria-label', title); }
    if (kindIcons) kindIconFill(el); else { kindIconsWaiting.push(el); kindIconsLoad(); }
    return el;
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', kindIconsLoad); else setTimeout(kindIconsLoad);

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

  // a lamp for the caller to place, lit while the lists o.lists gives, a selector or a function, flow in newspaper columns rather than as lists; the choice is kept under o.key, and o.on is whether it starts lit
  ui.newspaperToggle = function (o) {
    var lamp = ui.iconButton('columns', 'View: Flow: Newspaper');
    function lists() { return typeof o.lists === 'function' ? o.lists() : document.querySelectorAll(o.lists); }
    function kept() {
      var v = null;
      try { v = o.key && localStorage.getItem(o.key); } catch (e) {}
      return v === null ? !!o.on : v === '1';
    }
    // lists drawn after the lamp was made take its view when this is called again
    lamp.apply = function () {
      var on = kept();
      [].forEach.call(lists(), function (l) { l.classList.toggle('tkt-newspaper', on); });
      lamp.classList.toggle('tkt-on', on);
      lamp.setAttribute('aria-pressed', String(on));
      lamp.title = on ? 'View: Flow: Newspaper' : 'View: Flow: List';
      lamp.setAttribute('aria-label', lamp.title);
      return on;
    };
    lamp.classList.add('tkt-mode-lamp', 'tkt-newspaper-toggle');
    lamp.addEventListener('click', function () {
      try { if (o.key) localStorage.setItem(o.key, kept() ? '0' : '1'); } catch (e) {}
      lamp.apply();
    });
    lamp.apply();
    return lamp;
  };

  // an element as a toolbox over the window: a bar that drags it, with o.title and an x that calls o.shut, and a grip at each corner that sizes it down to o.least; set takes that off the element and puts it back
  ui.toolbox = function (box, o) {
    o = o || {};
    var t = { el: box, bar: document.createElement('div') }, bar = t.bar, least = o.least || [180, 140], grips = [], kept = {};
    // off, the element is as it was before, and the place it was dragged to is kept for the next time it is on
    t.set = function (on) {
      if (on === box.classList.contains('tkt-toolbox')) return;
      box.classList.toggle('tkt-toolbox', on);
      [bar].concat(grips).forEach(function (n) { n.hidden = !on; });
      ['left', 'top', 'width', 'height', 'right', 'bottom'].forEach(function (k) {
        if (!on) kept[k] = box.style[k];
        box.style[k] = on ? kept[k] || '' : '';
      });
    };
    box.classList.add('tkt-toolbox');
    bar.className = 'tkt-toolbox-bar';
    bar.title = 'Drag to move';
    // the title as a handle, an icon then its label, the way the Neighborhood window shows its own
    var title = Object.assign(document.createElement('span'), { className: 'tkt-toolbox-title' }), handle = document.createElement('span'), icon = ui.icon(o.icon || 'picture-in-picture');
    handle.className = 'tkt-bar-handle tkt-toolbox-handle';
    icon.classList.add('tkt-card-icon');
    handle.append(icon, o.title || 'Window');
    title.append(handle);
    bar.append(title);
    t.shut = ui.iconButton('x', o.shutLabel || 'Close');
    t.shut.classList.add('tkt-toolbox-shut');
    t.shut.addEventListener('click', function () { if (o.shut) o.shut(); });
    bar.append(t.shut);
    box.prepend(bar);
    function drag(handle, place) {
      handle.addEventListener('pointerdown', function (e) {
        if (e.target.closest('button, a, select, input, label')) return;
        e.preventDefault();
        handle.setPointerCapture(e.pointerId);
        var r = ui.toolbox.local(box), x0 = e.clientX, y0 = e.clientY;
        function move(p) {
          var b = place(r, p.clientX - x0, p.clientY - y0);
          Object.assign(box.style, { left: b.left + 'px', top: b.top + 'px', width: b.width + 'px', height: b.height + 'px', right: 'auto', bottom: 'auto' });
        }
        function up() {
          handle.removeEventListener('pointermove', move);
          handle.removeEventListener('pointerup', up);
        }
        handle.addEventListener('pointermove', move);
        handle.addEventListener('pointerup', up);
      });
    }
    drag(bar, function (r, dx, dy) {
      var left = Math.max(0, Math.min(r.roomW - r.width, r.left + dx)), top = Math.max(0, Math.min(r.roomH - r.height, r.top + dy));
      return { left: left, top: top, width: r.width, height: r.height };
    });
    grips = ui.grips(box, function (c, r, dx, dy) {
      var north = c[0] === 'n', west = c[1] === 'w';
      var w = Math.max(least[0], r.width + (west ? -dx : dx)), h = Math.max(least[1], r.height + (north ? -dy : dy));
      Object.assign(box.style, { left: (west ? r.right - w : r.left) + 'px', top: (north ? r.bottom - h : r.top) + 'px', width: w + 'px', height: h + 'px', right: 'auto', bottom: 'auto' });
    });
    return t;
  };

  // a box's rect as its left and top are set, by the window or, for one floated within an element, by that element's inside, with the room it has to move in
  ui.toolbox.local = function (box) {
    var r = box.getBoundingClientRect(), p = box.classList.contains('is-within') && box.offsetParent, x = 0, y = 0, w = innerWidth, h = innerHeight;
    if (p) {
      var q = p.getBoundingClientRect();
      x = q.left + p.clientLeft; y = q.top + p.clientTop; w = p.clientWidth; h = p.clientHeight;
    }
    return { left: r.left - x, top: r.top - y, right: r.right - x, bottom: r.bottom - y, width: r.width, height: r.height, roomW: w, roomH: h };
  };

  // the red corner grips on box, each a drag that calls resize with its corner (nw, ne, sw or se), the box's rect when the drag began, and how far the pointer has moved; added again if gone, a list of them
  ui.grips = function (box, resize) {
    var had = [].filter.call(box.children, function (n) { return n.classList.contains('tkt-toolbox-grip'); });
    if (had.length) return had;
    return ['nw', 'ne', 'sw', 'se'].map(function (c) {
      var grip = document.createElement('span');
      grip.className = 'tkt-toolbox-grip is-' + c;
      grip.title = 'Drag to resize';
      grip.addEventListener('pointerdown', function (e) {
        e.preventDefault();
        grip.setPointerCapture(e.pointerId);
        var r = ui.toolbox.local(box), x0 = e.clientX, y0 = e.clientY;
        function move(p) { resize(c, r, p.clientX - x0, p.clientY - y0); }
        function up() {
          grip.removeEventListener('pointermove', move);
          grip.removeEventListener('pointerup', up);
        }
        grip.addEventListener('pointermove', move);
        grip.addEventListener('pointerup', up);
      });
      box.append(grip);
      return grip;
    });
  };

  // a lamp for what pops out of the page and back in: a click calls pick, and light sets it lit, or dim if it is inverted
  ui.popLamp = function (label, pick, inverted) {
    var l = ui.iconButton('picture-in-picture', label);
    l.classList.add('tkt-mode-lamp', 'tkt-pop-lamp');
    l.light = function (out) {
      l.classList.toggle('tkt-on', !!out !== !!inverted);
      l.setAttribute('aria-pressed', out ? 'true' : 'false');
    };
    l.addEventListener('click', function () { pick(); });
    return l;
  };

  // a node floated over the page in a toolbox at a corner of the window, or of o.within's element, placed by o.at and o.geometry; hide puts the node back
  ui.minimap = function (node, o) {
    o = o || {};
    var m = { shown: false, node: node }, box = m.el = document.createElement('div'), spot = null, lamps = [];
    box.className = 'tkt-float tkt-float-show tkt-tone-info tkt-minimap' + (o.kind ? ' ' + o.kind : '');
    ui.minimap.place(box, o);
    var bar = ui.toolbox(box, { title: o.title || 'Minimap', icon: o.icon, shutLabel: o.shutLabel || 'Minimap: off', shut: function () { (o.shut || m.hide)(); } }).bar;
    m.toggle = function (on) {
      on = on === undefined ? !m.shown : !!on;
      if (on === m.shown) return on;
      if (on) {
        spot = document.createComment('tkt-minimap');
        if (node.parentNode) node.before(spot);
        bar.after(node);
        var host = (typeof o.within === 'function' ? o.within() : o.within) || document.body;
        box.classList.toggle('is-within', host !== document.body);
        host.append(box);
      } else {
        if (spot.parentNode) spot.replaceWith(node);
        else node.remove();
        box.remove();
      }
      m.shown = on;
      lamps.forEach(function (l) { l.light(on); });
      if (o.flip) o.flip(on);
      return on;
    };
    m.show = function () { return m.toggle(true); };
    m.hide = function () { return m.toggle(false); };
    // a lamp that flips it, lit while it floats; one that is inverted is lit while the node is home instead
    m.lamp = function (label, inverted) {
      var l = ui.popLamp(label || 'Minimap', function () { (o.pick || m.toggle)(); }, inverted);
      l.light(m.shown);
      lamps.push(l);
      return l;
    };
    return m;
  };

  // where a minimap's box opens and how big: o.at one of nw, ne, sw and se, se unless given, and o.geometry its width and height, each a number of pixels or a css length
  ui.minimap.place = function (box, o) {
    o = o || {};
    box.dataset.at = /^(nw|ne|sw|se)$/.test(o.at) ? o.at : 'se';
    ['w', 'h'].forEach(function (k, i) {
      var v = o.geometry && o.geometry[i];
      if (v) box.style.setProperty('--tkt-minimap-' + k, typeof v === 'number' ? v + 'px' : v);
      else box.style.removeProperty('--tkt-minimap-' + k);
    });
  };

  // an element as a bar: a handle, then a left and a right side, each holding a slot pinned at its far edge; a child outside them goes left
  var BAR_PARTS = ['handle', 'lhs', 'rhs', 'flhs', 'frhs'];
  ui.bar = function (el, opts) {
    opts = opts || {};
    var bar = { el: el };
    BAR_PARTS.forEach(function (k) {
      var host = k === 'flhs' ? bar.lhs : k === 'frhs' ? bar.rhs : el;
      bar[k] = host.querySelector(':scope > .tkt-bar-' + k);
      if (bar[k]) return;
      bar[k] = document.createElement('span');
      bar[k].className = 'tkt-bar-' + k;
      if (k === 'flhs') host.prepend(bar[k]); else host.append(bar[k]);
    });
    el.classList.add('tkt-bar');
    // one placed ahead of the left side leads it, one placed after ends it
    function sweep() {
      var ahead = true, lead = bar.flhs;
      [].slice.call(el.childNodes).forEach(function (n) {
        if (n === bar.lhs) { ahead = false; return; }
        if (n === bar.handle || n === bar.rhs || (n.nodeType === 3 && !n.data.trim())) return;
        if (opts.stray && n.nodeType === 1) opts.stray(n);
        if (ahead) { lead.after(n); lead = n; } else bar.lhs.append(n);
      });
    }
    sweep();
    if (opts.watch && !el._tktBarWatch) el._tktBarWatch = new MutationObserver(sweep).observe(el, { childList: true }) || true;
    // nodes into a part by its name; the right side's go ahead of its far slot
    bar.put = function (part, nodes) {
      nodes = [].concat(nodes);
      if (part === 'rhs') bar.frhs.before.apply(bar.frhs, nodes); else bar[part].append.apply(bar[part], nodes);
      return bar;
    };
    return bar;
  };

  // a card's name as the Metadata card's reads, a word and then its chip after a colon
  ui.cardName = function (word, chip) {
    var meta = document.createElement('span'), name = document.createElement('span'), out = document.createDocumentFragment();
    name.className = 'tkt-card-word';
    name.textContent = word;
    meta.className = 'tkt-card-meta tkt-card-chip';
    meta.append(': ', chip);
    out.append(name, meta);
    return out;
  };
  // a card's label as its bar: the icon and title its handle, its controls far right; a label drawn without the parts has what it holds taken as its handle
  ui.cardBar = function (label) {
    if (!label.querySelector(':scope > .tkt-bar-handle')) {
      var handle = document.createElement('span');
      handle.className = 'tkt-bar-handle';
      handle.append.apply(handle, [].slice.call(label.childNodes));
      label.append(handle);
    }
    var bar = ui.bar(label, { watch: true });
    bar.frhs.classList.add('tkt-card-ctl');
    return bar;
  };
  // a card label's tools, on its right side, made when it has none
  function cardTools(label) {
    var tools = label.querySelector('.tkt-card-tools');
    if (!tools) {
      tools = document.createElement('span');
      tools.className = 'tkt-card-ctl tkt-card-tools';
      ui.cardBar(label).put('rhs', tools);
    }
    return tools;
  }

  // a handle menu's entry that is builtin or inherited rather than local to the handle, drawn in the link color
  _.builtin = function (item) { item.classList.add('tkt-menu-builtin'); return item; };
  // a builtin entry put with those leading the menu, after the last of them
  _.leadBuiltin = function (menu, item) {
    _.builtin(item);
    var at = menu.firstElementChild;
    while (at && (at === item || at.classList.contains('tkt-menu-builtin'))) at = at.nextElementSibling;
    menu.insertBefore(item, at);
    return item;
  };
  // a card's type icon opens a menu of its permalink, delete and copy, in place of those controls; with only a permalink, the icon is that link
  var CARD_MENU_ITEMS = [['.tkt-card-permalink', 'Permalink'], ['.tkt-card-attach', 'Attachments'], ['.tkt-card-history', 'History'], ['.tkt-card-tktedit', 'Edit or Comment'], ['.tkt-copy', 'Clip: Body']];
  // the urn a card shows: its own data-urn, a comment of the page's resource, or the page's resource for its body
  function cardUrn(card) {
    var u = card.getAttribute('data-urn') ? tkt.urn.load(card.getAttribute('data-urn')) : window.tkt && tkt.urn && card.matches('.tkt-card-rsrc, .tkt-card-comment[id^="comment-"]') && pageUrn();
    if (!u) return '';
    return card.matches('.tkt-card-comment') ? String(new tkt.urn.Urn(u.kind, u.id, null, { comment: card.id.slice('comment-'.length) })) : String(u);
  }
  function cardMenu(label, icon, permalink, always) {
    var box = document.createElement('span'), btn = document.createElement('button'), menu = document.createElement('span');
    box.className = 'tkt-card-iconmenu';
    btn.type = 'button';
    btn.className = 'tkt-card-iconmenu-btn';
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    btn.setAttribute('aria-label', 'Card menu');
    btn.title = 'Card menu';
    menu.className = 'tkt-card-iconmenu-list';
    menu.setAttribute('role', 'menu');
    function shut() { box.classList.remove('tkt-card-iconmenu-open'); btn.setAttribute('aria-expanded', 'false'); }
    btn.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      var shown = [].filter.call(menu.children, function (el) { return !el.hidden; });
      if (shown.length === 1 && !always) return shown[0].dispatchEvent(new MouseEvent('click', e));
      btn.setAttribute('aria-expanded', String(box.classList.toggle('tkt-card-iconmenu-open')));
    });
    menu.addEventListener('click', function (e) { if (e.target.closest('button, a') && !e.target.closest('.tkt-submenu-group-btn')) setTimeout(shut, 0); });
    document.addEventListener('mousedown', function (e) { if (!box.contains(e.target)) shut(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') shut(); });
    menu.append(permalink);
    icon.replaceWith(box);
    btn.append(icon);
    box.append(btn, menu);
    cardMenuFold(label);
    label.dispatchEvent(new CustomEvent('tkt-card-menu', { bubbles: true }));
  }
  // the list of a card's icon menu, once the card has one; card is the card or a selector for it
  function cardMenuList(card) {
    if (typeof card === 'string') card = document.querySelector(card);
    return card && card.querySelector(':scope > .tkt-card-label > .tkt-bar-handle > .tkt-card-iconmenu > .tkt-card-iconmenu-list');
  }
  // a delete or copy control in a card's controls moves into its icon's menu, in a fixed order, whenever it arrives
  function cardMenuFold(label) {
    var bar = ui.cardBar(label), menu = bar.handle.querySelector(':scope > .tkt-card-iconmenu > .tkt-card-iconmenu-list'), ctl = [bar.frhs].concat([].slice.call(label.querySelectorAll('.tkt-card-tools')));
    if (!menu) return;
    CARD_MENU_ITEMS.forEach(function (it) {
      var el = ctl.reduce(function (hit, c) { return hit || c.querySelector(':scope > ' + it[0]); }, null) || menu.querySelector(':scope > ' + it[0]);
      if (!el) return;
      el.setAttribute('role', 'menuitem');
      if (it[0] !== '.tkt-copy') _.builtin(el);
      el.setAttribute('data-tkt-menu-name', it[0] === '.tkt-copy' && label.closest('.tkt-card-metadata') ? 'Clip: Metadata' : it[1]);
      menu.append(el);
    });
    var std = CARD_MENU_ITEMS.map(function (it) { return it[0]; }).join(', ');
    [].filter.call(menu.children, function (el) { return !el.matches(std); }).forEach(function (el) { menu.append(el); });
    // a row without a tooltip of its own takes its menu name, else its label
    [].forEach.call(menu.children, function (el) { if (!el.title) el.title = el.getAttribute('data-tkt-menu-name') || el.getAttribute('aria-label') || el.textContent.trim(); });
  }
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
      ui.cardPermalink(card);
    });
    var want = decodeURIComponent(location.hash.slice(1)), hit = want && document.getElementById(want);
    if (hit && hit.classList.contains('tkt-card')) hit.scrollIntoView();
  };
  // one card's permalink, its data-tkt-permalink or this page at its id, as its icon's menu with the card's other controls; o.menu keeps the menu a dropdown even with the permalink alone, and o.href false leaves it disabled until ui.cardPermalink.set gives it one
  ui.cardPermalink = function (card, o) {
    o = o || {};
    var label = card.querySelector(':scope > .tkt-card-label');
    if (!label || label.querySelector('.tkt-card-permalink')) return;
    // full paths, since fossil's base tag would resolve a bare hash against another page
    var href = card.dataset.tktPermalink || location.pathname + location.search + '#' + card.id, bar = ui.cardBar(label), icon = bar.handle.querySelector(':scope > .tkt-card-icon');
    var a = ui.iconButton('hash', 'Permalink', href);
    a.classList.add('tkt-card-permalink', 'tkt-menu-builtin');
    a.removeAttribute('title');
    // a plain click copies the full address and, for a link into this page, puts it in the address bar; a modified click still opens the link
    a.addEventListener('click', function (e) {
      if (a.getAttribute('aria-disabled') === 'true') { e.preventDefault(); e.stopPropagation(); return; }
      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      if (!card.dataset.tktPermalink) history.replaceState(null, '', a.getAttribute('href'));
      ui.copy(a.href).then(function (ok) { ui.toast(ok ? 'Permalink copied' : 'Could not copy the permalink', ok ? 'success' : 'warning', 2000); });
    });
    if (o.href === false && !card.dataset.tktPermalink) ui.cardPermalink.set(card, null, a);
    if (icon) return cardMenu(label, icon, a, o.menu);
    bar.frhs.prepend(a);
  };
  // a card's permalink pointed at href, or dimmed as disabled when there is none
  ui.cardPermalink.set = function (card, href, a) {
    a = a || card.querySelector(':scope > .tkt-card-label .tkt-card-permalink');
    if (href) card.dataset.tktPermalink = href; else delete card.dataset.tktPermalink;
    if (!a) return;
    if (href) { a.setAttribute('href', href); a.removeAttribute('aria-disabled'); a.removeAttribute('title'); }
    else { a.removeAttribute('href'); a.setAttribute('aria-disabled', 'true'); a.title = 'No page to link to'; }
  };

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
    var bar = ui.cardBar(label);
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
      bar.put('lhs', row);
    }
    if (spec.meta) { var meta = document.createElement('span'); meta.className = 'tkt-card-meta'; meta.innerHTML = spec.meta; bar.put('lhs', meta); }
    if (spec.tools && spec.tools.length) { var tools = cardTools(label); tools.append.apply(tools, spec.tools); }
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

  // a modal that pops out as a minimap and back: the dialog itself becomes the toolbox, so what it holds never moves. o.title and o.least are the toolbox's, o.at and o.geometry the minimap's, and o.flip hears each change
  ui.modal.pops = function (dialog, o) {
    o = o || {};
    var p = { out: false }, box = null;
    ui.minimap.place(dialog, o);
    // going between modal and not closes the dialog on the way, open again by the time that is heard, which nothing else should take as its end
    dialog.addEventListener('close', function (e) { if (dialog.open) e.stopImmediatePropagation(); }, true);
    p.open = function () { if (p.out) dialog.show(); else dialog.showModal(); };
    p.pop = function (out) {
      out = out === undefined ? !p.out : !!out;
      if (out === p.out) return out;
      var shown = dialog.open;
      box = box || ui.toolbox(dialog, { title: o.title, icon: o.icon, shut: function () { dialog.close(); }, least: o.least || [260, 200] });
      if (shown) dialog.close();
      box.set(out);
      dialog.classList.toggle('tkt-minimap', out);
      p.out = out;
      if (shown) p.open();
      if (o.flip) o.flip(out);
      return out;
    };
    return p;
  };

  // a click on a drawn diagram opens a copy in a modal sized to the window; its tool, or a click on the copy, toggles fit and actual size
  ui.diagramView = function (svg) {
    var body = svg.closest('.tkt-figure-body'), src = svg.closest('.tkt-mermaid, .pikchr-wrapper');
    var label = body ? body.dataset.figureTitle : (src && figureSource(src)) || 'Diagram';
    var copy = svg.cloneNode(true), vb = svg.viewBox.baseVal, size = ui.iconButton('grid-scan', 'Actual size'), pane = document.createElement('div');
    pane.className = 'tkt-diagram-view-body';
    pane.append(copy);
    var dialog = ui.modal({ className: 'tkt-diagram-view', label: label, tools: [size], body: pane });
    function toggle() {
      var actual = dialog.classList.toggle('tkt-diagram-actual');
      copy.style.width = actual && vb ? vb.width + 'px' : '';
      copy.style.height = actual && vb ? vb.height + 'px' : '';
      size.title = actual ? 'Fit' : 'Actual size';
      size.setAttribute('aria-label', size.title);
    }
    size.addEventListener('click', toggle);
    copy.addEventListener('click', toggle);
    dialog.addEventListener('close', function () { dialog.remove(); });
    dialog.showModal();
    return dialog;
  };
  document.addEventListener('click', function (e) {
    var svg = e.target.closest && e.target.closest('.tkt-mermaid[data-processed] svg, svg.pikchr');
    if (svg && !svg.closest('dialog') && !e.target.closest('a')) ui.diagramView(svg);
  });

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

  // a spa card's header moves into the page's submenu: its label, then tabs that click the card's own and the rest of its left side; its right side goes right, all but the far controls
  function spaSubmenu(content, card) {
    // a tab is named by its data-tab, or by its href when it links to another page
    var tabs = card ? [].slice.call(card.querySelectorAll('.tkt-card-label .tkt-tab')) : [];
    var head = card && card.querySelector('.tkt-card-label'), bar = head && ui.cardBar(head);
    // a pane's page names it by its active tab, so it has no label of its own
    var label = head && !document.querySelector('[data-tkt-panes]') ? [].filter.call(bar.handle.childNodes, function (n) { return n.nodeType === 3; }).map(function (n) { return n.data; }).join('').trim().replace(/:$/, '') : '';
    var lhs = head ? [].slice.call(bar.handle.querySelectorAll(':scope > .tkt-card-meta')).concat([].filter.call(bar.lhs.children, function (n) { return n !== bar.flhs && !n.classList.contains('tkt-tabs'); })) : [];
    var rhs = head ? [].filter.call(bar.rhs.children, function (n) { return n !== bar.frhs; }) : [];
    // the right side an earlier spa brought goes, as its left side does
    [].forEach.call(ui.submenu().querySelectorAll('.tkt-spa-rhs'), function (n) { n.remove(); });
    rhs.forEach(function (n) { n.classList.add('tkt-spa-rhs'); });
    ui.submenu({ label: label, lhs: tabs.map(function (t) {
      return { className: 'tkt-spa-tab', href: t.getAttribute('href') || '#' + t.dataset.tab, tab: t.dataset.tab, html: t.innerHTML, onClick: function () { t.click(); } };
    }).concat(lhs), rhs: rhs.length ? rhs : undefined });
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
    // what the page marks data-tkt-spa-keep stays, above the view
    var styles = [].slice.call(content.querySelectorAll('link[rel="stylesheet"], style, [data-tkt-panes], [data-tkt-spa-keep]'));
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
        var tail = (foot ? foot.getBoundingClientRect().height + (parseFloat(getComputedStyle(foot).marginTop) || 0) : 0) + (mid ? parseFloat(getComputedStyle(mid).paddingBottom) || 0 : 0);
        root.style.setProperty('--tkt-spa-h', Math.max(240, innerHeight - (v.getBoundingClientRect().top + scrollY) - tail) + 'px');
      };
      addEventListener('resize', ui.spa.fit);
      // the submenu filling or wrapping, or the footer's keys, can move the view after it was fit
      if (window.ResizeObserver) {
        var watch = ui.spa.watch = new ResizeObserver(ui.spa.fit);
        ['header', '.middle > .container > .submenu', 'body > footer'].forEach(function (s) { var e = document.querySelector(s); if (e) watch.observe(e); });
      }
    }
    if (ui.spa.watch) content.querySelectorAll(':scope > [data-tkt-spa-keep]').forEach(function (e) { ui.spa.watch.observe(e); });
    ui.spa.fit();
    requestAnimationFrame(ui.spa.fit);
    return view;
  };
  // a card whose spa options set auto becomes the page's spa as soon as the page is parsed
  function spaAuto() {
    var card = [].filter.call(document.querySelectorAll('.middle .content .tkt-card[data-tkt-card]'), function (c) { return spaOpts(null, c).auto; })[0];
    if (card) ui.spa(card);
  }

  // markdown with its soft line breaks joined and stray blank lines and trailing spaces dropped, which renders the same; fences, tables, html and hard breaks are kept
  var MD_BLOCK = /^(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||```|~~~|<|([-*_=])\s*\2\s*\2)/;
  ui.mdUnwrap = function (text) {
    var out = [], fence = null, prev = null;
    String(text).replace(/\r\n?/g, '\n').split('\n').forEach(function (line) {
      var bare = line.trim(), mark = bare.match(/^(```|~~~)/);
      if (fence) { out.push(line); if (mark && bare.indexOf(fence) === 0) fence = null; prev = null; return; }
      if (mark) { fence = mark[1]; out.push(line); prev = null; return; }
      if (!bare) { if (out.length && out[out.length - 1] !== '') out.push(''); prev = null; return; }
      var hard = / {2,}$|\\$/.test(line), joins = prev !== null && !MD_BLOCK.test(bare);
      if (joins) out[prev] = out[prev].replace(/\s+$/, '') + ' ' + (hard ? line.replace(/^\s+/, '') : bare);
      else out.push(hard ? line : line.replace(/\s+$/, ''));
      var at = joins ? prev : out.length - 1;
      prev = hard || /^(#{1,6}\s|\||<|([-*_=])\s*\2\s*\2)/.test(bare) ? null : at;
    });
    while (out.length && out[out.length - 1] === '') out.pop();
    return out.join('\n');
  };
  // a text editor in place of host, matched to its size and type, its markdown unwrapped; leaving it saves when changed, Escape cancels, Ctrl+Enter saves. assign ui.editor.make to swap in another
  ui.editor = function (host, text, opts) { return ui.editor.make(host, text, opts || {}); };
  // the save option takes the text and returns a promise, the editor staying open if it rejects; it returns its value and close
  ui.editor.make = function (host, text, opts) {
    var area = document.createElement('textarea'), floor = host.offsetHeight, was = opts.raw ? text : ui.mdUnwrap(text), busy = false;
    area.className = 'tkt-inplace' + (opts.className ? ' ' + opts.className : '');
    area.value = was;
    area.spellcheck = true;
    area.title = 'Leave to save, Escape to cancel';
    var look = getComputedStyle(host);
    ['marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft'].forEach(function (k) { area.style[k] = look[k]; });
    area.style.width = 'calc(100% - ' + look.marginLeft + ' - ' + look.marginRight + ')';
    host.hidden = true;
    host.after(area);
    function fit() { area.style.height = '0'; area.style.height = Math.max(floor, area.scrollHeight) + 'px'; if (opts.resize) opts.resize(); }
    function close() { if (!area.isConnected) return; area.remove(); host.hidden = false; if (opts.resize) opts.resize(); }
    // the host shows again at once, dimmed while the save runs; a refused save opens the editor again on what was typed
    function doSave() {
      if (busy) return;
      if (area.value === was) { close(); if (opts.cancel) opts.cancel(); return; }
      var want = area.value;
      busy = true;
      close();
      host.classList.add('tkt-md-saving');
      Promise.resolve().then(function () { return opts.save ? opts.save(want) : null; })
        .then(function () { host.classList.remove('tkt-md-saving'); }, function () {
          host.classList.remove('tkt-md-saving');
          if (host.isConnected) ui.editor.make(host, want, Object.assign({}, opts, { raw: true }));
        });
    }
    function doCancel() { area.value = was; close(); if (opts.cancel) opts.cancel(); }
    area.addEventListener('input', fit);
    area.addEventListener('blur', doSave);
    area.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); doSave(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); doCancel(); }
    });
    fit();
    area.focus();
    area.setSelectionRange(0, 0);
    return { value: function () { return area.value; }, close: close, area: area };
  };

  // edits a ticket's description in place of body through the jsonrpc plugin; done hears once it is saved
  ui.editDescription = function (code, body, done) {
    var rpc = window.tkt && window.tkt.rpc, id = String(code).replace(/[^0-9a-f]/g, '');
    if (!rpc || !body || body.hidden) return;
    dataOf(HOME + '/ext/tkt/plugin/ticket/' + id).then(function (t) {
      if (!t.fields) throw new Error('no single ticket ' + id);
      ui.editor(body, t.body || '', {
        save: function (want) {
          if (!want.trim()) { ui.toast('A description cannot be empty', 'warning'); return Promise.reject(new Error('empty')); }
          return rpc.call('tkt.edit', { id: id, description: want }, { success: id.slice(0, 10) + ' description saved', error: 'Could not save the description' })
            .then(function () { if (done) done(want); });
        }
      });
    }).catch(function (e) { ui.toast('Could not load the description: ' + e.message, 'danger'); });
  };

  // lands at the project's home, where the header's home link goes
  ui.home = function () {
    var a = document.querySelector('a.tkt-home');
    location.href = a ? a.href : HOME + '/';
  };
  // lands at a ticket picked at random
  ui.randomTicket = function () {
    var home = HOME;
    _.dataOf(home + '/ext/tkt/plugin/ticket', 'sort=?&limit=1').then(function (page) {
      var rows = page.items;
      if (!rows || !rows.length) { ui.toast('No tickets yet', 'warning'); return; }
      location.href = ticketHref(home, rows[0].id);
    }).catch(function (e) { ui.toast('Could not pick a ticket: ' + e.message, 'danger'); });
  };
  // lands at a wiki page picked at random
  ui.randomWiki = function () {
    var home = HOME;
    _.dataOf(home + '/ext/tkt/plugin/wiki', 'sort=?&limit=1').then(function (page) {
      var rows = page.items;
      if (!rows || !rows.length) { ui.toast('No wiki pages yet', 'warning'); return; }
      location.href = wikiHref(home, rows[0].page);
    }).catch(function (e) { ui.toast('Could not pick a wiki page: ' + e.message, 'danger'); });
  };
  // lands at a project file picked at random
  ui.randomFile = function () {
    var home = HOME;
    _.dataOf(home + '/ext/tkt/plugin/src', 'sort=?&limit=1').then(function (page) {
      var rows = page.items;
      if (!rows || !rows.length) { ui.toast('No project files', 'warning'); return; }
      location.href = window.tkt.route(home + rows[0].href);
    }).catch(function (e) { ui.toast('Could not pick a file: ' + e.message, 'danger'); });
  };
  // lands at a job's detail picked at random
  ui.randomJob = function () {
    var home = HOME;
    _.dataOf(home + '/ext/tkt/plugin/jobs/', 'sort=?&limit=1').then(function (page) {
      var rows = page.jobs;
      if (!rows || !rows.length) { ui.toast('No jobs yet', 'warning'); return; }
      location.href = window.tkt.route(home + '/ext/tkt/plugin/jobs/job/' + encodeURIComponent(rows[0].id));
    }).catch(function (e) { ui.toast('Could not pick a job: ' + e.message, 'danger'); });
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
    var home = HOME;
    fetch(home + '/ext/tkt/plugin/session/config.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (c) { if (c && c.server) port.postMessage({ type: 'config', server: c.server }); }, function () {});
  })();

  // a short notice in a corner stack; config is a variant name or an object with variant, duration, position and key, and a zero duration stays until closed; a toast with a key clears the one before it of the same key, as a later word on the same thing does
  var keyed = {};
  var stacks = {}, glyphs = { info: 'info-circle', success: 'circle-check', warning: 'alert-triangle', danger: 'alert-circle' };
  var positions = /^(top|bottom)-(left|center|right)$/, variants = { fail: 'danger', finish: 'success' };
  // the toast listener: every event of this page's but a quiet one or an unasked start, its kind choosing the variant unless display names one
  events.on(function (e) { return !e.remote && !e.context.quiet && (e.kind !== 'start' || e.display); }, function (e) {
    var d = e.display || {};
    e.toast = showToast(e.message, { variant: d.variant || variants[e.kind] || 'info', duration: d.duration, position: d.position, key: d.key });
  });
  // a ticket shown anywhere carries the marker, class tkt-ticket and data-tkt-id; a report row takes it from its ticket link
  function markRows() {
    Array.prototype.forEach.call(document.querySelectorAll('table.report tr:not(.tkt-ticket)'), function (tr) {
      var a = tr.querySelector(ticketLinks()), m = a && longHref(a).match(/\/tktview\/([0-9a-f]{4,40})/i);
      if (!m) return;
      tr.classList.add('tkt-ticket');
      tr.setAttribute('data-tkt-id', m[1].toLowerCase());
      markUrn(tr, 'ticket', m[1].toLowerCase());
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
  var holding = {}, aiming = {};
  // whether a urn names a part of its resource, a field or a section
  function part(urn) {
    var u = urn && tkt.urn && tkt.urn.load(urn);
    return !!u && !!(u.params.field || u.params.at);
  }
  // the elements a urn aims at: its field's or section's, and for a whole resource only its body card
  function aimed(urn) {
    var els = tkt.urn.elements(urn);
    return part(urn) ? els : els.filter(function (el) { return el.classList.contains('tkt-card-rsrc'); });
  }
  // a job aims at what its urns show, not the whole ticket: fields and sections, or a resource whose body this page has; several urns come as one text
  function fieldUrn(c) {
    var urn = c.urn || (tkt.urn && (c.tkt_id ? String(new tkt.urn.Urn('ticket', String(c.tkt_id))) : c.wiki_page ? String(new tkt.urn.Urn('wiki', c.wiki_page)) : null));
    var all = String(urn || '').split(/\s+/).filter(function (x) { return part(x) || aimed(x).length; });
    return all.length ? all.join(' ') : null;
  }
  // every aim drawn again; a resource's body gives way while one of its fields or sections shows, and stands in for a part the page does not show
  function aim() {
    document.querySelectorAll('[data-urn].tkt-agent-aim').forEach(function (el) { ui.pulse(el, { mode: 'aim', on: false }); });
    var urns = [].concat.apply([], Object.keys(aiming).map(function (k) { return String(aiming[k]).split(/\s+/); }));
    var shown = urns.filter(function (x) { return part(x) && aimed(x).length; }).map(function (x) { return tkt.urn.load(x); });
    function yields(u) { return shown.some(function (p) { return p.kind === u.kind && (u.kind === 'ticket' ? sameTicket(p.id, u.id) : p.id === u.id); }); }
    urns.forEach(function (x) {
      var u = tkt.urn.load(x), els = u ? aimed(x) : [];
      if (!u || (!els.length && yields(u))) return;
      if (part(x) && !els.length) els = aimed(String(new tkt.urn.Urn(u.kind, u.id)));
      else if (!part(x) && yields(u)) return;
      els.forEach(function (el) { ui.pulse(el, { mode: 'aim', on: true }); });
    });
  }
  ui.unaim = function (job) { delete aiming[job]; aim(); };
  ui.aimAt = function (job, urn) { if (fieldUrn({ urn: urn })) { aiming[job] = urn; aim(); } };
  function idsOf(c) {
    if (fieldUrn(c)) return [];
    var f = c.focus != null ? c.focus : c.tkt_id;
    return f == null ? [] : [].concat(f).map(String);
  }
  ui.focused = function (id) {
    return Object.keys(holding).some(function (k) { return holding[k].some(function (h) { return sameTicket(h, id); }); });
  };
  // the events that change what is focused, for a page that renders focus itself, as a react board does
  events.FOCUS = function (e) { return e.context.focus != null || e.context.tkt_id != null || !!holding[e.context.job || e.origin] || !!aiming[e.context.job || e.origin] || !!fieldUrn(e.context); };
  events.on(events.FOCUS, function (e) {
    var key = e.context.job || e.origin, ids = idsOf(e.context), field = fieldUrn(e.context);
    if (field && e.kind !== 'finish' && e.kind !== 'fail') aiming[key] = field; else delete aiming[key];
    aim();
    clearTimeout(holdTimers[key]);
    if (e.kind === 'finish' || e.kind === 'fail' || !ids.length) {
      delete holding[key];
      if (ids.length) Object.keys(holding).forEach(function (k) {
        if (holding[k].some(function (h) { return ids.some(function (i) { return sameTicket(h, i); }); })) { delete holding[k]; clearTimeout(holdTimers[k]); }
      });
    } else {
      holding[key] = ids;
      holdTimers[key] = setTimeout(function () { delete holding[key]; delete aiming[key]; aim(); paintFocus(); }, HOLD_IDLE_MS);
    }
    paintFocus(ids, e);
  });
  // a hold with no word from its job for this long lapses, so a lost finish never pins the pulse
  var HOLD_IDLE_MS = 30000, holdTimers = {};
  function paintFocus(ids, e) {
    ui.tickets().forEach(function (el) {
      var id = el.getAttribute('data-tkt-id');
      ui.pulse(el, { mode: 'agent', on: ui.focused(id) });
      if (ids && ids.some(function (i) { return sameTicket(i, id); })) el.dispatchEvent(new CustomEvent('tkt-event', { detail: e }));
    });
  }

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
    var timer = null, gone = false, touched = false;
    // timed out, a toast flies into the toast-stack and the stack bounces; closed by hand, it fades where it is
    function dismiss(timedOut) {
      if (gone) return;
      gone = true;
      clearTimeout(timer);
      document.removeEventListener('focusin', away);
      window.removeEventListener('focus', away);
      window.removeEventListener('blur', away);
      if (opts.onDismiss) opts.onDismiss();
      if (!opts.recalled) fled.push({ nodes: Array.prototype.slice.call(text.childNodes), opts: opts });
      if (fled.length > FLED_MAX) fled.shift();
      fledMark();
      if (timedOut === true && intoStack(el)) return;
      el.classList.remove('tkt-float-show');
      setTimeout(function () { el.remove(); }, 220);
    }
    // focus inside waits until it leaves, but a console frame takes focus on its own, so its focus counts once the pointer has been there
    function engaged() {
      var at = document.activeElement;
      return el.matches(':hover') || (el.contains(at) && (touched || at.tagName !== 'IFRAME'));
    }
    function arm() { clearTimeout(timer); if (ms > 0 && !gone && !opts.hold && !engaged()) timer = setTimeout(function () { dismiss(true); }, ms); }
    function away() { if (!gone && !opts.hold) setTimeout(arm, 0); }
    shut.addEventListener('click', function () { dismiss(); });
    el.addEventListener('mouseenter', function () { touched = true; clearTimeout(timer); });
    el.addEventListener('mouseleave', arm);
    document.addEventListener('focusin', away);
    window.addEventListener('focus', away);
    window.addEventListener('blur', away);
    if (opts.key) {
      if (keyed[opts.key]) keyed[opts.key]();
      keyed[opts.key] = dismiss;
    }
    // a minimized toast keeps only its head, and one that would stay until closed times out after all; a click opens it again
    function minimize(on) {
      if (gone) return;
      el.classList.toggle('tkt-toast-min', on);
      if (on && !ms) ms = ui.streamTimeout;
      arm();
    }
    el.addEventListener('click', function (e) { if (el.classList.contains('tkt-toast-min') && !e.target.closest('button, a')) minimize(false); });
    if (position.indexOf('top') === 0) stack.prepend(el); else stack.append(el);
    toastOrder.push(el);
    el.tktMinimize = minimize;
    floatIn(el);
    arm();
    // a held toast's timer starts on release, as a log toast's does when its log ends; release with 0 keeps it until closed, and times stretches its timeout
    return { el: el, dismiss: function () { dismiss(); }, minimize: minimize, hold: function () { opts.hold = true; clearTimeout(timer); }, release: function (keep, times) {
      opts.hold = false;
      if (keep === 0) ms = el.classList.contains('tkt-toast-min') ? ui.streamTimeout : 0;
      else if (ms > 0) ms = (el.tktBaseMs = el.tktBaseMs || ms) * (times || 1);
      arm();
    } };
  }
  // a toast flown into the toast-stack's corner mark, shrinking as it goes, then the mark bounced; false when there is no mark to fly to or motion is unwanted
  function intoStack(el) {
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var to = fledBtn && fledBtn.isConnected && fledBtn.getBoundingClientRect();
    if (still || !to || !to.width || !el.animate) return false;
    var from = el.getBoundingClientRect();
    var dx = to.left + to.width / 2 - (from.left + from.width / 2), dy = to.top + to.height / 2 - (from.top + from.height / 2);
    el.style.pointerEvents = 'none';
    var flight = el.animate([{ translate: '0 0', scale: 1, opacity: 1 }, { translate: dx + 'px ' + dy + 'px', scale: 0.03, opacity: 0.4 }],
                            { duration: 450, easing: 'cubic-bezier(.55, 0, .85, .35)', fill: 'forwards' });
    flight.onfinish = function () {
      el.remove();
      fledBtn.animate([{ scale: 1 }, { scale: 2.2 }, { scale: 0.8 }, { scale: 1 }], { duration: 420, easing: 'ease-out' });
    };
    return true;
  }
  // the toast-stack: a corner mark that shows again the last few toasts that have gone
  var fled = [], FLED_MAX = 5, fledBtn = null;
  function fledMark() { if (fledBtn) fledBtn.classList.toggle('tkt-fled-empty', !fled.length); }
  function fledInit() {
    fledBtn = document.createElement('button');
    fledBtn.type = 'button';
    fledBtn.className = 'tkt-toast-stack tkt-tone-danger';
    fledBtn.title = 'Recent toasts';
    fledBtn.setAttribute('aria-label', 'Show recent toasts');
    fledBtn.addEventListener('click', function () {
      fled.splice(0).forEach(function (f) {
        var frag = document.createDocumentFragment();
        f.nodes.forEach(function (n) { frag.append(n); });
        showToast(frag, Object.assign({}, f.opts, { key: null, hold: false, onDismiss: null, recalled: true, duration: 6000 }));
      });
      fledMark();
    });
    document.body.appendChild(fledBtn);
    fledMark();
  }
  if (document.body) fledInit(); else document.addEventListener('DOMContentLoaded', fledInit);
  // Escape minimizes the newest open toast, unless a dialog is open, a text field has the key, or something else took it
  var toastOrder = [];
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector('dialog[open]')) return;
    var t = e.target;
    if (t && t.closest && t.closest('input, textarea, select, [contenteditable]:not([contenteditable=false])')) return;
    toastOrder = toastOrder.filter(function (el) { return el.isConnected; });
    var last = toastOrder.filter(function (el) { return !el.classList.contains('tkt-toast-min'); }).pop();
    if (last) last.tktMinimize(true);
  });

  // the period key shows and hides .shy elements, outside text fields; the choice lasts for the browser tab
  var SHY = 'tkt-shy-shown';
  try { if (sessionStorage.getItem(SHY)) document.documentElement.classList.add(SHY); } catch (e) {}
  ui.toggleShy = function () {
    var on = document.documentElement.classList.toggle(SHY);
    try { if (on) sessionStorage.setItem(SHY, '1'); else sessionStorage.removeItem(SHY); } catch (e) {}
    return on;
  };
  Object.assign(_, { FILES: FILES, HOME: HOME, cardMenuFold: cardMenuFold, cardMenuList: cardMenuList,cardTools: cardTools, cardUrn: cardUrn, events: events, floatIn: floatIn, glyphs: glyphs, keyed: keyed, mdSections: mdSections, seen: seen, setTone: setTone, showToast: showToast, spaAuto: spaAuto });
})();
