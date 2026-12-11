#!/usr/bin/env bash
# Intent: run a long command (firmware build, flash, soak, gate) with its full output in a log file and
# print only a short verdict, so no session ever pastes a build log into its context.
# Usage: run-bg.sh NAME -- command args...
# Writes: .runs/NAME.log (full output), .runs/NAME.status (running|ok|fail + seconds). Prints 3 lines max.
# Usage: run-bg.sh --wait NAME   blocks until run NAME ends, prints its status line, exits 0 on ok and 1 on fail (or 2 when the run died without a status). One background call replaces a poll loop.
# Start it with the Bash tool's run_in_background so the session is notified and keeps working meanwhile.
set -u
if [ "${1:-}" = "--wait" ]; then
  NAME="${2:?Usage: run-bg.sh --wait NAME}"; ST=".runs/$NAME.status"; PIDF=".runs/$NAME.pid"
  [ -f "$ST" ] || { echo "$NAME: no run named $NAME in .runs/. Start it with: run-bg.sh $NAME -- command"; exit 2; }
  while case "$(cut -d' ' -f1 "$ST")" in running) true ;; *) false ;; esac; do
    if [ -f "$PIDF" ] && ! kill -0 "$(cat "$PIDF")" 2>/dev/null; then echo "$NAME: the run died without a verdict. Read .runs/$NAME.log and start it again."; exit 2; fi
    sleep 2
  done
  echo "$NAME: $(cat "$ST")  (log: .runs/$NAME.log)"
  case "$(cut -d' ' -f1 "$ST")" in ok) exit 0 ;; *) exit 1 ;; esac
fi
NAME="$1"; shift; [ "${1:-}" = "--" ] && shift
mkdir -p .runs
LOG=".runs/$NAME.log"; ST=".runs/$NAME.status"
echo "running $(date +%s)" > "$ST"; echo $$ > ".runs/$NAME.pid"
start=$(date +%s)
"$@" > "$LOG" 2>&1; rc=$?
secs=$(( $(date +%s) - start ))
rm -f ".runs/$NAME.pid"
if [ $rc -eq 0 ]; then echo "ok ${secs}s" > "$ST"; else echo "fail rc=$rc ${secs}s" > "$ST"; fi
echo "$NAME: $(cat "$ST")  (log: $LOG, $(wc -l < "$LOG" | tr -d ' ') lines)"
if [ $rc -ne 0 ]; then echo "last errors:"; grep -i -E 'error|fail|undefined|fatal' "$LOG" | tail -5 | cut -c1-200; fi
exit $rc
