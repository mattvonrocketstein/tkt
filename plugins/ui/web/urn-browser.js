// tkt.urn.browser, a notebook whose tree is the urn kinds and their ids: the cursor's urn so far goes into the message box, and a line sent is resolved
(function () {
  'use strict';

  var HELP = [
    'Move through the tree: the urn so far is in the message box, ready to finish and send.',
    '  <urn>          what it names, as its kind shows it',
    '  kinds          the kinds, and whether each resolves',
  ].join('\n');

  function fence(s, lang) { return '```' + (lang || '') + '\n' + s + '\n```'; }

  function call(method, params) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return Promise.reject(new Error('no jsonrpc client on this page; is the jsonrpc plugin on?'));
    return rpc.call(method, params, { error: false }).catch(function (e) { throw new Error(e.data || e.message); });
  }

  var known = null;
  function kinds() { return known || (known = call('ui.urns', {})); }

  function handle(line) {
    var text = line.trim().replace(/^show\s+/, '');
    if (!text || text === 'help') return fence(HELP);
    if (text === 'kinds') return kinds().then(function (all) { return fence(JSON.stringify(all, null, 2), 'json'); });
    return call('ui.resolve', { urn: text }).then(function (r) { return '`' + r.urn + '`\n\n' + fence(r.text); });
  }

  // the page's one urn socket on the hub, ui's socket opened with the arg urn: a line out is a folder's id, a line back its listing
  var hubSock = null, waiting = {};
  function hubList(under) {
    if (!hubSock) {
      hubSock = window.tkt.ui.hub().then(function (mux) {
        return new Promise(function (ok, fail) {
          var sock = mux.open('ui', 'urn');
          sock.onopen = function () { ok(sock); };
          sock.onerror = function (e) { fail(new Error(e.message || 'the hub refused the urn socket')); };
          sock.onmessage = function (e) {
            var got = JSON.parse(e.data), w = waiting[got.under];
            delete waiting[got.under];
            if (w) (got.error ? w.fail(new Error(got.error)) : w.ok(got.items));
          };
          sock.onclose = function (e) { if (!e.reconnecting) hubSock = null; };
        });
      });
      hubSock.catch(function () { hubSock = null; });
    }
    return hubSock.then(function (sock) {
      return new Promise(function (ok, fail) { waiting[under] = { ok: ok, fail: fail }; sock.send(under); });
    });
  }

  // the tops this page answers with no call: src's browsable providers
  var TOPS = { src: [{ id: 'fs::', label: 'fs', title: 'files on disk below the tracker', branch: true }] };

  // what a kind lists under an id, or at its top: each a leaf, or a branch that lists the next step down
  function listed(kind, under) {
    var base = 'urn:tkt:' + kind + ':';
    var got = !under && TOPS[kind] ? Promise.resolve(TOPS[kind])
      : kind === 'src' ? hubList(under) : call('ui.urns', under ? { kind: kind, under: under } : { kind: kind });
    return got.then(function (ids) {
      return ids.map(function (it) {
        var urn = base + window.tkt.urn.encode(it.id), label = it.label || it.id;
        if (it.branch) return { label: label, title: it.title || urn, path: base + it.id, load: function () { return listed(kind, it.id); } };
        return { label: label, title: it.title || urn, path: urn, run: urn, pick: { kind: kind, ref: urn, item: it } };
      });
    });
  }

  function branches() {
    return kinds().then(function (all) {
      return all.map(function (k) {
        return { label: k.kind, path: 'urn:tkt:' + k.kind + ':', load: function () { return listed(k.kind, ''); } };
      });
    });
  }

  var opts = {
    channel: '#urn', title: 'URN browser', handle: handle,
    topic: 'tkt urns: walk the tree, finish the urn in the message box, send it to resolve',
    complete: function () { return ['help', 'kinds']; },
  };

  var urn = (window.tkt = window.tkt || {}).urn = window.tkt.urn || {};
  urn.browser = function (more) { return window.tkt.ui.notebook(Object.assign({ branches: branches() }, opts, more)); };
  // a selector modal over the same tree as a promise of the picked urn's kind, ref and listing, or null; nav is a urn's text after urn:tkt:, opened as deep as it goes and the rest narrowing that branch, focus hears each node the cursor reaches
  urn.pick = function (more) {
    more = Object.assign({}, more);
    var target = more.nav ? 'urn:tkt:' + more.nav + (String(more.nav).indexOf(':') < 0 ? ':' : '') : '';
    delete more.nav;
    // each pick starts from a fresh tree, so a picker closed earlier leaves no open branches or cursor behind
    var old = document.querySelector('dialog[data-selector-key="' + (more.key || 'tkt-urn-pick') + '"]');
    if (old && !old.open) old.remove();
    var got = window.tkt.ui.selector.pick(Object.assign({ key: 'tkt-urn-pick', title: 'Pick a URN', branches: branches() }, more));
    var dialog = document.querySelector('dialog[data-selector-key="' + (more.key || 'tkt-urn-pick') + '"]');
    if (target && dialog && dialog.tktSelector) dialog.tktSelector.reveal(target);
    return got;
  };

  function start() {
    var card = document.querySelector('.tkt-ui-urn');
    if (card) { window.tkt.ui.spa(card); urn.browser({ into: card }); }
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
