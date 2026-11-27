#!/usr/bin/env bash

# tet: proposals for a tkt tracker. Any tkt write can be proposed instead of made; a human accepts or rejects it on a
# review page, and accepting applies it.
#
# tkt knows nothing of tet. To propose, tet runs tkt with a shim named fossil first on its PATH: tet itself. tkt
# validates and resolves as usual, and every fossil write it makes (ticket add or set, wiki create or commit) is
# recorded instead of run, while reads pass through to the real fossil. Accepting replays those writes, after checking
# that the target has not changed since. Proposals live in fx_proposal, beside fossil's own tables: the fx_ prefix
# keeps it through fossil rebuild and lets report sql read it. It does not sync to clones, so it is working state; an
# applied proposal leaves its record on the ticket or page.

# as the shim, the fossil first on PATH is tet's stand-in; drop it so fossil means the real one again
TET_AS_FOSSIL=${TET_SHIM:-}
unset TET_SHIM
if [ -n "${TET_DIR:-}" ] && [ -n "$TET_AS_FOSSIL" ]; then PATH=${PATH#"$TET_DIR:"}; fi
# tkt is the file the tkt that ran this plugin names, else the tkt beside the folder of plugins this one is in
tkt=${TKT_LIB:-$(dirname "$(dirname "$(readlink -f "$0" 2>/dev/null || printf '%s' "$0")")")/tkt}
# the tkt to run back as a command: the one that ran this plugin, when it says which, else the file sourced
TET_TKT=${TKT_SELF:-$tkt}
# shellcheck source=../../tkt
source "$tkt"
set -eo pipefail

PROG=tet

PROPOSABLE='new edit comment tag block parent set close wiki'
WRITES="'ticket add' 'ticket set' 'wiki create' 'wiki commit'"

TET_HELP='{"name": "tet", "summary": "proposals for a tkt tracker",
  "commands": [
    {"name": "init", "summary": "create or migrate the proposals table; the review page is served at /ext/tkt/plugin/tet while tkt serve runs"},
    {"name": "propose", "args": "[--run R] [--why W] [--group G] <tkt verb> [args...]", "summary": "run a tkt write verb, recording its changes instead of making them; prints \"proposed <id>\". stdin goes to tkt as usual. run defaults to $TET_RUN, else manual. proposable: new edit comment tag block parent set close wiki"},
    {"name": "list", "args": "[-f default|md|json | --json]", "summary": "pending proposals: id, verb, target, command, why and run"},
    {"name": "accept", "args": "<id>...", "summary": "accept and apply pending proposals"},
    {"name": "reject", "args": "<id>...", "summary": "reject pending proposals"},
    {"name": "help"}],
  "notes": ["The tracker is $TKT_DB, else the nearest .tkt.fossil here or above."]}'

# help is json, which tkt draws
usage() { printf '%s\n' "$TET_HELP"; }

