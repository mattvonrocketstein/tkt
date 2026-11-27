// on the omnibus, a report's status, type, severity and subsystem cells each show a one-field ticket chip, and its rows preview and chat buttons
(function () {
  var FILES = document.currentScript ? document.currentScript.src.replace(/\/report\.js(\?.*)?$/, '') : '';
  function rich() {
    var ui = window.tkt && window.tkt.ui;
    return ui && ui.rich ? ui.rich() : fetch(FILES + '/rich').then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { return !!j.rich; });
  }
  function chips() {
    var t = document.querySelector('.tkt-card-report table.report'), ui = window.tkt && window.tkt.ui;
    if (t && t.classList.contains('tkt-chipped')) return true;
    if (!t || !t.tHead || !t.tBodies.length || !ui || !ui.ticket) return false;
    t.classList.add('tkt-chipped');
    ['status', 'type', 'severity', 'subsystem'].forEach(function (f) {
      var i = heads(t).indexOf(f); if (i < 0) return;
      [].forEach.call(t.tBodies[0].rows, function (r) {
        var c = r.cells[i], a = c && (c.querySelector('a.tkt-facet') || c), v = c && c.textContent.trim(); if (!v) return;
        var o = { mark: false, label: ['status'] }; o[f] = v;
        var chip = ui.ticket(o);
        // sorting and the facet filter read the cell's text, so the value stays its only text
        if (chip.textContent !== v) { var k = document.createElement('span'); k.hidden = true; k.textContent = v; a.replaceChildren(k, chip); }
        else a.replaceChildren(chip);
      });
    });
    blockers(t);
    previews(t);
    return true;
  }
  // a cell's loose marks, its subtask mark and its blocked one, gathered into one tkt-mark container, blocked last
  function groupMarks(cell) {
    var loose = [].filter.call(cell.children, function (el) { return el.matches('span.tkt-mark:not(.tkt-marks)'); });
    var box = cell.querySelector(':scope > .tkt-marks');
    if (!loose.length || (!box && loose.length < 2)) return;
    if (!box) {
      box = document.createElement('span');
      box.className = 'tkt-mark tkt-marks';
      cell.insertBefore(box, loose[0]);
    }
    loose.forEach(function (m) { box.append(m); });
    [].slice.call(box.children).filter(function (m) { return m.classList.contains('tkt-blocked'); }).forEach(function (m) { box.append(m); });
  }
  // the skin's subtask marks and these blocked marks land in either order, so each new one regroups its cell
  function watchMarks(t, hi) {
    new MutationObserver(function (records) {
      records.forEach(function (r) {
        r.addedNodes.forEach(function (n) {
          var cell = n.nodeType === 1 && n.matches('span.tkt-mark') && n.parentElement;
          if (cell && cell.cellIndex === hi) groupMarks(cell);
        });
      });
    }).observe(t.tBodies[0], { childList: true, subtree: true });
  }

  // with the jsonrpc plugin, a row with open blockers gets a red mark just before its ticket id
  function blockers(t) {
    var ui = window.tkt.ui, rpc = window.tkt.rpc, hs = heads(t), hi = hs.indexOf('#') >= 0 ? hs.indexOf('#') : hs.indexOf('ticket');
    if (!rpc || !ui.blockedMark || hi < 0) return;
    ui.tickets();
    var rows = {};
    [].forEach.call(t.tBodies[0].rows, function (r) {
      var id = (r.getAttribute('data-tkt-id') || '').slice(0, 10);
      if (/^[0-9a-f]{10}$/.test(id)) (rows[id] = rows[id] || []).push(r);
    });
    var ids = Object.keys(rows); if (!ids.length) return;
    watchMarks(t, hi);
    var q = "select substr(t.tkt_uuid,1,10) as id, substr(b.tkt_uuid,1,10) as bid, b.title as title from ticket t join ticket b" +
      " on ' ' || coalesce(t.blockers,'') || ' ' like '% ' || substr(b.tkt_uuid,1,10) || ' %'" +
      " where b.status <> 'Closed' and substr(t.tkt_uuid,1,10) in ('" + ids.join("','") + "')";
    rpc.call('tkt.sql', { query: q }).then(function (out) {
      var by = {};
      [].concat(out || []).forEach(function (x) { (by[x.id] = by[x.id] || []).push({ id: x.bid, title: x.title }); });
      Object.keys(by).forEach(function (id) {
        (rows[id] || []).forEach(function (r) {
          var c = r.cells[hi], a = c && c.querySelector('a[href*="tktview/"]'), m = ui.blockedMark(by[id]);
          if (!a || !m) return;
          c.style.whiteSpace = 'nowrap';
          a.parentNode.insertBefore(m, a);
          if (a.parentNode === c) groupMarks(c);
        });
      });
    }, function () {});
  }
  // the skin moves the report into its card on its own schedule, so the chips wait for the card, holding the page hidden meanwhile
  function whenCarded() {
    if (chips()) return;
    var ui = window.tkt && window.tkt.ui, done = ui && ui.richHold ? ui.richHold() : function () {};
    var watch = new MutationObserver(function () { if (chips()) stop(); }), timer = setTimeout(stop, 3000);
    function stop() { watch.disconnect(); clearTimeout(timer); done(); }
    watch.observe(document.body, { childList: true, subtree: true });
  }
  // the row tools column gets a label, and each row a magnifier ahead of its edit icon that opens the ticket preview
  function previews(t) {
    var ui = window.tkt.ui, h = t.tHead.rows[0].cells[t.tHead.rows[0].cells.length - 1];
    if (!ui.ticketPreview || !t.querySelector('tbody a.tkt-rowedit[href*="tktedit/"]')) return;
    if (h && !h.textContent.trim()) h.textContent = 'Actions';
    [].forEach.call(t.querySelectorAll('tbody a.tkt-rowedit[href*="tktedit/"]'), function (edit) {
      var id = (edit.getAttribute('href').match(/tktedit\/([0-9a-f]+)/) || [])[1], svg = edit.querySelector('svg'); if (!id || !svg) return;
      var a = document.createElement('a'), icon = svg.cloneNode(false);
      a.href = '#';
      a.className = 'tkt-rowedit tkt-rowpreview';
      a.title = 'Preview this ticket';
      a.setAttribute('aria-label', a.title);
      icon.innerHTML = '<path d="M10 10m-7 0a7 7 0 1 0 14 0a7 7 0 1 0 -14 0"/><path d="M21 21l-6 -6"/>';
      a.append(icon);
      a.addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        var r = edit.closest('tr'), cell = function (k) { var i = heads(t).indexOf(k); return i >= 0 && r.cells[i] ? r.cells[i].textContent.trim() : ''; };
        ui.ticketPreview({ id: id, title: cell('title'), tags: cell('tags'), severity: cell('severity'), status: cell('status'),
          onClose: function (changed) { if (changed) location.reload(); } });
      });
      edit.parentNode.insertBefore(a, edit);
    });
    chats(t);
  }
  // with the irc plugin, each row also gets a chat icon that opens the irc page on only the ticket's channel
  function chats(t) {
    var irc = FILES.replace(/\/ui$/, '/session');
    fetch(irc, { method: 'HEAD', credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) return;
      [].forEach.call(t.querySelectorAll('tbody a.tkt-rowpreview'), function (p) {
        var edit = p.nextElementSibling, id = (edit.getAttribute('href').match(/tktedit\/([0-9a-f]+)/) || [])[1];
        var a = document.createElement('a'), icon = p.querySelector('svg').cloneNode(false);
        a.href = irc + '/t-' + id.slice(0, 10);
        a.className = 'tkt-rowedit tkt-rowchat';
        a.title = 'Chat about this ticket';
        a.setAttribute('aria-label', a.title);
        icon.innerHTML = '<path d="M3 20l1.3 -3.9c-2.324 -3.437 -1.426 -7.872 2.1 -10.374c3.526 -2.501 8.59 -2.296 11.845 .48c3.255 2.777 3.695 7.266 1.029 10.501c-2.666 3.235 -7.615 4.215 -11.574 2.293l-4.7 1"/>';
        a.append(icon);
        p.parentNode.insertBefore(a, p);
      });
    }, function () {});
  }
  function heads(t) { return [].map.call(t.tHead.rows[0].cells, function (h) { return h.textContent.trim().toLowerCase(); }); }
  rich().then(function (on) {
    if (!on) return;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', whenCarded); else whenCarded();
  }).catch(function () {});
})();
