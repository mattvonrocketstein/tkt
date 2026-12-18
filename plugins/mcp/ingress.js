// the gateway's <server>__<name> shown as <server>/<name>, and turned back on the way in; the hub's ingress imports this as mcp
function out(name) { return typeof name === 'string' ? name.replace('__', '/') : name; }
function back(name) { return typeof name === 'string' && name.indexOf('__') < 0 ? name.replace('/', '__') : name; }
// a call carries the bot and job its agent runs for in its meta, which the gateway hands on to the server
function asked(msg, who) {
  var p = msg && msg.params;
  if (p && msg.method === 'tools/call' && who) p._meta = Object.assign({}, p._meta, who);
  if (p && p.name) p.name = back(p.name);
  if (p && p.ref && p.ref.name) p.ref.name = back(p.ref.name);
  return msg;
}
function told(msg) {
  var res = msg && msg.result;
  ['tools', 'prompts'].forEach(function (k) {
    if (res && Array.isArray(res[k])) res[k].forEach(function (it) { it.name = out(it.name); });
  });
  return msg;
}
function each(text, fn) {
  var msg = JSON.parse(text);
  return JSON.stringify(Array.isArray(msg) ? msg.map(fn) : fn(msg));
}
function reply(body, type) {
  if (type.indexOf('text/event-stream') < 0) return body ? each(body, told) : body;
  return body.split('\n').map(function (line) {
    return line.indexOf('data:') === 0 && line.length > 5 ? 'data: ' + each(line.slice(5), told) : line;
  }).join('\n');
}
async function route(r) {
  if (r.method !== 'POST') return r.internalRedirect('/_/mcp-gateway-stream');
  var body = r.requestText;
  var bot = r.headersIn['X-Tkt-Bot'], job = r.headersIn['X-Tkt-Job'];
  var who = bot ? { 'tkt/bot': bot, 'tkt/job': job || '' } : null;
  try { body = each(body, function (m) { return asked(m, who); }); } catch (e) {}
  var got = await r.subrequest('/_/mcp-gateway', { method: 'POST', body: body });
  var type = got.headersOut['Content-Type'] || '';
  ['Content-Type', 'Mcp-Session-Id'].forEach(function (h) { if (got.headersOut[h]) r.headersOut[h] = got.headersOut[h]; });
  var text = got.responseText || '';
  try { text = reply(text, type); } catch (e) {}
  r.return(got.status, text);
}
export default { route };
