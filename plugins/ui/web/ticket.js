// on the omnibus, the ticket view's State row shows its status, type, severity and subsystem, the ticket's tags and its found-in commit as one ticket chip, in place of the Subsystem, Tags and Found in rows
(function () {
  var FILES = document.currentScript ? document.currentScript.src.replace(/\/ticket\.js(\?.*)?$/, '') : '';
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
    var sub = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Subsystem:'; })[0];
    var sa = sub && sub.cells[1] && sub.cells[1].querySelector('a[href*="#subsystem="]');
    if (sa) { o.subsystem = take(sa, 'subsystem'); sub.hidden = true; }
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
    var code = (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1];
    // the chip leads with its copy button and the ticket's id, and takes the Ticket row; the State row then hides
    var idRow = [].filter.call(document.querySelectorAll('table.label-value tr'), function (r) { return r.cells[0] && r.cells[0].textContent.trim() === 'Ticket:'; })[0];
    var full = idRow && idRow.cells[1] && (idRow.cells[1].textContent.match(/[0-9a-f]{10,40}/i) || [])[0];
    if (full || code) o.id = full || code;
    var chip = ui.ticket(o);
    // in the Details card's label, after its name, when the card has one; the rows it replaces then hide
    var label = row.closest('.tkt-card') && row.closest('.tkt-card').querySelector(':scope > .tkt-card-label');
    if (label && idRow) {
      var meta = document.createElement('span');
      meta.className = 'tkt-card-meta tkt-card-chip';
      meta.append(': ', chip);
      var ctl = label.querySelector(':scope > .tkt-card-ctl');
      if (ctl) label.insertBefore(meta, ctl); else label.append(meta);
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
  // with the jsonrpc plugin the Description card gets a pencil that edits it in place, the page reloading once saved
  function pencil() {
    var ui = window.tkt && window.tkt.ui, code = (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1];
    var card = document.querySelector('.tkt-card-desc'), ctl = card && card.querySelector(':scope > .tkt-card-label > .tkt-card-ctl');
    if (!ui || !ui.editDescription || !window.tkt.rpc || !code || !ctl || ctl.querySelector('.tkt-card-edit')) return;
    var a = ui.iconButton('pencil', 'Edit description');
    a.classList.add('tkt-card-edit');
    a.removeAttribute('title');
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var body = card.querySelector(':scope > .tkt-card-body');
      if (card.classList.contains('tkt-collapsed')) card.querySelector('.tkt-fold').click();
      ui.editDescription(code, body, function () { location.reload(); });
    });
    ctl.prepend(a);
  }
  // with the jsonrpc plugin each Comment card gets a button that shuns its comment, once asked; the card goes when it is done
  function shuns() {
    var ui = window.tkt && window.tkt.ui, rpc = window.tkt && window.tkt.rpc, code = (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1];
    var cards = document.querySelectorAll('.tkt-card-comment');
    if (!ui || !ui.iconButton || !rpc || !code || !cards.length) return;
    rpc.call('ui.comments', { ticket: code }).then(function (rows) {
      if (!rows || rows.length !== cards.length) return;
      [].forEach.call(cards, function (card, i) {
        var ctl = card.querySelector(':scope > .tkt-card-label > .tkt-card-ctl'), ago = card.querySelector('.tkt-ago');
        // the cards and the rows are both oldest first, and a card whose time is not its row's is left alone
        if (!ctl || ctl.querySelector('.tkt-card-shun') || !ago || ago.dataset.utc !== rows[i].time) return;
        var a = ui.iconButton('trash', 'Delete Comment');
        a.classList.add('tkt-card-shun');
        a.addEventListener('click', function (e) {
          e.preventDefault();
          if (!confirm('Shun this comment? It is removed for good and cannot be brought back.')) return;
          rpc.call('ui.shun', { ticket: code, comment: rows[i].hash }, { success: 'Comment shunned', error: 'Could not shun the comment' })
            .then(function () { card.remove(); }, function () {});
        });
        ctl.prepend(a);
      });
    }, function () {});
  }
  // the subtitle as the ticket's urn, by its short id
  function urn() {
    var code = (location.pathname.match(/\/tktview\/([0-9a-f]+)/) || [])[1], ref = window.tkt && window.tkt.ref;
    if (code && ref && ref.subtitle) ref.subtitle('urn:tkt:ticket:' + code.slice(0, 10));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', urn); else urn();
  // after load, since the jsonrpc plugin's script comes after this one
  function late() { pencil(); shuns(); }
  if (document.readyState === 'complete') late(); else window.addEventListener('load', late);
  rich().then(function (on) {
    if (!on) return;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chip); else chip();
  }).catch(function () {});
})();
