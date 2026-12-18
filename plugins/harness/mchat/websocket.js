// harness/mchat's socket on the hub: json lines to and from the mchat service on the host, which keeps every mchat
import * as std from 'std';

const { say, spawn, stdin } = await import(std.getenv('HUB_LIB'));
const conf = JSON.parse(std.getenv('TKT_SOCKET_CONFIG') || '{}');
const addr = conf.service || '';
const at = addr.lastIndexOf(':');
if (at < 1) {
  say(JSON.stringify({ op: 'error', urn: '', text: 'the hub has no address for the mchat service' }));
  std.exit(1);
}

const service = spawn(['nc', addr.slice(0, at), addr.slice(at + 1)], { onLine: say, onEnd: () => std.exit(0) });
stdin((line) => service.write(line), () => service.kill());
