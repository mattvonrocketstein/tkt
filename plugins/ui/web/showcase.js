// the ui plugin's own page: each data-demo button calls one tkt.ui component
(function () {
  'use strict';
  var ui = window.tktUi;
  var pulsing = false;

  var demos = {
    'toast-info': function () { ui.toast('An info toast', 'info'); },
    'toast-success': function () { ui.toast('A success toast', 'success'); },
    'toast-warning': function () { ui.toast('A warning toast', 'warning'); },
    'toast-danger': function () { ui.toast('A danger toast', 'danger'); },
    'toast-sticky': function () { ui.toast('This one stays until you close it', 'info', 0); },
    progress: async function () {
      var bar = ui.progress(0, 10, { title: 'Demo progress' });
      var msg = document.createElement('div');
      msg.append('Counting to ten', bar.el);
      var t = ui.toast(msg, 'info', 0);
      for (var i = 1; i <= 10; i++) { await new Promise(function (r) { setTimeout(r, 300); }); bar.set(i); }
      setTimeout(t.dismiss, 1200);
    },
    modal: function () {
      var dialog = ui.modal('tkt-ui-demo-modal');
      var title = document.createElement('strong');
      title.textContent = 'A modal';
      var body = document.createElement('p');
      body.textContent = 'Click the backdrop or the close button to dismiss it.';
      dialog.replaceChildren(ui.modalHeader(dialog, title), body);
      dialog.showModal();
    },
    thinking: function () { ui.thinking(); },
    pulse: function () { pulsing = !pulsing; ui.pulse('tkt-ui-pulse', pulsing); },
    'min-open': function () { ui.console.min(Object.assign({}, NOTEBOOK, { channel: '#nb-min', key: 'tkt-ui-nb-min', title: 'Minimal console' })); },
    'min-quake': function () { ui.console.quake.toggle(true); },
    'modal-spec': function () {
      ui.modal({ label: 'A card in a modal: ', tabs: [['a', 'First'], ['b', 'Second']], meta: 'tkt.ui.modal(spec)',
                 body: '<div class="tkt-tab-panel" data-tab="a"><p>The first panel.</p></div><div class="tkt-tab-panel" data-tab="b" hidden><p>The second.</p></div>' }).showModal();
    },
    'spa-card': function () { ui.spa(document.querySelector('.tkt-tab[data-tab="crumbs"]')); },
    'console-run': function () { window.tktConsole.run('#echo', 'help'); },
    'console-say': function () { window.tktConsole.say('#echo', 'the page said this, at ' + new Date().toLocaleTimeString()); },
    'console-modal': function () { window.tkt.irc.console.modal(Object.assign({ key: 'tkt-ui-echo-modal', title: 'Console in a modal' }, ECHO)); },
    'nb-md': function () { window.tktConsole.say('#nb', SAMPLES.markdown); },
    'nb-code': function () { window.tktConsole.say('#nb', SAMPLES.json + '\n\n' + SAMPLES.bash + '\n\n' + SAMPLES.python); },
    'nb-table': function () { window.tktConsole.say('#nb', SAMPLES.table); },
    'nb-run': function () { window.tktConsole.run('#nb', 'show markdown'); },
    'nb-own': function () {
      var n = ++own;
      window.tkt.ui.notebook.modal(Object.assign({}, NOTEBOOK, { channel: '#nb-' + n, key: 'tkt-ui-nb-own-' + n, title: 'Notebook #nb-' + n + ', its own channel' }));
    },
    'nb-pick': function () {
      window.tkt.ui.notebook.pick(Object.assign({}, NOTEBOOK, { key: 'tkt-ui-nb-pick', title: 'Pick a sample' })).then(function (v) {
        ui.toast(v === null ? 'Nothing picked' : 'Picked: ' + (v.label || JSON.stringify(v)), v === null ? 'warning' : 'success');
      });
    },
    'nb-modal': function () { window.tkt.ui.notebook.modal(Object.assign({}, NOTEBOOK, { key: 'tkt-ui-nb-modal', title: 'Notebook in a modal' })); }
  };

  // the notebook's samples, each a markdown reply that exercises the renderer or the highlighter
  var FENCE = '```', own = 0;
  var SAMPLES = {
    markdown: '## A heading\n\nSome *emphasis*, **strong**, `inline code` and a [link](https://fossil-scm.org).\n\n- a list\n- of items\n  - one nested\n\n> a quote',
    json: FENCE + 'json\n{ "id": "74326bb888", "tags": ["irc", "ui"], "open": true, "count": 3 }\n' + FENCE,
    bash: FENCE + 'bash\n# list the open tickets\ntkt list status=Open | head -n 5\n' + FENCE,
    python: FENCE + 'python\ndef greet(name: str) -> str:\n    """Say hello."""\n    return f"hello, {name}"\n' + FENCE,
    table: '| # | Approach | Notes |\n| --- | --- | --- |\n| I1 | per line | easy |\n| I2 | grouped | fences work |',
  };

  // a notebook over the samples: Enter on one shows it; any other line comes back as markdown
  var NOTEBOOK = {
    channel: '#nb', title: 'Notebook',
    topic: 'tkt notebook: pick a sample on the left, or type markdown; show <name> replays one',
    complete: function () { return ['show'].concat(Object.keys(SAMPLES)); },
    branches: [{
      label: 'Samples',
      load: function () { return Object.keys(SAMPLES).map(function (k) { return { label: k, run: 'show ' + k }; }); },
    }],
    handle: function (line) {
      var m = /^\s*show\s+(\S+)\s*$/.exec(line);
      if (m) { if (!SAMPLES[m[1]]) throw new Error('no sample ' + m[1]); return SAMPLES[m[1]]; }
      return line;
    }
  };
  function notebook() {
    var card = document.querySelector('.tkt-ui-notebook');
    if (card) window.tkt.ui.notebook(Object.assign({ into: card }, NOTEBOOK));
  }

  // the #echo channel: a word of help, else each line back, as the base console's demo
  var ECHO = {
    channel: '#echo',
    topic: 'tkt console: this page answers each line; help says how',
    complete: function () { return ['help', 'upper']; },
    handle: function (line) {
      if (!line.trim() || line.trim() === 'help') return 'Each line comes back as it was said; upper <text> shouts it back.';
      var m = /^upper\s+(.*)$/.exec(line);
      return m ? m[1].toUpperCase() : line;
    }
  };
  function echoConsole() {
    var card = document.querySelector('.tkt-ui-console');
    if (card) window.tkt.irc.console(Object.assign({ into: card, title: 'Console' }, ECHO));
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('button[data-demo]');
    if (btn && demos[btn.dataset.demo]) demos[btn.dataset.demo](btn);
  });

  // a mock tree for crumbs, with labels long enough that the line cuts them, and a cards line over the whole page
  function crumbs() {
    var box = document.getElementById('tkt-ui-crumbs');
    if (!box) return;
    var say = function (e, n) { ui.toast('Went to ' + n.label, 'info', 1500); };
    var tree = [
      { label: 'Projects', go: say, children: [{ label: 'tkt', go: say }, { label: 'fossil', go: say }] },
      { label: 'A rather long section title that the line has to cut short', go: say, children: [{ label: 'Part one', go: say }, { label: 'Part two', go: say }] },
      { label: 'Plugins', go: say, children: [{ label: 'ui', go: say }, { label: 'irc', go: say }, { label: 'kanban', go: say }] },
      { label: 'Another long entry, so that hovering it shows the whole title', go: say }
    ];
    var line = ui.crumbs(tree, { title: 'Line:', compact: 2 }), full = ui.crumbs(tree, { title: 'Full:', compact: 0 });
    box.append(line, full);
    ui.cardToc();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', crumbs); else crumbs();

  function icons() {
    var row = document.getElementById('tkt-ui-icons');
    if (!row) return;
    ['info-circle', 'circle-check', 'alert-triangle', 'alert-circle', 'external-link'].forEach(function (n) {
      var i = ui.icon(n);
      i.title = n;
      row.append(i);
    });
    row.append(ui.iconButton('external-link', 'A link button', location.href), ui.copyButton('copied from the ui page', 'Copy some text'));
    var stars = document.getElementById('tkt-ui-stars');
    if (stars) stars.append(ui.stack());
    chips();
  }
  // mock service and model chips, built from objects; nothing here asks a real service for its state
  function chips() {
    var svcs = document.getElementById('tkt-ui-svcs'), models = document.getElementById('tkt-ui-models');
    if (!svcs || !models) return;
    var irc = svcs.dataset.irc, nick = svcs.dataset.nick;
    svcs.append(ui.svc({ name: 'tkt', state: 'up' }),
      ui.svc({ name: 'irc', state: 'up', enabled: 'on', plugin: 'irc', pluginOwn: true }),
      ui.svc({ name: 'ollama', state: 'down', enabled: 'on', plugin: 'inference', chat: '#ollama', irc: irc, nick: nick }),
      ui.svc({ name: 'backup', state: 'off', enabled: 'off', plugin: '' }),
      ui.chip('plugin', { name: 'kanban', enabled: 'on', parts: [['cli', 'main.py'], ['web', 'web.py']] }));
    models.append(ui.model({ id: 'llama3.2:3b', chat: 'llama3', irc: irc, nick: nick }),
      ui.model({ id: 'qwen2.5-coder:7b', chat: 'qwen', irc: irc, nick: nick }),
      ui.model({ id: 'nomic-embed-text' }));
    var tickets = document.getElementById('tkt-ui-tickets');
    if (tickets) tickets.append(ui.ticket({ tkt_uuid: '0123456789abcdef', title: 'A mock open ticket', status: 'Open', severity: 'Minor' }),
      ui.ticket({ id: 'fedcba9876', title: 'A mock closed ticket', status: 'Closed' }));
    var jobs = document.getElementById('tkt-ui-jobs');
    if (jobs) jobs.append(ui.job({ id: 'mock-0001', action: 'groom', state: 'exit 0', href: '#' }),
      ui.job({ id: 'mock-0002', action: 'review', state: 'running', href: '#' }),
      ui.job({ id: 'mock-0003', action: 'build', state: 'exit 2', href: '#' }),
      ui.chip('job', { id: 'mock-0004', action: 'deploy', state: 'died', href: '#' }));
    var wikis = document.getElementById('tkt-ui-wikis');
    if (wikis) wikis.append(ui.wiki({ name: 'SystemDiagrams', date: '2026-11-21', href: '#' }),
      ui.chip('wiki', { name: 'demos/ServeLifecycle', title: 'Serve lifecycle', href: '#' }),
      ui.forum({ id: 'f17eadf19320', title: 'A mock thread', author: 'human', date: '2026-11-22', href: '#' }),
      ui.chip('forum', { id: 'b6420cf7f58f', title: 'A mock thread', reply: true, author: 'human', href: '#' }));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', icons); else icons();
  function consoles() { echoConsole(); notebook(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', consoles); else consoles();
})();
