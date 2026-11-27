#!/usr/bin/env bash

# tet's review page: a get lists pending proposals and recent outcomes, and a post to /decide records and applies decisions

# the command's file is this plugin's library: it loads tkt and stops before its own commands
source "$(dirname "$0")/main.sh"

# tkt's cgi_env, plus the tracker's root url for links out of /ext
tet_cgi_env() {
  cgi_env
  plugin_use
  ROOT=${BASE%%/ext/*}
}

# every value of one field in a urlencoded string, one per line; bash's printf decodes the \x escapes
form_fields() {
  printf '%s\n' "$2" | tr '&' '\n' | sed -n "s/^$1=//p" | while IFS= read -r v; do
    v=${v//+/ }
    printf '%b\n' "${v//%/\\x}"
  done
}

# rows are built in sql, which escapes every value it puts into markup, so a body or a result holding html shows as text
hx() { printf "replace(replace(replace(replace(coalesce(%s,''),'&','&amp;'),'<','&lt;'),'>','&gt;'),'\"','&quot;')" "$1"; }
cmd_sql() { printf "(select group_concat(case when value glob '*[ ]*' or value = '' then quote(value) else value end, ' ') from json_each(p.argv))"; }
target_sql() {
  printf "case when p.target is null then '' when p.target like 'wiki:%%' then '<a href=\"%s/wiki?name=' || %s || '\">' || %s || '</a>' else '<a href=\"%s/tktview/' || p.target || '\">' || p.target || '</a>' end" \
    "$ROOT" "$(hx 'substr(p.target,6)')" "$(hx 'substr(p.target,6)')" "$ROOT"
}
expander_sql() {
  printf "case when trim(coalesce(%s,'')) = '' then '' else '<details><summary>' || %s || '</summary><pre>' || %s || '</pre></details>' end" \
    "$1" "$(hx "substr(trim($1),1,min(80,instr(trim($1)||char(10),char(10))-1))")" "$(hx "$1")"
}
# the accept button says what accepting does
accept_label_sql() {
  printf "case p.verb when 'new' then 'File' when 'edit' then 'Rewrite' when 'comment' then 'Comment' when 'tag' then 'Tag' when 'block' then 'Block' when 'parent' then 'Reparent' when 'set' then 'Set' when 'close' then 'Close' when 'wiki' then 'Write page' else 'Accept' end"
}

pending_rows() {
  sqlq "select '<tr data-proposal=\"' || p.id || '\"><td><input type=\"checkbox\" class=\"tet-pick\" aria-label=\"Select proposal ' || p.id || '\"> ' || p.id || '</td>'
    || '<td>' || $(hx p.verb) || '</td><td>' || $(target_sql) || '</td><td>' || $(hx 'coalesce(t.title,substr(p.target,6))') || '</td>'
    || '<td><code>' || $(hx "$(cmd_sql)") || '</code></td><td>' || $(expander_sql p.body) || '</td><td>' || $(hx p.why) || '</td><td>' || $(hx p.run) || '</td>'
    || '<td><span class=\"tkt-ago\" data-utc=\"' || p.created_at || '\">' || p.created_at || '</span></td>'
    || '<td class=\"tet-decide\"><button type=\"button\" data-d=\"accept\">' || $(accept_label_sql) || '</button><button type=\"button\" data-d=\"reject\">Reject</button></td></tr>'
    from fx_proposal p left join ticket t on p.target not like 'wiki:%' and substr(t.tkt_uuid,1,10)=p.target
    where p.status='pending' order by p.run, p.grp, p.id;"
}

# settled rows, newest first: the recent ones, or exactly the ids given (what a submit just decided)
settled_rows() {
  local where="p.status<>'pending'" limit='limit 50'
  if [ -n "$1" ]; then where="p.id in ($1) and $where"; limit=; fi
  sqlq "select '<tr data-proposal=\"' || p.id || '\" class=\"tet-settled-' || p.status || '\"><td>' || p.id || '</td>'
    || '<td><span class=\"tet-state tet-state-' || p.status || '\">' || p.status || '</span></td>'
    || '<td>' || $(hx p.verb) || '</td><td>' || $(target_sql) || '</td><td><code>' || $(hx "$(cmd_sql)") || '</code></td>'
    || '<td>' || $(expander_sql p.result) || '</td><td>' || $(hx p.decided_by) || '</td>'
    || '<td><span class=\"tkt-ago\" data-utc=\"' || coalesce(p.applied_at,p.decided_at) || '\">' || coalesce(p.applied_at,p.decided_at) || '</span></td></tr>'
    from fx_proposal p where $where order by coalesce(p.applied_at,p.decided_at) desc, p.id desc $limit;"
}

route_page() {
  local n
  printf 'Status: 200\r\nContent-Type: text/html; charset=utf-8\r\n\r\n'
  printf "<div class='fossil-doc' data-title='Proposals'>\n"
  if ! ready; then printf '<p>This tracker has no proposals table; run <code>tet init</code>.</p></div>\n'; return; fi
  n=$(sqlq "select count(*) from fx_proposal where status='pending';")
  printf '<link rel="stylesheet" href="%s%s/css/tet.css">\n' "$ROOT" "$PLUGIN_URL"
  printf '<div id="tet">\n'
  card_open tet-card-pending "Pending <span class=\"tkt-card-meta tet-pending-count\">$n</span>"
  printf '<div class="tet-bar"><label><input type="checkbox" class="tet-pickall"> All</label>'
  printf '<button type="button" data-bulk="accept">Accept checked</button><button type="button" data-bulk="reject">Reject checked</button>'
  printf '<button type="button" data-bulk="">Undecide checked</button><span class="tet-count"></span>'
  printf '<form method="post" action="%s/decide"><button type="submit" class="tet-submit" disabled>Submit</button></form></div>\n' "$BASE"
  printf '<table class="report tet-pending"><thead><tr><th>Proposal</th><th>Verb</th><th>Ticket</th><th>Title</th><th>Command</th><th>Body</th><th>Why</th><th>Run</th><th>Created</th><th>Decide</th></tr></thead><tbody>\n'
  pending_rows
  printf '</tbody></table>\n<p class="tet-empty"%s>Nothing pending.</p>\n' "$([ "$n" = 0 ] || echo ' hidden')"
  card_close
  card_open tet-card-settled 'Settled <span class="tkt-card-meta">most recent 50</span>'
  printf '<table class="report tet-settled"><thead><tr><th>Proposal</th><th>Status</th><th>Verb</th><th>Ticket</th><th>Command</th><th>Result</th><th>By</th><th>Settled</th></tr></thead><tbody>\n'
  settled_rows
  printf '</tbody></table>\n'
  card_close
  printf '</div>\n'
  printf '<script src="%s%s/js/tet.js"></script>\n' "$ROOT" "$PLUGIN_URL"
  printf '</div>\n'
}

# only pending proposals change, so a stale page or a second submit cannot overturn a decision; one bad decision refuses the whole batch
route_decide() {
  local d body acc=() rej=() all=
  [ "$REQUEST_METHOD" = POST ] || cgi_fail_text 405 'decisions are sent only by a POST'
  cgi_same_origin || cgi_fail_text 403 "refused a request from another site (referer: ${HTTP_REFERER:-none})"
  ready || cgi_fail_text 503 'this tracker has no proposals table; run tet init'
  body=$(cgi_body)
  while IFS= read -r d; do
    [ -n "$d" ] || continue
    case "$d" in
      *[!0-9]*:accept|*[!0-9]*:reject|:*) cgi_fail_text 400 "bad decision: $d" ;;
      *:accept) acc+=("${d%:*}") ;;
      *:reject) rej+=("${d%:*}") ;;
      *) cgi_fail_text 400 "bad decision: $d" ;;
    esac
    all="$all${all:+,}${d%:*}"
  done < <(form_fields d "$body")
  [ -n "$all" ] || cgi_fail_text 400 'no decisions sent'
  [ ${#rej[@]} -eq 0 ] || decide rejected "$USER" "${rej[@]}"
  [ ${#acc[@]} -eq 0 ] || decide accepted "$USER" "${acc[@]}"
  if [ "$(printf '%s\n' "$body" | tr '&' '\n' | sed -n 's/^ajax=//p' | head -n 1)" = 1 ]; then
    printf 'Content-Type: text/html; charset=utf-8\r\n\r\n'
    settled_rows "$all"
    return
  fi
  printf 'Status: 303 See Other\r\nLocation: %s\r\n\r\n' "$HTTP_REFERER"
}

tet_cgi_env
case "${PATH_INFO:-}" in
  '') route_page ;;
  /decide) route_decide ;;
  *) cgi_fail 404 "no page ${PATH_INFO}" ;;
esac
