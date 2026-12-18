// ui's socket on the hub: follows a log under the tracker's .tkt folder, its arg the path there, from its last lines or all of them; with the arg urn, lists folders for the urn picker
import * as os from 'os';
import * as std from 'std';

const { say, spawn, stdin } = await import(std.getenv('HUB_LIB'));
const root = std.getenv('TKT_DIR') || '/opt/project/.tkt';
const project = std.getenv('TKT_PROJECT') || '/opt/project';
// a log's path, then ;all to follow it from its first line instead of its last 200
const [rel, from] = (std.getenv('TKT_SOCKET_ARG') || '').split(';');
// folders the fs listing leaves out, as ui.urns did
const SKIP = { '.git': 1, '__pycache__': 1, 'node_modules': 1 };

// the ids one step below an fs folder's id, its folders first
function fsUnder(under) {
  const m = /^fs::((?:[^/]+\/)*)$/.exec(under);
  if (!m || m[1].split('/').some((p) => p === '.' || p === '..')) throw new Error('not an fs folder id: ' + under);
  const [names, err] = os.readdir(project + '/' + m[1]);
  if (err) throw new Error('cannot read ' + (m[1] || '.') + ': ' + std.strerror(err));
  const items = names.filter((n) => n !== '.' && n !== '..' && !SKIP[n]).map((n) => {
    const [st] = os.stat(project + '/' + m[1] + n);
    const dir = !!st && (st.mode & os.S_IFMT) === os.S_IFDIR;
    return dir ? { id: under + n + '/', label: n, branch: true } : { id: under + n, label: n };
  });
  return items.sort((a, b) => (!a.branch - !b.branch) || (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
}

if (rel === 'urn') {
  stdin((line) => {
    try { say(JSON.stringify({ under: line, items: fsUnder(line) })); }
    catch (e) { say(JSON.stringify({ under: line, error: e.message })); }
  });
} else {
  if (!/^(jobs\/[A-Za-z0-9._-]+\/log|[A-Za-z0-9_-]+\.log)$/.test(rel)) {
    say('ui: only a job log or a service log under .tkt can be streamed, not ' + JSON.stringify(rel));
    std.exit(1);
  }
  const tail = spawn(['tail', '-n', from === 'all' ? '+1' : '200', '-F', root + '/' + rel], { onLine: say, onEnd: () => std.exit(0) });
  stdin(() => {}, () => tail.kill());
}
