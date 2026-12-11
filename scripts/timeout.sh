#!/usr/bin/env bash
# Intent: `timeout` for shells that do not have it. Usage: bash scripts/timeout.sh SECONDS command args...  Exit 124 on a timeout, like GNU timeout.
# Uses timeout or gtimeout when installed, else a perl alarm; says plainly when none of the three exists. Placement: repo helper. Upstream: none.
S="${1:?Usage: timeout.sh SECONDS command args...}"; shift
if command -v timeout >/dev/null 2>&1; then exec timeout "$S" "$@"; fi
if command -v gtimeout >/dev/null 2>&1; then exec gtimeout "$S" "$@"; fi
command -v perl >/dev/null 2>&1 || { echo "timeout.sh: no timeout, gtimeout or perl on this machine. Install coreutils (brew install coreutils) or run the command without a limit."; exit 127; }
perl -e '$s=shift; $p=fork; die "fork failed: $!" unless defined $p; if(!$p){exec @ARGV or exit 127} $SIG{ALRM}=sub{kill 15,$p; waitpid($p,0); exit 124}; alarm $s; waitpid($p,0); exit($?>>8)' "$S" "$@"
