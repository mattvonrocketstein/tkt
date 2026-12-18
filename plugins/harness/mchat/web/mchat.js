// the one mchat widget: every mchat the service holds as a direct chat in a console, its #mchat channel the list of them
(function () {
  var tkt = window.tkt = window.tkt || {};
  tkt.harness = tkt.harness || {};
  if (tkt.harness.mchat) return;
  var me = document.currentScript, BASE = me ? me.src.replace(/\/mchat\.js.*$/, '') : '';
  var HOME = BASE.replace(/\/ext\/tkt\/plugin\/harness\/mchat$/, '');
  var GAMJA = HOME + '/ext/tkt/plugin/ui/vendor/gamja/index.html';
  var LOBBY = '#mchat', KEY = 'tkt-mchat';
  // this page's client id, so its own lines, which gamja already shows, are not shown twice
  var ME = 'web-' + Math.random().toString(36).slice(2, 8);
  var known = {}, sock = null, widget = null;

  function send(msg) { return connect().then(function (s) { s.send(JSON.stringify(msg)); }); }

  function connect() {
    if (sock) return sock;
    sock = window.tktUi.hub().then(function (mux) {
      var s = mux.open('harness/mchat', '');
      s.onmessage = function (e) { var m; try { m = JSON.parse(e.data); } catch (err) { return; } got(m); };
      s.onclose = function (e) { thinking(null); if (!e || !e.reconnecting) sock = null; };
      // a frame sent before the hub opens the socket is lost, so it is handed out once open
      return s.readyState === 1 ? s : new Promise(function (resolve) { s.addEventListener('open', function () { resolve(s); }); });
    });
    return sock;
  }

  function con() { return window.tktConsole; }

  // a model's urn as the widget names its chat, model:<backend>:<model>, and back
  function short(urn) { return String(urn).replace(/^urn:tkt:/, ''); }
  function full(name) { return /^urn:/.test(name) ? name : 'urn:tkt:' + name; }

  // the page's own urn, for what is typed to an agent; a model's mchat is told of none
  function here(urn) {
    var bar = window.tkt.ui && window.tkt.ui.locbar;
    return /^urn:tkt:agent:/.test(urn) && bar && bar.urn ? bar.urn() : '';
  }
  function add(urn) {
    if (known[urn] || !con()) return;
    known[urn] = true;
    con().channel(short(urn), function (text) { send({ op: 'say', urn: urn, text: text, about: here(urn), by: nick(), client: ME }); },
                  { query: true, clear: function () { return send({ op: 'clear', urn: urn, client: ME }); } });
  }

  // the person, as the page names them from fossil's user, else Human
  function nick() {
    var at = document.querySelector('[data-nick]');
    return String((at && at.dataset.nick) || 'Human').replace(/[^A-Za-z0-9_-]/g, '') || 'Human';
  }

  function show(urn, said) {
    if (said.client === ME) return;
    if (said.who === urn) con().say(short(urn), said.text);
    else con().say(short(urn), said.text, said.who);
  }

  // what the service says before the widget's frame has connected is held, since the console drops lines no frame hears
  var held = [], holding = null;
  function got(m) {
    if (!con()) return;
    if (held.length || !con().connected()) {
      held.push(m);
      if (!holding) holding = setInterval(function () {
        if (!con().connected()) return;
        clearInterval(holding); holding = null;
        held.splice(0).forEach(heard);
      }, 100);
      return;
    }
    heard(m);
  }

  // what a turn thinks and says as it comes, each line said in a console toast its first line opens; the toast ends with the turn
  var toasts = {};
  function thought(m) {
    var ui = window.tktUi, id = short(m.urn), agent = /^agent:/.test(id);
    if (!(ui.console && ui.console.toast)) return;
    if (!toasts[m.urn]) toasts[m.urn] = ui.console.toast(null, { label: 'mchat ' + id, key: KEY + '-' + id, agent: agent ? id.slice(6) : undefined, model: agent ? undefined : id.slice(6), on: m.about || undefined, ceiling: 0 }, 8000);
    toasts[m.urn].say(m.text);
  }
  function settled(urn, ok, why) {
    var t = toasts[urn];
    if (!t) return;
    delete toasts[urn];
    if (why) t.say(why);
    t.end(ok, !ok);
  }

  // the page's thinking mark is on while any mchat takes a turn
  var busy = {};
  function thinking(urn, on) {
    if (urn === null) { busy = {}; Object.keys(toasts).forEach(function (u) { settled(u, false); }); }
    else if (on) busy[urn] = 1;
    else { delete busy[urn]; settled(urn, true); }
    if (window.tktUi && window.tktUi.thinking) window.tktUi.thinking(Object.keys(busy).length > 0, 'mchat');
  }

  // a turn about a urn is a job to the page's events: what the urn names here pulses while the turn runs, and is drawn again and flashed once it ends
  function turn(m) {
    var ev = window.tkt.events, ui = window.tkt.ui, on = m.state === 'active';
    if (!m.about || !ev) return;
    ev.emit(on ? 'start' : 'finish', '', { job: 'mchat ' + m.urn, urn: m.about, quiet: true });
    if (!on && ui && ui.turnWritten) ui.turnWritten(m.about);
  }

  function heard(m) {
    if (m.op === 'hello') {
      (m.mchats || []).forEach(function (c) { add(c.urn); c.transcript.forEach(function (s) { show(c.urn, s); }); });
    } else if (m.op === 'open') add(m.urn);
    else if (m.op === 'said') { add(m.urn); show(m.urn, m); }
    else if (m.op === 'typing') { con().typing(short(m.urn), m.state); thinking(m.urn, m.state === 'active'); turn(m); }
    else if (m.op === 'thinking') thought(m);
    else if (m.op === 'error') { settled(m.urn, false, 'mchat: ' + m.text); thinking(m.urn, false); con().say(m.urn ? short(m.urn) : LOBBY, 'mchat: ' + m.text); }
    else if (m.op === 'clear') { thinking(m.urn, false); if (m.client !== ME) con().say(short(m.urn), 'mchat: cleared'); }
    else if (m.op === 'close') { thinking(m.urn, false); delete known[m.urn]; con().say(short(m.urn), 'mchat: closed'); }
  }

  // the lobby's commands: list, open and close, each mchat as model:<backend>:<model>, agent:<name> or its whole urn
  function lobby(text) {
    var words = text.trim().split(/\s+/), verb = words[0], urn = words[1] ? full(words[1]) : '';
    if (verb === 'list') return Object.keys(known).map(short).join('\n') || 'no mchats';
    if ((verb === 'open' || verb === 'close' || verb === 'clear') && urn) return send({ op: verb, urn: urn }).then(function () { return verb + ': ' + short(urn); });
    return 'list, open <model|agent>, clear <model|agent> or close <model|agent>';
  }

  // ui.console.mchat: irc.console as the mchat widget, with no timestamps or new-message dividers; opts.open is a model urn to show first
  function mchatConsole(opts) {
    opts = opts || {};
    var params = { server: 'tkt:console', nick: nick(), channels: LOBBY,
                   config: JSON.stringify({ server: { url: 'ws://' + location.hostname + '/', autoconnect: true, auth: 'disabled' } }) };
    if (opts.open) params.open = 'irc:///' + encodeURIComponent(short(opts.open)) + ',isuser';
    var made = Object.assign({ key: KEY, title: 'mchat', topic: 'Every open mchat; list, open <model|agent>, clear <model|agent>, close <model|agent>',
                               complete: function () { return ['list', 'open', 'clear', 'close']; } }, opts, window.tkt.irc.console.SINGLE,
                             { channel: LOBBY, handle: lobby, timestamps: false, dividers: false, heading: false, actions: false, src: GAMJA + '?' + new URLSearchParams(params) });
    return window.tkt.irc.console(made).then(function (c) {
      if (opts.open) add(opts.open);
      return connect().then(function () { return c; });
    });
  }

  // the widget's modal, made once and opened again by each call; opts.bare, opts.pop and opts.minimap are the console modal's
  function modal(urn, opts) {
    var label = window.tktUi.icon('message-chatbot').outerHTML + ' mchat';
    return window.tkt.irc.console.modal({ key: KEY, channel: LOBBY, label: label, make: mchatConsole, open: urn, bare: !!(opts && opts.bare), pop: opts && opts.pop || true, minimap: opts && opts.minimap, title: 'mchat', icon: 'messages' });
  }
  // the widget, in the given card, else in a modal; the same one however often it is asked for
  function showWidget(into, urn, opts) {
    if (!widget) widget = into ? mchatConsole({ into: into, open: urn }) : modal(urn, opts);
    return widget.then(function (c) { return c.dialog && !into ? modal(urn, opts) : c; });
  }

  // a model's mchat, opened at the service and shown in the widget
  function open(urn, into, opts) {
    return showWidget(into, urn, opts).then(function () {
      add(urn);
      return send({ op: 'open', urn: urn });
    });
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-mchat]');
    if (!b) return;
    e.preventDefault();
    open(b.dataset.mchat).catch(function (err) { if (window.tktUi.toast) window.tktUi.toast(String(err.message || err)); });
  });

  // ui.js loads deferred, so the variant is added once the document is parsed
  function ready() {
    if (window.tktUi && window.tktUi.console) window.tktUi.console.mchat = mchatConsole;
    var box = document.querySelector('.tkt-mchat[data-mchat-open]');
    if (!box) return;
    var card = box.closest('.tkt-card') || box, urn = box.dataset.mchatOpen;
    (urn ? open(urn, card) : showWidget(card)).catch(function (err) { box.textContent = String(err.message || err); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();

  // text said into a urn's mchat from outside the widget, shown as said by the person; about is the urn it concerns, if any
  function say(urn, text, about, opts) {
    return open(urn, null, opts).then(function () { return send({ op: 'say', urn: urn, text: text, about: about || '', by: nick(), client: 'page' }); });
  }

  // tkt.harness.mchat: open a urn's mchat in the widget, begin one for another console, or say text into it
  function begin(urn) {
    add(urn);
    return send({ op: 'open', urn: urn }).then(function () { return short(urn); });
  }

  tkt.harness.mchat = { open: open, say: say, begin: begin };
})();
