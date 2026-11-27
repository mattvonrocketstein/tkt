// tracker references as urns, tkt.urn: the same grammar as libtkt.urn.Urn, whose examples are tests/fixtures/urn.json
(function (root) {
  'use strict';
  var tkt = root.tkt = root.tkt || {};
  var KIND = /^[a-z][a-z0-9-]*$/, STOP = /[ \t\n\r\f\v"'<>`]+/, BAD_ESCAPE = /%(?![0-9A-Fa-f]{2})/;
  var ENCODED = ' \t\n\r\f\v%;"\'<>`', TRAILING = ',.;:!?)]', OPENING = '([';
  // each short form's kind, and the kind and id prefix it stands for
  var SHORT = { github: ['src', 'github:'] };
  var LINES = /#[Ll]?(\d+)(?:-[Ll]?(\d+))?$/;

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
    }
  };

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

  function Urn(kind, id, view) {
    this.kind = kind;
    this.id = id;
    this.view = view || '';
  }
  Urn.prototype.toString = function () {
    return 'urn:tkt:' + this.kind + ':' + encode(this.id) + (this.view ? ';view=' + this.view : '');
  };
  // its string as urn, then its kind, id and view, then the properties its kind gives
  Urn.prototype.toJSON = function () {
    var out = { urn: String(this), kind: this.kind, id: this.id, view: this.view }, more = FIELDS[this.kind], k, got;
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
    if (head === 'urn:tkt:') { s = s.slice(8); ours = true; }
    else if (head.slice(0, 4) === 'tkt:') { s = s.slice(4); ours = true; }
    else if (head.slice(0, 4) === 'urn:') s = s.slice(4);
    at = s.indexOf(':');
    if (at < 0) return null;
    kind = s.slice(0, at).toLowerCase();
    rest = s.slice(at + 1);
    known = known || api.kinds;
    if (!KIND.test(kind) || kind === 'urn' || kind === 'tkt' || !(ours || known.indexOf(kind) >= 0)) return null;
    m = /;view=([^;]*)$/.exec(rest);
    if (m) {
      view = m[1].toLowerCase();
      rest = rest.slice(0, m.index);
      if (!KIND.test(view)) return null;
    }
    if (!rest || rest.slice(0, 2) === '//' || STOP.test(rest) || rest.indexOf(';') >= 0 || BAD_ESCAPE.test(rest)) return null;
    try { id = decodeURIComponent(rest); } catch (e) { return null; }
    if (Object.prototype.hasOwnProperty.call(SHORT, kind)) { id = SHORT[kind][1] + id; kind = SHORT[kind][0]; }
    if (kind === 'src') {
      if (!split(id)) return null;
      id = split(id).join(':');
    }
    return new Urn(kind, id, view);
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
    return parse(value.urn || String(new Urn(String(value.kind || ''), String(value.id || ''), String(value.view || ''))), known);
  }

  var api = tkt.urn = { Urn: Urn, parse: parse, load: load, find: find, encode: encode, split: split, lines: lines, kinds: ['ticket', 'src', 'github'] };
})(typeof window !== 'undefined' ? window : globalThis);
