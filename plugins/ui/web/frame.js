// the embedded gamja is same-origin, so each load of it gets tkt's override stylesheet, also in frames added later, as a Chat action's card
(function () {
  var me = document.currentScript, href = me && me.dataset.css;
  if (!href || window.tktIrcFrame) return;
  var uiJs = document.querySelector('script[src*="/ui.js"]'), UI_CSS = uiJs ? uiJs.src.replace(/\/ui\.js(\?.*)?$/, '/ui.css') : '';
  window.tktIrcFrame = true;
  // every page with a gamja frame shows a bot at work in it, its job's log in a console toast
  if (!window.tktIrcTyping) document.head.appendChild(Object.assign(document.createElement('script'), { src: href.replace(/\/gamja\.css(\?.*)?$/, '/typing.js') }));
  // the framed page follows the site's light or dark theme, also when it is switched
  function theme(doc) {
    var mine = document.documentElement.getAttribute('data-theme');
    doc.documentElement.setAttribute('data-theme', mine || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  }
  // and shows its shy elements when the page shows its own
  function shy(doc) { doc.documentElement.classList.toggle('tkt-shy-shown', document.documentElement.classList.contains('tkt-shy-shown')); }
  var themed = [];
  new MutationObserver(function () { themed.forEach(theme); themed.forEach(shy); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
  function skin(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    // a frame still being parsed has no body yet; its load skins it
    if (!doc || !doc.head || !doc.body || doc.documentElement.hasAttribute('data-tkt-skinned')) return;
    doc.documentElement.setAttribute('data-tkt-skinned', '');
    theme(doc);
    shy(doc);
    themed.push(doc);
    // the build puts both styles in gamja's head; a gamja built without them gets them late
    [UI_CSS, href].forEach(function (h, i) {
      if (!h || doc.getElementById(i ? 'tkt-gamja-css' : 'tkt-ui-css')) return;
      var link = doc.createElement('link');
      link.id = i ? 'tkt-gamja-css' : 'tkt-ui-css';
      link.rel = 'stylesheet';
      link.href = h;
      doc.head.appendChild(link);
    });
    grip(doc);
    arrows(doc);
    turns(doc);
    if ((frame.dataset.init || frame.dataset.join) && doc.URL !== 'about:blank') setup(frame, doc);
    // gamja's channel rows are drawn as tkt chips
    function tag() {
      doc.querySelectorAll('#buffer-list li.type-channel > a:not(.tkt-wgt)').forEach(function (a) { a.classList.add('tkt-wgt', 'tkt-irc-chan-chip'); });
      doc.querySelectorAll('#buffer-list li.type-channel:not(:has(> .tkt-irc-chan-leave)) > a.tkt-irc-chan-chip').forEach(function (a) { a.after(leave(doc, a)); });
      doc.querySelectorAll('#buffer-list li.type-server > a').forEach(function (a) { if (a.textContent !== 'Session') a.textContent = 'Session'; });
    }
    new doc.defaultView.MutationObserver(tag).observe(doc.documentElement, { childList: true, subtree: true });
    tag();
  }
  // a turn that looks like markdown: a fence, heading, list, quote, table row, or bold or code span
  var MARKDOWN = /^\s*(```|~~~|#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\|)|\*\*|`[^`\n]+`/m;
  // a turn that is only log lines, as ui.logFence makes one: drawn here with prism, and offered no section buttons
  var LOG_TURN = /^```log\n([\s\S]*)\n```$/;
  // a model's thinking, as a harness writes it to a job's log
  var THINKING = /^thinking: /;
  // a turn that is one event's line, as the event; null for any other turn
  function eventOf(text) { return window.tktUi && window.tktUi.logEvent ? window.tktUi.logEvent(text) : null; }
  // the classes a console toast sets on its frame, its own and its lamps', mirrored onto the frame's body
  var LAMPS = ['tkt-toast-frame', 'tkt-log-frame', 'tkt-log-notimes', 'tkt-log-raw'];
  // a console toast grows to fit a log line wider than itself, up to three quarters of the page, and never shrinks back
  function widen(doc, pre, bottom) {
    var frame = doc.defaultView.frameElement, toast = frame && frame.closest('.tkt-toast-console');
    pre.style.whiteSpace = 'pre';
    var extra = pre.scrollWidth - pre.clientWidth;
    pre.style.whiteSpace = '';
    // one with a trace beside its log keeps the size it was given, a tool's small and a task's wide
    if (!toast || extra <= 0 || doc.querySelector('#tkt-side > .tkt-side-trace')) return;
    var want = Math.min(window.innerWidth * 0.75, toast.offsetWidth + extra + 16);
    if (want > toast.offsetWidth) toast.style.width = Math.round(want) + 'px';
    if (bottom) bottom();
  }
  // each turn's rendered html by its text, so gamja's redraws of a line reuse it
  var rendered = new Map();
  function renderTurn(text) {
    if (!rendered.has(text)) {
      var md = window.tktUi && window.tktUi.markdown;
      rendered.set(text, (md ? Promise.resolve(text).then(md) : Promise.reject(new Error('no markdown'))).catch(function () { rendered.delete(text); return null; }));
    }
    return rendered.get(text);
  }
  // mermaid lays a diagram out only in its own page, so each is drawn off screen here and its finished copy moved into the frame
  function diagrams(doc, box, done) {
    var codes = box.querySelectorAll('code.language-mermaid');
    if (!codes.length || !window.tktMermaid) return;
    var stage = document.createElement('div'), slots = [];
    stage.className = 'tkt-mermaid-stage';
    codes.forEach(function (c) {
      var slot = doc.createElement('div'), pre = document.createElement('pre'), code = document.createElement('code');
      code.className = 'language-mermaid';
      code.textContent = c.textContent;
      pre.append(code);
      stage.append(pre);
      (c.closest('pre') || c).replaceWith(slot);
      slots.push(slot);
    });
    document.body.append(stage);
    window.tktMermaid(stage);
    var watch = new MutationObserver(function () {
      var drawn = stage.querySelectorAll('.tkt-mermaid');
      if ([].some.call(drawn, function (d) { return !d.querySelector(':scope > svg'); })) return;
      watch.disconnect();
      drawn.forEach(function (d, i) {
        var copy = doc.importNode(d, true);
        // the policy also refuses style attributes, but not styles set from script, so each element's is set again
        var from = [d].concat([].slice.call(d.querySelectorAll('[style]'))), to = [copy].concat([].slice.call(copy.querySelectorAll('[style]')));
        to.forEach(function (el, k) { if (from[k]) el.style.cssText = from[k].getAttribute('style') || ''; });
        // gamja's policy refuses a diagram's own style element, so its rules go into the frame as a constructed sheet
        copy.querySelectorAll('svg > style').forEach(function (s) {
          var sheet = new doc.defaultView.CSSStyleSheet();
          sheet.replaceSync(s.textContent);
          doc.adoptedStyleSheets = doc.adoptedStyleSheets.concat(sheet);
        });
        if (slots[i]) slots[i].replaceWith(copy);
      });
      stage.remove();
      done();
    });
    watch.observe(stage, { childList: true, subtree: true });
  }
  // the tag classes a line's dagger tooltip lists, in order
  var META = [/^tkt-irc-tag-(agent)--(.+)$/, /^tkt-irc-tag-(model)--(.+)$/, /^tkt-irc-tag-(tool)--(.+)$/,
              /^tkt-irc-tag-(agent-default)--(.+)$/];

  function meta(doc) {
    doc.querySelectorAll('#buffer .logline[class*="tkt-irc-tag-"]:not([data-tkt-meta])').forEach(function (line) {
      var said = [];
      META.forEach(function (re) {
        [].forEach.call(line.classList, function (c) { var m = re.exec(c); if (m) said.push(m[1] + ': ' + m[2]); });
      });
      line.dataset.tktMeta = said.length ? 'shown' : '';
      var nick = line.querySelector('.nick');
      if (said.length && nick) nick.title = said.join('\n');
      // the multiline tag only says how a turn was carried, so it is not listed
      var all = [].map.call(line.classList, function (c) { var m = /^tkt-irc-tag-(.+?)--(.+)$/.exec(c); return m && m[1] !== 'multiline' && m[1] + '=' + m[2]; }).filter(Boolean);
      var box = doc.createElement('span');
      box.className = 'tkt-irc-tags tkt-message-tags';
      box.textContent = all.join(' ');
      if (all.length && nick) nick.after(box);
    });
  }

  // the drawn event a line follows, past blank lines and lines that event has taken in; null when another line comes between
  function eventBefore(line) {
    var p = lineBefore(line);
    return p && p.dataset.tktEvent === 'drawn' ? p.querySelector(':scope > .tkt-turn-event > *') : null;
  }
  // the line a line follows, past blank lines and lines another has taken in
  function lineBefore(line) {
    var p = line.previousElementSibling;
    while (p && p.classList.contains('logline') && (p.dataset.tktEvent === 'joined' || !lineText(p))) p = p.previousElementSibling;
    return p;
  }
  // a turn that is one grep's or one read's fence, as an agent's filter writes it: which of the two, and the command it holds
  var ROW_TURN = /^```bash\n# (Grep|Read)\n([\s\S]*)\n```$/;
  // such a fence with the commands of the fences of its kind it has taken in, all in the one fence
  function rowFence(line, text) {
    var own = ROW_TURN.exec(text), all = [own[2]];
    for (var n = line.nextElementSibling; n && n.dataset.tktEvent === 'joined'; n = n.nextElementSibling) {
      var said = n.querySelector('.tkt-turn-text[data-tkt-text]'), more = said && ROW_TURN.exec(said.dataset.tktText);
      if (more && more[1] === own[1]) all.push(more[2]);
    }
    return '```bash\n# ' + own[1] + '\n' + all.join('\n') + '\n```';
  }

  // a line's words without its time, and for a message without its sender too; a turn's is its markdown source
  function lineText(l) {
    var turn = l.querySelector('.tkt-turn-text[data-tkt-text]');
    if (turn) return turn.dataset.tktText.trim();
    var c = l.cloneNode(true);
    c.querySelectorAll('.timestamp, .tkt-irc-tags, .tkt-irc-offer').forEach(function (n) { n.remove(); });
    if (c.querySelector(':scope > .nick-caret')) c.querySelectorAll(':scope > .nick, :scope > .nick-caret').forEach(function (n) { n.remove(); });
    return c.textContent.trim();
  }

  // each offer tag on a bot's reply is a button posting the channel and the line's whole text to its rpc
  var OFFERS = [{ tag: 'note', words: ['comment', 'note'], method: 'session.note', title: 'Save this reply as a ',
                  done: saved, failed: 'Could not save the ' }];

  // the toast for a saved note: the bot's chip, then the resource's chip, linked to the note itself
  function saved(r, line, word) {
    var ui = window.tktUi, nick = line.querySelector('.nick'), name = nick ? nick.textContent.trim() : '';
    var chips = { ticket: function () { return ui.chip('ticket', { id: r.id }); }, wiki: function () { return ui.chip('wiki', { name: r.id }); } };
    if (!ui || !ui.chip || !chips[r.kind]) return word + ' saved on ' + r.urn;
    var box = document.createElement('span'), tool = /\btkt-irc-tag-tool--/.test(line.className);
    var target = chips[r.kind](), link = target.querySelector('a[href]') || (target.matches('a[href]') && target);
    if (link && r.anchor) link.hash = r.anchor;
    box.append(ui.chip('bot', { nick: name, kind: tool ? 'tool' : 'agent' }), document.createTextNode(' reply saved as a ' + word + ' on '), target);
    return box;
  }

  // the replies saved through an offer, by channel, sender and text, each with its pill's label, so a line gamja draws again stays folded
  var moved = new Map();
  function movedKey(doc, line) {
    var title = doc.querySelector('#buffer-header .title'), nick = line.querySelector('.nick');
    return [title ? title.textContent.trim() : '', nick ? nick.textContent.trim() : '', lineText(line)].join('\n');
  }
  // a saved reply folds to a pill saying where it went, its button spent
  function fold(line, b, label) {
    line.dataset.tktOffer = 'saved';
    line.dataset.foldLabel = label;
    b.disabled = true;
  }

  function offers(doc) {
    OFFERS.forEach(function (o) { o.words.forEach(function (word) {
      doc.querySelectorAll('#buffer .logline.tkt-irc-tag-' + o.tag + '--' + word + ':not([data-tkt-offer-' + o.tag + '])').forEach(function (line) {
        line.setAttribute('data-tkt-offer-' + o.tag, '');
        var nick = line.querySelector('.nick'), b = doc.createElement('button');
        if (!nick) return;
        b.type = 'button';
        b.className = 'tkt-irc-offer tkt-message-actions tkt-irc-offer-' + o.tag;
        b.textContent = word + '!';
        b.title = o.title + word;
        b.addEventListener('click', function (e) {
          e.preventDefault(); e.stopPropagation();
          var ui = window.tktUi, rpc = window.tkt && window.tkt.rpc, title = doc.querySelector('#buffer-header .title');
          if (!rpc || !title) return ui && ui.toast(o.failed + ': no jsonrpc', 'danger');
          var key = movedKey(doc, line);
          b.disabled = true;
          line.dataset.tktOffer = 'saving';
          var tags = {};
          try { tags = JSON.parse(line.dataset.tktTags || '{}'); } catch (err) { /* no tags to pass on */ }
          rpc.call(o.method, { channel: title.textContent.trim(), text: lineText(line), bot: nick.textContent.trim().replace(/^[~&@%+]/, ''), actor: tags.prompt || '' })
            .then(function (r) {
              var label = 'saved as a ' + word + ' on ' + r.kind + ' ' + String(r.id).slice(0, 10);
              moved.set(key, label);
              fold(line, b, label);
              if (ui) ui.toast(o.done(r, line, word), 'success');
              if (ui && ui.noteWritten) ui.noteWritten(r).catch(function () {});
            }, function (err) {
              b.disabled = false;
              delete line.dataset.tktOffer;
              if (ui) ui.toast(o.failed + word + ': ' + err.message, 'danger');
            });
        });
        (line.querySelector('.tkt-irc-tags') || nick).after(b);
        var was = moved.get(movedKey(doc, line));
        if (was) fold(line, b, was);
      });
    }); });
  }

  // each bot urn action, by its draft, on each markdown turn: it asks its bot about the turn in the channel, which draws its reply there and writes nothing back
  var sectionButtons = null;
  function asks(doc) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return;
    var fe = doc.defaultView.frameElement;
    var local = doc.documentElement.hasAttribute('data-tkt-console') || !!doc.querySelector('link[data-tkt-console]');
    if (local || (fe && (fe.classList.contains('tkt-toast-frame') || fe.classList.contains('tkt-log-frame')))) {
      doc.querySelectorAll('#buffer .tkt-irc-ask').forEach(function (b) { b.remove(); });
      return;
    }
    if (!sectionButtons) {
      // a bot action is one whose manager is the bot manager or extends it, with a draft among its sinks
      sectionButtons = rpc.call('ui.actions', {}).then(function (list) {
        var man = window.tkt.ui.actionman, bot = man('ui.bot');
        return Promise.all((list || []).map(function (act) {
          return man.ready(act.ui).then(function (m) {
            var isBot = m === bot || bot.isPrototypeOf(m);
            return isBot && (m.sinks || []).indexOf('draft') >= 0 ? { name: act.name, label: act.label, bot: m.bot } : null;
          }, function () { return null; });
        }));
      }).then(function (found) { return found.filter(Boolean); }).catch(function () { return []; });
    }
    sectionButtons.then(function (found) {
      doc.querySelectorAll('#buffer .logline.tkt-turn:not([data-tkt-asks])').forEach(function (line) {
        line.setAttribute('data-tkt-asks', '');
        var said = line.querySelector('.tkt-turn-text[data-tkt-text]');
        if (said && (LOG_TURN.test(said.dataset.tktText) || eventOf(said.dataset.tktText))) return;
        var nick = line.querySelector('.nick'), who = nick ? nick.textContent.trim().replace(/^[~&@%+]/, '') : '';
        (found || []).forEach(function (it) {
          if (!nick || who.toLowerCase() === it.bot.toLowerCase()) return;
          var b = doc.createElement('button');
          b.type = 'button';
          b.className = 'tkt-irc-offer tkt-irc-ask tkt-message-actions tkt-irc-offer-' + it.name;
          b.textContent = it.name + '!';
          b.title = it.label + ': ask ' + it.bot + ' about this message';
          b.addEventListener('click', function (e) {
            e.preventDefault(); e.stopPropagation();
            var text = lineText(line).replace(/\s+/g, ' ').slice(0, 300);
            send(doc, '@' + it.bot + ' ' + it.name + ' this message from ' + who + ': ' + text);
            if (window.tktUi) window.tktUi.toast(it.label + ': asked ' + it.bot, 'info');
          });
          (line.querySelector('.tkt-irc-tags') || nick).after(b);
        });
      });
    });
  }

  // the header's switches: each a class on the frame's body, kept per viewer
  var SWITCHES = [{ name: 'markdown', cls: 'tkt-md-off', on: false, title: 'Render markdown' },
                  { name: 'tags', cls: 'tkt-tags-all', on: true, title: 'Display all tags' },
                  { name: 'actions', cls: 'tkt-actions-off', on: false, title: 'Show Message Actions' }];

  function remembered(key) {
    try { return localStorage.getItem('tkt-console-' + key); } catch (e) { return null; }
  }

  function remember(key, value) {
    try { localStorage.setItem('tkt-console-' + key, value); } catch (e) { /* storage refused */ }
  }

  function switches(doc) {
    if (!doc.body.dataset.tktSwitches) {
      doc.body.dataset.tktSwitches = 'set';
      SWITCHES.forEach(function (s) { doc.body.classList.toggle(s.cls, remembered(s.name) === (s.on ? '1' : '0')); });
    }
    var head = doc.querySelector('#buffer-header .description');
    if (!head || head.querySelector('.tkt-console-toggles')) return;
    var box = doc.createElement('span');
    box.className = 'tkt-console-toggles';
    SWITCHES.forEach(function (s) {
      var b = doc.createElement('button');
      b.type = 'button';
      b.className = 'tkt-console-toggle tkt-console-toggle-' + s.name;
      b.title = s.title;
      var sync = function () { b.setAttribute('aria-pressed', String(doc.body.classList.contains(s.cls) === s.on)); };
      b.addEventListener('click', function () {
        doc.body.classList.toggle(s.cls);
        remember(s.name, doc.body.classList.contains(s.cls) ? (s.on ? '1' : '0') : (s.on ? '0' : '1'));
        sync();
      });
      sync();
      box.append(b);
    });
    var rejoin = doc.createElement('button');
    rejoin.type = 'button';
    rejoin.className = 'tkt-console-toggle tkt-console-toggle-rejoin';
    rejoin.title = 'Channel: Part / Rejoin';
    rejoin.addEventListener('click', function () {
      var title = doc.querySelector('#buffer-header .title'), chan = title && title.textContent.trim();
      if (!chan || chan[0] !== '#') return;
      command(doc, '/part');
      doc.defaultView.setTimeout(function () { command(doc, '/join ' + chan); }, 500);
    });
    box.append(rejoin);
    var clear = doc.createElement('button');
    clear.type = 'button';
    clear.className = 'tkt-console-toggle tkt-console-toggle-clear';
    clear.title = 'Forget Session';
    clear.addEventListener('click', function () { command(doc, '/clear'); });
    box.append(clear);
    var pop = doc.createElement('button');
    pop.type = 'button';
    pop.className = 'tkt-console-toggle tkt-console-toggle-pop';
    pop.title = 'Minimap: float this over the page, or return it';
    pop.addEventListener('click', function () { doc.defaultView.frameElement.dispatchEvent(new CustomEvent('tkt-console-pop', { bubbles: true })); });
    box.append(pop);
    head.append(box);
  }

  // a slash command typed into gamja's composer and submitted once
  function command(doc, text) {
    var win = doc.defaultView, box = doc.querySelector('#composer input, #composer textarea'), form = box && box.form;
    if (!form) return;
    var proto = box.tagName === 'TEXTAREA' ? win.HTMLTextAreaElement : win.HTMLInputElement;
    Object.getOwnPropertyDescriptor(proto.prototype, 'value').set.call(box, text);
    box.dispatchEvent(new win.Event('input', { bubbles: true }));
    win.setTimeout(function () { form.requestSubmit(); }, 50);
  }

  // a log's lone prose line, between turns, leads with a mark its transcript draws, base or agent, in place of a harness's thinking label; a run of plain lines is an answer
  function lones(doc) {
    var lines = doc.querySelectorAll('#buffer .logline.talk:not(.tkt-turn)');
    lines.forEach(function (line) {
      if (line._tktSaid !== undefined) return;
      var lead = [], first = null;
      for (var n = line.firstChild; n && !first; n = n.nextSibling) {
        if (n.nodeType === 3 && !n.data.trim()) lead.push(n);
        else if (n.nodeType !== 1 || !n.matches('.timestamp, .nick, .nick-caret')) first = n;
      }
      line._tktSaid = first ? line.textContent.slice(line.textContent.indexOf(first.textContent)).trim() : '';
      line._tktFirst = first;
      if (!line._tktSaid) return;
      lead.forEach(function (w) { w.data = ''; });
      if (first.nodeType === 3) first.data = first.data.replace(/^\s+/, '').replace(THINKING, '');
    });
    function plain(l) { return l && l.matches('.logline.talk:not(.tkt-turn)'); }
    function near(l, step) {
      for (l = l[step]; plain(l) && !l._tktSaid; l = l[step]);
      return l;
    }
    lines.forEach(function (line) {
      var said = line._tktSaid, next = line.nextElementSibling;
      var held = next && next.querySelector('.tkt-turn-text[data-tkt-text]');
      var fenced = /^```[ \t]*(\n|$)/.test(held ? held.dataset.tktText : '');
      var alone = !plain(near(line, 'previousElementSibling')) && !plain(near(line, 'nextElementSibling'));
      var on = !!said && alone && !fenced && !/^["{}[\]]/.test(said);
      line.dataset.tktLone = on ? 'on' : 'off';
      var mark = line.querySelector(':scope > .tkt-lone-mark');
      if (on && !mark) {
        mark = doc.createElement('span');
        mark.className = 'tkt-lone-mark';
        mark.setAttribute('aria-hidden', 'true');
        line.insertBefore(mark, line._tktFirst);
      } else if (!on && mark) mark.remove();
    });
  }

  // a multiline turn that looks like markdown is drawn rendered beneath its emptied text, with prism for fences and mermaid for diagrams
  function turns(doc) {
    function look() {
      var fe = doc.defaultView.frameElement;
      if (fe && doc.body) LAMPS.forEach(function (c) { if (doc.body.classList.contains(c) !== fe.classList.contains(c)) doc.body.classList.toggle(c); });
      if (window.tktUi && window.tktUi.urnDragFrom) window.tktUi.urnDragFrom(doc);
      meta(doc);
      offers(doc);
      asks(doc);
      switches(doc);
      // a console that asked for no message actions keeps them, and their switch, shy
      var quiet = !!fe && fe._tktActions === 'off';
      doc.querySelectorAll('.tkt-message-actions, .tkt-console-toggle-actions').forEach(function (b) { b.classList.toggle('shy', quiet); });
      if (doc.documentElement.hasAttribute('data-tkt-logview')) lones(doc);
      doc.querySelectorAll('#buffer .logline.tkt-turn:not([data-tkt-md])').forEach(function (line) {
        var span = line.querySelector('.tkt-turn-text[data-tkt-text]'), text = span && span.dataset.tktText;
        line.dataset.tktMd = '';
        if (!text) return;
        var buf = doc.getElementById('buffer'), foot = buf && buf.scrollHeight - line.offsetHeight - buf.clientHeight - buf.scrollTop < 40;
        // an event's turn is drawn as its type draws it; one nothing draws stays as its text
        var ev = eventOf(text), before = ev && eventBefore(line);
        // an event the one before it takes in shows there, and its own line is hidden
        if (before && window.tktUi.joinEvent(before, ev, doc)) {
          // the blank lines between the two go with it
          for (var gap = line; gap && gap.dataset.tktEvent !== 'drawn'; gap = gap.previousElementSibling) gap.dataset.tktEvent = 'joined';
          if (foot) buf.scrollTop = buf.scrollHeight;
          return;
        }
        var drawn = ev && window.tktUi.drawEvent(ev, doc);
        if (ev) line.dataset.tktEvent = drawn ? 'drawn' : 'text';
        // a line drawn again takes back in the lines it had joined
        for (var next = line.nextElementSibling; drawn && next && next.dataset.tktEvent === 'joined'; next = next.nextElementSibling) {
          var said = next.querySelector('.tkt-turn-text[data-tkt-text]');
          window.tktUi.joinEvent(drawn, said && eventOf(said.dataset.tktText), doc);
        }
        if (drawn) {
          var held = doc.createElement('div');
          held.className = 'tkt-turn-md tkt-turn-event';
          held.append(drawn);
          line.dataset.tktMd = 'rendered';
          line.append(held);
          if (foot) buf.scrollTop = buf.scrollHeight;
          return;
        }
        if (ev || !MARKDOWN.test(text)) return;
        var logged = LOG_TURN.exec(text);
        if (logged) {
          var box = doc.createElement('div'), pre = doc.createElement('pre'), code = doc.createElement('code');
          box.className = 'tkt-turn-md tkt-turn-log';
          code.textContent = logged[1];
          pre.append(code);
          box.append(pre);
          line.dataset.tktMd = 'rendered';
          line.append(box);
          if (window.tktUi && window.tktUi.highlightLog) window.tktUi.highlightLog(code);
          var bottom = function () { if (foot) buf.scrollTop = buf.scrollHeight; };
          [50, 400].forEach(function (ms) { doc.defaultView.setTimeout(widen, ms, doc, pre, bottom); });
          bottom();
          return;
        }
        // a grep's or a read's fence straight after another of its kind shows in that one's fence, and its own line is hidden
        var row = ROW_TURN.exec(text), head = row && lineBefore(line);
        if (head && head.dataset.tktFence === row[1]) {
          for (var skip = line; skip !== head; skip = skip.previousElementSibling) skip.dataset.tktEvent = 'joined';
          var first = head.querySelector('.tkt-turn-text[data-tkt-text]');
          return shown(head, rowFence(head, first.dataset.tktText), buf, foot);
        }
        if (row) line.dataset.tktFence = row[1];
        shown(line, row ? rowFence(line, text) : text, buf, foot);
      });
    }
    // a turn's markdown drawn beneath it, in place of what was drawn there before; the last asked for is the one that stays
    function shown(line, text, buf, foot) {
      line._tktShown = text;
      renderTurn(text).then(function (html) {
        if (!html || !line.isConnected || line._tktShown !== text) return;
        var box = doc.createElement('div');
        box.className = 'tkt-turn-md';
        box.innerHTML = html;
        line.dataset.tktMd = 'rendered';
        line.querySelectorAll(':scope > .tkt-turn-md').forEach(function (old) { old.remove(); });
        line.append(box);
        var bottom = function () { if (foot) buf.scrollTop = buf.scrollHeight; };
        diagrams(doc, box, bottom);
        var P = window.Prism, codes = box.querySelectorAll('code[class*="language-"]');
        if (P && codes.length) {
          // highlighting writes a fence's text over what is in it, so its refs are linked only once that is done
          box.classList.add('tkt-no-ref');
          var loader = P.plugins && P.plugins.autoloader, go = function () {
            if (window.tktUi && window.tktUi.prismJsonComments) window.tktUi.prismJsonComments();
            P.highlightAllUnder(box);
            box.classList.remove('tkt-no-ref');
            if (window.tkt && window.tkt.ref) window.tkt.ref.link(box);
            bottom();
          };
          var missing = [].map.call(codes, function (c) { return (/language-([\w-]+)/.exec(c.className) || [])[1]; }).filter(function (l) { return l && !P.languages[l]; });
          if (loader && missing.length) loader.loadLanguages(missing, go, go); else go();
        }
        bottom();
      });
    }
    // the skin's prism token colors from this page's sheets, as a constructed sheet since the frame's policy refuses inline styles
    var sheet = new doc.defaultView.CSSStyleSheet();
    sheet.replaceSync([].map.call(document.styleSheets, function (s) {
      try { return [].filter.call(s.cssRules, function (r) { return /\.token\b|\.tkt-mermaid/.test(r.selectorText || ''); }).map(function (r) { return r.cssText; }).join('\n'); } catch (e) { return ''; }
    }).join('\n'));
    doc.adoptedStyleSheets = doc.adoptedStyleSheets.concat(sheet);
    new doc.defaultView.MutationObserver(look).observe(doc.documentElement, { childList: true, subtree: true });
    look();
  }
  // a frame with data-init asks the irc plugin to set up its channels, once, after gamja shows it is in each of them
  function setup(frame, doc) {
    var init = !!frame.dataset.init, names = (frame.dataset.init || frame.dataset.join).split(','), want = names.map(function (c) { return c.toLowerCase(); }), base = href.replace(/\/gamja\.css(\?.*)?$/, '').replace(/\/ui$/, '/session');
    var say = frame.dataset.say, agents = (frame.dataset.agents || '').split(',').filter(Boolean);
    delete frame.dataset.init;
    delete frame.dataset.join;
    delete frame.dataset.say;
    delete frame.dataset.agents;
    // the message waits for the room's agents to be in it, so they hear it, or ten seconds
    function sayOnce(tries) {
      var here = [].map.call(doc.querySelectorAll('#member-list li'), function (li) { return li.textContent.trim().replace(/^[~&@%+]/, '').toLowerCase(); });
      if (tries < 40 && !agents.every(function (a) { return here.indexOf(a.toLowerCase()) >= 0; })) return doc.defaultView.setTimeout(sayOnce, 250, tries + 1);
      send(doc, say);
    }
    var watcher = new doc.defaultView.MutationObserver(check);
    function joined() {
      var title = doc.querySelector('#buffer-header .title'), members = doc.querySelectorAll('#member-list li');
      var rows = [].map.call(doc.querySelectorAll('#buffer-list li.type-channel'), function (li) { return li.textContent.trim().toLowerCase(); });
      return want.every(function (c) { return rows.indexOf(c) >= 0; }) && title && want.indexOf(title.textContent.trim().toLowerCase()) >= 0 && members.length > 0;
    }
    function check() {
      if (!joined()) return;
      watcher.disconnect();
      if (!init) return say && sayOnce(0);
      fetch(base + '/init?channels=' + encodeURIComponent(names.join(',')), { method: 'POST', credentials: 'same-origin' })
        .then(function (r) { if (!r.ok) throw new Error(r.statusText); if (say) sayOnce(0); })
        .catch(function (e) { if (window.tktUi) window.tktUi.toast('Could not set up ' + names.join(', ') + ': ' + e.message, 'danger'); });
    }
    watcher.observe(doc.documentElement, { childList: true, subtree: true, characterData: true });
    check();
  }
  // a message said as the user, through gamja's own composer, so it goes out as any typed line does
  function send(doc, text, tries) {
    var win = doc.defaultView, box = doc.querySelector('#composer input, #composer textarea'), form = box && box.form;
    tries = tries || 0;
    if (!form) { if (tries < 20) win.setTimeout(send, 250, doc, text, tries + 1); return; }
    var proto = box.tagName === 'TEXTAREA' ? win.HTMLTextAreaElement : win.HTMLInputElement;
    Object.getOwnPropertyDescriptor(proto.prototype, 'value').set.call(box, wrapped(text));
    box.dispatchEvent(new win.Event('input', { bubbles: true }));
    // gamja takes the text into its state a moment after the input event, and may clear it while settling into the channel
    var had = mine(doc);
    win.setTimeout(function () { form.requestSubmit(); }, 50);
    // it is said again only when no line of the user's own has come within five seconds, since a line said twice is run twice
    (function look(n) {
      win.setTimeout(function () {
        if (mine(doc) > had) return;
        if (n < 18) return look(n + 1);
        if (tries < 5) send(doc, text, tries + 1);
      }, 250);
    })(0);
  }
  // how many lines the buffer shows as said by the frame's own nick, which the page draws over and so cannot be matched by text
  function mine(doc) {
    var nick = new URL(doc.URL).searchParams.get('nick');
    return [].filter.call(doc.querySelectorAll('#buffer .logline.talk'), function (l) {
      var by = l.querySelector('.nick');
      return !nick || !by || by.textContent.trim() === nick;
    }).length;
  }
  // the longest line irc carries whole, in bytes, as the bots' own pieces are cut
  var CHUNK = 380;
  // the text with each line over that broken at its spaces, so gamja says it as one multiline turn and none of it is cut
  function wrapped(text) {
    var size = function (s) { return new TextEncoder().encode(s).length; };
    return String(text).split('\n').map(function (line) {
      if (size(line) <= CHUNK) return line;
      var out = [], at = '';
      line.split(' ').forEach(function (w) {
        if (at && size(at + ' ' + w) > CHUNK) { out.push(at); at = w; } else at = at ? at + ' ' + w : w;
      });
      return out.concat(at).join('\n');
    }).join('\n');
  }
  // a chip's leave icon: it opens the channel, then presses gamja's own leave or close button, which tkt's styles hide
  function leave(doc, a) {
    var x = doc.createElement('button'), name = a.textContent;
    x.type = 'button';
    x.className = 'tkt-irc-chan-leave';
    x.title = 'Leave ' + name;
    x.setAttribute('aria-label', x.title);
    x.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      a.click();
      var tries = 0;
      (function press() {
        var title = doc.querySelector('#buffer-header .title'), btn = doc.querySelector('#buffer-header button[title="Leave Channel"], #buffer-header button[title="Close Channel"]');
        if (btn && title && title.textContent.trim() === name) btn.click();
        else if (++tries < 40) doc.defaultView.setTimeout(press, 25);
      })();
    });
    return x;
  }
  // the arrows walk gamja's columns, channels, history, composer and members, the composer giving up a key only at its text's start or end; enter on a history line copies it
  function arrows(doc) {
    var keys = window.tktUi && window.tktUi.keys;
    if (!keys) return;
    if (!arrows.told) {
      arrows.told = true;
      keys.help('IRC', [
        [['↑', '↓', '←', '→'], 'walk channels, history, the message box and users'],
        [['↑', '↓'], 'in the message box, your earlier lines'],
        [['⇧', '↑'], 'from the message box, into the history'],
        [['^A', '^E'], 'in the message box, to the start or end'],
        [['^←', '^→'], 'in the message box, by word (also ⌥B, ⌥F)'],
        [['^U', '^K', '^W'], 'in the message box, cut to the start, to the end, or the word before'],
        [['↵'], 'on a history line, copy it']
      ]);
    }
    function list(sel) { return [].filter.call(doc.querySelectorAll(sel), keys.visible); }
    function chans() { return list('#buffer-list li > a'); }
    function members() { return list('#member-list li > a'); }
    function input() { return doc.querySelector('#composer input, #composer textarea'); }
    function toChans() { var s = doc.getElementById('tkt-side'); if (s) return s.focus(); var a = doc.querySelector('#buffer-list li.active > a') || chans()[0]; if (a) a.focus(); }
    var frame = doc.defaultView.frameElement;
    if (frame) frame._tktEnter = function () { frame.focus(); toChans(); };
    function toBar() { if (frame && keys.bar) keys.bar(frame); }
    function toMembers() { var a = members()[0]; if (a) a.focus(); }
    function toInput() { var i = input(); if (i) i.focus(); }
    // gamja puts the members under the channels in a narrow frame, else in a column of their own on the right
    function stacked() { var m = doc.getElementById('member-list'); return !!m && getComputedStyle(m).gridColumnStart === '1'; }
    // the history's lines, each made focusable so the arrows can walk them
    function lines() {
      return list('#buffer .logline').map(function (l) { if (!l.hasAttribute('tabindex')) l.tabIndex = -1; return l; });
    }
    // up from the composer lands on the history's last line in view
    function toHistory() {
      var box = doc.getElementById('buffer'), r = box && box.getBoundingClientRect();
      var seen = lines().filter(function (l) { var q = l.getBoundingClientRect(); return r && q.bottom > r.top && q.top < r.bottom; });
      var l = seen[seen.length - 1];
      if (l) l.focus();
    }
    // the clipboard api, else the older copy command through a hidden text box, which works where the document lacks focus
    function copy(l) {
      var text = lineText(l), words = text ? text.split(/\s+/).length : 0, ui = window.tktUi;
      function say(ok, why) { if (ui && ui.toast) ui.toast(ok ? 'Copied to clipboard: ' + words + ' words' : 'Copy failed: ' + why, ok ? 'success' : 'danger'); }
      function fallback(err) {
        var box = doc.createElement('textarea');
        box.value = text; box.style.position = 'fixed'; box.style.opacity = '0';
        doc.body.appendChild(box); box.select();
        var ok = false;
        try { ok = doc.execCommand('copy'); } catch (e) {}
        box.remove(); l.focus();
        say(ok, err && err.message);
      }
      var clip = doc.defaultView.navigator.clipboard;
      if (clip) clip.writeText(text).then(function () { say(true); }, fallback); else fallback();
    }
    // a click on a history line selects it for the arrows and enter; on its timestamp, the message's own link, it copies it too
    doc.addEventListener('click', function (e) {
      var l = e.target.closest && e.target.closest('#buffer .logline');
      if (!l) return;
      var stamp = e.target.closest('a.timestamp'), sel = doc.getSelection();
      if (stamp) {
        e.preventDefault(); e.stopPropagation();
      } else if (e.target.closest('a, button, input') || (sel && !sel.isCollapsed)) {
        return;
      }
      lines(); l.focus();
      if (stamp) copy(l);
    }, true);
    // the lines this user sent from the message box, newest last, kept on the frame so a reload of gamja keeps them
    var sent = frame ? (frame._tktSent = frame._tktSent || []) : [], back = -1, draft = '';
    doc.addEventListener('keydown', function (e) {
      var box = input();
      if (e.key !== 'Enter' || e.shiftKey || e.target !== box || !box.value.trim()) return;
      if (sent[sent.length - 1] !== box.value) sent.push(box.value);
      if (sent.length > 100) sent.shift();
      back = -1;
    }, true);
    // the message box's text replaced as gamja's own state sees it, the caret put at caret, else at the end
    function setText(box, text, caret) {
      var proto = box.tagName === 'TEXTAREA' ? doc.defaultView.HTMLTextAreaElement : doc.defaultView.HTMLInputElement;
      Object.getOwnPropertyDescriptor(proto.prototype, 'value').set.call(box, text);
      box.dispatchEvent(new doc.defaultView.Event('input', { bubbles: true }));
      caret = caret === undefined ? text.length : caret;
      box.setSelectionRange(caret, caret);
    }
    // up and down in the message box step through those lines, the unsent text coming back past the newest
    function recall(step) {
      var box = input();
      if (!box || !sent.length) return;
      if (back < 0) { if (step > 0) return; draft = box.value; back = sent.length; }
      back = Math.max(0, back + step);
      var text = back >= sent.length ? draft : sent[back];
      if (back >= sent.length) back = -1;
      setText(box, text);
    }
    // where a word starts before at, or ends after it
    function wordBack(s, at) { while (at > 0 && /\s/.test(s[at - 1])) at--; while (at > 0 && !/\s/.test(s[at - 1])) at--; return at; }
    function wordOn(s, at) { while (at < s.length && /\s/.test(s[at])) at++; while (at < s.length && !/\s/.test(s[at])) at++; return at; }
    // readline's keys in the message box: ctrl a and e to the ends, ctrl or alt arrows and alt b and f by word, ctrl u, k and w cut
    var READLINE = {
      'ctrl+a': function (s) { return { at: 0 }; },
      'ctrl+e': function (s) { return { at: s.length }; },
      'ctrl+ArrowLeft': function (s, at) { return { at: wordBack(s, at) }; },
      'ctrl+ArrowRight': function (s, at) { return { at: wordOn(s, at) }; },
      'alt+b': function (s, at) { return { at: wordBack(s, at) }; },
      'alt+f': function (s, at) { return { at: wordOn(s, at) }; },
      'ctrl+u': function (s, at) { return { text: s.slice(at), at: 0 }; },
      'ctrl+k': function (s, at) { return { text: s.slice(0, at), at: at }; },
      'ctrl+w': function (s, at) { var from = wordBack(s, at); return { text: s.slice(0, from) + s.slice(at), at: from }; }
    };
    doc.addEventListener('keydown', function (e) {
      var box = input();
      if (e.target !== box || e.shiftKey || e.metaKey || e.ctrlKey === e.altKey) return;
      var key = e.key.length === 1 ? e.key.toLowerCase() : e.key, fn = READLINE[(e.ctrlKey ? 'ctrl+' : 'alt+') + key];
      if (e.altKey && /^Key[BF]$/.test(e.code)) fn = READLINE['alt+' + e.code.slice(3).toLowerCase()];
      if (!fn) return;
      e.preventDefault(); e.stopPropagation();
      var s = box.value, r = fn(s, box.selectionStart);
      if (r.text !== undefined) setText(box, r.text, r.at); else box.setSelectionRange(r.at, r.at);
    }, true);
    // the page's shortcuts, which a key typed in the frame never reaches on its own
    doc.addEventListener('keydown', function (e) {
      if (keys.chord && keys.chord(e)) return;
      if (keys.plain) keys.plain(e);
    }, true);
    doc.addEventListener('keydown', function (e) {
      var shiftUp = e.shiftKey && e.key === 'ArrowUp' && doc.activeElement === input();
      if (!/^(Arrow|Enter$)/.test(e.key) || e.ctrlKey || e.metaKey || e.altKey || (e.shiftKey && !shiftUp) || e.defaultPrevented) return;
      if (e.target.closest && e.target.closest('#tkt-side')) return;
      var t = doc.activeElement, up = e.key === 'ArrowUp' || e.key === 'ArrowDown', step = e.key === 'ArrowDown' ? 1 : -1;
      var inChans = chans().indexOf(t) >= 0, inMembers = members().indexOf(t) >= 0, inLines = !!t && t.matches('#buffer .logline');
      if (e.key === 'Enter' && !inLines) return;
      if (inLines) {
        var h = lines();
        if (e.key === 'Enter') copy(t);
        else if (e.key === 'ArrowDown' && t === h[h.length - 1]) toInput();
        else if (up) keys.move(h, t, step);
        else if (e.key === 'ArrowLeft') toChans();
        else return;
      } else if (t === input()) {
        var end = t.value.length, at = t.selectionStart, flat = t.selectionStart === t.selectionEnd;
        if (shiftUp) toHistory();
        else if (up) recall(step);
        else if (e.key === 'ArrowLeft' && flat && at === 0) toChans();
        else if (e.key === 'ArrowRight' && flat && at === end && !stacked()) toMembers();
        else return;
      } else if (inChans) {
        var c = chans();
        if (e.key === 'ArrowDown' && t === c[c.length - 1] && stacked()) toMembers();
        else if (e.key === 'ArrowUp' && t === c[0]) toBar();
        else if (up) keys.move(c, t, step); else if (e.key === 'ArrowRight') toInput(); else return;
      } else if (inMembers) {
        var m = members();
        if (e.key === 'ArrowUp' && t === m[0] && stacked()) keys.move(chans(), null, -1);
        else if (up) keys.move(m, t, step);
        else if (e.key === (stacked() ? 'ArrowRight' : 'ArrowLeft')) toInput(); else return;
      } else if (keys.typing(t)) return;
      else if (doc.getElementById('tkt-side')) toChans();
      else toInput();
      e.preventDefault();
    }, true);
  }
  // whether the frame opens with its left column a thin edge: a small-type one, or one whose console asked for it
  function thin(root) { return root.hasAttribute('data-tkt-min') || root.getAttribute('data-tkt-side') === 'closed'; }
  // the left column's width and the split between channels and members, each dragged by a handle and remembered by every irc frame here
  function grip(doc) {
    var win = doc.defaultView;
    handle(doc, 'tkt-lhs-grip', '--tkt-lhs', 'tkt-irc-lhs', function (bar) {
      var list = doc.getElementById('tkt-side') || doc.getElementById('buffer-list');
      if (list && !list.tktSized) { list.tktSized = true; new win.ResizeObserver(function () { bar.style.left = list.getBoundingClientRect().right + 'px'; }).observe(list); }
      if (list) bar.style.left = list.getBoundingClientRect().right + 'px';
      return !!list;
    }, function (ev) {
      var least = thin(doc.documentElement) ? 4 : 80;
      return Math.max(least, Math.min(ev.clientX, win.innerWidth - 200)) + 'px';
    });
    handle(doc, 'tkt-split-grip', '--tkt-split', 'tkt-irc-split', function (bar) {
      var members = doc.getElementById('member-list'), r = members && members.getBoundingClientRect();
      if (r) { bar.style.top = r.top + 'px'; bar.style.left = r.left + 'px'; bar.style.width = r.width + 'px'; }
      return !!r && r.height > 0 && getComputedStyle(members).gridColumnStart === '1';
    }, function (ev) {
      var h = win.innerHeight;
      return Math.max(15, Math.min(85, (h - ev.clientY) / h * 100)).toFixed(1) + '%';
    });
  }
  // one drag handle: place puts it and says whether it shows, value turns a pointer into the css variable's value
  function handle(doc, id, name, key, place, value) {
    var win = doc.defaultView, root = doc.documentElement, bar = doc.createElement('div');
    bar.id = id;
    bar.className = 'tkt-irc-grip';
    root.appendChild(bar);
    function put() { bar.hidden = !place(bar); }
    bar.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      bar.setPointerCapture(e.pointerId);
      bar.classList.add('dragging');
      function move(ev) { root.style.setProperty(name, value(ev)); put(); }
      function up() {
        bar.classList.remove('dragging');
        bar.removeEventListener('pointermove', move);
        bar.removeEventListener('pointerup', up);
        // a frame that opens collapsed each time does not have its drag remembered for the other frames
        if (!thin(root)) try { localStorage.setItem(key, root.style.getPropertyValue(name)); } catch (e) {}
      }
      bar.addEventListener('pointermove', move);
      bar.addEventListener('pointerup', up);
    });
    new win.MutationObserver(put).observe(root, { childList: true, subtree: true });
    new win.MutationObserver(put).observe(root, { attributes: true, attributeFilter: ['class', 'style', 'data-tkt-min', 'data-tkt-composer'] });
    win.addEventListener('resize', put);
    put();
  }
  function watch(frame) {
    if (frame.dataset.tktSkinned) return;
    frame.dataset.tktSkinned = '1';
    frame.addEventListener('load', function () { skin(frame); });
    skin(frame);
  }
  // a tab carrying a gamja address swaps its card's frame to it, so the frame holds only that tab's channels
  function follow(tab) {
    var card = tab && tab.dataset.src && tab.closest('.tkt-card'), frame = card && card.querySelector('iframe.tkt-frame');
    if (frame && frame.getAttribute('src') !== tab.dataset.src) frame.setAttribute('src', tab.dataset.src);
  }
  document.addEventListener('tkt-tab', function (e) {
    follow(e.target.querySelector('.tkt-tab-active[data-src]'));
  });
  function start() {
    document.querySelectorAll('.tkt-tabs:has(> .tkt-tab[data-src])').forEach(function (row) {
      var want = decodeURIComponent(location.hash.slice(1)), ui = window.tktUi;
      if (!row.querySelector('.tkt-tab-active') && ui && ui.tab) ui.tab(row, row.querySelector('.tkt-tab[data-tab="' + CSS.escape(want) + '"]') ? want : undefined);
      follow(row.querySelector('.tkt-tab-active[data-src]'));
    });
    document.querySelectorAll('iframe.tkt-frame').forEach(watch);
    new MutationObserver(function () {
      document.querySelectorAll('iframe.tkt-frame:not([data-tkt-skinned])').forEach(watch);
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
