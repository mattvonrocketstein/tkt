// tkt.urn.elements in plugins/ui/web/urn.js over a stand-in page, under quickjs: tkt --js tests/urn_elements_check.js <urn.js>
std.loadScript(scriptArgs[1]);
var urn = globalThis.tkt.urn, bad = [];

function el(name, value) { return { name: name, getAttribute: function () { return value; } }; }
var page = [
  el('card', 'urn:tkt:ticket:abcdef1234'),
  el('status', 'urn:tkt:ticket:abcdef1234;field=status'),
  el('type', 'urn:tkt:ticket:abcdef1234;field=type'),
  el('other', 'urn:tkt:ticket:9999;field=status'),
  el('wiki', 'urn:tkt:wiki:Home;field=status'),
];
var root = { querySelectorAll: function () { return page; } };

function names(value) { return urn.elements(value, root).map(function (e) { return e.name; }).join(','); }
[
  ['urn:tkt:ticket:abcdef1234;field=status;prompt=roles/planner', 'status'],
  ['urn:tkt:ticket:abcdef;field=status', 'status'],
  ['urn:tkt:ticket:abcdef', 'card'],
  ['urn:tkt:wiki:Home;field=status', 'wiki'],
  ['urn:tkt:wiki:home;field=status', ''],
  ['not a urn', ''],
].forEach(function (c) {
  var got = names(c[0]);
  if (got !== c[1]) bad.push(c[0] + ': ' + got + ', not ' + c[1]);
});

if (bad.length) { std.err.puts(bad.join('\n') + '\n'); std.exit(1); }
