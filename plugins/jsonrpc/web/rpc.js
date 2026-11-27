// a JSON-RPC 2.0 client for every page, posting to the jsonrpc plugin's endpoint beside this script
(function () {
  'use strict';
  var script = document.currentScript;
  var endpoint = script ? script.src.replace(/\/rpc\.js(\?.*)?$/, '') : '';
  var seq = 0;

  function RpcError(err) {
    var e = new Error(err && err.message || 'rpc error');
    e.name = 'RpcError';
    e.code = err && err.code;
    e.data = err && err.data;
    return e;
  }

  function post(body) {
    return fetch(endpoint, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(body)
    }).then(function (r) {
      if (r.status === 204) return null;
      if (!r.ok) throw RpcError({ code: r.status, message: 'http ' + r.status });
      return r.json();
    });
  }

  function request(method, params, notify) {
    var req = { jsonrpc: '2.0', method: method, params: params || {} };
    if (!notify) req.id = ++seq;
    return req;
  }

  function settle(res) {
    if (res && res.error) throw RpcError(res.error);
    return res && res.result;
  }

  // a notice through the ui plugin, when that is on the page
  function toast(msg, variant) {
    var ui = window.tktUi;
    if (ui && ui.toast && msg) ui.toast(msg, variant, variant === 'danger' ? 8000 : undefined);
  }

  // opts.success is a message, or a function of the result giving one; opts.error prefixes the error's toast, and false silences it
  function report(method, opts, p) {
    opts = opts || {};
    return p.then(function (result) {
      toast(typeof opts.success === 'function' ? opts.success(result) : opts.success, 'success');
      return result;
    }, function (e) {
      if (opts.error !== false) toast((opts.error || method + ' failed') + ': ' + (e.data || e.message), 'danger');
      throw e;
    });
  }

  var rpc = {
    endpoint: endpoint,
    toast: toast,
    call: function (method, params, opts) { return report(method, opts, post(request(method, params)).then(settle)); },
    notify: function (method, params) { return post(request(method, params, true)).then(function () {}); },
    // each call a pair of method and params; resolves to one result-or-error object per call, in the same order
    batch: function (calls) {
      var reqs = calls.map(function (c) { return request(c[0], c[1]); });
      return post(reqs).then(function (out) {
        var byId = {};
        (out || []).forEach(function (r) { byId[r.id] = r; });
        return reqs.map(function (q) {
          var r = byId[q.id];
          return r && r.error ? { error: RpcError(r.error) } : { result: r && r.result };
        });
      });
    },
    discover: function () { return rpc.call('rpc.discover'); },
    // a typed line: a method, then key=value words or one json object; a value is json only when it reads as an object, list, string or literal
    parse: function (line) {
      var words = String(line || '').trim().split(/\s+/).filter(Boolean);
      var method = words.shift() || '', text = words.join(' '), params = {};
      if (text.charAt(0) === '{') return { method: method, params: JSON.parse(text) };
      words.forEach(function (word) {
        var i = word.indexOf('=');
        if (i <= 0) throw new Error('Expected key=value, got "' + word + '"');
        var value = word.slice(i + 1);
        params[word.slice(0, i)] = /^[[{"]|^(true|false|null)$/.test(value) ? JSON.parse(value) : value;
      });
      return { method: method, params: params };
    }
  };

  // dotted method names as property paths, so the tkt namespace reads like the command line
  function space(prefix) {
    if (typeof Proxy === 'undefined') return {};
    return new Proxy(function () {}, {
      get: function (_, key) { return typeof key === 'string' ? space(prefix ? prefix + '.' + key : key) : undefined; },
      apply: function (_, __, args) { return rpc.call(prefix, args[0]); }
    });
  }
  rpc.tkt = space('tkt');

  window.tkt = window.tkt || {};
  window.tkt.rpc = window.tktRpc = rpc;
})();
