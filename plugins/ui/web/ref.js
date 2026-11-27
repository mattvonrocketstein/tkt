// tkt.ref: text on any page, and in same-origin frames a provider allows, as typed links; providers resolve, ui links
(function () {
  var script = document.currentScript, BASE = script ? script.src.replace(/\/ref\.js(\?.*)?$/, '') : '/ext/tkt/plugin/ui';
  var SKIP = 'a, button, script, style, textarea, input, select, option, svg, title, [contenteditable], .tkt-no-ref, .tkt-ref-chip';
  var PATHISH = /(?:file:\/\/)?[~.\/\w@+-][\w@.+~\/-]*(?::\d+(?::\d+)?|#L\d+)?/g;
  var URLISH = /\b[a-z][a-z0-9+.-]*:\/\/\S+/gi;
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
  var NOT_PLUGINS = { ticket: 1, src: 1, github: 1, plugin: 1 }, api = null;

  // the page a urn's kind or a src urn's provider links to, guessed as its plugin's page; the one place that guess lives
  function home(name) {
    return name && !NOT_PLUGINS[name] ? '/ext/tkt/plugin/' + encodeURIComponent(name) : '';
  }

  // a part as a link to its home when the chip links and a home is known, else as a span
  function homed(doc, cls, text, name, linked) {
    var to = linked && (api ? api.home : home)(name);
    if (!to) return span(doc, cls, text);
    var a = doc.createElement('a');
    a.className = cls + ' tkt-ref-crumb';
    a.href = to;
    a.textContent = text;
    return a;
  }

  // a urn's parts: its scheme and kind, a src urn's provider and ref, then its id's folders and last segment
  function urnParts(doc, urn, crumb, linked) {
    var m = /^(urn:tkt:)(\w+):(.*)$/.exec(urn || ''), out = [], id, src;
    if (!m) return [span(doc, 'tkt-ref-leaf', urn || '')];
    out.push(span(doc, 'tkt-ref-urn tkt-ref-scheme', m[1]), homed(doc, 'tkt-ref-urn tkt-ref-kind', m[2] + ':', m[2], linked));
    id = m[3];
    // a ticket shows its short id, as tkt prints it
    if (m[2] === 'ticket' && /^[0-9a-f]{11,}$/i.test(id)) id = id.slice(0, 10);
    src = m[2] === 'src' && /^([\w-]+):([^:]*:)(.*)$/.exec(id);
    if (src) {
      out.push(homed(doc, 'tkt-ref-urn tkt-ref-provider', src[1] + ':', src[1], linked), span(doc, 'tkt-ref-urn tkt-ref-meta', src[2]));
      id = src[3];
    }
    var segs = id.split('/').filter(Boolean);
    segs.forEach(function (s, i) {
      if (i) out.push(span(doc, 'tkt-ref-sep', '/'));
      var leaf = i === segs.length - 1, part = span(doc, leaf ? 'tkt-ref-leaf' : 'tkt-ref-dir', s), to = !leaf && crumb && crumb(segs.slice(0, i + 1).join('/'));
      if (to) {
        var a = doc.createElement('a');
        a.className = part.className + ' tkt-ref-crumb';
        a.href = to;
        a.textContent = s;
        part = a;
      }
      out.push(part);
    });
    if (!segs.length) out.push(span(doc, 'tkt-ref-leaf', '/'));
    return out;
  }

  // a urn as a chip; a variation, as subtitle, adds its class; a provider's specialization adds its own and links the path's folders
  function chip(urn, variation, opts) {
    opts = opts || {};
    var doc = opts.doc || document;
    var c = span(doc, ['tkt-ref-chip', variation && 'tkt-ref-chip-' + variation, opts.className].filter(Boolean).join(' '), '');
    c.dataset.urn = urn;
    c.title = urn;
    c.append.apply(c, urnParts(doc, urn, opts.crumb, opts.home !== false));
    if (/^urn:tkt:src:git:[^:]*:./.test(urn || '')) c.append(chatIcon(doc, urn));
    return c;
  }

  // a src:git chip's chat icon, opening and focusing its file's or folder's channel; shown only while chat icons are toggled on
  var CHAT_KEY = 'tkt-ref-chat';
  function chatIcon(doc, urn) {
    var b = doc.createElement('button'), ui = window.tkt.ui;
    b.type = 'button';
    b.className = 'tkt-ref-chat tkt-ui-iconbtn';
    b.title = 'Chat for ' + urn.replace(/^urn:tkt:src:git:[^:]*:/, '');
    b.setAttribute('aria-label', b.title);
    if (ui && ui.icon) b.append(ui.icon('message-circle'));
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

  // the page's subtitle as a urn's subtitle chip; false on a page without one
  function subtitle(urn, opts) {
    var el = document.querySelector('#page-title .page-subtitle small');
    if (!el) return false;
    el.replaceChildren(chip(urn, 'subtitle', opts));
    return true;
  }

  function anchor(doc, hit, text) {
    var u = window.tkt && window.tkt.urn && window.tkt.urn.parse(text), a;
    if (u) return urnChip(doc, u, [], hit.href);
    a = doc.createElement('a');
    a.className = 'tkt-ref tkt-ref-' + hit.provider;
    if (hit.kind) a.dataset.kind = hit.kind;
    if (hit.urn) a.dataset.urn = hit.urn;
    if (hit.post) a.dataset.refPost = '';
    a.href = hit.href;
    a.target = doc === document ? '' : '_top';
    a.title = hit.title || text;
    a.textContent = text;
    if (hit.urn) a.prepend.apply(a, urnParts(doc, hit.urn).filter(function (s) { return /tkt-ref-urn/.test(s.className); }));
    return a;
  }

  // this page's name for a back link: a ticket by its short id, a wiki page by its name, else the page's title
  function backTitle() {
    var tkt = /^\/(?:tktview|info)\/([0-9a-f]{10})/.exec(location.pathname), wiki = new URLSearchParams(location.search).get('name');
    if (tkt) return 'Ticket ' + tkt[1];
    if (/^\/wiki/.test(location.pathname) && wiki) return wiki;
    return document.title.replace(/^tkt:\s*/, '');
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

  // one text node's refs as links, the text between them kept; false when it has none
  function linkText(node, live) {
    var text = node.data, doc = node.ownerDocument, frag = null, last = 0, skip = [], m, hit, end;
    URLISH.lastIndex = 0;
    while ((m = URLISH.exec(text))) if (m[0].slice(0, 7).toLowerCase() !== 'file://') skip.push([m.index, m.index + m[0].length]);
    PATHISH.lastIndex = 0;
    while ((m = PATHISH.exec(text))) {
      if (skip.some(function (s) { return m.index < s[1] && m.index + m[0].length > s[0]; })) continue;
      if (m.index && /[\w@:]/.test(text[m.index - 1])) continue;
      hit = resolve(m[0], live);
      if (!hit) continue;
      end = m.index + m[0].replace(/[.,;:!?'"]+$/, '').length;
      frag = frag || doc.createDocumentFragment();
      if (m.index > last) frag.append(doc.createTextNode(text.slice(last, m.index)));
      frag.append(anchor(doc, hit, text.slice(m.index, end)));
      last = end;
    }
    if (!frag) return false;
    if (last < text.length) frag.append(doc.createTextNode(text.slice(last)));
    frag.childNodes.forEach(function (n) { if (n.nodeType === 3) done.add(n); });
    node.replaceWith(frag);
    return true;
  }

  // where a urn of each kind links: a ticket, a wiki page, a git file through the git provider, else its plugin's page
  function urnHref(u, live) {
    if (u.kind === 'ticket') return '/tktview/' + encodeURIComponent(u.id);
    if (u.kind === 'wiki') return '/wiki?name=' + encodeURIComponent(u.id);
    var parts = u.kind === 'src' && window.tkt.urn.split(u.id), l = parts ? window.tkt.urn.lines(parts[2]) : ['', ''];
    var hit = parts && parts[0] === 'git' && resolve(l[0] + (l[1] ? '#' + l[1] : ''), live);
    if (hit) return hit.href;
    return u.kind === 'src' ? '' : home(u.kind);
  }

  // a urn as a compact chip: a link, the one given or where its kind gives one, its full urn as its title
  function urnChip(doc, u, live, given) {
    var text = String(u), href = given || urnHref(u, live), c = doc.createElement(href ? 'a' : 'span');
    c.className = 'tkt-ref-chip tkt-ref-chip-compact tkt-ref-chip-' + u.kind;
    c.dataset.urn = text;
    c.title = text;
    if (href) { c.href = href; c.target = doc === document ? '' : '_top'; }
    c.append.apply(c, urnParts(doc, text, null, false));
    done.add(c);
    return c;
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
      u = e > s && window.tkt.urn.parse(text.slice(s, e));
      if (u) out.push([s, e, u]);
    }
    return out;
  }

  // urns as chips: a code span that holds only one becomes it, and each in other text is replaced; never in a block
  function chipUrns(root, live) {
    if (!(window.tkt && window.tkt.urn) || root.nodeType !== 1 && root.nodeType !== 3) return 0;
    var doc = root.ownerDocument || root, n = 0, nodes = [], walker, node;
    function accept(t) {
      if (done.has(t) || t.data.indexOf(':') < 0) return NodeFilter.FILTER_REJECT;
      return t.parentElement && t.parentElement.closest(SKIP + ', pre') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    }
    if (root.nodeType === 3) { if (accept(root) === NodeFilter.FILTER_ACCEPT) nodes.push(root); }
    else {
      walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: accept });
      while ((node = walker.nextNode())) nodes.push(node);
    }
    nodes.forEach(function (t) {
      var found = t.isConnected ? urnsIn(t.data) : [], code = t.parentElement && t.parentElement.closest('code'), frag, last = 0;
      if (!found.length) return;
      if (code && code.childNodes.length === 1 && found.length === 1 && t.data.trim() === t.data.slice(found[0][0], found[0][1])) {
        code.replaceWith(urnChip(doc, found[0][2], live));
        n++;
        return;
      }
      frag = doc.createDocumentFragment();
      found.forEach(function (f) {
        if (f[0] > last) frag.append(doc.createTextNode(t.data.slice(last, f[0])));
        frag.append(urnChip(doc, f[2], live));
        last = f[1];
      });
      if (last < t.data.length) frag.append(doc.createTextNode(t.data.slice(last)));
      frag.childNodes.forEach(function (c) { if (c.nodeType === 3) done.add(c); });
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
      if (prev && prev.nodeType === 3) tail = (/(?:file:\/\/)?[~.\/\w@+-][\w@.+~\/-]*$/.exec(prev.data) || [''])[0];
      if (next && next.nodeType === 3) head = (/^[\w@.+~\/-]*(?::\d+(?::\d+)?|#L\d+)?/.exec(next.data) || [''])[0];
      hit = resolve(tail + text + head, live);
      if (!hit) return;
      if (tail) prev.data = prev.data.slice(0, -tail.length);
      if (head) next.data = next.data.slice(head.length);
      a.replaceWith(anchor(doc, hit, tail + text + head));
      n++;
    });
    return n;
  }

  // the text under root, each node read once; a node inside a link, a field or .tkt-no-ref is left alone
  function link(root, live) {
    if (!root) return 0;
    var urns = chipUrns(root, live);
    if (!live.length || !root.isConnected) return urns;
    var doc = root.ownerDocument || root, n = urns + takeAutolinks(root, live), nodes = [], walker, node;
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
    styles(doc);
    later(doc.body);
    new MutationObserver(function (records) {
      records.forEach(function (r) {
        if (r.type === 'characterData') { done.delete(r.target); later(r.target); }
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
    if (started) { styles(document); later(document.body); return; }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  }

  // a wiki page's urn, by its name in the query or the path
  function wikiUrn() {
    if (!/^\/wiki(\/|$)/.test(location.pathname)) return '';
    var name = new URLSearchParams(location.search).get('name') || decodeURIComponent(location.pathname.slice(6));
    return name ? 'urn:tkt:wiki:' + name.replace(/[\s;%]/g, encodeURIComponent) : '';
  }

  // a page names its subtitle's urn on any element, as data-tkt-subtitle-urn, read again when a card is swapped in
  var named = '';
  function subtitleFromPage() {
    var el = document.querySelector('[data-tkt-subtitle-urn]'), urn = el && el.getAttribute('data-tkt-subtitle-urn');
    urn = urn || wikiUrn();
    if (!urn || urn === named) return;
    if (subtitle(urn)) named = urn;
  }
  function watchSubtitle() {
    subtitleFromPage();
    new MutationObserver(subtitleFromPage).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchSubtitle); else watchSubtitle();
  // urns are chipped with no provider at all, so the page is watched from the start
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();

  window.tkt = window.tkt || {};
  api = window.tkt.ref = {
    home: home,
    register: register,
    chip: chip,
    urnChip: function (u, given) { return ready().then(function (live) { return urnChip(document, u, live, given); }); },
    chatToggle: chatToggle,
    subtitle: subtitle,
    resolve: function (text) { return ready().then(function (live) { return resolve(text, live); }); },
    link: function (root) { return ready().then(function (live) { return link(root || document.body, live); }); },
    watch: watch,
    providers: function () { return providers.map(function (p) { return p.name; }); },
  };
})();
