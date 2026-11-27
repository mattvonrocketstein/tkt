// ircd's socket on the hub: raw lines to and from Ergo, or with a channel as its arg, only that channel's messages
import * as os from 'os';
import * as std from 'std';

const { say, spawn, stdin } = await import(std.getenv('HUB_LIB'));
const addr = std.getenv('TKT_IRC_ADDR') || 'ircd.irc.tkt:6667';
const chan = std.getenv('TKT_SOCKET_ARG') || '';
const at = addr.lastIndexOf(':');
let filter = (line) => line, encode = (text) => text;

const ircd = spawn(['nc', addr.slice(0, at), addr.slice(at + 1)], {
  onLine: (line) => { const text = filter(line); if (text !== null) say(text); },
  onEnd: () => std.exit(0),
});

if (chan) {
  const nick = 'hub' + os.getpid();
  ['NICK ' + nick, 'USER ' + nick + ' 0 * :tkt hub', 'JOIN ' + chan].forEach((l) => ircd.write(l));
  filter = (line) => {
    const ping = /^PING (.*)$/.exec(line);
    if (ping) { ircd.write('PONG ' + ping[1]); return null; }
    const msg = /^:[^ ]+ PRIVMSG ([^ ]+) :(.*)$/.exec(line);
    return msg && msg[1].toLowerCase() === chan.toLowerCase() ? msg[2] : null;
  };
  encode = (text) => 'PRIVMSG ' + chan + ' :' + text;
}

stdin((line) => ircd.write(encode(line)), () => ircd.kill());
