#!/usr/bin/env bash
# Install the exact package-qualified Ollama Linux payload without upstream service changes.
set -Eeuo pipefail
umask 0022

[[ ${EUID} -eq 0 ]] || { echo "ERROR: run with sudo." >&2; exit 1; }

runtime_env="${BC250_RUNTIME_ENV:-/usr/share/bc250-llm-server/runtime.env}"
if [[ ! -r "$runtime_env" ]]; then
  script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
  runtime_env="$script_dir/../../config/runtime.env"
fi
[[ -r "$runtime_env" ]] || { echo "ERROR: runtime metadata missing: $runtime_env" >&2; exit 1; }
# shellcheck disable=SC1090
source "$runtime_env"
VERSION="${OLLAMA_VERSION:-$BC250_OLLAMA_VERSION}"
PAYLOAD_URL="${OLLAMA_PAYLOAD_URL:-${BC250_OLLAMA_PAYLOAD_URL:-}}"
PAYLOAD_SHA256="${OLLAMA_PAYLOAD_SHA256:-${BC250_OLLAMA_PAYLOAD_SHA256:-}}"

if [[ "$VERSION" != "$BC250_OLLAMA_VERSION" ]]; then
  [[ -n "${OLLAMA_PAYLOAD_URL:-}" && -n "${OLLAMA_PAYLOAD_SHA256:-}" ]] || {
    echo "ERROR: a non-package Ollama version requires explicit OLLAMA_PAYLOAD_URL and OLLAMA_PAYLOAD_SHA256." >&2
    exit 1
  }
fi
[[ "$PAYLOAD_URL" =~ ^https:// ]] || { echo "ERROR: Ollama payload URL must use HTTPS." >&2; exit 1; }
[[ "$PAYLOAD_SHA256" =~ ^[0-9a-f]{64}$ ]] || { echo "ERROR: Ollama payload SHA-256 must be 64 lowercase hexadecimal characters." >&2; exit 1; }

etc_unit=/etc/systemd/system/ollama.service
package_unit=/usr/lib/systemd/system/ollama.service
install_root=/usr/local

is_upstream_generated_unit() {
  local unit="$1" line
  [[ -f "$unit" && ! -L "$unit" ]] || return 1
  grep -Fxq 'Description=Ollama Service' "$unit" || return 1
  grep -Eq '^ExecStart=/(usr/local|usr)/bin/ollama serve$' "$unit" || return 1
  grep -Fxq 'User=ollama' "$unit" || return 1
  grep -Fxq 'Group=ollama' "$unit" || return 1

  # Remove only the small service shape emitted by Ollama's installer.  Any
  # additional service policy is operator-owned and must be preserved/refused.
  while IFS= read -r line; do
    [[ -z "$line" || "$line" == \#* || "$line" =~ ^\[[A-Za-z]+\]$ ]] && continue
    case "$line" in
      'Description=Ollama Service'|'After=network-online.target'|'User=ollama'|'Group=ollama'|'Restart=always'|'WantedBy=default.target') ;;
      ExecStart=/usr/local/bin/ollama\ serve|ExecStart=/usr/bin/ollama\ serve) ;;
      RestartSec=[0-9]*) ;;
      'Environment="PATH='*) ;;
      *) return 1 ;;
    esac
  done < "$unit"
}

[[ -r "$package_unit" ]] || { echo "ERROR: package-owned Ollama service is missing: $package_unit" >&2; exit 1; }
if [[ -e "$etc_unit" || -L "$etc_unit" ]]; then
  is_upstream_generated_unit "$etc_unit" || {
    echo "ERROR: refusing to overwrite a custom Ollama service override: $etc_unit" >&2
    exit 1
  }
fi

confirm_install() {
  local action="$1" answer
  [[ "${BC250_ASSUME_YES:-0}" == 1 ]] && return 0
  [[ -t 0 ]] || {
    echo "ERROR: confirmation requires a terminal; set BC250_ASSUME_YES=1 for unattended use." >&2
    return 1
  }
  read -r -p "$action Ollama ${VERSION}? [y/N]: " answer
  case "${answer,,}" in y|yes) return 0 ;; *) return 1 ;; esac
}

