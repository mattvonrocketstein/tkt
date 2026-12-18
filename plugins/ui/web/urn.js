// tracker references as urns, tkt.urn: the same grammar as libtkt.urn.Urn, whose examples are tests/fixtures/urn.json
(function (root) {
  'use strict';
  var tkt = root.tkt = root.tkt || {};
  var KIND = /^[a-z][a-z0-9-]*$/, VALUE = /^(?:[A-Za-z0-9]|%[0-9A-Fa-f]{2})(?:[A-Za-z0-9_./-]|%[0-9A-Fa-f]{2})*$/, PARAM_VALUE = /^(?:[A-Za-z0-9]|%[0-9A-Fa-f]{2})(?:[A-Za-z0-9_./:-]|%[0-9A-Fa-f]{2})*$/,PLAIN = /[A-Za-z0-9_./-]/, ROOT = '/', PARAMS = /(;[^;=]*=[^;]*)+$/, STOP = /[ \t\n\r\f\v"'<>`]+/, BAD_ESCAPE = /%(?![0-9A-Fa-f]{2})/;
  var ENCODED = ' \t\n\r\f\v%;"\'<>`', TRAILING = ',.;:!?)]', OPENING = '([';
  // each short form's kind, and the kind and id prefix it stands for
  var SHORT = { github: ['src', 'github:'] };
  var LINES = /#[Ll]?(\d+)(?:-[Ll]?(\d+))?$/;
  // the kinds whose text has fields, named as the segment after the id, and children after :/; each one's section field, and those whose children are comments
  var FIELDED = ['ticket', 'wiki'], FIELD = /^[a-z][a-z0-9_]*$/, SECTIONS = { ticket: 'description', wiki: 'body' }, COMMENTED = ['ticket'], COMMENT = /^-?[1-9][0-9]*$/;

  // a src id's provider, meta and path, meta empty when the id leaves it out; null for an id that is not a src's
  function split(id) {
    var at = id.indexOf(':'), provider = id.slice(0, at), rest = id.slice(at + 1), at2 = rest.indexOf(':');
    var meta = at2 < 0 ? '' : rest.slice(0, at2), path = at2 < 0 ? rest : rest.slice(at2 + 1);
    if (at < 0 || !KIND.test(provider) || !path || (at2 < 0 && path[0] === '@')) return null;
    var m = LINES.exec(path);
    if (m) {
      var start = +m[1], end = +(m[2] || m[1]);
      if (!(start > 0 && start <= end) || m.index === 0) return null;
      path = path.slice(0, m.index) + (end === start ? '#L' + start : '#L' + start + '-L' + end);
    }
    return [provider, meta, path];
  }

  // a src path's lines, as github's fragment gives them: its path without them, and L10 or L10-L20
  function lines(path) {
    var m = LINES.exec(path);
    return m ? [path.slice(0, m.index), m[0].slice(1)] : [path, ''];
  }

  // each kind's json properties, as its kind's class in libtkt lists them
  var FIELDS = {
    src: function (id) {
      var p = split(id), at = p[1].indexOf('@'), l = lines(p[2]);
      return { provider: p[0], meta: p[1], path: l[0], ref: at < 0 ? '' : p[1].slice(at + 1), lines: l[1] };
    },
    mcp: function (id) {
      var at = id.indexOf(':');
      if (at < 0) return {};
      return { primitive: id.slice(0, at), name: id.slice(at + 1) };
    },
    model: function (id) {
      var at = id.indexOf(':');
      return at < 0 ? { backend: id, model: '' } : { backend: id.slice(0, at), model: id.slice(at + 1) };
    }
  };

  // a fielded kind's id and params, as libtkt's unpathed reads them: a field as the segment after the id, then its children after :/, the first a comment for a kind whose children are comments, the last a section; null for a bad child
  function unpathed(kind, rest, params) {
    var kids = rest.split(':/'), head = kids.shift(), found = {}, c = head.lastIndexOf(':'), merged, k;
    if (c > 0 && FIELD.test(head.slice(c + 1))) { found.field = head.slice(c + 1); head = head.slice(0, c); }
    if (kids.length && COMMENTED.indexOf(kind) >= 0 && !found.field) {
      found.comment = kids.shift();
      if (!COMMENT.test(found.comment)) return null;
    }
    if (kids.length) {
      if (!kids.every(function (s) { return VALUE.test(s); })) return null;
      try {
        found.at = decodeURIComponent(kids[kids.length - 1]).toLowerCase();
        if (kids.length > 1) found.under = kids.slice(0, -1).map(function (s) { return decodeURIComponent(s).toLowerCase(); }).join('/');
      } catch (e) { return null; }
    }
    for (k in found) if (params.hasOwnProperty(k) && params[k] !== found[k]) return null;
    if (kids.length && !head) return null;
    merged = Object.assign({}, found);
    for (k in params) if (!found.hasOwnProperty(k)) merged[k] = params[k];
    if (merged.at && merged.field === SECTIONS[kind]) delete merged.field;
    return [head, merged];
  }

  function hex(c) {
    var o = c.charCodeAt(0);
    return '%' + (o < 16 ? '0' : '') + o.toString(16).toUpperCase();
  }

  function encode(id) {
    var out = '', i;
    for (i = 0; i < id.length; i++) out += ENCODED.indexOf(id[i]) >= 0 ? hex(id[i]) : id[i];
    if (out.slice(0, 2) === '//') out = '%2F' + out.slice(1);
    if (out && TRAILING.indexOf(out[out.length - 1]) >= 0) out = out.slice(0, -1) + hex(out[out.length - 1]);
    return out;
  }

  // a value as a urn carries it: percent-encoded but for letters, digits, and a dot, dash, underscore or slash after its first character; a param's keeps its colons too
  function encodeValue(value, signed, colon) {
    if (signed && /^-[0-9]/.test(String(value))) return '-' + encodeValue(String(value).slice(1), false, colon);
    var bytes = unescape(encodeURIComponent(String(value))), out = '', i;
    for (i = 0; i < bytes.length; i++) out += (PLAIN.test(bytes[i]) || (colon && bytes[i] === ':')) && !(i === 0 && '_./-:'.indexOf(bytes[i]) >= 0) ? bytes[i] : hex(bytes[i]);
    return out;
  }

  // a title as an id or an anchor names it: lowercased, each run of other characters a dash
  function slug(title) {
    return String(title).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  }

  // params are its other ;key=value pairs, such as the bot it is said to; the tracker itself has no kind and / as its id
  function Urn(kind, id, view, params) {
    this.kind = kind;
    this.id = id;
    this.view = view || '';
    this.params = params || {};
  }
  Urn.prototype.root = function () { return !this.kind && this.id === ROOT; };
  Urn.prototype.toString = function () {
    var sectioned = !this.root() && !(this.kind === 'src' && LINES.test(this.id)), id = sectioned ? encode(this.id).replace(/#/g, '%23') : encode(this.id);
    var p = this.params, pathed = FIELDED.indexOf(this.kind) >= 0 && !!id, own = pathed ? { at: 1, comment: 1, field: 1, under: 1 } : sectioned ? { at: 1 } : {};
    if (pathed) {
      var field = p.comment ? '' : p.field || (p.at ? SECTIONS[this.kind] || '' : '');
      var under = p.at && p.under ? p.under.split('/').map(function (s) { return ':/' + encodeValue(s); }).join('') : '';
      id = id.replace(/:/g, '%3A') + (p.comment ? ':/' + encodeValue(p.comment, true) : field ? ':' + field : '') + under + (p.at ? ':/' + encodeValue(p.at) : '');
    }
    var out = 'urn:tkt:' + (this.root() ? ROOT : this.kind + (id ? ':' + id : '')), k;
    if (sectioned && !pathed && p.at) out += '#' + encodeValue(p.at);
    out += this.view ? ';view=' + this.view : '';
    for (k in p) if (!own[k]) out += ';' + k + '=' + encodeValue(p[k], true, true);
    return out;
  };
  // its string as urn, then its kind, id and view, any params, then the properties its kind gives
  Urn.prototype.toJSON = function () {
    var out = { urn: String(this), kind: this.kind, id: this.id, view: this.view }, more = FIELDS[this.kind], k, got;
    if (Object.keys(this.params).length) out.params = this.params;
    got = more ? more(this.id) : {};
    for (k in got) out[k] = got[k];
    return out;
  };
  Urn.prototype.identity = function () { return new Urn(this.kind, this.id); };
  Urn.prototype.equals = function (other) {
    return other instanceof Urn && other.kind === this.kind && other.id === this.id;
  };

  // a urn from the whole of a text, a bare kind checked against known, else tkt.urn.kinds; null for text that is not one
  function parse(text, known) {
    var s = String(text), ours = false, head = s.slice(0, 8).toLowerCase(), at, kind, rest, view = '', m, id;
    var params = {}, pairs, i, kv, root;
    if (head === 'urn:tkt:') { s = s.slice(8); ours = true; }
    else if (head.slice(0, 4) === 'tkt:') { s = s.slice(4); ours = true; }
    else if (head.slice(0, 4) === 'urn:') s = s.slice(4);
    root = ours && s[0] === ROOT;
    at = s.indexOf(':');
    // a kind on its own, as urn:tkt:ticket names it, is a urn of ours with no id
    m = ours && !root ? /^[a-z][a-z0-9-]*/.exec(s) : null;
    var bare = !!m && (at < 0 || s.slice(0, at).indexOf(';') >= 0);
    if (!root && !bare && at < 0) return null;
    kind = root ? '' : (bare ? m[0] : s.slice(0, at)).toLowerCase();
    rest = root ? s : s.slice(bare ? m[0].length : at + 1);
    known = known || api.kinds;
    if (!root && (!KIND.test(kind) || kind === 'urn' || kind === 'tkt' || !(ours || known.indexOf(kind) >= 0))) return null;
    m = PARAMS.exec(rest);
    if (m) {
      pairs = m[0].slice(1).split(';');
      for (i = 0; i < pairs.length; i++) {
        kv = pairs[i].split('=');
        if (kv.length === 2) kv[0] = kv[0].toLowerCase();
        if (kv.length !== 2 || !KIND.test(kv[0]) || !PARAM_VALUE.test(/^-[0-9]/.test(kv[1]) ? kv[1].slice(1) : kv[1]) || params.hasOwnProperty(kv[0])) return null;
        try { params[kv[0]] = decodeURIComponent(kv[1]); } catch (e) { return null; }
      }
      rest = rest.slice(0, m.index);
    }
    // a section is named without regard to case, and a view is a kind's own word
    ['at', 'view'].forEach(function (k) { if (params.hasOwnProperty(k)) params[k] = params[k].toLowerCase(); });
    if (params.hasOwnProperty('view')) {
      view = params.view;
      delete params.view;
      if (!KIND.test(view)) return null;
    }
    if (root) return rest === ROOT ? new Urn('', ROOT, view, params) : null;
    // a section after the id, as a link names it, is its at param; a src path's fragment that names lines is its lines instead
    if (!(kind === 'src' && LINES.test(rest)) && !Object.prototype.hasOwnProperty.call(SHORT, kind) && rest.indexOf('#') >= 0) {
      var section = rest.slice(rest.indexOf('#') + 1).toLowerCase(), sec;
      rest = rest.slice(0, rest.indexOf('#'));
      if (!section || !VALUE.test(section)) return null;
      try { sec = decodeURIComponent(section); } catch (e) { return null; }
      if (params.hasOwnProperty('at') && params.at !== sec) return null;
      delete params.at;
      params = Object.assign({ at: sec }, params);
    }
    if (FIELDED.indexOf(kind) >= 0) {
      params = unpathed(kind, rest, params);
      if (!params) return null;
      rest = params[0];
      params = params[1];
    }
    if (!rest && ours) return new Urn(kind, '', view, params);
    if (kind === 'kind' && KIND.test(rest)) return new Urn(rest.toLowerCase(), '', view, params);
    if (!rest || rest.slice(0, 2) === '//' || STOP.test(rest) || rest.indexOf(';') >= 0 || BAD_ESCAPE.test(rest)) return null;
    try { id = decodeURIComponent(rest); } catch (e) { return null; }
    if (Object.prototype.hasOwnProperty.call(SHORT, kind)) { id = SHORT[kind][1] + id; kind = SHORT[kind][0]; }
    if (kind === 'src') {
      if (!split(id)) return null;
      id = split(id).join(':');
    }
    return new Urn(kind, id, view, params);
  }

  function strip(word) {
    while (word && OPENING.indexOf(word[0]) >= 0) word = word.slice(1);
    while (word && TRAILING.indexOf(word[word.length - 1]) >= 0) word = word.slice(0, -1);
    return word;
  }

  // the urns in free text, in order, each ending before any trailing punctuation
  function find(text, known) {
    return String(text).split(STOP).map(function (w) { return parse(strip(w), known); }).filter(Boolean);
  }

  // a urn from any of its forms: a urn, its text, or its json, by its urn or its kind, id and view; null for none
  function load(value, known) {
    if (value instanceof Urn || typeof value === 'string') return parse(String(value), known);
    if (!value || typeof value !== 'object') return null;
    return parse(value.urn || String(new Urn(String(value.kind || ''), String(value.id || ''), String(value.view || ''), value.params)), known);
  }

  // the elements under root standing for a urn: its kind and id, a ticket's by either id's prefix, and the field and section it names or none
  function elements(value, root) {
    var want = load(value), field, at, scope = root || (typeof document !== 'undefined' ? document : null);
    if (!want || !scope) return [];
    field = want.params.field || '';
    at = want.params.at || '';
    return [].filter.call(scope.querySelectorAll('[data-urn]'), function (el) {
      var u = parse(el.getAttribute('data-urn'));
      if (!u || u.kind !== want.kind || (u.params.field || '') !== field || (u.params.at || '') !== at) return false;
      if (u.kind !== 'ticket') return u.id === want.id;
      var a = u.id.toLowerCase(), b = want.id.toLowerCase();
      return a.indexOf(b) === 0 || b.indexOf(a) === 0;
    });
  }

  // an element that stands for one of a kind: its urn in data-urn and, unless cls is false, the kind's class tkt-<kind>
  function mark(el, kind, id, cls) {
    el.setAttribute('data-urn', String(new Urn(kind, String(id))));
    if (cls !== false) el.classList.add('tkt-' + kind);
    return el;
  }

  // each kind's routes by view and its list page, as the ui plugin's init writes them into the skin header; all of them with no kind
  var ROUTED = null;
  function routes(kind) {
    if (!ROUTED) {
      var at = typeof document !== 'undefined' && document.querySelector('[data-tkt-routes]');
      try { ROUTED = at ? JSON.parse(at.dataset.tktRoutes) : {}; } catch (e) { ROUTED = {}; }
    }
    return kind === undefined ? ROUTED : ROUTED[kind] || {};
  }

  // its view's address below the site, from its kind's routes, the id filled in whole or by path, as libtkt's href makes it; empty for a view its kind does not route
  Urn.prototype.href = function (table) {
    var route = ((table ? table[this.kind] : routes(this.kind)) || {}).routes, id = this.id;
    route = route && route[this.view || ''];
    if (!route) return '';
    return api.site + route.replace('{id}', encodeURIComponent(id)).replace('{path}', pathOf(this.kind, id).split('/').map(encodeURIComponent).join('/'));
  };
  // what one of its kind is called, as libtkt's noun gives it, else its kind
  Urn.prototype.noun = function () { return routes(this.kind).noun || this.kind; };
  // an id as its detail's path, as its kind's path_of in libtkt gives it: a src with no meta as its provider then its path
  function pathOf(kind, id) {
    var p = kind === 'src' && split(id);
    return p && !p[1] ? p[0] + '/' + p[2] : id;
  }

  // a path under a plugin's short route, as /w for the wiki, as that plugin's own path, both below site
  function longPath(path, site, short) {
    var r = short || root.TKT_ROUTES || {}, name, at;
    site = site || '';
    for (name in r) {
      at = site + r[name];
      if (r[name] && (path === at || path.indexOf(at + '/') === 0)) return site + '/ext/tkt/plugin/' + name + path.slice(at.length);
    }
    return path;
  }

  // the urn a page's path and query name by the routes, a route read backwards: its id where the route puts it, or, as fossil takes either, after the page's name or in its name query; null for none
  function unroute(path, query, table) {
    var all = table || routes(), q = query || {}, kind, view, t, head, key, rest, tail, id;
    for (kind in all) for (view in all[kind].routes || {}) {
      t = all[kind].routes[view].split('?');
      head = t[0].split(/\{(?:id|path)\}/)[0].replace(/\/$/, '');
      key = (/(?:^|&)([^=&]+)=\{id\}/.exec(t[1] || '') || [])[1] || 'name';
      if (!head || head === t[0] && !t[1] || (path !== head && path.indexOf(head + '/') !== 0)) continue;
      rest = path.slice(head.length + 1);
      tail = t[0].split(/\{(?:id|path)\}/)[1] || '';
      if (tail) {
        if (rest.slice(-tail.length) !== tail) continue;
        rest = rest.slice(0, -tail.length);
      }
      if (t[0] !== head && /^\{id\}/.test(t[0].slice(head.length + 1)) && rest.indexOf('/') >= 0) continue;
      try { id = (q.get ? q.get(key) : q[key]) || decodeURIComponent(rest); } catch (e) { continue; }
      if (id) return new Urn(kind, id, view);
    }
    return null;
  }

  // whether a urn's text is one any pattern names, as libtkt.urn.fits reads them: a kind may be alternatives, and a * stays within one segment
  function fits(patterns, urn) {
    var text = String(urn), glob = function (s) { return s.split('**').map(function (q) { return q.split('*').map(function (p) { return p.replace(/[.+?^${}()|[\]\\]/g, '\\$&'); }).join('[^:#;]*'); }).join('.*'); };
    return [].concat(patterns || []).some(function (p) {
      p = String(p).replace(/%2a/gi, '*');
      var m = /^(urn:tkt:)\(([\w|-]+)\)(:.*)?$/.exec(p), alts = m ? m[2].split('|').map(function (k) { return m[1] + k + (m[3] || ''); }) : [p];
      return alts.some(function (a) { return new RegExp('^' + glob(a) + '$').test(text); });
    });
  }
  var PATHISH = /(?:(?:file|repo):\/\/)?[~.\/\w@+-][\w@.+~\/-]*(?::\d+(?::\d+)?|#L\d+(?:-L?\d+)?)?/g;
  var URLISH = /\b[a-z][a-z0-9+.-]*:\/\/\S+/gi;
  // the words of a text that may be paths, each where it starts and the word, as a path provider is asked them: none inside a web address, nor right after a word
  function paths(text) {
    var out = [], skip = [], m;
    URLISH.lastIndex = 0;
    while ((m = URLISH.exec(text))) if (!/^(?:file|repo):\/\//i.test(m[0])) skip.push([m.index, m.index + m[0].length]);
    PATHISH.lastIndex = 0;
    while ((m = PATHISH.exec(text))) {
      if (skip.some(function (s) { return m.index < s[1] && m.index + m[0].length > s[0]; })) continue;
      if (m.index && /[\w@:]/.test(text[m.index - 1])) continue;
      out.push([m.index, m[0]]);
    }
    return out;
  }
  // a path along a graph, as libtkt's harness Trace: its steps in the order reached and at, the one it stands on; adding steps on from at, dropping those ahead, and a step whose ref is here's is no step
  function Trace(steps, at) {
    this.steps = (steps || []).slice();
    this.at = at == null ? Math.max(this.steps.length - 1, 0) : at;
  }
  function refOf(s) { return typeof s === 'string' ? s : s && s.ref; }
  Object.defineProperties(Trace.prototype, {
    length: { get: function () { return this.steps.length; } },
    here: { get: function () { return this.steps[this.at]; } },
    behind: { get: function () { return this.steps.length ? this.at : 0; } },
    ahead: { get: function () { return this.steps.length ? this.steps.length - 1 - this.at : 0; } },
  });
  Trace.prototype.step = function (by) {
    var to = this.at + by;
    return by && to >= 0 && to < this.steps.length ? new Trace(this.steps, to) : this;
  };
  Trace.prototype.add = function (s) {
    var kept = this.steps.slice(0, this.at + 1), ref = refOf(s);
    if (kept.length && ref != null && refOf(kept[kept.length - 1]) === ref) return new Trace(kept);
    return new Trace(kept.concat([s]));
  };
  Trace.prototype.put = function (s) {
    if (!this.steps.length) return new Trace([s]);
    var steps = this.steps.slice();
    steps[this.at] = s;
    return new Trace(steps, this.at);
  };
  Trace.prototype.forEach = function (fn) { this.steps.forEach(fn); };

  var api = tkt.urn = { Urn: Urn, Trace: Trace, fits: fits, parse: parse, load: load, find: find, paths: paths, encode: encode, encodeValue: encodeValue, slug: slug, split: split, lines: lines, mark: mark, elements: elements, routes: routes, longPath: longPath, unroute: unroute, kinds: ['ticket', 'src', 'github'], site: '' };
})(typeof window !== 'undefined' ? window : globalThis);
