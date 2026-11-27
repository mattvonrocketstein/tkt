// the events client: one irc connection per browser, shared by every tab and frame, handing each events* line to them all
'use strict';
var ports = [], state = { up: false, channels: [] }, socket = null, wait = 1000;
var LINE = /^(?:@\S+ )?(?::(\S+) )?(\S+)(?: (.*))?$/;

function tell(msg) {
  ports.forEach(function (p) { p.postMessage(msg); });
}
function add(port) {
  ports.push(port);
  port.onmessage = function (m) { if (m.data && m.data.type === 'config') configure(m.data.server); };
  port.postMessage({ type: 'state', state: state });
}
function setUp(up) {
  state.up = up;
  tell({ type: 'state', state: state });
}

// a minified json line in an events channel becomes an event, with the channel it came on
function heard(channel, text) {
  var e;
  try { e = JSON.parse(text); } catch (err) { return; }
  if (!e || typeof e !== 'object' || Array.isArray(e)) return;
  e.channel = channel;
  tell({ type: 'event', event: e });
}

function nick() {
  return 'tkt-ev-' + Math.random().toString(36).slice(2, 8);
}

function open(url, channels) {
  socket = new WebSocket(url);
  function send(line) { socket.send(line); }
  socket.onopen = function () {
    send('NICK ' + nick());
    send('USER tktev 0 * :tkt events');
  };
  socket.onmessage = function (m) {
    String(m.data).split(/\r?\n/).forEach(function (line) {
      var p = LINE.exec(line), args;
      if (!line || !p) return;
      args = p[3] || '';
      if (p[2] === 'PING') send('PONG ' + args);
      else if (p[2] === '001') { send('JOIN ' + channels.join(',')); wait = 1000; state.error = null; setUp(true); }
      else if (p[2] === '433') send('NICK ' + nick());
      else if (p[2] === 'PRIVMSG') {
        var i = args.indexOf(' :');
        if (i > 0 && /^[#&]events/i.test(args.slice(0, i))) heard(args.slice(0, i), args.slice(i + 2));
      }
    });
  };
  socket.onclose = function () {
    socket = null;
    setUp(false);
    later('closed');
  };
}

// a page hands over the irc plugin's gamja config, which names ergo's websocket and the channels
var server = null;
function configure(c) {
  if (server || !c || !c.url) return;
  server = c;
  var channels = (c.autojoin || []).filter(function (n) { return /^[#&]events/i.test(n); });
  state.channels = channels.length ? channels : ['#events', '#events-all'];
  connect();
}
function connect() {
  try { open(server.url, state.channels); } catch (err) { later(err); }
}
function later(err) {
  state.error = err ? String(err.message || err) : 'closed';
  tell({ type: 'state', state: state });
  setTimeout(connect, wait);
  wait = Math.min(wait * 2, 60000);
}

// a shared worker gets a port per tab or frame; a dedicated one, the fallback, has just its own page
if (typeof SharedWorkerGlobalScope !== 'undefined' && self instanceof SharedWorkerGlobalScope) {
  self.onconnect = function (e) { add(e.ports[0]); };
} else {
  add(self);
}
