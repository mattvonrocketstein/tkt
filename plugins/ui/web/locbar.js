// tkt.ui.locbar, the page subtitle's urn as a composer: backspace drops a whole segment, typing completes over ui.complete, enter goes there
(function () {
  'use strict';

  var HEAD = 'urn:tkt:', BROWSER = '/ext/tkt/plugin/ui/console/urn';
  var box = null;

  function slot() { return document.querySelector('#page-title .page-subtitle small') || document.querySelector('#page-title .page-subtitle'); }
  // the subtitle's own nodes while the composer or a toast stands in their place
  var under = [];
  function shown() {
    var chip = document.querySelector('#page-title .page-subtitle .tkt-ref-chip[data-urn]');
    under.forEach(function (n) {
      if (!chip && n.nodeType === 1) chip = n.matches('.tkt-ref-chip[data-urn]') ? n : n.querySelector('.tkt-ref-chip[data-urn]');
    });
    var u = chip && window.tkt.urn.parse(chip.getAttribute('data-urn'), ['plugin']);
    return u ? String(u) : '';
  }

  // the urn's segments after its head, each ending at its colon; the last one may be open
  function segments(text) {
    var rest = text.indexOf(HEAD) === 0 ? text.slice(HEAD.length) : text, out = [], m, re = /[^:]*:|[^:]+$/g;
    while ((m = re.exec(rest)) && m[0]) out.push(m[0]);
    return out;
  }

  // why completion came back empty or failed, in one console toast, minimized and timed out, said again only when it changes
  var said = '', note = null;
  function report(level, text, data) {
    var ui = window.tkt.ui, line = level + ' ' + text;
    if (line === said || !ui.console || !ui.console.toast) return;
    said = line;
    if (note) note.dismiss();
    note = ui.console.toast(null, { label: 'locbar completion', key: 'tkt-locbar' }, 8000);
    note.minimize(true);
    note.say(ui.log('ui.locbar')[level](text, data));
    note.end(level === 'error' ? false : 'warning');
  }

  function complete(text) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) {
      report('error', 'no jsonrpc client on this page; is the jsonrpc plugin on?');
      return Promise.resolve([]);
    }
    return rpc.call('ui.complete', { urn: text }, { error: false }).then(function (r) {
      if (r.note) report('warn', r.note, { urn: text });
      else said = '';
      return r.items || [];
    }, function (e) {
      report('error', 'ui.complete failed: ' + (e.data || e.message), { urn: text });
      return [];
    });
  }

  // the site's own address for any text, which the hub resolves: a urn as written, since it is already percent-encoded, a bare kind, a ticket id, a page's name
  function address(text) {
    return '/' + text.replace(/[\s#?]/g, function (c) { return encodeURIComponent(c); });
  }

  // a proto's own text and where enter goes, or what it runs; the urn's is the default, with no proto shown
  var PROTOS = {
    search: { text: true, go: function (text) { return '/search?s=' + encodeURIComponent(text); } }
  };

  // the composer in place of what at holds, which comes back when it closes; done, given, is called then
  function build(at, start, proto, done) {
    var el = document.createElement('span'), typed = document.createElement('span'), ghost = document.createElement('span');
    var caret = document.createElement('span'), list = document.createElement('ul'), pro = document.createElement('span');
    var was = [].slice.call(at.childNodes), state = { text: start, hits: [], pick: 0, asked: 0, proto: PROTOS[proto] ? proto : '' };
    el.className = 'tkt-locbar-composer';
    pro.className = 'tkt-locbar-proto';
    el.contentEditable = 'true';
    el.spellcheck = false;
    el.setAttribute('role', 'combobox');
    el.setAttribute('aria-expanded', 'false');
    typed.className = 'tkt-locbar-typed';
    ghost.className = 'tkt-locbar-ghost';
    caret.className = 'tkt-locbar-caret';
    list.className = 'tkt-locbar-hits';
    list.setAttribute('role', 'listbox');
    list.contentEditable = 'false';
    var about = document.createElement('span');
    about.className = 'tkt-locbar-about';
    about.contentEditable = 'false';
    el.append(pro, typed, caret, ghost, about, list);

    function plain() { return state.proto && PROTOS[state.proto].text; }
    function hit() { return state.hits[state.pick]; }
    // the hits are fixed under the composer, since the subtitle clips what overflows it
    function place() {
      var r = el.getBoundingClientRect();
      list.style.left = r.left + 'px';
      list.style.top = r.bottom + 'px';
      list.style.minWidth = r.width + 'px';
    }
    function draw() {
      var h = hit();
      pro.textContent = state.proto ? state.proto + '://' : '';
      pro.hidden = !state.proto;
      about.textContent = state.proto && PROTOS[state.proto].about ? PROTOS[state.proto].about() || '' : '';
      about.hidden = !about.textContent;
      el.setAttribute('data-proto', state.proto || 'urn');
      typed.textContent = (state.bang ? '!' : '') + state.text;
      ghost.textContent = h && h.urn.indexOf(state.text) === 0 ? h.urn.slice(state.text.length) : '';
      list.replaceChildren.apply(list, state.hits.map(function (it, i) {
        var li = document.createElement('li'), t = document.createElement('span');
        li.setAttribute('role', 'option');
        li.setAttribute('aria-selected', String(i === state.pick));
        li.textContent = it.segment;
        t.className = 'tkt-locbar-hit-title';
        t.textContent = it.title || '';
        li.append(t);
        li.addEventListener('mousedown', function (e) { e.preventDefault(); state.pick = i; accept(); });
        li.addEventListener('mousemove', function () { if (state.pick !== i) { state.pick = i; mark(); } });
        return li;
      }));
      el.setAttribute('aria-expanded', String(state.hits.length > 0));
      place();
      mark();
    }
    function mark() {
      [].forEach.call(list.children, function (li, i) { li.setAttribute('aria-selected', String(i === state.pick)); });
      var h = hit(), li = list.children[state.pick];
      ghost.textContent = h && h.urn.indexOf(state.text) === 0 ? h.urn.slice(state.text.length) : '';
      if (li) li.scrollIntoView({ block: 'nearest' });
    }
    function move(by) {
      if (!state.hits.length) return;
      state.pick = (state.pick + by + state.hits.length) % state.hits.length;
      mark();
    }
    function ask() {
      var n = ++state.asked;
      if (plain()) return;
      complete(state.text).then(function (hits) {
        if (n !== state.asked) return;
        state.hits = hits || [];
        state.pick = 0;
        draw();
      });
    }
    function set(text) { state.text = text; state.hits = []; draw(); ask(); }
    function accept() {
      var h = hit();
      if (h) set(h.urn);
    }
    var closed = false;
    function close() {
      if (closed) return;
      closed = true;
      if (box && box.el === el) box = null;
      if (under === was) under = [];
      if (el.isConnected) at.replaceChildren.apply(at, was);
      if (done) done();
    }
    function go() {
      if (!state.text && !(state.proto && PROTOS[state.proto].empty)) return;
      close();
      if (state.proto && PROTOS[state.proto].run) return PROTOS[state.proto].run(state.text);
      if (state.proto) return location.assign(PROTOS[state.proto].go(state.text));
      location.assign(segments(state.text).length ? address((state.bang ? '!' : '') + state.text) : BROWSER);
    }

    el.addEventListener('keydown', function (e) {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      var segs;
      if (e.key === 'Escape') close();
      else if (e.key === 'Enter') { if (hit() && hit().urn !== state.text) accept(); else go(); }
      else if (e.key === 'Tab' && e.shiftKey) move(-1);
      else if (e.key === 'Tab' || e.key === 'ArrowRight') { if (!hit()) return; accept(); }
      else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') move(e.key === 'ArrowDown' ? 1 : -1);
      // in a plain proto backspace takes a character, and on empty text drops the proto back to the page's urn
      else if (e.key === 'Backspace' && plain()) {
        if (state.text) set(state.text.slice(0, -1));
        else { state.proto = ''; set(shown() || HEAD); }
      }
      else if (e.key === 'Backspace' && state.bang && !segments(state.text).length) { state.bang = false; draw(); }
      else if (e.key === 'Backspace') {
        segs = segments(state.text);
        segs.pop();
        set(HEAD + segs.join(''));
      } else if (e.key.length !== 1) return;
      else { e.stopPropagation(); return; }
      e.preventDefault();
      e.stopPropagation();
    });
    // text arrives as input, so keys, a paste and an input method all add to the urn, and the browser edits nothing itself
    el.addEventListener('beforeinput', function (e) {
      e.preventDefault();
      if (!e.data || !/^insert/.test(e.inputType)) return;
      if (plain()) return set(state.text + e.data);
      // a bang typed on the bare head marks the urn to be dereferenced, as a chip's copy marks it
      if (e.data === '!' && !segments(state.text).length) { state.bang = true; draw(); }
      else set(state.text + e.data.replace(/\s+/g, ''));
    });
    el.addEventListener('paste', function (e) {
      e.preventDefault();
      if (plain()) return set(state.text + (e.clipboardData.getData('text') || '').replace(/\s+/g, ' '));
      var text = (e.clipboardData.getData('text') || '').replace(/\s+/g, '');
      // a whole urn, or a dereferenced chip's bang-led copy of one, replaces the composer's rather than nesting a second head
      var bang = /^!urn:tkt:/i.test(text);
      if (bang) text = text.slice(1);
      if (text.toLowerCase().indexOf(HEAD) === 0) { state.bang = bang; set(HEAD + text.slice(HEAD.length)); }
      else set(state.text + text);
    });
    el.addEventListener('blur', function () { setTimeout(function () { if (document.activeElement !== el) close(); }); });

    if (was.length) under = was;
    at.replaceChildren(el);
    draw();
    ask();
    el.focus();
    return { el: el, close: close };
  }

  // a message over the subtitle for a moment, under a proto as the composer draws one; it waits while the composer is up, and jump scrolls the bar into view
  var TOAST_MS = 1500, up = null;
  function toast(msg, jump, proto) {
    var at = slot();
    if (!at || box && box.el.isConnected) return null;
    hush();
    var el = document.createElement('span'), pro = document.createElement('span'), text = document.createElement('span');
    var was = [].slice.call(at.childNodes);
    el.className = 'tkt-locbar-composer tkt-locbar-toast';
    el.setAttribute('role', 'status');
    el.setAttribute('data-proto', proto || 'urn');
    pro.className = 'tkt-locbar-proto';
    pro.textContent = proto ? proto + '://' : '';
    pro.hidden = !proto;
    text.className = 'tkt-locbar-typed';
    text.textContent = msg;
    el.append(pro, text);
    under = was;
    at.replaceChildren(el);
    if (jump !== false && at.getBoundingClientRect().top < 0) window.scrollTo({ top: 0, behavior: 'smooth' });
    var t = up = { dismiss: function () {
      clearTimeout(t.timer);
      if (up === t) up = null;
      if (under === was) under = [];
      if (el.isConnected) at.replaceChildren.apply(at, was);
    } };
    t.timer = setTimeout(t.dismiss, TOAST_MS);
    return t;
  }
  function hush() { if (up) up.dismiss(); }

  // the composer over the subtitle, made from its urn or, under a proto, empty; focused when it is already up in that proto
  function activate(proto) {
    var at = slot();
    if (!at) return;
    hush();
    proto = PROTOS[proto] ? proto : '';
    if (box && box.el.isConnected) {
      if (box.proto === proto) return box.el.focus();
      box.close();
    }
    box = build(at, proto ? '' : shown() || HEAD, proto);
    box.proto = proto;
  }

  // the composer under a proto in a dialog of its own, over the page where it is; null for no such proto
  function modal(proto) {
    if (!PROTOS[proto]) return null;
    var d = document.createElement('dialog');
    d.className = 'tkt-locbar-modal';
    document.body.append(d);
    d.showModal();
    var made = build(d, '', proto, function () { d.remove(); });
    d.addEventListener('close', made.close);
    d.addEventListener('mousedown', function (e) { if (e.target === d) made.close(); });
    return made;
  }

  var ui = (window.tkt = window.tkt || {}).ui = window.tkt.ui || {};
  // a plugin's own proto: text, go for an address or run to take the text itself, about for a urn to show, empty to take enter on no text
  function proto(name, spec) { PROTOS[name] = Object.assign({ text: true }, spec); }
  // urn is the page's own, as its subtitle shows it; empty on a page that shows none
  ui.locbar = { activate: activate, modal: modal, proto: proto, toast: toast, urn: shown };
  // the edit zone: within 2em of the subtitle's start or end, on its row, off any link or control of its own
  function editZone(e) {
    var logo = e.target.closest && e.target.closest('header .logo'), at = logo && slot();
    if (!at || e.target.closest('a, button, input, [contenteditable], .tkt-locbar-composer')) return false;
    var r = at.getBoundingClientRect(), em = 2 * parseFloat(getComputedStyle(at).fontSize);
    if (e.clientY < r.top - 4 || e.clientY > r.bottom + 4) return false;
    return (e.clientX >= r.left - em && e.clientX <= r.left) || (e.clientX >= r.right && e.clientX <= r.right + em);
  }
  document.addEventListener('mousemove', function (e) {
    var logo = document.querySelector('header .logo');
    if (logo) logo.classList.toggle('tkt-locbar-edit-zone', editZone(e));
  });
  document.addEventListener('click', function (e) { if (editZone(e)) activate(); });
})();