# this file's own path with links resolved, which the stand-in for fossil runs
real_path() {
  local self=$0
  case "$self" in */*) ;; *) self=$(command -v "$self") ;; esac
  readlink -f "$self" 2>/dev/null || printf '%s' "$self"
}

ready() { [ "$(sqlq "select count(*) from pragma_table_info('fx_proposal') where name='writes';")" = 1 ]; }

verb_init() {
  [ -f "$REPO" ] || die "no tracker at $REPO; run tkt init first"
  # earlier shapes of the table, from before tet, only ever held trial rows
  if [ "$(sqlq "select count(*) from pragma_table_info('fx_proposal');")" != 0 ] && ! ready; then
    sqlq 'drop table fx_proposal;'
    note 'replaced an earlier fx_proposal table'
  fi
  [ -f "$PLUGIN_SQL/schema.sql" ] || die "missing $PLUGIN_SQL/schema.sql"
  sqlq ".read '$PLUGIN_SQL/schema.sql'" "delete from reportfmt where title in ('Proposals','Decided Proposals');"
  note "ready at $REPO; the review page is $PLUGIN_URL while tkt serve runs"
}

# the target's version now, in the terms base was recorded in: a ticket's tkt_mtime, or a wiki page's artifact
version_of() {
  case "$1" in
    wiki:*) sqlq "select b.uuid from event e join blob b on b.rid=e.objid where e.type='w' and substr(e.comment,1,1) in ('+',':','-') and substr(e.comment,2)=$(lit "${1#wiki:}") order by e.mtime desc, e.objid desc limit 1;" ;;
    ?*) sqlq "select tkt_mtime from ticket where substr(tkt_uuid,1,10)=$(lit "$1");" ;;
  esac
}

# --- the shim: tet run as fossil, inside a proposal. a write is appended to $TET_DIR/writes as a json object of its
# arguments (without -R) and, for wiki writes, the page text, since its temp file is gone by apply time
shim() {
  local -a args=()
  case "${1:-} ${2:-}" in 'ticket add'|'ticket set'|'wiki create'|'wiki commit') ;; *) exec fossil "$@" ;; esac
  while [ $# -gt 0 ]; do
    if [ "$1" = -R ] && [ $# -ge 2 ]; then REPO=$2; shift 2; continue; fi
    args+=("$1"); shift
  done
  local a words= file=NULL target= base= body= i
  for i in "${!args[@]}"; do
    a=${args[$i]}
    if [ "${args[0]}" = wiki ] && [ "$i" = 3 ]; then file="cast(readfile($(lit "$a")) as text)"; a=@file; fi
    words="$words${words:+,}$(lit "$a")"
  done
  sqlq "select json_object('argv', json_array($words), 'file', $file);" >>"$TET_DIR/writes"
  case "${args[0]} ${args[1]}" in
    'ticket set') target=${args[2]}; base=$(version_of "$target") ;;
    'wiki commit') target="wiki:${args[2]}"; base=$(version_of "$target") ;;
    'wiki create') target="wiki:${args[2]}" ;;
  esac
  [ -e "$TET_DIR/target" ] || { printf '%s' "$target" >"$TET_DIR/target"; printf '%s' "$base" >"$TET_DIR/base"; }
  # what a reviewer reads: the description or comment a ticket write carries, or the page text
  if [ ! -s "$TET_DIR/body" ]; then
    if [ "${args[0]}" = wiki ]; then sqlq "select $file;" >"$TET_DIR/body"
    else
      for i in "${!args[@]}"; do
        case "${args[$i]}" in description|+icomment) printf '%s' "${args[$((i + 1))]:-}" >"$TET_DIR/body"; break ;; esac
      done
    fi
  fi
}

verb_propose() {
  local run=${TET_RUN:-manual} why= grp= rc=0 id writes
  while [ $# -gt 0 ]; do
    case "$1" in
      --run|--why|--group) [ $# -ge 2 ] || die "$1 needs a value"
        case "$1" in --run) run=$2 ;; --why) why=$2 ;; --group) grp=$2 ;; esac; shift 2 ;;
      --) shift; break ;;
      *) break ;;
    esac
  done
  [ $# -gt 0 ] || die 'usage: tet propose [--run R] [--why W] [--group G] <tkt verb> [args...]'
  case " $PROPOSABLE " in *" $1 "*) ;; *) die "$1 cannot be proposed; proposable verbs: $PROPOSABLE" ;; esac
  ready || die 'tracker has no proposals table; run tet init'
  TET_DIR=$(mktemp -d)
  # tkt finds this stand-in as fossil; it runs this file by its extension, so the file itself need not be executable
  printf '#!/bin/sh\nTET_SHIM=1 exec bash %s "$@"\n' "'$(real_path)'" >"$TET_DIR/fossil"
  chmod +x "$TET_DIR/fossil"
  : >"$TET_DIR/writes"
  # tkt's own output is about the change it believes it made, so it goes to stderr; stdout carries the proposal id
  TET_DIR=$TET_DIR PATH="$TET_DIR:$PATH" TKT_DB=$REPO "$TET_TKT" "$@" >&2 || rc=$?
  if [ "$rc" -ne 0 ]; then rm -rf "$TET_DIR"; exit "$rc"; fi
  if [ ! -s "$TET_DIR/writes" ]; then rm -rf "$TET_DIR"; die "tkt $1 made no change, so there is nothing to propose"; fi
  writes="[$(paste -sd, "$TET_DIR/writes")]"
  local argv= a
  for a in "$@"; do argv="$argv${argv:+,}$(lit "$a")"; done
  # many proposers write at once; wait out a writer's lock rather than fail on it
  id=$(sqlq '.timeout 10000' "insert into fx_proposal(run,grp,verb,argv,writes,body,target,base,why,created_by)
    values($(lit "$run"),nullif($(lit "$grp"),''),$(lit "$1"),json_array($argv),json($(lit "$writes")),
    nullif(cast(readfile($(lit "$TET_DIR/body")) as text),''),nullif($(lit "$(cat "$TET_DIR/target")"),''),
    nullif($(lit "$(cat "$TET_DIR/base")"),''),nullif($(lit "$why"),''),$(lit "${USER:-}")) returning id;")
  rm -rf "$TET_DIR"
  [ -n "$id" ] || die 'recording the proposal failed'
  printf 'proposed %s\n' "$id"
}

# apply one accepted proposal: refuse a target that changed since it was proposed, else replay its writes in order,
# stopping at the first failure. the outcome and fossil's output land in status and result
apply() {
  local id=$1 target base now out= status= n k word in rc
  [ "$(sqlq "select count(*) from fx_proposal where id=$id and status='accepted';")" = 1 ] || return 0
  target=$(sqlq "select coalesce(target,'') from fx_proposal where id=$id;")
  base=$(sqlq "select coalesce(base,'') from fx_proposal where id=$id;")
  if [ -n "$base" ]; then
    now=$(version_of "$target")
    [ "$now" = "$base" ] || { status=failed; out="target changed since proposed (was $base, now ${now:-gone}); nothing written"; }
  fi
  if [ -z "$status" ]; then
    n=$(sqlq "select json_array_length(writes) from fx_proposal where id=$id;")
    for ((k = 0; k < n; k++)); do
      local -a argv=()
      # words come back as hex, so a word holding a newline or a bar survives the trip through the sql shell
      while IFS= read -r word; do argv+=("$(printf '%b' "$(printf '%s' "$word" | sed 's/../\\x&/g')")"); done \
        < <(sqlq "select hex(j.value) from fx_proposal p, json_each(p.writes, '\$[$k].argv') j where p.id=$id order by j.key;")
      case " $WRITES " in *"'${argv[0]:-} ${argv[1]:-}'"*) ;; *)
        status=failed; out="$out${out:+$'\n'}refused write: ${argv[*]:0:2}"; break ;; esac
      in=
      if [ "${argv[3]:-}" = @file ]; then
        in=$(mktemp)
        sqlq "select writefile($(lit "$in"), json_extract(writes, '\$[$k].file')) from fx_proposal where id=$id;" >/dev/null
        argv[3]=$in
      fi
      rc=0
      out="$out${out:+$'\n'}$(fossil "${argv[@]}" -R "$REPO" 2>&1)" || rc=$?
      [ -z "$in" ] || rm -f "$in"
      if [ "$rc" -ne 0 ]; then status=failed; out="$out"$'\n'"stopped after $k of $n writes"; break; fi
    done
    status=${status:-applied}
  fi
  sqlq '.timeout 10000' "update fx_proposal set status=$(lit "$status"), result=$(lit "$out"), applied_at=datetime('now') where id=$id;" >/dev/null
}

# record decisions for pending proposals, then apply the accepted ones in id order
decide() {
  local d=$1 who=$2 id sql=
  shift 2
  for id in "$@"; do
    case "$id" in ''|*[!0-9]*) die "not a proposal id: $id" ;; esac
    sql="$sql update fx_proposal set status=$(lit "$d"), decided_by=$(lit "$who"), decided_at=datetime('now') where id=$id and status='pending';"
  done
  sqlq '.timeout 10000' "begin;$sql commit;" >/dev/null
  if [ "$d" = accepted ]; then for id in $(printf '%s\n' "$@" | sort -n); do apply "$id"; done; fi
}

verb_accept() { [ $# -gt 0 ] || die 'usage: tet accept <id>...'; ready || die 'run tet init'; decide accepted "${USER:-}" "$@"; verb_status "$@"; }
verb_reject() { [ $# -gt 0 ] || die 'usage: tet reject <id>...'; ready || die 'run tet init'; decide rejected "${USER:-}" "$@"; verb_status "$@"; }
verb_status() { sqlq "select id || ' ' || status || coalesce(': ' || replace(result, char(10), ' '), '') from fx_proposal where id in ($(IFS=,; echo "$*")) order by id;"; }

verb_list() {
  local fmt fmt_rest q out
  format_args 'default md json' 'usage: tet list [-f default|md|json | --json]' "$@"
  [ ${#fmt_rest[@]} = 0 ] || misuse 'usage: tet list [-f default|md|json | --json]'
  ready || die 'run tet init'
  q="select id, verb, coalesce(target,'') as target, (select group_concat(value,' ') from json_each(argv)) as command, coalesce(why,'') as why, run from fx_proposal where status='pending' order by run, grp, id;"
  case "$fmt" in
    default) printf '.mode list\n.headers off\n.separator " | "\n%s\n' "$q" | fossil sql -R "$REPO" ;;
    md) printf '.mode markdown\n.headers on\n%s\n' "$q" | fossil sql -R "$REPO" ;;
    json) out=$(printf '.mode json\n%s\n' "$q" | fossil sql -R "$REPO"); printf '%s\n' "${out:-[]}" ;;
  esac
}

main() {
  if [ -n "$TET_AS_FOSSIL" ] && [ -n "${TET_DIR:-}" ]; then shim "$@"; return; fi
  local verb=${1:-help}
  [ $# -eq 0 ] || shift
  case "$verb" in
    help|-h|--help) usage; return ;;
    ls) verb=list ;;
    init|propose|list|accept|reject) ;;
    *) usage >&2; die "unknown verb: $verb" ;;
  esac
  locate
  plugin_use
  [ -f "$REPO" ] || die "no tracker at $REPO; run tkt init first"
  "verb_$verb" "$@"
}

# the page, web.sh, sources this file for what is above and runs the review page itself
[ "${BASH_SOURCE[0]}" = "$0" ] || return 0

main "$@"
