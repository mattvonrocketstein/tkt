// every json form on the page: a document in a Jedison form against one part of the schema, with the json it would save beside it
(function () {
  if (!window.Jedison) return;
  var boxes = document.querySelectorAll('.tkt-plugin-detail');
  var split = document.getElementById('tkt-plugin-split');
  if (split) split.addEventListener('change', function () {
    boxes.forEach(function (b) { b.classList.toggle('tkt-split', split.checked); });
  });
  var glyphs = { 'jedi-array-delete': ['✕', 'Delete item'], 'jedi-array-move-up': ['↑', 'Move up'], 'jedi-array-move-down': ['↓', 'Move down'] };
  // keys the form shows but nobody filled in, an empty string or list, are left out of the json as if never there
  var prune = function (v) {
    if (Array.isArray(v)) return v.map(prune);
    if (!v || typeof v !== 'object') return v;
    var o = {};
    Object.keys(v).forEach(function (k) {
      var x = prune(v[k]);
      if (x === '' || (Array.isArray(x) && !x.length)) return;
      o[k] = x;
    });
    return o;
  };
  // the schema part a form edits, with its url as id so refs to other plugins' schema files resolve and fetch
  var part = function (s, def, url) {
    var p = JSON.parse(JSON.stringify(s.$defs[def === 'globals' ? 'config' : def]));
    if (def === 'globals' && p.properties) delete p.properties.plugins;
    return Object.assign(p, { $schema: s.$schema, $id: new URL(url, location.href).href, $defs: s.$defs });
  };
  var schemas = {};
  boxes.forEach(function (wrap) {
    var box = wrap.querySelector('.tkt-jedison-form'), out = wrap.querySelector('.tkt-jedison-json');
    var data = JSON.parse(wrap.querySelector('.tkt-jedison-data').textContent || 'null');
    var url = box.dataset.schema;
    schemas[url] = schemas[url] || fetch(url).then(function (r) { return r.json(); });
    var refs = new Jedison.RefParser();
    schemas[url].then(function (s) {
      var schema = part(s, box.dataset.def, url);
      return refs.dereference(schema).then(function () { return schema; });
    }).then(function (schema) {
      var ed = new Jedison.Create({
        container: box,
        theme: new Jedison.Theme(),
        schema: schema,
        data: data === null ? undefined : data,
        readOnly: box.dataset.readonly === 'true',
        keepMissingSchemaFields: true,
        refParser: refs
      });
      // the per-item buttons become small glyphs with their words as tooltips; jedison redraws them, so this reruns on each change
      var compact = function () {
        Object.keys(glyphs).forEach(function (c) {
          box.querySelectorAll('button.' + c + ':not(.tkt-icon-btn)').forEach(function (b) {
            b.classList.add('tkt-icon-btn'); b.title = glyphs[c][1]; b.setAttribute('aria-label', glyphs[c][1]); b.textContent = glyphs[c][0];
          });
        });
      };
      // a record with a label or name field, such as an action or a menu entry, is headed by it rather than by its kind
      var heads = function () {
        box.querySelectorAll('label.jedi-legend[id^="legend-label-"]').forEach(function (l) {
          var key = l.id.slice('legend-label-'.length);
          if (!l.dataset.kind) l.dataset.kind = l.textContent;
          var f = box.querySelector('[id="' + key + '-label"]'), n = box.querySelector('[id="' + key + '-name"]');
          if (!f && !n) return;
          var text = (f && f.value.trim()) || (n && n.value.trim()) || l.dataset.kind;
          if (l.textContent !== text) l.textContent = text;
        });
      };
      // each list or object at the top is a tab of its own, and the plain fields share a General tab
      var bar = document.createElement('span'), current = null;
      bar.className = 'tkt-tabs tkt-jedison-tabs';
      bar.setAttribute('role', 'tablist');
      box.parentNode.insertBefore(bar, box);
      var sections = function () {
        var slot = box.querySelector('.jedi-children-slot');
        if (!slot) return [];
        return Array.prototype.map.call(slot.children, function (c) {
          var big = c.dataset.type === 'array' || c.dataset.type === 'object';
          var l = big && c.querySelector('.jedi-legend, .jedi-label');
          return { el: c, name: big && l ? (l.dataset.kind || l.textContent.trim()) : 'General' };
        });
      };
      var tabs = function () {
        var all = sections(), names = [];
        all.forEach(function (s) { if (names.indexOf(s.name) < 0) names.push(s.name); });
        if (names.indexOf(current) < 0) current = names[0];
        if (bar.dataset.names !== names.join('|')) {
          bar.dataset.names = names.join('|');
          bar.innerHTML = '';
          names.forEach(function (n) {
            var a = document.createElement('a');
            a.href = '#'; a.className = 'tkt-tab'; a.setAttribute('role', 'tab'); a.textContent = n;
            a.addEventListener('click', function (e) { e.preventDefault(); current = n; tabs(); });
            bar.appendChild(a);
          });
        }
        bar.hidden = names.length < 2;
        Array.prototype.forEach.call(bar.children, function (a) {
          var on = a.textContent === current;
          a.classList.toggle('tkt-tab-active', on); a.setAttribute('aria-selected', on);
        });
        all.forEach(function (s) { var off = names.length > 1 && s.name !== current; if (s.el.hidden !== off) s.el.hidden = off; });
      };
      // a field's description becomes its tooltip, shown in full only while the field has focus
      var hints = function () {
        box.querySelectorAll('[data-type] > .jedi-description').forEach(function (d) {
          var f = d.parentNode, t = d.textContent.trim();
          if (t && f.title !== t) f.title = t;
        });
      };
      new MutationObserver(function () { compact(); heads(); tabs(); hints(); }).observe(box, { childList: true, subtree: true });
      box.addEventListener('input', heads);
      compact();
      heads();
      tabs();
      hints();
      var show = function () { out.textContent = JSON.stringify(prune(ed.getValue()), null, 2); };
      ed.on('change', show);
      show();
    }, function (e) { box.textContent = 'could not load the schema: ' + e; });
  });
})();
