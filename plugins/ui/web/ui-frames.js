// ui.js's frames, chat, console, logs and trees, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var FILES = _.FILES;
  var HOME = _.HOME;
  var seen = _.seen;
  // the slash key opens the locbar under search://, or fossil's search page where a page has no locbar
  ui.search = function () {
    var bar = window.tkt && window.tkt.ui && window.tkt.ui.locbar;
    if (bar && document.querySelector('#page-title .page-subtitle')) bar.activate('search');
    else location.assign(HOME + '/search');
  };
  // an iframe.tkt-frame in the first screen reaches the window's bottom, one further down nearly a window's height
  ui.fitFrames = function () {
    document.querySelectorAll('iframe.tkt-frame:not(.tkt-quake-frame)').forEach(function (f) {
      var below = parseInt(f.getAttribute('data-below') || '24', 10);
      var top = f.getBoundingClientRect().top + window.scrollY;
      var room = window.innerHeight - (top < window.innerHeight * 0.6 ? top : 80) - below;
      f.style.height = Math.max(240, room) + 'px';
    });
  };
  // the spinning logo over a frame until it is ready: its load, or with a ready mode of message the framed page's own word, or ten seconds
  ui.frameLoader = function (frame) {
    if (frame.hasAttribute('data-loader') || !frame.parentElement) return;
    frame.setAttribute('data-loader', '');
    var box = frame.parentElement, spin = document.createElement('div');
    spin.className = 'tkt-frame-loader';
    spin.append(ui.stack(36));
    box.classList.add('tkt-frame-box', 'tkt-frame-loading');
    box.append(spin);
    frame._tktReady = function () { box.classList.remove('tkt-frame-loading'); spin.remove(); };
    function said() { try { return frame.contentDocument.documentElement.hasAttribute('data-tkt-ready'); } catch (e) { return false; } }
    function check() { if (frame.dataset.ready !== 'message' || said()) frame._tktReady(); }
    frame.addEventListener('load', check);
    try { if (frame.contentDocument.readyState === 'complete' && frame.contentWindow.location.href !== 'about:blank') check(); } catch (e) {}
    setTimeout(frame._tktReady, 10000);
  };
  ui.frameReady = function (frame) { if (frame && frame._tktReady) frame._tktReady(); };
  ui.frameLoaders = function () { document.querySelectorAll('iframe.tkt-frame:not([data-loader])').forEach(ui.frameLoader); };
  // a framed page of this origin says it is ready by posting a frame-ready message to its parent
  window.addEventListener('message', function (e) {
    if (e.origin !== location.origin || !e.data || e.data.tkt !== 'frame-ready') return;
    document.querySelectorAll('iframe[data-loader]').forEach(function (f) { if (f.contentWindow === e.source) ui.frameReady(f); });
  });
  // a card around an iframe of src, in opts.into or after the page's last card; a card of the same key is replaced, not doubled; a ready option of message waits for the framed page's word, and a sandbox option is the frame's sandbox attribute
  ui.frameCard = function (label, src, opts) {
    opts = opts || {};
    var key = opts.key || label, old = document.querySelector('.tkt-card-frame[data-frame-key="' + CSS.escape(key) + '"]');
    var card = document.createElement('div'), head = document.createElement('div'), body = document.createElement('div');
    var frame = document.createElement('iframe');
    card.className = 'tkt-card tkt-card-frame';
    card.setAttribute('data-frame-key', key);
    head.className = 'tkt-card-label';
    if (opts.back) {
      var back = document.createElement('a'), tip = opts.backTitle || 'Back';
      back.className = 'tkt-card-back';
      back.href = opts.back;
      back.title = tip;
      back.setAttribute('aria-label', tip);
      back.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + '<path d="M5 12l14 0"/><path d="M5 12l6 6"/><path d="M5 12l6 -6"/></svg>';
      head.appendChild(back);
    }
    head.appendChild(document.createTextNode(label));
    ui.cardBar(head);
    body.className = 'tkt-card-body';
    frame.className = 'tkt-frame';
    frame.src = src;
    frame.title = label;
    frame.setAttribute('allow', 'clipboard-write');
    if (opts.sandbox != null) frame.setAttribute('sandbox', opts.sandbox);
    if (opts.ready) frame.dataset.ready = opts.ready;
    body.appendChild(frame);
    ui.frameLoader(frame);
    card.appendChild(head);
    card.appendChild(body);
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    if (old && (!into || into.contains(old))) old.replaceWith(card);
    else if (into) into.append(card);
    else {
      var cards = document.querySelectorAll('.tkt-card'), last = cards[cards.length - 1];
      if (last) last.after(card); else (document.querySelector('.content') || document.body).appendChild(card);
    }
    ui.fitFrames();
    // fitFrames sizes a frame to fill the window below 80px, so that is where the frame's top goes
    if (!into) window.scrollTo({ top: frame.getBoundingClientRect().top + window.scrollY - 80, behavior: 'smooth' });
    // the framed input (opts.focus, else the first text field) keeps the focus for a few seconds, as gamja takes it on join
    var want = opts.focus || 'textarea, input[type=text], input:not([type])', tries = 0;
    if (!into) frame.addEventListener('load', function look() {
      var doc, el, at;
      try { doc = frame.contentDocument; } catch (e) { return; }
      el = doc && doc.querySelector(want);
      at = doc && doc.activeElement;
      if (el && at !== el && !(at && /^(INPUT|TEXTAREA)$/.test(at.tagName))) { frame.focus(); el.focus(); }
      if (++tries < 30) setTimeout(look, 150);
    });
    return card;
  };
  // frame.js, once a page has a gamja frame: tkt's skin on it, its theme, grips and arrow keys
  function ircFrameJs() {
    if (window.tktIrcFrame || document.getElementById('tkt-irc-frame-js')) return;
    var s = document.createElement('script');
    s.id = 'tkt-irc-frame-js';
    s.src = FILES + '/frame.js';
    s.setAttribute('data-css', FILES + '/gamja.css');
    document.head.append(s);
  }

  // gamja in a frame card on the irc plugin's server: a channel target joins it, a nick opens a direct chat with it
  ui.chat = function (target, opts) {
    opts = opts || {};
    var params = { nick: opts.nick };
    ircFrameJs();
    if (/^[#&]/.test(target)) params.channels = target; else params.open = 'irc:///' + encodeURIComponent(target) + ',isuser';
    return fetch(opts.irc + '/config.json', { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (c) {
      if (c) params.config = JSON.stringify(c);
      return ui.frameCard(target, FILES + '/vendor/gamja/index.html?' + new URLSearchParams(params), { key: 'tkt-ui-chat', ready: 'message' });
    });
  };
  // the in-page console server, console.js, loaded once; it must be on the page before a gamja frame pointed at it connects
  var consoleJs = null;
  function consoleReady() {
    if (window.tktConsole) return Promise.resolve(window.tktConsole);
    if (!consoleJs) {
      consoleJs = new Promise(function (ok, fail) {
        var s = document.createElement('script');
        s.src = FILES + '/console.js';
        s.onload = function () { ok(window.tktConsole); };
        s.onerror = function () { consoleJs = null; fail(new Error('could not load the console')); };
        document.head.append(s);
      });
    }
    return consoleJs;
  }

  // a console's own channel list, opts.side, given a section that stands in for gamja's in the frame, each time gamja loads
  function mountSide(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    if (!frame._tktSide || !doc || !doc.body || doc.URL === 'about:blank' || doc.getElementById('tkt-side')) return;
    var sec = doc.createElement('section');
    sec.id = 'tkt-side';
    sec.tabIndex = 0;
    doc.documentElement.setAttribute('data-tkt-side', '');
    doc.body.append(sec);
    frame._tktSide(sec, doc);
  }

  // a console's composer above or below its buffer, as opts.composer said, and its timestamps, new-message dividers and part-and-rejoin toggle hidden when opts.timestamps, opts.dividers or opts.rejoin is false; opts.heading false hides the buffer's title, opts.close false its leave and close buttons, and opts.sideClosed opens with the channel list a thin edge
  function placeComposer(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    if (!doc || !doc.documentElement) return;
    doc.documentElement.setAttribute('data-tkt-composer', frame._tktComposer || 'bottom');
    doc.documentElement.setAttribute('data-tkt-timestamps', frame._tktTimestamps || 'on');
    doc.documentElement.setAttribute('data-tkt-dividers', frame._tktDividers || 'on');
    doc.documentElement.setAttribute('data-tkt-rejoin', frame._tktRejoin || 'on');
    doc.documentElement.setAttribute('data-tkt-heading', frame._tktHeading || 'on');
    doc.documentElement.setAttribute('data-tkt-close', frame._tktClose || 'on');
    if (frame._tktPop) doc.documentElement.setAttribute('data-tkt-pop', frame._tktPop);
    if (frame._tktSideClosed && !doc.tktSideClosed) {
      // closed once as the frame loads, so a drag that opens it afterwards stands
      doc.tktSideClosed = true;
      doc.documentElement.setAttribute('data-tkt-side', 'closed');
      doc.documentElement.style.removeProperty('--tkt-lhs');
    }
  }

  // gamja on the in-page console joined to opts.channel, or at opts.src, a gamja address on a real server: in a new frame card (into opts.into), else bare in opts.into when it is a card or opts.bare
  var irc = window.tkt.irc = window.tkt.irc || {};
  irc.console = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console', key = opts.key || 'tkt-console-' + channel.replace(/^#/, '');
    var into = typeof opts.into === 'string' ? document.querySelector(opts.into) : opts.into;
    var named = (into && into.dataset && into.dataset.nick) || (document.querySelector('[data-nick]') || { dataset: {} }).dataset.nick;
    var nick = String(opts.nick || named || 'guest').replace(/[^A-Za-z0-9_-]/g, '') || 'guest';
    // a console needs none of irc's config, so a stand-in on this host saves gamja its config.json fetch; server= still wins
    var stand = { server: { url: 'ws://' + location.hostname + '/', autoconnect: true, auth: 'disabled' } };
    var src = opts.src || FILES + '/vendor/gamja/index.html?' + new URLSearchParams({ server: 'tkt:console', nick: nick, channels: channel, config: JSON.stringify(stand) });
    return consoleReady().then(function (con) {
      if (opts.handle) con.channel(channel, opts.handle, { topic: opts.topic, complete: opts.complete, nick: opts.as, keep: opts.keep });
      ircFrameJs();
      var bare = opts.bare, card = into && into.classList && into.classList.contains('tkt-card') && into;
      if (card) { into = card.querySelector('.tkt-card-body') || card; bare = true; }
      var frame = into && (into.tagName === 'IFRAME' ? into : into.querySelector('iframe[data-console-key="' + CSS.escape(key) + '"]'));
      if (!frame && bare) {
        frame = document.createElement('iframe');
        frame.className = 'tkt-frame ' + (opts.className || '');
        frame.title = opts.title || channel;
        frame.dataset.ready = 'message';
        into.append(frame);
      } else if (!frame) {
        frame = ui.frameCard(opts.title || channel, src, { key: key, ready: 'message', into: into }).querySelector('iframe');
      }
      frame.dataset.consoleKey = key;
      if (opts.side) frame._tktSide = opts.side;
      frame._tktComposer = opts.composer === 'top' || opts.composer === 'none' ? opts.composer : 'bottom';
      frame._tktTimestamps = opts.timestamps === false ? 'off' : 'on';
      frame._tktDividers = opts.dividers === false ? 'off' : 'on';
      frame._tktRejoin = opts.rejoin === false ? 'off' : 'on';
      frame._tktHeading = opts.heading === false ? 'off' : 'on';
      frame._tktClose = opts.close === false ? 'off' : 'on';
      // opts.actions false is for a console no bot hears, where a message action can do nothing
      frame._tktActions = opts.actions === false ? 'off' : 'on';
      frame._tktSideClosed = opts.sideClosed === true;
      if (!frame.tktConsole) frame.addEventListener('load', function () { con.style(frame); mountSide(frame); placeComposer(frame); });
      frame.tktConsole = true;
      mountSide(frame);
      placeComposer(frame);
      if (frame.getAttribute('src') !== src) frame.src = src;
      ui.frameLoader(frame);
      return { frame: frame, channel: channel, run: function (text) { con.run(channel, text); } };
    });
  };

  ui.console = irc.console;

  // a logger tkt.<name>: debug, info, warn and error each give a line as libtkt.LogFormat writes one, also sent to the browser console
  ui.log = function (name) {
    var logger = 'tkt.' + name, out = {};
    [['debug', 'DEBUG'], ['info', 'INFO'], ['warn', 'WARNING'], ['error', 'ERROR']].forEach(function (l) {
      out[l[0]] = function (msg, data) {
        var level = l[1].length < 5 ? (l[1] + '    ').slice(0, 5) : l[1];
        var flat = data === undefined ? '' : JSON.stringify(data);
        var tail = data === undefined ? '' : flat.length <= 100 ? ' ' + flat : '\n' + JSON.stringify(data, null, 2);
        var line = new Date().toISOString() + ' ' + level + ' ' + logger + ': ' + msg + tail;
        if (window.console && console[l[0]]) console[l[0]](line);
        return line;
      };
    });
    return out;
  };

  // a line as libtkt.LogFormat or ui.log writes one, and a line that carries on the record before it, as a traceback does
  ui.LOG_LINE = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z (DEBUG|INFO|WARNING|ERROR|CRITICAL)\s/;
  ui.LOG_MORE = /^(\s|[{}[\]]|Traceback |[A-Za-z_.]+(Error|Exception)\b)/;
  // log lines as one fenced turn, so the console draws them highlighted
  ui.logFence = function (lines) { return '```log\n' + [].concat(lines).join('\n') + '\n```'; };
  // a line that is an event: one json object that names a type ui.logEvents draws; null for any other line, which is then text or json like the rest
  ui.logEvent = function (text) {
    var ev = null;
    text = String(text).trim();
    if (text[0] !== '{' || text.slice(-1) !== '}') return null;
    try { ev = JSON.parse(text); } catch (e) { return null; }
    return ev && typeof ev.type === 'string' && ui.logEvents[ev.type] ? ev : null;
  };
  // a long line that is one json object or array and no event, indented over lines of its own so a log folds it; null for any other line
  ui.logJson = function (text) {
    text = String(text).trim();
    if (text.length <= 100 || !/^(\{[\s\S]*\}|\[[\s\S]*\])$/.test(text)) return null;
    try { text = JSON.stringify(JSON.parse(text), null, 2); } catch (e) { return null; }
    return text.indexOf('\n') > 0 ? text : null;
  };
  // what a log's line is, for all that draw one: its kind, event, log or text, its text, long json indented, its event, and more when it carries on the record before it, which open says there is
  ui.logLine = function (text, open) {
    var event = ui.logEvent(text), json = !event && ui.logJson(text), more = !event && !!open && ui.LOG_MORE.test(text);
    return { kind: event ? 'event' : json || more || ui.LOG_LINE.test(text) ? 'log' : 'text', text: json || text, event: event, more: more };
  };
  // what draws each type of event, given the event and the document it is drawn in
  ui.logEvents = {};
  // an event as its type draws it; null for a type nothing draws or an event its type cannot draw, whose line then stays as text
  ui.drawEvent = function (ev, doc) {
    var draw = ev && ui.logEvents[ev.type];
    try { return draw ? draw(ev, doc || document) : null; } catch (e) { return null; }
  };
  // a tool call, as an agent's stream gives the block: an arrow, the tool's name, an mcp tool's as its chip, then each input as a dim key and its value, a long value folded
  ui.logEvents.tool_use = function (ev, doc) {
    if (typeof ev.name !== 'string') return null;
    var box = doc.createElement('span'), arrow = doc.createElement('span'), name = doc.createElement('span'), ref = window.tkt && window.tkt.ref;
    box.className = 'tkt-tool-call';
    arrow.className = 'tkt-tool-call-arrow';
    arrow.textContent = '→';
    name.className = 'tkt-tool-call-name';
    name.textContent = ev.name;
    box.append(arrow, ' ', (ref && ref.mcpChip && ref.mcpChip(ev.name, doc)) || name);
    box.dataset.tool = ev.name;
    toolArgs(box, ev, doc, '');
    return box;
  };
  // the tools whose calls in a row collect on one line, each by the input that then goes without its key
  var TOOL_ROWS = { Glob: 'pattern' };
  // a tool call's inputs added to its line, each a dim key and its value, a long value folded; an input named bare goes without its key
  function toolArgs(box, ev, doc, bare) {
    function el(tag, cls, text) { var e = doc.createElement(tag); e.className = cls; if (text != null) e.textContent = text; return e; }
    var input = ev.input, keyed = input && typeof input === 'object' && !Array.isArray(input);
    var args = keyed ? Object.keys(input).map(function (k) { return [k === bare ? '' : k + '=', input[k]]; }) : input == null ? [] : [['', input]];
    if (ev.id) box.dataset.toolUseId = (box.dataset.toolUseId ? box.dataset.toolUseId + ' ' : '') + ev.id;
    args.forEach(function (kv, i) {
      var plain = typeof kv[1] === 'string', text = plain ? kv[1] : JSON.stringify(kv[1]), cls = 'tkt-tool-call-value' + (plain ? '' : ' tkt-tool-call-json');
      var long = text.length > 160 || text.indexOf('\n') >= 0, arg = el(long ? 'details' : 'span', 'tkt-tool-call-arg');
      // a collected input is a pattern, not a path, so no part of it is linked as one
      if (keyed && Object.keys(input)[i] === TOOL_ROWS[ev.name]) cls += ' tkt-no-ref';
      if (long) {
        var head = el('summary', 'tkt-tool-call-head'), first = text.split('\n')[0];
        head.append(el('span', 'tkt-tool-call-key', kv[0]), el('span', cls + ' tkt-tool-call-peek', first.slice(0, 80) + '…'));
        arg.append(head, el('div', cls + ' tkt-tool-call-whole', text));
      } else arg.append(el('span', 'tkt-tool-call-key', kv[0]), el('span', cls, text));
      box.append(' ', arg);
    });
  }
  // an event taken into the drawn event before it, when the two are calls in a row of such a tool; false when it is not, and the event is then drawn on its own
  ui.joinEvent = function (box, ev, doc) {
    var name = ev && ev.type === 'tool_use' && ev.name;
    if (!box || !name || !TOOL_ROWS[name] || box.dataset.tool !== name) return false;
    try { toolArgs(box, ev, doc || document, TOOL_ROWS[name]); } catch (e) { return false; }
    return true;
  };
  // html comments inside json strings drawn as comments, patched into the json grammar whenever prism tokenizes, since the autoloader may bring json late
  ui.prismJsonComments = function () {
    var P = window.Prism;
    if (!P || P.tktJsonComments) return;
    P.tktJsonComments = true;
    P.hooks.add('before-tokenize', function () {
      var s = P.languages.json && P.languages.json.string;
      if (!s || (s.inside && s.inside['html-comment'])) return;
      s.inside = Object.assign(s.inside || {}, { 'html-comment': { pattern: /(?:<|\\u003[cC])!--[\s\S]*?--(?:>|\\u003[eE])/, alias: 'comment' } });
    });
  };
  // a code element highlighted as a log, a json tail on a line highlighted as json, each grammar loaded when it is missing
  ui.highlightLog = function (code) {
    var P = window.Prism;
    if (!P) return;
    ui.prismJsonComments();
    function go() {
      var g = P.languages.log;
      if (!g) return;
      // a urn and an mcp tool's name each stay one token, which tkt.ref then draws as its chip
      if (!g['tkt-urn']) {
        P.languages.insertBefore('log', Object.keys(g)[0], {
          'tkt-urn': { pattern: /\burn:tkt:[^\s"'<>`]+/, alias: 'tkt-log-ref' },
          'tkt-mcp': { pattern: /\bmcp__[\w-]+/, alias: 'tkt-log-ref' },
        });
        g = P.languages.log;
      }
      if (P.languages.json && !g['tkt-json']) {
        var tail = {};
        tail['tkt-json-block'] = { pattern: /^[{[]$[\s\S]*?^[}\]]$/m, inside: P.languages.json };
        tail['tkt-json'] = { pattern: /(: .*? )[{[].*[}\]][ \t]*$/m, lookbehind: true, inside: P.languages.json };
        P.languages.insertBefore('log', Object.keys(g)[0], tail);
      }
      code.classList.add('language-log');
      var open = code._tktOpen || (code._tktOpen = {});
      P.highlightElement(code);
      fold(code, open);
    }
    // each multi-line json block starts collapsed behind a toggle; open keeps which were expanded across re-highlights
    function fold(code, open) {
      var doc = code.ownerDocument;
      code.querySelectorAll('.token.tkt-json-block').forEach(function (block, i) {
        var text = block.textContent, btn = doc.createElement('button');
        var lines = text.split('\n').length, prev = block.previousSibling;
        var brk = prev && prev.nodeType === 3 && /\n$/.test(prev.data) ? prev : null;
        btn.type = 'button';
        btn.className = 'tkt-json-fold';
        btn.style.cssText = 'font:inherit;background:none;border:0;padding:0;color:inherit;opacity:.7;cursor:pointer';
        function set(on) {
          open[i] = on;
          block.hidden = !on;
          // collapsed, the block's toggle sits on its log line's row
          if (brk) brk.data = brk.data.replace(/[ \n]$/, on ? '\n' : ' ');
          btn.textContent = on ? '▾ ' : '▸ ' + text.charAt(0) + ' … ' + text.charAt(text.length - 1) + ' (' + lines + ' lines)';
          btn.setAttribute('aria-expanded', on);
        }
        btn.addEventListener('click', function () { set(!open[i]); });
        set(!!open[i]);
        block.before(btn);
      });
    }
    var al = P.plugins && P.plugins.autoloader;
    if ((P.languages.log && P.languages.json) || !al) return go();
    al.loadLanguages(['json', 'log'], go);
  };

  // markdown as fossil draws it, made safe, from the ui plugin
  ui.markdown = function (text) {
    return fetch(FILES + '/md', { method: 'POST', body: text, credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('markdown: ' + r.status);
      return r.text();
    });
  };

  // a treegrid in box: a table of opts.columns whose rows are opts.nodes, each a name, href, an optional lead element before the name, cells of text and title or elements, and kids, folders collapsed until opened; opts.key keeps which are open
  ui.treegrid = function (box, opts) {
    opts = opts || {};
    var table = document.createElement('table'), body;
    table.className = 'tkt-treegrid';
    table.setAttribute('role', 'treegrid');
    if (opts.label) table.setAttribute('aria-label', opts.label);
    var head = table.createTHead().insertRow();
    (opts.columns || []).forEach(function (h) { var th = document.createElement('th'); th.textContent = h; head.appendChild(th); });
    body = table.createTBody();
    function count(n) { return (n.kids || []).reduce(function (s, k) { return s + (k.href ? 1 : 0) + count(k); }, 0); }
    function draw(list, depth, parent) {
      list.forEach(function (k) {
        var dir = !!(k.kids && k.kids.length), tr = body.insertRow();
        tr.setAttribute('role', 'row');
        tr.setAttribute('aria-level', depth);
        tr.tabIndex = -1;
        tr.dataset.path = k.path;
        if (parent) tr.dataset.parent = parent;
        if (depth > 1) tr.hidden = true;
        if (dir) tr.setAttribute('aria-expanded', 'false');
        var name = tr.insertCell();
        name.setAttribute('role', 'gridcell');
        name.style.paddingLeft = (depth - 1) * 1.2 + 0.4 + 'em';
        var twisty = document.createElement('span');
        twisty.className = 'tkt-treegrid-twisty';
        var label = document.createElement(k.href ? 'a' : 'span');
        label.textContent = k.name;
        if (k.href) { label.href = k.href; label.tabIndex = -1; }
        name.append(twisty);
        if (k.lead) name.appendChild(k.lead);
        name.appendChild(label);
        if (dir) {
          var c = document.createElement('span');
          c.className = 'tkt-treegrid-count';
          c.textContent = count(k);
          name.appendChild(c);
        }
        (k.cells || []).forEach(function (v) {
          var td = tr.insertCell();
          if (v instanceof Node) td.appendChild(v);
          else td.textContent = v && v.text !== undefined ? v.text : v == null ? '' : v;
          if (v && v.title) td.title = v.title;
        });
        if (dir) draw(k.kids, depth + 1, k.path);
      });
    }
    function rows() { return [].slice.call(body.rows); }
    function shown() { return rows().filter(function (r) { return !r.hidden; }); }
    function kids(tr) { return rows().filter(function (r) { return r.dataset.parent === tr.dataset.path; }); }
    function save() {
      if (!opts.key) return;
      var open = rows().filter(function (r) { return r.getAttribute('aria-expanded') === 'true'; }).map(function (r) { return r.dataset.path; });
      try { localStorage.setItem(opts.key, JSON.stringify(open)); } catch (e) {}
    }
    function restore() {
      var open = [];
      try { open = JSON.parse(opts.key && localStorage.getItem(opts.key) || '[]'); } catch (e) {}
      rows().forEach(function (r) { if (open.indexOf(r.dataset.path) >= 0) setOpen(r, true, true); });
    }
    function setOpen(tr, open, quiet) {
      if (!tr.hasAttribute('aria-expanded')) return;
      tr.setAttribute('aria-expanded', open ? 'true' : 'false');
      (function hide(r) {
        kids(r).forEach(function (k) { k.hidden = !open || r.getAttribute('aria-expanded') !== 'true'; hide(k); });
      })(tr);
      if (!quiet) save();
    }
    function setAll(open) {
      rows().forEach(function (r) {
        if (r.hasAttribute('aria-expanded')) r.setAttribute('aria-expanded', open ? 'true' : 'false');
        r.hidden = !open && r.getAttribute('aria-level') !== '1';
      });
      save();
    }
    function focus(tr) {
      if (!tr) return;
      rows().forEach(function (r) { r.tabIndex = r === tr ? 0 : -1; });
      tr.focus();
      tr.scrollIntoView({ block: 'nearest' });
    }
    // the keys on a focused row, from the ui plugin's treegrid key layer; true when one was taken
    table._tktKey = function (e, tr) {
      var list = shown(), at = list.indexOf(tr), open = tr.getAttribute('aria-expanded');
      var up = tr.dataset.parent && body.querySelector('tr[data-path="' + CSS.escape(tr.dataset.parent) + '"]');
      var go = {
        ArrowDown: function () { focus(list[at + 1]); },
        ArrowUp: function () { if (at > 0) focus(list[at - 1]); else if (ui.keys && ui.keys.bar) ui.keys.bar(tr); },
        Home: function () { focus(list[0]); },
        End: function () { focus(list[list.length - 1]); },
        ArrowRight: function () { if (open === 'false') setOpen(tr, true); else if (open === 'true') focus(list[at + 1]); },
        ArrowLeft: function () { if (open === 'true') setOpen(tr, false); else focus(up); },
        Enter: function () { var a = tr.querySelector('a[href]'); if (a) a.click(); else setOpen(tr, open !== 'true'); },
        ' ': function () { setOpen(tr, open !== 'true'); },
        '*': function () { setAll(true); },
        '-': function () { setAll(false); focus(up ? shown().filter(function (r) { return r.getAttribute('aria-level') === '1'; })[0] : tr); },
        Escape: function () { tr.blur(); }
      }[e.key];
      if (!go) return false;
      go();
      return true;
    };
    // entered from the header bar or an empty page, at the row it was last on
    table._tktEnter = function () { focus(rows().filter(function (r) { return r.tabIndex === 0 && !r.hidden; })[0] || shown()[0]); };
    table.addEventListener('focusin', function (e) { var tr = e.target.closest('tr'); if (tr && body.contains(tr)) tr.classList.add('tkt-nav-cursor'); });
    table.addEventListener('focusout', function (e) { var tr = e.target.closest('tr'); if (tr) tr.classList.remove('tkt-nav-cursor'); });
    table.addEventListener('click', function (e) {
      var tr = e.target.closest('tr');
      if (!tr || !body.contains(tr)) return;
      if (!e.target.closest('a, button, .tkt-wgt')) setOpen(tr, tr.getAttribute('aria-expanded') !== 'true');
      focus(tr);
    });
    // the outline's fold over the grid, kept nowhere: shut, its open folders close; opened, just those open again
    var outlined = null;
    box.dataset.railFold = '';
    box._tktRailFold = function (shut) {
      var open = rows().filter(function (r) { return r.getAttribute('aria-expanded') === 'true'; });
      if (shut === undefined) return !open.length;
      (shut ? open : outlined || []).forEach(function (r) { r.setAttribute('aria-expanded', shut ? 'false' : 'true'); });
      outlined = shut ? open : null;
      rows().forEach(function (r) {
        var up = r.dataset.parent && body.querySelector('tr[data-path="' + CSS.escape(r.dataset.parent) + '"]');
        r.hidden = !!up && (up.hidden || up.getAttribute('aria-expanded') !== 'true');
      });
    };
    draw(opts.nodes || [], 1, '');
    restore();
    if (body.rows[0]) body.rows[0].tabIndex = 0;
    box.replaceChildren(table);
    if (ui.modeLamp) ui.modeLamp.redraw('outline');
    if (ui.keys && ui.keys.hintMove) ui.keys.hintMove();
    return { el: table, open: setAll, focus: table._tktEnter };
  };

  // a branch's name in a nav: its key, else its label in lowercase with dashes for spaces
  function branchKey(b) { return b.key || String(b.label).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }

  // a tree of opts.branches, each a label and a load giving leaves of label, title, value, run, fill, pick, className and actions (icon, title, click); opts.nav names the branch to open first, opts.act gets a leaf acted on, opts.say an error
  ui.tree = function (opts) {
    opts = opts || {};
    var side = null, at = null, nav = opts.nav, seen = null, mounted = [];
    // branches may be a promise, so the frame is up while a slow listing finishes
    var branches = [], pending = true;
    var ready = Promise.resolve(opts.branches || []).then(function (list) {
      pending = false;
      branches = list.map(function (b) { return Object.assign({ open: false, kids: null }, b); });
      if (side) start();
    }, function (e) { pending = false; say(String(e.message || e)); render(); });
    // the first selection: the nav's branch, opened, else the first branch
    function start() {
      if (at || pending) return render();
      if (nav && go(nav)) return;
      if (branches[0]) select(branches[0]); else render();
    }
    // a branch by its nav name, selected and opened with every other branch closed; before the tree is up, it is kept for start
    function go(name) {
      if (!side || !branches.length) { nav = name; return true; }
      var hit = branches.filter(function (b) { return branchKey(b) === String(name).toLowerCase(); })[0];
      nav = null;
      if (!hit) return false;
      branches.forEach(function (b) { if (b !== hit) b.open = false; });
      at = hit;
      if (hit.open) render(); else right();
      return true;
    }
    function say(value) { if (opts.say) opts.say(value); }
    // an open branch shows at most limit leaves, opts.limit else 10; the rest are only counted
    var limit = opts.limit || 10;
    // the rows drawn, an open branch's kids under it at any depth; with marks, each cut branch adds a count after its rows
    function rows(marks) {
      var out = [];
      function add(n) {
        out.push(n);
        if (!n.open || !n.kids) return;
        // past the limit, an open branch or the cursor's row still shows, so a revealed path is never hidden
        var kids = shown(n), drawn = kids.filter(function (k, i) { return i < limit || k.open || k === at; });
        drawn.forEach(add);
        if (marks && kids.length > drawn.length) out.push({ more: kids.length - drawn.length, parent: n });
      }
      branches.forEach(add);
      return out;
    }
    function visible() { return rows(false); }
    // a branch's kids whose label holds its filter, in any case; all of them with no filter
    function shown(n) {
      var f = (n.filter || '').toLowerCase();
      return f ? n.kids.filter(function (k) { return String(k.label).toLowerCase().indexOf(f) >= 0; }) : n.kids;
    }
    function depth(n) { var d = 0; while (n.parent) { d++; n = n.parent; } return d; }
    // a branch still loading glows faintly, as a spinner would turn; it runs from script so it works inside a frame with none of the skin's css
    function glow(a) {
      if (!a.animate) return;
      var still = a.ownerDocument.defaultView.matchMedia('(prefers-reduced-motion: reduce)').matches;
      // every glow keeps the document's one phase, so a redraw doesn't restart it
      a.animate(still ? [{ opacity: 1 }, { opacity: 0.7 }, { opacity: 1 }]
        : [{ offset: 0, backgroundColor: 'rgba(64, 140, 255, 0)', boxShadow: '0 0 0 rgba(64, 140, 255, 0)', easing: 'ease-in' },
          { offset: 0.6, backgroundColor: 'rgba(64, 140, 255, 0.16)', boxShadow: '0 0 8px rgba(64, 140, 255, 0.45)' },
          { offset: 0.7, backgroundColor: 'rgba(64, 140, 255, 0.16)', boxShadow: '0 0 8px rgba(64, 140, 255, 0.45)', easing: 'ease-in-out' },
          { offset: 1, backgroundColor: 'rgba(64, 140, 255, 0)', boxShadow: '0 0 0 rgba(64, 140, 255, 0)' }],
        { duration: 3600, iterations: Infinity }).startTime = 0;
    }
    function more(doc, n, d) {
      var li = doc.createElement('li');
      li.className = 'tkt-tree-more';
      li.textContent = '… and ' + n + ' more';
      li.style.cssText = 'font-size: .8em; opacity: .6; padding: .1em 0 .1em ' + (d + 0.2) + 'em; list-style: none; cursor: default;';
      return li;
    }
    // a branch is drawn as gamja's server row and a leaf as its channel chip
    function render() {
      if (!side) return;
      var doc = side.ownerDocument, ul = doc.createElement('ul');
      rows(true).forEach(function (n) {
        if (n.more) return ul.append(more(doc, n.more, depth(n.parent) + 1));
        var li = doc.createElement('li'), a = doc.createElement('a'), branch = !!n.load;
        // below the first level each row steps in by its depth
        if (depth(n) > 1) li.style.paddingLeft = (depth(n) - 1) + 'em';
        li.className = (branch ? 'type-server' : 'type-channel') + (n === at ? ' active' : '');
        if (branch) a.textContent = (n.open ? '▾ ' : '▸ ') + n.label + (n.filter ? ' “' + n.filter + '”' : '')
          + (n.kids ? ' (' + (n.filter ? shown(n).length + '/' : '') + n.kids.length + ')' : '');
        else if (n.chip) { a.append(n.chip()); a.className = 'tkt-irc-chan-chip' + (n.className ? ' ' + n.className : ''); a.title = n.title || n.label; }
        else { a.textContent = n.label; a.className = 'tkt-wgt tkt-irc-chan-chip' + (n.className ? ' ' + n.className : ''); a.title = n.title || n.label; }
        // a leaf's actions are icon buttons at the chip's right end, each its own click
        (branch ? [] : n.actions || []).forEach(function (act) {
          var b = ui.iconButton(act.icon, act.title);
          b.classList.add('tkt-notebook-act');
          b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); act.click(n); });
          a.append(b);
        });
        // one click acts: a leaf as Enter does, a branch opens or closes
        a.addEventListener('click', function (e) { e.preventDefault(); at = n; if (branch && n.open) left(); else right(); render(); side.focus(); });
        li.append(a);
        ul.append(li);
        if (n.loading) glow(a);
        if (n === at) setTimeout(function () { li.scrollIntoView({ block: 'nearest' }); }, 0);
      });
      // the top level still on its way shows one glowing row in its place
      if (pending) {
        var wait = doc.createElement('li'), label = doc.createElement('a');
        wait.className = 'type-server tkt-tree-pending';
        label.textContent = 'loading…';
        wait.append(label);
        ul.append(wait);
        glow(label);
      }
      side.replaceChildren(ul);
      // opts.focus hears each node the cursor lands on
      if (opts.focus && at && at !== seen) { seen = at; opts.focus(at); }
    }
    function select(n) {
      at = n;
      render();
    }
    // a branch opened, as a promise of its kids, loading them the first time; loading holds that promise meanwhile
    function open(n) {
      n.open = true;
      if (n.kids) { render(); return Promise.resolve(n.kids); }
      if (!n.loading) {
        n.loading = Promise.resolve().then(n.load).then(function (kids) {
          kids.forEach(function (k) { k.parent = n; });
          n.kids = kids;
          n.loading = false;
          render();
          return kids;
        }, function (e) { n.open = false; n.loading = false; say(String(e.message || e)); render(); throw e; });
      }
      render();
      return n.loading;
    }
    // the deepest branch whose path starts target, each on the way opened; then its kids narrowed by the rest of target, the cursor on the first, or on the leaf target names
    function reveal(target) {
      target = String(target);
      function walk(list) {
        var hit = list.filter(function (n) { return n.load && n.path && target.indexOf(n.path) === 0; })
          .sort(function (a, b) { return b.path.length - a.path.length; })[0];
        if (!hit) return Promise.resolve(null);
        return open(hit).then(function (kids) { return walk(kids).then(function (deeper) { return deeper || hit; }); });
      }
      return ready.then(function () { return walk(branches); }).then(function (b) {
        if (!b) return false;
        var top = b;
        while (top.parent) top = top.parent;
        branches.forEach(function (x) { if (x !== top) x.open = false; });
        b.filter = target.slice(b.path.length);
        var kids = shown(b);
        select(kids.filter(function (k) { return k.path === target; })[0] || kids[0] || b);
        return true;
      }, function () { return false; });
    }
    // a branch by its nav name, opened, and the cursor on its leaf labelled label, else its leaves narrowed to those holding label; a promise of whether that leaf was found
    function show(name, label) {
      if (!side) return new Promise(function (ok) { mounted.push(function () { ok(show(name, label)); }); });
      return ready.then(function () {
        if (!go(name) || !at || !at.load) return false;
        var b = at;
        return Promise.resolve(b.loading || b.kids).then(function () {
          var leaf = (b.kids || []).filter(function (k) { return k.label === label; })[0];
          if (leaf) select(leaf);
          else if (label) { b.filter = String(label); seen = null; select(b); }
          return !!leaf;
        });
      }).catch(function () { return false; });
    }
    function right() {
      if (!at) return;
      var n = at;
      if (n.load && !n.open) { open(n).catch(function () {}); return; }
      if (n.load && n.kids && shown(n).length) return select(shown(n)[0]);
      if (n.load) return;
      if (opts.act) opts.act(n);
    }
    function left() {
      if (!at) return;
      if (at.load && at.open) { at.open = false; return render(); }
      if (at.parent) select(at.parent);
    }
    function step(by) {
      var list = visible(), frame = side && side.ownerDocument.defaultView.frameElement;
      if (by < 0 && list.indexOf(at) <= 0 && frame && ui.keys && ui.keys.bar) return ui.keys.bar(frame);
      var next = list[Math.max(0, Math.min(list.length - 1, list.indexOf(at) + by))];
      if (next) select(next);
    }
    var keys = { ArrowUp: function () { step(-1); }, ArrowDown: function () { step(1); }, ArrowRight: right, ArrowLeft: left, Enter: right };
    function mount(sec) {
      side = sec;
      sec.addEventListener('keydown', function (e) {
        if (!keys[e.key] || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        e.preventDefault();
        keys[e.key]();
      });
      start();
      sec.focus();
      mounted.splice(0).forEach(function (f) { f(); });
    }
    // the cursor's leaf acted on, as Right does; a branch is left alone
    function act() { if (at && !at.load && opts.act) opts.act(at); }
    return { mount: mount, go: go, reveal: reveal, show: show, act: act, render: render, get side() { return side; } };
  };

  // in a tabbed card, the active tab names the branch, and a tab picked later opens its branch
  function tabsOpen(card, go) {
    if (!card) return;
    var active = card.querySelector('.tkt-tab-active[data-tab]');
    if (active) go(active.dataset.tab);
    card.addEventListener('tkt-tab', function (e) { go(e.detail.tab); });
  }

  // a leaf's fill goes into gamja's message box, ready for the rest of the line
  function compose(doc, text, stay) {
    var box = doc && doc.querySelector('#composer input, #composer textarea');
    if (!box) return;
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(box), 'value').set.call(box, text);
    box.dispatchEvent(new Event('input', { bubbles: true }));
    if (stay) return;
    box.focus();
    box.setSelectionRange(text.length, text.length);
  }

  // a console whose channel list is a ui.tree: a leaf's run goes to the channel, its fill to the message box, else its value is said; opts.nav, else the page's ?nav= outside a modal, names the branch to open first
  ui.notebook = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console';
    function say(value) {
      if (window.tktConsole) window.tktConsole.say(channel, typeof value === 'string' ? value : '```json\n' + JSON.stringify(value, null, 2) + '\n```');
    }
    var tree = ui.tree({
      branches: opts.branches, say: say,
      // a node's path, as the cursor reaches it, goes into the message box
      focus: function (n) {
        if (n.path) compose(tree.side.ownerDocument, n.path, true);
        if (opts.focus) opts.focus(n);
      },
      nav: 'nav' in opts ? opts.nav : (opts.make ? null : new URLSearchParams(location.search).get('nav')),
      act: function (n) {
        if (n.run && window.tktConsole) window.tktConsole.run(channel, n.run);
        else if (!n.fill) say(n.value !== undefined ? n.value : n.label);
        if (n.fill) compose(tree.side.ownerDocument, n.fill);
      },
    });
    function mount(sec) {
      sec.ownerDocument.documentElement.setAttribute('data-tkt-notebook', '');
      tree.mount(sec);
    }
    return irc.console(Object.assign({}, opts, { side: mount })).then(function (con) {
      tabsOpen(con.frame.closest('.tkt-card'), tree.go);
      con.nav = tree.go;
      con.show = tree.show;
      con.act = tree.act;
      return con;
    });
  };
  ui.notebook.modal = function (opts) { return irc.console.modal(Object.assign({}, opts, { notebook: true })); };

  // a ui.tree with no buffer or composer, in opts.into or a new card: a leaf picked fires tkt-pick with its pick field, else the leaf, and calls opts.pick with it
  ui.selector = function (opts) {
    opts = opts || {};
    var into = opts.into || ui.card(cardSpec(opts, 'tkt-ui-selector-card'));
    var body = into.querySelector(':scope > .tkt-card-body') || into.body || into;
    var sec = document.createElement('section');
    sec.className = 'tkt-selector';
    sec.tabIndex = 0;
    var tree = ui.tree({
      branches: opts.branches, nav: opts.nav, focus: opts.focus,
      say: function (v) { ui.toast(String(v), 'danger'); },
      act: function (n) {
        var v = n.pick !== undefined ? n.pick : n;
        sec.dispatchEvent(new CustomEvent('tkt-pick', { bubbles: true, detail: v }));
        if (opts.pick) opts.pick(v, n);
      },
    });
    body.append(sec);
    tree.mount(sec);
    tabsOpen(sec.closest('.tkt-card'), tree.go);
    return { el: sec, card: into, nav: tree.go, reveal: tree.reveal, show: tree.show, focus: function () { sec.focus(); } };
  };

  // a selector in a modal, reused by key as a console's is
  ui.selector.modal = function (opts) {
    opts = opts || {};
    var key = opts.key || 'tkt-ui-selector';
    var dialog = document.querySelector('dialog.tkt-ui-selector-modal[data-selector-key="' + CSS.escape(key) + '"]');
    if (!dialog) {
      dialog = ui.modal(cardSpec(opts, 'tkt-ui-selector-modal'));
      dialog.dataset.selectorKey = key;
      dialog.tktSelector = ui.selector(Object.assign({}, opts, { into: dialog.card }));
    }
    if (!dialog.open) dialog.showModal();
    dialog.tktSelector.focus();
    return Object.assign({ dialog: dialog }, dialog.tktSelector);
  };
  ui.selector.spa = function (opts) {
    opts = opts || {};
    var view = ui.spa(cardSpec(opts, 'tkt-ui-selector-spa'));
    return Object.assign({ view: view }, ui.selector(Object.assign({}, opts, { into: view.card })));
  };

  // a selector modal as a promise: the leaf picked, as tkt-pick carries it, else null when it closes with none
  var picking = {};
  ui.selector.pick = function (opts) {
    opts = opts || {};
    var key = opts.key || 'tkt-ui-pick';
    return new Promise(function (ok) {
      if (picking[key]) picking[key](null);
      var settle = picking[key] = function (v) { if (picking[key] === settle) delete picking[key]; ok(v); };
      settle.focus = opts.focus;
      // a reused dialog keeps its first pick and focus handlers, so they look up whichever call is waiting now
      var s = ui.selector.modal(Object.assign({}, opts, { key: key, focus: function (n) {
        if (picking[key] && picking[key].focus) picking[key].focus(n);
      }, pick: function (v) {
        if (picking[key]) picking[key](v);
        document.querySelector('dialog[data-selector-key="' + CSS.escape(key) + '"]').close();
      } }));
      if (!s.dialog._tktPickClose) s.dialog.addEventListener('close', function () { if (picking[key]) picking[key](null); });
      s.dialog._tktPickClose = true;
    });
  };
  ui.notebook.pick = ui.selector.pick;

  // the options of a console that shows one conversation, a channel or a direct chat: no channel list, and no leave, close or rejoin
  irc.console.SINGLE = { rejoin: false, close: false, sideClosed: true };

  // irc.console in a modal, or ui.notebook with opts.notebook; opts.dialogClass and opts.frameClass are added to the dialog's and the frame's classes, opts.bare leaves out its card's label row, and opts.pop gives its header a lamp that pops it out as a minimap, where it starts if opts.pop is out, placed by opts.minimap as ui.minimap places one. a second call with the same key opens the same dialog again, bare or not as that call says
  irc.console.modal = function (opts) {
    opts = opts || {};
    var channel = opts.channel || '#console', key = opts.key || 'tkt-console-' + channel.replace(/^#/, '');
    var dialog = document.querySelector('dialog.tkt-ui-console-modal[data-console-key="' + CSS.escape(key) + '"]');
    if (!dialog) {
      dialog = ui.modal(cardSpec(opts, 'tkt-ui-console-modal ' + (opts.dialogClass || '')));
      dialog.dataset.consoleKey = key;
      dialog.tktConsole = (opts.make || (opts.notebook ? ui.notebook : irc.console))(Object.assign({}, opts, { key: key, into: dialog.card, bare: true, className: 'tkt-ui-console-frame ' + (opts.frameClass || '') }));
      if (opts.pop) pops(dialog, opts);
    }
    dialog.classList.toggle('tkt-ui-console-bare', !!opts.bare);
    if (!dialog.open) open(dialog);
    return dialog.tktConsole.then(function (c) {
      if (c.frame) escapes(c.frame, dialog);
      if (c.frame && dialog.tktPops) dialog.tktPops(c.frame);
      return Object.assign({ dialog: dialog }, c);
    });
  };
  // a console's dialog shown as it was left: as the modal, or popped out over the page
  function open(dialog) { if (dialog.tktPopper) dialog.tktPopper.open(); else dialog.showModal(); }
  // a console modal whose header lamp pops it out as a minimap and back, a frame moved being a frame loaded again
  function pops(dialog, opts) {
    var frame = null;
    function mark() {
      if (!frame) return;
      frame._tktPop = popper.out ? 'out' : 'in';
      try { frame.contentDocument.documentElement.setAttribute('data-tkt-pop', frame._tktPop); } catch (e) { /* not loaded yet */ }
    }
    var popper = dialog.tktPopper = ui.modal.pops(dialog, Object.assign({ title: opts.title || opts.channel || 'Console', icon: opts.icon || 'terminal-2', flip: mark }, opts.minimap));
    dialog.addEventListener('tkt-console-pop', function () { popper.pop(); });
    // the console's frame, once it is made, is told which way the dialog is
    dialog.tktPops = function (made) { frame = made; mark(); };
    if (opts.pop === 'out') popper.pop(true);
  }
  // Esc pressed inside a modal's frame closes the dialog, as it does outside the frame
  function escapes(frame, dialog) {
    function setup() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement || doc.tktEscapes) return;
      doc.tktEscapes = true;
      doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && dialog.open && !(dialog.tktPopper && dialog.tktPopper.out)) dialog.close(); });
    }
    if (!frame.tktEscapes) { frame.tktEscapes = true; frame.addEventListener('load', setup); }
    setup();
  }

  // irc.console as the page's whole main display: the same card spec as the modal, in a ui.spa view
  irc.console.spa = function (opts) {
    opts = opts || {};
    var view = ui.spa(cardSpec(opts, 'tkt-ui-console-spa'));
    return (opts.make || irc.console)(Object.assign({}, opts, { into: view.card, bare: true, className: 'tkt-ui-console-frame' }))
      .then(function (c) { return Object.assign({ view: view }, c); });
  };
  // a console's card spec: its title as the label, with the card options a caller gave
  function cardSpec(opts, className) {
    return { className: className, kind: 'tkt-card-frame ' + (opts.kind || ''), label: opts.label || esc(opts.title || opts.channel || '#console'),
             tabs: opts.tabs, active: opts.active, meta: opts.meta, tools: opts.tools, attrs: opts.attrs };
  }
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
  // a notebook modal in small type, its tree closed to a thin edge that drags it open; Esc, or a backtick in an empty composer, closes it. opts.opacity, 0.92 unless given, is how solid its backgrounds are
  irc.console.min = function (opts) {
    opts = opts || {};
    return irc.console.modal(Object.assign({ notebook: true }, opts)).then(function (con) { return minFrame(con, opts); });
  };
  // a console's frame in small type with its side closed to a thin edge; in a modal, Esc or a backtick in an empty composer closes the dialog
  function minFrame(con, opts) {
    var frame = con.frame;
    function setup() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.documentElement || doc.tktMin) return;
      doc.tktMin = true;
      doc.documentElement.setAttribute('data-tkt-min', '');
      doc.documentElement.style.setProperty('--tkt-min-opacity', opts.opacity === undefined ? 0.92 : opts.opacity);
      doc.documentElement.style.removeProperty('--tkt-lhs');
      if (!con.dialog) return;
      doc.addEventListener('keydown', function (e) {
        var blank = e.key === '`' && e.target.matches && e.target.matches('#composer :is(input, textarea)') && !e.target.value;
        if (blank) e.preventDefault();
        if ((e.key === 'Escape' || blank) && con.dialog.open) con.dialog.close();
      });
    }
    if (!frame.tktMinFrame) { frame.tktMinFrame = true; frame.addEventListener('load', setup); }
    setup();
    if (con.dialog) focusComposer(frame);
    return con;
  }
  function focusComposer(frame) {
    var input;
    try { input = frame.contentDocument.querySelector('#composer input, #composer textarea'); } catch (e) { return; }
    if (input) input.focus(); else frame.addEventListener('load', function () { focusComposer(frame); }, { once: true });
  }

  // a console.modal on the irc server joined to #all, in console.min's small type, its composer on top and no timestamps; a second call opens the same dialog again
  irc.console.quake = function (opts) {
    var given = Object.assign({}, QUAKE, irc.console.quake.opts, opts);
    if (!given.src && !given.handle) given.src = ircAddress(given.channel);
    return irc.console.modal(Object.assign({ dialogClass: 'tkt-quake-modal', frameClass: 'tkt-quake-frame' }, given)).then(function (con) {
      return quakeFrame(minFrame(con, given), given);
    });
  };
  // irc.console.quake in a card rather than a modal: opts.into, else a new card after the page's content; a second call with the same key reuses its frame
  irc.console.quake.card = function (opts) {
    var given = Object.assign({}, QUAKE, irc.console.quake.opts, opts);
    if (!opts || !opts.key) given.key = 'tkt-quake-card-' + given.channel.replace(/^#/, '');
    if (!given.src && !given.handle) given.src = ircAddress(given.channel);
    var card = typeof given.into === 'string' ? document.querySelector(given.into) : given.into;
    if (!card) {
      card = ui.card(cardSpec(given));
      (document.querySelector('.container > .content') || document.body).append(card);
    }
    card.classList.add('tkt-card-frame');
    var make = Object.assign({}, given, { into: card, bare: true, className: 'tkt-ui-console-frame tkt-quake-frame ' + (given.frameClass || '') });
    return irc.console(make).then(function (con) {
      return quakeFrame(minFrame(Object.assign({ card: card }, con), given), given);
    });
  };
  // the quake frame's ways, in a modal or a card: its height following its lines, and the bottom kept in view while the reader is there
  function quakeFrame(con, given) {
    var frame = con.frame;
    // in a modal, the page title pulses while the console is open with focus inside it
    function think() {
      if (con.dialog) setTimeout(function () { ui.thinking(con.dialog.open && document.activeElement === frame, 'quake'); });
    }
    function mark() {
      var doc;
      try { doc = frame.contentDocument; } catch (e) { return; }
      if (!doc || !doc.body || doc.tktQuake) return;
      doc.tktQuake = true;
      doc.documentElement.setAttribute('data-tkt-quake', '');
      doc.documentElement.toggleAttribute('data-tkt-topic', !!given.topic);
      doc.addEventListener('load', function () { grow(frame); }, true);
      doc.addEventListener('focusin', think);
      doc.addEventListener('focusout', think);
      think();
      doc.addEventListener('scroll', function (e) {
        var b = e.target;
        if (b.id === 'buffer') doc.tktAtFoot = b.scrollHeight - b.scrollTop - b.clientHeight < 4;
      }, true);
      var sized = new doc.defaultView.ResizeObserver(function () { grow(frame); }), seen = [];
      function watch() {
        [doc.querySelector('#buffer .logline-list'), doc.getElementById('composer')].forEach(function (el) {
          if (el && seen.indexOf(el) < 0) { seen.push(el); sized.observe(el); }
        });
        grow(frame);
      }
      new doc.defaultView.MutationObserver(watch).observe(doc.body, { childList: true, subtree: true });
      watch();
    }
    if (!frame.tktQuake) {
      frame.tktQuake = true;
      frame.addEventListener('load', mark);
      if (con.dialog) con.dialog.addEventListener('close', think);
    }
    mark();
    grow(frame);
    return con;
  }
  // the quake frame's height follows its lines, from its css floor up to its css ceiling, past which the buffer scrolls
  function grow(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    var list = doc && doc.querySelector('#buffer .logline-list'), composer = doc && doc.getElementById('composer');
    if (!list || !composer || !frame.offsetParent) return;
    var input = composer.querySelector('textarea');
    if (input) { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, Math.round(window.innerHeight / 3)) + 'px'; }
    var shown = [].some.call(list.children, function (c) { return c.offsetHeight > 0; });
    var header = doc.getElementById('buffer-header'), dialog = doc.querySelector('.dialog .dialog-body');
    var tabs = doc.documentElement.hasAttribute('data-tkt-tabs') && doc.getElementById('buffer-list');
    var want = (shown ? list.scrollHeight : 0) + composer.offsetHeight + (header ? header.offsetHeight : 0) + (tabs ? tabs.offsetHeight : 0) + 2;
    // a gamja dialog, as /help opens, gets room for all of itself
    if (dialog) want = Math.max(want, dialog.scrollHeight + 48);
    // a side holding a trace, or given to hold one, gets room to read it from its first sizing, however few the lines beside it
    var traced = frame._tktSide && frame._tktSide.trace || doc.querySelector('#tkt-side > iframe.tkt-side-trace:not([hidden])');
    if (traced && !frame.closest('.tkt-toast-console')) want = Math.max(want, Math.round(window.innerHeight * .6));
    frame.style.setProperty('--tkt-quake-h', want + 'px');
    var buffer = doc.getElementById('buffer');
    if (buffer && doc.tktAtFoot !== false) buffer.scrollTop = buffer.scrollHeight;
  }
  var QUAKE = { channel: '#all', key: 'tkt-quake', title: 'Console', composer: 'top', timestamps: false, topic: true };
  // gamja on the irc server joined to channel as a fresh nick, from what the ui plugin's init put in the skin header; null without it
  function ircAddress(channel) {
    var wrap = document.querySelector('[data-tkt-irc]'), info;
    try { info = JSON.parse(wrap.getAttribute('data-tkt-irc')); } catch (e) { return null; }
    var nick = info.nick + '-' + Math.random().toString(16).slice(2, 6);
    var server = { auth: 'disabled', nick: 'tkt-*', autoconnect: true, url: 'ws://' + location.hostname + ':' + info.port + '/_/irc', autojoin: [] };
    return FILES + '/vendor/gamja/index.html?' + new URLSearchParams({ nick: nick, channels: channel, config: JSON.stringify({ server: server }) });
  }
  // shows the quake console, or hides it with false; no argument flips it. returns whether it is now shown
  irc.console.quake.toggle = function (on) {
    var dialog = quakeDialog(), show = on === undefined ? !(dialog && dialog.open) : !!on;
    if (!show) { irc.console.quake.close(); return false; }
    irc.console.quake();
    return true;
  };
  irc.console.quake.close = function () {
    var dialog = quakeDialog();
    if (dialog && dialog.open) { dialog.close(); ui.thinking(false, 'quake'); }
  };
  function quakeDialog() {
    var key = Object.assign({}, QUAKE, irc.console.quake.opts).key;
    return document.querySelector('dialog.tkt-ui-console-modal[data-console-key="' + CSS.escape(key) + '"]');
  }
  ui.notebook.spa = function (opts) { return irc.console.spa(Object.assign({}, opts, { make: ui.notebook })); };

  // a chat icon button for target, its label the tooltip; irc and nick are the irc plugin's address and the user's nick
  ui.chatButton = function (target, label, irc, nick) {
    var b = ui.iconButton('message-circle', label);
    b.classList.add('tkt-ui-chat');
    b.dataset.chat = target;
    b.dataset.irc = irc;
    b.dataset.nick = nick;
    return b;
  };
  // a server drawn button.tkt-ui-chat gets its icon here, and every one opens its chat on a click
  function chatsReady() {
    document.querySelectorAll('button.tkt-ui-chat:empty').forEach(function (b) {
      b.classList.add('tkt-ui-iconbtn');
      b.setAttribute('aria-label', b.title);
      b.append(ui.icon('message-circle'));
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.tkt-ui-chat[data-chat]');
    if (b) ui.chat(b.dataset.chat, { irc: b.dataset.irc, nick: b.dataset.nick });
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chatsReady); else chatsReady();

  Object.assign(_, { cardSpec: cardSpec, consoleReady: consoleReady, irc: irc, minFrame: minFrame, quakeFrame: quakeFrame });
})();
