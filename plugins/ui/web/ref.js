// tkt.ref: text on any page, and in same-origin frames a provider allows, as typed links; providers resolve, ui links
(function () {
  var script = document.currentScript, BASE = script ? script.src.replace(/\/ref\.js(\?.*)?$/, '') : '/ext/tkt/plugin/ui';
  var SKIP = 'a, button, script, style, textarea, input, select, option, svg, title, [contenteditable], .tkt-no-ref, .tkt-ref-chip';
  // the bcp-14 key words, which count in capitals only; a negated one is one key word
  var BCP = /\b(?:(?:MUST|SHALL|SHOULD)(?:\s+NOT)?|NOT\s+RECOMMENDED|REQUIRED|RECOMMENDED|MAY|OPTIONAL)\b/g;
  var BCP_LEVELS = {
    'MUST': 'must', 'REQUIRED': 'must', 'SHALL': 'must', 'MUST NOT': 'must-not', 'SHALL NOT': 'must-not',
    'SHOULD': 'should', 'RECOMMENDED': 'should', 'SHOULD NOT': 'should-not', 'NOT RECOMMENDED': 'should-not',
    'MAY': 'may', 'OPTIONAL': 'may',
  };
  var painted = new WeakMap(), fresh = new WeakMap();
  var providers = [], done = new WeakSet(), watched = new WeakSet(), pending = [], queued = false, started = false;

  // the providers with a context, each asked for it once
  function ready() {
    return Promise.all(providers.map(function (p) {
      p.ctx = p.ctx || Promise.resolve(p.ready ? p.ready() : {}).catch(function () { return null; });
      return p.ctx.then(function (ctx) { return ctx ? { p: p, ctx: ctx } : null; });
    })).then(function (all) { return all.filter(Boolean); });
  }

  // a token's link from the first provider that resolves it
  function resolve(token, live) {
    for (var i = 0; i < live.length; i++) {
      var hit = live[i].p.resolve(token, live[i].ctx);
      if (hit) { hit.provider = live[i].p.name; return hit; }
    }
    return null;
  }

  function span(doc, cls, text) {
    var s = doc.createElement('span');
    s.className = cls;
    s.textContent = text;
    return s;
  }

  // kinds and src providers that are not plugins, so have no plugin page to link
  var NOT_PLUGINS = { ticket: 1, comment: 1, src: 1, github: 1, plugin: 1, config: 1 }, api = null;
  // the scheme and kinds whose page is not a plugin of their own name: the urn browser, or the plugin that owns the kind
  var HOMES = {
    urn: '/ext/tkt/plugin/ui/console/urn', tkt: '/search', '/': '/search',
    irc: '/ext/tkt/plugin/session', plugin: '/ext/tkt/plugin/plugman', job: '/ext/tkt/plugin/jobs', src: '/ext/tkt/plugin/src',
  };
  // kinds whose plugin page takes the urn's id as a path, each colon a slash
  var DEEP = { mcp: 1 };
  // where every plugin's pages are, and fossil's other pages for a ticket or a wiki page, each a view of it by the view's name
  var PLUGINS = '/ext/tkt/plugin/';
  var VIEWS = {
    ticket: { edit: '/tktedit/', history: '/tkthistory/', timeline: '/tkttimeline/' },
    wiki: { edit: '/wikiedit?name=', history: '/whistory?name=' },
  };
  function pathed(id) { return String(id).split('/').map(encodeURIComponent).join('/'); }
  // kinds whose folders have a page of their own, when a chip's caller gives no crumb: a wiki folder is the pages report under it, a plugin's is its page there
  var CRUMBS = {
    wiki: function (dir) { return { href: home('wiki') + '#prefix=' + encodeURIComponent(dir), title: 'Wiki pages under ' + dir + '/' }; },
    plugin: function (dir) { return { href: PLUGINS + pathed(dir), title: dir.indexOf('/') < 0 ? dir + ' plugin' : dir }; },
  };

  function routes(kind) { return window.tkt.urn.routes(kind); }
  // a route's placeholders: the id whole or as a path, for a src urn its file's path and its lines, and any other the urn's param of that name; a query pair left empty is dropped
  function routed(u) {
    var t = (routes(u.kind).routes || {})[u.view || ''], src = u.kind === 'src' && window.tkt.urn.split(u.id), l = src ? window.tkt.urn.lines(src[2]) : ['', ''];
    if (!t) return '';
    t = t.replace('{id}', encodeURIComponent(u.id)).replace('{path}', pathed(u.id));
    t = t.replace('{src}', pathed(l[0])).replace('{line}', l[1].replace(/L/g, ''));
    t = t.replace(/\{(\w+)\}/g, function (_, k) { return encodeURIComponent((u.params || {})[k] || ''); });
    return t.replace(/([?&])[^=&]+=(?=&|$)/g, '$1').replace(/[?&]+$/, '').replace(/\?&+/, '?');
  }

  // the page a urn's kind or a src urn's provider links to, guessed as its plugin's page; the one place that guess lives
  function home(name) {
    if (routes(name).list) return routes(name).list;
    if (HOMES[name]) return HOMES[name];
    return name && !NOT_PLUGINS[name] ? '/ext/tkt/plugin/' + encodeURIComponent(name) : '';
  }

  // what a home is called in its crumb's tooltip: the urn browser, a report by its title, a plugin by its name
  var KIND_TITLES = { wiki: 'All Wiki Pages', ticket: 'All Tickets' };
  function homeTitle(to, name) {
    var report = /\/plugin\/report\/([\w-]+)$/.exec(to), plugin = /\/plugin\/([\w-]+)\/?$/.exec(to);
    if (KIND_TITLES[name]) return KIND_TITLES[name];
    if (to === HOMES.urn) return 'URN browser';
    if (to === HOMES['/']) return 'Search';
    if (to === HOMES.job) return 'All actions and jobs';
    if (report) return report[1].replace(/-/g, ' ').replace(/\b\w/g, function (c) { return c.toUpperCase(); });
    return plugin ? plugin[1] + ' plugin' : '';
  }

  // a part as a link to its home when the chip links and a home is known, else as a span
  function homed(doc, cls, text, name, linked) {
    var to = linked && (api ? api.home : home)(name);
    if (!to) return span(doc, cls, text);
    var a = doc.createElement('a');
    a.className = cls + ' tkt-ref-crumb';
    a.href = window.tkt.route(to);
    if (to === HOMES['/']) a.dataset.refSearch = '';
    a.title = homeTitle(to, name) || text;
    a.textContent = text;
    return a;
  }

  // the colon after a part, its own span so a variation can space it, named for the part it follows
  function colon(doc, after) {
    return span(doc, 'tkt-ref-urn tkt-ref-colon tkt-ref-colon-' + after, ':');
  }

  // a urn's scheme in parts: urn, which leads to the urn browser, then tkt, the tracker, which leads to its search
  function scheme(doc, linked) {
    var cls = 'tkt-ref-urn tkt-ref-scheme';
    return [homed(doc, cls, 'urn', 'urn', linked), colon(doc, 'urn'), homed(doc, cls, 'tkt', 'tkt', linked), colon(doc, 'scheme')];
  }

  // params as a query string or a fragment's filters, without the keys named
  function pairs(params, lead, skip) {
    var keys = Object.keys(params).filter(function (k) { return k !== skip; });
    return (keys.length ? lead : '') + keys.map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(params[k]); }).join('&');
  }

  // where the tracker's own urn goes: fossil's page of its view's name, else the search page
  function rootHref(params, view) {
    return view ? '/' + view + pairs(params, '?') : HOMES['/'];
  }

  // a urn's view and params in parts, each a key and a value; a value before the last links where to gives for the urn so far
  function paramParts(doc, u, to) {
    var all = (u.view ? [['view', u.view]] : []).concat(Object.keys(u.params).map(function (k) { return [k, u.params[k]]; }));
    var so = new window.tkt.urn.Urn(u.kind, u.id, '', {}), out = [];
    all.forEach(function (p, i) {
      var last = i === all.length - 1, part = span(doc, 'tkt-ref-value ' + (last ? 'tkt-ref-leaf' : 'tkt-ref-dir'), p[1]), href, a;
      if (p[0] === 'view') so.view = p[1]; else so.params[p[0]] = p[1];
      out.push(span(doc, 'tkt-ref-sep tkt-ref-semi', ';'), span(doc, 'tkt-ref-urn tkt-ref-key', p[0] + '='));
      href = !last && to && to(so);
      if (href) {
        a = doc.createElement('a');
        a.className = part.className + ' tkt-ref-crumb';
        a.href = window.tkt.route(href);
        a.title = String(so);
        a.textContent = p[1];
        part = a;
      }
      out.push(part);
    });
    return out;
  }

  // the tracker's own urn in parts: its scheme, the root, then its view and params
  function rootParts(doc, u, linked) {
    var more = !!u.view || Object.keys(u.params).length > 0, out = scheme(doc, linked);
    out.push(homed(doc, 'tkt-ref-root ' + (more ? 'tkt-ref-dir' : 'tkt-ref-leaf'), '/', '/', linked && more));
    return out.concat(paramParts(doc, u, linked && function (so) { return rootHref(so.params, so.view); }));
  }

  // the first shorthand its kind declares whose prefix starts the id, with its name; null for none
  function shorthand(kind, id) {
    var all = (window.tkt.urn && routes(kind).shorthands) || {};
    for (var name in all) if (id.indexOf(all[name].prefix) === 0) return Object.assign({ name: name }, all[name]);
    return null;
  }

  // a urn's parts: its scheme and kind, a src urn's provider and ref, then its id's folders and last segment
  function urnParts(doc, urn, crumb, linked) {
    var m = /^urn:tkt:([\w-]+):(.*)$/.exec(urn || ''), out = [], kind, id, src;
    var root = /^urn:tkt:\/(;|$)/.test(urn || '') && window.tkt.urn && window.tkt.urn.parse(urn);
    if (root) return rootParts(doc, root, linked);
    // a bare kind, as a plugin's landing page has: the scheme, then the kind as its leaf
    var bare = /^urn:tkt:([\w-]+)$/.exec(urn || '');
    if (bare) return scheme(doc, linked).concat(homed(doc, 'tkt-ref-urn tkt-ref-kind tkt-ref-leaf', bare[1], bare[1], linked));
    if (!m) return [span(doc, 'tkt-ref-leaf', urn || '')];
    kind = m[1];
    id = m[2];
    // its view and params come off its id, to follow it as parts of their own, and its last segment then links to it without them
    var whole = window.tkt.urn && window.tkt.urn.parse(urn), more = whole && (!!whole.view || Object.keys(whole.params).length > 0);
    var plain = more && linked && urnHref(whole.identity(), []);
    if (more) id = id.replace(/(;[^;=]*=[^;]*)+$/, '');
    out.push.apply(out, scheme(doc, linked));
    var short = shorthand(kind, id);
    if (short) {
      var named = homed(doc, 'tkt-ref-urn tkt-ref-kind tkt-ref-shorthand tkt-ref-shorthand-' + short.name, short.name, kind, linked);
      named.title = kind + ':' + short.prefix;
      if (short.icon && window.tkt.ui && window.tkt.ui.icon) named.prepend(window.tkt.ui.icon(short.icon));
      out.push(named, colon(doc, 'kind'));
      id = id.slice(short.prefix.length);
    } else out.push(homed(doc, 'tkt-ref-urn tkt-ref-kind', kind, kind, linked), colon(doc, 'kind'));
    // a ticket shows its short id, as tkt prints it
    if (kind === 'ticket' && /^[0-9a-f]{11,}$/i.test(id)) id = id.slice(0, 10);
    // a comment shows a shorter hash; the whole urn stays its title and what its clip copies
    if (kind === 'comment' && /^[0-9a-f]{8,}$/i.test(id)) id = id.slice(0, 7);
    src = kind === 'src' && /^([\w-]+):([^:]*):(.*)$/.exec(id);
    if (src) {
      out.push(homed(doc, 'tkt-ref-urn tkt-ref-provider', src[1], src[1], linked), colon(doc, 'provider'));
      if (src[2]) out.push(span(doc, 'tkt-ref-urn tkt-ref-meta', src[2]));
      out.push(colon(doc, 'meta'));
      id = src[3];
    }
    // a src folder is its own page on the src plugin, under the same provider, when it has no meta
    if (src && !src[2] && linked && !crumb) crumb = function (dir) { return { href: '/ext/tkt/plugin/src/' + src[1] + '/' + pathed(dir), title: src[1] + ':: ' + dir + '/' }; };
    crumb = crumb || (linked && CRUMBS[kind]);
    var segs = id.split('/').filter(Boolean);
    segs.forEach(function (s, i) {
      if (i) out.push(span(doc, 'tkt-ref-sep', '/'));
      var leaf = i === segs.length - 1, part = span(doc, leaf ? 'tkt-ref-leaf' : 'tkt-ref-dir', s), dir = segs.slice(0, i + 1).join('/');
      var own = leaf && linked && whole && (plain || urnHref(whole.identity(), []));
      // a leaf whose urn has no page of its own, as a src file before its provider resolves it, stays text
      var to = leaf ? own && { href: own, title: String(whole.identity()) } : crumb && crumb(dir);
      if (to) {
        var a = doc.createElement('a');
        a.className = part.className + ' tkt-ref-crumb';
        a.href = window.tkt.route(to.href || to);
        a.title = to.title || dir + '/';
        a.textContent = s;
        part = a;
      }
      out.push(part);
    });
    if (!segs.length) out.push(span(doc, 'tkt-ref-leaf', '/'));
    // its view stays inline; its other params are a dim key/val group, then its tool a wrench and the tool's name
    var tool = whole && whole.params.tool, keys = whole ? Object.keys(whole.params).filter(function (k) { return k !== 'tool'; }) : [];
    if (whole && whole.view) out.push.apply(out, paramParts(doc, new window.tkt.urn.Urn(whole.kind, whole.id, whole.view, {}), null));
    if (keys.length) {
      var g = span(doc, 'tkt-ref-params', '');
      g.title = keys.map(function (k) { return k + '=' + whole.params[k]; }).join(';');
      keys.forEach(function (k, i) {
        if (i) g.append(' ');
        g.append(span(doc, 'tkt-ref-param-key', k + '='), span(doc, 'tkt-ref-param-value', whole.params[k]));
      });
      out.push(g);
    }
    if (tool) out.unshift(toolPart(doc, tool));
    return out;
  }

  // a urn's tool: a wrench that opens its tool urn's page, inside a chip that may itself be a link, then its name
  function toolPart(doc, tool) {
    var id = tool.indexOf(':') < 0 ? ':' + tool : tool, urn = String(new window.tkt.urn.Urn('tool', id));
    var t = span(doc, 'tkt-ref-tool', ''), go = span(doc, 'tkt-ref-tool-open', ''), name = span(doc, 'tkt-ref-tool-name', tool);
    t.title = urn;
    if (window.tkt.ui && window.tkt.ui.icon) go.append(window.tkt.ui.icon('wrench'));
    go.setAttribute('role', 'link');
    go.tabIndex = 0;
    go.title = 'Open ' + urn;
    go.dataset.urn = urn;
    function open(e) { e.preventDefault(); e.stopPropagation(); location.href = '/' + urn; }
    go.addEventListener('click', open);
    go.addEventListener('keydown', function (e) { if (e.key === 'Enter') open(e); });
    t.append(go, name);
    return t;
  }

  // a urn as a chip; a variation, as subtitle, adds its class; a provider's specialization adds its own and links the path's folders
  function chip(urn, variation, opts) {
    opts = opts || {};
    var doc = opts.doc || document;
    // dereferenced, the chip is the ref that reads the resource's body: compact, no part linked, led by a bang its clipboard icon copies too
    if (opts.dereference) variation = 'compact';
    var c = span(doc, ['tkt-ref-chip', variation && 'tkt-ref-chip-' + variation, opts.dereference && 'tkt-ref-chip-deref', opts.className].filter(Boolean).join(' '), '');
    c.dataset.urn = urn;
    c.title = urn;
    if (opts.dereference) {
      c.dataset.ref = c.title = '!' + urn;
      c.append(span(doc, 'tkt-ref-bang', '!'));
    }
    c.append.apply(c, urnParts(doc, urn, !opts.dereference && opts.crumb, !opts.dereference && opts.home !== false));
    if (/^urn:tkt:src:git:[^:]*:./.test(urn || '')) c.append(chatIcon(doc, urn));
    if (opts.clip) clipIcon(c);
    (opts.icons || []).forEach(function (it) { iconAt(c, it); });
    return c;
  }

  // a chip's clipboard icon, leading it and copying its whole urn; left off where the page has no copy button to give
  function clipIcon(c) {
    var ui = window.tkt.ui, b = ui && ui.copyButton && ui.copyButton(function () { return c.dataset.ref || c.dataset.urn; }, c.dataset.ref ? 'Clip: Dereferenced URN' : 'Clip: URN');
    if (!b) return;
    b.classList.add('tkt-ref-icon', 'tkt-ref-clip-urn');
    c.append(b);
  }

  // one of a chip's trailing icons, as its clip is: an icon, its title, and what a click on it runs
  function iconAt(c, it) {
    var ui = window.tkt.ui, b = ui && ui.iconButton && ui.iconButton(it.icon, it.title);
    if (!b) return;
    b.classList.add('tkt-ref-icon', 'tkt-ref-icon-' + it.icon);
    if (it.on) { b.classList.add('tkt-on'); b.setAttribute('aria-pressed', 'true'); }
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); it.run(c, b); });
    c.append(b);
  }

  // a src:git chip's chat icon, opening and focusing its file's or folder's channel; shown only while chat icons are toggled on
  var CHAT_KEY = 'tkt-ref-chat';
  function chatIcon(doc, urn) {
    var b = doc.createElement('button'), ui = window.tkt.ui;
    b.type = 'button';
    b.className = 'tkt-ref-chat tkt-ui-iconbtn';
    b.title = 'Session on ' + urn.replace(/^urn:tkt:src:git:[^:]*:/, '');
    b.setAttribute('aria-label', b.title);
    if (ui && ui.icon) b.append(ui.icon('section-sign'));
    b.addEventListener('click', function (e) {
      var session = window.tkt.session;
      e.preventDefault(); e.stopPropagation();
      if (!session || !session.chat) return;
      Promise.resolve(session.chat({ urn: urn })).then(function (card) {
        if (!card) return;
        card.scrollIntoView({ block: 'nearest' });
        var f = card.querySelector('iframe');
        if (f) { f.focus(); f.addEventListener('load', function () { f.focus(); }, { once: true }); }
      });
    });
    return b;
  }
  // chip chat icons on or off, flipped when on is left out; kept for this browser
  function chatToggle(on) {
    var root = document.documentElement;
    on = on === undefined ? !root.hasAttribute('data-tkt-ref-chat') : !!on;
    root.toggleAttribute('data-tkt-ref-chat', on);
    try { if (on) localStorage.setItem(CHAT_KEY, '1'); else localStorage.removeItem(CHAT_KEY); } catch (e) {}
    return on;
  }
  try { if (localStorage.getItem(CHAT_KEY)) document.documentElement.setAttribute('data-tkt-ref-chat', ''); } catch (e) {}

  // the page's subtitle as its location bar: a urn's subtitle chip, always ending with its clipboard icon; false on a page without one
  function subtitle(urn, opts) {
    var el = document.querySelector('#page-title .page-subtitle small') || document.querySelector('#page-title .page-subtitle');
    if (!el) return false;
    var bar = chip(urn, 'subtitle', Object.assign({}, opts, { clip: true, icons: [{ icon: 'pencil', title: 'Got URN?', run: function () { window.tkt.ui.locbar.activate(); } }, { icon: 'json', title: 'View in API', run: asJson }] }));
    bar.classList.add('tkt-locbar');
    modeFaces(bar, urn);
    var parts = [].filter.call(bar.children, function (c) { return !c.matches('button, .tkt-ref-colon, .tkt-ref-sep, .tkt-ref-semi'); });
    var leaf = bar.querySelector(':scope > .tkt-ref-leaf') || parts[parts.length - 1];
    if (leaf) leaf.classList.add('tkt-locbar-leaf');
    el.replaceChildren(bar);
    return true;
  }
  // the locbar's view mode icons, before its json one: the page-wide lamps of the mode actions that fit its urn
  function modeFaces(bar, urn) {
    var ui = window.tkt.ui, json = bar.querySelector(':scope > .tkt-ref-icon-json');
    if (!ui || !ui.modeFaces) return;
    ui.modeFaces(urn, function (b, a) {
      b.classList.add('tkt-ref-icon', 'tkt-ref-icon-' + a.icon);
      bar.insertBefore(b, json);
    });
  }
  // this same page asked for as json
  function asJson() {
    var to = new URL(location.href);
    to.searchParams.set('format', 'json');
    location.href = to.href;
  }

  // a hit as its link; plain, its text is only what was written, as a block needs, since what highlights a block reads its text back
  function anchor(doc, hit, text, plain) {
    var u = !/^[a-z]+:\/\//i.test(text) && window.tkt && window.tkt.urn && window.tkt.urn.parse(text), a;
    if (u) return srcClip(urnChip(doc, u, [], hit.href));
    a = doc.createElement('a');
    a.className = 'tkt-ref tkt-ref-' + hit.provider;
    if (hit.kind) a.dataset.kind = hit.kind;
    if (hit.urn) a.dataset.urn = hit.urn;
    if (hit.post) a.dataset.refPost = '';
    a.href = window.tkt.route(hit.href);
    a.target = doc === document ? '' : '_top';
    // a hit may give the text its link reads as; what was written is then its title
    a.title = hit.text ? text : hit.title || text;
    a.textContent = hit.text || text;
    if (hit.urn && !plain) a.prepend.apply(a, urnParts(doc, hit.urn).filter(function (s) { return /tkt-ref-urn/.test(s.className); }));
    return srcClip(a, (/:(\d+(?:-\d+)?)$/.exec(a.title) || [])[1]);
  }

  // this page's name for a back link: a ticket by its short id, a wiki page by its name, else the page's title
  function backTitle() {
    var tkt = /^\/(?:tktview|info)\/([0-9a-f]{10})/.exec(location.pathname), wiki = new URLSearchParams(location.search).get('name');
    if (tkt) return 'Ticket ' + tkt[1];
    if (/^\/wiki/.test(location.pathname) && wiki) return wiki;
    return document.title.replace(/^tkt:\s*/, '');
  }

  // a plain click on a link to the search page opens the search box the slash key opens, where the page has one
  function search(e) {
    var a = e.target.closest && e.target.closest('a[data-ref-search]'), ui = window.tktUi;
    if (!a || !ui || !ui.search || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    ui.search();
  }

  // a plain click on a link its provider marked for posting sends this page as back and back_title
  function follow(e) {
    var a = e.target.closest && e.target.closest('a.tkt-ref[data-ref-post]');
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    var form = document.createElement('form');
    form.method = 'POST';
    form.action = a.href;
    form.hidden = true;
    [['back', location.pathname + location.search + location.hash], ['back_title', backTitle()]].forEach(function (f) {
      var input = document.createElement('input');
      input.type = 'hidden';
      input.name = f[0];
      input.value = f[1];
      form.append(input);
    });
    document.body.append(form);
    form.submit();
  }

  // gamja redraws its header's text on every change, so the chips made of the last drawing go
  function redrawn(node) {
    var at = node.parentElement;
    if (at && at.closest('#buffer-header')) at.querySelectorAll(':scope > .tkt-ref-chip').forEach(function (old) { old.remove(); });
  }

  // one text node's refs as links, the text between them kept; false when it has none
  function linkText(node, live) {
    var text = node.data, doc = node.ownerDocument, frag = null, last = 0, hit, end;
    window.tkt.urn.paths(text).forEach(function (m) {
      hit = resolve(m[1], live);
      if (!hit) return;
      end = m[0] + m[1].replace(/[.,;:!?'"]+$/, '').length;
      frag = frag || doc.createDocumentFragment();
      if (m[0] > last) frag.append(doc.createTextNode(text.slice(last, m[0])));
      frag.append(anchor(doc, hit, text.slice(m[0], end), !!(node.parentElement && node.parentElement.closest('pre'))));
      last = end;
    });
    if (!frag) return false;
    if (last < text.length) frag.append(doc.createTextNode(text.slice(last)));
    frag.childNodes.forEach(function (n) { if (n.nodeType === 3) done.add(n); });
    redrawn(node);
    node.replaceWith(frag);
    return true;
  }

  // where a urn of each kind links: a ticket, a wiki page, a git file through the git provider, else its plugin's page
  function urnHref(u, live) {
    var seen = VIEWS[u.kind] && VIEWS[u.kind][u.view];
    if (u.root()) return rootHref(u.params, u.view);
    // a report's page is its plugin's, each param a filter in the fragment
    if (u.kind === 'report') return (routed(u) || home('report') + '/' + encodeURIComponent(u.id)) + pairs(u.params, '#');
    var own = routed(u);
    if (own) return own;    if (seen) return seen + pathed(u.id);
    if (u.kind === 'job') return HOMES.job + '/job/' + encodeURIComponent(u.id);
    if (u.kind === 'plugin') return PLUGINS + pathed(u.id) + pairs(u.params, '?');
    if (u.kind === 'ticket') return '/tktview/' + encodeURIComponent(u.id);
    if (u.kind === 'wiki') return '/wiki?name=' + encodeURIComponent(u.id);
    var parts = u.kind === 'src' && window.tkt.urn.split(u.id), l = parts ? window.tkt.urn.lines(parts[2]) : ['', ''];
    var hit = parts && parts[0] === 'git' && resolve(l[0] + (l[1] ? '#' + l[1] : ''), live);
    if (hit) return hit.href;
    // a plugin's prompts/ file is also the prompt the mcp plugin's tkt server makes of it, which its page shows
    var served = parts && parts[0] === 'plugin' && /^prompts\/(?:\d+-)?([\w.-]+)\.(?:prompt|md)$/.exec(l[0]);
    if (served) return home('mcp') + '/prompts/tkt/' + encodeURIComponent(parts[1]) + '/' + encodeURIComponent(served[1]);
    // a file on the tracker's disk, which the src plugin's page shows
    if (parts && parts[0] === 'fs') return home('src') + '/?id=' + encodeURIComponent('fs:' + parts[1] + ':' + l[0]);
    if (DEEP[u.kind]) return home(u.kind) + '/' + String(u.id).split(':').map(encodeURIComponent).join('/').replace(/%2F/g, '/');
    // any other src urn is the src plugin's page of it, as the git provider links a file it resolves
    return u.kind === 'src' ? home('src') + '/?id=' + encodeURIComponent(u.id) : home(u.kind);
  }

  // a urn as a compact chip: a link, the one given or where its kind gives one, its full urn as its title
  function urnChip(doc, u, live, given) {
    var text = String(u), href = given || urnHref(u, live), c = doc.createElement(href ? 'a' : 'span');
    c.className = 'tkt-ref-chip tkt-ref-chip-compact tkt-ref-chip-' + u.kind;
    c.dataset.urn = text;
    c.title = text;
    if (href) { c.href = window.tkt.route(href); c.target = doc === document ? '' : '_top'; }
    if (href === HOMES['/']) c.dataset.refSearch = '';
    c.append.apply(c, urnParts(doc, text, null, false));
    done.add(c);
    return c;
  }

  // a found src chip's tiny clipboard, last in it, copying its urn and its lines; any other chip as it was
  function srcClip(c, line) {
    var ui = window.tkt.ui, urn = c.dataset.urn || '', b;
    if (!/^urn:tkt:src:(git|gitfs|fs):/.test(urn) || !(ui && ui.copyButton)) return c;
    b = ui.copyButton(function () { return urn + (line ? '#L' + String(line).split('-').join('-L') : ''); }, 'Clip: URN');
    b.classList.add('tkt-ref-src-clip');
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); });
    // a provider's link draws its icon after its text, so its clipboard follows it, outside
    if (!c.classList.contains('tkt-ref')) { c.append(b); return c; }
    var frag = c.ownerDocument.createDocumentFragment();
    frag.append(c, b);
    return frag;
  }

  // whether a text is where no chip is made: in a link or a field, or in a block, but for a log line's token that holds one ref
  function blocked(t) {
    var el = t.parentElement;
    return !!el && !!(el.closest(SKIP) || (el.closest('pre') && !el.matches('.token.tkt-log-ref')));
  }

  // the urns in a text, each with where it starts and ends, as tkt.urn.find reads them
  function urnsIn(text) {
    var out = [], word = /[^ \t\n\r\f\v"'<>`]+/g, m, s, e, u;
    while ((m = word.exec(text))) {
      s = m.index;
      e = s + m[0].length;
      // a word cut short by markup, as a placeholder in angle brackets, is not a urn
      if (/[<>`]/.test(text[e] || '') || /[<>`]/.test(text[s - 1] || '')) continue;
      while (s < e && '(['.indexOf(text[s]) >= 0) s++;
      while (e > s && ',.;:!?)]'.indexOf(text[e - 1]) >= 0) e--;
      u = e > s && !/^[a-z]+:\/\//i.test(text.slice(s, e)) && window.tkt.urn.parse(text.slice(s, e));
      if (u) out.push([s, e, u]);
    }
    return out;
  }

  // a urn a page's own linking cut in two, its tail taken for a web address, made one text again: the link's text and what follows it join the text that ends in the urn's head
  function whole(t) {
    for (var a = t.nextSibling; a && a.nodeType === 1 && a.tagName === 'A' && /(^|[\s(\[!])urn:\S*$/.test(t.data); a = t.nextSibling) {
      if (a.children.length || /\s/.test(a.textContent) || a.matches('.tkt-ref, .tkt-ref-chip')) return;
      var after = a.nextSibling;
      t.data += a.textContent;
      a.remove();
      if (after && after.nodeType === 3) { t.data += after.data; after.remove(); }
    }
  }

  // urns as chips: a code span that holds only one becomes it, and each in other text is replaced; never in a block
  function chipUrns(root, live) {
    if (!(window.tkt && window.tkt.urn) || root.nodeType !== 1 && root.nodeType !== 3) return 0;
    var doc = root.ownerDocument || root, n = 0, nodes = [], walker, node;
    function accept(t) {
      if (done.has(t) || t.data.indexOf(':') < 0) return NodeFilter.FILTER_REJECT;
      return blocked(t) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
    if (root.nodeType === 3) { if (accept(root) === NodeFilter.FILTER_ACCEPT) nodes.push(root); }
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: accept });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) {
      if (t.isConnected) whole(t);
      var found = t.isConnected ? urnsIn(t.data) : [], code = t.parentElement && t.parentElement.closest('code'), frag, last = 0;
      if (!found.length) return;
      if (code && code.childNodes.length === 1 && found.length === 1 && t.data.trim() === t.data.slice(found[0][0], found[0][1])) {
        code.replaceWith(srcClip(urnChip(doc, found[0][2], live)));
        n++;
        return;
      }
      frag = doc.createDocumentFragment();
      found.forEach(function (f) {
        if (f[0] > last) frag.append(doc.createTextNode(t.data.slice(last, f[0])));
        frag.append(srcClip(urnChip(doc, f[2], live)));
        last = f[1];
      });
      if (last < t.data.length) frag.append(doc.createTextNode(t.data.slice(last)));
      frag.childNodes.forEach(function (c) { if (c.nodeType === 3) done.add(c); });
      redrawn(t);
      t.replaceWith(frag);
      n++;
    });
    return n;
  }

  // an mcp tool's name as an agent's cli spells it: the server, then the tool, each after two underscores; a grant may name the server alone
  var MCPISH = /mcp__([A-Za-z0-9][A-Za-z0-9-]*(?:_[A-Za-z0-9-]+)*)(?:__([A-Za-z0-9][\w-]*))?/g;
  var MCP_NAME = new RegExp('^' + MCPISH.source + '$');

  // such a name as a compact chip: mcp, which leads to the mcp plugin's page, then the server dimmed, a slash, and the tool its leaf; the name as spelled is its title; null for any other text
  function mcpChip(token, doc) {
    var m = MCP_NAME.exec(token || ''), ui = window.tkt && window.tkt.ui, c, kind, server, leaf;
    if (!m) return null;
    doc = doc || document;
    // the chip is one link once the gateway is found to serve it: to its tool in the mcp browser, else to its server's tools there
    var linked = !!(window.tkt && window.tkt.urn);
    c = doc.createElement(linked ? 'a' : 'span');
    c.className = 'tkt-ref-chip tkt-ref-chip-compact tkt-ref-chip-mcp-name';
    c.dataset.mcp = c.title = token;
    if (linked) c.target = doc === document ? '' : '_top';
    kind = span(doc, 'tkt-ref-urn tkt-ref-kind', 'mcp');
    if (ui && ui.icon) kind.prepend(ui.icon('hexagon-letter-m', 'mcp'));
    server = span(doc, m[2] ? 'tkt-ref-urn tkt-ref-provider' : 'tkt-ref-leaf', m[1]);
    c.append(kind, colon(doc, 'kind'), server);
    if (m[2]) {
      leaf = span(doc, 'tkt-ref-leaf', m[2]);
      c.append(span(doc, 'tkt-ref-urn tkt-ref-colon tkt-ref-colon-provider', '/'), leaf);
    }
    if (linked) gatewayTools().then(function (by) {
      // the cli's server is the gateway itself, or one of the servers behind it
      var name = m[2] && (by[m[2]] || by[cliName(m[1] + '/' + m[2])]), urn = 'urn:tkt:mcp:tools:' + name, at;
      // with no such tool there, its server's tools when the gateway has any; else the chip stays unlinked
      var group = Object.keys(by).some(function (k) { return by[k].indexOf(m[1] + '/') === 0; });
      if (!name && group) c.href = window.tkt.route(home('mcp') + '/tools/' + encodeURIComponent(m[1]));
      if (!name) return;
      // a tool the gateway serves reads as the gateway names it, and the chip opens that tool in the mcp browser
      at = name.indexOf('/');
      leaf.textContent = name.slice(at + 1);
      if (at > 0) server.textContent = name.slice(0, at);
      c.href = window.tkt.route(urnHref(window.tkt.urn.parse(urn), []));
      c.dataset.urn = urn;
    });
    return c;
  }

  // a name as an agent's cli spells it inside a tool's: each character but a letter, a digit, a dash or an underscore becomes an underscore
  function cliName(name) { return String(name).replace(/[^a-zA-Z0-9_-]/g, '_'); }
  // the gateway's tools, each under its cli spelling, asked once a page through the mcp plugin's client; none without it
  var mcpTools = null;
  function gatewayTools() {
    if (mcpTools) return mcpTools;
    mcpTools = Promise.resolve(globalThis.tktMcp ? globalThis.tktMcp().then(function (c) { return c.listTools(); }) : []).then(function (all) {
      var by = {};
      // a tool is also found as the gateway itself spells it, its server and name joined by two underscores
      all.forEach(function (t) { by[cliName(t.name)] = by[cliName(t.name.replace('/', '__'))] = t.name; });
      return by;
    }).catch(function () { mcpTools = null; return {}; });
    return mcpTools;
  }

  // mcp tool names as chips, each replaced in its text; never in a block
  function chipMcp(root) {
    if (root.nodeType !== 1 && root.nodeType !== 3) return 0;
    var doc = root.ownerDocument || root, n = 0, nodes = [], walker, node;
    function accept(t) {
      if (done.has(t) || t.data.indexOf('mcp__') < 0) return NodeFilter.FILTER_REJECT;
      return blocked(t) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
    if (root.nodeType === 3) { if (accept(root) === NodeFilter.FILTER_ACCEPT) nodes.push(root); }
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: accept });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) {
      var text = t.data, frag = null, last = 0, m;
      if (!t.isConnected) return;
      MCPISH.lastIndex = 0;
      while ((m = MCPISH.exec(text))) {
        if (m.index && /\w/.test(text[m.index - 1])) continue;
        frag = frag || doc.createDocumentFragment();
        if (m.index > last) frag.append(doc.createTextNode(text.slice(last, m.index)));
        frag.append(mcpChip(m[0], doc));
        last = m.index + m[0].length;
      }
      if (!frag) return;
      if (last < text.length) frag.append(doc.createTextNode(text.slice(last)));
      redrawn(t);
      t.replaceWith(frag);
      n++;
    });
    return n;
  }

  // a file name another linkifier took for a domain, joined with the path text beside it and taken over when it resolves
  function takeAutolinks(root, live) {
    var doc = root.ownerDocument || root, n = 0;
    [].slice.call(root.querySelectorAll ? root.querySelectorAll('a[href^="http"]:not(.tkt-ref)') : []).forEach(function (a) {
      var text = a.textContent, prev = a.previousSibling, next = a.nextSibling, tail = '', head = '', hit;
      if (!text || text.indexOf('://') >= 0 || a.closest('.tkt-no-ref')) return;
      try { if (new URL(a.href).hostname !== text.split(/[:\/#]/)[0].toLowerCase()) return; } catch (e) { return; }
      if (prev && prev.nodeType === 3) tail = (/(?:(?:file|repo):\/\/)?[~.\/\w@+-][\w@.+~\/-]*$/.exec(prev.data) || [''])[0];
      if (next && next.nodeType === 3) head = (/^[\w@.+~\/-]*(?::\d+(?::\d+)?|#L\d+(?:-L?\d+)?)?/.exec(next.data) || [''])[0];
      hit = resolve(tail + text + head, live);
      if (!hit) return;
      if (tail) prev.data = prev.data.slice(0, -tail.length);
      if (head) next.data = next.data.slice(head.length);
      a.replaceWith(anchor(doc, hit, tail + text + head, !!a.closest('pre')));
      n++;
    });
    return n;
  }

  // a markdown link to a repo:// path, pointed at the page its path resolves to, its text kept
  function takeRepoLinks(root, live) {
    var n = 0;
    [].slice.call(root.querySelectorAll ? root.querySelectorAll('a[href^="repo://" i]:not(.tkt-ref)') : []).forEach(function (a) {
      var hit = resolve(decodeURIComponent(a.getAttribute('href')), live);
      if (!hit) return;
      a.classList.add('tkt-ref', 'tkt-ref-' + hit.provider);
      if (hit.kind) a.dataset.kind = hit.kind;
      a.href = window.tkt.route(hit.href);
      a.title = hit.title || a.getAttribute('href');
      n++;
    });
    return n;
  }

  // a markdown link to an anchor, given this page's own path, since fossil's base href resolves a bare hash against another page
  function takeAnchors(root) {
    var loc = (root.ownerDocument || root).location, n = 0;
    if (!root.querySelectorAll || !loc || !/^https?:$/.test(loc.protocol)) return n;
    root.querySelectorAll('.markdown a[href^="#"]:not([href="#"])').forEach(function (a) {
      a.setAttribute('href', loc.pathname + loc.search + a.getAttribute('href'));
      n++;
    });
    return n;
  }

  // bare web urls as plain links, opened in a new tab; no provider needed
  function linkUrls(root) {
    if (root.nodeType !== 1 && root.nodeType !== 3) return 0;
    var doc = root.ownerDocument || root, n = 0, nodes = [], walker, node, web = /\bhttps?:\/\/[^\s<>"'`]+/gi;
    function accept(t) {
      if (done.has(t) || t.data.indexOf('://') < 0) return NodeFilter.FILTER_REJECT;
      return t.parentElement && t.parentElement.closest(SKIP + ', pre') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
    if (root.nodeType === 3) { if (accept(root) === NodeFilter.FILTER_ACCEPT) nodes.push(root); }
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: accept });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) {
      var text = t.data, frag = null, last = 0, m, url, a;
      if (!t.isConnected) return;
      web.lastIndex = 0;
      while ((m = web.exec(text))) {
        url = m[0].replace(/[.,;:!?]+$/, '');
        if (url.slice(-1) === ')' && url.split('(').length < url.split(')').length) url = url.slice(0, -1);
        frag = frag || doc.createDocumentFragment();
        if (m.index > last) frag.append(doc.createTextNode(text.slice(last, m.index)));
        a = doc.createElement('a');
        a.href = url;
        a.textContent = url;
        a.target = '_blank';
        a.rel = 'noopener';
        frag.append(a);
        last = m.index + url.length;
        web.lastIndex = last;
      }
      if (!frag) return;
      if (last < text.length) frag.append(doc.createTextNode(text.slice(last)));
      redrawn(t);
      t.replaceWith(frag);
      n++;
    });
    return n;
  }

  // a text node's key word ranges, taken back out of their highlights
  function unpaint(t) {
    (painted.get(t) || []).forEach(function (p) { p[0].delete(p[1]); });
    painted.delete(t);
  }

  // a document's highlight for one level of key word, registered on first use
  function highlight(win, level) {
    var name = 'tkt-bcp-' + level, h = win.CSS.highlights.get(name);
    if (!h) { h = new win.Highlight(); win.CSS.highlights.set(name, h); }
    return h;
  }

  // ranges whose text has left the page, dropped once enough new ones have been made
  function sweep(win, made) {
    var n = (fresh.get(win) || 0) + made;
    fresh.set(win, n < 1000 ? n : 0);
    if (n < 1000) return;
    win.CSS.highlights.forEach(function (h, name) {
      if (name.indexOf('tkt-bcp-') === 0) h.forEach(function (r) { if (!r.startContainer.isConnected) h.delete(r); });
    });
  }

  // the bcp-14 key words under root as ranges in their level's highlight: the text is painted, and the page's nodes stay as they are
  function keyWords(root) {
    var doc = root.ownerDocument || root, win = doc.defaultView, nodes = [], made = 0, walker, node;
    if (!win || !win.Highlight || !win.CSS || !win.CSS.highlights || !root.isConnected || root.nodeType !== 1 && root.nodeType !== 3) return 0;
    function accept(t) {
      if (painted.has(t)) return NodeFilter.FILTER_REJECT;
      BCP.lastIndex = 0;
      if (!BCP.test(t.data)) return NodeFilter.FILTER_REJECT;
      return t.parentElement && t.parentElement.closest(SKIP + ', pre, code') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
    if (root.nodeType === 3) { if (accept(root) === NodeFilter.FILTER_ACCEPT) nodes.push(root); }
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: accept });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) {
      var mine = [], m, r, h;
      BCP.lastIndex = 0;
      while ((m = BCP.exec(t.data))) {
        r = doc.createRange();
        r.setStart(t, m.index);
        r.setEnd(t, m.index + m[0].length);
        h = highlight(win, BCP_LEVELS[m[0].replace(/\s+/g, ' ')]);
        h.add(r);
        mine.push([h, r]);
      }
      painted.set(t, mine);
      made += mine.length;
    });
    sweep(win, made);
    return made;
  }

  // the refs under root as links and chips, then its key words, which are painted on the text the refs left
  function link(root, live) {
    if (!root) return 0;
    var n = refs(root, live);
    keyWords(root);
    return n;
  }

  // the text under root, each node read once; a node inside a link, a field or .tkt-no-ref is left alone
  function refs(root, live) {
    var urns = chipMcp(root) + chipUrns(root, live) + takeAnchors(root) + linkUrls(root);
    if (!live.length || !root.isConnected) return urns;
    var doc = root.ownerDocument || root, n = urns + takeAutolinks(root, live) + takeRepoLinks(root, live), nodes = [], walker, node;
    if (root.nodeType === 3) nodes.push(root);
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
        acceptNode: function (t) {
          if (done.has(t) || t.data.length < 3 || t.data.length > 20000 || !/[\/.]/.test(t.data)) return NodeFilter.FILTER_REJECT;
          return t.parentElement && t.parentElement.closest(SKIP) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
        },
      });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) { done.add(t); if (t.isConnected && linkText(t, live)) n++; });
    return n;
  }

  // added nodes, gathered and linked when the page is idle, so a stream of messages costs one pass per pause
  function flush() {
    queued = false;
    ready().then(function (live) { var roots = pending; pending = []; roots.forEach(function (r) { link(r, live); }); });
  }
  function later(node) {
    pending.push(node);
    if (queued) return;
    queued = true;
    (window.requestIdleCallback || function (f) { return setTimeout(f, 50); })(flush, { timeout: 500 });
  }

  function stylesheet(doc, id, href) {
    if (!href || doc.getElementById(id)) return;
    var css = doc.createElement('link');
    css.id = id;
    css.rel = 'stylesheet';
    css.href = href;
    doc.head.append(css);
  }
  function styles(doc) {
    if (doc !== document) stylesheet(doc, 'tkt-ref-css', BASE + '/ref.css');
    providers.forEach(function (p) { stylesheet(doc, 'tkt-ref-' + p.name + '-css', p.css); });
  }

  function watch(doc) {
    if (!doc || watched.has(doc) || !doc.body) return;
    watched.add(doc);
    doc.addEventListener('click', follow);
    doc.addEventListener('click', search);
    styles(doc);
    later(doc.body);
    new MutationObserver(function (records) {
      records.forEach(function (r) {
        if (r.type === 'characterData') { done.delete(r.target); unpaint(r.target); later(r.target); }
        else r.addedNodes.forEach(function (n) { if (n.nodeType === 1 || n.nodeType === 3) later(n); });
      });
    }).observe(doc.body, { childList: true, subtree: true, characterData: true });
  }
  // a same-origin frame, as the irc and console ones, when a live provider's context allows frames
  function watchFrame(frame) {
    ready().then(function (live) {
      if (!live.some(function (l) { return l.ctx.frames; })) return;
      function go() { try { watch(frame.contentDocument); } catch (e) {} }
      frame.addEventListener('load', go);
      go();
    });
  }

  function start() {
    if (started) return;
    started = true;
    watch(document);
    document.querySelectorAll('iframe').forEach(watchFrame);
    new MutationObserver(function (records) {
      records.forEach(function (r) { r.addedNodes.forEach(function (n) {
        if (n.tagName === 'IFRAME') watchFrame(n);
        else if (n.querySelectorAll) n.querySelectorAll('iframe').forEach(watchFrame);
      }); });
    }).observe(document.body, { childList: true, subtree: true });
  }

  // a provider has a name, a context from ready (none turns it off), a resolver for a token, and its own stylesheet
  function register(p) {
    providers = providers.filter(function (q) { return q.name !== p.name; }).concat([p]);
    // the page stays hidden while this provider readies, up to a limit, and its first pass lands before the page shows
    var ui = window.tkt && window.tkt.ui, done = ui && ui.richHold ? ui.richHold() : function () {}, timer = setTimeout(done, 1500);
    ready().then(function (live) { if (document.body) link(document.body, live); }).then(function () { clearTimeout(timer); done(); }, done);
    if (started) { styles(document); later(document.body); return; }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  }

  // pairs that can be a urn's params: each with a value and a key a param can have, but for view, and for back, which says where the reader came from
  function asParams(found) {
    var out = {};
    found.forEach(function (v, k) { if (v && /^[a-z][a-z0-9-]*$/.test(k) && k !== 'view' && k !== 'back') out[k] = v; });
    return out;
  }

  // a report page's urn: its title as a slug, each filter in the fragment a param
  function reportUrn(Urn, path, q) {
    var title = path.indexOf(PLUGINS + 'report/') === 0 && document.body.classList.contains('cpage-rptview') && document.title.replace(/^[^:]*:\s*/, '');
    return title ? String(new Urn('report', window.tkt.urn.slug(title), '', asParams(new URLSearchParams(location.hash.slice(1))))) : '';
  }

  // the urn of a page that names none: a ticket, a wiki page, a report, a plugin's page by its path and query, else fossil's page as a view of the tracker
  function pageUrn() {
    var Urn = window.tkt.urn && window.tkt.urn.Urn, path = location.pathname.replace(/\/+$/, ''), q = new URLSearchParams(location.search), view;
    if (!Urn || document.querySelector('[data-tkt-subtitle-own]')) return '';
    var mark = document.querySelector('meta[name="tkt-urn"]');
    if (mark && mark.content) return mark.content;
    path = window.tkt.urn.longPath(path, PLUGINS.replace(/\/ext\/tkt\/plugin\/$/, ''));
    if (reportUrn(Urn, path, q)) return reportUrn(Urn, path, q);
    if (path.indexOf(PLUGINS) === 0) return String(new Urn('plugin', decodeURIComponent(path.slice(PLUGINS.length)), '', asParams(q)));
    view = path.split('/')[1] || '';
    // fossil's ticket page is the tickets' list, as the wiki's list is the wiki's root
    if (path === '/ticket') return String(new Urn('ticket', '/'));
    var routed = window.tkt.urn.unroute(path, q);
    return (routed && String(routed)) ||
      (!view ? 'urn:tkt:/' : /^[a-z][a-z0-9-]*$/.test(view) ? String(new Urn('', '/', view, view === 'search' && q.get('s') ? { s: q.get('s') } : {})) : '');
  }

  // a page names its subtitle's urn on any element, as data-tkt-subtitle-urn, read again when a card is swapped in; any other page has the one its address gives
  var named = '';
  function subtitleFromPage() {
    var el = document.querySelector('[data-tkt-subtitle-urn]'), given = el && el.getAttribute('data-tkt-subtitle-urn'), urn = given || pageUrn();
    var chip = document.querySelector('#page-title .page-subtitle .tkt-ref-chip');
    if (!urn || urn === named) return;
    // a chip another script drew, as a ticket's own, stands unless the page names a urn
    if (!given && chip && chip.dataset.urn !== named) return;
    if (subtitle(urn)) named = urn;
  }
  function watchSubtitle() {
    subtitleFromPage();
    document.documentElement.classList.add('tkt-subtitle-set');
    window.addEventListener('hashchange', subtitleFromPage);
    window.addEventListener('popstate', subtitleFromPage);
    // one check per frame, and none for changes inside the page title, as the chip's own draw
    var queued = false, title = document.getElementById('page-title');
    new MutationObserver(function (list) {
      if (queued || list.every(function (m) { return title && title.contains(m.target); })) return;
      queued = true;
      requestAnimationFrame(function () { queued = false; subtitleFromPage(); });
    }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-tkt-subtitle-urn'] });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchSubtitle); else watchSubtitle();
  // urns are chipped with no provider at all, so the page is watched from the start
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();

  window.tkt = window.tkt || {};
  api = window.tkt.ref = {
    home: home,
    register: register,
    chip: chip,
    mcpChip: mcpChip,
    href: function (u) { return urnHref(typeof u === 'string' ? window.tkt.urn.parse(u, ['plugin']) : u, []); },
    urnChip: function (u, given) { return ready().then(function (live) { return urnChip(document, u, live, given); }); },
    chatToggle: chatToggle,
    subtitle: subtitle,
    resolve: function (text) { return ready().then(function (live) { return resolve(text, live); }); },
    link: function (root) { return ready().then(function (live) { return link(root || document.body, live); }); },
    watch: watch,
    providers: function () { return providers.map(function (p) { return p.name; }); },
  };
})();
