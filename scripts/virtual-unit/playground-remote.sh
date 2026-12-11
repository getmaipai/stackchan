#!/usr/bin/env bash
set -euo pipefail

usage() { printf '%s\n' 'Use: bash scripts/virtual-unit/playground-remote.sh on|off|status|link'; }
if [[ $# != 1 ]]; then usage; exit 2; fi
action=$1
case "$action" in on|off|status|link) ;; *) usage; exit 2 ;; esac

find_tailscale() {
  if [[ -x /usr/local/bin/tailscale ]]; then printf '%s\n' /usr/local/bin/tailscale
  elif [[ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]]; then printf '%s\n' /Applications/Tailscale.app/Contents/MacOS/Tailscale
  else return 1; fi
}
if ! ts=$(find_tailscale); then
  printf '%s\n' 'Tailscale was not found. Install or start Tailscale, then try again.' >&2
  exit 1
fi

if [[ $action == on || $action == link ]]; then
  if ! python3 -c 'import json,urllib.request; r=urllib.request.urlopen("http://127.0.0.1:8780/remote-status", timeout=2); assert json.load(r).get("remote") is True' >/dev/null 2>&1; then
    printf '%s\n' 'The playground is not listening in remote mode on 127.0.0.1:8780. Start it with MAIPAI_PLAYGROUND_REMOTE=1 and try again.' >&2
    exit 1
  fi
fi

case "$action" in
  on)
    if ! "$ts" serve --bg --https=8780 http://127.0.0.1:8780; then
      printf '%s\n' 'Tailscale could not publish the playground on HTTPS port 8780. Check Tailscale and try again.' >&2
      exit 1
    fi
    dns=$($ts status --json | python3 -c 'import json,sys; print(json.load(sys.stdin).get("Self",{}).get("DNSName", "").rstrip("."))')
    if [[ -z $dns ]]; then
      printf '%s\n' 'Tailscale did not report this Mac DNS name. Check that it is connected to the tailnet.' >&2
      exit 1
    fi
    printf 'Playground available at https://%s:8780/\n' "$dns"
    ;;
  off)
    if ! "$ts" serve --https=8780 off; then
      printf '%s\n' 'Tailscale could not turn off HTTPS port 8780. Check Tailscale and try again.' >&2
      exit 1
    fi
    printf '%s\n' 'Tailscale HTTPS port 8780 is off.'
    ;;
  status)
    printf 'Remote mode: '
    if python3 -c 'import json,urllib.request; print("on" if json.load(urllib.request.urlopen("http://127.0.0.1:8780/remote-status", timeout=2)).get("remote") else "off")' 2>/dev/null; then :
    else printf '%s\n' 'playground is not reachable on 127.0.0.1:8780'; fi
    if ! "$ts" serve status 2>&1 | awk '
      /8780/ { show=1; seen=1 }
      show { print }
      /^[^[:space:]]/ && show && !/8780/ { show=0 }
      END { if (!seen) print "No Tailscale serve entry for port 8780." }
    '; then
      printf '%s\n' 'Tailscale could not read serve status. Check Tailscale and try again.' >&2
      exit 1
    fi
    ;;
  link)
    if ! python3 -c 'import urllib.request; r=urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8780/remote-newlink", data=b"{}", headers={"Content-Type":"application/json"}, method="POST"), timeout=2); print(r.read().decode())'; then
      printf '%s\n' 'The playground could not create a new one-time link. Check that remote mode is running on port 8780.' >&2
      exit 1
    fi
    ;;
esac
