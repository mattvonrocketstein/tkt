// one websocket to the events hub, carrying named sockets; opening one by name gives an object shaped like a WebSocket
(function () {
  var TRIES = 8;
  function Mux(url) {
    this.url = url; this.socks = {}; this.next = 1; this.names = []; this.ws = null; this.wait = 1000;
    this.tries = 0; this.failed = false;
    this.onstate = function () {};
    this.watchers = [];
    this.connect();
  }

  // every state change goes to the page's onstate and to each watcher, so a library can listen without taking onstate
  Mux.prototype.state = function (s) {
    this.onstate(s);
    this.watchers.forEach(function (w) { w(s); });
  };

  Mux.prototype.connect = function () {
    var self = this, ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = function () {
      self.state('open');
      Object.keys(self.socks).forEach(function (id) { var s = self.socks[id]; self.frame({ op: 'open', id: id, ch: s.ch, arg: s.arg }); });
    };
    ws.onmessage = function (m) {
      var f; try { f = JSON.parse(m.data); } catch (e) { return; }
      // the hub's first frame, and not the socket opening, is what counts as connected: websocketd accepts a socket even when the hub behind it cannot run
      if (f.op === 'hello') { self.names = f.data || []; self.wait = 1000; self.tries = 0; self.state('hello'); return; }
      var s = self.socks[f.id];
      if (!s) return;
      if (f.op === 'open') { s.readyState = 1; s.fire('open', {}); }
      else if (f.op === 'data') s.fire('message', { data: f.data });
      else if (f.op === 'error') s.fire('error', { message: f.data });
      else if (f.op === 'close') { delete self.socks[f.id]; s.readyState = 3; s.fire('close', {}); }
    };
    ws.onclose = function () {
      // after this many closes in a row with no hello between them the mux gives up, and its sockets close for good
      if (++self.tries >= TRIES) {
        self.failed = true;
        var lost = self.socks;
        self.socks = {};
        Object.keys(lost).forEach(function (id) { lost[id].readyState = 3; lost[id].fire('close', {}); });
        self.state('failed');
        return;
      }
      self.state('closed');
      Object.keys(self.socks).forEach(function (id) { var s = self.socks[id]; s.readyState = 0; s.fire('close', { reconnecting: true }); });
      setTimeout(function () { self.connect(); }, self.wait);
      self.wait = Math.min(self.wait * 2, 30000);
    };
  };

  // a mux that gave up connects again, with its count of tries and its wait started over
  Mux.prototype.retry = function () {
    if (!this.failed) return;
    this.failed = false; this.tries = 0; this.wait = 1000;
    this.connect();
  };

  Mux.prototype.frame = function (f) {
    if (this.ws && this.ws.readyState === 1) this.ws.send(JSON.stringify(f));
  };

  Mux.prototype.open = function (ch, arg) {
    var id = String(this.next++), s = new Sock(this, id, ch, arg);
    this.socks[id] = s;
    if (this.failed) this.retry();
    this.frame({ op: 'open', id: id, ch: ch, arg: arg });
    return s;
  };

  function Sock(mux, id, ch, arg) {
    this.mux = mux; this.id = id; this.ch = ch; this.arg = arg; this.readyState = 0; this.handlers = {};
  }
  Sock.prototype.addEventListener = function (type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); };
  Sock.prototype.fire = function (type, ev) {
    var on = this['on' + type];
    if (on) on.call(this, ev);
    (this.handlers[type] || []).forEach(function (fn) { fn(ev); });
  };
  Sock.prototype.send = function (data) { this.mux.frame({ op: 'data', id: this.id, data: String(data) }); };
  Sock.prototype.close = function () {
    this.mux.frame({ op: 'close', id: this.id });
    delete this.mux.socks[this.id];
    this.readyState = 3;
  };

  globalThis.tktMux = function (url) { return new Mux(url); };
})();
