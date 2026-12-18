// ui.js's service, plugin, agent, comment, markdown and resource chips, loaded after it; what it shares with the other ui files goes through tkt.ui._
(function () {
  'use strict';
  var ui = window.tktUi, _ = ui._;
  var FILES = _.FILES;
  var HOME = _.HOME;
  function cardMenuFold() { return _.cardMenuFold.apply(this, arguments); }
  function lineageMarks() { return _.lineageMarks.apply(this, arguments); }
  function sectionImprover() { return _.sectionImprover.apply(this, arguments); }
  function templateLamp() { return _.templateLamp.apply(this, arguments); }
  // a service's state as a colored dot, its tooltip saying what the state means
  var STATES = { up: 'State: up, the service is running', down: 'State: down, the service is enabled but not running',
    off: 'State: off, the service is disabled and not running' };
  ui.serviceDot = function (state) {
    var s = document.createElement('span'), tip = STATES[state] || 'State: ' + state;
    s.className = 'tkt-service-dot tkt-service-' + state;
    s.setAttribute('role', 'img');
    s.setAttribute('aria-label', tip);
    s.title = tip;
    return s;
  };
  // whether a service is enabled, as a fixed check or cross
  ui.serviceMark = function (on) {
    var s = document.createElement('span'), tip = on ? 'Enabled in the config' : 'Disabled in the config';
    s.className = 'tkt-service-mark tkt-service-mark-' + (on ? 'on' : 'off');
    s.setAttribute('role', 'img');
    s.setAttribute('aria-label', tip);
    s.title = tip;
    return s;
  };
  // a slot a page can keep current, holding the value it shows
  function slot(cls, key, child) {
    var s = document.createElement('span');
    s.className = cls;
    s.setAttribute('data-v', key);
    if (child) s.append(child);
    return s;
  }
  // a chip's two sides: what it is on the left, its marks and buttons on the right, so chips widened to match line up alike
  function sides(el, lhs, rhs) {
    var l = document.createElement('span'), r = document.createElement('span');
    l.className = 'tkt-wgt-lhs';
    r.className = 'tkt-wgt-rhs';
    l.append.apply(l, lhs);
    r.append.apply(r, rhs);
    el.replaceChildren(l);
    if (rhs.length) el.append(r);
    return el;
  }

  // a wiki page's address: the wiki plugin's page for it, which serves fossil's in its place
  function wikiHref(home, name) {
    var base = home + '/ext/tkt/plugin/wiki/', n = String(name);
    return /^[A-Za-z0-9_~][A-Za-z0-9_.~-]*(\/[A-Za-z0-9_~][A-Za-z0-9_.~-]*)*$/.test(n) ? base + n : base + '?id=' + encodeURIComponent(n);
  }
  ui.wikiHref = wikiHref;
  // a ticket's address: the ticket plugin's page for it, at its short route when the ingress serves one
  function ticketHref(home, id) {
    var at = (window.TKT_ROUTES || {}).ticket || '/ext/tkt/plugin/ticket';
    var s = String(id);
    return home + at + '/' + encodeURIComponent(/^[0-9a-f]{11,40}$/i.test(s) ? s.slice(0, 10).toLowerCase() : s);
  }
  ui.ticketHref = ticketHref;
  // a path cut short for a short chip: its folders by their first letter, its last part whole
  function abbrevPath(path) {
    var parts = String(path).split('/');
    return parts.map(function (p, i) { return i < parts.length - 1 ? p.slice(0, 1) : p; }).join('/');
  }
  ui.abbrevPath = abbrevPath;
  // a resource's json from its plugin's data api: a ticket's or wiki page's detail, or its kind's list with the query q
  function dataOf(href, q) {
    return fetch(href + (href.indexOf('?') < 0 ? '?' : '&') + 'format=json' + (q ? '&' + q : ''), { headers: { Accept: 'application/json' } })
      .then(function (r) { if (!r.ok) throw new Error(r.status + ' from ' + href); return r.json(); });
  }
  ui.dataOf = dataOf;
  // every item of a kind's list from its data api, its pages followed by their next
  function allOf(href, q) {
    var out = [];
    function more(page) {
      out = out.concat(page.items || []);
      return page.next ? dataOf(page.next).then(more) : out;
    }
    return dataOf(href, 'limit=500' + (q ? '&' + q : '')).then(more);
  }
  ui.allOf = allOf;
  ui.siteHome = function () { return HOME; };

  // a chip as the one of its kind it stands for, through tkt.urn.mark; left as it is on a page without urn.js
  function markUrn(el, kind, id, cls) {
    if (id && window.tkt.urn && window.tkt.urn.mark) window.tkt.urn.mark(el, kind, id, cls);
    return el;
  }
  // a chip extending a built one: the base's own sides, with more flowed in after its left and before its right
  function extend(el, base, lhs, rhs) {
    var bl = base.querySelector(':scope > .tkt-wgt-lhs'), br = base.querySelector(':scope > .tkt-wgt-rhs');
    el.classList.add.apply(el.classList, [].filter.call(base.classList, function (c) { return c !== 'tkt-wgt'; }));
    return sides(el, (bl ? [].slice.call(bl.childNodes) : []).concat(lhs), rhs.concat(br ? [].slice.call(br.childNodes) : []));
  }
  var SVC_TYPES = { managed: ['settings', 'Managed: tkt starts and stops it'], monitored: ['eye', 'Monitored: tkt only watches it'] };
  // a server drawn span.tkt-service becomes the service chip, from its data attributes: name, href, state, enabled, switch, type, plugin, plugin-own, plugin-href, chat, irc, nick
  ui.service = function (el) {
    var d = el.dataset, name = d.name, label = document.createElement(d.href ? 'a' : 'code'), parts = [];
    label.className = 'tkt-wgt-label';
    label.textContent = name;
    if (d.href) label.href = d.href;
    if (d.state) parts.push(slot('tkt-service-state', d.state, ui.serviceDot(d.state)));
    if (d.enabled) parts.push(d.switch !== undefined ? slot('tkt-service-enabled', '') : slot('tkt-service-enabled', d.enabled, ui.serviceMark(d.enabled === 'on')));
    if (SVC_TYPES[d.type]) {
      var t = ui.icon(SVC_TYPES[d.type][0]), ttip = SVC_TYPES[d.type][1];
      t.removeAttribute('aria-hidden'); t.setAttribute('role', 'img'); t.setAttribute('aria-label', ttip); t.title = ttip;
      t.classList.add('tkt-service-type');
      parts.push(t);
    }
    if (d.plugin !== undefined) {
      var own = d.pluginOwn !== undefined, tip = own ? 'The ' + d.plugin + " plugin's own service"
        : d.plugin ? 'Contributed by the ' + d.plugin + ' plugin' : 'Contributed config';
      var p = d.pluginHref ? ui.iconButton(own ? 'plug' : 'puzzle', tip, d.pluginHref) : document.createElement('span');
      if (!d.pluginHref) { p.title = tip; p.setAttribute('role', 'img'); p.setAttribute('aria-label', tip); p.append(ui.icon(own ? 'plug' : 'puzzle')); }
      p.classList.add('tkt-service-plugin');
      parts.push(p);
    }
    if (d.chat) parts.push(ui.chatButton(d.chat, d.chatLabel || 'All Models', d.irc, d.nick));
    el.classList.add('tkt-wgt');
    sides(el, [label], parts);
    el.setAttribute('data-built', '');
    return el;
  };
  // builds every service chip not yet built; a page script that runs before the page has loaded calls it itself
  ui.services = function () {
    document.querySelectorAll('span.tkt-service[data-name]:not([data-built])').forEach(ui.service);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.services); else ui.services();
  // a server drawn span.tkt-engine-chip, a service chip inside and its api in data-api, becomes the engine chip: the service, then its api as an external link
  ui.engine = function (el) {
    var svc = el.querySelector('span.tkt-service[data-name]'), api = el.dataset.api, parts = [];
    if (svc && !svc.hasAttribute('data-built')) ui.service(svc);
    if (api) {
      var a = document.createElement('a');
      a.className = 'tkt-engine-api';
      a.href = api;
      a.target = '_blank';
      a.rel = 'noopener';
      a.title = 'Open the api, ' + api;
      a.append(document.createTextNode(api), ui.icon('external-link'));
      parts.push(a);
    }
    el.classList.add('tkt-wgt');
    sides(el, svc ? [svc] : [], parts);
    el.setAttribute('data-built', '');
    return el;
  };
  ui.engines = function () {
    document.querySelectorAll('span.tkt-engine-chip:not([data-built])').forEach(ui.engine);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.engines); else ui.engines();

  var PARTS = { cli: ['terminal', 'CLI'], web: ['world-www', 'Web page'], skin: ['brush', 'Skin'], rpc: ['api', 'RPC'] };
  var ORIGINS = { 'search path': 'folder-search', 'project config': 'folder-cog', builtin: 'components' };
  // a server drawn span.tkt-plugin becomes the plugin chip, from its data attributes: name, href, enabled, switch, parts (json pairs of kind and file), docs, schema, page, origin, folder, meta
  ui.plugin = function (el) {
    var d = el.dataset, label = document.createElement(d.href ? 'a' : 'code'), parts = [];
    markUrn(el, 'plugin', d.name);
    label.className = 'tkt-wgt-label';
    label.textContent = d.name;
    if (d.href) label.href = d.href;
    if (d.enabled) parts.push(d.switch !== undefined ? slot('tkt-plugin-enabled', '') : slot('tkt-plugin-enabled', d.enabled, ui.serviceMark(d.enabled === 'on')));
    var kinds = document.createElement('span'), page = null;
    kinds.className = 'tkt-plugin-parts';
    JSON.parse(d.parts || '[]').forEach(function (p) {
      var k = PARTS[p[0]]; if (!k) return;
      var s = ui.icon(k[0]), tip = k[1] + ': ' + p[1];
      s.removeAttribute('aria-hidden'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', tip); s.title = tip;
      if (p[0] === 'web' && d.page) { page = ui.iconButton(k[0], tip, d.page); return; }
      // the rpc part opens the rpc console at the plugin's own methods
      if (p[0] === 'rpc') s = ui.iconButton(k[0], tip, FILES.replace(/\/ui$/, '/jsonrpc') + '?nav=' + encodeURIComponent(d.name));
      kinds.append(s);
    });
    if (kinds.childNodes.length) parts.push(kinds);
    if (d.origin && ORIGINS[d.origin]) {
      var o = ui.icon(ORIGINS[d.origin]), otip = d.origin + (d.folder ? ': ' + d.folder : '');
      o.removeAttribute('aria-hidden'); o.setAttribute('role', 'img'); o.setAttribute('aria-label', otip); o.title = otip;
      o.classList.add('tkt-plugin-origin');
      parts.push(o);
    }
    if (page) parts.push(page);
    if (d.docs) { var doc = ui.iconButton('file-type-doc',d.name + ' docs', d.docs); doc.target = '_blank'; doc.rel = 'noopener'; parts.push(doc); }
    if (d.schema) parts.push(ui.iconButton('json', d.name + ' config schema', d.schema));
    var config = ui.iconButton('plug', d.name + ' config', FILES.replace(/\/ui$/, '/plugman') + '/' + encodeURIComponent(d.name));
    config.classList.add('tkt-plugin-config');
    el.classList.add('tkt-wgt');
    var lhs = [config, label];
    // a concern's page names its concern after the plugin, as the concern's urn, plugin:<name>/<concern>, does
    if (d.concern) {
      var sep = document.createElement('span'), part = document.createElement(d.href ? 'a' : 'code');
      sep.className = 'tkt-ref-sep';
      sep.textContent = '/';
      part.className = 'tkt-wgt-label tkt-plugin-concern';
      part.textContent = d.concern;
      if (d.href) part.href = d.href + '/' + encodeURIComponent(d.concern);
      lhs.push(sep, part);
      markUrn(el, 'plugin', d.name + '/' + d.concern);
    }
    sides(el, lhs, parts);
    if (d.meta) ui.plugin.meta(el, d.meta);
    el.setAttribute('data-built', '');
    return el;
  };
  // a built plugin chip's metadata, a short line of text at its far right, as a ticket chip's tags are; empty text takes it away
  ui.plugin.meta = function (el, text) {
    var r = el.querySelector(':scope > .tkt-wgt-rhs'), s = r && r.querySelector(':scope > .tkt-plugin-meta');
    if (!text) {
      if (s) s.remove();
      if (r && !r.childNodes.length) r.remove();
      delete el.dataset.meta;
      return el;
    }
    if (!r) { r = document.createElement('span'); r.className = 'tkt-wgt-rhs'; el.append(r); }
    if (!s) { s = document.createElement('span'); s.className = 'tkt-plugin-meta'; r.append(s); }
    el.dataset.meta = s.textContent = s.title = text;
    return el;
  };
  ui.plugins = function () {
    document.querySelectorAll('span.tkt-plugin[data-name]:not([data-built])').forEach(ui.plugin);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.plugins); else ui.plugins();

  // a session button: the session plugin's channel about urn, on a click
  ui.sessionButton = function (urn) {
    var b = ui.iconButton('section-sign', 'Session: chat about ' + urn);
    b.classList.add('tkt-ui-session');
    b.dataset.session = urn;
    return b;
  };
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.tkt-ui-session[data-session]'), session = window.tkt && window.tkt.session;
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    if (session && session.chat) session.chat({ urn: b.dataset.session });
    else if (ui.toast) ui.toast('No session plugin on this page', 'warning');
  });
  // a chip's form flags: bare drops its box, compact keeps only its label and marks
  function chipFlags(el, o) {
    if (o.bare) el.classList.add('tkt-wgt-bare');
    if (o.compact) el.classList.add('tkt-wgt-compact');
  }
  // an mchat button: a direct chat with the model urn names, opened by the harness's mchat widget
  ui.mchatButton = function (urn, model) {
    var b = ui.iconButton('message-chatbot', 'mchat: talk to ' + (model || urn) + ' directly');
    b.classList.add('tkt-ui-mchat');
    b.dataset.mchat = urn;
    return b;
  };
  // a model chip from an object: id, urn for its session button, mchat for its mchat button, and chat, irc, nick for its irc button
  ui.model = function (o) {
    var el = document.createElement('span'), label = document.createElement('code'), lhs = [label], rhs = [];
    el.className = 'tkt-wgt tkt-model';
    chipFlags(el, o);
    if (o.urn) el.setAttribute('data-urn', o.urn);
    label.className = 'tkt-wgt-label';
    label.textContent = o.id;
    label.title = o.title || 'Model ' + o.id;
    if (o.compact) return sides(el, lhs, rhs);
    if (o.urn) lhs.unshift(ui.copyButton(o.urn, 'Clip: URN'));
    if (o.urn) rhs.push(ui.sessionButton(o.urn));
    if (o.mchat) rhs.push(ui.mchatButton(o.mchat, o.id));
    if (o.chat) rhs.push(ui.chatButton(o.chat, o.chatLabel || 'IRC: chat with ' + o.chat, o.irc, o.nick));
    return sides(el, lhs, rhs);
  };
  ui.modelChips = function () { jsonChips('span.tkt-model-chip', 'model', ui.model); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.modelChips); else ui.modelChips();
  // an agent chip from an object: name, backend, model, tags, href to its entry, and urn as its identity and title
  ui.agent = function (o) {
    var el = document.createElement('span'), label = document.createElement(o.href ? 'a' : 'code'), rhs = [];
    el.className = 'tkt-wgt tkt-agent tkt-agent-chip';
    if (o.urn) el.setAttribute('data-urn', o.urn); else markUrn(el, 'agent', o.name);
    el.title = 'Agent ' + o.name + (o.backend ? ', ' + o.backend : '') + (o.model ? ', model ' + o.model : '') + (o.urn ? '\n' + o.urn : '');
    label.className = 'tkt-wgt-label';
    label.textContent = o.name;
    if (o.href) label.href = o.href;
    if (o.backend) { var b = document.createElement('span'); b.className = 'tkt-agent-backend'; b.setAttribute('data-v', o.backend); b.textContent = o.backend; rhs.push(b); }
    if (o.model && o.model !== o.name) { var m = document.createElement('code'); m.className = 'tkt-agent-model'; m.textContent = o.model; rhs.push(m); }
    var lhs = [label];
    if (o.urn) rhs.push(ui.sessionButton(o.urn));
    if (o.mchat) rhs.push(ui.mchatButton(o.mchat, o.model || o.name));
    rhs.push.apply(rhs, tagsPart(o.name, o.tags));
    return sides(el, lhs, rhs);
  };
  // the plugin a urn names: a tool's urn:tkt:mcp:tools:<server>/<plugin>/<tool> its plugin, empty for any other
  ui.urnPlugin = function (text) {
    var u = text && window.tkt.urn && window.tkt.urn.parse(text), parts = u && u.kind === 'mcp' ? u.id.split(':') : [];
    var path = parts[0] === 'tools' ? parts.slice(1).join(':').split('/') : [];
    return path.length === 3 ? path[1] : '';
  };
  // a role chip from a urn, as role:planner/mapper; clip adds a clipboard button, base the sinks (tkt bot by default) that run it on that urn
  function role(text, opts) {
    opts = opts || {};
    var ran = /^urn:tkt:([a-z][a-z0-9-]*):(.+)$/.exec(text), what = document.createElement('code');
    var kind = ran[1], id = ran[2], urn = window.tkt && window.tkt.urn, all = (urn && urn.routes && (urn.routes(kind) || {}).shorthands) || {};
    for (var name in all) if (id.indexOf(all[name].prefix) === 0) { kind = name; id = id.slice(all[name].prefix.length); break; }
    what.className = 'tkt-wgt-label tkt-role-chip';
    what.setAttribute('data-v', kind);
    what.setAttribute('data-urn', text);
    what.textContent = kind + ':' + id;
    what.title = (String(opts.description || '').trim().split(/\n|(?<=\.)\s/)[0]) || 'Annotate with Role';
    // a role bound to a tool is run by that tool's bot, which frames it itself; any other is a prompt the tkt bot runs
    var tools = opts.base ? _.botSinks(opts.base, id, { bot: opts.bot || 'tkt', prompt: opts.bot ? undefined : text, sinks: opts.sinks, icon: 'messages' }) : [];
    var main = tools.filter(function (b) { return b.dataset.sink === 'note'; })[0] || tools[0];
    if (main) main.dataset.primary = '';
    if (opts.clip) tools.push(ui.copyButton(text, 'Clip: ' + text));
    return tools.length ? ui.chip.inline(what, tools) : what;
  }
  // an author chip's ending for the actor urn, the tool, bot or role that made it: a separator and its role chip, marked on el; none for no urn
  function actorPart(el, actor) {
    if (!/^urn:tkt:[a-z][a-z0-9-]*:./.test(actor || '')) return [];
    var cut = document.createElement('span'), what = role(actor);
    cut.className = 'tkt-bot-sep';
    cut.setAttribute('aria-hidden', 'true');
    what.classList.add('tkt-bot-actor');
    what.title = 'Made by ' + actor;
    el.setAttribute('data-actor', actor);
    return [cut, what];
  }
  // a bot chip from an object: nick, kind, tool, plugin, actor; the plugin chip of the plugin its tool's urn names leads it, and the actor urn's id ends it
  ui.bot = function (o) {
    var el = document.createElement('span'), label = document.createElement('code'), lhs = [];
    var plugin = o.plugin || ui.urnPlugin(o.tool);
    el.className = 'tkt-wgt tkt-bot-chip';
    markUrn(el, 'bot', o.nick);
    if (o.tool) el.setAttribute('data-tool', o.tool);
    label.title = 'Bot ' + o.nick + (o.kind ? ' (' + o.kind + ' bot)' : '') + (o.tool ? '\n' + o.tool : '');
    var rhs = actorPart(el, o.actor);
    var kind = ui.iconButton('at', 'Filter by kind', '#placeholder');
    kind.classList.add('tkt-bot-icon');
    label.className = 'tkt-wgt-label';
    label.textContent = o.nick;
    lhs.push(kind, label);
    if (!plugin) return sides(el, lhs, rhs);
    var base = ui.chip('plugin', { name: plugin }), sep = document.createElement('span'), pl = base.querySelector('.tkt-wgt-label');
    if (pl) pl.classList.add('tkt-bot-plugin');
    sep.className = 'tkt-bot-sep';
    sep.setAttribute('aria-hidden', 'true');
    return extend(el, base, [sep].concat(lhs), rhs);
  };
  ui.botChips = function () { jsonChips('span.tkt-bot-chip', 'bot', ui.bot); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.botChips); else ui.botChips();
  // a comment's actor, the tool, bot or role that made it, as a chip after its author, where no bot chip shows it already
  function actorChip(card) {
    var actor = card.dataset.tktActor, ref = window.tkt && window.tkt.ref, into = card.querySelector('.tkt-comment-chip > .tkt-wgt-lhs') || card.querySelector('.tkt-card-meta');
    // ref.js comes after this script, so until the page has loaded it may not be there yet
    if (actor && !(ref && ref.chip) && document.readyState !== 'complete') return window.addEventListener('load', function () { actorChip(card); }, { once: true });
    if (!actor || !ref || !ref.chip || !into || into.querySelector('.tkt-comment-actor') || card.querySelector('.tkt-bot-chip[data-actor]')) return;
    var chip = ref.chip(actor);
    chip.classList.add('tkt-comment-actor');
    into.append(chip);
  }
  // a comment whose author has a rule under plugins.ui.authors, by itself or its kind, gets that rule's icon and chip
  ui.commentAuthors = function (root) {
    var cards = [].filter.call((root && root.querySelectorAll ? root : document).querySelectorAll('.tkt-card-comment[data-tkt-author]:not([data-tkt-authored])'), function (c) { return c.dataset.tktAuthor; });
    var rpc = window.tkt && window.tkt.rpc;
    if (!cards.length) return;
    var done = function () { cards.forEach(function (card) { card.setAttribute('data-tkt-authored', ''); }); };
    var wrap = document.querySelector('[data-tkt-authors]'), given = null, chips = [], railed = false;
    try { given = wrap && JSON.parse(wrap.dataset.tktAuthors); } catch (e) {}
    if (!given && !rpc) return done();
    // the rules come with the page's header, so the cards are drawn at once; the rpc only answers for a header written before them
    (given ? Promise.resolve(given) : rpc.call('tkt.config', { path: 'plugins.ui.authors' })).then(function (rules) {
      rules = rules || {};
      cards.forEach(function (card) {
        var who = card.dataset.tktAuthor, kind = who.split(':')[0], name = who.slice(kind.length + 1), rule = rules[who] || rules[kind];
        card.setAttribute('data-tkt-authored', '');
        if (!rule) return actorChip(card);
        card.classList.add('tkt-card-comment-' + kind);
        if (rule.rails && ui.rails && ui.rails.MODES.indexOf(rule.rails) >= 0) { card.dataset.tktRails = rule.rails; railed = true; }
        var icon = card.querySelector('.tkt-card-icon'), meta = card.querySelector('.tkt-card-meta');
        if (rule.icon && icon) {
          var mask = ui.icon(rule.icon, rule.icon_plugin);
          mask.classList.add('tkt-card-icon');
          mask.title = 'Comment: ' + kind.charAt(0).toUpperCase() + kind.slice(1) + ': ' + name;
          icon.replaceWith(mask);
        }
        var said = meta && meta.firstChild, into = card.querySelector('.tkt-comment-chip > .tkt-wgt-lhs');
        var slot = into && into.querySelector(':scope > .tkt-comment-author'), led = said && said.nodeType === 3 && said.data.indexOf(who) === 0;
        if (rule.chip === 'bot' && name && (slot || led)) {
          if (led) said.data = said.data.slice(who.length);
          var actor = card.dataset.tktActor || '', chip = ui.bot({ nick: name, actor: actor });
          chip.classList.add('tkt-comment-author');
          if (slot) slot.replaceWith(chip); else if (into) into.prepend(chip); else meta.insertBefore(chip, said);
          if (into) ui.commentMetaTidy(meta);
          chips.push([chip, name.toLowerCase(), actor]);
        } else actorChip(card);
      });
      if (railed) document.dispatchEvent(new CustomEvent('tkt-rails-mode', { detail: ui.rails.mode() }));
      if (!chips.length || !rpc) return;
      // a bot's kind, tool and plugin fill its chip in later, in place
      rpc.call('bots.list', {}).then(function (all) {
        var by = {};
        (all || []).forEach(function (b) { by[b.nick.toLowerCase()] = b; });
        chips.forEach(function (c) {
          if (!by[c[1]]) return;
          var full = ui.bot(Object.assign({}, by[c[1]], { actor: c[2] }));
          full.classList.add('tkt-comment-author');
          c[0].replaceWith(full);
        });
      }, function () {});
    }).catch(done);
  };
  // the jsonrpc plugin's script comes after this one, but is deferred too, so it has run by the time the document is parsed
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { ui.commentAuthors(); }); else ui.commentAuthors();
  ui.agentChips = function () { jsonChips('span.tkt-agent-chip', 'agent', ui.agent); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.agentChips); else ui.agentChips();
  // each card's icon and its tooltip by its kind, the page resource's kind and noun filled in where named; a card of no kind here gets a dim default
  ui.cardKinds = {
    'tkt-card-metadata': ['list-details', 'Metadata: the {noun}\'s fields'],
    'tkt-card-rsrc': ['kind:{kind}', 'Body: the text of the {noun}'],
    'tkt-rsrc-list': ['folder', 'Directory'],
    'tkt-card-vbody': ['eye', 'View: another view of the body, from one of its anchors'],
    'tkt-card-comment': ['file-stack', 'Comment'],
    'tkt-card-attach': ['clipboard', 'Attachments'],
    'tkt-card-form': ['pencil', 'Form'],
    'tkt-card-frame': ['terminal', 'Frame'],
    'tkt-card-report': ['stack-2', 'Report'],
  };
  ui.cardIcons = function (root) {
    var page = ui.pageUrn && ui.pageUrn();
    (root || document).querySelectorAll('.tkt-card > .tkt-card-label').forEach(function (label) {
      // the resource a card is of: the one it names, else the page's
      var card = label.parentNode, own = card.getAttribute('data-urn') && tkt.urn.load(card.getAttribute('data-urn')), u = own || page;
      var kind = u && u.kind || 'resource', noun = u && u.noun ? u.noun() : kind;
      function filled(s) { return s && s.replace(/\{kind\}/g, kind).replace(/\{noun\}/g, noun); }
      var handle = ui.cardBar(label).handle, icon = handle.querySelector(':scope > .tkt-card-icon, :scope > .tkt-card-iconmenu > .tkt-card-icon, :scope > .tkt-card-iconmenu > button > .tkt-card-icon'), rule = null;
      // a kind added later, such as a plugin's, is the more specific one; its blanks fall back to the general kind's
      Object.keys(ui.cardKinds).forEach(function (k) {
        var r = card.classList.contains(k) && ui.cardKinds[k];
        if (r) rule = [filled(r[0]) || rule && rule[0], filled(r[1]) || rule && rule[1]];
      });
      if (!icon) {
        var name = rule && rule[0] || 'stack';
        icon = /^kind:/.test(name) ? ui.kindIcon(name.slice(5)) : ui.icon(name);
        icon.classList.add('tkt-card-icon');
        if (!rule || !rule[0]) icon.classList.add('tkt-card-icon-default');
        handle.prepend(icon);
      }
      if (!icon.title && !icon.querySelector('title')) {
        icon.removeAttribute('aria-hidden');
        icon.setAttribute('role', 'img');
        icon.title = rule ? rule[1] : 'Card';
        icon.setAttribute('aria-label', icon.title);
      }
    });
  };
  // once every deferred script has run, so the page's urn can be read; load as well, for a script added after that
  document.addEventListener('DOMContentLoaded', function () { ui.cardIcons(); });
  window.addEventListener('load', function () { ui.cardIcons(); });
  // after the card icons, since a comment's or body's icon becomes its permalink
  document.addEventListener('DOMContentLoaded', function () { ui.permalinks(); });
  window.addEventListener('load', function () { ui.permalinks(); });
  // a comment chip from an object: urn, its ref chip first after the handle, handle as the node that leads it, else the comment kind's icon, bot as a bot chip or its json to embed, and actor, the tool, bot or role that made it, folded into a bot author's chip
  ui.comment = function (o) {
    var el = document.createElement('span'), handle = o.handle === false ? null : o.handle || ui.kindIcon('comment'), lhs = handle ? [handle] : [];
    var botLogin = typeof o.author === 'string' && /^bot:(.+)$/.exec(o.author);
    el.className = 'tkt-wgt tkt-wgt-bare tkt-comment-chip';
    if (o.bot) lhs.push(o.bot.nodeType ? o.bot : ui.bot(Object.assign({ actor: o.actor }, o.bot)));
    else if (botLogin) {
      var by = ui.bot({ nick: botLogin[1], actor: o.actor });
      by.classList.add('tkt-comment-author');
      lhs.push(by);
    }
    // with author set and no bot, its author slot holds a placeholder: the login when there is one, else unattributed
    else if (o.author) {
      var who = document.createElement('span'), at = document.createElement('span'), name = document.createElement('code'), login = typeof o.author === 'string' ? o.author : '';
      who.className = 'tkt-wgt tkt-bot-chip tkt-comment-author';
      if (!login) who.classList.add('tkt-comment-author-none');
      at.className = 'tkt-ui-iconbtn tkt-bot-icon';
      at.append(ui.icon('at'));
      name.className = 'tkt-wgt-label';
      name.textContent = login || 'unattributed';
      var cut = login.indexOf(':'), by = cut > 0 ? login.charAt(0).toUpperCase() + login.slice(1, cut) + ': ' + login.slice(cut + 1) : login;
      name.title = login ? 'Comment: ' + by : 'No author recorded for this comment';
      lhs.push(sides(who, [at, name], actorPart(who, o.actor)));
    }
    if (o.urn) {
      el.setAttribute('data-urn', o.urn);
      // its urn's linked compact chip, once tkt.ref has loaded, with a small clip inside that copies the urn without following the link or picking the row
      var held = document.createElement('span'), clip = ui.copyButton(o.urn, 'Clip: URN');
      held.className = 'tkt-no-ref';
      held.textContent = o.urn;
      clip.classList.add('tkt-ref-clip-urn');
      clip.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); });
      lhs.splice(handle ? 1 : 0, 0, held);
      (document.readyState === 'complete' ? Promise.resolve() : new Promise(function (ok) { window.addEventListener('load', ok); })).then(function () {
        var u = window.tkt.ref && window.tkt.urn && window.tkt.urn.parse(o.urn);
        return u && window.tkt.ref.urnChip(u);
      }).then(function (a) {
        if (!a) return held.append(clip);
        a.append(clip);
        held.replaceWith(a);
      });
    }
    var utc = o.when && (o.when.nodeType ? o.when.dataset.utc : o.when);
    if (utc) {
      var clock = ui.chip.timestamp(utc, (o.when.dataset && o.when.dataset.tktField) || 'Posted');
      clock.classList.add('tkt-comment-when');
      lhs.push(clock);
    } else if (o.when) lhs.push(o.when);
    return sides(el, lhs, []);
  };
  // a comment card's meta once its chip took parts of it: no separator left dangling, and hidden when nothing is left
  ui.commentMetaTidy = function (meta) {
    if (!meta) return;
    [].forEach.call(meta.childNodes, function (n) { if (n.nodeType === 3) n.data = n.data.replace(/^[\s·]+|[\s·]+$/g, n === meta.firstChild || n === meta.lastChild ? '' : ' '); });
    meta.hidden = !meta.textContent.trim() && !meta.children.length;
  };
  // each comment card's label leads with its comment chip: its card icon as the handle, its urn, and its author's bot chip when it has one
  ui.commentChips = function (root) {
    (root || document).querySelectorAll('.tkt-card-comment[data-tkt-urn]:not([data-tkt-chipped])').forEach(function (card) {
      var bar = card.querySelector(':scope > .tkt-card-label > .tkt-bar-handle');
      if (!bar) return;
      card.setAttribute('data-tkt-chipped', '');
      var handle = bar.querySelector(':scope > .tkt-card-iconmenu, :scope > .tkt-card-icon'), bot = bar.querySelector('.tkt-card-meta > .tkt-bot-chip');
      [].forEach.call(bar.childNodes, function (n) { if (n.nodeType === 3 && /^\s*Comment:\s*$/.test(n.data)) n.remove(); });
      // the card's menu stays where the card's other scripts look for it, leading the chip as its handle
      var when = bar.querySelector('.tkt-card-meta > .tkt-ago'), meta = when && when.parentNode;
      var chip = ui.comment({ urn: card.dataset.tktUrn, handle: handle ? false : null, bot: bot, when: when, author: bot ? null : card.dataset.tktAuthor || true, actor: card.dataset.tktActor || '' });
      var named = ui.cardName ? ui.cardName('Note', chip) : chip;
      if (handle) handle.after(named); else bar.prepend(named);
      if (when && when.isConnected && chip.querySelector('.tkt-comment-when')) when.remove();
      // the author's chip now names them, so the meta's own text of their login goes
      var who = !bot && card.dataset.tktAuthor, said = meta && meta.firstChild;
      if (who && said && said.nodeType === 3 && said.data.trim().indexOf(who) === 0) said.data = said.data.trim().slice(who.length);
      ui.commentMetaTidy(meta);
    });
  };
  // after this file has run, since a comment chip's clock is the timestamp chip defined below
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { ui.commentChips(); }); else Promise.resolve().then(function () { ui.commentChips(); });
  // a markdown table starts compact, one line per row, with header toggles for full rows and for folding its body away
  ui.mdTables = function (root) {
    (root || document).querySelectorAll('.markdown table:not(.tkt-md-table)').forEach(function (t) {
      var th = t.tHead && t.tHead.rows[0] && t.tHead.rows[0].cells[t.tHead.rows[0].cells.length - 1];
      t.classList.add('tkt-md-table');
      if (!th || !t.tBodies[0]) return;
      t.classList.add('tkt-md-table-compact');
      [].forEach.call(t.tBodies[0].querySelectorAll('td'), function (td) {
        var cell = document.createElement('div');
        cell.className = 'tkt-md-cell';
        while (td.firstChild) cell.appendChild(td.firstChild);
        td.appendChild(cell);
        td.title = cell.textContent.trim();
      });
      var acts = document.createElement('span');
      acts.className = 'tkt-md-table-acts';
      function act(cls, fn) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = cls;
        b.onclick = function () { fn(b); };
        acts.appendChild(b);
        return b;
      }
      var wide = act('tkt-md-table-wide', function (b) {
        var compact = t.classList.toggle('tkt-md-table-compact');
        b.title = compact ? 'Show full rows' : 'Show compact rows';
        [].forEach.call(t.tBodies[0].rows, function (r) { [].forEach.call(r.cells, function (td) { if (compact) td.title = td.textContent.trim(); else td.removeAttribute('title'); }); });
      });
      wide.title = 'Show full rows';
      th.appendChild(acts);
      // folded, the table shows one line saying what it hides: its row count, then its named columns
      var stub = document.createElement('p'), names = [].map.call(t.tHead.rows[0].cells, function (c) { return c.textContent.trim(); }).filter(Boolean);
      stub.className = 'tkt-md-table-stub';
      stub.contentEditable = 'false';
      stub.append(t.title || 'Table of ' + t.tBodies[0].rows.length + ' rows' + (names.length ? ' over: ' : ''));
      names.forEach(function (n, i) {
        var c = document.createElement('code');
        c.textContent = n;
        stub.append(i ? ', ' : '', c);
      });
      var shut = function () { return t.classList.contains('tkt-md-table-shut'); };
      ui.rails(t, { wrapClass: 'tkt-md-table-wrap', shutClass: 'tkt-md-table-shut', fromTop: shut, head: function () { return shut() ? stub : t.tHead; }, title: function (s) {
        return s ? 'Expand table (' + t.tBodies[0].rows.length + ' rows)' : 'Collapse table';
      } });
      t.after(stub);
    });
  };
  // a markdown code block, but a diagram's, hangs off a rail the same way, folding to its first line cut short and an ellipsis
  ui.mdCodes = function (root) {
    (root || document).querySelectorAll('.markdown pre:not(.tkt-md-code, .tkt-md-code-stub, .language-mermaid, .CodeMirror pre)').forEach(function (pre) {
      var lines = pre.textContent.replace(/\n$/, '').split('\n'), stub = document.createElement('pre'), code = document.createElement('code');
      pre.classList.add('tkt-md-code');
      stub.className = 'tkt-md-code-stub ' + pre.className.replace(/\btkt-md-code\b/, '');
      code.textContent = lines[0].trimEnd().slice(0, ui.mdCodes.max) + ' ';
      stub.append(code);
      var wrap = ui.rails(pre, { wrapClass: 'tkt-md-code-wrap', shutClass: 'tkt-md-code-shut', fromTop: true, head: function () { return pre.classList.contains('tkt-md-code-shut') ? stub : pre; }, title: function (shut) {
        return shut ? 'Expand code (' + lines.length + ' lines)' : 'Collapse code';
      } });
      code.append(ui.rails.more(wrap, 'Expand code', ui.rails.count(lines.length - 1, 'line')));
      pre.after(stub);
    });
  };
  ui.mdCodes.max = 80;
  // a markdown list of more than one line hangs off a rail the same way, folding to its first item and an ellipsis
  ui.mdLists = function (root) {
    (root || document).querySelectorAll('.markdown :is(ul, ol):not(.tkt-md-list, li *, nav *, table *, .tkt-card-label *)').forEach(function (list) {
      var first = list.querySelector(':scope > li');
      if (!first || (list.children.length < 2 && !first.querySelector('ul, ol'))) return;
      list.classList.add('tkt-md-list');
      var wrap = ui.rails(list, { wrapClass: 'tkt-md-list-wrap', shutClass: 'tkt-md-list-shut', fromTop: true, title: function (shut) {
        return shut ? 'Expand list (' + list.querySelectorAll('li').length + ' items)' : 'Collapse list';
      } });
      var lead = first.firstElementChild && first.firstElementChild.matches('p') ? first.firstElementChild : first, line = document.createElement('span');
      line.className = 'tkt-fold-line';
      while (lead.firstChild && !(lead.firstChild.nodeType === 1 && lead.firstChild.matches('ul, ol, p'))) line.append(lead.firstChild);
      lead.prepend(line, ui.rails.more(wrap, 'Expand list', ui.rails.count(list.querySelectorAll('li').length - 1, 'item')));
      lead.classList.add('tkt-fold-lead');
    });
  };
  // a diagram's title: its front matter title, else its accTitle, else its kind and size in lines
  function diagramTitle(src) {
    var title = (src.match(/^---[\s\S]*?^title:\s*"?(.*?)"?\s*$[\s\S]*?^---/m) || src.match(/^\s*accTitle\s*:\s*(.+?)\s*$/m) || [])[1];
    if (title) return title;
    var body = src.replace(/^---[\s\S]*?---\s*/, ''), kind = (body.match(/^\s*(\w+)/) || [])[1];
    var lines = body.split('\n').filter(function (l) { return l.trim() && !/^\s*%%/.test(l); }).length;
    return 'Mermaid' + (kind ? ' ' + kind : '') + ': ' + lines + ' lines';
  }
  // a pikchr's title: its first comment line, else its size in lines
  function pikchrTitle(src) {
    var title = (src.match(/^\s*(?:#|\/\/)\s*(\S.*?)\s*$/m) || [])[1];
    return title || 'Pikchr: ' + src.split('\n').filter(function (l) { return l.trim(); }).length + ' lines';
  }
  function figureSource(el) {
    var pre = el.querySelector('.pikchr-src pre');
    return el.matches('div.mermaid') ? diagramTitle(el.dataset.src || '') : pre ? pikchrTitle(pre.textContent) : '';
  }
  // a picture's title: its alt text, else its title, else its file name and size
  function imageTitle(img) {
    var file = decodeURIComponent((img.getAttribute('src') || '').split(/[?#]/)[0].split('/').pop() || 'image');
    var size = img.naturalWidth ? ' (' + img.naturalWidth + '×' + img.naturalHeight + ')' : '';
    return (img.alt || img.title || file) + size;
  }
  // a picture or diagram hangs off a rail of its own look, folding to a line with its title; opts.title overrides the one found
  ui.figure = function (el, opts) {
    opts = opts || {};
    var img = el.querySelector('img'), chart = el.matches('div.mermaid, div.pikchr-wrapper'), what = chart ? 'diagram' : 'image';
    var stub = document.createElement('p'), line = document.createElement('span');
    function title() { return opts.title || (chart ? figureSource(el) : img ? imageTitle(img) : what); }
    var caption = document.createElement('p');
    caption.className = 'tkt-figure-caption';
    caption.contentEditable = 'false';
    function name() { el.dataset.figureTitle = line.textContent = caption.textContent = title(); }
    el.classList.add('tkt-figure-body');
    stub.className = 'tkt-figure-stub';
    line.className = 'tkt-fold-line';
    name();
    if (img && !opts.title) img.addEventListener('load', name);
    var wrap = ui.rails(el, { wrapClass: 'tkt-figure', shutClass: 'tkt-figure-shut', fromTop: true, head: function () { return el.classList.contains('tkt-figure-shut') ? stub : el; }, title: function (shut) {
      return (shut ? 'Show ' : 'Hide ') + what;
    }, look: { w: 1, c: 'color-mix(in srgb, var(--tkt-rail) 55%, transparent)', dash: '' }, mid: { name: 'figure', label: function () { return 'Figure ' + ([].indexOf.call(document.querySelectorAll('.tkt-figure-body'), el) + 1) + ', ' + el.dataset.figureTitle; } } });
    stub.append(line, ui.rails.more(wrap, 'Show ' + what, what));
    el.after(caption, stub);
    return wrap;
  };
  // a picture standing as its own paragraph, or a diagram, in markdown becomes a figure
  ui.mdImages = function (root) {
    (root || document).querySelectorAll('.markdown :is(p, div.mermaid, div.pikchr-wrapper):not(.tkt-figure-body)').forEach(function (p) {
      var chart = p.matches('div.mermaid, div.pikchr-wrapper');
      if (p.closest('li, table, nav, .tkt-card-label')) return;
      if (!chart && (!p.querySelector('img') || p.textContent.trim() || p.querySelectorAll('img').length > 1)) return;
      ui.figure(p);
    });
  };
  // cards drawn later, by a plugin's script or a page loaded in place, get theirs as they arrive
  new MutationObserver(function (list) {
    if (list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.matches('table, .markdown') || n.querySelector('.markdown table')); }); })) ui.mdTables();
    if (list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.matches('pre, .markdown') || n.querySelector('.markdown pre')); }); })) ui.mdCodes();
    if (list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.matches('ul, ol, .markdown') || n.querySelector('.markdown :is(ul, ol)')); }); })) ui.mdLists();
    if (list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.matches('img, .markdown') || n.querySelector('.markdown img')); }); })) ui.mdImages();
    if (list.some(function (m) { return [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && (n.matches('.tkt-card') || n.querySelector('.tkt-card')); }); })) ui.cardIcons();
    list.forEach(function (m) {
      var label = m.target.classList && m.target.classList.contains('tkt-card-ctl') && m.target.closest('.tkt-card-label');
      if (label && [].some.call(m.addedNodes, function (n) { return n.nodeType === 1 && n.matches('.tkt-copy'); })) cardMenuFold(label);
    });
  }).observe(document.documentElement, { childList: true, subtree: true });
  // a chip of any kind from its object: model, agent, bot, ticket, job, wiki and forum take their json; service and plugin take their data attributes, in either case
  ui.chip = function (kind, o) {
    if (kind === 'model') return ui.model(o);
    if (kind === 'agent') return ui.agent(o);
    if (kind === 'bot') return ui.bot(o);
    if (kind === 'ticket') return ui.ticket(o);
    if (kind === 'job') return ui.job(o);
    if (kind === 'action') return ui.action(o);
    if (kind === 'wiki') return ui.wiki(o);
    if (kind === 'forum') return ui.forum(o);
    if (kind === 'src') return ui.src(o);
    if (kind === 'topology') return ui.topo.chip(o);
    if (kind === 'role') return ui.chip.role(o.urn, o);
    var build = { service: ui.service, plugin: ui.plugin }[kind];
    if (!build) throw new Error('tkt.ui.chip: unknown kind ' + kind);
    var el = document.createElement('span');
    el.className = 'tkt-' + kind;
    Object.keys(o).forEach(function (k) {
      var v = o[k];
      if (v === false || v === null || v === undefined) return;
      el.dataset[k.replace(/-([a-z])/g, function (m, c) { return c.toUpperCase(); })] = v === true ? '' : typeof v === 'object' ? JSON.stringify(v) : v;
    });
    return build(el);
  };
  // a time as the tracker writes it, in utc unless it names a zone
  ui.when = function (when) {
    return new Date(String(when).replace(' ', 'T') + (/[zZ]|[+-]\d\d:?\d\d$/.test(when) ? '' : 'Z'));
  };
  // how long ago a time was, as 3 hours ago, or with short as 3h
  ui.ago = function (when, short) {
    var s = (Date.now() - ui.when(when).getTime()) / 1000;
    if (isNaN(s)) return '';
    var steps = [[60, 'second', 's'], [60, 'minute', 'm'], [24, 'hour', 'h'], [7, 'day', 'd'], [4.35, 'week', 'w'], [12, 'month', 'mo'], [Infinity, 'year', 'y']];
    for (var i = 0; i < steps.length; i++) {
      if (s < steps[i][0]) { var v = Math.max(1, Math.floor(s)); return short ? v + steps[i][2] : v + ' ' + steps[i][1] + (v === 1 ? '' : 's') + ' ago'; }
      s /= steps[i][0];
    }
  };
  ui.chip.role = role;
  // a resource's own chip from its urn, as its kind draws one: a ticket, or a src file with its icon; null for any other, a symbol's or a line's included
  ui.chip.urn = function (urn, o) {
    o = o || {};
    var T = window.tkt, u = T.urn && T.urn.parse(urn), ticket = /^urn:tkt:ticket:([0-9a-f]+)$/.exec(urn || '');
    if (ticket) return ui.ticket({ id: ticket[1], title: o.title, home: '' });
    var parts = u && u.kind === 'src' && !/[#;]/.test(urn) && T.urn.split(u.id);
    if (!parts || !parts[2]) return null;
    return ui.src({ id: u.id, provider: parts[0], path: parts[2], href: T.ref ? T.ref.href(u) : '' });
  };
  // a chip's own small dim icon buttons at its end, a flat stand-in for a submenu; Left and Right move among them
  ui.chip.inline = function (chip, buttons) {
    if (!buttons.length) return chip;
    var box = document.createElement('span');
    box.className = 'tkt-chip-inline';
    box.dataset.tktKeys = 'ArrowLeft ArrowRight';
    buttons.forEach(function (b) {
      b.tabIndex = -1;
      b.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); });
    });
    box.addEventListener('keydown', function (e) {
      var list = [].slice.call(box.children), i = list.indexOf(document.activeElement);
      if (i < 0 || ['ArrowLeft', 'ArrowRight'].indexOf(e.key) < 0) return;
      e.preventDefault(); e.stopPropagation();
      if (e.key === 'ArrowRight' && i < list.length - 1) list[i + 1].focus();
      else if (e.key === 'ArrowLeft') (i ? list[i - 1] : box.closest('[role=menuitem]') || list[0]).focus();
    });
    box.append.apply(box, buttons);
    chip.append(box);
    return chip;
  };

  // a menu's flat row holding a chip: a click or Enter on the row runs its primary inline button, Right goes into its buttons, Up and Down stay the menu's
  ui.chip.menuRow = function (chip) {
    var row = document.createElement('span'), primary = chip.querySelector('.tkt-chip-inline > [data-primary]');
    row.className = 'tkt-chip-menurow';
    row.setAttribute('role', 'menuitem');
    row.tabIndex = -1;
    row.append(chip);
    if (primary) row.dataset.primary = primary.title;
    // the row's tooltip: the chip's own, then what a click on the row runs
    row.title = [chip.title || chip.textContent.trim(), primary && 'Click: ' + primary.title].filter(Boolean).join('\n');
    if (chip.querySelector('.tkt-chip-inline')) row.dataset.tktKeys = 'ArrowRight Enter';
    row.addEventListener('click', function (e) {
      if (primary && !e.target.closest('.tkt-chip-inline > *')) primary.click();
    });
    row.addEventListener('keydown', function (e) {
      var first = row.querySelector('.tkt-chip-inline > *');
      if (e.target !== row || !first || ['ArrowRight', 'Enter', ' '].indexOf(e.key) < 0) return;
      e.preventDefault(); e.stopPropagation();
      if (e.key === 'ArrowRight' || !primary) first.focus(); else primary.click();
    });
    return row;
  };

  // a clock and how long ago the time given was, its tooltip how long ago and when, its tone how recent: a day, a week, a month, else older; verb names the event, Updated by default
  ui.chip.timestamp = function (when, verb) {
    var days = (Date.now() - ui.when(when)) / 864e5, box = document.createElement('span'), text = document.createElement('span');
    box.className = 'tkt-chip-timestamp ' + (isNaN(days) ? 'tkt-tone-info' : days < 1 ? 'tkt-tone-success' : days < 7 ? 'tkt-tone-info' : days < 30 ? 'tkt-tone-warning' : 'tkt-chip-timestamp-old');
    box.setAttribute('role', 'img');
    box.title = ui.ago(when) ? ui.ago(when) + ', at ' + when + ' UTC' : String(when);
    box.setAttribute('aria-label', (verb || 'Updated') + ' ' + (ui.ago(when) || when));
    text.className = 'tkt-chip-ago';
    text.textContent = ui.ago(when, true);
    box.append(ui.icon('clock'), text);
    return box;
  };
  ui.svc = function (o) { return ui.chip('service', o); };
  function statusDot(status) {
    var dot = document.createElement('span'), tip = 'Status: ' + (status || 'none');
    dot.className = 'tkt-ticket-status';
    dot.setAttribute('data-v', String(status || '').toLowerCase());
    dot.setAttribute('role', 'img');
    dot.setAttribute('aria-label', tip);
    dot.title = tip;
    return dot;
  }
  // a resource chip's sides: what it is on the left, then its right side's groups, each led by a faint bar; how many parts it has
  function grouped(el, lhs, groups) {
    var rhs = [], parts = lhs.length;
    groups.filter(function (g) { return g.length; }).forEach(function (g, i) {
      if (i || lhs.length) rhs.push(Object.assign(document.createElement('span'), { className: 'tkt-chip-sep', textContent: '|' }));
      rhs.push.apply(rhs, g);
      parts += g.length;
    });
    sides(el, lhs, rhs);
    return parts;
  }

  // a chip's tags, the last of its right side: their icon, then the editor when spec is given, else the words, each one passed through each when given
  function tagsPart(id, tags, spec, each) {
    var words = [].concat(tags || []).join(' ').split(/\s+/).filter(Boolean);
    if (!spec && !words.length) return [];
    var ti = ui.icon('tags'), g;
    ti.classList.add('tkt-ticket-tags-icon');
    if (spec) return [ti, tagsEditor(id, tags, spec)];
    g = document.createElement('span');
    g.className = 'tkt-ticket-tags';
    if (!each) g.textContent = words.join(' ');
    else words.forEach(function (w, i) { var tg = document.createElement('span'); tg.textContent = w; g.append(i ? ' ' : '', each(tg, w)); });
    return [ti, g];
  }

  // the tags as a text box that reads as plain tags until clicked, saved on enter
  function tagsEditor(id, tags, spec) {
    var box = document.createElement('input'), was = [].concat(tags || []).join(' ').split(/\s+/).filter(Boolean).join(' ');
    box.className = 'tkt-ticket-tags tkt-ticket-tags-edit';
    box.value = was;
    box.placeholder = 'no tags';
    box.title = 'Tags: click to edit, Enter to save, Esc to cancel';
    box.setAttribute('aria-label', 'Tags');
    box.spellcheck = false;
    ['click', 'pointerdown'].forEach(function (t) { box.addEventListener(t, function (e) { e.stopPropagation(); }); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); box.blur(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); box.value = was; box.blur(); }
    });
    box.addEventListener('change', function () {
      var want = box.value.split(/\s+/).filter(Boolean), rpc = window.tkt && window.tkt.rpc;
      box.disabled = true;
      var saving = spec.save ? Promise.resolve(spec.save(want, 'tags', id))
        : rpc ? rpc.call('tkt.tag', { id: id, tags: want }, { success: id.slice(0, 10) + ' tags saved', error: 'Could not set tags' }).then(function (r) { return r.tags; })
        : Promise.reject(new Error('no jsonrpc'));
      saving.then(function (got) { was = [].concat(got || want).join(' '); box.value = was; }, function () { box.value = was; })
        .then(function () { box.disabled = false; });
    });
    return box;
  }
  // a read-only field's part as a link to its filter url, the value put in the url's placeholder; without a url the part stays as it is
  function filtered(part, f, v, url) {
    if (!url) return part;
    var a = document.createElement('a'), name = f[0].toUpperCase() + f.slice(1);
    a.className = 'tkt-ticket-filter';
    a.href = String(url).replace('{v}', encodeURIComponent(v));
    part.title = name + ' ' + String(v).replace(/_/g, ' ') + ': click for the tickets with it';
    a.setAttribute('aria-label', part.title);
    ['click', 'pointerdown'].forEach(function (t) { a.addEventListener(t, function (e) { e.stopPropagation(); }); });
    a.append(part);
    return a;
  }
  // a ticket's open blockers, each with an id and title, as one small red mark whose tooltip lists them
  ui.blockedMark = function (list) {
    var tip = [].concat(list || []).filter(function (b) { return b && b.id; }).map(function (b) {
      var bt = String(b.title || '');
      if (bt.length > 60) bt = bt.slice(0, 59) + '…';
      return 'Blocker::' + String(b.id).toLowerCase().slice(0, 6) + (bt ? ': ' + bt : '');
    }).join('\n');
    if (!tip) return null;
    var m = document.createElement('span');
    m.className = 'tkt-mark tkt-blocked';
    m.title = tip;
    m.append(ui.icon('alert-triangle'));
    return m;
  };
  // a ticket chip from a ticket's json: id (or tkt_id, tkt_uuid), title, tags, status, severity, type, subsystem, foundin, blocked, copy, jump, edit, filter, label, comments, close, marks, short; it carries the ticket marker unless mark is false
  ui.ticket = function (o) {
    var id = String(o.id || o.tkt_id || o.tkt_uuid || '').toLowerCase(), el = document.createElement('span');
    var home = o.home != null ? o.home : HOME;
    var link = document.createElement('a'), mark = o.mark !== false;
    el.className = mark ? 'tkt-wgt tkt-ticket tkt-ticket-chip' : 'tkt-wgt tkt-ticket-chip';
    if (mark) el.setAttribute('data-tkt-id', id);
    markUrn(el, 'ticket', id, false);
    link.className = 'tkt-wgt-label';
    link.href = ticketHref(home, id);
    link.textContent = id.slice(0, o.short ? 6 : 10);
    if (o.short) link.title = id;
    // it reads: clip, id, blockers, severity, type in subsystem is status, title | found, views, comments | jobs, close | tags
    var lhs = id && o.label !== false ? [link] : [], rhs = [];
    // with copy set, a clipboard button before the id copies it in full
    if (id && o.copy) {
      var cb = ui.copyButton(id, 'Copy ticket id');
      cb.classList.add('tkt-ticket-copy');
      ['click', 'pointerdown'].forEach(function (t) { cb.addEventListener(t, function (e) { e.stopPropagation(); }); });
      lhs.unshift(cb);
    }
    // with open set, an external-link icon first of all goes to the ticket's own page
    if (id && o.open) {
      var out = ui.iconButton('external-link', 'Open ' + (o.title || id) + ' on its own page', ticketHref(home, id));
      out.classList.add('tkt-ticket-open');
      out.addEventListener('click', function (e) { e.stopPropagation(); });
      lhs.unshift(out);
    }
    // with jump set, the ticket icon first of all is the link to its page, for a chip drawn without its id
    if (id && o.jump) {
      var to = document.createElement('a'), tip = 'Ticket: Open: ' + (o.title || id);
      to.className = 'tkt-ui-iconbtn tkt-ticket-jump';
      to.href = ticketHref(home, id);
      to.title = tip;
      to.setAttribute('aria-label', tip);
      to.append(ui.kindIcon('ticket'));
      to.addEventListener('click', function (e) { e.stopPropagation(); });
      lhs.unshift(to);
    }
    var bm = ui.blockedMark(o.blocked);
    if (bm) lhs.push(bm);
    var own = ui.pageUrn && ui.pageUrn(), mine = own && own.kind === 'ticket' && own.id && (id.indexOf(own.id) === 0 || own.id.indexOf(id) === 0);
    var nb = id && !mine && ui.topo.mark('ticket', id);
    if (nb) lhs.push(nb);
    // its handle leads it, as every chip's icon does; icon false leaves it out
    if (o.icon) { var hi = ui.kindIcon('ticket'); hi.classList.add('tkt-ticket-icon'); hi.title = 'Ticket'; lhs.unshift(hi); }
    var edit = o.edit || {}, filter = o.filter || {}, sf = edit.severity || o.severity || !(edit.priority || o.priority) ? 'severity' : 'priority';
    // a field read only, a tinted label that links to the tickets sharing its value when filter names it; the status a colored dot, or a tinted label when label names it
    function shown(f) {
      var v = o[f];
      if (!v) return null;
      var s = document.createElement('span'), tint = f !== sf && (f !== 'status' || [].concat(o.label || []).indexOf('status') >= 0);
      if (f === 'status' && !tint) return filtered(statusDot(v), f, v, filter[f]);
      s.className = f === sf ? 'tkt-ticket-severity' : 'tkt-ticket-tint tkt-ticket-pick-' + f;
      s.setAttribute('data-v', String(v).toLowerCase());
      s.textContent = f === sf ? v : String(v).replace(/_/g, ' ');
      return filtered(s, f, v, filter[f]);
    }
    function word(text) { var w = document.createElement('span'); w.className = 'tkt-ticket-word'; w.textContent = text; return w; }
    // severity, type, any other field, then in its subsystem, is its status: each a dropdown when edit names it
    var rest = Object.keys(edit).filter(function (f) { return ['severity', 'priority', 'type', 'subsystem', 'status', 'tags', 'title'].indexOf(f) < 0; });
    [sf, 'type'].concat(rest, ['subsystem', 'status']).forEach(function (f) {
      var part = edit[f] ? picker(f) : shown(f);
      if (!part) return;
      if (f === 'subsystem') lhs.push(word('in'));
      if (f === 'status') lhs.push(word('is'));
      lhs.push(part);
    });
    // a closed ticket's resolution, shown only when the caller passes one
    if (o.resolution) {
      var rs = document.createElement('span');
      rs.className = 'tkt-ticket-tint tkt-ticket-resolution';
      rs.setAttribute('data-v', String(o.resolution).toLowerCase());
      rs.textContent = String(o.resolution).replace(/_/g, ' ');
      rs.title = 'Resolution: ' + rs.textContent;
      lhs.push(rs);
    }
    // a field in edit as a dropdown of its choices, saved by its save function or else through the jsonrpc plugin
    function picker(f) {
      var spec = edit[f], now = o[f] || '', pick = document.createElement('select');
      // every dropdown is a tinted label in its current value's color, as the read-only severity label is
      var sev = f === 'severity' || f === 'priority';
      function paint(v) {
        if (v) pick.setAttribute('data-v', String(v).toLowerCase()); else pick.removeAttribute('data-v');
      }
      pick.className = 'tkt-ticket-field tkt-ticket-tint ' + (sev ? 'tkt-ticket-severity' : 'tkt-ticket-pick-' + f);
      pick.dataset.field = f;
      paint(now);
      pick.setAttribute('aria-label', f[0].toUpperCase() + f.slice(1));
      pick.title = pick.getAttribute('aria-label') + ': click to change';
      if (!now) pick.add(new Option('—', '', true, true));
      [].concat(spec.choices || []).concat(now && (spec.choices || []).indexOf(now) < 0 ? [now] : []).forEach(function (s) {
        pick.add(new Option(String(s).replace(/_/g, ' '), s, s === now, s === now));
      });
      ['click', 'pointerdown'].forEach(function (t) { pick.addEventListener(t, function (e) { e.stopPropagation(); }); });
      pick.addEventListener('change', function () {
        var want = pick.value, set = { id: id };
        set[f] = want;
        pick.disabled = true;
        paint(want);
        var rpc = window.tkt && window.tkt.rpc;
        var saving = spec.save ? Promise.resolve(spec.save(want, f, id))
          : rpc ? rpc.call('tkt.set', set, { success: id.slice(0, 10) + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
          : Promise.reject(new Error('no jsonrpc'));
        saving.then(function () { now = want; }, function () { pick.value = now; paint(now); })
          .then(function () { pick.disabled = false; });
      });
      return pick;
    }
    if (o.title || edit.title) {
      var t = document.createElement('span');
      t.className = 'tkt-ticket-title';
      t.classList.toggle('tkt-ticket-closed', /^closed$/i.test(o.status || ''));
      t.textContent = o.title || '';
      // a title cut short says the whole of itself on hover
      t.addEventListener('mouseenter', function () { if (t.scrollWidth > t.clientWidth) t.title = t.textContent; });
      lhs.push(t);
    }
    // with title in edit, the title is edited in place, saved by its save function or else through the jsonrpc plugin
    if (edit.title) {
      t.classList.add('tkt-ticket-title-edit');
      // with byHand, it stays shut until the chip's editTitle opens it
      el.editTitle = editText(t, 'Title', function (want) {
        var rpc = window.tkt && window.tkt.rpc;
        return edit.title.save ? edit.title.save(want, id)
          : rpc ? rpc.call('tkt.set', { id: id, title: want }, { success: 'Title saved', error: 'Could not set the title' })
          : Promise.reject(new Error('no jsonrpc'));
      }, edit.title.byHand);
      ['click', 'pointerdown'].forEach(function (ty) { t.addEventListener(ty, function (e) { e.stopPropagation(); }); });
    }
    // the commit or src file it was found in, as a small icon that copies the full value
    if (o.foundin) {
      var fi = String(o.foundin), src = /^urn:tkt:src:/.test(fi);
      var fs = src ? fi.split(':').slice(5).join(':').split('/').pop() : fi.slice(0, 10);
      var fb = ui.iconButton(src ? 'file-text' : 'git-branch', 'Found in ' + fs);
      fb.classList.add('tkt-ticket-foundin');
      fb.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      fb.addEventListener('click', function (e) {
        e.stopPropagation();
        e.preventDefault();
        ui.copy(fi).then(function (ok) { ui.toast(ok ? 'Copied ' + fs : 'Could not copy ' + fi, ok ? 'success' : 'danger', 2000); });
      });
      rhs.push(fb);
    }
    if (o.mtime) rhs.unshift(ui.chip.timestamp(o.mtime));
    if (o.marks) rhs.push(o.marks);
    // with comments set, an icon that jumps to them, its count in the tooltip: green when the ticket has some, dimmed when it has none
    if (o.comments) {
      var nc = +o.comments.count || 0, cb = ui.iconButton('message-2-down', 'Jump to ' + nc + ' comment' + (nc === 1 ? '' : 's'), nc && o.comments.href);
      cb.classList.add('tkt-ticket-comments');
      if (nc) ['click', 'pointerdown'].forEach(function (t) { cb.addEventListener(t, function (e) { e.stopPropagation(); }); });
      else cb.disabled = true;
      rhs.push(cb);
    }
    // what runs on it: its job marks, then a red mark that escalates: close on an open ticket, remove on a closed one, inert when nothing is wired for the step
    var acts = o.jobMarks ? [o.jobMarks] : [];
    var shut = /^closed$/i.test(o.status || ''), step = shut ? o.remove : o.close;
    if (id && (typeof o.close === 'function' || typeof o.remove === 'function')) {
      var xb = ui.iconButton(shut ? 'trash' : 'pentagon-x', shut ? 'Delete Ticket' : 'Close Ticket');
      xb.classList.add('tkt-ticket-close');
      xb.disabled = typeof step !== 'function';
      xb.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      xb.addEventListener('click', function (e) {
        e.stopPropagation();
        e.preventDefault();
        xb.disabled = true;
        Promise.resolve(step(id)).then(function () { if (t && !shut) t.classList.add('tkt-ticket-closed'); }, function () { xb.disabled = false; });
      });
      acts.push(xb);
    }
    var parts = grouped(el, lhs, [rhs, acts, tagsPart(id, o.tags, edit.tags, filter.tags && function (tg, w) { return filtered(tg, 'tag', w, filter.tags); })]);
    // a chip of one part, as a report cell's status or severity, draws no box around it
    if (parts === 1) el.classList.add('tkt-wgt-solo');
    if (mark && ui.focused && ui.focused(id)) ui.pulse(el, { mode: 'agent', on: true });
    return el;
  };
  // a server drawn span.tkt-ticket-chip with the ticket's json in data-ticket becomes the chip; its own link is the fallback
  function jsonChips(sel, key, build) {
    document.querySelectorAll(sel + '[data-' + key + ']:not([data-built])').forEach(function (el) {
      var chip;
      try { chip = build(JSON.parse(el.dataset[key])); } catch (e) { return; }
      chip.setAttribute('data-built', '');
      chip.setAttribute('data-' + key, el.dataset[key]);
      el.replaceWith(chip);
    });
  }
  ui.ticketChips = function () { jsonChips('span.tkt-ticket-chip', 'ticket', ui.ticket); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.ticketChips); else ui.ticketChips();

  // a line of text edited in place: enter or leaving it saves, escape puts it back, and an empty line is refused; byHand leaves it shut until the returned function opens it
  function editText(el, what, save, byHand) {
    var was = el.textContent, idle = byHand ? 'false' : 'plaintext-only';
    el.contentEditable = idle;
    el.spellcheck = true;
    if (!byHand) el.title = what + ': click to edit';
    // an edit starts from the text as it stands, which a run may have rewritten since
    el.addEventListener('focus', function () { was = el.textContent; });
    el.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); el.blur(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); el.textContent = was; el.blur(); }
    });
    el.addEventListener('blur', function () {
      var want = el.textContent.replace(/\s+/g, ' ').trim();
      if (!want || want === was) { el.textContent = was; el.contentEditable = idle; return; }
      el.textContent = want;
      el.contentEditable = 'false';
      Promise.resolve().then(function () { return save(want); })
        .then(function () { was = want; }, function () { el.textContent = was; })
        .then(function () { el.contentEditable = idle; });
    });
    return function () {
      el.contentEditable = 'plaintext-only';
      el.focus();
      getSelection().selectAllChildren(el);
    };
  }
  // a wiki page renamed through the wiki plugin, which retires the old name and keeps its history
  ui.wikiMove = function (name, want) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return Promise.reject(new Error('no jsonrpc'));
    return rpc.call('wiki.mv', { page: name, new_page: want }, { success: name + ' is now ' + want, error: 'Could not rename ' + name });
  };
  // a wiki page retired after a confirm, its history kept in fossil; true when it was deleted, false when declined
  ui.wikiDelete = function (name) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return Promise.reject(new Error('no jsonrpc'));
    return ui.dialog({ label: 'Delete Page', text: 'Delete ' + name + '?', warn: 'It is retired, and its history stays in fossil.', go: 'Delete', danger: true }).then(function (said) {
      if (!said) return false;
      return rpc.call('wiki.rm', { page: name }, { success: name + ' deleted', error: 'Could not delete ' + name }).then(function () { return true; });
    });
  };
  // a wiki chip from a page's json: name, and title, date, href, home, edit, marks, archive, remove, templateLamp with template; the icon is left out when icon is false, and with jump it is the link to the page, for a chip drawn without its name
  ui.wiki = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [], edit = o.edit || {}, name = o.name;
    var home = o.home != null ? o.home : HOME;
    el.className = 'tkt-wgt tkt-wiki-chip';
    el.setAttribute('data-wiki-name', o.name);
    markUrn(el, 'wiki', o.name);
    if (o.icon !== false) {
      var i = ui.kindIcon('wiki'), to = o.jump && document.createElement('a');
      i.classList.add('tkt-wiki-icon');
      if (to) {
        to.className = 'tkt-ui-iconbtn tkt-wiki-jump';
        to.href = o.href || wikiHref(home, o.name);
        to.title = 'Wiki: Open: ' + (o.title || o.name);
        to.setAttribute('aria-label', to.title);
        to.append(i);
        to.addEventListener('click', function (e) { e.stopPropagation(); });
      }
      lhs.push(to || i);
    }
    link.className = 'tkt-wgt-label';
    link.href = o.href || wikiHref(home, o.name);
    link.textContent = o.name;
    if (o.label !== false) lhs.push(link);
    // with copy set, a clipboard button before the name copies it
    if (o.copy) {
      var cp = ui.copyButton(o.name, 'Copy page name');
      cp.classList.add('tkt-wiki-copy');
      ['click', 'pointerdown'].forEach(function (t) { cp.addEventListener(t, function (e) { e.stopPropagation(); }); });
      lhs.splice(o.icon !== false ? 1 : 0, 0, cp);
    }
    if (o.templateLamp) lhs.push(templateLamp(home, o.name, o.template || (o.lineage && o.lineage.template)));
    if (o.singleton != null && /^templates\//.test(o.name)) lhs.push(ui.wikiSingleton(o.singleton, edit.singleton));
    if (o.lineage) lhs.push.apply(lhs, lineageMarks(home, o.lineage.template, o.lineage.parent, o.name, o.lineage.kids).slice(o.templateLamp ? 1 : 0));
    // with name in edit, the name is edited in place instead of followed, saved by its save function or else as a rename
    if (edit.name) {
      link.classList.add('tkt-wiki-name-edit');
      el.editTitle = editText(link, 'Page name', function (want) {
        return Promise.resolve(edit.name.save ? edit.name.save(want, name) : ui.wikiMove(name, want)).then(function () {
          if (!o.href) link.href = wikiHref(home, want);
          el.setAttribute('data-wiki-name', want);
          markUrn(el, 'wiki', want);
          name = want;
        });
      }, edit.name.byHand);
      link.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); });
      link.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
    }
    if (o.title && (o.title !== o.name || o.label === false)) { var t = document.createElement('span'); t.className = 'tkt-wiki-title'; t.textContent = o.title; lhs.push(t); }
    if (o.date || o.mtime) rhs.push(ui.chip.timestamp(o.date || o.mtime));
    if (o.marks) rhs.push(o.marks);
    // as a ticket's, a red mark that escalates: archive on a live page, remove on an archived one, inert when nothing is wired for the step
    var acts = o.jobMarks ? [o.jobMarks] : [];
    var shelved = /^Archive\//.test(name), step = shelved ? o.remove : o.archive;
    if (typeof o.archive === 'function' || typeof o.remove === 'function') {
      var xb = ui.iconButton(shelved ? 'trash' : 'pentagon-x', shelved ? 'Delete Page' : 'Archive Page');
      xb.classList.add('tkt-wiki-close');
      xb.disabled = typeof step !== 'function';
      xb.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      xb.addEventListener('click', function (e) {
        e.stopPropagation();
        e.preventDefault();
        xb.disabled = true;
        Promise.resolve(step(name)).then(function (done) { if (done === false) xb.disabled = false; }, function () { xb.disabled = false; });
      });
      acts.push(xb);
    }
    // as a ticket's: when and where it shows, then what runs on it, then its tags, which live in its metadata
    grouped(el, lhs, [rhs, acts, tagsPart(name, o.tags, edit.tags && { save: edit.tags.save || function (want) { return ui.wikiTags(name, want); } })]);
    return el;
  };
  // a wiki page's tags set in its metadata, or the key removed when there are none; the tags after
  ui.wikiTags = function (name, want) {
    var rpc = window.tkt && window.tkt.rpc, msg = { success: name + ' tags saved', error: 'Could not set tags' };
    if (!rpc) return Promise.reject(new Error('no jsonrpc'));
    var call = want.length ? rpc.call('wiki.meta_set', { page: name, meta: { tags: want } }, msg) : rpc.call('wiki.meta_rm', { page: name, keys: ['tags'] }, msg);
    return call.then(function (m) { return (m && m.tags) || []; });
  };
  // a forum chip from a post's json: id, and title, reply, author, date, href, home; the icon is left out when icon is false
  ui.forum = function (o) {
    var id = String(o.id || '').toLowerCase(), el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [];
    var home = o.home != null ? o.home : HOME;
    el.className = 'tkt-wgt tkt-forum-chip';
    el.setAttribute('data-forum-id', id);
    if (o.icon !== false) { var i = o.reply ? ui.icon('message-circle') : ui.kindIcon('forum'); i.classList.add('tkt-forum-icon'); i.title = o.reply ? 'Reply' : 'Post'; lhs.push(i); }
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/forumpost/' + id;
    link.textContent = id.slice(0, 10);
    lhs.push(link);
    if (o.title) { var t = document.createElement('span'); t.className = 'tkt-forum-title'; t.textContent = (o.reply ? 'Re: ' : '') + o.title; lhs.push(t); }
    if (o.author) { var a = document.createElement('span'); a.className = 'tkt-forum-author'; a.textContent = o.author; rhs.push(a); }
    if (o.date || o.mtime) rhs.push(ui.chip.timestamp(o.date || o.mtime));
    return sides(el, lhs, rhs);
  };
  // a report chip from a report's json: id, title, rn, href, home; its edit and copy are fossil's own pages, and the label is left out when label is false
  ui.report = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [];
    var home = o.home != null ? o.home : HOME;
    el.className = 'tkt-wgt tkt-report-chip';
    markUrn(el, 'report', o.id);
    if (o.icon !== false) lhs.push(ui.icon('list-details'));
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/report/' + o.id;
    link.textContent = o.title || o.id;
    if (o.label !== false) lhs.push(link);
    if (o.rn != null) rhs.push(ui.iconButton('pencil', 'Edit ' + (o.title || o.id), home + '/rptedit?rn=' + o.rn), ui.iconButton('square-dashed-plus', 'Copy ' + (o.title || o.id), home + '/rptnew?rn=' + o.rn));
    return sides(el, lhs, rhs);
  };
  // the one mark for a neighborhood, on the topology chip and on every link to a neighborhood graph, at rest on its still
  var TOPO_MARK = { name: 'poly-stella-octangula-spin-fast', look: { color: 'currentColor', glow: 'bright hover', shade: 'pencil' } };
  function topoMark(o) { return ui.icon(TOPO_MARK.name, Object.assign({}, TOPO_MARK.look, o)).stop(); }
  // a link to a resource's neighborhood graph, asking nothing until it is clicked, so it is cheap on every row of a list
  ui.topo = ui.topo || {};
  ui.topo.mark = function (kind, id, page) {
    var Urn = window.tkt && window.tkt.urn && window.tkt.urn.Urn;
    if (!Urn && !page) return null;
    // a page given, such as a file's, is where its graph lives, as a urn gives no page for every kind
    var src = page ? page + '/topo.json' : new Urn(kind, id, 'topo').href() + '.json', btn = ui.iconButton(TOPO_MARK.name, 'Topology: ' + kind + ': ' + id, (page || new Urn(kind, id).href()) + '?view=topo');
    btn.replaceChildren(topoMark());
    btn.classList.add('tkt-view-neighborhood');
    btn.addEventListener('click', function (e) {
      var draw = topoWindow();
      e.stopPropagation();
      if (!draw || e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      draw({ src: src, label: 'Topo' });
    });
    return btn;
  };
  // the neighborhood's widgets: its chip here, its graph views as the planner's topo adds them over the plain graph's
  ui.topo = ui.topo || {};
  function topoWindow() {
    // in a frame, such as a trace docked in a console, the window opens over the whole page instead
    var top = null;
    try { top = window.top !== window && window.top.tktUi; } catch (e) { top = null; }
    var u = top || ui, t = u.topo && u.topo.graph, g = u.graph;
    return t && t.modal || g && g.modal || top && (ui.topo.graph && ui.topo.graph.modal || ui.graph && ui.graph.modal);
  }
  // a resource's neighborhood as a chip: its depth in hops and its count of neighbors, and where compactNeighborhood is asked, with a urn, a button that runs that action
  ui.topo.chip = function (o) {
    var el = document.createElement('span'), label = document.createElement('span'), rhs = [];
    var mark = topoMark({ size: 20, fit: 18, disabled: !!o.disabled }), lhs = [mark];
    if (o.play !== false) mark.play();
    el.addEventListener('mouseenter', function () { mark.play(); });
    var total = o.total || 0, depth = o.depth || 1;
    function part(name, text) { var s = document.createElement('span'); s.className = 'tkt-topology-' + name; s.textContent = text; return s; }
    el.className = 'tkt-wgt tkt-wgt-bare tkt-wgt-compact tkt-topology-chip';
    label.className = 'tkt-wgt-label';
    label.title = total + ' neighbor' + (total === 1 ? '' : 's') + ' within ' + depth + ' hop' + (depth === 1 ? '' : 's');
    if (o.disabled) {
      el.classList.add('is-disabled');
      el.setAttribute('aria-disabled', 'true');
      el.title = 'Drag resource here to view topology';
      label.append(part('punct', '('), part('depth', '–'), part('punct', ')'), part('punct', ':'), part('count', '–'));
      return sides(el, lhs.concat(label), rhs);
    }
    var draw = o.draw || topoWindow(), drawn = (o.graph || o.src) && draw, levels = drawn && o.zooms !== false && ui.topo.graph && ui.topo.graph.zooms;
    function show(zoom) { draw({ data: zoom && o.src ? null : o.graph, src: o.src, label: 'Topo', zoom: zoom }); }
    var depthPart = part('depth', depth);
    // the depth, where its graph is drawn at zoom levels, a menu of them, each opening the graph at its level
    if (levels && levels.length) {
      var menu = document.createElement('span'), list = document.createElement('span'), pick = document.createElement('button');
      menu.className = 'tkt-topology-zooms';
      pick.type = 'button';
      pick.className = 'tkt-topology-open tkt-topology-depth';
      pick.textContent = depth;
      pick.title = 'Zoom: pick a level to open its graph';
      ui.menu.drop(menu, pick, list);
      levels.forEach(function (z) {
        var item = document.createElement('button');
        item.type = 'button';
        item.className = 'tkt-topology-zoom';
        item.setAttribute('role', 'menuitem');
        item.title = z[2] || '';
        item.append(part('level', z[0] + ':'), ' ', z[1]);
        item.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); menu.shut(); show(z[0]); });
        list.append(item);
      });
      depthPart = menu;
    }
    label.append(part('punct', '('), depthPart, part('punct', ')'), part('punct', ':'), part('count', total));
    // with its graph's json or address, the icon one button that opens the graph in a modal, as a topology where one is drawn so
    if (drawn) {
      var open = document.createElement('button');
      open.type = 'button';
      open.className = 'tkt-topology-open';
      open.title = label.title + ': click to open its graph';
      open.append.apply(open, lhs);
      open.addEventListener('click', function (e) { e.preventDefault(); show(); });
      lhs = [open];
    }
    lhs.push(label);
    if (o.compactNeighborhood && o.urn && o.total > 1 && ui.runUrn) {
      var btn = ui.iconButton('fold-neighborhood', 'Compact Neighborhood');
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        if (btn.disabled) return;
        ui.ask({ label: 'Compact Neighborhood', text: 'Merge the neighbors, at most 3 at a time, into the most recently updated of each group; the rest are closed as OBE', go: 'Compact' }).then(function (said) {
          if (!said) return;
          ui.busy(btn, true);
          ui.runUrn(o.urn + ';tool=self:compact_neighborhood', { label: 'Compact Neighborhood' }).then(function (res) {
            ui.busy(btn, false);
            if (res) ui.pageWritten();
          });
        });
      });
      rhs.push(btn);
    }
    return sides(el, lhs, rhs);
  };
  ui.reportChips = function () { jsonChips('span.tkt-report-chip', 'report', ui.report); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.reportChips); else ui.reportChips();
  // an action chip from an action's row in the jobs plugin's data-api: id, label, icon, scope, command, href, home; a project action's icon is the button that runs it
  ui.action = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), scope = document.createElement('span'), lhs = [];
    var home = o.home != null ? o.home : HOME, id = o.id || o.name, label = o.label || id;
    el.className = 'tkt-wgt tkt-action-chip';
    markUrn(el, 'action', id);
    if (o.icon) {
      var img = document.createElement('img'), run = o.scope === 'project' && document.createElement('button');
      img.className = 'tkt-action-icon';
      img.src = 'https://cdn.jsdelivr.net/npm/@tabler/icons@3.19.0/icons/outline/' + encodeURIComponent(o.icon) + '.svg';
      img.alt = '';
      // a project action's icon is its run button, started as the jobs plugin's own buttons start one
      if (run) {
        run.type = 'button';
        run.className = 'tkt-ui-iconbtn tkt-action-run';
        run.title = 'Run: ' + label;
        run.setAttribute('aria-label', run.title);
        run.append(img);
        run.addEventListener('click', function (e) {
          e.preventDefault(); e.stopPropagation();
          var jobs = window.tktActions;
          if (!jobs || !jobs.start) { ui.toast(label + ' needs the jobs plugin', 'danger'); return; }
          run.disabled = true;
          jobs.start(id, { label: label }).catch(function () {}).then(function () { run.disabled = false; });
        });
      }
      lhs.push(run || img);
    }
    link.className = 'tkt-wgt-label';
    link.href = o.href || home + '/ext/tkt/plugin/jobs/actions/' + encodeURIComponent(id);
    link.textContent = label;
    link.title = 'Action ' + id;
    lhs.push(link);
    if (o.scope) {
      scope.className = 'tkt-action-scope';
      scope.dataset.v = o.scope;
      scope.textContent = o.scope;
      scope.title = 'Runs on: ' + o.scope;
      lhs.push(scope);
    }
    if (o.command) {
      var cmd = document.createElement('code');
      cmd.className = 'tkt-action-command';
      cmd.textContent = cmd.title = o.command;
      lhs.push(cmd);
    }
    return sides(el, lhs, []);
  };
  ui.actionChips = function () { jsonChips('span.tkt-action-chip', 'action', ui.action); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.actionChips); else ui.actionChips();
  // a server drawn time.tkt-ago shows how long ago its datetime was, the time itself its tooltip
  ui.agoTimes = function () {
    document.querySelectorAll('time.tkt-ago[datetime]:not([data-built])').forEach(function (t) {
      var when = t.getAttribute('datetime');
      t.title = when + ' UTC';
      t.textContent = ui.ago(when) || when;
      t.setAttribute('data-built', '');
    });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.agoTimes); else ui.agoTimes();
  // a src chip from a file's listing json: id, path, provider, href, mtime, short; a folder by its folder flag or its count; its folder dimmed before its name
  ui.src = function (o) {
    var el = document.createElement('span'), link = document.createElement('a'), lhs = [], rhs = [], path = String(o.path || ''), cut = path.lastIndexOf('/');
    el.className = 'tkt-wgt tkt-src-chip';
    markUrn(el, 'src', o.id);
    var i = ui.icon(o.provider === 'git' ? 'git-branch' : 'file-text');
    i.classList.add('tkt-src-icon');
    i.title = o.provider || 'src';
    lhs.push(i);
    var dir = !!o.folder || o.count != null;
    if (dir) { var f = ui.icon('folder', 'git'); f.classList.add('tkt-src-icon', 'tkt-src-dir-icon'); f.title = 'folder'; lhs.push(f); }
    else {
      var base = path.slice(cut + 1).replace(/^\.+/, ''), dot = base.lastIndexOf('.');
      // its type by its extension, else by its whole name, as a Makefile has none
      var t = ui.kindIcon('src', path, dot > 0 ? base.slice(dot + 1).toLowerCase() + ' file' : base || 'file');
      t.classList.add('tkt-src-icon', 'tkt-src-file-icon');
      t.removeAttribute('aria-hidden');
      t.setAttribute('role', 'img');
      lhs.push(t);
    }
    link.className = 'tkt-wgt-label';
    link.href = o.href;
    if (cut >= 0) { var d = document.createElement('span'); d.className = 'tkt-src-folder'; d.textContent = o.short ? abbrevPath(path.slice(0, cut + 1)) : path.slice(0, cut + 1); link.append(d); }
    link.append(path.slice(cut + 1));
    link.title = o.id;
    lhs.push(link);
    var cp = ui.copyButton(path.slice(cut + 1), 'Copy file name');
    cp.classList.add('tkt-src-copy');
    ['click', 'pointerdown'].forEach(function (t) { cp.addEventListener(t, function (e) { e.stopPropagation(); }); });
    lhs.push(cp);
    if (o.count != null) lhs.push(Object.assign(document.createElement('span'), { className: 'tkt-src-count', textContent: '(' + o.count + (o.count === 1 ? ' item)' : ' items)') }));
    if (o.size != null) lhs.push(Object.assign(document.createElement('span'), { className: 'tkt-src-count', textContent: o.size + (o.size === 1 ? ' byte' : ' bytes') }));
    if (o.mtime) rhs.push(ui.chip.timestamp(o.mtime));
    if (o.marks) rhs.push(o.marks);
    if (o.jobMarks) rhs.push(o.jobMarks);
    return sides(el, lhs, rhs);
  };
  // a symbol chip: its kind, its scope dimmed before its name, then an at sign and its file at its lines, linked to them
  ui.symbol = function (o) {
    var chip = document.createElement('span'), name = String(o.name || ''), dot = name.lastIndexOf('.'), at = document.createElement('a');
    function part(cls, text) { return Object.assign(document.createElement('span'), { className: 'tkt-symbol-' + cls, textContent: text }); }
    chip.className = 'tkt-wgt tkt-symbol-chip';
    var i = ui.icon('braces');
    i.classList.add('tkt-symbol-icon');
    chip.append(i);
    i.title = 'Symbol';
    if (o.kind) chip.append(Object.assign(part('kind', o.kind + ':'), { title: 'Kind: ' + o.kind }));
    if (dot > 0) chip.append(Object.assign(part('scope', name.slice(0, dot + 1)), { title: 'Inside ' + name.slice(0, dot) }));
    chip.append(Object.assign(part('name', name.slice(dot + 1)), { title: o.nameTitle || name }));
    at.className = 'tkt-wgt-label tkt-symbol-at';
    at.href = o.href;
    at.title = 'Open ' + o.path + (o.line ? ' at line ' + o.line : '');
    at.textContent = '@' + String(o.path).split('/').pop() + (o.line ? ':' + o.line + (o.end && o.end !== o.line ? '-' + o.end : '') : '');
    chip.append(at);
    return chip;
  };
  ui.srcChips = function () { jsonChips('span.tkt-src-chip', 'src', ui.src); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.srcChips); else ui.srcChips();
  ui.forumChips = function () { jsonChips('span.tkt-forum-chip', 'forum', ui.forum); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.forumChips); else ui.forumChips();
  // a server drawn span.tkt-wiki-chip with the page's json in data-wiki becomes the chip
  ui.wikiChips = function () { jsonChips('span.tkt-wiki-chip', 'wiki', ui.wiki); };
  ui.pluginChips = function () { jsonChips('span.tkt-plugin-chip', 'plugin', function (o) { return ui.chip('plugin', o); }); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.pluginChips); else ui.pluginChips();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ui.wikiChips); else ui.wikiChips();

  // a link's address as fossil wrote it, before the hub's ingress shortened a ticket or wiki link to its route
  function longHref(a) {
    var h = a.getAttribute('href') || '', r = window.TKT_ROUTES || {};
    if (r.ticket && h.indexOf(r.ticket + '/') === 0) return '/tktview/' + h.slice(r.ticket.length + 1);
    if (r.wiki && h.indexOf(r.wiki + '?id=') === 0) return '/wiki?name=' + h.slice(r.wiki.length + 4);
    return h;
  }
  // links to fossil's ticket or wiki pages, in fossil's form or the hub's short one
  function ticketLinks() { var r = (window.TKT_ROUTES || {}).ticket; return 'a[href*="/tktview/"]' + (r ? ', a[href^="' + r + '/"]' : ''); }
  ui.ticketLinks = ticketLinks;
  function wikiLinks() { var r = (window.TKT_ROUTES || {}).wiki; return 'a[href*="/wiki?name="]' + (r ? ', a[href^="' + r + '?id="]' : ''); }

  // fossil's one ranked list of results splits into a list per kind, each under a heading with its count, keeping rank within it
  function searchKinds() { return [['tickets', 'Tickets', ticketLinks() + ', a[href*="/ext/tkt/plugin/ticket/"], .tkt-ticket-chip'], ['wiki', 'Wiki pages', wikiLinks() + ', a[href*="/ext/tkt/plugin/wiki/"], .tkt-wiki-chip'], ['forum', 'Forum posts', 'a[href*="/forumpost/"], .tkt-forum-chip'], ['commits', 'Commits', '.tkt-commit-chip'], ['other', 'Other', '*']]; }
  function searchGroups(commits) {
    var list = document.querySelector('.content ol:has(> li .snippet), .content ol:has(> li.tkt-search-hit)');
    if (list && list.classList.contains('tkt-search-grouped')) return;
    if (commits && commits.length) {
      var empty = document.querySelector('.content p.searchEmpty');
      if (!list) { list = document.createElement('ol'); (empty || document.querySelector('.content form') || document.querySelector('.content')).after(list); }
      if (empty) empty.remove();
      commits.forEach(function (row) { var li = document.createElement('li'); li.className = 'tkt-search-hit'; li.append(window.tkt.git.chip(row)); list.append(li); });
    }
    if (!list) return;
    var items = Array.prototype.slice.call(list.children), box = document.createElement('div');
    box.className = 'tkt-search-groups';
    searchKinds().forEach(function (k) {
      var mine = items.filter(function (li) { return li.parentNode === list && li.querySelector(k[2]); });
      if (!mine.length) return;
      var ol = document.createElement('ol');
      ol.className = 'tkt-search-grouped';
      ol.append.apply(ol, mine);
      box.append(ui.card({ label: k[1], meta: String(mine.length), kind: 'tkt-search-group', attrs: { 'data-kind': k[0] }, body: ol }));
    });
    list.replaceWith(box);
  }
  // on fossil's search page, each hit's link becomes its chip from the page's own json, which names each hit by its rank; hits it leaves out go
  ui.searchChips = function () {
    if (!/\/search$/.test(location.pathname)) return;
    var list = document.querySelector('.content ol:has(> li .snippet)'), items = list ? Array.prototype.slice.call(list.children) : [];
    var hold = ui.richHold(), url = location.pathname + (location.search ? location.search + '&' : '?') + 'format=json';
    fetch(url, { credentials: 'same-origin', cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : { hits: [], commits: [] }; }).then(function (data) {
      var kept = {};
      (data.hits || []).forEach(function (h) { kept[h.rank] = true; });
      if (data.hits) items.forEach(function (li, i) { if (!kept[i]) li.remove(); });
      (data.hits || []).forEach(function (h) {
        var li = items[h.rank], a = li && li.querySelector('a[href]'), chip = null;
        if (!a) return;
        if (h.kind === 'ticket' && h.ticket) chip = ui.ticket(h.ticket);
        else if (h.kind === 'wiki') chip = ui.wiki({ name: h.name, href: a.href, date: h.date });
        else if (h.kind === 'forum') chip = ui.forum({ id: h.id, href: a.href, title: h.title, reply: h.reply, author: h.author || '', date: h.date });
        if (!chip) return;
        li.classList.add('tkt-search-hit');
        a.replaceWith(chip);
      });
      return data.commits || [];
    }, function () { return []; }).then(function (commits) { searchGroups(commits); hold(); });
  };
  // deferred scripts run before DOMContentLoaded, so waiting for it lets the jsonrpc plugin's script load first
  if (document.readyState === 'complete') ui.searchChips(); else document.addEventListener('DOMContentLoaded', ui.searchChips);

  // the ticket preview: one modal for the page, its title, chip and fields edited in place through the jsonrpc plugin
  var preview = { dialog: null, changed: false, onClose: null };
  function previewChanged() { preview.changed = true; }
  // the preview drawn into a box of the page in place of its modal: closing empties the box and tells onClose
  function inline(box, onClose) {
    var wrap = document.createElement('div');
    wrap.className = 'tkt-preview tkt-preview-inline';
    return {
      replaceChildren: function () { wrap.replaceChildren.apply(wrap, arguments); box.replaceChildren(wrap); },
      showModal: function () {},
      close: function () { box.replaceChildren(); if (onClose) onClose(false); }
    };
  }
  // the preview's heading edited in place: enter or leaving it saves the title, escape puts it back
  function titleEditor(title, code) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!rpc) return;
    title.classList.add('tkt-preview-title-edit');
    editText(title, 'Title', function (want) {
      return rpc.call('tkt.set', { id: code, title: want }, { success: code + ' title saved', error: 'Could not set title' }).then(previewChanged);
    });
  }
  // the ticket's fields: those the chip edits go to it, the rest to a row of labeled dropdowns, then the actions plugin's menu
  var PREVIEW_FIELDS = ['status', 'type', 'severity', 'subsystem'], CHIP_FIELDS = ['type', 'severity', 'subsystem', 'status'];
  // a ticket's fields and tags, and each field's choices: those fossil's ticket setup lists, then any value in use that it leaves out
  ui.ticketFields = function (code, fields) {
    var id = String(code).replace(/[^0-9a-f]/g, '');
    fields = fields || PREVIEW_FIELDS;
    // the ticket plugin's json, since a ticket's own address is fossil's page, which gives none
    return dataOf(HOME + '/ext/tkt/plugin/ticket/' + id).then(function (t) {
      if (!t.fields) throw new Error('no single ticket ' + code);
      var row = { tags: t.fields.tags }, choices = {};
      fields.forEach(function (f) { row[f] = t.fields[f]; choices[f] = (t.choices || {})[f] || []; });
      return { row: row, choices: choices };
    });
  };
  function metaEditor(meta, code, home, onChip, onActions) {
    var rpc = window.tkt && window.tkt.rpc;
    return ui.ticketFields(code).then(function (got) {
      var row = got.row;
      function labeled(name, control) {
        var box = document.createElement('label'), tag = document.createElement('span');
        box.className = 'tkt-preview-fieldbox';
        tag.className = 'tkt-preview-fieldname';
        tag.textContent = name;
        box.append(tag, control);
        meta.append(box);
      }
      meta.replaceChildren();
      PREVIEW_FIELDS.forEach(function (f) {
        var names = got.choices[f], now = row[f] || '';
        if (!names.length) return;
        if (CHIP_FIELDS.indexOf(f) >= 0) { onChip(f, names, now); return; }
        var pick = document.createElement('select');
        pick.className = 'tkt-preview-field';
        pick.setAttribute('aria-label', f[0].toUpperCase() + f.slice(1));
        pick.title = pick.getAttribute('aria-label') + ': click to change';
        if (!now) pick.add(new Option('—', '', true, true));
        names.forEach(function (s) { pick.add(new Option(s.replace(/_/g, ' '), s, s === now, s === now)); });
        pick.addEventListener('change', function () {
          var want = pick.value, set = { id: code };
          set[f] = want;
          pick.disabled = true;
          rpc.call('tkt.set', set, { success: code + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
            .then(function () { now = want; previewChanged(); }, function () { pick.value = now; })
            .then(function () { pick.disabled = false; });
        });
        labeled(pick.getAttribute('aria-label'), pick);
      });
      onChip('tags', null, (row.tags || '').split(/\s+/).filter(Boolean).join(' '));
      // the ticket's action buttons from the actions plugin, kept hidden and run from a dropdown so its script still handles each submit
      return fetch(home + '/ext/tkt/plugin/jobs/buttons?ticket=' + code, { credentials: 'same-origin' })
        .then(function (r) { return r.ok ? r.text() : ''; })
        .then(function (t) {
          var held = document.createElement('div');
          held.hidden = true;
          held.innerHTML = t;
          var forms = held.querySelectorAll('.tkt-ui-actions form');
          if (!forms.length || !window.tktActionsMenu) return;
          onActions(window.tktActionsMenu(forms, { label: 'Run', align: 'right', className: 'tkt-preview-field' }));
          meta.append(held);
        }, function () {});
    });
  }
  // opens the preview for a ticket's json: id, and title, tags, severity, status to show while it loads; onClose hears whether anything was saved
  ui.ticketPreview = function (o) {
    var code = String(o.id || '').toLowerCase().slice(0, 10), home = o.home != null ? o.home : HOME;
    if (!preview.dialog && !o.into) {
      preview.dialog = ui.modal('tkt-preview');
      preview.dialog.addEventListener('close', function () {
        var hear = preview.onClose, changed = preview.changed;
        preview.onClose = null;
        preview.changed = false;
        if (hear) hear(changed);
      });
    }
    var dialog = o.into ? inline(o.into, o.onClose) : preview.dialog;
    if (!o.into) {
      preview.onClose = o.onClose || null;
      preview.changed = false;
    }
    var title = document.createElement('h3'), meta = document.createElement('p'), body = document.createElement('div');
    body.className = 'tkt-preview-body';
    title.textContent = o.title || code;
    meta.className = 'tkt-preview-meta';
    body.textContent = 'Loading…';
    var chipOpts = { id: code, tags: o.tags, severity: o.severity, status: o.status, home: home, mark: false, edit: {} };
    var chip = ui.ticket(chipOpts);
    // a field the chip edits is redrawn into it once its choices are known
    function onChip(f, names, now) {
      chipOpts[f] = now;
      chipOpts.edit[f] = {
        choices: names,
        save: function (want) {
          var set = { id: code };
          set[f] = want;
          if (f === 'tags') {
            return window.tkt.rpc.call('tkt.tag', { id: code, tags: want }, { success: code + ' tags saved', error: 'Could not set tags' })
              .then(function (r) { chipOpts.tags = (r.tags || want).join(' '); previewChanged(); return r.tags || want; });
          }
          return window.tkt.rpc.call('tkt.set', set, { success: code + ' ' + f + ' is now ' + want, error: 'Could not set ' + f })
            .then(function () {
              chipOpts[f] = want; previewChanged();
              // closing the ticket is done with it, so the preview goes too
              if (f === 'status' && want === 'Closed') dialog.close();
            });
        }
      };
      var next = ui.ticket(chipOpts);
      chip.replaceWith(next);
      chip = next;
    }
    var titleRow = document.createElement('div');
    titleRow.className = 'tkt-preview-titlerow';
    titleRow.append(title);
    var tools = [ui.copyButton(code, 'Copy id')];
    if (window.tkt && window.tkt.rpc) {
      var pen = ui.iconButton('pencil', 'Edit Description');
      pen.addEventListener('click', function () { ui.editDescription(code, body, function () { previewChanged(); load(); }); });
      tools.unshift(pen);
    }
    var head = ui.modalHeader(dialog, titleRow, {
      tools: tools,
      lead: [chip],
      href: ticketHref(home, code),
      hrefLabel: 'Open ticket'
    });
    dialog.replaceChildren(head, meta, body);
    dialog.showModal();
    // the site logo thinks until both the ticket and its editable fields have arrived, or loading failed
    function fetchTicket() {
      return fetch(home + '/ext/tkt/plugin/ui/ticket/' + code, { credentials: 'same-origin' })
        .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || r.statusText); return j; }); });
    }
    // the server sends the description as fossil drew it from markdown, already made safe; the plain text is the fallback
    function drawBody(j) {
      if (j.html) { body.innerHTML = j.html; ui.toc(body, { levels: 'h1, h2, h3, h4', compact: 1, improve: sectionImprover({ ticket: code }) }); } else body.textContent = j.body || '(no description)';
      if (window.tktMermaid) window.tktMermaid(body);
      if (window.Prism && window.Prism.highlightAllUnder) window.Prism.highlightAllUnder(body);
    }
    // the ticket's own cards, as its page draws them: its description and comments, made up by the same helpers as there
    function drawCards(j) {
      return fetch(home + '/tktview/' + code, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.text() : ''; }).then(function (text) {
        var page = new DOMParser().parseFromString(text, 'text/html');
        var cards = [].slice.call(page.querySelectorAll('.tkt-card-rsrc, .tkt-card-comment'));
        if (!cards.some(function (c) { return c.matches('.tkt-card-rsrc'); })) return drawBody(j);
        body.classList.add('tkt-preview-cards');
        body.replaceChildren.apply(body, cards.map(function (c) { return document.adoptNode(c); }));
        var desc = body.querySelector('.tkt-card-rsrc > .tkt-card-body');
        if (desc) ui.toc(desc, { levels: 'h1, h2, h3, h4', compact: 1, improve: sectionImprover({ ticket: code }) });
        ui.commentAuthors(body);
        ui.cardIcons(body);
        ui.commentChips(body);
        if (window.tktMermaid) window.tktMermaid(body);
        if (window.Prism && window.Prism.highlightAllUnder) window.Prism.highlightAllUnder(body);
        // other plugins make up the cards as they do on the ticket's page
        document.dispatchEvent(new CustomEvent('tkt-cards', { detail: { root: body, ticket: code } }));
      }, function () { drawBody(j); });
    }
    function load() { fetchTicket().then(drawCards, function (e) { ui.toast('Could not reload ' + code + ': ' + e.message, 'danger'); }); }
    ui.thinking(true, dialog);
    fetchTicket()
      .then(function (j) {
        title.textContent = j.title || o.title || code;
        titleEditor(title, code);
        drawCards(j);
        // without the jsonrpc plugin the row stays read-only: the ticket's status, severity and tags
        return metaEditor(meta, code, home, onChip, function (menu) { titleRow.append(menu); }).catch(function () {
          meta.textContent = (j.meta || []).join(' · ');
        });
      }, function (e) {
        // a modal sits above any toast, so the empty preview closes for the toast to be seen
        dialog.close();
        ui.toast('Could not load ' + code + ': ' + e.message, 'danger', 8000);
      })
      .then(function () { ui.thinking(false, dialog); }, function () { ui.thinking(false, dialog); });
    return dialog;
  };

  Object.assign(_, { allOf: allOf, chipFlags: chipFlags, dataOf: dataOf, editText: editText, extend: extend, figureSource: figureSource, jsonChips: jsonChips, longHref: longHref, markUrn: markUrn, sides: sides, ticketHref: ticketHref, ticketLinks: ticketLinks, wikiHref: wikiHref });
})();
