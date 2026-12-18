// hub/urn's socket: each line a urn, or json with a urn, an id and a step action's name, posted to the host's urn service; each reply its job or why not
import * as std from 'std';

const { lines, say, spawn } = await import(std.getenv('HUB_LIB'));
const conf = JSON.parse(std.getenv('TKT_SOCKET_CONFIG') || '{}');
const addr = conf.service || '';
const at = addr.lastIndexOf(':');

// the request a line asks for: its urn, and the id its reply carries back
function asked(line) {
  const text = line.trim();
  if (!text.startsWith('{')) return { urn: text };
  try {
    const msg = JSON.parse(text);
    return { urn: String(msg.urn || ''), action: msg.action ? String(msg.action) : '', id: msg.id };
  } catch (e) {
    return { urn: '' };
  }
}

// the service's http reply as json: its body, else an error naming its status
function answered(out) {
  const text = out.join('\n'), split = text.indexOf('\n\n');
  const status = (/^HTTP\/\S+ (\d+)/.exec(text) || [])[1] || '';
  try {
    return JSON.parse(split < 0 ? '' : text.slice(split).trim());
  } catch (e) {
    return { error: 'the urn service gave ' + (status || 'no answer') };
  }
}

let pending = 0, closed = false;

// one post of a json body to the service, its answer handed to then
function request(msg, then) {
  const body = JSON.stringify(msg), out = [];
  const http = 'POST / HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: ' + unescape(encodeURIComponent(body)).length + '\r\n\r\n' + body;
  spawn(['/bin/sh', '-c', 'printf "%s" "$1" | nc "$2" "$3"', 'sh', http, addr.slice(0, at), addr.slice(at + 1)],
    { onLine: (l) => out.push(l.replace(/\r$/, '')), onEnd: () => then(answered(out)) });
}

// a job's end, asked for in short waits: docker drops nc's half-closed connection once it has waited a minute, and nothing says so
const WAIT = 25;
function ended(job, then) {
  request({ job, wait: WAIT }, (r) => (r.running ? ended(job, then) : then(r)));
}

// a urn's two replies: its job as soon as it starts, then its exit code and result once it ends
function post(line) {
  const req = asked(line);
  pending++;
  const send = (r) => say(JSON.stringify(req.id === undefined ? r : Object.assign({ id: req.id }, r)));
  const done = (r) => { send(r); if (--pending === 0 && closed) std.exit(0); };
  if (at < 1) return done({ error: 'the hub has no address for the urn service' });
  request(req.action ? { urn: req.urn, action: req.action } : { urn: req.urn }, (r) => {
    if (r.error || !r.job) return done(r);
    send(r);
    ended(r.job, done);
  });
}

// a closed socket waits for the replies it is owed, since their runs have begun on the host
lines(0, post, () => { closed = true; if (pending === 0) std.exit(0); });
