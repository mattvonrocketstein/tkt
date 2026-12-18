#!/bin/sh
# tkt, as a file a host can execute: runs the tkt binary, or hands the tkt library to a plugin that sources it.
if [ -n "${BASH_SOURCE:-}" ] && [ "${BASH_SOURCE:-}" != "$0" ]; then
  source /zip/lib/python3.12/site-packages/libtkt/tkt
  return
fi
# a plugin's page is asked of the process that serves pages, when one says where it listens; it is run here as before when that one says no or is gone
if [ -n "${GATEWAY_INTERFACE:-}" ] && [ $# -eq 0 ] && [ -z "${TKT_PAGES_ASKED:-}" ] && [ -r "${DOCUMENT_ROOT:-}/../pages.addr" ]; then
  for shell in /bin/bash /usr/bin/bash /usr/local/bin/bash ''; do [ ! -x "$shell" ] || break; done
  case "${shell:+found}:${PATH_INFO:-}" in
    found:/plugin/?*)
      export TKT_PAGES_ASKED=1
      exec "$shell" -c '
        PATH=${PATH:-/usr/bin:/bin}
        read -r port word <"$DOCUMENT_ROOT/../pages.addr" || exec "$0"
        { exec 3<>"/dev/tcp/127.0.0.1/$port"; } 2>/dev/null || exec "$0"
        {
          printf "%s\n" "$word"
          for name in $(compgen -e); do printf "%s=%s\0" "$name" "${!name}"; done
          printf "\0"
        } >&3
        read -r verdict <&3 || verdict=
        if [ "$verdict" != ok ]; then exec 3>&-; exec "$0"; fi
        if [ "${CONTENT_LENGTH:-0}" -gt 0 ]; then head -c "$CONTENT_LENGTH" >&3; fi
        exec cat <&3
      ' '@LAUNCHER@' ;;
  esac
fi
unset TKT_PAGES_ASKED
# fossil clears the environment for a CGI program; serve left the one to restore beside the tracker
if [ -n "${GATEWAY_INTERFACE:-}" ] && [ -z "${HOME:-}" ] && [ -r "${DOCUMENT_ROOT:-}/../serve.env" ]; then
  . "$DOCUMENT_ROOT/../serve.env"
fi
export PATH="${PATH:-/usr/bin:/bin}"
export TKT_SELF='@LAUNCHER@'
exec '@SELF@' "$@"
