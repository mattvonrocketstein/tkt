// line io for the hub and for each plugin's websocket.js: a websocket message is one line on stdin or stdout
import * as os from 'os';
import * as std from 'std';

os.signal(os.SIGPIPE, undefined);

export function decode(bin) {
  try { return decodeURIComponent(escape(bin)); } catch (e) { return bin; }
}

// one line to stdout, which the hub sends on as one message
export function say(line) {
  std.out.puts(line + '\n');
  std.out.flush();
}

// calls back with each line read from fd, then once at its end
export function lines(fd, onLine, onEnd) {
  const buf = new Uint8Array(16384);
  let rest = '';
  os.setReadHandler(fd, () => {
    const n = os.read(fd, buf.buffer, 0, buf.length);
    if (n <= 0) {
      os.setReadHandler(fd, null);
      if (rest) onLine(decode(rest));
      if (onEnd) onEnd();
      return;
    }
    rest += String.fromCharCode.apply(null, buf.subarray(0, n));
    let i;
    while ((i = rest.indexOf('\n')) >= 0) {
      onLine(decode(rest.slice(0, i).replace(/\r$/, '')));
      rest = rest.slice(i + 1);
    }
  });
}

// a child on pipes, with its lines called back and a write of one line to it; end is called once it exits
export function spawn(argv, { env, onLine, onEnd } = {}) {
  const [childIn, toChild] = os.pipe();
  const [fromChild, childOut] = os.pipe();
  const pid = os.exec(argv, { block: false, stdin: childIn, stdout: childOut, env: env || std.getenviron() });
  os.close(childIn);
  os.close(childOut);
  const out = std.fdopen(toChild, 'w');
  lines(fromChild, onLine || (() => {}), () => {
    os.close(fromChild);
    out.close();
    os.waitpid(pid, 0);
    if (onEnd) onEnd();
  });
  return {
    pid,
    write(line) { try { out.puts(line + '\n'); out.flush(); } catch (e) { } },
    kill() { os.kill(pid, os.SIGTERM); },
  };
}

// a whole file's bytes, or null when it is missing or not a regular file; a path under /zip reads the tkt binary's own payload
export function readBytes(path) {
  const [st, err] = os.stat(path);
  if (err || (st.mode & os.S_IFMT) !== os.S_IFREG) return null;
  const fd = os.open(path, os.O_RDONLY);
  if (fd < 0) return null;
  const buf = new Uint8Array(st.size);
  let at = 0, n;
  while (at < st.size && (n = os.read(fd, buf.buffer, at, st.size - at)) > 0) at += n;
  os.close(fd);
  return buf.subarray(0, at);
}

const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
export function base64(bytes) {
  const out = [];
  let i = 0;
  for (; i + 2 < bytes.length; i += 3) {
    const n = (bytes[i] << 16) | (bytes[i + 1] << 8) | bytes[i + 2];
    out.push(B64[n >> 18] + B64[(n >> 12) & 63] + B64[(n >> 6) & 63] + B64[n & 63]);
  }
  if (i < bytes.length) {
    const n = (bytes[i] << 16) | ((bytes[i + 1] || 0) << 8);
    out.push(B64[n >> 18] + B64[(n >> 12) & 63] + (i + 1 < bytes.length ? B64[(n >> 6) & 63] : '=') + '=');
  }
  return out.join('');
}

// a websocket.js's own stdin, line by line; at its end the socket is closed and the program exits
export function stdin(onLine, onEnd) {
  lines(0, onLine, () => { if (onEnd) onEnd(); std.exit(0); });
}
