#!/usr/bin/env bash
# Intent: while the lab host runs, notice any OTHER host program (maipai_body.app) and write one evidence record for it, so a stray start can be traced;
# a stray whose working folder is the primary checkout (the old code) is stopped. Never records environment values, only the variable NAMES.
# Usage: stray-host-guard.sh LAB_PID [LOG_FILE] [INTERVAL_SECONDS]      (started by scripts/run-host-lab.sh, stopped by scripts/restore-live-host.sh)
# Placement: host tooling. Upstream: none.
set -uo pipefail
LAB_PID="${1:?the lab host pid}"
LOG="${2:-${TMPDIR:-/tmp}/stackchan-lab/stray-host.log}"
EVERY="${3:-5}"
PRIMARY="${MAIPAI_PRIMARY_CHECKOUT:-$HOME/Developer/github.com/getmaipai/stackchan}"
mkdir -p "$(dirname "$LOG")"
seen=" "
chain() {  # pid, ppid, start time and command up to launchd
  local p="$1" n=0
  while [ -n "$p" ] && [ "$p" -gt 0 ] 2>/dev/null && [ $n -lt 12 ]; do
    ps -o pid=,ppid=,lstart=,tty=,command= -p "$p" 2>/dev/null | cut -c1-220
    p="$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')"; n=$((n+1))
  done
}
while kill -0 "$LAB_PID" 2>/dev/null; do
  for pid in $(ps -axo pid=,command= | awk '/maipai_body[.]app/ && !/stray-host-guard/ {print $1}'); do
    [ "$pid" = "$LAB_PID" ] && continue
    cmd="$(ps -o command= -p "$pid" 2>/dev/null)"
    case "$cmd" in */usr/local/maipai-home/*) continue ;; esac
    case "$seen" in *" $pid "*) continue ;; esac
    seen="$seen$pid "
    cwd="$(lsof -p "$pid" -a -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -1)"
    {
      echo "=== $(date '+%Y-%m-%d %H:%M:%S') stray host program pid $pid (the lab host is $LAB_PID)"
      echo "command : ${cmd:0:200}"
      echo "cwd     : ${cwd:-unknown}"
      echo "parents (pid ppid started tty command), up to launchd:"; chain "$pid" | sed 's/^/  /'
      echo "environment variable NAMES only:"; ps eww -p "$pid" 2>/dev/null | tr ' ' '\n' | sed -n 's/^\([A-Z][A-Z0-9_]*\)=.*/\1/p' | sort -u | tr '\n' ' '; echo
      ppid="$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')"
      echo "open terminals of the parent (pid ${ppid:-?}): $(lsof -p "${ppid:-0}" 2>/dev/null | awk '$5=="CHR" && $9 ~ /tty/ {print $9}' | sort -u | tr '\n' ' ')"
      case "${cwd:-}" in
        "$PRIMARY"/host|"$PRIMARY"/host/*) kill "$pid" 2>/dev/null && echo "ACTION  : its folder is the primary checkout (old code): stopped it" || echo "ACTION  : tried to stop it and could not" ;;
        *) echo "ACTION  : its folder is not the primary checkout: left running, recorded only" ;;
      esac
    } >> "$LOG"
  done
  sleep "$EVERY"
done
