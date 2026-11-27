// mcp's socket on the hub: each line a JSON-RPC message, posted to the gateway's http endpoint, its reply sent back as a line
import * as std from 'std';

const { say, spawn, stdin } = await import(std.getenv('HUB_LIB'));
const conf = JSON.parse(std.getenv('TKT_SOCKET_CONFIG') || '{}');
const url = 'http://' + (conf.gateway || 'gateway.mcp.tkt:8080') + '/mcp';
let session = '';

// a wget reply as the hub sees it: its headers indented on stderr, merged ahead of the body
function reply(msg, out) {
  const head = out.filter((l) => /^  \S/.test(l));
  const body = out.filter((l) => !/^  \S/.test(l));
  const sid = head.map((l) => /^  mcp-session-id:\s*(\S+)/i.exec(l)).find(Boolean);
  if (sid) session = sid[1];
  const status = (head.map((l) => /^  HTTP\/\S+ (\d+)/.exec(l)).find(Boolean) || [])[1] || '';
  const data = body.filter((l) => l.startsWith('data:')).map((l) => l.slice(5).trim());
  const replies = (data.length ? data : [body.join('\n')]).filter((t) => t.trim().startsWith('{'));
  if (replies.length) return replies.forEach(say);
  if (msg.id !== undefined) {
    say(JSON.stringify({ jsonrpc: '2.0', id: msg.id, error: { code: -32000, message: 'gateway gave ' + (status || 'no answer') + ': ' + body.join(' ').slice(0, 200) } }));
  }
}

function post(line) {
  let msg;
  try { msg = JSON.parse(line); } catch (e) { return; }
  const argv = ['/bin/sh', '-c', 'exec wget -S -q -O - "$@" 2>&1', 'wget', '--header=Content-Type: application/json',
    '--header=Accept: application/json, text/event-stream', '--post-data=' + line, url];
  if (session) argv.splice(4, 0, '--header=Mcp-Session-Id: ' + session);
  const out = [];
  spawn(argv, { onLine: (l) => out.push(l), onEnd: () => reply(msg, out) });
}

stdin(post);
