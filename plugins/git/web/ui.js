// tkt.git: cgit over the project's repo in a frame card, cgit's tabs as the card's, following the site's theme
(function () {
  var script = document.currentScript, BASE = script ? script.src.replace(/\/ui\.js(\?.*)?$/, '') : '/ext/tkt/plugin/git';
  var TABS = [['summary', 'Summary'], ['log', 'Log'], ['tree', 'Tree'], ['refs', 'Refs'], ['commit', 'Commit'], ['diff', 'Diff'], ['stats', 'Stats'], ['about', 'About']];
  var PAGES = TABS.map(function (t) { return t[0]; }).concat(['blame', 'plain']);
  var cards = [];

  function theme() {
    var mine = document.documentElement.getAttribute('data-theme');
    return mine || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  }

  // cgit's address for opts, relative to the git plugin's page, which redirects it to the hub
  function address(opts) {
    var page = opts.page || (opts.commit ? 'commit' : 'tree'), path = opts[page] || opts.path || '';
    if (PAGES.indexOf(page) < 0) throw new Error('tkt.git: no cgit page ' + page);
    var q = new URLSearchParams();
    if (opts.branch) q.set('h', opts.branch);
    if (opts.commit) q.set('id', opts.commit);
    var tail = page === 'summary' ? '' : page + '/' + (page === 'commit' || page === 'diff' ? '' : String(path).replace(/^\/+/, ''));
    var rest = (opts.repo ? opts.repo + '/' : '') + tail;
    // fossil refuses a path segment that starts with a dot or dash, so such a path rides in the query
    if (rest.split('/').some(function (s) { return /^[.-]/.test(s); })) { q.set('p', rest); rest = ''; }
    return BASE + '/cgit/' + rest + (q.toString() ? '?' + q : '') + (opts.line ? '#n' + String(opts.line).split('-')[0] : '');
  }

  // the card's tab row, drawn as ui.card draws one
  function tabRow(active) {
    var row = document.createElement('span');
    row.className = 'tkt-tabs';
    row.setAttribute('role', 'tablist');
    TABS.forEach(function (t, i) {
      var a = document.createElement('a'), on = t[0] === active;
      a.href = '#' + t[0];
      a.className = 'tkt-tab' + (on ? ' tkt-tab-active' : '');
      a.setAttribute('role', 'tab');
      a.setAttribute('aria-selected', on ? 'true' : 'false');
      a.dataset.tab = t[0];
      if (!i) a.setAttribute('data-tab-default', '');
      a.textContent = t[1];
      row.append(a);
    });
    return row;
  }

  // one card's state: its frame, the page and branch cgit last showed, and whether a tab change came from cgit
  function Card(opts) {
    var ui = window.tkt.ui, self = this;
    this.page = opts.page || (opts.commit ? 'commit' : 'tree');
    this.showPath = !!opts.showPath;
    this.branch = opts.branch || '';
    this.src = address(opts);
    this.el = ui.frameCard(opts.label || 'cgit:', this.src, { key: opts.key || 'tkt-git', into: opts.into });
    this.el.classList.add('tkt-git-card');
    this.frame = this.el.querySelector('iframe');
    var head = this.el.querySelector('.tkt-card-label'), tools = document.createElement('span');
    this.meta = document.createElement('span');
    this.meta.className = 'tkt-card-meta';
    this.open = ui.iconButton('external-link', 'Open in cgit', this.src);
    this.open.target = '_blank';
    tools.className = 'tkt-card-ctl tkt-card-tools';
    tools.append(this.meta, this.open);
    ui.cardBar(head).put('lhs', tabRow(this.page)).put('rhs', tools);
    this.el.addEventListener('tkt-tab', function (e) { self.go(e.detail.tab); });
    this.frame.addEventListener('load', function () { self.tell(); });
  }
  Card.prototype.tell = function () {
    try { this.frame.contentWindow.postMessage({ tkt: 'theme', theme: theme(), path: this.showPath }, '*'); } catch (e) {}
  };
  // a tab picked on the card loads its page, on the branch cgit last showed
  Card.prototype.go = function (page) {
    if (this.quiet || page === this.page) return;
    this.page = page;
    this.frame.src = address({ page: page, branch: this.branch });
  };
  // cgit's word on what it shows: its tab marked on the card, and the open link following it
  Card.prototype.heard = function (msg) {
    if (msg.page && msg.page !== this.page && TABS.some(function (t) { return t[0] === msg.page; })) {
      this.page = msg.page;
      this.quiet = true;
      window.tkt.ui.tab(this.el, msg.page);
      this.quiet = false;
    }
    if (msg.branch) this.branch = msg.branch;
    this.error = msg.error || '';
    if (msg.href) this.open.href = msg.href;
    if (msg.href && this.titled) document.querySelectorAll('.submenu a.tkt-git-cgit').forEach(function (a) { a.href = msg.href; });
    if (this.titled && msg.href) { this.subtitle(msg.href); this.permalink(msg.href); }
    var port = msg.href ? new URL(msg.href).port : '';
    var ui = window.tkt.ui, detail = [msg.version && 'version=' + msg.version, port && 'port=' + port].filter(Boolean).join(' ');
    // the page's own card says it in the submenu's plugin chip, any other card in its header
    var chip = this.titled && ui.pluginSubmenu && ui.plugin && ui.plugin.meta && ui.pluginSubmenu();
    if (chip) ui.plugin.meta(chip, detail);
    this.meta.textContent = chip ? '' : detail;
  };

  // the address follows what cgit shows, in place, so it is that resource's permalink: its path below the page, then its page, branch or commit, or its tab
  Card.prototype.permalink = function (shown) {
    // a page opened at its short route keeps that route in the address it rewrites
    var at = (window.TKT_ROUTES || {}).git, long = new URL(BASE, location.href).pathname;
    var short = function (h) { return at && location.pathname.indexOf(at) === 0 ? h.replace(location.origin + long, location.origin + at) : h; };
    var u = new URL(shown), parts = shownParts(shown), page = parts[0] || 'summary', pathed = CARD_PATHS.indexOf(page) >= 0;
    var path = pathed ? parts.slice(1).filter(Boolean).map(decodeURIComponent).join('/') : '';
    var to = new URL(path ? href({ path: path }) : BASE, location.href), now = new URL(location.href), id = u.searchParams.get('id');
    if (page === 'commit' && id) { to.searchParams.set('page', 'commit'); to.searchParams.set('commit', id); }
    else if (pathed && page !== 'tree') to.searchParams.set('page', page);
    else if (!pathed) to.hash = page;
    if (u.searchParams.get('h')) to.searchParams.set('branch', u.searchParams.get('h'));
    // a line the address asked for stays while cgit still shows that file
    now.searchParams.delete('line');
    if (new URL(location.href).searchParams.get('line') && now.href.split('#')[0] === short(to.href).split('#')[0]) to.searchParams.set('line', new URL(location.href).searchParams.get('line'));
    if (short(to.href) !== location.href) history.replaceState(history.state, '', short(to.href));
    document.querySelectorAll('.submenu a.tkt-git-permalink').forEach(function (a) { a.href = location.href; });
  };

  // the page's subtitle as the src urn of what cgit shows, its branch as the ref
  Card.prototype.subtitle = function (shown) {
    var el = document.querySelector('#page-title .page-subtitle small'), parts = shownParts(shown);
    if (!el) return;
    var path = parts.length > 1 && CARD_PATHS.indexOf(parts[0]) >= 0 ? parts.slice(1).filter(Boolean).map(decodeURIComponent).join('/') : '';
    var urn = 'urn:tkt:src:git:' + (this.branch ? '@' + this.branch : '') + ':' + path;
    if (window.tkt.ref && window.tkt.ref.subtitle) window.tkt.ref.subtitle(urn, {
      className: 'tkt-ref-chip-subtitle-git',
      crumb: function (dir) { return href({ path: dir }); },
    });
    else el.textContent = urn;
    this.sessionLink(path);
    this.actions(path);
  };
  // the src actions that fit the path cgit shows, as submenu entries after the page's own, drawn again when the path changes
  Card.prototype.actions = function (path) {
    var ui = window.tkt.ui, self = this;
    if (!ui || !ui.submenu || !window.tktActionsSubmenu || path === this.actionsPath) return;
    this.actionsPath = path;
    fetch(BASE.replace(/[^/]*$/, 'jobs') + '/buttons?src_path=' + encodeURIComponent(path), { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.text() : ''; })
      .then(function (text) {
        if (path !== self.actionsPath) return;
        var m = ui.submenu(), held = document.createElement('div');
        document.querySelectorAll('.tkt-git-action, .tkt-git-actions').forEach(function (n) { n.remove(); });
        held.hidden = true;
        held.className = 'tkt-git-actions';
        held.innerHTML = text;
        m.after(held);
        window.tktActionsSubmenu(held.querySelectorAll('.tkt-ui-actions form'), path || 'the tree', function (els) {
          els.forEach(function (e) { e.classList.add('tkt-git-action'); });
          ui.submenu.bar().put('lhs', els);
        });
        if (ui.submenuActions) ui.submenuActions('urn:tkt:src:git::' + path);
        if (ui.fitSubmenu) ui.fitSubmenu();
      }, function () {});
  };
  // whether a tracked path is gone from the working tree
  function stat(path) {
    if (!path) return Promise.resolve(false);
    return fetch(BASE + '/stat.json?path=' + encodeURIComponent(path), { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : {}; }).then(function (s) { return !!s.missing; }, function () { return false; });
  }
  // a tracked file's or folder's channel, as a chat action on the submenu's left that opens its irc widget
  Card.prototype.sessionLink = function (path) {
    var ui = window.tkt.ui, session = window.tkt.session, card = this.el, error = this.error;
    if (!ui || !ui.submenu) return;
    handleLabel('urn:tkt:src:git::' + path);
    Promise.all([load(), stat(path)]).then(function (got) {
      var ix = got[0], gone = got[1] || !!error, old = ui.submenu().querySelector('.tkt-git-session'), chip = document.querySelector('#page-title .tkt-ref-chip-subtitle');
      card.classList.toggle('tkt-git-missing', gone);
      if (chip) { chip.classList.toggle('tkt-ref-chip-missing', gone); if (gone) chip.title = chip.dataset.urn + ' (' + (error || 'gone from the working tree') + ')'; }
      if (!session || !session.chat || gone || !ix || !(files[path] || dirs[path])) { if (old) old.remove(); return; }
      var urn = 'urn:tkt:src:git::' + path, title = 'Session on the ' + (files[path] ? 'file ' : 'folder ') + path + ': its channel, with it as context';
      if (old) { old.dataset.urn = urn; old.title = title; return; }
      var m = ui.submenu(), b = document.createElement('button'), img = document.createElement('img');
      b.type = 'button';
      b.className = 'label tkt-submenu-link tkt-submenu-action tkt-submenu-widget tkt-git-session';
      b.title = title;
      b.dataset.urn = urn;
      img.className = 'tkt-action-icon';
      img.src = 'https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline/section-sign.svg';
      img.alt = '';
      img.width = img.height = 16;
      b.append(img, 'Chat');
      b.addEventListener('click', function () {
        Promise.resolve(session.chat({ urn: b.dataset.urn })).then(function (card) {
          if (!card) return;
          card.scrollIntoView({ block: 'nearest' });
          var f = card.querySelector('iframe');
          if (f) { f.focus(); f.addEventListener('load', function () { f.focus(); }, { once: true }); }
        });
      });
      ui.submenu.bar().flhs.prepend(b);
      m.hidden = false;
      if (ui.fitSubmenu) ui.fitSubmenu();
    });
  };
  var CARD_PATHS = ['tree', 'blame', 'log', 'plain'];
  // the segments of an address cgit shows, after the hub's mount and the repo's name: its page, then its path
  function shownParts(shown) {
    return new URL(shown).pathname.replace(/^\/_\/git\/[^/]+\/?/, '').split('/');
  }

  new MutationObserver(function () { cards.forEach(function (c) { c.tell(); }); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.addEventListener('message', function (e) {
    if (!e.data || e.data.tkt !== 'cgit') return;
    cards.forEach(function (c) { if (c.frame.contentWindow === e.source) c.heard(e.data); });
  });

  // opts: page and its path (tree, blame, log), or commit as an id; branch, line, repo, label, showPath for cgit's path bar; into and key as ui.frameCard takes them
  window.tkt = window.tkt || {};
  var had = window.tkt.git || {}, git = window.tkt.git = function (opts) {
    if (typeof opts === 'string') opts = { tree: opts };
    cards = cards.filter(function (c) { return c.el.isConnected; });
    var c = new Card(opts || {});
    c.titled = !!(opts && opts.subtitle);
    cards.push(c);
    return c.el;
  };
  git.paths = had.paths;
  git.tree = function (path, opts) { return git(Object.assign({}, opts, { page: 'tree', tree: path || '' })); };
  git.log = function (path, opts) { return git(Object.assign({}, opts, { page: 'log', log: path || '' })); };
  git.commit = function (id, opts) { return git(Object.assign({}, opts, { commit: id })); };

  // commits whose message matches q, as rows from cgit's log search: id, subject, author, date, age, files, deletions, insertions
  git.search = function (q, opts) {
    var u = BASE + '/search.json?q=' + encodeURIComponent(q) + (opts && opts.limit ? '&limit=' + opts.limit : '');
    return fetch(u, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('tkt.git.search: ' + r.status);
      return r.json();
    });
  };
  // a commit chip from a search row, linking to the tree page's commit view
  git.chip = function (row) {
    var ui = window.tkt.ui, el = document.createElement('span'), link = document.createElement('a'), t = document.createElement('span');
    var lhs = [], rhs = [], i = ui.icon('git-commit');
    el.className = 'tkt-wgt tkt-commit-chip';
    el.setAttribute('data-commit-id', row.id);
    i.classList.add('tkt-commit-icon');
    link.className = 'tkt-wgt-label';
    link.href = BASE + '/?page=commit&commit=' + encodeURIComponent(row.id);
    link.textContent = row.id.slice(0, 10);
    t.className = 'tkt-commit-title';
    t.textContent = row.subject;
    lhs.push(i, link, t);
    [['tkt-commit-author', row.author], ['tkt-commit-date', row.age, row.date]].forEach(function (f) {
      if (!f[1]) return;
      var s = document.createElement('span');
      s.className = f[0];
      s.textContent = f[1];
      if (f[2]) s.title = f[2];
      rhs.push(s);
    });
    [['tkt-wgt-lhs', lhs], ['tkt-wgt-rhs', rhs]].forEach(function (side) {
      if (!side[1].length) return;
      var s = document.createElement('span');
      s.className = side[0];
      s.append.apply(s, side[1]);
      el.append(s);
    });
    return el;
  };

  // xref: git's tkt.ref provider, source paths resolved by tkt.git.paths against the listing the page serves from git
  var index = null;

  function load() {
    if (index) return index;
    index = fetch(BASE + '/paths.json', { credentials: 'same-origin', cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (ix) { return ix && ix.enabled && git.paths ? git.paths(ix) : null; }).catch(function () { return null; });
    return index;
  }

  // a token's path and line in the tree, or null; ix is the loaded resolver
  function resolve(token, ix) { return ix ? ix.resolve(token) : null; }

  // fossil refuses a path segment that starts with a dot or dash, so such a path rides in the query
  function href(hit) {
    var line = hit.line ? 'line=' + hit.line : '';
    if (hit.path.split('/').some(function (s) { return /^[.-]/.test(s); })) return BASE + '/?path=' + encodeURIComponent(hit.path) + (line ? '&' + line : '');
    return BASE + '/' + hit.path.split('/').map(encodeURIComponent).join('/') + (line ? '?' + line : '');
  }
  // a path's page in the src plugin, its lines in its id as github's fragment gives them
  function srcHref(hit) {
    var lines = hit.line ? '#L' + String(hit.line).split('-').join('-L') : '';
    return BASE.replace(/\/git$/, '/src') + '/?id=' + encodeURIComponent('git::' + hit.path + lines);
  }

  // a path the tree has, as a link tkt.ref draws; its urn is the src kind's, without the line
  var provider = {
    name: 'git',
    css: BASE + '/ref-git.css',
    ready: load,
    resolve: function (token, ix) {
      var hit = resolve(token, ix), full = /^(?:(?:file|repo):\/\/)?~?\//i.test(token);
      return hit && {
        href: srcHref(hit), kind: hit.kind,
        // a path written from the disk's root reads as the path in the tree it links to
        text: full ? hit.path + (hit.line ? ':' + hit.line : '') : '',
        title: hit.path + (hit.line ? ':' + hit.line : ''),
        urn: 'urn:tkt:src:git::' + hit.path,
      };
    },
  };
  git.xref = {
    ready: function () { return load(); },
    resolve: function (text) { return load().then(function (ix) { return resolve(text, ix); }); },
    href: srcHref,
    start: function () { if (window.tkt.ref) window.tkt.ref.register(provider); },
  };

  // the page a link came from, as the submenu's first entry, ahead of the card's tabs; kept in the history entry, so a reload is a plain get
  function backEntry(to, title) {
    var ui = window.tkt.ui, state = history.state || {};
    if (!to && state.tktGitBack) { to = state.tktGitBack; title = state.tktGitBackTitle; }
    if (!ui || !ui.submenu || !to || !/^\/(?!\/)/.test(to)) return;
    title = title || 'Back';
    history.replaceState(Object.assign({}, state, { tktGitBack: to, tktGitBackTitle: title }), '', location.href);
    var m = ui.submenu(), a = ui.submenu.item({ href: to, icon: 'chevron-left', label: title, title: 'Back to ' + title, className: 'tkt-git-back' }), box = handleMenu();
    if (box) box.querySelector('.tkt-git-permalink').after(a); else ui.submenu.bar().flhs.prepend(a);
    m.hidden = false;
    if (ui.fitSubmenu) ui.fitSubmenu();
  }

  // the submenu's handle as a dropdown, as a ticket's or wiki page's is: the resource icon and the shown path's urn in its short form, holding the back link; what the handle held goes far right
  function handleMenu() {
    var ui = window.tkt.ui, bar = ui && ui.submenu && ui.submenu.group && ui.submenu.bar();
    if (!bar) return null;
    var box = bar.handle.querySelector(':scope > .tkt-git-handle');
    if (box) return box;
    var fs = ui.submenu.item({ href: '#', icon: 'external-link', label: 'On Filesystem', title: 'On Filesystem', className: 'tkt-git-fs' });
    box = ui.submenu.handle({ className: 'tkt-git-handle', kept: true, labelClass: 'tkt-git-handle-urn', permalink: { className: 'tkt-git-permalink' }, items: [fs] });
    var chip = document.querySelector('#page-title .tkt-ref-chip-subtitle');
    handleLabel(chip && chip.dataset.urn || 'urn:tkt:src:git::');
    return box;
  }
  // the src page of the same path on disk, for a working tree src; empty for a ref's, or for the top
  function fsPage(urn) {
    var u = window.tkt.urn.load(String(urn)), p = u ? u.id.split(':') : [], path = p.slice(2).join(':');
    return p[1] || !path ? '' : '/ext/tkt/plugin/src/fs/' + path.split('/').map(encodeURIComponent).join('/');
  }
  function handleLabel(urn) {
    var box = document.querySelector('.submenu .tkt-git-handle'), label = box && box.querySelector('.tkt-git-handle-urn');
    if (!label) return;
    label.textContent = String(urn).replace(/^urn:tkt:/, '');
    var fs = box.querySelector('.tkt-git-fs'), to = fsPage(urn);
    if (fs) fs.hidden = !to;
    if (fs) fs.href = to ? window.tkt.route(to) : '#';
    box.querySelector('.tkt-submenu-group-btn').title = urn;
    var menu = box.querySelector('.tkt-submenu-group-menu'), old = menu && menu.querySelector(':scope > .tkt-card-mode');
    if (old) old.remove();
    if (menu && window.tkt.ui.srcModes) menu.append(window.tkt.ui.srcModes(String(urn)));
    cgitMode();
  }

  // the link out to cgit, an entry of the handle's view mode menu
  var cgitHref = null;
  function cgitMode() {
    var modes = cgitHref && document.querySelector('.tkt-submenu-group-menu > .tkt-card-mode .tkt-urn-actions-submenu');
    if (!modes || modes.querySelector('.tkt-git-cgit')) return;
    var view = window.tkt.ui.submenu.item({ href: cgitHref, icon: 'external-link', label: 'View in CGit', title: 'View in CGit', className: 'tkt-git-cgit' });
    view.target = '_blank';
    view.setAttribute('role', 'menuitem');
    modes.append(view);
  }

  // cgit's pages, the spa's tabs in the submenu, go into the handle's dropdown in place of the card's label, the open link after them; the card's tools, left empty, go
  function pagesGroup() {
    var ui = window.tkt.ui, m = ui.submenu(), tabs = [].slice.call(m.querySelectorAll('.tkt-bar-lhs > .tkt-spa-tab'));
    if (!ui.submenu.group || !tabs.length) return;
    var label = m.querySelector('.tkt-submenu-preamble');
    if (label) label.remove();
    var box = handleMenu(), menu = box.querySelector('.tkt-submenu-group-menu');
    var pages = ui.submenu.group('CGit', tabs, 'tkt-submenu-sinks tkt-git-pages');
    pages.querySelector('.tkt-submenu-group-btn').prepend(ui.icon('git-branch', 'git'));
    menu.append(pages);
    var tools = m.querySelector('.tkt-bar-lhs > .tkt-card-tools'), open = tools && tools.querySelector(':scope > a');
    if (open) { cgitHref = open.href; cgitMode(); }
    if (tools) tools.remove();
    if (ui.fitSubmenu) ui.fitSubmenu();
  }

  // an element with data-tkt-git, its options as json, gets that card as the page's spa once the page is ready
  function mount() {
    document.querySelectorAll('[data-tkt-git]:not([data-tkt-git-done])').forEach(function (el) {
      var opts = {}, ui = window.tkt.ui;
      try { opts = JSON.parse(el.getAttribute('data-tkt-git') || '{}'); } catch (e) {}
      var hash = decodeURIComponent(location.hash.slice(1));
      if (TABS.some(function (t) { return t[0] === hash; })) opts.page = hash;
      var card = git(Object.assign({}, opts, { into: el, subtitle: true }));
      el.setAttribute('data-tkt-git-done', '');
      // the spa view keeps only the card, so the card carries the mount's word that the subtitle is its own
      if (el.hasAttribute('data-tkt-subtitle-own')) card.setAttribute('data-tkt-subtitle-own', '');
      if (ui.spa) { ui.spa(card); pagesGroup(); }
      handleMenu();
      backEntry(opts.back, opts.back_title);
    });
  }
  function start() { mount(); git.xref.start(); }
  // deferred scripts run in load order, so ui's scripts may not be up yet; they are by DOMContentLoaded
  if (document.readyState === 'loading' || !window.tkt.ui || !window.tkt.ref) document.addEventListener('DOMContentLoaded', start); else start();
})();
