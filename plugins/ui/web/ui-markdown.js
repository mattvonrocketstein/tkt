// a rendered markdown body as sections, and the views that edit them, over a host's read, write and move; nothing here knows the tracker
(function () {
  'use strict';
  var ui = window.tktUi;
  var HEADS = 'h1, h2, h3, h4, h5, h6';
  var md = ui.md = { HEADS: HEADS };

  md.level = function (h) { return +h.tagName[1]; };
  md.heads = function (body) { return [].slice.call(body.querySelectorAll(':scope > .tkt-section-chip[id]')); };
  md.top = function (body) { return Math.min.apply(null, md.heads(body).map(md.level).concat([6])); };
  // a section's nodes under its heading, up to the next heading as high or higher
  md.nodes = function (h) {
    var out = [];
    for (var n = h.nextElementSibling; n && !(n.matches(HEADS) && md.level(n) <= md.level(h)); n = n.nextElementSibling) out.push(n);
    return out;
  };
  // the box a section takes on screen: its heading through its last shown block before the next heading of its level or above
  md.span = function (h) {
    var r = h.getBoundingClientRect(), bottom = r.bottom;
    md.nodes(h).forEach(function (n) { if (n.offsetParent && !n.matches('.tkt-rail-ends, .tkt-section-source, .tkt-section-drop-line')) bottom = Math.max(bottom, n.getBoundingClientRect().bottom); });
    return { left: r.left, top: r.top, width: r.width, height: bottom - r.top };
  };
  // the body's sections nested by heading level, each with its id, urn and level
  md.tree = function (body) {
    var root = { id: '', children: [] }, stack = [];
    md.heads(body).forEach(function (h) {
      while (stack.length && stack[stack.length - 1].level >= md.level(h)) stack.pop();
      var node = { id: h.id, urn: h.getAttribute('data-urn') || '', level: md.level(h), children: [] };
      (stack.length ? stack[stack.length - 1] : root).children.push(node);
      stack.push(node);
    });
    return root;
  };
  // the one id in order whose removal leaves it as the parent's children were: the section a reorder moved
  md.movedIn = function (body, parent, order) {
    var find = function (n) { if (n.id === (parent || '')) return n; for (var i = 0; i < n.children.length; i++) { var f = find(n.children[i]); if (f) return f; } return null; };
    var was = ((find(md.tree(body)) || { children: [] }).children).map(function (c) { return c.id; });
    return order.filter(function (id) {
      var a = was.filter(function (x) { return x !== id; }).join('\n'), b = order.filter(function (x) { return x !== id; }).join('\n');
      return a === b && was.indexOf(id) !== order.indexOf(id);
    })[0];
  };
  // a change as one shift of the moved section: after its previous sibling, else ahead of its next, else ahead of its parent's end marker, or the text's
  md.shift = function (body, c) {
    var at = c.moved != null ? c.moved : md.movedIn(body, c.parent, c.order), i = c.order.indexOf(at);
    if (!at) return null;
    return { at: at, where: c.order[i - 1] ? { after: c.order[i - 1] } : c.order[i + 1] ? { before: c.order[i + 1] } : { before: (c.parent ? c.parent + '/' : '') + '__eof__' } };
  };
  // a section's own content, up to its first subsection, copied without ids
  md.ownCopy = function (body, id) {
    var frag = document.createDocumentFragment(), h = body.querySelector(':scope > [id="' + CSS.escape(id) + '"]');
    for (var n = h && h.nextSibling; n && !(n.nodeType === 1 && n.matches(HEADS)); n = n.nextSibling) {
      var copy = n.cloneNode(true);
      if (copy.nodeType === 1) { copy.removeAttribute('id'); copy.querySelectorAll('[id]').forEach(function (e) { e.removeAttribute('id'); }); }
      frag.append(copy);
    }
    if (!frag.textContent.trim() && !frag.querySelector('img, svg, table')) frag.replaceChildren('This section has no content of its own.');
    return frag;
  };

  // a section's own text, after its heading chip, edited in place as its markdown, read and saved through the host
  md.editOwn = function (chip, host) {
    var own = document.createElement('div'), nodes = [];
    for (var n = chip.nextSibling; n && !(n.nodeType === 1 && n.matches(HEADS)); n = n.nextSibling) nodes.push(n);
    own.className = 'tkt-section-own';
    chip.after(own);
    nodes.forEach(function (x) { own.append(x); });
    function unwrap() { if (own.isConnected) { own.replaceWith.apply(own, [].slice.call(own.childNodes)); } }
    host.read(chip).then(function (text) {
      ui.editor(own, text, { cancel: unwrap, save: function (want) { return host.write(chip, want).then(function (r) { unwrap(); return r; }); } });
    }, unwrap);
  };

  // a click in a body edits a table's cell, a list's item, else the section's own text, read and saved through the host by its heading; the options pick the blocks, cells and items that take clicks, the wraps around their text, and the controls added to them
  md.edits = function (body, host, opts) {
    opts = Object.assign({ cells: 'td, th', items: 'li' }, opts);
    var base = host;
    host = { read: base.read, write: base.write, done: function (h) { md.history.push(Object.assign(h, { body: body, host: base })); md.history.splice(0, md.history.length - 50); md.future.length = 0; } };
    function chipOf(e, editing) {
      if (!editing && e.target.closest('a, button, input, textarea, select, summary, label, .tkt-md-inline-edit, .tkt-md-draft' + (opts.skip ? ', ' + opts.skip : ''))) return null;
      var top = e.target;
      while (top && top.parentElement !== body) top = top.parentElement;
      if (!top || top.matches(HEADS) || (opts.active && !opts.active(top))) return null;
      var chip = top.previousElementSibling;
      while (chip && !chip.matches(HEADS)) chip = chip.previousElementSibling;
      return chip && chip.id ? chip : null;
    }
    function itemOf(e) { var li = e.target.closest('li'); return li && li.matches(opts.items) ? li : null; }
    body.addEventListener('click', function (e) {
      if (e.defaultPrevented || getSelection().toString()) return;
      var chip = chipOf(e);
      if (!chip) return;
      e.preventDefault();
      var cell = e.target.closest(opts.cells), li = !cell && itemOf(e), p = !cell && !li && e.target.closest('p');
      if (cell) md.editCell(chip, host, cell, opts);
      else if (li) md.editItem(chip, host, li, opts);
      else if (p && p.parentElement === body) md.editPara(chip, host, p);
      else md.editOwn(chip, host);
    });
    // the actions on a cell's row and column or on an item, each with its menu label, icon, shortcut and the elements it outlines
    function actions(chip, cell, li) {
      var quiet = function (p) { p.catch(function () {}); }, items = [];
      if (li) {
        items.push({ label: 'Insert item above', icon: 'rowAbove', key: 'shift+ArrowUp', marks: [li], run: function () { md.addItem(chip, host, li, false); } });
        items.push({ label: 'Insert item below', icon: 'rowBelow', key: 'shift+ArrowDown', marks: [li], run: function () { md.addItem(chip, host, li, true); } });
        var prev = li.previousElementSibling, next = li.nextElementSibling;
        if (prev && prev.matches('li:not(.tkt-md-draft)')) items.push({ label: 'Move item up', icon: 'moveUp', key: 'ArrowUp', marks: [li, prev], run: function () { quiet(md.moveItem(chip, host, li, -1)); } });
        if (next && next.matches('li:not(.tkt-md-draft)')) items.push({ label: 'Move item down', icon: 'moveDown', key: 'ArrowDown', marks: [li, next], run: function () { quiet(md.moveItem(chip, host, li, 1)); } });
        items.push({ label: 'Delete item', icon: 'rowDelete', key: 'Backspace', danger: true, marks: [li], run: function () { quiet(md.deleteItem(chip, host, li)); } });
        return labelled(items);
      }
      var tr = cell.parentElement, table = tr.closest('table'), col = cell.cellIndex, body = tr.rowIndex > 0, rows = table.rows, cols = rows[0].cells.length;
      var colOf = function (c) { return [].map.call(rows, function (r) { return r.cells[c]; }).filter(Boolean); }, column = colOf(col);
      if (body) items.push({ label: 'Insert row above', icon: 'rowAbove', key: 'shift+ArrowUp', marks: [tr], run: function () { md.addRow(chip, host, tr, false); } });
      items.push({ label: 'Insert row below', icon: 'rowBelow', key: 'shift+ArrowDown', marks: [tr], run: function () { md.addRow(chip, host, tr, true); } });
      if (tr.rowIndex > 1) items.push({ label: 'Move row up', icon: 'moveUp', key: 'ArrowUp', marks: [tr, rows[tr.rowIndex - 1]], run: function () { quiet(md.moveRow(chip, host, tr, -1)); } });
      if (body && tr.rowIndex < rows.length - 1) items.push({ label: 'Move row down', icon: 'moveDown', key: 'ArrowDown', marks: [tr, rows[tr.rowIndex + 1]], run: function () { quiet(md.moveRow(chip, host, tr, 1)); } });
      if (body) items.push({ label: 'Delete row', icon: 'rowDelete', key: 'Backspace', danger: true, marks: [tr], run: function () { quiet(md.deleteRow(chip, host, tr)); } });
      items.push({ sep: true });
      items.push({ label: 'Insert column left', icon: 'colLeft', key: 'shift+ArrowLeft', marks: column, run: function () { md.addColumn(chip, host, cell, false); } });
      items.push({ label: 'Insert column right', icon: 'colRight', key: 'shift+ArrowRight', marks: column, run: function () { md.addColumn(chip, host, cell, true); } });
      if (col > 0) items.push({ label: 'Move column left', icon: 'moveLeft', key: 'ArrowLeft', marks: column.concat(colOf(col - 1)), run: function () { quiet(md.moveColumn(chip, host, cell, -1)); } });
      if (col < cols - 1) items.push({ label: 'Move column right', icon: 'moveRight', key: 'ArrowRight', marks: column.concat(colOf(col + 1)), run: function () { quiet(md.moveColumn(chip, host, cell, 1)); } });
      if (cols > 1) items.push({ label: 'Delete column', icon: 'colDelete', key: 'shift+Backspace', danger: true, marks: column, run: function () { quiet(md.deleteColumn(chip, host, cell)); } });
      return labelled(items);
    }
    // each action's run names it to the host first, so its change is kept in the history under that name
    function labelled(items) {
      items.forEach(function (it) { var run = it.run; if (run) it.run = function () { host.label = it.label; run(); }; });
      var last = md.history[md.history.length - 1], next = md.future[md.future.length - 1], top = [];
      if (last) top.push({ label: 'Undo ' + last.label.toLowerCase(), icon: 'undo', key: 'z', run: md.undo });
      if (next) top.push({ label: 'Redo ' + next.label.toLowerCase(), icon: 'redo', key: 'shift+z', run: md.redo });
      return top.length ? top.concat([{ sep: true }], items) : items;
    }
    // the cell or item an event is on, with its section's heading
    function spot(e, editing) {
      var chip = chipOf(e, editing), cell = chip && e.target.closest(opts.cells), li = chip && !cell && itemOf(e);
      return cell || li ? { chip: chip, cell: cell, li: li } : null;
    }
    // a right-click on a cell or an item opens its actions as a menu
    body.addEventListener('contextmenu', function (e) {
      var s = spot(e);
      if (!s) return;
      e.preventDefault();
      menu(e.clientX, e.clientY, actions(s.chip, s.cell, s.li));
    });
    // the same actions by shortcut, on the cell or item being edited, else the one under the pointer
    var at = null;
    document.addEventListener('pointermove', function (e) { at = [e.clientX, e.clientY]; }, { passive: true });
    document.addEventListener('keydown', function (e) {
      if (e.defaultPrevented || !md.keyMod(e) || document.querySelector('.tkt-menu')) return;
      var a = document.activeElement, under = at && document.elementFromPoint(at[0], at[1]);
      var s = a && body.contains(a) && a.matches('.tkt-md-inline-edit') ? spot({ target: a }, true) : under && body.contains(under) ? spot({ target: under }) : null;
      if (!s || !(s.cell || s.li).isConnected) return;
      var it = actions(s.chip, s.cell, s.li).filter(function (x) { return x.key && !/z$/.test(x.key) && md.keyMatch(e, x.key); })[0];
      if (!it) return;
      e.preventDefault();
      if (a && a.matches('.tkt-md-inline-edit') && !a.closest('.tkt-md-draft')) a.blur();
      it.run();
    });
  };
  // the page's changes made through these edits, latest last; undo puts a section's text back only if it is still as that change left it
  md.history = [];
  md.future = [];
  // one step taken back or forward: the section is set from one side of a change to the other, and the change moves to the other stack
  function step(from, to, back) {
    var h = from.pop(), verb = back ? 'undo' : 'redo';
    if (!h) return ui.toast('Nothing to ' + verb, 'info', 2000);
    var chip = h.body.querySelector(':scope > [id="' + CSS.escape(h.id) + '"]'), same = function (a, b) { return a.replace(/\s+$/, '') === b.replace(/\s+$/, ''); };
    if (!chip) return ui.toast('Could not ' + verb + ' ' + h.label.toLowerCase() + ': its section is gone', 'warning', 4000);
    return h.host.read(chip).then(function (now) {
      if (!same(now, back ? h.after : h.before)) return ui.toast('Could not ' + verb + ' ' + h.label.toLowerCase() + ': the section has changed since', 'warning', 4000);
      return h.host.write(chip, back ? h.before : h.after).then(function () { to.push(h); ui.toast((back ? 'Undone: ' : 'Redone: ') + h.label.toLowerCase(), 'success', 2500); });
    }).catch(function () { from.push(h); });
  }
  md.undo = function () { return step(md.history, md.future, true); };
  md.redo = function () { return step(md.future, md.history, false); };
  document.addEventListener('keydown', function (e) {
    if (e.defaultPrevented || document.querySelector('.tkt-menu')) return;
    var go = md.keyMatch(e, 'z') && md.history.length ? md.undo : md.keyMatch(e, 'shift+z') && md.future.length ? md.redo : null;
    if (!go) return;
    e.preventDefault();
    go();
  });
  // shortcuts are the menu's keys under control and option, so they leave the text editing keys alone
  md.keyMod = function (e) { return e.ctrlKey && e.altKey && !e.metaKey; };
  // a letter is matched by its key's place on the keyboard, since option changes the letter it types
  md.keyMatch = function (e, key) {
    var k = key.split('+'), last = k[k.length - 1];
    return md.keyMod(e) && (last.length === 1 ? e.code === 'Key' + last.toUpperCase() : e.key === last) && e.shiftKey === (k[0] === 'shift');
  };
  md.keyLabel = function (key) {
    var mac = /Mac|iP/.test(navigator.platform), k = key.split('+'), last = { ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Backspace: '⌫' }[k[k.length - 1]] || k[k.length - 1].toUpperCase();
    return mac ? '⌃⌥' + (k[0] === 'shift' ? '⇧' : '') + last : 'Ctrl+Alt+' + (k[0] === 'shift' ? 'Shift+' : '') + last;
  };
  // the menu's icons, as paths on a 24 unit grid drawn in the text's colour
  var ICONS = {
    undo: 'M9 14l-4 -4l4 -4M5 10h11a4 4 0 1 1 0 8h-1',
    redo: 'M15 14l4 -4l-4 -4M19 10h-11a4 4 0 1 0 0 8h1',
    moveUp: 'M12 19v-14M6 11l6 -6l6 6',
    moveDown: 'M12 5v14M6 13l6 6l6 -6',
    moveLeft: 'M19 12h-14M11 6l-6 6l6 6',
    moveRight: 'M5 12h14M13 6l6 6l-6 6',
    rowAbove: 'M4 18v-4a1 1 0 0 1 1 -1h14a1 1 0 0 1 1 1v4a1 1 0 0 1 -1 1h-14a1 1 0 0 1 -1 -1zM12 9v-4M10 7h4',
    rowBelow: 'M20 6v4a1 1 0 0 1 -1 1h-14a1 1 0 0 1 -1 -1v-4a1 1 0 0 1 1 -1h14a1 1 0 0 1 1 1zM12 15v4M14 17h-4',
    rowDelete: 'M20 6v4a1 1 0 0 1 -1 1h-14a1 1 0 0 1 -1 -1v-4a1 1 0 0 1 1 -1h14a1 1 0 0 1 1 1zM10 16l4 4M10 20l4 -4',
    colLeft: 'M14 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-14a1 1 0 0 1 1 -1zM5 12h4M7 10v4',
    colRight: 'M6 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-14a1 1 0 0 1 1 -1zM15 12h4M17 10v4',
    colDelete: 'M6 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1v-14a1 1 0 0 1 1 -1zM16 10l4 4M16 14l4 -4'
  };
  md.icons = ICONS;
  // the actions' menu: ui's menu, its icons drawn from these paths and its keys the shortcuts above
  var KEYS = { match: md.keyMatch, label: md.keyLabel, aria: function (key) { return 'Control+Alt+' + key.replace('shift+', 'Shift+'); } };
  function menu(x, y, items) {
    ui.menu(x, y, items.map(function (it) {
      if (!ICONS[it.icon]) return it;
      var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      [['viewBox', '0 0 24 24'], ['width', '16'], ['height', '16'], ['fill', 'none'], ['stroke', 'currentColor'], ['stroke-width', '2'], ['stroke-linecap', 'round'], ['stroke-linejoin', 'round'], ['aria-hidden', 'true']].forEach(function (a) { svg.setAttribute(a[0], a[1]); });
      path.setAttribute('d', ICONS[it.icon]);
      svg.append(path);
      return Object.assign({}, it, { icon: svg });
    }), { keys: KEYS });
  }
  // a line put into text ahead of the line starting at an offset, or at the end past it
  function putLine(text, at, line) { return at > text.length ? text.replace(/\n?$/, '\n' + line) : text.slice(0, at) + line + '\n' + text.slice(at); }
  function lineStart(text, at) { return text.lastIndexOf('\n', at - 1) + 1; }
  function nextLine(text, at) { var e = text.indexOf('\n', at); return e < 0 ? text.length + 1 : e + 1; }
  // a table's row drafted above or below a row, its cells edited in place, tab moving between them; enter saves it into the section's markdown
  md.addRow = function (chip, host, tr, below) {
    var table = tr.closest('table'), n = count(chip, table, 'table'), row = tr.rowIndex, cols = table.rows[0].cells.length;
    var draft = document.createElement('tr'), boxes = [];
    draft.className = 'tkt-md-draft';
    for (var c = 0; c < cols; c++) { var td = document.createElement('td'), b = editBox(''); td.append(b); draft.append(td); boxes.push(b); }
    if (row === 0) table.tBodies[0].prepend(draft); else tr[below ? 'after' : 'before'](draft);
    drafted(draft, boxes, function (text) {
      var rows = md.tables(text)[n];
      if (!rows || !rows[row]) return null;
      var at = row === 0 ? nextLine(text, nextLine(text, rows[0][0][0])) : below ? nextLine(text, rows[row][0][0]) : lineStart(text, rows[row][0][0]);
      return putLine(text, at, '| ' + boxes.map(function (b) { return cellText(b).replace(/\\?\|/g, '\\|'); }).join(' | ') + ' |');
    }, chip, host);
  };
  // a list's item drafted above or below an item, below its own sublists, with the same marker and indent; enter saves it into the section's markdown
  md.addItem = function (chip, host, li, below) {
    var n = itemIndex(chip, li), draft = document.createElement('li'), b = editBox('');
    draft.className = 'tkt-md-draft';
    draft.append(b);
    li[below ? 'after' : 'before'](draft);
    drafted(draft, [b], function (text) {
      var it = itemBlock(text, n);
      if (!it) return null;
      var m = it.m, mark = m[2] || (+m[3] + (below ? 1 : 0)) + m[4], line = m[1] + mark + m[5] + (m[6] ? '[ ] ' : '') + cellText(b);
      return putLine(text, below ? it.end : it.start, line);
    }, chip, host);
  };
  // an item's lines in markdown: its first line's offset and marker parts, and the offset past its last line, its sublists and continuation lines included
  function itemBlock(text, n) {
    var span = md.items(text)[n];
    if (!span) return null;
    var start = lineStart(text, span[0]), lines = text.split('\n'), i = text.slice(0, start).split('\n').length - 1;
    var m = lines[i].match(/^(\s*)(?:([-*+])|(\d+)([.)]))(\s+)(\[[ xX]\]\s+)?/), ind = m[1].length;
    var indent = function (l) { return l.match(/^\s*/)[0].length; }, marker = /^\s*(?:[-*+]|\d+[.)])\s/, j = i + 1;
    while (j < lines.length) {
      if (!lines[j].trim()) {
        var k = j; while (k < lines.length && !lines[k].trim()) k++;
        if (k < lines.length && indent(lines[k]) > ind) { j = k; continue; }
        break;
      }
      if (indent(lines[j]) <= ind && marker.test(lines[j])) break;
      j++;
    }
    return { start: start, m: m, end: j < lines.length ? lines.slice(0, j).join('\n').length + 1 : text.length + 1 };
  }
  // a line span taken out of text, from one line's start to the next kept line's start, or to the end
  function cutLines(text, start, end) { return end > text.length ? text.slice(0, Math.max(0, start - 1)) : text.slice(0, start) + text.slice(end); }
  // a table's body row deleted from the section's markdown
  md.deleteRow = function (chip, host, tr) {
    var n = count(chip, tr.closest('table'), 'table'), row = tr.rowIndex;
    return change(chip, host, function (text) {
      var rows = md.tables(text)[n];
      if (!rows || !rows[row] || row === 0) return null;
      var s = lineStart(text, rows[row][0][0]);
      return cutLines(text, s, nextLine(text, s));
    });
  };
  // a table row's line as its trimmed cells, split at pipes that are not escaped
  function splitRow(line) {
    var out = [], s = line.trim(), start = s[0] === '|' ? 1 : 0;
    for (var i = start; i < s.length; i++) {
      if (s[i] === '\\') { i++; continue; }
      if (s[i] === '|') { out.push(s.slice(start, i).trim()); start = i + 1; }
    }
    if (start < s.length) out.push(s.slice(start).trim());
    return out;
  }
  // every line of table n in a section's markdown, delimiter row included, rewritten cell by cell from the last line up
  function eachTableLine(text, n, fn) {
    var rows = md.tables(text)[n];
    if (!rows) return null;
    var starts = rows.map(function (r) { return lineStart(text, r[0][0]); });
    starts.splice(1, 0, nextLine(text, starts[0]));
    for (var k = starts.length - 1; k >= 0; k--) {
      var s = starts[k], e = nextLine(text, s) - 1, cells = splitRow(text.slice(s, e));
      fn(cells, k === 0 ? 'head' : k === 1 ? 'delim' : 'body');
      text = text.slice(0, s) + '| ' + cells.join(' | ') + ' |' + text.slice(e);
    }
    return text;
  }
  // a column drafted left or right of a cell's, its header edited in place; enter saves it into the section's markdown with empty body cells
  md.addColumn = function (chip, host, cell, right) {
    var table = cell.closest('table'), n = count(chip, table, 'table'), at = cell.cellIndex + (right ? 1 : 0), b = editBox(''), made = [];
    [].forEach.call(table.rows, function (r, i) {
      var c = document.createElement(i === 0 ? 'th' : 'td');
      c.className = 'tkt-md-draft';
      if (i === 0) c.append(b);
      r.insertBefore(c, r.cells[at] || null);
      made.push(c);
    });
    drafted(made, [b], function (text) {
      return eachTableLine(text, n, function (cells, kind) { cells.splice(Math.min(at, cells.length), 0, kind === 'head' ? cellText(b).replace(/\\?\|/g, '\\|') : kind === 'delim' ? '---' : ''); });
    }, chip, host);
  };
  // a cell's column deleted from every line of its table in the section's markdown
  md.deleteColumn = function (chip, host, cell) {
    var n = count(chip, cell.closest('table'), 'table'), at = cell.cellIndex;
    return change(chip, host, function (text) { return eachTableLine(text, n, function (cells) { if (at < cells.length) cells.splice(at, 1); }); });
  };
  // a table's body row swapped with the body row above or below it
  md.moveRow = function (chip, host, tr, by) {
    var n = count(chip, tr.closest('table'), 'table'), row = tr.rowIndex;
    return change(chip, host, function (text) {
      var rows = md.tables(text)[n], a = Math.min(row, row + by), b = a + 1;
      if (!rows || a < 1 || !rows[b]) return null;
      var sa = lineStart(text, rows[a][0][0]), sb = lineStart(text, rows[b][0][0]), eb = nextLine(text, sb) - 1;
      return text.slice(0, sa) + text.slice(sb, eb) + '\n' + text.slice(sa, sb - 1) + text.slice(eb);
    });
  };
  // a cell's column swapped with the column left or right of it, alignment and all, on every line of its table
  md.moveColumn = function (chip, host, cell, by) {
    var n = count(chip, cell.closest('table'), 'table'), a = Math.min(cell.cellIndex, cell.cellIndex + by);
    return change(chip, host, function (text) {
      return a < 0 ? null : eachTableLine(text, n, function (cells) { while (cells.length < a + 2) cells.push(''); cells.splice(a, 2, cells[a + 1], cells[a]); });
    });
  };
  // a list item swapped with its sibling above or below, sublists and all, each place keeping its own number
  md.moveItem = function (chip, host, li, by) {
    var other = by < 0 ? li.previousElementSibling : li.nextElementSibling, n = itemIndex(chip, by < 0 ? other : li), m = itemIndex(chip, by < 0 ? li : other);
    return change(chip, host, function (text) {
      var A = itemBlock(text, n), B = itemBlock(text, m);
      if (!A || !B || A.end > B.start) return null;
      var ends = text.length, body = text + '\n', a = body.slice(A.start, A.end), b = body.slice(B.start, B.end);
      var num = function (s, from) { return from.m[3] ? s.replace(/^(\s*)\d+/, '$1' + from.m[3]) : s; };
      var out = body.slice(0, A.start) + num(b, A) + body.slice(A.end, B.start) + num(a, B) + body.slice(B.end);
      return out.slice(0, ends);
    });
  };
  // a list item deleted from the section's markdown, with its sublists
  md.deleteItem = function (chip, host, li) {
    var n = itemIndex(chip, li);
    return change(chip, host, function (text) { var it = itemBlock(text, n); return it && cutLines(text, it.start, it.end); });
  };
  // a section's markdown read, built anew and saved; a host that keeps a history is told the text before and after, under the action's label
  function change(chip, host, build, label) {
    label = label || host.label;
    return host.read(chip).then(function (text) {
      var want = build(text);
      if (want == null) { ui.toast('Could not find this place in the markdown', 'warning', 3000); throw new Error('not found'); }
      return host.write(chip, want).then(function (r) { if (host.done) host.done({ id: chip.id, label: label, before: text, after: want }); return r; });
    });
  }
  // how many elements of a kind come ahead of one among a section's own blocks
  function count(chip, el, sel) {
    var n = 0;
    for (var x = chip.nextElementSibling; x && !x.matches(HEADS); x = x.nextElementSibling) {
      if (x === el || x.contains(el)) break;
      n += x.matches(sel) ? 1 : x.querySelectorAll(sel).length;
    }
    return n;
  }
  // a list item's place among every item in a section's own blocks, nested ones too, in document order
  function itemIndex(chip, li) {
    var n = 0;
    for (var x = chip.nextElementSibling; x && !x.matches(HEADS); x = x.nextElementSibling) {
      if (x.matches('nav')) continue;
      var all = [].slice.call(x.querySelectorAll('li:not(.tkt-md-draft)')), i = all.indexOf(li);
      if (i >= 0) return n + i;
      n += all.length;
    }
    return n;
  }
  function cellText(b) { return b.textContent.replace(/\s*\n\s*/g, ' ').trim(); }
  function editBox(text) {
    var b = document.createElement('span');
    b.className = 'tkt-md-inline-edit';
    b.contentEditable = 'plaintext-only';
    b.textContent = text;
    return b;
  }
  // a drafted node's boxes: enter builds the new text and saves it, escape or leaving the draft takes it away
  function drafted(nodes, boxes, build, chip, host) {
    nodes = [].concat(nodes);
    var busy = false, node = nodes[0], label = host.label;
    function close() { if (!busy) nodes.forEach(function (n) { n.remove(); }); }
    node.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.preventDefault(); return close(); }
      if (e.key === 'Tab' && boxes.length > 1) { var i = boxes.indexOf(e.target) + (e.shiftKey ? -1 : 1); if (boxes[i]) { e.preventDefault(); boxes[i].focus(); } return; }
      if (e.key !== 'Enter' || busy) return;
      e.preventDefault();
      if (!boxes.some(function (b) { return cellText(b); })) return close();
      busy = true;
      change(chip, host, build, label).then(function () { busy = false; close(); }, function () { busy = false; });
    });
    node.addEventListener('focusout', function () { setTimeout(function () { if (!node.contains(document.activeElement)) close(); }, 0); });
    boxes[0].focus();
  }
  // the pipe tables in markdown, outside code fences: each a list of rows, header first and the delimiter row skipped, each row its cells' trimmed [start, end] offsets
  md.tables = function (text) {
    var lines = [], at = 0, out = [], fence = null, delim = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
    text.split('\n').forEach(function (l) { lines.push({ s: l, at: at }); at += l.length + 1; });
    function cells(l) {
      var spans = [], s = l.s, i = s.search(/\S/), start = i, trim = function (a, b) {
        while (a < b && /\s/.test(s[a])) a++;
        while (b > a && /\s/.test(s[b - 1])) b--;
        spans.push([l.at + a, l.at + b]);
      };
      if (s[i] === '|') start = ++i;
      for (; i < s.length; i++) {
        if (s[i] === '\\') { i++; continue; }
        if (s[i] === '|') { trim(start, i); start = i + 1; }
      }
      if (s.slice(start).trim() || s.trimEnd().slice(-1) !== '|') trim(start, s.length);
      return spans;
    }
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].s.match(/^\s*(`{3,}|~{3,})/);
      if (fence) { if (m && m[1][0] === fence[0] && m[1].length >= fence.length) fence = null; continue; }
      if (m) { fence = m[1]; continue; }
      if (lines[i].s.indexOf('|') < 0 || !lines[i + 1] || !delim.test(lines[i + 1].s) || lines[i + 1].s.indexOf('-') < 0) continue;
      var rows = [cells(lines[i])];
      for (i += 2; i < lines.length && lines[i].s.trim() && lines[i].s.indexOf('|') >= 0; i++) rows.push(cells(lines[i]));
      out.push(rows);
      i--;
    }
    return out;
  };
  // one table cell of a section's own text edited in place as its markdown: enter saves through the host, escape or leaving it puts the cell back
  md.editCell = function (chip, host, cell, opts) {
    opts = opts || {};
    var n = count(chip, cell.closest('table'), 'table'), row = cell.parentElement.rowIndex, col = cell.cellIndex;
    var inner = wrapped(cell, opts.wraps);
    inline(chip, host, cell, inner, opts.chrome || ':not(*)', function (text) { return ((md.tables(text)[n] || [])[row] || [])[col]; }, {
      what: 'cell', show: function (s) { return s.replace(/\\\|/g, '|'); }, keep: function (s) { return s.replace(/\\?\|/g, '\\|'); }
    });
  };
  // each list item's first line in markdown, outside code fences, in order: its text's [start, end] offsets after its marker and any task box
  md.items = function (text) {
    var out = [], at = 0, fence = null;
    text.split('\n').forEach(function (l) {
      var f = l.match(/^\s*(`{3,}|~{3,})/), m = !fence && l.match(/^(\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?)(.*?)\s*$/);
      if (fence) { if (f && f[1][0] === fence[0] && f[1].length >= fence.length) fence = null; }
      else if (f) fence = f[1];
      else if (m) out.push([at + m[1].length, at + m[1].length + m[2].length]);
      at += l.length + 1;
    });
    return out;
  };
  // one list item's first line of a section's own text edited in place as its markdown, as a cell is
  md.editItem = function (chip, host, li, opts) {
    opts = opts || {};
    var n = itemIndex(chip, li);
    var inner = wrapped(li.querySelector(':scope > p:first-child') || li, opts.wraps);
    inline(chip, host, li, inner, ['ul, ol, p, input', opts.chrome, opts.wraps].filter(Boolean).join(', '), function (text) { return md.items(text)[n]; }, { what: 'list item' });
  };
  // each top-level paragraph in markdown, outside fences, lists, quotes, tables, html and indented code, in order: its [start, end] offsets
  md.paras = function (text) {
    var out = [], at = 0, fence = null, list = false, gap = false, open = null;
    var block = /^\s{0,3}(#{1,6}\s|>|\||<|([-*_])\s*\2\s*\2)/, item = /^\s*([-*+]|\d+[.)])\s/;
    function end() { if (open) out.push(open); open = null; }
    text.split('\n').forEach(function (l) {
      var f = l.match(/^\s*(`{3,}|~{3,})/), next = at + l.length + 1;
      if (fence) { if (f && f[1][0] === fence[0] && f[1].length >= fence.length) fence = null; }
      else if (f) { end(); fence = f[1]; list = false; }
      else if (!l.trim()) { end(); gap = true; }
      else if (item.test(l)) { end(); list = true; gap = false; }
      else if (list && (!gap || /^\s{2,}/.test(l))) gap = false;
      else if (open) open[1] = at + l.replace(/\s+$/, '').length;
      else if (block.test(l) || /^\s{4,}/.test(l)) { list = false; gap = false; }
      else { list = false; gap = false; open = [at + l.search(/\S/), at + l.replace(/\s+$/, '').length]; }
      at = next;
    });
    end();
    return out;
  };
  // one paragraph of a section's own text edited in place as its markdown, in a box that grows as it is typed; enter saves and shift enter breaks the line; when the paragraphs on the page and in the markdown do not line up, the whole section is edited instead
  md.editPara = function (chip, host, p) {
    var n = 0, total = 0;
    for (var x = chip.nextElementSibling; x && !x.matches(HEADS); x = x.nextElementSibling) if (x.matches('p')) { if (x === p) n = total; total++; }
    host.read(chip).then(function (text) {
      if (md.paras(text).length !== total) return md.editOwn(chip, host);
      inline(chip, host, p, p, ':not(*)', function (t) { return md.paras(t)[n]; }, { what: 'paragraph', multi: true, show: ui.mdUnwrap, text: text });
    }, function () {});
  };
  // the element holding a cell's or item's own text: a renderer's wrap around it, if it has one
  function wrapped(el, wraps) { return (wraps && el.querySelector(':scope > :is(' + wraps + ')')) || el; }
  // an element's inline text swapped for an editable box over its span of the section's markdown: enter saves through the host, escape or leaving it puts it back
  function inline(chip, host, el, inner, skip, find, o) {
    var kept = [].filter.call(inner.childNodes, function (c) { return !(c.nodeType === 1 && c.matches(skip)); });
    var show = o.show || String, keep = o.keep || String;
    (o.text != null ? Promise.resolve(o.text) : host.read(chip)).then(function (text) {
      var span = find(text);
      if (!span) return ui.toast('Could not find this ' + o.what + ' in the markdown', 'warning', 3000);
      var box = document.createElement('span'), busy = false;
      box.className = 'tkt-md-inline-edit' + (o.multi ? ' tkt-md-inline-multi' : '');
      box.contentEditable = 'plaintext-only';
      box.textContent = show(text.slice(span[0], span[1]));
      kept.forEach(function (c) { c.remove(); });
      inner.insertBefore(box, inner.firstChild && inner.firstChild.nodeType === 1 && inner.firstChild.matches('input') ? inner.firstChild.nextSibling : inner.firstChild);
      el.classList.add('tkt-md-inline-editing');
      function close() { if (!box.isConnected) return; box.replaceWith.apply(box, kept); el.classList.remove('tkt-md-inline-editing'); }
      box.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') { e.preventDefault(); close(); }
        if (e.key !== 'Enter' || busy || (o.multi && e.shiftKey)) return;
        e.preventDefault();
        var typed = o.multi ? box.textContent.replace(/\s+$/, '') : box.textContent.replace(/\s*\n\s*/g, ' ').trim();
        var want = keep(typed);
        if (typed === show(text.slice(span[0], span[1]))) return close();
        // the typed text shows at once, dimmed while it saves; a refused save puts back what was there
        busy = true;
        var shown = document.createElement('span');
        shown.className = 'tkt-md-saving';
        shown.style.whiteSpace = 'pre-wrap';
        shown.textContent = typed;
        box.replaceWith(shown);
        el.classList.remove('tkt-md-inline-editing');
        change(chip, host, function (now) { var s = find(now); return s && now.slice(0, s[0]) + want + now.slice(s[1]); }, 'Edit ' + o.what)
          .then(null, function () { if (shown.isConnected) shown.replaceWith.apply(shown, kept); });
      });
      box.addEventListener('blur', function () { if (!busy) close(); });
      box.focus();
      getSelection().selectAllChildren(box);
    }, function () {});
  }

  // a body's dtree: its sections by heading, the body hidden while it shows; the host saves a drop and a section's text, and may give each row its buttons
  md.outline = function (body, host, opts) {
    opts = opts || {};
    var layer = document.createElement('div'), hint = document.createElement('p'), root = md.tree(body), top = md.top(body);
    hint.className = 'tkt-dtree-hint';
    hint.textContent = root.children.length ? 'Structure: drag a section by its grip to move it, in or out of its parent; each drop saves.' : 'This body has no sections to move.';
    layer.className = 'tkt-dtree-layer';
    layer.append(hint);
    body.prepend(layer);
    body.classList.add('tkt-dtree-md');
    var off = ui.dtree(layer, root, Object.assign({
      lhs: host.acts ? function (node) { return host.acts(node); } : undefined,
      // a section's own content, edited in place as its markdown and saved when it loses focus
      body: function (node, resize) {
        var view = document.createElement('div'), box = document.createElement('div'), open = false;
        view.className = 'tkt-dtree-view';
        view.tabIndex = 0;
        view.title = 'Edit: Section';
        box.append(view);
        // the source is read as the box opens and after each save, so a click swaps at once
        var source = null;
        function load() { source = host.read(node); }
        function show() { view.replaceChildren(md.ownCopy(body, node.id)); resize(); }
        function edit() {
          if (open || !source) return;
          open = true;
          source.then(function (text) {
            ui.editor(view, text, {
              resize: resize,
              cancel: function () { open = false; },
              save: function (want) { return host.write(node, want).then(function () { open = false; load(); show(); }); }
            });
          }, function () { open = false; });
        }
        load();
        view.addEventListener('click', edit);
        view.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); edit(); } });
        show();
        return box;
      }
    }, { maxDepth: 7 - top }, opts, {
      onMove: function (parent, order, moved) {
        host.move({ parent: parent, order: order, moved: moved }).then(null, function () { off.reset(md.tree(body)); });
      }
    }));
    return function () {
      off();
      layer.remove();
      body.classList.remove('tkt-dtree-md');
    };
  };
})();
