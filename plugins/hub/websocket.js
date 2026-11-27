// the hub's own socket, for its demo: opened with echo it answers each line in upper case, with clock it sends the time
import * as os from 'os';
import * as std from 'std';

const { say, stdin } = await import(std.getenv('HUB_LIB'));
const mode = std.getenv('TKT_SOCKET_ARG') || 'echo';

if (mode === 'clock') {
  let every = 1000, n = 0;
  const tick = () => {
    say(JSON.stringify({ n: n++, time: new Date().toISOString(), every }));
    os.setTimeout(tick, every);
  };
  stdin((line) => { const ms = parseInt(line, 10); if (ms >= 100) every = ms; });
  tick();
} else {
  say('echo: ready, pid ' + os.getpid());
  stdin((line) => say(line.toUpperCase()));
}
