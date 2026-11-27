// the embedded gamja is same-origin, so each load of it gets tkt's override stylesheet, also in frames added later, as a Chat action's card
(function () {
  var me = document.currentScript, href = me && me.dataset.css;
  if (!href || window.tktIrcFrame) return;
  var uiJs = document.querySelector('script[src*="/ui.js"]'), UI_CSS = uiJs ? uiJs.src.replace(/\/ui\.js(\?.*)?$/, '/ui.css') : '';
  window.tktIrcFrame = true;
  // the framed page follows the site's light or dark theme, also when it is switched
  function theme(doc) {
    var mine = document.documentElement.getAttribute('data-theme');
    doc.documentElement.setAttribute('data-theme', mine || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  }
  var themed = [];
  new MutationObserver(function () { themed.forEach(theme); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  function skin(frame) {
    var doc;
    try { doc = frame.contentDocument; } catch (e) { return; }
    // a frame still being parsed has no body yet; its load skins it
    if (!doc || !doc.head || !doc.body || doc.documentElement.hasAttribute('data-tkt-skinned')) return;
    doc.documentElement.setAttribute('data-tkt-skinned', '');
    theme(doc);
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
      var all = [].map.call(line.classList, function (c) { var m = /^tkt-irc-tag-(.+?)--(.+)$/.exec(c); return m && m[1] + '=' + m[2]; }).filter(Boolean);
      var box = doc.createElement('span');
      box.className = 'tkt-irc-tags';
      box.textContent = all.join(' ');
      if (all.length && nick) nick.after(box);
    });
  }

  // the header's switches: each a class on the frame's body, kept per viewer
  var SWITCHES = [{ name: 'markdown', cls: 'tkt-md-off', on: false, title: 'Render markdown' },
                  { name: 'tags', cls: 'tkt-tags-all', on: true, title: 'Display all tags' }];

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
    head.append(box);
  }

  // a multiline turn that looks like markdown is drawn rendered beneath its emptied text, with prism for fences and mermaid for diagrams
  function turns(doc) {
    function look() {
      meta(doc);
      switches(doc);
      doc.querySelectorAll('#buffer .logline.tkt-turn:not([data-tkt-md])').forEach(function (line) {
        var span = line.querySelector('.tkt-turn-text[data-tkt-text]'), text = span && span.dataset.tktText;
        line.dataset.tktMd = '';
        if (!text || !MARKDOWN.test(text)) return;
        var buf = doc.getElementById('buffer'), foot = buf && buf.scrollHeight - buf.clientHeight - buf.scrollTop < 40;
        renderTurn(text).then(function (html) {
          if (!html || !line.isConnected) return;
          var box = doc.createElement('div');
          box.className = 'tkt-turn-md';
          box.innerHTML = html;
          line.dataset.tktMd = 'rendered';
          line.append(box);
          var bottom = function () { if (foot) buf.scrollTop = buf.scrollHeight; };
          diagrams(doc, box, bottom);
          if (window.Prism && box.querySelector('code[class*="language-"]')) window.Prism.highlightAllUnder(box);
          bottom();
        });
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
    Object.getOwnPropertyDescriptor(proto.prototype, 'value').set.call(box, text);
    box.dispatchEvent(new win.Event('input', { bubbles: true }));
    // gamja takes the text into its state a moment after the input event, and may clear it while settling into the channel
    win.setTimeout(function () { form.requestSubmit(); }, 50);
    win.setTimeout(function () {
      var said = [].some.call(doc.querySelectorAll('#buffer .logline'), function (l) { return l.textContent.indexOf(text) >= 0; });
      if (!said && tries < 5) send(doc, text, tries + 1);
    }, 1000);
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
    // a line's words without its time, and for a message without its sender too; a turn's is its markdown source
    function lineText(l) {
      var turn = l.querySelector('.tkt-turn-text[data-tkt-text]');
      if (turn) return turn.dataset.tktText.trim();
      var c = l.cloneNode(true);
      c.querySelectorAll('.timestamp').forEach(function (n) { n.remove(); });
      if (c.querySelector(':scope > .nick-caret')) c.querySelectorAll(':scope > .nick, :scope > .nick-caret').forEach(function (n) { n.remove(); });
      return c.textContent.trim();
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
    doc.addEventListener('keydown', function (e) { if (keys && keys.chord) keys.chord(e); }, true);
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
  // the left column's width and the split between channels and members, each dragged by a handle and remembered by every irc frame here
  function grip(doc) {
    var win = doc.defaultView;
    handle(doc, 'tkt-lhs-grip', '--tkt-lhs', 'tkt-irc-lhs', function (bar) {
      var list = doc.getElementById('tkt-side') || doc.getElementById('buffer-list');
      if (list && !list.tktSized) { list.tktSized = true; new win.ResizeObserver(function () { bar.style.left = list.getBoundingClientRect().right + 'px'; }).observe(list); }
      if (list) bar.style.left = list.getBoundingClientRect().right + 'px';
      return !!list;
    }, function (ev) {
      var least = doc.documentElement.hasAttribute('data-tkt-min') ? 4 : 80;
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
        // a small-type frame opens collapsed each time, so its drag is not remembered for the other frames
        if (!root.hasAttribute('data-tkt-min')) try { localStorage.setItem(key, root.style.getPropertyValue(name)); } catch (e) {}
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
