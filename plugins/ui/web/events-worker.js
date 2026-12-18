// the events client: one irc connection per browser, shared by every tab and frame, handing each events* line to them all
'use strict';
var ports = [], state = { up: false, channels: [] }, socket = null, wait = 1000;
var LINE = /^(?:@(\S+) )?(?::(\S+) )?(\S+)(?: (.*))?$/;
// the multiline batches under way, by their reference: the channel and the text gathered so far
var batches = {};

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
    // a long event is said as a multiline batch, which comes whole only to a client that asks for it
    send('CAP REQ :message-tags batch draft/multiline');
    send('CAP END');
    send('NICK ' + nick());
    send('USER tktev 0 * :tkt events');
  };
  socket.onmessage = function (m) {
    String(m.data).split(/\r?\n/).forEach(function (line) {
      var p = LINE.exec(line), tags, cmd, args;
      if (!line || !p) return;
      tags = p[1] || '';
      cmd = p[3];
      args = p[4] || '';
      if (cmd === 'PING') send('PONG ' + args);
      else if (cmd === '001') { send('JOIN ' + channels.join(',')); wait = 1000; state.error = null; setUp(true); }
      else if (cmd === '433') send('NICK ' + nick());
      else if (cmd === 'BATCH') {
        // the last parameter may come with a leading colon
        var b = args.split(' ').map(function (a) { return a.replace(/^:/, ''); }), ref = b[0].slice(1), got = batches[ref];
        if (b[0][0] === '+' && b[1] === 'draft/multiline' && /^[#&]events/i.test(b[2] || '')) batches[ref] = { channel: b[2], text: null };
        else if (b[0][0] === '-' && got) { delete batches[ref]; heard(got.channel, got.text || ''); }
      } else if (cmd === 'PRIVMSG') {
        var i = args.indexOf(' :'), said = args.slice(i + 2), into = batches[(/(?:^|;)batch=([^;]+)/.exec(tags) || [])[1]];
        // a batch's pieces are lines of one text, but for one marked to join the piece before it
        if (i > 0 && into) into.text = into.text === null ? said : into.text + (/(?:^|;)draft\/multiline-concat(?:;|=|$)/.test(tags) ? '' : '\n') + said;
        else if (i > 0 && /^[#&]events/i.test(args.slice(0, i))) heard(args.slice(0, i), said);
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
