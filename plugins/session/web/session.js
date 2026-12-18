// the session for this page: a ticket's or wiki page's channel through its chat action, a file's or kanban board's channel, else the irc page
(function () {
  'use strict';
  var me = document.currentScript, APP = me ? new URL(me.src, location.href).pathname.replace(/\/[^/]*$/, '') : '';
  var IRC = APP, UI = APP.replace(/\/session$/, '/ui');
  window.tkt = window.tkt || {};
  var session = window.tkt.session = window.tkt.session || {};

  // a source's urn, as given or made of its kind and id, a ticket's by its short id; empty for a source with neither
  function sourceUrn(of) {
    var id = of.kind === 'mcp' && of.primitive ? of.primitive + ':' + of.name : of.kind === 'ticket' ? String(of.id || '').slice(0, 10) : of.id;
    if (of.urn) return String(of.urn);
    if (!of.kind || !id) return '';
    return window.tkt.urn ? String(new window.tkt.urn.Urn(of.kind, String(id))) : 'urn:tkt:' + of.kind + ':' + id;
  }

  // on a spa page the session's card goes beside the view's own, splitting it; else none
  function spaSplit() {
    var view = document.documentElement.hasAttribute('data-tkt-spa') && document.querySelector('.tkt-spa');
    if (!view) return undefined;
    view.classList.add('tkt-spa-split');
    return view;
  }

  // a source's channel in a card on this page, set up once gamja has joined it, with an optional first line said as the user
  session.chat = function (of, say) {
    var ui = window.tktUi, rpc = window.tktRpc, urn = sourceUrn(of);
    if (!ui || !rpc) { location.href = IRC; return; }
    var into = spaSplit();
    // the card opens at once, its loader showing and its label naming the source, and the channel's frame replaces it once the server names the channel
    var held = ui.frameCard(urn ? 'Starting session for: ' + urn : 'Starting session…', 'about:blank', { key: 'irc-chat', ready: 'message', into: into });
    held.querySelector('.tkt-card-label').classList.add('tkt-lamp');
    return rpc.call('session.channel', Object.assign({ seed: false }, of)).then(function (found) {
      var card = ui.frameCard(found.channel, found.url, { key: 'irc-chat', ready: 'message', into: into }), frame = card.querySelector('iframe');
      var shut = ui.iconButton('x', 'Close this session');
      shut.addEventListener('click', function () {
        card.remove();
        if (into) into.classList.remove('tkt-spa-split');
      });
      ui.cardBar(card.querySelector('.tkt-card-label')).put('frhs', shut);
      frame.dataset.init = found.channel;
      if (say) { frame.dataset.say = say; frame.dataset.agents = found.agents.join(','); }
      // a line said to the tkt account's bot waits for the account to be in the channel too
      if (say && found.account && new RegExp('(^|@)' + found.account + '\\b', 'i').test(say)) frame.dataset.agents += ',' + found.account;
      if (!window.tktIrcFrame) { var s = document.createElement('script'); s.src = UI + '/frame.js'; s.dataset.css = UI + '/gamja.css'; document.head.appendChild(s); }
      if (ui.toast) ui.toast('inviting ' + (found.agents.join(', ') || 'no agents') + ' to ' + found.channel + ' once you have joined', 'success');
      return card;
    }, function (e) { if (held.isConnected) held.remove(); if (ui.toast) ui.toast('session channel failed: ' + (e && (e.data || e.message) || e), 'danger'); });
  };

  // a bot run on what a urn names, a resource, a section or a comment, with a prompt's urn when given: a draft asks it in the channel, else its reply goes to the sink and the page draws it
  session.bot = function (at, bot, label, sink, method, prompt, request) {
    if (sink === 'draft') return session.chat({ urn: at }, '@' + bot + (prompt ? ' !' + prompt : '') + ' ' + at + (request ? ' ' + request : ''));
    var ui = window.tktUi, con = ui && ui.console && ui.console.toast;
    // no ceiling: a run ends on its own, by its answer or its agent's timeout, and its outcome is what the toast shows
    var t = con ? con(null, { label: label, key: 'bot-' + bot + '-' + at, on: at, target: prompt || undefined, ceiling: 0 }, 6000) : null;
    var toast = function (m, v) { if (t) t.say(m); else if (ui && ui.toast) ui.toast(label + ': ' + m, v); };
    toast(bot + ' is working on ' + at + '…', 'info');
    // the job record names the run's job, for the head chip and the permalink; the asking record the agent and model the bot runs
    var asking = function (line) {
      var m = t && t.known && /session\.bot_note: (job|asking)/.exec(line);
      if (!m) return;
      try {
        var d = JSON.parse(line.slice(line.indexOf('{')));
        t.known(m[1] === 'job' ? { id: d.job, action: d.bot } : { agent: d.agent || d.tool, model: d.model });
      } catch (e) { /* no data */ }
    };
    var rpc = window.tktRpc, heard = function (line) { asking(line); if (t) t.say(line); }, p = { urn: at, bot: bot, sink: sink || 'note' };
    if (prompt) p.prompt = prompt;
    if (request) p.request = request;
    method = method || 'session.bot_note';
    var asked = rpc.stream ? rpc.stream(method, p, heard, { error: false }) : rpc.call(method, p, { error: false });
    return asked.then(function (r) {
      toast(r && r.job ? 'done; its reply is in job ' + r.job : 'placed in ' + at + (r && r.anchor ? ' at ' + r.anchor : ''), 'success');
      if (t && r && r.job && t.known) t.known({ id: r.job, state: 'exit 0' });
      if (t) t.end(true);
      // a job wrote what it chose, so the sections it changed are flashed and the first brought into view
      if (ui && ui.pageWritten) ui.pageWritten(r && (r.job ? r.anchors : r.anchor)); else location.reload();
    }, function (e) {
      toast('failed on ' + at + ': ' + (e && (e.data || e.message) || e), 'danger');
      if (t && t.known) t.known({ state: 'exit 1' });
      if (t) t.end(false, true);
    });
  };

  // the page's own Chat, as a ticket, wiki page or board has; a file's page its subtitle chip's chat; elsewhere the irc page
  session.open = function () {
    var chat = document.querySelector(':is(.tkt-mainmenu-action, .tkt-submenu-action).tkt-urn-action-chat');
    if (chat) { chat.click(); return; }
    var chip = document.querySelector('.tkt-ref-chip-subtitle:not(.tkt-ref-chip-missing) > button.tkt-ref-chat');
    if (chip) { if (window.tkt.ref && window.tkt.ref.chatToggle) window.tkt.ref.chatToggle(true); chip.click(); return; }
    location.href = IRC;
  };

  // the main menu's session zone, beside the topology chip: a urn chip dropped on it opens that urn's session, a click the page's own
  function zone() {
    var ui = window.tktUi, lhs = document.querySelector('header .mainmenu ul.mainmenu-lhs');
    if (!ui || !ui.urnDrop || !ui.iconButton || !lhs) return;
    if (lhs.querySelector(':scope > li.tkt-sessionli')) return;
    var li = document.createElement('li'), b = ui.iconButton('section-sign-bold', 'Session');
    b.replaceChildren(ui.icon('section-sign-bold', { color: 'currentColor', glow: 'bright hover', shade: 'pencil' }));
    li.className = 'tkt-mainmenu-urn-action tkt-sessionli';
    b.classList.add('tkt-mainmenu-action');
    b.addEventListener('click', function (e) { e.preventDefault(); session.open(); });
    li.append(b);
    lhs.append(li);
    ui.urnDrop(li, function (urn) { session.chat({ urn: urn }); });
  }
  // the main menu's left is built after the page, and may be built again, so the zone goes in whenever it is there without one
  function watch() {
    var header = document.querySelector('header');
    zone();
    if (header && window.MutationObserver) new MutationObserver(zone).observe(header, { childList: true, subtree: true });
    window.addEventListener('load', zone, { once: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
})();
