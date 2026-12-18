// plugins/ui/web/urn.js against tests/fixtures/urn.json, under quickjs: amk --js tests/urn_check.js <urn.js> <urn.json>
std.loadScript(scriptArgs[1]);
var ex = JSON.parse(std.loadFile(scriptArgs[2])), urn = globalThis.tkt.urn, K = ex.kinds, bad = [];

function shown(u) { return u && [u.kind, u.id, u.view, u.params, String(u)]; }
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

ex.parse.forEach(function (c) {
  var got = shown(urn.parse(c.text, K)) || null, want = c.none ? null : [c.kind, c.id, c.view, c.params || {}, c.canonical];
  if (!same(got, want)) bad.push('parse ' + c.text + ': ' + JSON.stringify(got));
});
ex.find.forEach(function (c) {
  var got = urn.find(c.text, K).map(String);
  if (!same(got, c.found)) bad.push('find ' + c.text + ': ' + JSON.stringify(got));
});
ex.encode.forEach(function (c) {
  var got = String(new urn.Urn(c.kind, c.id, c.view));
  if (got !== c.canonical) bad.push('encode ' + c.id + ': ' + got);
});
ex.same.forEach(function (g) {
  var first = urn.parse(g[0], K);
  g.forEach(function (t) { if (!first.equals(urn.parse(t, K))) bad.push('same ' + t); });
});
ex.differ.forEach(function (p) {
  if (urn.parse(p[0], K).equals(urn.parse(p[1], K))) bad.push('differ ' + p.join(' '));
});

ex.json.forEach(function (c) {
  var u = urn.load(c.from, K), back = u && urn.load(u.toJSON(), K);
  if (c.none ? u !== null : !(u && same(u.toJSON(), c.json) && String(back) === c.json.urn && String(urn.load(String(u), K)) === c.json.urn))
    bad.push('json ' + JSON.stringify(c.from) + ': ' + JSON.stringify(u));
});

ex.routes.unroute.forEach(function (c) {
  var u = urn.unroute(c.path, c.query, ex.routes.table), got = u ? String(u) : null;
  if (got !== c.urn) bad.push('unroute ' + c.path + ': ' + got);
});
ex.routes.href.forEach(function (c) {
  var got = urn.parse(c.urn, K).href(ex.routes.table);
  if (got !== c.href) bad.push('href ' + c.urn + ': ' + got);
});
ex.routes.long.forEach(function (c) {
  var got = urn.longPath(c.path, c.site, ex.routes.short);
  if (got !== c.long) bad.push('longPath ' + c.path + ': ' + got);
});

bad.forEach(function (b) { std.err.puts(b + '\n'); });
std.exit(bad.length ? 1 : 0);
