#!/usr/bin/env bash

# forum: fossil's forum as a tkt plugin, a thin front end over fossil bundle; also skins the pages and seeds a demo

# tkt is the file the tkt that ran this plugin names, else the tkt beside the folder of plugins this one is in
tkt=${TKT_LIB:-$(dirname "$(dirname "$(readlink -f "$0" 2>/dev/null || printf '%s' "$0")")")/tkt}
# shellcheck source=../../tkt
source "$tkt"
set -eo pipefail
PROG=forum

FORUM_HELP='{"name": "forum", "summary": "the project forum",
  "commands": [
    {"name": "list", "args": "[-f default|json | --json]", "summary": "the threads, most recently active first"},
    {"name": "show", "args": "<id>", "summary": "one thread, its replies included"},
    {"name": "post", "args": "title=<title>", "summary": "start a thread"},
    {"name": "reply", "args": "<id>", "summary": "reply to a post"}],
  "notes": ["post and reply read markdown from stdin, else $EDITOR, and print the new post'"'"'s id."]}'
forum_usage() { misuse "usage: tkt forum list [-f default|json | --json] | show <id> | post title=<title> | reply <id>; tkt forum --help says more"; }

# fossil's card encoding for a one-line value: backslash, space and newline escaped
card() { local v=${1//\\/\\\\}; v=${v// /\\s}; printf '%s' "${v//$'\n'/\\n}"; }

# the full id of the one forum post whose id starts with the given prefix
forum_resolve() {
  local id=$1 hits
  [[ "$id" =~ ^[0-9a-f]{4,64}$ ]] || die "not a post id: $id"
  hits=$(sqlq "select b.uuid from forumpost p join blob b on b.rid=p.fpid where b.uuid like '$id%';" 2>/dev/null)
  case "$(printf '%s' "$hits" | grep -c .)" in
    0) die "no forum post $id; tkt forum list shows them" ;;
    1) printf '%s\n' "$hits" ;;
    *) die "post id $id is ambiguous" ;;
  esac
}

# one post written as a forum artifact and imported through a bundle, which needs force since it has no project code
forum_write() {
  local user=$1 title=$2 root=$3 parent=$4 body=$5 tmp h1 h3
  [ -n "${body//[[:space:]]/}" ] || die 'empty post; pipe its markdown on stdin'
  tmp=$(mktemp -d)
  printf '%s\n' "$body" >"$tmp/body"
  {
    printf 'D %s\n' "$(date -u +%Y-%m-%dT%H:%M:%S.000)"
    [ -z "$root" ] || printf 'G %s\n' "$root"
    [ -z "$title" ] || printf 'H %s\n' "$(card "$title")"
    [ -z "$parent" ] || printf 'I %s\n' "$parent"
    printf 'N text/x-markdown\nU %s\nW %s\n' "$(card "$user")" "$(wc -c <"$tmp/body" | tr -d ' ')"
    cat "$tmp/body"
    printf '\n'
  } >"$tmp/post"
  printf 'Z %s\n' "$(fossil md5sum "$tmp/post" | cut -d' ' -f1)" >>"$tmp/post"
  fx bundle append "$tmp/post.bundle" "$tmp/post" >/dev/null
  fx bundle import "$tmp/post.bundle" --publish --force >/dev/null
  h1=$(fossil sha1sum "$tmp/post" | cut -d' ' -f1)
  h3=$(fossil sha3sum "$tmp/post" | cut -d' ' -f1)
  rm -rf "$tmp"
  sqlq "select uuid from blob where uuid in ('$h1','$h3');"
}

forum_author() { printf '%s' "${USER:-$(id -un)}"; }

verb_post() {
  kv 'title' "$@"
  [ -n "${kv_title:-}" ] || die 'title is required: tkt forum post title=... <<EOF'
  forum_write "$(forum_author)" "$kv_title" '' '' "$(slurp editor)"
}

verb_reply() {
  [ $# = 1 ] || forum_usage
  local parent root
  parent=$(forum_resolve "$1")
  root=$(sqlq "select r.uuid from forumpost p join blob r on r.rid=p.froot join blob b on b.rid=p.fpid where b.uuid='$parent';")
  forum_write "$(forum_author)" '' "$root" "$parent" "$(slurp editor)"
}

# threads newest first: root id, replies, last post, title
verb_list() {
  local fmt fmt_rest threads
  format_args 'default json' 'usage: tkt forum list [-f default|json | --json]' "$@"
  [ ${#fmt_rest[@]} = 0 ] || forum_usage
  threads="select substr(b.uuid,1,10) as id, count(*)-1 as replies, datetime(max(p.fmtime)) as updated,
      ifnull((select ltrim(substr(e.comment, instr(e.comment,':')+1)) from event e where e.objid=p.froot),'') as title
    from forumpost p join blob b on b.rid=p.froot group by p.froot order by max(p.fmtime) desc"
  # a tracker that never had a post has no forumpost table yet, which reads as no threads
  if [ "$(sqlq "select count(*) from sqlite_master where type='table' and name='forumpost';")" != 1 ]; then [ "$fmt" = default ] || printf '[]\n'; return 0; fi
  if [ "$fmt" = json ]; then
    sqlq "select coalesce(json_group_array(json_object('id',id,'replies',replies,'updated',updated,'title',title)),'[]') from ($threads);"
  else
    sqlq "select id||' | '||replies||' replies | '||updated||' | '||title from ($threads);"
  fi
}

# a thread in order: a heading per post with its id, author and time, then its text
verb_show() {
  [ $# = 1 ] || forum_usage
  local id root rid
  id=$(forum_resolve "$1")
  root=$(sqlq "select p.froot from forumpost p join blob b on b.rid=p.fpid where b.uuid='$id';")
  for rid in $(sqlq "select fpid from forumpost where froot=$root order by fmtime;"); do
    sqlq "select '## '||substr(b.uuid,1,10)||' '||ifnull(e.user,'')||' '||datetime(p.fmtime) from forumpost p join blob b on b.rid=p.fpid left join event e on e.objid=p.fpid where p.fpid=$rid;"
    fx artifact "$(sqlq "select uuid from blob where rid=$rid;")" | sed -n '/^W /,/^Z /p' | sed '1d;$d'
  done
}

# a demo thread and one reply, as the tracker's first admin, on every init --demo
seed_demo() {
  local user root
  user=$(sqlq "select login from user where cap glob '*s*' order by uid limit 1;")
  user=${user:-$(forum_author)}
  root=$(forum_write "$user" 'Demo thread: what the tkt forum looks like' '' '' "$(cat "$PLUGIN_DIR/templates/forum-demo.md")")
  [ -n "$root" ] || return 1
  forum_write "$user" '' "$root" "$root" "$(cat "$PLUGIN_DIR/templates/forum-demo-reply.md")" >/dev/null
}

cli_help "$FORUM_HELP" "${1-}"
locate
plugin_use
[ -f "$REPO" ] || die "no tracker at $REPO; run tkt init first"
case "${1:-}" in
  init) if [ "${2:-}" = --demo ]; then seed_demo || note "demo thread: posting it failed"; fi ;;
  list|ls) shift; verb_list "$@" ;;
  show) shift; verb_show "$@" ;;
  post) shift; verb_post "$@" ;;
  reply) shift; verb_reply "$@" ;;
  *) forum_usage ;;
esac
