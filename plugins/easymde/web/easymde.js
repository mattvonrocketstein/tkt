// a src file or a resource's body in easymde's editor, in a modal or in place of a node, written back by its Save button
(function () {
  'use strict';
  var me = document.currentScript, BASE = (me && me.src || '/ext/tkt/plugin/easymde/easymde.js').replace(/\/[^/?]*(\?.*)?$/, '');
  // the vendored editor, a script and a stylesheet of the page itself
  var LIB = BASE + '/vendor/easymde', loading = null;

  // a src:git file of the working tree is the fs file under it, read and written as that
  function viaFs(urn) { return urn.replace(/^urn:tkt:src:git::/, 'urn:tkt:src:fs::'); }

  // easymde's stylesheet first, so the plugin's own rules and its nord theme come after it
  function css() {
    if (document.querySelector('link[data-tkt-easymde]')) return;
    [LIB + '/easymde.min.css', BASE + '/easymde.css', BASE + '/easymde-nord.css'].forEach(function (href) {
      var l = document.createElement('link');
      l.rel = 'stylesheet';
      l.href = href;
      l.setAttribute('data-tkt-easymde', '');
      document.head.append(l);
    });
  }

  // easymde's script, loaded once, on the first editor
  function lib() {
    if (window.EasyMDE) return Promise.resolve();
    if (!loading) loading = new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = LIB + '/easymde.min.js';
      s.onload = function () { ok(); };
      s.onerror = function () { loading = null; fail(new Error('could not load easymde; run make deps.easymde')); };
      document.head.append(s);
    });
    return loading;
  }

  // easymde's toolbar cut down to the basics, drawn without its icon font
  function tools() {
    var E = window.EasyMDE, ui = window.tkt.ui;
    function t(name, action, icon, title, stay) { return { name: name, action: action, icon: icon, title: title, className: 'tkt-mde-' + name, noDisable: !!stay }; }
    return [
      t('bold', E.toggleBold, '<b>B</b>', 'Bold'), t('italic', E.toggleItalic, '<i>I</i>', 'Italic'), t('heading', E.toggleHeadingSmaller, 'H', 'Heading'), '|',
      t('code', E.toggleCodeBlock, '&lt;/&gt;', 'Code'), t('quote', E.toggleBlockquote, '&ldquo;', 'Quote'),
      t('unordered-list', E.toggleUnorderedList, '&bull;', 'List'), t('ordered-list', E.toggleOrderedList, '1.', 'Numbered list'),
      t('link', E.drawLink, ui.icon('external-link').outerHTML, 'Link'), t('table', E.drawTable, '&#9638;', 'Table'), '|',
      t('preview', E.togglePreview, ui.icon('eye').outerHTML, 'Preview', true), t('side-by-side', E.toggleSideBySide, ui.icon('layout-2').outerHTML, 'Side by side', true)
    ];
  }

  // the text written to a src, only its lines when its urn names lines; given was, refused when the file holds something else there now
  function write(urn, text, was) {
    return fetch(BASE + '/save', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ urn: urn, text: text, was: was }) })
      .then(function (r) { return r.ok ? r : failed(r); });
  }

  function post(path, data) {
    return fetch(BASE + path, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
      .then(function (r) { return r.ok ? r.json() : failed(r); });
  }
  // an error answer's message, as the routes give it in json, else its status
  function failed(r) {
    return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.error || r.status + ' ' + r.statusText); });
  }

  // where the urn's markdown comes from and goes back to: a src file as itself, a resource as its body
  function source(urn) {
    if (/^urn:tkt:src:/.test(urn)) {
      // its urn may be moved on, as a range of lines grows or shrinks with a save
      var it = { urn: viaFs(urn), src: true, read: function () { return read(it.urn); }, save: function (t, was) { return write(it.urn, t, was); } };
      return it;
    }
    return {
      urn: urn,
      src: false,
      read: function () { return post('/body', { urn: urn }).then(function (r) { return r.text; }); },
      save: function (t) { return post('/body', { urn: urn, text: t }); }
    };
  }

  // the preview stands in for the view it replaces, so the page's modes reach it and it starts in tufte when the view was; its sections fold under the standard rails, again each time easymde draws it afresh
  function railed(preview, like) {
    var ui = window.tkt.ui;
    if (!preview) return;
    preview.setAttribute('data-tkt-text', '');
    if (like && ui.tufte && (like._tktTufte || like.classList.contains('tkt-tufte-two') || [].some.call(like.children, function (n) { return n._tktTufte; }))) ui.tufte.two(preview, true);
    if (!ui.plainSections) return;
    new MutationObserver(function () { ui.plainSections(preview); }).observe(preview, { childList: true });
    ui.plainSections(preview);
  }
  // the preview's sections edited in place while its wysiwyg lamp is lit, each section's own text read from and written to the editor, so a change waits on Save as typing does
  function wysiwyg(preview, cm) {
    var ui = window.tkt.ui, HEADS = ':scope > :is(h1, h2, h3, h4, h5, h6)';
    // the lines of the chip's own text: after its heading, up to the next heading outside fenced code
    function span(chip) {
      var i = [].indexOf.call(preview.querySelectorAll(HEADS), chip), n = -1, from = -1, to = cm.lineCount(), fenced = false;
      cm.eachLine(function (l) {
        if (/^\s*(```|~~~)/.test(l.text)) { fenced = !fenced; return; }
        if (fenced || !/^#{1,6}\s/.test(l.text)) return;
        if (++n === i) from = cm.getLineNumber(l) + 1;
        else if (n === i + 1) to = cm.getLineNumber(l);
      });
      return from < 0 ? null : { from: { line: from, ch: 0 }, to: { line: to, ch: 0 }, last: to === cm.lineCount() };
    }
    var host = {
      read: function (chip) {
        var s = span(chip);
        return s ? Promise.resolve(cm.getRange(s.from, s.to)) : Promise.reject(new Error('this section is not in the text'));
      },
      write: function (chip, text) {
        var s = span(chip);
        if (!s) return Promise.reject(new Error('this section is not in the text'));
        cm.replaceRange(String(text).replace(/\s*$/, '') + (s.last ? '\n' : '\n\n'), s.from, s.to);
        return Promise.resolve();
      }
    };
    ui.md.edits(preview, host, {
      active: function () { return preview.classList.contains('tkt-easymde-wysiwyg'); },
      skip: '.tkt-section-chip, .tkt-rail-ends, nav, .tkt-section-own',
      cells: 'table:not(.tkt-md-table-shut) :is(td, th)',
      items: 'li:not(.tkt-md-list-shut *)',
      wraps: '.tkt-md-cell, .tkt-fold-line',
      chrome: '.tkt-md-table-acts, .tkt-fold-more'
    });
    return ui.modeLamp('wysiwyg', function () { return [preview]; }, {
      icon: 'swipe', label: 'View Mode: WYSIWYG',
      title: function (on) { return on ? 'WYSIWYG: on, a click in the preview edits it in place' : 'WYSIWYG: off'; },
      apply: function (on) { preview.classList.toggle('tkt-easymde-wysiwyg', on); }
    });
  }
  // readline's keys over easymde's own, on every platform; with shift, a move extends the selection
  var READLINE = {
    'Ctrl-Left': 'goGroupLeft', 'Ctrl-Right': 'goGroupRight', 'Alt-Left': 'goGroupLeft', 'Alt-Right': 'goGroupRight',
    'Ctrl-A': 'goLineStart', 'Ctrl-E': 'goLineEnd', 'Ctrl-B': 'goCharLeft', 'Ctrl-F': 'goCharRight', 'Alt-B': 'goGroupLeft', 'Alt-F': 'goGroupRight',
    'Ctrl-P': 'goLineUp', 'Ctrl-N': 'goLineDown',
    'Ctrl-D': 'delCharAfter', 'Ctrl-H': 'delCharBefore', 'Ctrl-W': 'delGroupBefore', 'Alt-Backspace': 'delGroupBefore', 'Ctrl-Backspace': 'delGroupBefore',
    'Alt-D': 'delGroupAfter', 'Ctrl-Delete': 'delGroupAfter', 'Ctrl-K': 'killLine', 'Ctrl-U': 'delWrappedLineLeft', 'Ctrl-T': 'transposeChars'
  };
  // the urn's text in easymde, side by side with its preview, with its save button and its state; shell is the node marked dirty, save writes the text back
  function session(urn, text, shell, save, like, more) {
    var ui = window.tkt.ui, was = String(text), now = was, saved = was, area = document.createElement('textarea');
    var well = document.createElement('div');
    well.className = 'tkt-easymde-well';
    well.append(area);
    // no icon font and no spelling dictionary, both of which it would fetch from other sites
    var mde = new window.EasyMDE({
      element: area, initialValue: was, toolbar: tools(), status: false, spellChecker: false, autoDownloadFontAwesome: false,
      sideBySideFullscreen: false, minHeight: '0px', previewClass: ['editor-preview', 'markdown'], shortcuts: { toggleFullScreen: null }
    });
    var cm = mde.codemirror, keep = ui.iconButton('circle-check', 'Save');
    cm.addKeyMap(READLINE);
    function dirty() { return now !== saved; }
    function mark() { shell().classList.toggle('tkt-easymde-dirty', dirty()); }
    cm.on('change', function () { now = mde.value(); mark(); });
    window.EasyMDE.toggleSideBySide(mde);
    var panes = well.querySelector('.EasyMDEContainer');
    split(panes, cm);
    railed(panes.querySelector('.editor-preview-side'), like);
    var wysi = ui.md && ui.modeLamp ? wysiwyg(panes.querySelector('.editor-preview-side'), cm) : document.createElement('span');
    // the panes side by side or stacked, chosen from an icon menu, with the caller's actions after them
    var acts = more || [], at = 'beside';
    var layout = ui.iconmenu([['beside', 'layout-columns', 'Panes: Side by side'], ['stacked', 'layout-rows', 'Panes: Stacked']].concat(acts), 'beside', function (k) {
      var act = acts.filter(function (a) { return a[0] === k; })[0];
      if (act) { act[3](); layout.set(at); return; }
      at = k;
      panes.classList.toggle('tkt-mde-stacked', k === 'stacked');
      layout.set(k);
      cm.refresh();
    }, 'Panes');
    var setLayout = layout.set;
    layout.set = function (k) {
      layout.at = k;
      setLayout(k);
      acts.forEach(function (a) { if (a[4]) layout.querySelector('[data-tkt-menu-name="' + a[2] + '"]').setAttribute('aria-pressed', String(a[4]())); });
    };
    // drawn afresh whenever its well is shown or sized, since it measures itself
    var sized = new ResizeObserver(function () { cm.refresh(); });
    sized.observe(well);
    keep.addEventListener('click', function () {
      var t = now;
      save(t).then(function () { saved = t; mark(); ui.toast('Saved ' + urn, 'success', 2000); }, function (e) { ui.toast('Could not save: ' + e.message, 'danger', 0); });
    });
    return {
      well: well,
      keep: keep,
      layout: layout,
      wysi: wysi,
      panes: panes,
      cm: cm,
      dirty: dirty,
      text: function () { return now; },
      stay: function () { return dirty() && !confirm('Discard unsaved changes to ' + urn + '?'); },
      changed: function () { return saved !== was; },
      end: function () { sized.disconnect(); }
    };
  }

  // a bar between the editor and its preview, dragged to share the room between them, from a fifth to four fifths, across or down as they are laid out
  function split(box, cm) {
    var preview = box && box.querySelector(':scope > .editor-preview-side');
    if (!preview) return;
    var bar = document.createElement('div');
    bar.className = 'tkt-easymde-split';
    bar.setAttribute('role', 'separator');
    bar.title = 'Drag to resize the panes';
    preview.before(bar);
    bar.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      bar.setPointerCapture(e.pointerId);
      bar.classList.add('tkt-dragging');
      var stacked = box.classList.contains('tkt-mde-stacked'), r = (stacked ? cm.getWrapperElement() : box).getBoundingClientRect(), room = stacked ? r.height + preview.offsetHeight : r.width;
      function move(ev) {
        var at = stacked ? ev.clientY - r.top : ev.clientX - r.left, pct = Math.min(80, Math.max(20, at / room * 100));
        box.style.setProperty(stacked ? '--tkt-mde-top' : '--tkt-mde-left', pct + '%');
        cm.refresh();
      }
      function up() {
        bar.classList.remove('tkt-dragging');
        bar.removeEventListener('pointermove', move);
        bar.removeEventListener('pointerup', up);
      }
      bar.addEventListener('pointermove', move);
      bar.addEventListener('pointerup', up);
    });
  }
  // the editor scrolled to a heading of the copy, found as the text's heading at the same place in order, fenced code passed over
  function reach(cm, md, h) {
    var hs = [].filter.call(md.querySelectorAll('h1, h2, h3, h4, h5, h6'), function (x) { return !x.closest('nav.tkt-crumbs'); });
    var i = hs.indexOf(h), n = -1, at = -1, fenced = false;
    cm.eachLine(function (l) {
      if (/^\s*(```|~~~)/.test(l.text)) fenced = !fenced;
      else if (!fenced && at < 0 && /^#{1,6}\s/.test(l.text) && ++n === i) at = cm.getLineNumber(l);
    });
    if (at < 0) return;
    cm.scrollTo(null, cm.heightAtLine(at, 'local'));
    cm.setCursor(at, 0);
  }
  // each heading of the copy named as its section of the urn, as a page names its own, so its chips and moves go to the file
  function sectioned(md, urn) {
    var U = window.tkt.urn.Urn, u = window.tkt.urn.parse(urn);
    md.querySelectorAll(':scope > :is(h1, h2, h3, h4, h5, h6)[id]:not([data-urn])').forEach(function (h) { h.setAttribute('data-urn', String(new U(u.kind, u.id, null, { at: h.id }))); });
  }
  // the file's markdown as its src page renders it for md_edit, its sections bound to the urn, kept hidden as the contents' body
  function rendered(urn) {
    var at = new URL(window.tkt.ref.href(urn), location.href), page;
    at.searchParams.set('md_edit', '1');
    page = at.pathname + at.search;
    return fetch(page, { cache: 'no-store', credentials: 'same-origin' }).then(function (r) { return r.text(); }).then(function (t) {
      var src = new DOMParser().parseFromString(t, 'text/html').querySelector('.tkt-src-md .markdown, .markdown');
      if (!src) return null;
      var md = document.importNode(src, true);
      md.setAttribute('data-tkt-src-urn', urn);
      md.setAttribute('data-tkt-page', page);
      sectioned(md, urn);
      return md;
    }, function () { return null; });
  }

  function title(urn) { return 'EasyMDE: ' + urn.replace(/^urn:tkt:/, ''); }
  // the urn's text, given up after 20s so a server that never answers leaves the editor free to try again
  function read(urn) {
    var late = new Promise(function (ok, fail) { setTimeout(function () { fail(new Error('no answer reading ' + urn + ', try again')); }, 20000); });
    return Promise.race([window.tkt.rpc.call('ui.resolve', { urn: urn }), late]).then(function (r) { return String(r.text); });
  }

  // the urn in a modal; params.closed hears whether it was saved, else a save reloads the page
  function modal(urn, params) {
    var ui = window.tkt.ui, p = params || {};
    var from = source(urn);
    urn = from.urn;
    css();
    return Promise.all([from.read(), lib()]).then(function (got) {
      var dialog, s = session(urn, got[0], function () { return dialog; }, from.save);
      dialog = ui.modal({ className: 'tkt-easymde', label: p.label || title(urn), tools: [s.layout, s.wysi, s.keep], body: s.well });
      dialog.addEventListener('cancel', function (e) { if (s.stay()) e.preventDefault(); });
      dialog.addEventListener('click', function (e) {
        var shut = e.target.closest && e.target.closest('.tkt-ui-iconbtn[aria-label=Close]');
        if ((shut || e.target === dialog) && s.stay()) e.stopImmediatePropagation();
      }, true);
      dialog.addEventListener('close', function () {
        s.end();
        dialog.remove();
        if (p.closed) p.closed(s.changed()); else if (s.changed()) window.tkt.ui.pageWritten();
      });
      dialog.showModal();
      return dialog;
    });
  }

  // the urn in place of parent, hidden while open as ui.editor does, filling the window below; parent hears tkt-easymde-open and tkt-easymde-close
  function inplace(urn, parent, params) {
    var ui = window.tkt.ui, p = params || {};
    if (parent._tktEasymde) return parent._tktEasymde;
    var from = source(urn);
    urn = from.urn;
    css();
    // a resource's body has no sections to move, so no rendered copy and no contents
    parent._tktEasymde = Promise.all([from.read(), from.src ? rendered(urn) : null, lib()]).then(function (got) {
      var text = got[0], md = got[1], box = document.createElement('div'), head = document.createElement('div'), name = document.createElement('span');
      var shut = ui.iconButton('x', 'Close'), s, moved = false, hold = document.createElement('div');
      // its controls join the card's label when the card shows one, else the far right of the page's submenu, else a bar of their own
      var card = parent.closest('.tkt-card'), label = card && card.querySelector(':scope > .tkt-card-label');
      var sub = document.querySelector('.container > .submenu:not([hidden])');
      var bar = label && label.getClientRects().length ? ui.cardBar(label) : sub && ui.submenu ? ui.submenu.bar() : null;
      var maxed = false, popped = null, regrow = 0;
      function changed() { return moved || s.changed(); }
      // the box fills the window below it; maximized, it grows to hold the whole text, up to three windows tall
      function fit() {
        var fill = Math.max(320, window.innerHeight - box.getBoundingClientRect().top - 12);
        box.style.height = (maxed && !popped ? Math.min(Math.max(fill, needed()), 3 * window.innerHeight) : fill) + 'px';
      }
      function needed() {
        var bar = s.well.querySelector('.editor-toolbar'), side = s.panes.querySelector('.editor-preview-side');
        var doc = s.cm.heightAtLine(s.cm.lineCount(), 'local') + 16, last = side && side.lastElementChild, view = last ? last.offsetTop + last.offsetHeight + 16 : 0, chrome = box.offsetHeight - s.well.offsetHeight + (bar ? bar.offsetHeight : 0) + 4;
        return chrome + (s.panes.classList.contains('tkt-mde-stacked') ? doc + 6 + view : Math.max(doc, view));
      }
      function grow() { maxed = !maxed; fit(); }
      function regrown() { if (!maxed) return; clearTimeout(regrow); regrow = setTimeout(fit, 150); }
      // the editor itself moved into a modal, and back where it was when the modal closes
      function popout() {
        if (popped) return popped.close();
        var nodes = [s.layout, s.wysi, s.keep, s.well], marks = nodes.map(function (n) { var c = document.createComment(''); n.before(c); return c; });
        popped = ui.modal({ className: 'tkt-easymde', label: p.label || title(urn), tools: nodes.slice(0, 3), body: s.well });
        popped.addEventListener('close', function () {
          marks.forEach(function (c, i) { c.replaceWith(nodes[i]); });
          popped.remove();
          popped = null;
          s.layout.set(s.layout.at);
          fit();
          s.cm.refresh();
        });
        popped.showModal();
        s.cm.refresh();
      }
      var more = [
        ['popout', 'window-maximize', 'Panes: Pop out to a modal', popout, function () { return !!popped; }],
        ['grow', 'arrow-autofit-height', 'Panes: Maximize, grown to fit the text', grow, function () { return maxed; }]
      ];
      function close() {
        if (!box.isConnected || s.stay()) return;
        s.end();
        window.removeEventListener('resize', fit);
        box.remove();
        head.remove();
        parent.removeEventListener('tkt-toc-go', jump);
        parent.style.display = shown;
        parent._tktEasymde = null;
        parent.dispatchEvent(new CustomEvent('tkt-easymde-close', { detail: { saved: changed() } }));
        if (p.closed) p.closed(changed()); else if (changed()) ui.pageWritten();
      }
      // the page's own contents, whose headings are hidden under the editor, jump in the editor instead
      function jump(e) { e.preventDefault(); reach(s.cm, e.detail.root, e.target); }
      function start(t) {
        var old = s;
        s = session(urn, t, function () { return box; }, from.save, parent, more);
        s.cm.on('change', regrown);
        if (old) { old.end(); old.well.replaceWith(s.well); old.keep.replaceWith(s.keep); old.layout.replaceWith(s.layout); old.wysi.replaceWith(s.wysi); }
      }
      start(text);
      box.className = 'tkt-easymde tkt-easymde-inplace';
      head.className = 'tkt-easymde-head';
      name.className = 'tkt-easymde-title';
      name.textContent = p.label || title(urn);
      shut.addEventListener('click', close);
      head.append(name, s.layout, s.wysi, s.keep);
      // the normal contents over the hidden rendered copy, its moves saved to the file and then taken into easymde afresh
      if (md) {
        hold.className = 'tkt-easymde-source';
        hold.hidden = true;
        hold.setAttribute('data-tkt-no-modes', '');
        hold.append(md);
        if (ui.urnMenus) ui.urnMenus(md);
        md.addEventListener('tkt-redrawn', function () { sectioned(md, urn); ui.urnMenus(md); moved = true; from.read().then(start); });
        // in a card the head joins the card's bar, so the contents open at the top of the editor rather than inside the bar
        head.append(ui.toc(md, { mode: 'dropdown', compact: 0, urn: urn, into: label ? box : undefined, go: function (h) { reach(s.cm, md, h); } }));
      }
      head.append(shut);
      if (bar) {
        name.remove();
        head.className = 'tkt-easymde-head tkt-easymde-tools';
        bar.frhs.prepend(head);
        if (card) box.classList.add('tkt-easymde-carded');
        box.append(hold, s.well);
      } else box.append(head, hold, s.well);
      box.addEventListener('tkt-toc-toggle', fit);
      head.addEventListener('tkt-toc-toggle', fit);
      // hidden by its own style, since a display rule of the page can outrank the hidden attribute
      var shown = parent.style.display;
      parent.style.display = 'none';
      parent.addEventListener('tkt-toc-go', jump);
      parent.after(box);
      fit();
      window.addEventListener('resize', fit);
      parent.dispatchEvent(new CustomEvent('tkt-easymde-open'));
      return { box: box, close: close };
    }, function (err) { parent._tktEasymde = null; throw err; });
    return parent._tktEasymde;
  }

  // the inplace editor over parent opened, or closed when one is open
  function toggle(urn, parent, params) {
    if (parent._tktEasymde) return parent._tktEasymde.then(function (ed) { ed.close(); return null; });
    return inplace(urn, parent, params);
  }

  // the node a page shows the urn's markdown in, which inplace takes the place of: a src file rendered, as text or framed, or a resource card's body
  function view(urn) {
    if (urn && !/^urn:tkt:src:/.test(urn)) return document.querySelector('[data-tkt-card-urn="' + CSS.escape(urn) + '"] > .tkt-card-body > .markdown');
    return document.querySelector('.tkt-src-rendered, .tkt-src-text, .tkt-card-src > .tkt-card-body > .markdown, .tkt-git-card > .tkt-card-body > iframe.tkt-frame');
  }

  // codemirror's own script and the modes a file needs, loaded once each, after easymde's stylesheet and the plugin's
  var CM = BASE + '/vendor/codemirror', cmScripts = {};
  var MODES = {
    py: ['python'], sh: ['shell'], bash: ['shell'], js: ['javascript'], mjs: ['javascript'], json: ['javascript', { name: 'javascript', json: true }],
    css: ['css'], xml: ['xml'], svg: ['xml'], html: ['xml', 'javascript', 'css', 'htmlmixed'], j2: ['xml', 'javascript', 'css', 'htmlmixed'],
    yml: ['yaml'], yaml: ['yaml'], sql: ['sql', 'text/x-sql'], toml: ['toml'], go: ['go'], c: ['clike', 'text/x-csrc'], h: ['clike', 'text/x-csrc'], java: ['clike', 'text/x-java']
  };
  function cmScript(name) {
    if (!cmScripts[name]) cmScripts[name] = new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = CM + '/' + name + '.js';
      s.onload = function () { ok(); };
      s.onerror = function () { delete cmScripts[name]; fail(new Error('could not load codemirror; run make deps.easymde')); };
      document.head.append(s);
    });
    return cmScripts[name];
  }
  // a file's mode for codemirror from its name: the scripts it needs, and the mode given as the last of them unless a spec follows
  function modeOf(urn) {
    var ext = (urn.match(/\.([a-z0-9]+)(?:#.*)?$/i) || [])[1], m = MODES[(ext || '').toLowerCase()];
    if (!m) return { scripts: [], mode: null };
    var scripts = m.filter(function (x) { return typeof x === 'string' && x.indexOf('/') < 0; }), spec = m.filter(function (x) { return typeof x !== 'string' || x.indexOf('/') > 0; })[0];
    return { scripts: scripts, mode: spec || scripts[scripts.length - 1] };
  }
  function cmLib(scripts) {
    if (!document.querySelector('link[data-tkt-codemirror]')) {
      var l = document.createElement('link');
      l.rel = 'stylesheet';
      l.href = CM + '/codemirror.css';
      l.setAttribute('data-tkt-codemirror', '');
      document.head.prepend(l);
    }
    return cmScript('codemirror').then(function () { return scripts.reduce(function (p, s) { return p.then(function () { return cmScript(s); }); }, Promise.resolve()); });
  }

  // a src file that is not markdown in codemirror, in place of the page's view of its text; Shift-Enter or Mod-S saves, Esc closes; parent hears tkt-easymde-open and tkt-easymde-close
  function code(urn, parent, params) {
    var ui = window.tkt.ui, p = params || {};
    if (parent._tktEasymde) return parent._tktEasymde;
    var from = source(urn), m = modeOf(urn);
    urn = from.urn;
    css();
    parent._tktEasymde = Promise.all([from.read(), cmLib(m.scripts)]).then(function (got) {
      var was = got[0], saved = was, box = document.createElement('div'), head = document.createElement('div'), name = document.createElement('span');
      var keep = ui.iconButton('circle-check', 'Save (Shift-Enter)'), shut = ui.iconButton('x', 'Close (Esc)');
      box.className = 'tkt-easymde tkt-easymde-inplace tkt-easymde-code';
      head.className = 'tkt-easymde-head';
      name.className = 'tkt-easymde-title';
      name.textContent = p.label || 'Edit: ' + urn.replace(/^urn:tkt:/, '');
      head.append(name, keep, shut);
      box.append(head);
      var span = /#L(\d+)(?:-L(\d+))?$/.exec(from.urn), first = span ? +span[1] : 1;
      var cm = window.CodeMirror(box, { value: was, mode: m.mode, theme: 'default tkt-code', lineNumbers: true, firstLineNumber: first, indentUnit: 4, tabSize: 4, indentWithTabs: /(^|\/)Makefile$|\.mk$/.test(urn), viewportMargin: Infinity });
      cm.addKeyMap(READLINE);
      function dirty() { return cm.getValue() !== saved; }
      function mark() { box.classList.toggle('tkt-easymde-dirty', dirty()); }
      function save() {
        var t = cm.getValue();
        // only its lines are written, refused when they changed underneath; its range then holds what it now spans
        from.save(t, saved).then(function () {
          saved = t;
          if (span) {
            var n = t ? t.split('\n').length - (/\n$/.test(t) ? 1 : 0) : 0;
            from.urn = from.urn.replace(/#L[\d-L]+$/, n > 1 ? '#L' + first + '-L' + (first + n - 1) : '#L' + first);
          }
          mark();
          ui.toast('Saved ' + urn, 'success', 2000);
        }, function (e) { ui.toast('Could not save: ' + e.message, 'danger', 0); });
      }
      function close() {
        if (!box.isConnected || (dirty() && !confirm('Discard unsaved changes to ' + urn + '?'))) return;
        box.remove();
        parent.style.display = shown;
        parent._tktEasymde = null;
        var changed = saved !== was;
        parent.dispatchEvent(new CustomEvent('tkt-easymde-close', { detail: { saved: changed } }));
        if (p.closed) p.closed(changed); else if (changed) ui.pageWritten();
      }
      cm.setOption('extraKeys', { 'Shift-Enter': save, 'Cmd-S': save, 'Ctrl-S': save, Esc: close });
      cm.on('change', mark);
      keep.addEventListener('click', save);
      shut.addEventListener('click', close);
      var shown = parent.style.display;
      parent.style.display = 'none';
      parent.after(box);
      cm.refresh();
      cm.focus();
      parent.dispatchEvent(new CustomEvent('tkt-easymde-open'));
      return { box: box, close: close, cm: cm };
    }, function (err) { parent._tktEasymde = null; throw err; });
    return parent._tktEasymde;
  }
  // the code editor over parent opened, or closed when one is open
  function codeToggle(urn, parent, on) {
    if (parent._tktEasymde) return on === true ? parent._tktEasymde : parent._tktEasymde.then(function (ed) { ed.close(); return null; });
    return on === false ? Promise.resolve(null) : code(urn, parent);
  }

  function start() {
    var ui = window.tkt && window.tkt.ui;
    if (!ui) return;
    ui.easymde = { modal: modal, inplace: inplace, toggle: toggle, view: view, code: code, codeToggle: codeToggle };
    if (!ui.actionman) return;
    // the easymde action-manager, easymde.easymde: in place of the page's view of the file when it has one, else in a modal
    ui.actionman('easymde.easymde', {
      render: function (urn, a) {
        var b = ui.iconButton('markdown', a.label), v = view(urn);
        // a lamp: pressed while its editor is open in place of the page's view
        function lit(on) { b.classList.toggle('tkt-on', on); b.setAttribute('aria-pressed', String(on)); }
        lit(!!(v && v._tktEasymde));
        if (v) {
          v.addEventListener('tkt-easymde-open', function () { lit(true); });
          v.addEventListener('tkt-easymde-close', function () { lit(false); });
        }
        return b;
      },
      callback: function (urn, a, b, e) {
        if (e) e.stopPropagation();
        var v = view(urn);
        (v ? toggle(urn, v) : modal(urn)).catch(function (err) { ui.toast('EasyMDE: ' + err.message, 'danger', 0); });
      },
    });
    if (new URLSearchParams(location.search).get('view') === 'easymde') opened();
  }

  // the page asked for its file in easymde, opened in place once the page shows the file and its urn
  function opened(tries) {
    var v = view(), pill = document.querySelector('[data-urn^="urn:tkt:src:"]'), n = tries || 0;
    if (!v || !pill) { if (n < 40) setTimeout(function () { opened(n + 1); }, 250); return; }
    inplace(pill.dataset.urn, v).catch(function (err) { window.tkt.ui.toast('EasyMDE: ' + err.message, 'danger', 0); });
  }
  if (document.readyState === 'complete') start(); else document.addEventListener('DOMContentLoaded', start);
})();
