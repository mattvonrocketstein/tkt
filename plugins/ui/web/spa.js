// the ui plugin's spa page: tkt.ui.spa repaints the main display with a notebook or a console, the view named in the address
(function () {
  'use strict';
  var ui = window.tkt.ui, irc = window.tkt.irc;

  var NOTES = {
    welcome: '## The spa view\n\nThis notebook fills the page between the navbar and the footer. The buttons at the top right repaint it.',
    table: '| # | View | Call |\n| --- | --- | --- |\n| V1 | notebook | `tkt.ui.notebook.spa(opts)` |\n| V2 | console | `tkt.irc.console.spa(opts)` |\n| V3 | plain | `tkt.ui.spa()` |',
  };
  var NOTEBOOK = {
    channel: '#spa-nb', title: 'Notebook',
    topic: 'tkt.ui.notebook.spa: pick a note on the left, or type markdown',
    branches: [{ label: 'Notes', load: function () { return Object.keys(NOTES).map(function (k) { return { label: k, run: 'show ' + k }; }); } }],
    handle: function (line) {
      var m = /^\s*show\s+(\S+)\s*$/.exec(line);
      return m && NOTES[m[1]] ? NOTES[m[1]] : line;
    }
  };
  var CONSOLE = {
    channel: '#spa-echo', title: 'Console',
    topic: 'tkt.irc.console.spa: each line comes back',
    handle: function (line) { return line; }
  };

  function tools(at) {
    return [['notebook', 'Notebook'], ['console', 'Console'], ['plain', 'Plain'], ['tabbed', 'Tabbed']].map(function (p) {
      var b = document.createElement('button');
      b.type = 'button';
      b.textContent = p[1];
      b.disabled = p[0] === at;
      b.addEventListener('click', function () { show(p[0]); });
      return b;
    });
  }

  var views = {
    notebook: function () { return ui.notebook.spa(Object.assign({ tools: tools('notebook') }, NOTEBOOK)); },
    console: function () { return irc.console.spa(Object.assign({ tools: tools('console') }, CONSOLE)); },
    plain: function () {
      ui.spa({ label: 'Plain', tools: tools('plain'), meta: 'the same spec as <code>tkt.ui.card</code> and <code>tkt.ui.modal</code>',
               body: '<p>A <code>tkt.ui.spa(spec)</code> view: a card at the full height of the main display.</p>' });
    },
    tabbed: function () {
      var panels = ['one', 'two', 'three'].map(function (k, i) {
        return '<div class="tkt-tab-panel" data-tab="' + k + '"' + (i ? ' hidden' : '') + '><p>Panel ' + k + '.</p></div>';
      }).join('');
      ui.spa({ label: 'Tabbed: ', tabs: [['one', 'One'], ['two', 'Two', 2], ['three', 'Three']], tools: tools('tabbed'), body: panels });
    }
  };

  function show(name) {
    if (!views[name]) name = 'notebook';
    history.replaceState(null, '', location.pathname + location.search + '#' + name);
    views[name]();
  }
  function start() {
    var named = document.querySelector('[data-nick]');
    if (named) NOTEBOOK.nick = CONSOLE.nick = named.dataset.nick;
    show(location.hash.slice(1));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
