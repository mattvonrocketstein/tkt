// a console for an embedded gamja: a pretend irc server in this page, which gamja reaches through a tkt: server url
(function () {
  'use strict';
  if (window.tktConsole) return;

  var SERVER = 'tkt.console';
  var CSS = document.currentScript ? document.currentScript.src.replace(/console\.js(\?.*)?$/, 'console.css') : '';
  // the channels a console answers, by lowercased name, each with its topic, its nick and its handler
  var channels = {};
  var sockets = [];
  var serial = 0;
  var motd = ['A tkt console: no irc server, each channel here answers in this page.'];

  function parse(raw) {
    var tags = {}, at = /^@(\S+) /.exec(raw);
    if (at) at[1].split(';').forEach(function (kv) { var j = kv.indexOf('='); tags[j < 0 ? kv : kv.slice(0, j)] = j < 0 ? '' : kv.slice(j + 1); });
    var rest = raw.replace(/^@\S+ /, '').replace(/^:\S+ /, ''), params = [], trailing = null;
    var i = rest.indexOf(' :');
    if (i >= 0) { trailing = rest.slice(i + 2); rest = rest.slice(0, i); }
    params = rest.split(' ').filter(Boolean);
    var command = (params.shift() || '').toUpperCase();
    if (trailing !== null) params.push(trailing);
    return { tags: tags, command: command, params: params };
  }

  // stands in for the websocket gamja's client opens: the events it listens to, send and close
  function TktConsoleSocket(url) {
    var target = new EventTarget();
    var nick = '*';
    var open = true, joined = {}, batches = {};
    function emit(line) {
      if (open) setTimeout(function () { target.dispatchEvent(new MessageEvent('message', { data: line })); }, 0);
    }
    function numeric(code, params) { emit(':' + SERVER + ' ' + code + ' ' + nick + ' ' + params); }
    function welcome() {
      numeric('001', ':Welcome to the tkt console, ' + nick);
      numeric('005', 'CASEMAPPING=ascii CHANTYPES=# :are supported by this console');
      numeric('375', ':- ' + SERVER + ' message of the day');
      motd.forEach(function (line) { numeric('372', ':- ' + line); });
      numeric('372', ':- Channels: ' + (Object.keys(channels).join(', ') || 'none'));
      numeric('376', ':End of message of the day');
    }
    function join(name) {
      var ch = channels[name.toLowerCase()];
      if (!ch) { numeric('403', name + ' :No such channel in this console'); return; }
      joined[name.toLowerCase()] = true;
      emit(':' + nick + '!' + nick + '@' + SERVER + ' JOIN ' + name);
      if (ch.topic) numeric('332', name + ' :' + ch.topic);
      numeric('353', '= ' + name + ' :' + ch.nick + ' ' + nick);
      numeric('366', name + ' :End of NAMES list');
      (ch.lines || []).forEach(function (text) { out(':' + ch.nick + '!' + ch.nick + '@' + SERVER, name, ch, text); });
    }
    function privmsg(name, text) {
      var ch = channels[name.toLowerCase()];
      if (!ch) { numeric('401', name + ' :No such channel in this console'); return; }
      var from = ':' + ch.nick + '!' + ch.nick + '@' + SERVER;
      Promise.resolve().then(function () { return ch.handle(text, nick); }).then(function (reply) {
        out(from, name, ch, reply);
      }, function (err) {
        emit(from + ' NOTICE ' + name + ' :' + (err && err.message || err));
      });
    }
    target.send = function (raw) {
      var m = parse(raw), p = m.params, held = m.tags.batch && batches[m.tags.batch];
      if (held && m.command === 'PRIVMSG') { held.lines.push(p[1] || ''); return; }
      switch (m.command) {
      case 'CAP':
        if (p[0] === 'LS') emit(':' + SERVER + ' CAP * LS :batch draft/multiline');
        if (p[0] === 'REQ') emit(':' + SERVER + ' CAP * ACK :' + (p[1] || ''));
        break;
      case 'BATCH':
        if (/^\+/.test(p[0] || '') && p[1] === 'draft/multiline') batches[p[0].slice(1)] = { target: p[2] || '', lines: [] };
        else if (/^-/.test(p[0] || '') && batches[p[0].slice(1)]) {
          var done = batches[p[0].slice(1)];
          delete batches[p[0].slice(1)];
          privmsg(done.target, done.lines.join('\n'));
        }
        break;
      case 'NICK': nick = p[0] || nick; break;
      case 'USER': welcome(); break;
      case 'PING': emit(':' + SERVER + ' PONG ' + SERVER + ' :' + (p[0] || '')); break;
      case 'JOIN': (p[0] || '').split(',').forEach(function (n) { if (n) join(n); }); break;
      case 'PRIVMSG': privmsg(p[0] || '', p[1] || ''); break;
      case 'MODE': if (p[0] && p[0][0] === '#') numeric('324', p[0] + ' +'); break;
      case 'WHO': numeric('315', (p[0] || '*') + ' :End of WHO list'); break;
      case 'PART': delete joined[(p[0] || '').toLowerCase()]; emit(':' + nick + '!' + nick + '@' + SERVER + ' PART ' + p[0]); break;
      case 'QUIT': target.close(1000); break;
      case 'PONG': case 'NOTICE': case 'TAGMSG': break;
      default: numeric('421', m.command + ' :Not a command this console knows');
      }
    };
    // a line typed for the person, as if they had sent it, and the channel's answer
    target.say = function (name, text) {
      var ch = channels[name.toLowerCase()];
      if (!ch || !joined[name.toLowerCase()]) return;
      out(':' + ch.nick + '!' + ch.nick + '@' + SERVER, name, ch, text);
    };
    // a reply of more than one line is one turn, a multiline batch, as an agent's is on the irc server
    function out(from, name, ch, text) {
      text = String(text == null ? '' : text).replace(/\n+$/, '');
      if (text.indexOf('\n') < 0) return emit(from + ' PRIVMSG ' + name + ' :' + (text || ' '));
      var ref = 'c' + (++serial);
      emit(from + ' BATCH +' + ref + ' draft/multiline ' + name);
      text.split('\n').forEach(function (line) { emit('@batch=' + ref + ' ' + from + ' PRIVMSG ' + name + ' :' + line); });
      emit(from + ' BATCH -' + ref);
    }
    target.run = function (name, text) {
      if (!joined[name.toLowerCase()]) return;
      emit(':' + nick + '!' + nick + '@' + SERVER + ' PRIVMSG ' + name + ' :' + text);
      privmsg(name, text);
    };
    target.close = function (code) {
      if (!open) return;
      open = false;
      sockets = sockets.filter(function (s) { return s !== target; });
      setTimeout(function () { target.dispatchEvent(new CloseEvent('close', { code: code || 1000 })); }, 0);
    };
    target.url = url;
    sockets.push(target);
    setTimeout(function () { target.dispatchEvent(new Event('open')); }, 0);
    return target;
  }

  // what a gamja frame finds on this page: the socket it opens for a tkt: url, and the completions it asks for
  window.tktConsole = {
    Socket: TktConsoleSocket,
    // a channel this console answers; its replies come from the nick in opts, else the channel's name less its hash; with opts.keep, its last that many said lines replay to each join
    channel: function (name, handle, opts) {
      opts = opts || {};
      var old = channels[name.toLowerCase()];
      channels[name.toLowerCase()] = { handle: handle, topic: opts.topic || '', nick: opts.nick || name.replace(/^#/, ''), complete: opts.complete,
                                       keep: opts.keep || 0, lines: opts.keep ? (old && old.lines) || [] : null };
    },
    motd: function (lines) { motd = [].concat(lines); },
    // a line run in a channel from outside the frame, shown in every console open on this page
    run: function (name, text) { sockets.forEach(function (s) { s.run(name, text); }); },
    // lines from a channel itself, with no line of the person's before them
    say: function (name, text) {
      var ch = channels[String(name).toLowerCase()];
      if (ch && ch.lines) { ch.lines.push(text); if (ch.lines.length > ch.keep) ch.lines.splice(0, ch.lines.length - ch.keep); }
      sockets.forEach(function (s) { s.say(name, text); });
    },
    // what a channel offers for its first word, for the frame's tab completion
    complete: function (name) {
      var ch = channels[String(name).toLowerCase()];
      return ch && ch.complete ? ch.complete() : [];
    },
    // dresses a gamja frame as a bare console, once it has loaded
    style: function (frame) {
      var doc = frame.contentDocument;
      if (!CSS || !doc || !doc.head || doc.documentElement.hasAttribute('data-tkt-console')) return;
      doc.documentElement.setAttribute('data-tkt-console', '');
      // gamja's build links the console sheet itself for a tkt: server, so it is there at first paint; an older build gets it here
      var link = doc.querySelector('link[data-tkt-console]');
      if (!link) {
        link = doc.createElement('link');
        link.rel = 'stylesheet';
        link.href = CSS;
        link.setAttribute('data-tkt-console', '');
        doc.head.appendChild(link);
      }
      // a line that no channel's own nick said is the person's input, so it gets a prompt sign
      var said = Object.keys(channels).map(function (k) { return ':not(:has(a.nick[href="irc:///' + encodeURIComponent(channels[k].nick) + '"]))'; });
      function prompt() {
        var mine = '#buffer .logline.talk' + said.join('');
        link.sheet.insertRule(mine + '::before { content: "> "; opacity: 0.6; }', link.sheet.cssRules.length);
        link.sheet.insertRule('html[data-tkt-notebook] ' + mine + ' { background: var(--tkt-notebook-in); }', link.sheet.cssRules.length);
        link.sheet.insertRule('html[data-tkt-notebook] ' + mine + '::before { color: var(--tkt-accent, currentColor); opacity: 1; }', link.sheet.cssRules.length);
        // each turn after the first opens under a divider that carries its time
        var turn = 'html[data-tkt-notebook] #buffer .logline-list > .logline.talk:not(:first-child)' + said.join('');
        link.sheet.insertRule(turn + ' { margin-top: 1.8em; overflow: visible; }', link.sheet.cssRules.length);
        link.sheet.insertRule(turn + ' > .timestamp { top: -1.5em; left: 0; right: 0; display: flex; align-items: center; gap: .6em; opacity: 1; color: rgba(64, 140, 255, 0.8); text-decoration: none; }', link.sheet.cssRules.length);
        link.sheet.insertRule(turn + ':hover > .timestamp { opacity: 1; }', link.sheet.cssRules.length);
        link.sheet.insertRule(turn + ' > .timestamp::before, ' + turn + ' > .timestamp::after { content: ""; flex: 1; border-bottom: 1px solid currentColor; }', link.sheet.cssRules.length);
      }
      if (link.sheet) prompt(); else link.addEventListener('load', prompt);
    }
  };

  // every frame of gamja pointed at this console is dressed as one, now and each time it loads
  function dressFrames() {
    document.querySelectorAll('iframe').forEach(function (frame) {
      if (frame.tktConsole || !/[?&]server=tkt(:|%3A)/i.test(frame.getAttribute('src') || '')) return;
      frame.tktConsole = true;
      frame.addEventListener('load', function () { window.tktConsole.style(frame); });
      if (frame.contentDocument && frame.contentDocument.readyState === 'complete') window.tktConsole.style(frame);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', dressFrames); else dressFrames();
})();
