// on the omnibus, the ticket view's State row shows its status, type, severity and subsystem, the ticket's tags and its found-in commit as one ticket chip, in place of the Subsystem, Tags and Found in rows
(function () {
  var FILES = document.currentScript ? document.currentScript.src.replace(/\/ticket\.js(\?.*)?$/, '') : '';
  // the shown ticket's id: from the urn a proxied page is marked with, else fossil's own address
  function pageCode() {
    var mark = document.querySelector('meta[name="tkt-urn"]'), m = mark && /^urn:tkt:ticket:([0-9a-f]+)/i.exec(mark.content);
    return m ? m[1].toLowerCase() : (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1];
  }
  // how many of a ticket's subtasks are still open
  function openSubtasks(rpc, short) {
    var q = "select count(*) as n from ticket where trim(coalesce(parent,'')) = '" + short + "' and status in ('Open','WIP')";
    return rpc.call('tkt.sql', { query: q }, { error: false }).then(function (rows) { return +(rows[0] && rows[0].n) || 0; }, function () { return 0; });
  }
  function rich() {
    var ui = window.tkt && window.tkt.ui;
    return ui && ui.rich ? ui.rich() : fetch(FILES + '/rich').then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { return !!j.rich; });
  }
  function chip() {
    var ui = window.tkt && window.tkt.ui;
    var row = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'State:'; })[0];
    if (!ui || !ui.ticket || !row || !row.cells[1] || row.classList.contains('tkt-chipped')) return;
    var v = row.cells[1], o = { mark: false, copy: true, filter: {} };
    // each part keeps the By State or By Tag link it had, as the chip's filter for that field
    function take(a, f) {
      var h = a.getAttribute('href'), i = h.indexOf('#' + f + '=');
      o.filter[f === 'tag' ? 'tags' : f] = h.slice(0, i + f.length + 2) + '{v}';
      return decodeURIComponent(h.slice(i + f.length + 2).replace(/\+/g, ' '));
    }
    [].forEach.call(v.querySelectorAll('a[href*="#"]'), function (a) {
      var m = a.getAttribute('href').match(/#(status|severity|type)=/); if (m) o[m[1]] = take(a, m[1]);
    });
    if (!o.status && !o.severity) return;
    var head = document.getElementById('rsrc-title');
    if (head && /^closed$/i.test(o.status || '')) head.classList.add('tkt-ticket-closed');
    var sub = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Subsystem:'; })[0];
    var sa = sub && sub.cells[1] && sub.cells[1].querySelector('a[href*="#subsystem="]');
    if (sa) { o.subsystem = take(sa, 'subsystem'); sub.hidden = true; }
    var res = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Resolution:'; })[0];
    if (res && res.cells[1]) { o.resolution = res.cells[1].textContent.trim(); res.hidden = true; }
    var found = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Found in:'; })[0];
    var fh = found && found.cells[1] && found.cells[1].querySelector('.tkt-copy');
    if (fh) { o.foundin = fh.dataset.id; found.hidden = true; }
    var tags = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Tags:'; })[0];
    if (tags && tags.cells[1]) {
      o.tags = [].map.call(tags.cells[1].querySelectorAll('a[href*="#tag="]'), function (a) { return take(a, 'tag'); });
      tags.hidden = true;
    }
    var blk = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Blocked by:'; })[0];
    if (blk && blk.cells[1]) o.blocked = [].filter.call(blk.cells[1].querySelectorAll('[data-tkt-id]'), function (d) {
      var m = d.querySelector('.tkt-mark');
      return !(m && /closed|fixed|resolved/i.test(m.getAttribute('aria-label') || ''));
    }).map(function (d) {
      var t = d.querySelector('.tkt-tktitle');
      return { id: d.getAttribute('data-tkt-id'), title: t ? t.textContent.trim() : '' };
    });
    row.classList.add('tkt-chipped');
    var code = pageCode();
    // the chip leads with its copy button and the ticket's id, and takes the Ticket row; the State row then hides
    var idRow = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Ticket:'; })[0];
    var full = idRow && idRow.cells[1] && (idRow.cells[1].textContent.match(/[0-9a-f]{10,40}/i) || [])[0];
    if (full || code) o.id = full || code;
    // fossil pages carry a base href, so the jump to the comments spells out this page's path
    var cm = document.querySelectorAll('.tkt-card-comment');
    o.comments = { count: cm.length, href: cm.length ? location.pathname + location.search + '#' + cm[0].id : '' };    // the chip's close mark saves through the jsonrpc plugin and reloads; without it, it opens the edit page set to close
    o.close = function (id) {
      var rpc = window.tkt.rpc, short = id.slice(0, 10);
      if (rpc) return openSubtasks(rpc, short).then(function (n) {
        // it asks first, and a ticket with open subtasks offers to close them with it
        var open = n ? ' It has ' + n + ' open subtask' + (n === 1 ? '' : 's') + '.' : '';
        return ui.dialog({ label: 'Close Ticket', text: 'Close ' + short + '?' + open, go: 'Close',
          fields: n ? { cascade: { label: 'Close ' + (n === 1 ? 'it' : 'all ' + n) + ' too', type: 'checkbox' } } : {} });
      }).then(function (said) {
        if (!said) throw new Error('not closed');
        var done = short + ' is now Closed' + (said.cascade ? ', with its subtasks' : '');
        return rpc.call('tkt.close', { id: id, cascade: !!said.cascade }, { success: done, error: 'Could not close ' + short });
      }).then(function () { ui.pageWritten(); });
      location.href = new tkt.urn.Urn('ticket', id, 'edit').href() + '?status=Closed&resolution=Fixed';
    };
    // on a closed ticket the mark deletes it, shunned for good by its urn's delete action, and the page moves on to the ticket list
    o.remove = function (id) {
      var rpc = window.tkt.rpc, short = id.slice(0, 10);
      if (!rpc) return Promise.reject(new Error('no jsonrpc'));
      var urn = String(new tkt.urn.Urn('ticket', short, null, { tool: 'self:delete' }));
      var ask = { label: 'Delete Ticket', text: 'Delete ' + short + '?', warn: 'It is shunned: removed for good, and it cannot be brought back.', go: 'Delete', danger: true };
      return ui.dialog(ask).then(function (said) {
        if (!said) throw new Error('not deleted');
        return rpc.call('ui.run', { urn: urn }, { error: 'Could not delete ' + short });
      }).then(function (r) {
        location.replace((tkt.urn.site || '') + r.list);
      });
    };
    // a chip made again, after its rows were drawn again, keeps the marks the one before it held
    o.marks = document.querySelector('.tkt-card-metadata .tkt-marks-views') || Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-views' });
    o.jobMarks = document.querySelector('.tkt-card-metadata .tkt-marks-jobs') || Object.assign(document.createElement('span'), { className: 'tkt-rsrc-indicators tkt-marks-jobs' });
    var chip = ui.ticket(o);
    // in the Metadata card's label, after its name, when the card has one; the rows it replaces then hide
    var label = row.closest('.tkt-card') && row.closest('.tkt-card').querySelector(':scope > .tkt-card-label');
    if (label && idRow) {
      var meta = document.createElement('span');
      meta.className = 'tkt-card-meta tkt-card-chip';
      meta.append(': ', chip);
      ui.cardBar(label).handle.append(meta);
      idRow.hidden = row.hidden = true;
      var body = row.closest('.tkt-card-body');
      if (body && !body.querySelector('nav.tkt-toc, .tkt-subcard') && ![].some.call(body.querySelectorAll('table.label-value tr'), function (r) { return !r.hidden; })) body.hidden = true;
    } else if (idRow && idRow.cells[1]) {
      idRow.cells[1].replaceChildren(chip);
      row.hidden = true;
    } else v.replaceChildren(chip);
    // with the jsonrpc plugin each part edits its field on click; without it, each stays a link to its filter
    if (!code || !ui.ticketFields) return;
    var fields = ['status', 'type', 'severity', 'subsystem'];
    ui.ticketFields(code, fields).then(function (got) {
      var rpc = window.tkt.rpc, short = code.slice(0, 10);
      o.edit = {};
      fields.forEach(function (f) {
        if (!got.choices[f].length) return;
        o[f] = got.row[f] || '';
        o.edit[f] = { choices: got.choices[f], save: function (want) {
          var set = { id: code };
          set[f] = want;
          return rpc.call('tkt.set', set, { success: short + ' ' + f + ' is now ' + want, error: 'Could not set ' + f });
        } };
      });
      o.tags = (got.row.tags || '').split(/\s+/).filter(Boolean);
      o.edit.tags = { save: function (want) {
        return rpc.call('tkt.tag', { id: code, tags: want }, { success: short + ' tags saved', error: 'Could not set tags' }).then(function (r) { return r.tags || want; });
      } };
      var next = ui.ticket(o);
      chip.replaceWith(next);
    }, function () {});
  }
  // with the jsonrpc plugin the Description card gets a pencil that edits it in place, the text drawn again once saved
  function pencil() {
    var ui = window.tkt && window.tkt.ui, code = pageCode();
    var card = document.querySelector('.tkt-card-rsrc'), ctl = card && card.querySelector(':scope > .tkt-card-label .tkt-bar-frhs');
    if (!ui || !ui.editDescription || !window.tkt.rpc || !code || !ctl || ctl.querySelector('.tkt-card-edit')) return;
    var a = ui.iconButton('pencil', 'Edit Description');
    a.classList.add('tkt-card-edit');
    a.removeAttribute('title');
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var body = card.querySelector(':scope > .tkt-card-body');
      if (card.classList.contains('tkt-collapsed')) card.querySelector('.tkt-fold').click();
      ui.editDescription(code, body, function () { ui.pageWritten(); });
    });
    ctl.prepend(a);
  }
  // the subtitle as the ticket's urn, by its short id
  function urn() {
    var code = pageCode(), ref = window.tkt && window.tkt.ref;
    if (code && ref && ref.subtitle) ref.subtitle('urn:tkt:ticket:' + code.slice(0, 10));
    // the Ticket Body card's label is the ref that reads the body: the same urn, dereferenced
    var card = document.querySelector('.tkt-card-rsrc'), label = card && card.querySelector(':scope > .tkt-card-label > .tkt-bar-handle');
    var name = label && [].find.call(label.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); });
    if (!name || label.querySelector(':scope > .tkt-rsrc-indicators')) return;
    var marks = document.createElement('span');
    marks.className = 'tkt-rsrc-indicators';
    name.after(marks);
    if (!code || !ref || !ref.chip) return;
    name.replaceWith(window.tkt.ui.cardName('Body', ref.chip('urn:tkt:ticket:' + code.slice(0, 10), null, { clip: true, dereference: true })));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', urn); else urn();
  // after load, since the jsonrpc plugin's script comes after this one
  function late() { pencil(); }
  if (document.readyState === 'complete') late(); else window.addEventListener('load', late);
  rich().then(function (on) {
    if (!on) return;
    // the Metadata rows drawn again get their chip made again, in place of the one before
    document.addEventListener('tkt-redrawn', function (e) {
      var old = document.querySelector('.tkt-card-metadata > .tkt-card-label .tkt-card-chip');
      if (!e.target.matches('table.label-value')) return;
      chip();
      if (old) old.remove();
    });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chip); else chip();
  }).catch(function () {});
})();
