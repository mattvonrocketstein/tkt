// tkt.ui.instruct, the locbar under instruct://; enter says the instruction into the instruct agent's mchat
(function () {
  'use strict';
  var tkt = window.tkt = window.tkt || {};
  var me = document.currentScript, BASE = me ? me.src.replace(/\/instruct\.js.*$/, '') : '/ext/tkt/plugin/harness';
  var URN = 'urn:tkt:agent:instruct', BARE = { bare: true, pop: 'out' }, loading = null;

  // the mchat widget's script, loaded once on pages that do not already carry it
  function mchat() {
    if (tkt.harness && tkt.harness.mchat) return Promise.resolve(tkt.harness.mchat);
    if (!loading) loading = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = BASE + '/mchat/mchat.js';
      s.onload = function () { resolve(tkt.harness.mchat); };
      s.onerror = function () { loading = null; reject(new Error('cannot load the mchat widget')); };
      document.head.appendChild(s);
    });
    return loading;
  }

  // the urn an instruction is about: the one handed over, else the page's own, else none
  var given = '';
  function about() { return given; }
  function page() { return tkt.ui && tkt.ui.locbar && tkt.ui.locbar.urn ? tkt.ui.locbar.urn() : ''; }
  function run(text) {
    var urn = about();
    // no text opens the agent's mchat and says nothing
    mchat().then(function (m) { return text.trim() ? m.say(URN, text, urn, BARE) : m.open(URN, null, BARE); }).catch(function (err) {
      if (tkt.ui && tkt.ui.toast) tkt.ui.toast('instruct: ' + (err.message || err), { variant: 'error' });
    });
  }
  // tkt.ui.instruct: the composer under instruct://, about the urn handed over, else the page's
  function instruct(urn) {
    var open = document.querySelector('#page-title .tkt-locbar-composer[data-proto=instruct]:not(.tkt-locbar-toast)');
    given = typeof urn === 'string' && urn ? urn : open ? given : page();
    tkt.ui.locbar.activate('instruct');
  }
  // done once the ui plugin's scripts are in, whichever of them this one ran ahead of
  function register() {
    var ui = tkt.ui;
    if (!ui || !ui.locbar || ui.instruct) return;
    ui.locbar.proto('instruct', { run: run, about: about, empty: true });
    ui.instruct = instruct;
  }

  register();
  document.addEventListener('DOMContentLoaded', register);
  window.addEventListener('load', register);
})();
