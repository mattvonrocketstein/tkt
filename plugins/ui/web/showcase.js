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
    var poly = document.getElementById('tkt-ui-poly'), polyBig = document.getElementById('tkt-ui-poly-big');
    if (poly) ['cube-spin-fast', 'icosahedron', 'stella-octangula', 'stella-octangula-spin-fast', 'stellated-rhombic-dodecahedron-spin-fast',
      'tesseract-spill-stretch-wide-rapid', 'tesseract-spill-think-rapid', 'pentachoron-deep-zoom-rapid', '16-cell-deep-zoom-rapid', '16-cell-deep-tumble-zoom-rapid'
    ].forEach(function (n, k) { zooCell('poly-' + n, k, [poly, polyBig]); });
    polyFx();
    var stars = document.getElementById('tkt-ui-stars');
    if (stars) stars.append(ui.stack());
  }
  // one icon of a zoo, in a cell per row, clicked to copy its name
  function zooCell(name, k, rows) {
    rows.forEach(function (row) {
      if (!row) return;
      var cell = document.createElement('span');
      cell.className = 'tkt-ui-poly-cell tkt-tone-' + ['info', 'success', 'warning', 'danger'][k % 4];
      cell.title = name;
      cell.dataset.k = k;
      if (k % 2 === 0) cell.style.animationDelay = '-1.8s';
      var icon = ui.icon(name);
      cell.append(icon);
      if (/-(lazy|slow|fast|rapid)$/.test(name)) {
        cell.dataset.anim = '1';
        icon.stop();
        cell.addEventListener('mouseenter', function () { if (!zooMotionMode()) icon.loop(); });
        cell.addEventListener('mouseleave', function () { if (!zooMotionMode()) icon.stop(); });
        zooSeen().observe(cell);
      }
      cell.addEventListener('click', function () {
        if (cell.dataset.anim) icon.play();
        var text = zooSnippet(cell, name);
        ui.copy(text).then(function (ok) {
          ui.toast(ok ? 'copied ' + (text === name ? name : name + ' with its effects') : 'copy failed', ok ? 'success' : 'danger', 1500);
        });
      });
      row.append(cell);
    });
  }
  // the zoo's motion: empty plays an icon only while hovered, loop plays those on screen, stop holds stills
  function zooMotionMode() {
    var zoo = document.getElementById('tkt-ui-poly-zoo');
    return zoo ? zoo.dataset.motion || '' : '';
  }
  // animated cells on screen loop when the zoo loops; off screen they hold their stills, so the page draws only what shows
  var seen = null;
  function zooSeen() {
    seen = seen || new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        e.target.dataset.seen = e.isIntersecting ? '1' : '';
        if (zooMotionMode() === 'loop') e.target.firstChild[e.isIntersecting ? 'loop' : 'stop']();
      });
    });
    return seen;
  }
  function zooMotion() {
    var mode = zooMotionMode();
    document.querySelectorAll('#tkt-ui-poly-zoo .tkt-ui-poly-cell[data-anim]').forEach(function (c) {
      var i = c.firstChild;
      if (mode === 'loop' && c.dataset.seen) i.loop();
      else i.stop();
    });
  }
  function zooPlayOnce() {
    document.querySelectorAll('#tkt-ui-poly-zoo .tkt-ui-poly-cell[data-anim][data-seen]').forEach(function (c) { c.firstChild.play(); });
  }
  // a tkt.ui.icon call for the cell, wrapped with its effects when any is on, sized as drawn here
  function zooSnippet(cell, name) {
    var zoo = document.getElementById('tkt-ui-poly-zoo'), k = +cell.dataset.k, mode = zoo.dataset.color, o = [];
    var px = Math.round(cell.querySelector('.tkt-ui-icon').getBoundingClientRect().width);
    if (px !== 24) o.push('size: ' + px);
    if (mode === 'tones') o.push("tone: '" + ['info', 'success', 'warning', 'danger'][k % 4] + "'");
    if (mode === 'status') o.push("color: 'var(--tkt-status-" + ['ok', 'bad', 'idle'][k % 3] + ")'");
    if (mode === 'lamp') o.push("color: 'var(--tkt-lamp-" + (k % 6 + 1) + ")'");
    if (mode === 'pick') { var p = zooPick(zoo.dataset.pick); o.push(p.tone ? "tone: '" + p.tone + "'" : "color: 'var(" + p.v + ")'"); }
    var glow = [zoo.dataset.glow, zoo.dataset.hoverGlow && 'hover'].filter(Boolean).join(' ');
    if (glow) o.push("glow: '" + glow + "'");
    var shade = [zoo.dataset.pencil && 'pencil', zoo.dataset.shade].filter(Boolean).join(' ');
    if (shade) o.push("shade: '" + shade + "'");
    if (zoo.dataset.breathe) { o.push('breathe: true'); if (cell.style.animationDelay) o.push("delay: '" + cell.style.animationDelay + "'"); }
    return "tkt.ui.icon('" + name + "'" + (o.length ? ', {' + o.join(', ') + '}' : '') + ')';
  }
  // put the zoo's glow and breathe on each cell, as the classes a snippet carries
  function zooApply() {
    var zoo = document.getElementById('tkt-ui-poly-zoo');
    zoo.querySelectorAll('.tkt-ui-poly-cell').forEach(function (c) {
      ['faint', 'lit', 'bright'].forEach(function (g) { c.classList.toggle('tkt-glow-' + g, zoo.dataset.glow === g); });
      c.classList.toggle('tkt-glow-hover', !!zoo.dataset.hoverGlow);
      c.classList.toggle('tkt-lamp', !!zoo.dataset.breathe);
      c.classList.toggle('tkt-shade', !!zoo.dataset.shade);
      c.classList.toggle('tkt-pencil', !!zoo.dataset.pencil);
      var pick = zoo.dataset.color === 'pick' ? zooPick(zoo.dataset.pick) : null, tone = pick && pick.tone || TONES[c.dataset.k % 4];
      TONES.forEach(function (t) { c.classList.toggle('tkt-tone-' + t, t === tone); });
      c.style.color = pick ? (pick.tone ? 'var(--tkt-accent)' : 'var(' + pick.v + ')') : '';
    });
    document.querySelectorAll('#tkt-ui-poly-fx .tkt-ui-swatch').forEach(function (s) {
      s.setAttribute('aria-pressed', String(zoo.dataset.color === 'pick' && zoo.dataset.pick === s.dataset.pick));
    });
  }
  var TONES = ['info', 'success', 'warning', 'danger'];
  // the theme's palette, by name: a tone sets the accent through its class, the rest are color variables
  var PALETTE = TONES.map(function (t) { return 'tone:' + t; })
    .concat(['ok', 'bad', 'idle'].map(function (s) { return '--tkt-status-' + s; }))
    .concat([1, 2, 3, 4, 5, 6].map(function (n) { return '--tkt-lamp-' + n; }))
    .concat([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(function (n) { return '--tkt-pop-' + n; }));
  function zooPick(key) {
    return key && key.indexOf('tone:') === 0 ? { tone: key.slice(5) } : { v: key };
  }
  // one swatch per palette color, painted from the theme so it follows light and dark
  function polyPalette(bar, zoo) {
    var row = document.createElement('span');
    row.className = 'tkt-ui-palette';
    PALETTE.forEach(function (key) {
      // the pops break out of the theme, so they start a row of their own
      if (key === '--tkt-pop-1') {
        bar.append(row);
        row = document.createElement('span');
        row.className = 'tkt-ui-palette tkt-ui-palette-pops';
      }
      var p = zooPick(key), s = document.createElement('button');
      s.type = 'button';
      s.className = 'tkt-ui-swatch' + (p.tone ? ' tkt-tone-' + p.tone : '');
      s.dataset.pick = key;
      s.title = p.tone ? p.tone + ' tone' : p.v.replace('--tkt-', '');
      s.style.background = p.tone ? 'var(--tkt-accent)' : 'var(' + p.v + ')';
      s.addEventListener('click', function () {
        var off = zoo.dataset.color === 'pick' && zoo.dataset.pick === key;
        if (off) { delete zoo.dataset.color; delete zoo.dataset.pick; } else { zoo.dataset.color = 'pick'; zoo.dataset.pick = key; }
        bar.querySelectorAll('button[data-group=color]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.textContent === 'ink')); });
        zooApply();
      });
      row.append(s);
    });
    bar.append(row);
  }
  // toggles for the poly zoo: each group of buttons sets one data attribute on the zoo, a second click on a toggle clears it
  function polyFx() {
    var bar = document.getElementById('tkt-ui-poly-fx'), zoo = document.getElementById('tkt-ui-poly-zoo');
    if (!bar || !zoo) return;
    [['color', [['ink', ''], ['tones', 'tones'], ['status', 'status'], ['lamp', 'lamp']]],
      ['glow', [['no glow', ''], ['faint', 'faint'], ['lit', 'lit'], ['bright', 'bright']]],
      ['hoverGlow', [['glow on hover', '1']]],
      ['shade', [['flat', ''], ['shaded', 'shade']]],
      ['pencil', [['pencil', '1']]],
      ['breathe', [['breathe', '1']]],
      ['motion', [['on hover', ''], ['loop', 'loop'], ['play once', 'play'], ['stop', 'stop']]]
    ].forEach(function (g) {
      var key = g[0], btns = g[1].map(function (o) {
        var b = document.createElement('button');
        b.type = 'button';
        b.textContent = o[0];
        b.setAttribute('aria-pressed', String(o[1] === ''));
        b.addEventListener('click', function () {
          // play once is an action, not a mode, so hover and the other modes stay as they are
          if (key === 'motion' && o[1] === 'play') return zooPlayOnce();
          var on = g[1].length > 1 || b.getAttribute('aria-pressed') !== 'true';
          if (on && o[1]) zoo.dataset[key] = o[1]; else delete zoo.dataset[key];
          // ink draws in the picked swatch's color when there is one
          if (key === 'color' && !o[1] && zoo.dataset.pick) zoo.dataset.color = 'pick';
          btns.forEach(function (x) { x.setAttribute('aria-pressed', String(x === b ? on : false)); });
          if (g[1].length > 1 && !o[1]) b.setAttribute('aria-pressed', 'true');
          if (key === 'motion') zooMotion();
          else zooApply();
        });
        b.dataset.group = key;
        bar.append(b);
        return b;
      });
    });
    polyPalette(bar, zoo);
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
      ui.wiki({ name: 'demos/ClickToRename', href: '#', edit: { name: { save: function () { return Promise.resolve(); } } } }),
      ui.forum({ id: 'f17eadf19320', title: 'A mock thread', author: 'human', date: '2026-11-22', href: '#' }),
      ui.chip('forum', { id: 'b6420cf7f58f', title: 'A mock thread', reply: true, author: 'human', href: '#' }));
  }
  function marks() { icons(); chips(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', marks); else marks();
  function consoles() { echoConsole(); notebook(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', consoles); else consoles();
})();
