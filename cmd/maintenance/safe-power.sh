#!/usr/bin/env bash
# Apply the selected power action only when the appliance is idle.
set -Eeuo pipefail

log(){ logger -t bc250-safe-power -- "$*"; printf '%s\n' "$*"; }
SAFE_POWER_PORTS="${SAFE_POWER_PORTS:-${SAFE_SUSPEND_PORTS:-22 80 443 3000 8090 11434 11435 11436 11437}}"
# Old /etc maintenance.env files predate MTP. Always protect its default port
# even when an older explicitly configured SAFE_POWER_PORTS list is retained.
case " $SAFE_POWER_PORTS " in
  *" 8090 "*) ;;
  *) SAFE_POWER_PORTS="$SAFE_POWER_PORTS 8090" ;;
esac
NIGHT_POWER_ACTION="${NIGHT_POWER_ACTION:-poweroff}"
REQUIRE_WOL="${REQUIRE_WOL:-0}"
# N8 (DEC-059): browser-only connections (an open, idle Open WebUI tab) defer the
# night power action for at most BROWSER_DEFER_MINUTES after NIGHT_POWER_START.
# After that they are ignored unless the web server logged requests within
# BROWSER_ACTIVE_MINUTES. Every other deferral reason is unchanged.
NIGHT_POWER_START="${NIGHT_POWER_START:-18:30}"
BROWSER_DEFER_MINUTES="${BROWSER_DEFER_MINUTES:-120}"
BROWSER_ACTIVE_MINUTES="${BROWSER_ACTIVE_MINUTES:-15}"
BROWSER_PORTS="80 443 3000"
HTTP_ACCESS_LOG="${BC250_HTTP_ACCESS_LOG:-/var/log/nginx/access.log}"

[[ "$NIGHT_POWER_ACTION" == poweroff || "$NIGHT_POWER_ACTION" == suspend ]] || {
  log "Refusing power action: NIGHT_POWER_ACTION must be poweroff or suspend."
  exit 1
}
[[ "$REQUIRE_WOL" == 0 || "$REQUIRE_WOL" == 1 ]] || {
  log "Refusing power action: REQUIRE_WOL must be 0 or 1."
  exit 1
}
for port in $SAFE_POWER_PORTS; do
  [[ "$port" =~ ^[0-9]{1,5}$ ]] && ((port >= 1 && port <= 65535)) || {
    log "Refusing power action: invalid SAFE_POWER_PORTS entry: $port"
    exit 1
  }
