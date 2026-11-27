#!/usr/bin/env bash

# chat: restyles fossil's /chat with the skin files its tkt.json names, adds a main menu entry, and posts a demo message on init --demo

# tkt is the file the tkt that ran this plugin names, else the tkt beside the folder of plugins this one is in
tkt=${TKT_LIB:-$(dirname "$(dirname "$(readlink -f "$0" 2>/dev/null || printf '%s' "$0")")")/tkt}
# shellcheck source=../../tkt
source "$tkt"
set -eo pipefail
PROG=chat

# the demo message, posted as the tracker's first admin on every init --demo
seed_demo() {
  local demo=$PLUGIN_DIR/templates/chat-demo.md user
  user=$(sqlq "select login from user where cap glob '*s*' order by uid limit 1;")
  sqlq "create table if not exists chat(msgid INTEGER PRIMARY KEY AUTOINCREMENT, mtime JULIANDAY, lmtime TEXT, xfrom TEXT, xmsg TEXT, fname TEXT, fmime TEXT, mdel INT, file BLOB);" \
       "insert into chat(mtime,lmtime,xfrom,xmsg) values(julianday('now'),strftime('%Y-%m-%dT%H:%M:%S','now','localtime'),$(lit "${user:-${USER:-tkt}}"),cast(readfile($(lit "$demo")) as text));" >/dev/null
}

case "${1:-}" in help|-h|--help) printf '%s\n' '{"name": "chat", "summary": "no commands; it restyles /chat"}'; exit 0 ;; esac
locate
plugin_use
[ -f "$REPO" ] || die "no tracker at $REPO; run tkt init first"
case "${1:-}" in
  init) if [ "${2:-}" = --demo ]; then seed_demo || note "demo message: posting it failed"; fi ;;
  *) die 'no commands; it restyles /chat' ;;
esac
