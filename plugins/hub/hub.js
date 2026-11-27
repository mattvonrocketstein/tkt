// the hub behind websocketd, one process per page: each line a json frame, each open socket a plugin's websocket.js
import * as std from 'std';

const DIR = std.getenv('HUB_DIR') || '/opt/plugins/hub';
const TKT = std.getenv('HUB_TKT') || '/opt/tkt/tkt';
const STATE = std.getenv('HUB_STATE') || '/opt/hub';
const { say, spawn, stdin } = await import(DIR + '/lib.js');
const SOCKETS = JSON.parse(std.loadFile(STATE + '/sockets.json') || '{}');
const socks = {};

const frame = (f) => say(JSON.stringify(f));

function open(id, name, arg) {
  const spec = SOCKETS[name];
  if (!spec) return frame({ op: 'error', id, data: 'no socket ' + name });
  if (socks[id]) return frame({ op: 'error', id, data: 'id in use' });
  const argv = ['/bin/sh', '-c', 'exec "$0" --js "$@"', TKT, spec.path].concat(arg ? [String(arg)] : []);
  const env = Object.assign(std.getenviron(), {
    TKT_SOCKET: name, TKT_SOCKET_ARG: arg ? String(arg) : '', HUB_LIB: DIR + '/lib.js',
    TKT_SOCKET_DIR: spec.path.replace(/\/[^/]*$/, ''), TKT_SOCKET_CONFIG: JSON.stringify(spec.config || {}),
  });
  socks[id] = spawn(argv, {
    env,
    onLine: (line) => frame({ op: 'data', id, data: line }),
    onEnd: () => { delete socks[id]; frame({ op: 'close', id }); },
  });
  frame({ op: 'open', id, ch: name });
}

frame({ op: 'hello', data: Object.keys(SOCKETS).sort() });
stdin((line) => {
  let f;
  try { f = JSON.parse(line); } catch (e) { return; }
  const id = String(f.id || '');
  if (f.op === 'open') open(id, f.ch, f.arg);
  else if (f.op === 'data' && socks[id]) socks[id].write(String(f.data || ''));
  else if (f.op === 'close' && socks[id]) socks[id].kill();
}, () => Object.values(socks).forEach((s) => s.kill()));
