// the wiki index as a ui treegrid: pages from the index's json, folders from their names
(function () {
  'use strict';

  function node(name, path) { return { name: name, path: path, row: null, kids: {} }; }

  function build(rows) {
    var root = node('', '');
    rows.forEach(function (r) {
      var at = root;
      r.page.split('/').forEach(function (part, i, all) {
        var path = all.slice(0, i + 1).join('/');
        at = at.kids[part] = at.kids[part] || node(part, path);
      });
      at.row = r;
    });
    return root;
  }

  // the folder the address's hash narrows the index to, as a wiki chip's folder crumb links it
  function prefix() {
    return (new URLSearchParams(location.hash.slice(1)).get('prefix') || '').replace(/\/+$/, '');
  }

  // the tree's root, or with a prefix that folder as the root, its own page a leaf beside its kids
  function under(root, pre) {
    if (!pre) return root;
    var at = pre.split('/').reduce(function (n, part) { return n && n.kids[part]; }, root), top = node('', '');
    if (!at) return top;
    Object.assign(top.kids, at.kids);
    if (at.row) top.kids[''] = { name: at.name, path: at.path, row: at.row, kids: {} };
    return top;
  }

  function bytes(n) {
    return n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
  }

  // whether a node is a favorite page or a folder holding one
  function fav(n) {
    return !!(n.row && n.row.favorite) || Object.keys(n.kids).some(function (k) { return fav(n.kids[k]); });
  }

  // a page's star, which toggles its favorite metadata and redraws the index
  function star(r, box) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-wiki-fav' + (r.favorite ? ' on' : '');
    b.textContent = r.favorite ? '★' : '☆';
    b.title = r.favorite ? 'Unfavorite' : 'Favorite';
    b.setAttribute('aria-pressed', r.favorite ? 'true' : 'false');
    b.addEventListener('click', async function () {
      b.disabled = true;
      try {
        await window.tkt.rpc.call('wiki.meta_set', { page: r.page, meta: { favorite: !r.favorite } });
        await mount(box);
      } finally { b.disabled = false; }
    });
    return b;
  }

  // a template's copies mark, as its chip shows it, which flips its singleton metadata and redraws the index
  function single(r, box) {
    return window.tkt.ui.wikiSingleton(r.singleton, { save: async function (want) {
      await window.tkt.rpc.call('wiki.meta_set', { page: r.page, meta: { singleton: want } });
      await mount(box);
    } });
  }

  // a page's delete, which retires it after a confirm and redraws the index
  function trash(r, box) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-wiki-del';
    b.title = 'Delete ' + r.page;
    b.appendChild(window.tkt.ui.icon('trash'));
    b.addEventListener('click', async function () {
      b.disabled = true;
      try {
        if (await window.tkt.ui.wikiDelete(r.page)) await mount(box);
      } finally { b.disabled = false; }
    });
    return b;
  }

  function actions(r, box) {
    var s = document.createElement('span');
    s.className = 'tkt-wiki-actions';
    s.append(star(r, box));
    if (r.template) s.append(single(r, box));
    s.append(trash(r, box));
    return s;
  }

  // a page's tags as a wiki chip that edits them in place
  function tags(r) {
    return window.tkt.ui.wiki({ name: r.page, icon: false, label: false, tags: r.tags || [], edit: { tags: {} } });
  }

  // a folder's nodes for the treegrid, favorites first, then folders, each group by name in any case
  function nodes(n, box) {
    var lower = function (a, b) { return a.name.toLowerCase() < b.name.toLowerCase() ? -1 : a.name.toLowerCase() > b.name.toLowerCase() ? 1 : 0; };
    var all = Object.keys(n.kids).map(function (k) { return n.kids[k]; });
    var dir = function (k) { return Object.keys(k.kids).length > 0; };
    var group = function (list) { return list.filter(dir).sort(lower).concat(list.filter(function (k) { return !dir(k); }).sort(lower)); };
    return group(all.filter(fav)).concat(group(all.filter(function (k) { return !fav(k); }))).map(function (k) {
      var r = k.row;
      return {
        name: dir(k) ? k.name : k.path, path: k.path, href: r && r.href, kids: nodes(k, box),
        cells: r ? [tags(r), bytes(r.size), r.edits, { text: window.tkt.ui.ago(r.created), title: r.created }, { text: window.tkt.ui.ago(r.mtime), title: r.mtime }, actions(r, box)] : ['', '', '', '', '', '']
      };
    });
  }

  async function mount(box) {
    // in the page's scope from the start, so the page's outline lamp is drawn before the rows come
    box.dataset.railFold = '';
    var data = await window.tkt.ui.allOf(box.dataset.src);
    window.tkt.ui.treegrid(box, {
      label: 'Wiki pages', key: 'tkt-wiki-tree-open',
      columns: ['Page', 'Tags', 'Size', 'Edits', 'Created', 'Updated', 'Actions'], nodes: nodes(under(build(data), prefix()), box)
    });
  }

  // the submenu's handle as a dropdown: the resource icon and the narrowing page or folder, else Wiki Pages, holding the permalink; what the handle held, the plugin's chip, goes right
  function handle() {
    var ui = window.tkt && window.tkt.ui, bar = ui && ui.submenu && ui.submenu.group && ui.submenu.bar();
    if (!bar || !document.querySelector('.tkt-wtree-box')) return;
    var of = new URLSearchParams(location.search).get('of'), pre = prefix(), all = location.pathname + location.search, at = all + (pre ? location.hash : '');
    var own = bar.handle.querySelector(':scope > .tkt-wiki-handle'), plain = bar.handle.querySelector(':scope > .tkt-list-handle');
    if (own && own.dataset.at === at) return;
    if (own) own.remove();
    if (plain) plain.remove();
    var box = ui.submenu.handle({
      className: 'tkt-wiki-handle', far: 'rhs', label: pre ? pre + '/' : of || 'Wiki Pages',
      title: pre ? 'Wiki pages under ' + pre + '/' : of ? 'Children and instances of ' + of : 'Wiki Pages',
      permalink: { href: at, title: 'Copy this listing’s address' },
      items: pre ? [ui.submenu.item({ href: all, icon: 'list', label: 'All pages', title: 'Every wiki page' })] : []
    });
    box.dataset.at = at;
    janitorMan(ui).draw(JANITOR.urn, JANITOR).then(function (el) { if (el) box.querySelector('.tkt-submenu-group-menu').append(el); });
  }

  // the archive's janitor, the handle's Clean Archive entry: after a confirm its job is started, then its run's page opens
  async function janitor() {
    var ui = window.tkt.ui, run = ((ui._ || {}).HOME || '') + '/ext/tkt/plugin/jobs/run/wiki-archive-janitor';
    if (!await ui.ask({ label: 'Clean Archive', text: 'Retire every page under Archive/? Their history stays in fossil.' })) return;
    var res = await fetch(run, { method: 'POST', headers: { Accept: 'application/json' }, body: new URLSearchParams({ ticket: '', format: 'json' }) });
    var r = await res.json().catch(function () { return {}; });
    if (res.ok && r.url) location.href = r.url;
    else ui.toast('Clean Archive did not start' + (r.error ? ': ' + r.error : ''), 'danger');
  }
  var JANITOR = { name: 'wiki-archive-janitor', label: 'Clean Archive', icon: 'vacuum-cleaner', urn: 'urn:tkt:wiki:' };
  // its action-manager: offered on the index only while Archive/ holds a page, drawn as an entry of the handle's dropdown
  function janitorMan(ui) {
    return ui.actionman('wiki.archive-janitor', {
      when: function () {
        return window.tkt.rpc.call('wiki.list', { prefix: 'Archive' }).then(function (rows) { return rows.some(function (r) { return r.page.indexOf('Archive/') === 0; }); });
      },
      render: function (urn, a) { return ui.submenu.item({ icon: a.icon, label: a.label, title: a.label }); },
      callback: janitor,
    });
  }

  function draw() { document.querySelectorAll('.tkt-wtree-box[data-src]').forEach(mount); }
  function start() {
    draw();
    setTimeout(handle, 0);
    window.addEventListener('load', handle);
    window.addEventListener('hashchange', function () { draw(); handle(); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
