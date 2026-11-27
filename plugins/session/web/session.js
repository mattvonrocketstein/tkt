// the session for this page: a ticket's or wiki page's channel through its chat action, a file's or kanban board's channel, else the irc page
(function () {
  'use strict';
  var me = document.currentScript, APP = me ? new URL(me.src, location.href).pathname.replace(/\/[^/]*$/, '') : '';
  var IRC = APP, UI = APP.replace(/\/session$/, '/ui');
  window.tkt = window.tkt || {};
  var session = window.tkt.session = window.tkt.session || {};

  // a source's channel in a card on this page, set up once gamja has joined it, with an optional first line said as the user
  session.chat = function (of, say) {
    var ui = window.tktUi, rpc = window.tktRpc;
    if (!ui || !rpc) { location.href = IRC; return; }
    return rpc.call('session.channel', Object.assign({ seed: false }, of)).then(function (found) {
      var card = ui.frameCard(found.channel, found.url, { key: 'irc-chat', ready: 'message' }), frame = card.querySelector('iframe');
      frame.dataset.init = found.channel;
      if (say) { frame.dataset.say = say; frame.dataset.agents = found.agents.join(','); }
      if (!window.tktIrcTyping) document.head.appendChild(Object.assign(document.createElement('script'), { src: UI + '/typing.js' }));
      if (!window.tktIrcFrame) { var s = document.createElement('script'); s.src = UI + '/frame.js'; s.dataset.css = UI + '/gamja.css'; document.head.appendChild(s); }
      if (ui.toast) ui.toast('inviting ' + (found.agents.join(', ') || 'no agents') + ' to ' + found.channel + ' once you have joined', 'success');
      return card;
    }, function (e) { if (ui.toast) ui.toast('session channel failed: ' + (e && (e.data || e.message) || e), 'danger'); });
  };

  // a section of a ticket or wiki page: that page's channel, where the user names the section's anchor
  session.improveSection = function (of, slug) { return session.chat(of, 'hello world: #' + slug); };

  // the ticket this page shows, by the id its address gives; empty on any other page
  function ticketId() {
    var m = location.pathname.match(/\/tktview\/([0-9a-fA-F]+)/);
    return m ? m[1] : /\/tktview$/.test(location.pathname) ? new URLSearchParams(location.search).get('name') || '' : '';
  }

  session.open = function () {
    if (ticketId()) return session.chat({ kind: 'ticket', id: ticketId() });
    var form = document.querySelector('form[data-action-name="session-wiki-chat"]');
    if (form) { form.requestSubmit(); return; }
    // a file's page: its subtitle chip's chat icon shown, and its channel opened
    var chip = document.querySelector('.tkt-ref-chip-subtitle:not(.tkt-ref-chip-missing) > button.tkt-ref-chat');
    if (chip) { if (window.tkt.ref && window.tkt.ref.chatToggle) window.tkt.ref.chatToggle(true); chip.click(); return; }
    var el = document.querySelector('.tkt-kanban[data-board]'), m = location.pathname.match(/\/ext\/tkt\/plugin\/kanban\/([^/]+)$/);
    var board = el ? el.getAttribute('data-board') : m && m[1] !== 'boards' ? decodeURIComponent(m[1]) : '';
    // a spa has no room for a channel's card under its own, so there the irc page opens on the board's channel
    if (board && !document.documentElement.hasAttribute('data-tkt-spa')) return session.chat({ kind: 'kanban', id: board });
    location.href = board ? boardHref(board) : IRC;
  };

  // the irc page's address for a board's own channel
  function boardHref(board) { return IRC + '/kanban/' + encodeURIComponent(board); }

  // a kanban board's submenu leads to the board's channel; kanban calls this again after swapping in another board
  session.boardLink = function () {
    var ui = window.tktUi, el = document.querySelector('.tkt-kanban[data-board]');
    if (!ui || !ui.submenu || !el) return;
    var href = boardHref(el.getAttribute('data-board')), a = ui.submenu().querySelector('a.tkt-irc-board');
    if (a) { a.href = href; return; }
    ui.submenu({ rhs: [{ className: 'tkt-irc-board', icon: 'hash', label: 'Session', href: href, title: "This board's session" }] });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', session.boardLink); else session.boardLink();

  // a ticket's chat among its title's jump icons, once the skin has made its own
  function chatJump() {
    var tt = document.getElementById('ticket-title'), id = ticketId();
    if (!tt || !id || tt.querySelector('.tkt-jump-chat')) return;
    var box = tt.querySelector('.tkt-jumps');
    if (!box) { box = document.createElement('small'); box.className = 'tkt-jumps'; tt.append(box); }
    var sep = document.createElement('span'), a = document.createElement('a');
    sep.className = 'tkt-jump-sep';
    sep.textContent = '|';
    a.className = 'tkt-jump-chat';
    a.href = IRC + '/ticket/' + encodeURIComponent(id);
    a.setAttribute('aria-label', 'Chat');
    a.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
      + 'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
      + '<path d="M21 14l-3 -3h-7a1 1 0 0 1 -1 -1v-6a1 1 0 0 1 1 -1h9a1 1 0 0 1 1 1v10"/>'
      + '<path d="M14 15v2a1 1 0 0 1 -1 1h-7l-3 3v-10a1 1 0 0 1 1 -1h2"/></svg>';
    a.addEventListener('click', function (e) {
      if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      session.chat({ kind: 'ticket', id: id });
    });
    box.append(sep, a);
  }
  if (document.readyState === 'complete') chatJump(); else window.addEventListener('load', chatJump);
})();
