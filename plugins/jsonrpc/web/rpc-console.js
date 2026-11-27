// the console's #rpc channel: each line a method and its params, parsed and called by the page's jsonrpc client
(function () {
  'use strict';

  function shown(result, limit) {
    var lines = (typeof result === 'string' ? result : JSON.stringify(result, null, 2)).split('\n');
    return lines.length > limit ? lines.slice(0, limit).concat(['… ' + (lines.length - limit) + ' more lines']) : lines;
  }

  // a call whose failure reads as the server's own reason, which jsonrpc carries in the error's data
  function call(rpc, method, params) {
    return rpc.call(method, params, { error: false }).catch(function (e) { throw new Error(e.data || e.message); });
  }

  function handle(text) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) throw new Error('no jsonrpc client on this page; is the jsonrpc plugin on?');
    var one = /^\s*help\s+(\S+)\s*$/.exec(text);
    if (one) return describe(one[1]);
    var line = rpc.parse(text);
    if (!line.method || line.method === 'help' || line.method === 'list') {
      return call(rpc, 'rpc.discover', {}).then(function (methods) {
        return ['Type a method and its params, as key=value words or one json object. Methods:']
          .concat(['```'], methods.map(function (m) { return m; }), ['```']).join('\n');
      });
    }
    return call(rpc, line.method, line.params).then(function (result) {
      return ['```json'].concat(shown(result, 60), ['```']).join('\n');
    });
  }

  // the published methods, fetched once the page's scripts have run, so the first word completes without a round trip
  var known = [], about = {};

  // what the server says of one method, from rpc.describe: whether it only reads, needs no params, and its doc
  function describe(m) {
    if (known.indexOf(m) < 0) throw new Error('no method ' + m + '; help lists them');
    var info = Object.assign({ method: m }, about[m] || {}, { call: m + ' key=value …', or: m + ' {json object}' });
    return '```json\n' + JSON.stringify(info, null, 2) + '\n```';
  }

  // the notebook's branches, by the name's first part: a read that needs no params is called, any other shows its help and goes to the message box for its params
  function branches(methods) {
    var groups = {};
    methods.forEach(function (m) { var g = m.split('.')[0]; (groups[g] = groups[g] || []).push(m); });
    return Object.keys(groups).sort().map(function (g) {
      return {
        label: g,
        load: function () {
          return groups[g].map(function (m) {
            var a = about[m] || {};
            return a.read && a.bare ? { label: m, title: a.doc, run: m } : { label: m, title: a.doc || m, run: 'help ' + m, fill: m + ' ' };
          });
        },
      };
    });
  }

  function start() {
    var rpc = window.tkt && window.tkt.rpc, slot = document.querySelector('.tkt-rpc-console');
    var listed = rpc ? rpc.call('rpc.describe', {}, { error: false }).then(function (m) { return m || []; }, function () { return []; }) : Promise.resolve([]);
    var methods = listed.then(function (described) {
      described.forEach(function (d) { about[d.method] = { read: d.read, bare: d.bare, doc: d.doc }; });
      return (known = described.map(function (d) { return d.method; }));
    });
    if (slot) window.tkt.ui.spa(slot);
    if (slot) window.tkt.ui.notebook({
      channel: '#rpc', title: 'RPC console', into: slot, handle: handle, branches: methods.then(branches),
      topic: 'tkt rpc: a method and its params per line; help lists them',
      complete: function () { return ['help'].concat(known); },
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
