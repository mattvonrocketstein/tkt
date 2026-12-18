// tkt.wiki.ui: what the wiki plugin's script actions run on a wiki page
(function () {
  window.tkt = window.tkt || {};
  var wiki = window.tkt.wiki = window.tkt.wiki || {};
  var ui = wiki.ui = wiki.ui || {};

  function siteHome() { return ((window.tkt.ui || {})._ || {}).HOME || ''; }

  // a template cloned into a new page, its template sync job started and handed to the page it then opens
  ui.clone_create = async function (ctx, log) {
    var rpc = window.tkt.rpc;
    var home = siteHome();
    var post = function (fields) {
      return fetch(home + '/ext/tkt/plugin/jobs/run/wiki-template-sync', {
        method: 'POST',
        headers: { Accept: 'application/json' },
        body: new URLSearchParams(Object.assign({ ticket: '', format: 'json' }, fields))
      });
    };
    var probe = await post({ check: '1' });
    if (!probe.ok) throw new Error('nothing was made: ' + await probe.text());
    log.info('cloning template ' + ctx.wiki_page, { template: ctx.wiki_page });
    var made = await rpc.call('wiki.template_clone', { name: ctx.wiki_page });
    var page = typeof made === 'string' ? made : made.result || made.page;
    log.info('made page ' + page, { page: page });
    var run = await post({ wiki_page: page });
    if (!run.ok) throw new Error(page + ' was made, but its fill job did not start: ' + await run.text());
    var started = await run.json(), job = started.job;
    log.info('filling it as job ' + job, { action: 'wiki-template-sync', job: job, page: page });
    log.handoff(started, 'Sync With Template: ' + page);
    log.info('opening ' + page);
    location.href = home + '/wiki?name=' + encodeURIComponent(page);
  };

  // the page-links job for a renamed page, handed to the next page, which follows it in a console toast
  function relink(page) {
    var home = siteHome();
    var body = new URLSearchParams({ ticket: '', wiki_page: page, format: 'json' }), jobs = window.tkt.jobs;
    return fetch(home + '/ext/tkt/plugin/jobs/run/page-links', { method: 'POST', headers: { Accept: 'application/json' }, body: body })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (got) { if (got && got.job && jobs && jobs.handoff) jobs.handoff(got, 'Update Links: ' + page); })
      .catch(function () {});
  }

  // a wiki page's rename editor for the locbar: its chip, the name edited in place and saved as a move, then its links job started and the browser on the new name
  function renamer(page) {
    var t = window.tkt.ui, chip = t.wiki({ name: page, icon: false, edit: { name: { save: function (want) {
      var note = t.toast('Renaming ' + page + ' to ' + want + '…', 'info', 0), to = new URL(location.href);
      to.searchParams.set('name', want);
      return t.wikiMove(page, want).then(function () { return relink(want); }).then(function () { location.replace(to.pathname + to.search); }, function (e) {
        if (note) note.dismiss();
        throw e;
      });
    } } } });
    return { chip: chip, field: chip.querySelector('.tkt-wiki-name-edit') };
  }

  // a star after the page's title that shows and toggles its favorite metadata
  ui.star = async function (title) {
    var page = new URLSearchParams(location.search).get('name');
    if (!page || title.querySelector('.tkt-wiki-fav')) return;
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-wiki-fav';
    title.appendChild(b);
    var draw = function (on) {
      b.classList.toggle('on', on);
      b.textContent = on ? '★' : '☆';
      b.title = on ? 'Unfavorite' : 'Favorite';
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    };
    var on = false;
    try { on = !!(await window.tkt.rpc.call('wiki.meta', { page: page })).favorite; } catch (e) {}
    draw(on);
    b.addEventListener('click', async function () {
      b.disabled = true;
      try {
        var meta = await window.tkt.rpc.call('wiki.meta_set', { page: page, meta: { favorite: !on } });
        on = !!meta.favorite;
        draw(on);
      } finally { b.disabled = false; }
    });
  };

  function start() {
    var t = window.tkt.ui;
    if (t && t.rsrc && t.rsrc.renamer) t.rsrc.renamer('wiki', renamer);
    var find = function () { return document.querySelector('h2.tkt-rsrc-title[data-kind="wiki"]'); };
    if (find()) return ui.star(find());
    var watch = new MutationObserver(function () { if (find()) { watch.disconnect(); ui.star(find()); } });
    watch.observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
