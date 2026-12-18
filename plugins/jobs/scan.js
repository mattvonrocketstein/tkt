// the urns a log names as the console finds them, each source path as its src urn, each with its line and the tool whose call named it, printed as one json array
scriptArgs.slice(1).forEach(function (s) { std.loadScript(s); });
var tkt = globalThis.tkt, given = JSON.parse(std.in.readAsString()), tree = given.tree && given.tree.root ? tkt.git.paths(given.tree) : null, out = [];

// a urn written as a template names nothing: its id a shell variable or a placeholder, or cut short by one as the console's chips are
function named(u, text, at) { return !/[$<>{}]/.test(String(u)) && !/^:?[<{$]/.test(text.slice(at + String(u).length)); }

function scan(text, line, tool) {
  var found = [];
  tkt.urn.find(text).forEach(function (u) { var at = text.indexOf(String(u)); if (named(u, text, at)) found.push([at, String(u)]); });
  if (tree) tkt.urn.paths(text).forEach(function (m) {
    var hit = /^urn:/.test(m[1]) ? null : tree.resolve(m[1]);
    if (hit && hit.kind === 'file') found.push([m[0], tree.urn(hit)]);
  });
  found.sort(function (a, b) { return a[0] - b[0]; }).forEach(function (f) { out.push(tool ? { line: line, urn: f[1], tool: tool } : { line: line, urn: f[1] }); });
}

given.text.split('\n').forEach(function (text, i) {
  var ev = null, t = text.trim();
  // a line that is an event, as the console's logEvent reads one: a tool call's inputs are read, each its own text
  if (t[0] === '{' && t.slice(-1) === '}') try { ev = JSON.parse(t); } catch (e) { ev = null; }
  if (ev && ev.type === 'tool_use' && typeof ev.name === 'string' && ev.input && typeof ev.input === 'object') {
    Object.keys(ev.input).forEach(function (k) { if (typeof ev.input[k] === 'string' && k !== 'old_string' && k !== 'new_string' && k !== 'content') scan(ev.input[k], i + 1, ev.name); });
  } else if (!ev || typeof ev.type !== 'string') scan(text, i + 1, '');
});
print(JSON.stringify(out));
