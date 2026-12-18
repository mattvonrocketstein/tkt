// hub/rpc's socket: each line json with an id, a plugin's rpc method and its params, posted to the host's urn service; each reply a line of the call's log, then its result or error, all with the id
import * as std from 'std';

const { lines, say, spawn } = await import(std.getenv('HUB_LIB'));
const conf = JSON.parse(std.getenv('TKT_SOCKET_CONFIG') || '{}');
const addr = conf.service || '';
const at = addr.lastIndexOf(':');

let pending = 0, closed = false;

// one call: the service's reply streamed back, its body a json object a line, each sent on as it comes
function post(line) {
  let req;
  try { req = JSON.parse(line); } catch (e) { req = {}; }
  pending++;
  const send = (r) => say(JSON.stringify(Object.assign({ id: req.id }, r)));
  let body = false, last = false;
  const done = () => {
    if (!last) send({ error: { code: -32603, message: 'the urn service ended the call without an answer' } });
    if (--pending === 0 && closed) std.exit(0);
  };
  if (at < 1) { last = true; send({ error: { code: -32603, message: 'the hub has no address for the urn service' } }); return done(); }
  if (!req.method) { last = true; send({ error: { code: -32600, message: 'invalid request' } }); return done(); }
  const json = JSON.stringify({ rpc: String(req.method), params: req.params || {} });
  const http = 'POST / HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: ' + unescape(encodeURIComponent(json)).length + '\r\n\r\n' + json;
  // nc's stdin stays open, as docker drops a half-closed connection that waits a minute; nc then outlives the reply, so the last line ends it
  const nc = spawn(['nc', addr.slice(0, at), addr.slice(at + 1)], {
    onLine: (l) => {
      l = l.replace(/\r$/, '');
      if (!body) { body = l === ''; return; }
      let r;
      try { r = JSON.parse(l); } catch (e) { return; }
      if ('result' in r || r.error) last = true;
      send(r);
      if (last) nc.kill();
    },
    onEnd: done,
  });
  nc.write(http);
}

// a closed socket waits for the replies it is owed, since their calls have begun on the host
lines(0, post, () => { closed = true; if (pending === 0) std.exit(0); });
