// the tufte concern's painters: basic sets an element as a tufte.css body, and two sets markdown in reader columns, a whole body in place and a run of its nodes as a copy hidden in front of them
(function () {
  'use strict';
  var script = document.currentScript;
  var FILES = script ? script.src.replace(/\/ui\.js(\?.*)?$/, '') : '/ext/tkt/plugin/ui/tufte';
  var HEADS = 'h1, h2, h3, h4, h5, h6';
  var ready = null;
  function text(path) {
    return fetch(FILES + '/' + path, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('tufte: ' + path + ' ' + r.status);
      return r.text();
    });
  }
  // an upstream selector as it reads under a root, which stands for the page: the page-level ones dropped
  function selector(sel) {
    return sel.split(',').map(function (s) { return s.trim(); }).filter(function (s) { return s && !/^(html|body|article)$/.test(s); }).map(function (s) { return ':scope ' + s; }).join(', ');
  }
  // an upstream rule inside the scope: a viewport width query is a query on the root instead
  function rule(r) {
    if (r instanceof CSSStyleRule) {
      var s = selector(r.selectorText);
      return s ? s + ' { ' + r.style.cssText + ' }' : '';
    }
    if (r instanceof CSSMediaRule) {
      var inner = [].map.call(r.cssRules, rule).join('\n');
      return (/width/.test(r.conditionText) ? '@container tufte ' : '@media ') + r.conditionText + ' {\n' + inner + '\n}';
    }
    return r.cssText;
  }
  function load() {
    return ready || (ready = Promise.all([text('vendor/tufte.css'), text('tufte.css')]).then(function (t) {
      var up = new CSSStyleSheet(), faces = [], rest = [];
      up.replaceSync(t[0].replace(/^@charset[^;]*;/, '').replace(/url\("et-book\//g, 'url("' + FILES + '/vendor/et-book/'));
      [].forEach.call(up.cssRules, function (r) { if (r instanceof CSSFontFaceRule) faces.push(r.cssText); else rest.push(rule(r)); });
      var body = rest.join('\n').replace(/(\d*\.?\d+)rem\b/g, 'calc($1 * var(--tufte-rem))');
      var sheet = new CSSStyleSheet();
      sheet.replaceSync(faces.join('\n') + '\n.tkt-tufte-src { display: none !important; }\n@scope (.tkt-tufte) {\n' + body + '\n' + t[1] + '\n}\n');
      document.adoptedStyleSheets = document.adoptedStyleSheets.concat(sheet);
      return Promise.all(['1em et-book', 'italic 1em et-book', 'bold 1em et-book'].map(function (f) { return document.fonts.load(f); })).catch(function () {});
    }));
  }
  function frame() { return new Promise(function (ok) { requestAnimationFrame(ok); }); }
  function basic(el, on) {
    el._tktTufte = on !== false;
    if (!el._tktTufte) {
      el.classList.remove('tkt-tufte');
      return Promise.resolve(el);
    }
    return load().then(frame).then(function () {
      el.classList.toggle('tkt-tufte', !!el._tktTufte);
      return el;
    });
  }
  // a node as tufte's markup would have it: the page's own controls gone, a wrapped list or table as itself, and no ids or urns to be found in place of the node's
  function plain(n) {
    var c = n.cloneNode(true);
    c.querySelectorAll('.tkt-rail-ends, .tkt-section-acts, .tkt-section-nudge, .tkt-section-grip, button').forEach(function (x) { x.remove(); });
    [c].concat([].slice.call(c.querySelectorAll('*'))).forEach(function (x) { x.removeAttribute('id'); x.removeAttribute('data-urn'); x.classList.remove('tkt-wysiwyg', 'tkt-tufte-src'); });
    if (c.matches('.tkt-md-list-wrap, .tkt-md-table-wrap')) return c.querySelector('ul, ol, table') || c;
    if (c.matches('.tkt-section-chip')) {
      var title = n.querySelector('.tkt-section-title'), h = document.createElement(c.matches(HEADS) ? c.tagName : 'h3');
      h.textContent = (title || n).textContent.trim();
      return h;
    }
    return c;
  }
  // markdown nodes as tufte's article, a section at each heading
  function article(nodes) {
    var art = document.createElement('article'), sec = null;
    function section() { sec = art.appendChild(document.createElement('section')); return sec; }
    nodes.forEach(function (n) {
      var c = plain(n);
      if (!c) return;
      if (c.matches(HEADS)) section().append(c);
      else (sec || section()).append(c);
    });
    return art;
  }
  // a copy taken away, the nodes it stood for shown again
  function drop(art) {
    art.remove();
    art._tktNodes.forEach(function (n) { if (n._tktTufteBy === art) { n._tktTufteBy = null; n.classList.remove('tkt-tufte-src'); } });
  }
  // a whole body in two columns in place: its container is the root, so its own nodes stay live for the other modes, and copies inside it give way
  function inPlace(host, on) {
    host._tktTufte = on;
    [].slice.call(host.querySelectorAll(':scope > .tkt-tufte-two')).forEach(drop);
    return basic(host, on).then(function () {
      host.classList.toggle('tkt-tufte-two', !!host._tktTufte);
      return host;
    });
  }
  // markdown nodes in two columns: all of a body's nodes in place, and a run of some of them by a copy before the first, which takes the place of any copy over some of them; off, the copies over them go
  function two(nodes, on) {
    var host = nodes instanceof Element ? nodes : null;
    nodes = host ? [].slice.call(host.children) : [].slice.call(nodes || []);
    nodes = nodes.filter(function (n) { return !n.matches('.tkt-tufte-two'); });
    if (!nodes.length) return Promise.resolve(null);
    on = on !== false;
    nodes.forEach(function (n) { n._tktTufte = on; });
    var up = nodes[0].parentElement;
    if (!host && up && [].every.call(up.children, function (k) { return k.matches('.tkt-tufte-two') || nodes.indexOf(k) >= 0; })) host = up;
    if (host) return inPlace(host, on);
    if (on && up && up.classList.contains('tkt-tufte-two')) return Promise.resolve(up);
    var arts = nodes.map(function (n) { return n._tktTufteBy; }).filter(function (a, i, all) { return a && all.indexOf(a) === i; });
    if (!on) {
      arts.forEach(drop);
      return Promise.resolve(null);
    }
    var over = arts.filter(function (a) { return nodes.every(function (n) { return a._tktNodes.indexOf(n) >= 0; }); })[0];
    if (over) return Promise.resolve(over);
    var art = article(nodes);
    art.classList.add('tkt-tufte-two');
    art._tktNodes = nodes;
    return basic(art).then(function () {
      if (!nodes[0]._tktTufte || (up && up._tktTufte)) return null;
      nodes.map(function (n) { return n._tktTufteBy; }).filter(Boolean).forEach(drop);
      nodes[0].before(art);
      nodes.forEach(function (n) { n._tktTufteBy = art; n.classList.add('tkt-tufte-src'); });
      return art;
    });
  }
  window.tktUi._tufte = { basic: basic, two: two, load: load };
})();
