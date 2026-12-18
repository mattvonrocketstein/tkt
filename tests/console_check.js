// the in-page irc stand-in of plugins/ui/web/console.js under node: node tests/console_check.js <console.js>
const fs = require('fs'), vm = require('vm');
const win = {};
// node before 23 has no CloseEvent
const CloseEvent = globalThis.CloseEvent || class extends Event {
  constructor(type, init = {}) { super(type); this.code = init.code; this.reason = init.reason || ''; }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {
  window: win, document: { readyState: 'complete', querySelectorAll: () => [] },
  EventTarget, Event, MessageEvent, CloseEvent, setTimeout, Promise,
});
const con = win.tktConsole, bad = [];
const tick = () => new Promise((ok) => setTimeout(ok, 5));

function client(nick) {
  const s = new con.Socket('tkt:console'), heard = [];
  s.addEventListener('message', (e) => heard.push(e.data));
  s.send('NICK ' + nick);
  s.send('USER ' + nick + ' 0 * :' + nick);
  return { s, heard, said: (ch) => heard.filter((l) => l.includes(' PRIVMSG ' + ch + ' :')).map((l) => l.split(' :').pop()) };
}

(async () => {
  con.channel('#ring', () => '', { keep: 2 });
  ['l1', 'l2', 'l3', 'l4', 'l5'].forEach((t) => con.say('#ring', t));
  const a = client('a');
  a.s.send('JOIN #ring');
  await tick();
  const ring = a.said('#ring');
  if (JSON.stringify(ring) !== JSON.stringify(['… 3 earlier lines dropped', 'l4', 'l5'])) bad.push('ring replay: ' + JSON.stringify(ring));

  let parted = 0;
  con.channel('#home', () => '');
  con.channel('#tab', () => '', { onPart: () => parted++ });
  const b = client('b');
  a.s.send('JOIN #home');
  await tick();
  const reached = con.join('#tab', ['#home']);
  await tick();
  if (reached !== 1) bad.push('join beside reached ' + reached);
  if (!a.heard.some((l) => / JOIN #tab$/.test(l))) bad.push('join beside missed the console in #home');
  if (b.heard.some((l) => / JOIN #tab$/.test(l))) bad.push('join beside reached a console outside #home');

  con.part('#tab');
  await tick();
  if (parted !== 0) bad.push('a part from the page called onPart');
  if (!a.heard.some((l) => / PART #tab$/.test(l))) bad.push('a part from the page sent no PART');
  con.join('#tab', ['#home']);
  a.s.send('PART #tab');
  await tick();
  if (parted !== 1) bad.push('a closed tab called onPart ' + parted + ' times');

  if (bad.length) { process.stderr.write(bad.join('\n') + '\n'); process.exit(1); }
})();
