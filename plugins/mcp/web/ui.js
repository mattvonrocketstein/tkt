// an MCP client over the hub's mcp socket: one method per MCP request, each a promise of its result
(function () {
  function Client(sock) {
    var self = this;
    this.sock = sock; this.next = 1; this.waiting = {}; this.info = null;
    this.ready = new Promise(function (ok, fail) {
      sock.addEventListener('open', function () { self.initialize().then(ok, fail); });
      sock.addEventListener('error', function (e) { fail(new Error(e.message || 'the mcp socket failed')); });
    });
    sock.addEventListener('message', function (m) {
      var msg; try { msg = JSON.parse(m.data); } catch (e) { return; }
      var w = self.waiting[msg.id];
      if (!w) return;
      delete self.waiting[msg.id];
      if (msg.error) w.fail(new Error(msg.error.message || JSON.stringify(msg.error)));
      else w.ok(msg.result || {});
    });
  }

  Client.prototype.request = function (method, params) {
    var self = this, id = this.next++;
    return new Promise(function (ok, fail) {
      self.waiting[id] = { ok: ok, fail: fail };
      self.sock.send(JSON.stringify({ jsonrpc: '2.0', id: id, method: method, params: params || {} }));
    });
  };

  Client.prototype.notify = function (method, params) {
    this.sock.send(JSON.stringify({ jsonrpc: '2.0', method: method, params: params || {} }));
  };

  Client.prototype.initialize = function () {
    var self = this;
    return this.request('initialize', {
      protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'tkt-mcp-ui', version: '1' },
    }).then(function (info) { self.info = info; self.notify('notifications/initialized'); return info; });
  };

  // a list request followed through its pages, as one array of the field it names
  Client.prototype.all = function (method, field) {
    var self = this, out = [];
    function page(cursor) {
      return self.request(method, cursor ? { cursor: cursor } : {}).then(function (r) {
        out = out.concat(r[field] || []);
        return r.nextCursor ? page(r.nextCursor) : out;
      });
    }
    return page();
  };

  Client.prototype.ping = function () { return this.request('ping'); };
  Client.prototype.listTools = function () { return this.all('tools/list', 'tools'); };
  Client.prototype.callTool = function (name, args) { return this.request('tools/call', { name: name, arguments: args || {} }); };
  Client.prototype.listPrompts = function () { return this.all('prompts/list', 'prompts'); };
  Client.prototype.getPrompt = function (name, args) { return this.request('prompts/get', { name: name, arguments: args || {} }); };
  Client.prototype.listResources = function () { return this.all('resources/list', 'resources'); };
  Client.prototype.listResourceTemplates = function () { return this.all('resources/templates/list', 'resourceTemplates'); };
  Client.prototype.readResource = function (uri) { return this.request('resources/read', { uri: uri }); };
  Client.prototype.close = function () { this.sock.close(); };

  // the page's one client on its hub, resolving once the session is initialized; a failure lets the next call try again
  var shared = null;
  globalThis.tktMcp = function () {
    if (shared) return shared;
    shared = window.tktUi.hub().then(function (mux) {
      var c = new Client(mux.open('mcp'));
      return c.ready.then(function () { return c; });
    });
    shared.catch(function () { shared = null; });
    return shared;
  };
})();