installed_version=""
if command -v ollama >/dev/null 2>&1; then
  installed_version="$(ollama --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)"
fi
run_install=0
if [[ "$installed_version" == "$VERSION" && "${OLLAMA_REINSTALL:-0}" != 1 ]]; then
  echo "Requested Ollama version is already installed: $installed_version"
elif confirm_install "Install or update to"; then
  run_install=1
else
  echo "Keeping installed Ollama: ${installed_version:-unknown version}"
fi

if ((run_install)); then
  echo "Downloading exact Ollama ${VERSION} Linux payload:"
  echo "  $PAYLOAD_URL"
  tmp="$(mktemp --suffix=.tar.zst)"
  trap 'rm -f "$tmp"' EXIT
  curl --fail --silent --show-error --location --retry 3 "$PAYLOAD_URL" -o "$tmp"
  actual_sha256="$(sha256sum "$tmp" | awk '{print $1}')"
  if [[ "$actual_sha256" != "$PAYLOAD_SHA256" ]]; then
    echo "ERROR: Ollama payload SHA-256 mismatch." >&2
    echo "  expected: $PAYLOAD_SHA256" >&2
    echo "  actual:   $actual_sha256" >&2
    exit 1
  fi
  echo "Verified Ollama payload SHA-256: $actual_sha256"

  # Stage the entire payload before touching live files. Extraction also
  # proves that the new payload fits alongside the existing installation.
  stage="$(mktemp -d "$install_root/.bc250-ollama.XXXXXXXX")"
  swapping=0
  previous_units=()
  finish_runtime_update() {
    local rc=$? failed=0
    trap - EXIT
    set +e
    rm -f -- "$tmp"
    if ((swapping)); then
      echo "Ollama update failed. Restoring previous runtime." >&2
      systemctl stop ollama-agent.service ollama-embedding.service ollama-task.service ollama.service
      if [[ -e "$stage/old-bin" || -L "$stage/old-bin" ]]; then
        mv -Tf -- "$stage/old-bin" "$install_root/bin/ollama" || failed=1
      elif [[ ! -e "$stage/bin/ollama" ]]; then
        rm -f -- "$install_root/bin/ollama" || failed=1
      fi
      if [[ ! -e "$stage/lib/ollama" ]]; then
        mv -T -- "$install_root/lib/ollama" "$stage/rejected" || failed=1
      fi
      if [[ -e "$stage/old-lib" || -L "$stage/old-lib" ]]; then
        mv -T -- "$stage/old-lib" "$install_root/lib/ollama" || failed=1
      fi
      if [[ -e "$stage/old-unit" && ! -e "$etc_unit" ]]; then
        cp -a -- "$stage/old-unit" "$etc_unit" || failed=1
      fi
      systemctl daemon-reload || failed=1
      if ((${#previous_units[@]} && !failed)); then
        systemctl start "${previous_units[@]}" || failed=1
      fi
    fi
    if ((failed)); then
      echo "ERROR: recovery incomplete. Retained $stage" >&2
      exit 1
    fi
    rm -rf -- "$stage"
    exit "$rc"
  }
  trap finish_runtime_update EXIT
  trap 'exit 130' INT TERM HUP
  tar --zstd -xf "$tmp" -C "$stage"
  [[ -x "$stage/bin/ollama" && -d "$stage/lib/ollama" ]] || {
    echo "ERROR: incomplete Ollama payload." >&2; exit 1;
  }
  install -d -m 0755 "$install_root/bin" "$install_root/lib"
  for unit in ollama.service ollama-task.service ollama-embedding.service ollama-agent.service; do
    if systemctl is-active --quiet "$unit"; then previous_units+=("$unit"); fi
  done
  if [[ -f "$etc_unit" ]]; then cp -a -- "$etc_unit" "$stage/old-unit"; fi
  swapping=1
  systemctl stop ollama-agent.service ollama-embedding.service ollama-task.service ollama.service
  if [[ -e "$install_root/lib/ollama" || -L "$install_root/lib/ollama" ]]; then
    mv -T -- "$install_root/lib/ollama" "$stage/old-lib"
  fi
  if [[ -e "$install_root/bin/ollama" || -L "$install_root/bin/ollama" ]]; then
    mv -T -- "$install_root/bin/ollama" "$stage/old-bin"
  fi
  mv -T -- "$stage/lib/ollama" "$install_root/lib/ollama"
  mv -T -- "$stage/bin/ollama" "$install_root/bin/ollama"
  restorecon -RF "$install_root/bin/ollama" "$install_root/lib/ollama" 2>/dev/null || true
fi

[[ -x /usr/local/bin/ollama ]] || { echo "ERROR: expected Ollama binary is missing: /usr/local/bin/ollama" >&2; exit 1; }
actual_version="$(/usr/local/bin/ollama --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)"
[[ "$actual_version" == "$VERSION" ]] || {
  echo "ERROR: installed Ollama reports ${actual_version:-unknown}, expected $VERSION." >&2
  exit 1
}

getent group ollama >/dev/null || groupadd -r ollama
id ollama >/dev/null 2>&1 || useradd -r -g ollama -d /var/lib/ollama -s /usr/sbin/nologin -M ollama
for group in render video; do getent group "$group" >/dev/null && usermod -a -G "$group" ollama; done
install -d -o root -g ollama -m 0750 /var/lib/bc250-llm-server /var/cache/bc250-llm-server
install -d -o ollama -g ollama -m 0750 \
  /var/lib/ollama \
  /var/lib/bc250-llm-server/ollama/{main,task,embedding,agent} \
  /var/lib/bc250-llm-server/gguf/{production,experiments,task,embedding,agent} \
  /var/cache/bc250-llm-server/huggingface
restorecon -RF /var/lib/ollama /var/lib/bc250-llm-server /var/cache/bc250-llm-server 2>/dev/null || true

if [[ -e "$etc_unit" || -L "$etc_unit" ]]; then
  is_upstream_generated_unit "$etc_unit" || { echo "ERROR: unexpected Ollama service override remains: $etc_unit" >&2; exit 1; }
  rm -f -- "$etc_unit"
fi
systemctl daemon-reload
fragment="$(systemctl show -p FragmentPath --value ollama.service 2>/dev/null || true)"
[[ "$fragment" == "$package_unit" ]] || {
  echo "ERROR: ollama.service is not using the package-owned unit: ${fragment:-unknown}" >&2
  exit 1
}

# This helper is an explicit runtime-management action. End in the package's
# normal topology even when the requested payload was already installed. A
# restart also guarantees a removed upstream override is not merely reloaded
# while an old process continues under its former service policy.
systemctl stop ollama-agent.service
systemctl restart ollama.service ollama-task.service ollama-embedding.service
for port in 11434 11435 11437; do
  ready=0
  for _ in {1..30}; do
    if curl --fail --silent --connect-timeout 2 "http://127.0.0.1:${port}/api/version" >/dev/null; then ready=1; break; fi
    sleep 1
  done
  ((ready)) || { echo "ERROR: Ollama lane :${port} did not become ready." >&2; exit 1; }
  lane_version="$(curl -fsS "http://127.0.0.1:${port}/api/version" | jq -r '.version // empty' 2>/dev/null || true)"
  [[ "$lane_version" == "$VERSION" ]] || { echo "ERROR: Ollama lane :${port} reports ${lane_version:-unknown}, expected $VERSION." >&2; exit 1; }
done

swapping=0
echo "Ollama ${VERSION} is installed from the verified payload."
echo "Package-owned normal topology is ready on :11434/:11435/:11437; agent mode remains operator-entered."