done
port_regex="$(tr ' ' '|' <<<"$SAFE_POWER_PORTS")"
[[ "$NIGHT_POWER_START" =~ ^([01][0-9]|2[0-3]):([0-5][0-9])$ ]] || {
  log "Refusing power action: NIGHT_POWER_START must use 24-hour HH:MM."
  exit 1
}
start_minute=$((10#${BASH_REMATCH[1]} * 60 + 10#${BASH_REMATCH[2]}))
[[ "$BROWSER_DEFER_MINUTES" =~ ^[0-9]{1,4}$ && "$BROWSER_ACTIVE_MINUTES" =~ ^[0-9]{1,4}$ ]] || {
  log "Refusing power action: BROWSER_DEFER_MINUTES and BROWSER_ACTIVE_MINUTES must be whole minutes."
  exit 1
}
BROWSER_DEFER_MINUTES=$((10#$BROWSER_DEFER_MINUTES))
BROWSER_ACTIVE_MINUTES=$((10#$BROWSER_ACTIVE_MINUTES))
now_hm="${BC250_SAFE_POWER_NOW:-$(date +%H:%M)}"
[[ "$now_hm" =~ ^([01][0-9]|2[0-3]):([0-5][0-9])$ ]] || { log "Refusing power action: invalid clock value."; exit 1; }
now_minute=$((10#${BASH_REMATCH[1]} * 60 + 10#${BASH_REMATCH[2]}))
# Minutes since the configured start, across midnight; only the same night window counts.
elapsed=$(( (now_minute - start_minute + 1440) % 1440 ))
browser_grace_over=0
if ((elapsed >= BROWSER_DEFER_MINUTES && elapsed < 720)); then
  browser_grace_over=1
fi
recent_http_activity() {
  # Only an explicit idle result may release the browser deferral. Preserve
  # DEC-059 for installations without a log or with the activity window off.
  ((BROWSER_ACTIVE_MINUTES > 0)) || return 1
  if LC_ALL=C python3 -I - "$HTTP_ACCESS_LOG" "$BROWSER_ACTIVE_MINUTES" <<'PY_ACTIVITY'
import os
import re
import stat
import sys
import time
from datetime import datetime

path, minutes = sys.argv[1:]
now = time.time()
cutoff = now - int(minutes) * 60
limit = 2 * 1024 * 1024
try:
    info = os.stat(path)
except FileNotFoundError:
    sys.exit(0)
if not stat.S_ISREG(info.st_mode):
    sys.exit(1)
if info.st_mtime < cutoff:
    sys.exit(0)

# Read a bounded tail. Match only the quoted nginx request field, never the
# referrer or user agent. Failed renewals may require user intervention.
entry = re.compile(rb'^[^"\n]*?\[([^\]]+)\] "([^"]+)" (\d{3})(?: |$)')
# An open tab also checks for a new frontend version once a minute.
background = re.compile(
    rb'(?:POST /api/v1/auths/sessions/refresh/browser|GET /_app/version\.json)(?:\?[^ ]*)? HTTP/\d+(?:\.\d+)?')
with open(path, 'rb') as stream:
    start = max(0, info.st_size - limit)
    stream.seek(start)
    data = stream.read(limit + 1)
    if os.fstat(stream.fileno()).st_size != info.st_size or os.stat(path).st_ino != info.st_ino:
        sys.exit(1)
if start:
    data = data.partition(b'\n')[2]
if not data.endswith(b'\n'):
    sys.exit(1)
covered = not start
for line in reversed(data.splitlines()):
    match = entry.match(line)
    if not match:
        sys.exit(1)
    stamp, request, status = match.groups()
    try:
        epoch = datetime.strptime(stamp.decode('ascii'), '%d/%b/%Y:%H:%M:%S %z').timestamp()
    except ValueError:
        sys.exit(1)
    if epoch > now:
        sys.exit(1)
    if epoch < cutoff:
        covered = True
    elif not background.fullmatch(request):
        sys.exit(1)
    elif not (status.startswith(b'2') or (status == b'304' and request.startswith(b'GET '))):
        sys.exit(1)
sys.exit(0 if covered else 1)
PY_ACTIVITY
  then
    return 1
  fi
  return 0
}

# Internal companion requests may exempt exactly the SSH connection that carries
# the forced command. Any other protected connection must still defer poweroff.
companion_ssh="${BC250_SAFE_POWER_EXEMPT_SSH:-}"
companion_client=''
companion_server=''
if [[ -n "$companion_ssh" ]]; then
  read -r companion_client_ip companion_client_port companion_server_ip companion_server_port extra <<< "$companion_ssh"
  [[ -z "${extra:-}" && -n "${companion_client_ip:-}" && -n "${companion_server_ip:-}" && \
     "${companion_client_port:-}" =~ ^[0-9]{1,5}$ && "${companion_server_port:-}" =~ ^[0-9]{1,5}$ && \
     "$companion_client_port" -ge 1 && "$companion_client_port" -le 65535 && \
     "$companion_server_port" -eq 22 ]] || {
    log "Refusing power action: invalid companion SSH exemption."
    exit 1
  }
  companion_client="${companion_client_ip}:${companion_client_port}"
  companion_server="${companion_server_ip}:${companion_server_port}"
fi

for unit in \
  owui-maintenance@backup-config.service \
  owui-maintenance@backup-users.service \
  owui-maintenance@backup-documents.service \
  owui-maintenance@prune-uploads.service \
  owui-warmup.service; do
  if systemctl is-active --quiet "$unit"; then
    log "Deferring $NIGHT_POWER_ACTION: $unit is active."
    exit 0
  fi
done

# Agent work has gaps between HTTP chunks; absence of a socket is not idle.
# This does not change explicit forced poweroff or the companion exemption.
if systemctl is-active --quiet ollama-agent.service; then
  log "Deferring $NIGHT_POWER_ACTION: exclusive Agent mode is active."
  exit 0
fi

if ! command -v ss >/dev/null 2>&1; then
  log "Deferring $NIGHT_POWER_ACTION: TCP activity inspection is unavailable."
  exit 0
fi

if ! ss_output="$(ss -Htnp state established)"; then
  log "Deferring $NIGHT_POWER_ACTION: TCP activity inspection failed."
  exit 0
fi

# Strip the process suffix first. `ss -Htnp` prefixes the endpoints with Recv-Q/Send-Q, so inspect the final
# two fields instead of assuming fixed endpoint columns. Match both endpoints
# deliberately: inbound appliance sessions and selected outbound activity both
# defer safe power.
connections=''
protected_local_port=''
companion_matches=0
browser_only_ignored=0
nginx_forward=0
web_clients=0
while IFS= read -r line; do
  [[ -n "$line" ]] || continue
  read -ra fields <<< "${line%%users:*}"
  if ((${#fields[@]} < 2)); then
    log "Deferring $NIGHT_POWER_ACTION: unrecognized TCP activity."
    exit 0
  fi
  local_endpoint="${fields[${#fields[@]}-2]}"
  peer_endpoint="${fields[${#fields[@]}-1]}"
  local_endpoint="${local_endpoint//\[/}"
  local_endpoint="${local_endpoint//\]/}"
  peer_endpoint="${peer_endpoint//\[/}"
  peer_endpoint="${peer_endpoint//\]/}"

  if [[ -n "$companion_ssh" ]] && \
     { [[ "$local_endpoint" == "$companion_server" && "$peer_endpoint" == "$companion_client" ]] ||
       [[ "$local_endpoint" == "$companion_client" && "$peer_endpoint" == "$companion_server" ]]; }; then
    ((companion_matches+=1))
    continue
  fi
  if [[ "$local_endpoint" =~ :(${port_regex})$ ]]; then
    matched_port="${BASH_REMATCH[1]}"
    if ((browser_grace_over)) && [[ " $BROWSER_PORTS " == *" $matched_port "* ]]; then
      if [[ "$matched_port" == 80 || "$matched_port" == 443 ]]; then
        ((web_clients+=1))
      fi
      ((browser_only_ignored+=1))
      continue
    fi
    [[ -n "$protected_local_port" ]] || protected_local_port="$matched_port"
    connections+="${line}"$'\n'
  elif [[ "$peer_endpoint" =~ :(${port_regex})$ ]]; then
    # The packaged nginx proxy also owns a client socket to the loopback
    # backend. Never exempt arbitrary clients of port 3000 or outbound HTTPS.
    if ((browser_grace_over)) && [[ "$peer_endpoint" == 127.0.0.1:3000 &&
       "$local_endpoint" == 127.0.0.1:* && "$line" == *'users:(("nginx",'* ]]; then
      ((nginx_forward+=1))
      continue
    fi
    connections+="${line}"$'\n'
  fi
done <<< "$ss_output"
if ((nginx_forward > web_clients)); then
  connections+="unmatched nginx backend connection"
fi

if [[ -n "$companion_ssh" ]]; then
  if ((companion_matches != 1)); then
    log "Refusing power action: authenticated companion SSH connection was not found exactly once."
    exit 1
  fi
  log "Ignoring only the authenticated companion control SSH connection for this request."
fi
if ((browser_only_ignored)) && [[ -z "$connections" ]] && recent_http_activity; then
  log "Deferring $NIGHT_POWER_ACTION: browser sessions sent requests within the last $BROWSER_ACTIVE_MINUTES minutes or activity could not be ruled out."
  exit 0
fi
if ((browser_only_ignored)) && [[ -z "$connections" ]]; then
  log "Ignoring $browser_only_ignored idle browser connection(s): more than $BROWSER_DEFER_MINUTES minutes after $NIGHT_POWER_START (N8)."
fi
if [[ -n "$connections" ]]; then
  if [[ -n "$protected_local_port" ]]; then
    case "$protected_local_port" in
      22) protected_label="SSH connection" ;;
      80) protected_label="HTTP connection" ;;
      443) protected_label="HTTPS connection" ;;
      3000) protected_label="Open WebUI connection" ;;
      8090) protected_label="MTP llama.cpp connection" ;;
      11434) protected_label="main Ollama connection" ;;
      11435) protected_label="task Ollama connection" ;;
      11436) protected_label="agent Ollama connection" ;;
      11437) protected_label="embedding Ollama connection" ;;
      *) protected_label="TCP connection" ;;
    esac
    log "Deferring $NIGHT_POWER_ACTION: active protected $protected_label detected on local port $protected_local_port."
  else
    log "Deferring $NIGHT_POWER_ACTION: protected TCP activity detected on a configured remote endpoint."
  fi
  exit 0
fi

if [[ -r /etc/default/bc250-wol && -x /usr/libexec/bc250-llm-server/enable-wol.sh ]]; then
  if ! /usr/libexec/bc250-llm-server/enable-wol.sh; then
    if [[ "$REQUIRE_WOL" == 1 ]]; then
      log "Refusing $NIGHT_POWER_ACTION: required Wake-on-LAN setup failed."
      exit 1
    fi
    log "WARNING: Wake-on-LAN setup failed; continuing because REQUIRE_WOL=0."
  fi
elif [[ "$REQUIRE_WOL" == 1 ]]; then
  log "Refusing $NIGHT_POWER_ACTION: required Wake-on-LAN configuration is missing."
  exit 1
fi

log "No active requests or maintenance jobs; requesting $NIGHT_POWER_ACTION."
# Do not block this oneshot service on the system power transaction it starts.
# Blocking here can let shutdown tear down the caller before systemd completes
# the decision unit, producing a canceled service despite a valid request.
systemctl --no-block "$NIGHT_POWER_ACTION"
