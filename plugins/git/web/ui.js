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
    head.append(tabRow(this.page), tools);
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
    if (this.titled && msg.href) this.subtitle(msg.href);
    var port = msg.href ? new URL(msg.href).port : '';
    this.meta.textContent = [msg.version && 'version=' + msg.version, port && 'port=' + port].filter(Boolean).join(' ');
  };

  // the page's subtitle as the src urn of what cgit shows, its branch as the ref
  Card.prototype.subtitle = function (shown) {
    var el = document.querySelector('#page-title .page-subtitle small'), parts = new URL(shown).pathname.split('/').slice(3);
    if (!el) return;
    var path = parts.length > 1 && CARD_PATHS.indexOf(parts[0]) >= 0 ? parts.slice(1).filter(Boolean).map(decodeURIComponent).join('/') : '';
    var urn = 'urn:tkt:src:git:' + (this.branch ? '@' + this.branch : '') + ':' + path;
    if (window.tkt.ref && window.tkt.ref.subtitle) window.tkt.ref.subtitle(urn, {
      className: 'tkt-ref-chip-subtitle-git',
      crumb: function (dir) { return href({ path: dir }); },
    });
    else el.textContent = urn;
    this.sessionLink(path);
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
    Promise.all([load(), stat(path)]).then(function (got) {
      var ix = got[0], gone = got[1] || !!error, old = ui.submenu().querySelector('.tkt-git-session'), chip = document.querySelector('#page-title .tkt-ref-chip-subtitle');
      card.classList.toggle('tkt-git-missing', gone);
      if (chip) { chip.classList.toggle('tkt-ref-chip-missing', gone); if (gone) chip.title = chip.dataset.urn + ' (' + (error || 'gone from the working tree') + ')'; }
      if (!session || !session.chat || gone || !ix || !(files[path] || dirs[path])) { if (old) old.remove(); return; }
      var urn = 'urn:tkt:src:git::' + path, title = 'Widget: Chat for ' + (files[path] ? 'file ' : 'folder ') + path;
      if (old) { old.dataset.urn = urn; old.title = title; return; }
      var m = ui.submenu(), b = document.createElement('button'), img = document.createElement('img');
      b.type = 'button';
      b.className = 'label tkt-submenu-link tkt-submenu-action tkt-submenu-widget tkt-submenu-lhs tkt-git-session';
      b.title = title;
      b.dataset.urn = urn;
      img.className = 'tkt-action-icon';
      img.src = 'https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline/messages.svg';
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
      m.insertBefore(b, m.querySelector(':scope > .tkt-submenu-rhs'));
      m.hidden = false;
      if (ui.fitSubmenu) ui.fitSubmenu();
    });
  };
  var CARD_PATHS = ['tree', 'blame', 'log', 'plain'];

  new MutationObserver(function () { cards.forEach(function (c) { c.tell(); }); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.addEventListener('message', function (e) {
    if (!e.data || e.data.tkt !== 'cgit') return;
    cards.forEach(function (c) { if (c.frame.contentWindow === e.source) c.heard(e.data); });
  });

  // opts: page and its path (tree, blame, log), or commit as an id; branch, line, repo, label, showPath for cgit's path bar; into and key as ui.frameCard takes them
  window.tkt = window.tkt || {};
  var git = window.tkt.git = function (opts) {
    if (typeof opts === 'string') opts = { tree: opts };
    cards = cards.filter(function (c) { return c.el.isConnected; });
    var c = new Card(opts || {});
    c.titled = !!(opts && opts.subtitle);
    cards.push(c);
    return c.el;
  };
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

  // xref: git's tkt.ref provider, source paths resolved against the index init wrote, never the server
  var EXT = /\.[A-Za-z][A-Za-z0-9]{0,7}$/;
  var index = null, files = {}, dirs = {}, byName = {};

  function load() {
    if (index) return index;
    index = fetch(BASE + '/paths.json', { credentials: 'same-origin', cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (ix) {
        if (!ix || !ix.enabled) return null;
        ix.files.forEach(function (f) {
          files[f] = true;
          var name = f.slice(f.lastIndexOf('/') + 1);
          (byName[name] = byName[name] || []).push(f);
        });
        ix.dirs.forEach(function (d) { dirs[d] = true; });
        return ix;
      }).catch(function () { return null; });
    return index;
  }

  // a project-relative path from an absolute one: under the root or an alias, else after the project folder's name
  function relative(p, ix) {
    var roots = [ix.root].concat(ix.aliases || []), i, at;
    for (i = 0; i < roots.length; i++) if (p.indexOf(roots[i] + '/') === 0) return p.slice(roots[i].length + 1);
    at = p.lastIndexOf('/' + ix.name + '/');
    return at >= 0 ? p.slice(at + ix.name.length + 2) : p.replace(/^~?\/+/, '');
  }

  // the one indexed path a suffix names, a file before a folder; null when none or several
  function bySuffix(rel) {
    var name = rel.slice(rel.lastIndexOf('/') + 1), hits = (byName[name] || []).filter(function (f) {
      return f === rel || f.slice(-rel.length - 1) === '/' + rel;
    });
    if (hits.length === 1) return { path: hits[0], kind: 'file' };
    if (hits.length || rel.indexOf('/') < 0) return null;
    var ds = Object.keys(dirs).filter(function (d) { return d.slice(-rel.length - 1) === '/' + rel; });
    return ds.length === 1 ? { path: ds[0], kind: 'dir' } : null;
  }

  // a token's path and line in the tree, or null; ix is the loaded index
  function resolve(token, ix) {
    var m = /^(.*?)(?::(\d+)(?::\d+)?|#L(\d+)(?:-L?(\d+))?)?$/.exec(String(token).replace(/^file:\/\//, '').replace(/[.,;:!?'"]+$/, ''));
    var p = m[1], line = (m[2] || m[3] || '') + (m[4] ? '-' + m[4] : ''), hit = null, rel;
    if (!ix || p.length < 3 || /^\/\//.test(p) || !(p.indexOf('/') >= 0 || (ix.bare && EXT.test(p)))) return null;
    rel = /^~?\//.test(p) ? relative(p, ix) : p.replace(/^\.\//, '');
    rel = rel.replace(/\/+$/, '');
    if (/^[ab]\//.test(rel) && !dirs[rel.slice(0, 1)]) rel = rel.slice(2);
    if (!rel) return null;
    if (files[rel]) hit = { path: rel, kind: 'file' };
    else if (dirs[rel] && rel.indexOf('/') >= 0) hit = { path: rel, kind: 'dir' };
    else if (ix.partial && dirs[rel.split('/')[0]] && EXT.test(rel)) hit = { path: rel, kind: 'file' };
    else hit = bySuffix(rel);
    // a copy of the tree, as a worktree under scratch: its leading folders dropped while two or more segments remain
    for (var parts = rel.split('/'); !hit && parts.length > 2;) {
      parts.shift();
      if (files[parts.join('/')]) hit = { path: parts.join('/'), kind: 'file' };
    }
    if (hit) hit.line = hit.kind === 'file' ? line : '';
    return hit;
  }

  // fossil refuses a path segment that starts with a dot or dash, so such a path rides in the query
  function href(hit) {
    var line = hit.line ? 'line=' + hit.line : '';
    if (hit.path.split('/').some(function (s) { return /^[.-]/.test(s); })) return BASE + '/?path=' + encodeURIComponent(hit.path) + (line ? '&' + line : '');
    return BASE + '/' + hit.path.split('/').map(encodeURIComponent).join('/') + (line ? '?' + line : '');
  }

  // a path the tree has, as a link tkt.ref draws; its urn is the src kind's, without the line
  var provider = {
    name: 'git',
    css: BASE + '/ref-git.css',
    ready: load,
    resolve: function (token, ix) {
      var hit = resolve(token, ix);
      return hit && {
        href: href(hit), kind: hit.kind, post: true,
        title: hit.path + (hit.line ? ':' + hit.line : ''),
        urn: 'urn:tkt:src:git::' + hit.path,
      };
    },
  };
  git.xref = {
    ready: function () { return load(); },
    resolve: function (text) { return load().then(function (ix) { return resolve(text, ix); }); },
    href: href,
    start: function () { if (window.tkt.ref) window.tkt.ref.register(provider); },
  };

  // the page a link came from, as the submenu's first entry; kept in the history entry, so a reload is a plain get
  function backEntry(to, title) {
    var ui = window.tkt.ui, state = history.state || {};
    if (!to && state.tktGitBack) { to = state.tktGitBack; title = state.tktGitBackTitle; }
    if (!ui || !ui.submenu || !to || !/^\/(?!\/)/.test(to)) return;
    title = title || 'Back';
    history.replaceState(Object.assign({}, state, { tktGitBack: to, tktGitBackTitle: title }), '', location.href);
    ui.submenu({ lhs: [{ href: to, icon: 'chevron-left', label: title, title: 'Back to ' + title, className: 'tkt-git-back' }] });
  }

  // an element with data-tkt-git, its options as json, gets that card inside it once the page is ready
  function mount() {
    document.querySelectorAll('[data-tkt-git]:not([data-tkt-git-done])').forEach(function (el) {
      var opts = {};
      try { opts = JSON.parse(el.getAttribute('data-tkt-git') || '{}'); } catch (e) {}
      el.setAttribute('data-tkt-git-done', '');
      backEntry(opts.back, opts.back_title);
      var hash = decodeURIComponent(location.hash.slice(1));
      if (TABS.some(function (t) { return t[0] === hash; })) opts.page = hash;
      git(Object.assign({}, opts, { into: el, subtitle: true }));
    });
  }
  function start() { mount(); git.xref.start(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
