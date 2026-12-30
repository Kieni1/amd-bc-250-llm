#!/usr/bin/env bash
# Guided Fedora setup. CU activation and maintenance scheduling remain separate.
set -Eeuo pipefail
umask 0022

readonly SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}")"
readonly LIBEXEC_DIR="${BC250_LIBEXEC:-/usr/libexec/bc250-llm-server}"
readonly PACKAGE_SHARE_DIR="${BC250_SHARE:-/usr/share/bc250-llm-server}"
readonly MEMORY_PROFILE="$LIBEXEC_DIR/memory-profile.sh"
readonly SWAP_PROFILE="$LIBEXEC_DIR/swap-profile.sh"
readonly CU_STATUS="$LIBEXEC_DIR/cu-status.sh"
readonly INSTALL_OLLAMA="$LIBEXEC_DIR/install-ollama.sh"
readonly ORIGINAL_ARGS=("$@")
readonly LOG_FILE="${BC250_INSTALL_LOG:-/var/log/bc250-llm-install.log}"
runtime_env="${BC250_RUNTIME_ENV:-/usr/share/bc250-llm-server/runtime.env}"
if [[ ! -r "$runtime_env" ]]; then
  runtime_env="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/../../config/runtime.env"
fi
[[ -r "$runtime_env" ]] || { echo "ERROR: runtime metadata missing: $runtime_env" >&2; exit 1; }
# shellcheck disable=SC1090
source "$runtime_env"
INSTALL_MODE="full"
OWUI_TOKEN_FILE="${BC250_OWUI_TOKEN_FILE:-}"
RUNTIME_DIR="${BC250_RUNTIME_DIR:-/run/bc250-llm-server}"
OWUI_VERIFY_TOKEN_FILE="$RUNTIME_DIR/install-openwebui-token"
DEFAULT_OWUI_TOKEN_FILE="/var/lib/bc250-llm-server/secrets/openwebui-admin.key"
LEGACY_OWUI_TOKEN_FILE="/root/owui-test.key"
CORE_VERIFICATION_STATE="NOT RUN"
LOCAL_MAINTENANCE_STATE="NOT CONFIGURED (optional)"
COMPANION_STATE="NOT CONFIGURED (optional)"
BACKUP_EXPORT_STATE="NOT CONFIGURED (optional)"
HF_SESSION_FILE="$RUNTIME_DIR/install-hf-session"
OWUI_SETUP_STATE="not-run"
OWUI_UPGRADE_BACKUP=""
OWUI_PREUPGRADE_VERSION_FILE="${BC250_OWUI_PREUPGRADE_VERSION_FILE:-/var/lib/bc250-llm-server/openwebui-preupgrade-version}"

terminal_color_enabled() { [[ -t 1 && ${TERM:-dumb} != dumb && -z ${NO_COLOR:-} ]]; }
completion_emphasis_begin() {
  terminal_color_enabled && printf '\033[1;33m' || true
}
completion_emphasis_end() {
  terminal_color_enabled && printf '\033[0m' || true
}

usage() {
  cat <<'USAGE'
Usage: sudo bc250 install [--models-only] [--owui-token-file FILE]

Apply or resume BC-250 appliance setup. The command checks current state, skips
completed work where practical, applies the memory/swap baseline, leaves CU routing
under operator control through the live manager, reconciles models and Open WebUI,
and verifies the core appliance. Optional maintenance and Pi/companion setup are
offered only after core verification and default to No.

A normal update has one primary reboot after Fedora/kernel and memory setup. Live CU
routing does not require a replacement AMDGPU module or another package-managed reboot.

Use --models-only to reconcile runtime topology, models and Open WebUI without system/kernel setup.
Use --owui-token-file FILE to apply/verify Open WebUI with an existing protected admin API-key file.
Set BC250_MODEL_SELECTION for unattended extra-model selection; Enter skips optional extras.
Set BC250_UPDATE_OLLAMA=1 to refresh official Ollama explicitly.
Set BC250_OWUI_TOKEN_FILE to provide the same token-file path non-interactively.
USAGE
}
parse_arguments() {
  while (($#)); do
    case "$1" in
      --models-only) INSTALL_MODE="models"; shift ;;
      --owui-token-file)
        (($# >= 2)) || { echo "ERROR: --owui-token-file requires a path" >&2; exit 2; }
        OWUI_TOKEN_FILE="$2"
        shift 2
        ;;
      -h|--help) usage; exit 0 ;;
      *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
  done
}
validate_owui_token_file() {
  local path="$1" mode
  [[ ! -L "$path" ]] || {
    echo "ERROR: Open WebUI API key file must not be a symlink: $path" >&2
    return 1
  }
  [[ -f "$path" && -r "$path" && -s "$path" ]] || {
    echo "ERROR: Open WebUI API key file must be a readable, non-empty regular file: $path" >&2
    return 1
  }
  mode="$(stat -c '%a' "$path" 2>/dev/null || true)"
  [[ "$mode" =~ ^[0-7]{3,4}$ ]] || {
    echo "ERROR: cannot determine permissions for Open WebUI API key file: $path" >&2
    return 1
  }
  if (( (8#$mode) & 077 )); then
    echo "ERROR: Open WebUI API key file must not be group/world accessible: $path (mode $mode)" >&2
    return 1
  fi
  if [[ "$path" == "$DEFAULT_OWUI_TOKEN_FILE" ]]; then
    [[ "$(stat -c '%u' "$path" 2>/dev/null || echo -1)" == 0 ]] || { echo "ERROR: package default Open WebUI API key must be root-owned" >&2; return 1; }
    [[ "$(stat -c '%u' "$(dirname "$path")" 2>/dev/null || echo -1)" == 0 ]] || { echo "ERROR: package secrets directory must be root-owned" >&2; return 1; }
    [[ "$(stat -c '%a' "$(dirname "$path")" 2>/dev/null || true)" == 700 ]] || { echo "ERROR: package secrets directory must be mode 0700" >&2; return 1; }
    grep -Eq '^sk-[0-9a-fA-F]{32}$' "$path" || {
      echo "ERROR: package default Open WebUI credential is a legacy/session token, not a durable sk- API key" >&2
      return 1
    }
  fi
}

cleanup_sensitive_runtime() {
  rm -f "$OWUI_VERIFY_TOKEN_FILE" "$HF_SESSION_FILE"
}

cleanup_package_python_bytecode() {
  # 0.12.2 could leave unowned Python caches under package-owned /usr trees.
  # Keep cleanup strictly bounded to BC-250 immutable payload roots and fail
  # closed if those roots cannot be scanned or converged.
  local root residue
  for root in "$LIBEXEC_DIR" "$PACKAGE_SHARE_DIR"; do
    [[ -d "$root" ]] || continue
    if ! find "$root" -type d -name __pycache__ -prune -exec rm -rf -- {} +; then
      echo "ERROR: failed to remove stale Python cache directories under $root" >&2
      return 1
    fi
    if ! find "$root" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete; then
      echo "ERROR: failed to remove stale Python bytecode under $root" >&2
      return 1
    fi
    if ! residue="$(find "$root" \( -type d -name __pycache__ -o -type f \( -name '*.pyc' -o -name '*.pyo' \) \) -print -quit)"; then
      echo "ERROR: failed to verify Python bytecode cleanup under $root" >&2
      return 1
    fi
    if [[ -n "$residue" ]]; then
      echo "ERROR: stale Python bytecode remains after cleanup: $residue" >&2
      return 1
    fi
  done
}

owui_token_candidate() {
  local candidate
  for candidate in "$OWUI_TOKEN_FILE" "$DEFAULT_OWUI_TOKEN_FILE" "$LEGACY_OWUI_TOKEN_FILE"; do
    [[ -n "$candidate" ]] || continue
    if [[ -f "$candidate" ]]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
}

require_root() {
  [[ ${EUID} -eq 0 ]] || {
    echo "ERROR: run this installer with sudo." >&2
    exit 1
  }
}

require_progress_terminal() {
  command -v script >/dev/null 2>&1 || {
    echo "ERROR: /usr/bin/script is required (Fedora package: util-linux-script)." >&2
    exit 1
  }
}

capture_input_mode() {
  # Preserve the caller's real stdin mode before util-linux `script` can wrap
  # the installer in a pseudo-terminal. This keeps unattended installs
  # unattended even when stdout is a terminal and a transcript PTY is used.
  if [[ -z "${BC250_INPUT_INTERACTIVE+x}" ]]; then
    if [[ -t 0 ]]; then
      export BC250_INPUT_INTERACTIVE=1
    else
      export BC250_INPUT_INTERACTIVE=0
    fi
  fi
  [[ "${BC250_INPUT_INTERACTIVE}" == 0 || "${BC250_INPUT_INTERACTIVE}" == 1 ]] || {
    echo "ERROR: BC250_INPUT_INTERACTIVE must be 0 or 1." >&2
    exit 2
  }
}

input_is_interactive() {
  if [[ -n "${BC250_INPUT_INTERACTIVE+x}" ]]; then
    [[ "${BC250_INPUT_INTERACTIVE}" == 1 ]]
  else
    [[ -t 0 ]]
  fi
}

start_transcript() {
  install -d -m0755 "$(dirname -- "$LOG_FILE")"
  touch "$LOG_FILE"
  chmod 0600 "$LOG_FILE"

  # A pseudo-terminal keeps Hugging Face and Ollama progress bars visible while
  # preserving the installation transcript. BC250_INPUT_INTERACTIVE records the
  # original stdin mode, so this wrapper cannot accidentally make a pipe or
  # /dev/null look interactive to the child.
  if [[ "${BC250_INSTALL_TRANSCRIPT:-0}" != 1 && -t 1 ]] && command -v script >/dev/null 2>&1; then
    local command
    printf -v command '%q ' \
      env BC250_INSTALL_TRANSCRIPT=1 \
      BC250_INPUT_INTERACTIVE="$BC250_INPUT_INTERACTIVE" \
      bash "$SCRIPT_PATH" "${ORIGINAL_ARGS[@]}"
    exec script --quiet --return --append --command "$command" "$LOG_FILE"
  fi
  if [[ "${BC250_INSTALL_TRANSCRIPT:-0}" != 1 ]]; then
    exec > >(tee -a "$LOG_FILE") 2>&1
  fi
}

heading() {
  printf '\n===== %s =====\n' "$1"
}

yes_no() {
  local prompt="$1" answer
  if [[ "${BC250_ASSUME_YES:-0}" == 1 ]]; then
    return 0
  fi
  input_is_interactive || return 1
  read -r -p "$prompt [y/N]: " answer
  [[ "${answer,,}" == y || "${answer,,}" == yes ]]
}

yes_no_default_yes() {
  local prompt="$1" answer
  if [[ "${BC250_ASSUME_YES:-0}" == 1 ]]; then
    return 0
  fi
  input_is_interactive || return 1
  read -r -p "$prompt [Y/n]: " answer
  [[ -z "$answer" || "${answer,,}" == y || "${answer,,}" == yes ]]
}

rerun_command() {
  local command
  printf -v command '%q ' sudo bc250 install "${ORIGINAL_ARGS[@]}"
  printf '%s\n' "$command"
}

step_1_grow_root_filesystem() {
  heading "1. GROW ROOT FILESYSTEM"
  local source fstype
  source="$(findmnt -nro SOURCE /)"
  fstype="$(findmnt -nro FSTYPE /)"
  echo "Root filesystem: $source ($fstype)"

  if command -v lvs >/dev/null && lvs "$source" >/dev/null 2>&1; then
    local vg free
    vg="$(lvs --noheadings -o vg_name "$source" | xargs)"
    free="$(vgs --noheadings --units b --nosuffix -o vg_free "$vg" | awk '{printf "%.0f", $1}')"
    if [[ "$free" =~ ^[0-9]+$ ]] && ((free > 4 * 1024 * 1024)); then
      lvextend --resizefs --extents +100%FREE "$source"
    else
      echo "Root LV already uses available volume-group space."
    fi
    return
  fi

  case "$fstype" in
    xfs)
      command -v xfs_growfs >/dev/null || dnf install -y xfsprogs
      xfs_growfs / || echo "NOTE: XFS may already fill its device."
      ;;
    ext2|ext3|ext4)
      command -v resize2fs >/dev/null || dnf install -y e2fsprogs
      resize2fs "$source" || echo "NOTE: ext filesystem may already fill its device."
      ;;
    btrfs)
      command -v btrfs >/dev/null || dnf install -y btrfs-progs
      btrfs filesystem resize max / || echo "NOTE: Btrfs may already fill its device."
      ;;
    *) echo "NOTE: no automatic grow operation is defined for $fstype." ;;
  esac
}

pending_kernel() {
  local running newest
  running="$(uname -r)"
  newest="$(rpm -q --qf '%{VERSION}-%{RELEASE}.%{ARCH}\n' kernel-core 2>/dev/null | sort -V | tail -1)"
  [[ -n "$newest" && "$newest" != "$running" ]] && printf '%s' "$newest"
}

request_primary_reboot_if_needed() {
  local kernel=""
  kernel="$(pending_kernel || true)"
  if [[ -z "$kernel" ]] && "$MEMORY_PROFILE" status --quiet >/dev/null 2>&1; then
    return 0
  fi
  echo
  echo "One primary reboot is required before kernel-specific setup."
  [[ -z "$kernel" ]] || echo "  pending kernel: $kernel (running $(uname -r))"
  "$MEMORY_PROFILE" status --quiet >/dev/null 2>&1 || echo "  TTM profile: configured, not active"
  echo "  Open WebUI remains held for migration safety until setup completes after reboot."
  echo "  sudo reboot"
  printf '  '; rerun_command
  echo "Transcript: $LOG_FILE"
  exit 10
}

step_2_update_fedora() {
  heading "2. UPDATE FEDORA"
  local rc=0
  dnf check-upgrade --refresh >/dev/null 2>&1 || rc=$?
  case "$rc" in
    0) echo "Fedora packages already current." ;;
    100) dnf upgrade -y ;;
    *) echo "ERROR: dnf update check failed (rc=$rc)." >&2; return "$rc" ;;
  esac
}

remove_fedora_ollama() {
  rpm -q ollama >/dev/null 2>&1 || return 0
  local blockers=""
  if ! blockers="$(rpm -e --test ollama 2>&1)"; then
    echo "ERROR: Fedora's Ollama package cannot be removed safely:" >&2
    printf '%s\n' "$blockers" >&2
    echo "Refusing to install a second Ollama copy." >&2
    return 1
  fi
  echo "Removing Fedora's Ollama package and unused dependencies."
  dnf remove -y ollama
  hash -r
  systemctl daemon-reload
}

ollama_version() {
  # Ollama can emit informational connection text alongside the client version
  # when no server instance is reachable. Extract only a semantic version token
  # so transient wording can never become the displayed/compared version.
  "$1" --version 2>/dev/null | grep -oE 'v?[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z][0-9A-Za-z.-]*)?' | head -n 1 | sed 's/^v//'
}

step_3_install_ollama() {
  heading "3. INSTALL PACKAGE-QUALIFIED OLLAMA"
  local requested observed_before observed_after
  requested="$BC250_OLLAMA_VERSION"
  export PATH="/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:$PATH"
  hash -r
  remove_fedora_ollama
  observed_before="not installed"
  if [[ -x /usr/local/bin/ollama ]]; then
    observed_before="$(ollama_version /usr/local/bin/ollama 2>/dev/null || true)"
    [[ -n "$observed_before" ]] || observed_before="unknown"
  fi
  echo "Ollama desired:  $requested"
  echo "Ollama observed: $observed_before"
  echo "Reconciling package-qualified Ollama ${requested} with the package-owned service topology."
  BC250_ASSUME_YES=1 OLLAMA_REINSTALL="${BC250_UPDATE_OLLAMA:-0}" "$INSTALL_OLLAMA"
  hash -r
  observed_after="$(ollama_version /usr/local/bin/ollama 2>/dev/null || true)"
  echo "Ollama observed after reconciliation: ${observed_after:-unknown}"
  if [[ "$observed_after" != "$requested" ]]; then
    echo "ERROR: Ollama observed version ${observed_after:-unknown} does not match package desired version $requested" >&2
    return 1
  fi
}

step_4_memory_and_swap() {
  heading "4. ENSURE MEMORY AND SWAP PROFILES"
  rpm -q zram-generator >/dev/null 2>&1 || dnf install -y zram-generator
  "$MEMORY_PROFILE" ensure
  "$SWAP_PROFILE" ensure
}

step_5_check_cu_routing() {
  heading "5. CHECK OPTIONAL LIVE CU ROUTING"
  print_40cu_completion_status
  echo "Optional configuration:"
  echo "  sudo bc250-cu-live-manager"
}

step_6_runtime_topology() {
  heading "6. ESTABLISH OLLAMA RUNTIME TOPOLOGY"
  local unit fragment
  systemctl daemon-reload
  for unit in ollama.service ollama-task.service ollama-embedding.service ollama-agent.service; do
    systemctl cat "$unit" >/dev/null 2>&1 || {
      echo "ERROR: required package unit is missing: $unit" >&2
      return 1
    }
    fragment="$(systemctl show -p FragmentPath --value "$unit" 2>/dev/null || true)"
    if [[ "$fragment" != "/usr/lib/systemd/system/$unit" ]]; then
      echo "ERROR: $unit is overridden by ${fragment:-an unknown unit file}." >&2
      echo "This pre-1.0 greenfield release requires the package-owned static lane unit." >&2
      return 1
    fi
  done
  systemctl enable ollama.service ollama-task.service ollama-embedding.service
  systemctl disable ollama-agent.service >/dev/null 2>&1 || true
  bc250 advanced agent leave
}

step_7_models() {
  heading "7. MODELS"
  require_progress_terminal
  install -d -m0700 "$RUNTIME_DIR"
  : > "$HF_SESSION_FILE"
  chmod 0600 "$HF_SESSION_FILE"
  export BC250_HF_SESSION_FILE="$HF_SESSION_FILE"

  local owui_models_file="${BC250_OWUI_MODELS_FILE:-/usr/share/bc250-llm-server/openwebui/models.json}"
  local owui_desired_file="${BC250_OWUI_DESIRED_STATE:-/usr/share/bc250-llm-server/openwebui/desired-state.json}"
  local required_csv
  [[ -r "$owui_models_file" ]] || owui_models_file="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/../../config/openwebui/models.json"
  if [[ -n "${BC250_OWUI_DESIRED_STATE:-}" ]]; then
    [[ -f "$owui_desired_file" && -r "$owui_desired_file" && ! -L "$owui_desired_file" ]] || {
      echo "ERROR: BC250_OWUI_DESIRED_STATE must be a readable regular non-symlink file: $owui_desired_file" >&2; return 1;
    }
    local mode owner
    mode="$(stat -c %a -- "$owui_desired_file")" || return 1
    owner="$(stat -c %u -- "$owui_desired_file")" || return 1
    (( (8#$mode & 022) == 0 && owner == 0 )) || {
      echo "ERROR: desired-state override must be root-owned and not group/world writable." >&2; return 1;
    }
  else
    [[ -r "$owui_desired_file" ]] || owui_desired_file="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/../../config/openwebui/desired-state.json"
  fi
  required_csv="$({
    jq -r '.models[] | select(.is_active == true) | .base_model_id // empty | sub(":latest$"; "")' "$owui_models_file"
    jq -r '(.task.SYSTEM_MODEL // empty | sub(":latest$"; "")), (.embedding.RAG_EMBEDDING_MODEL // empty | sub(":latest$"; ""))' "$owui_desired_file"
  } | awk 'NF && !seen[$0]++' | paste -sd, -)"
  [[ -n "$required_csv" ]] || { echo "ERROR: package baseline model set is empty." >&2; return 1; }

  echo "Ensuring package baseline models required by active Open WebUI roles, task and embedding."
  echo "Optional Agent models remain add-ons and are not downloaded by the baseline installer."
  printf '%s
' "$required_csv" | tr ',' '
' | sed 's/^/  - /'
  BC250_MODELCTL_SUPPRESS_CATALOG=1 BC250_MODELCTL_SUPPRESS_MODE_OUTPUT=1 \
    BC250_MODELCTL_CURRENT_SUMMARY=1 \
    bc250 model apply all "$required_csv"

  echo
  echo "Required package baseline models are current."
  echo "Additional models are optional and are not listed on a converged install."
  echo "Standalone MTP artifacts remain explicit opt-ins; broad groups never acquire them."
  local selection="${BC250_MODEL_SELECTION:-}" review=""
  if input_is_interactive && [[ "${BC250_ASSUME_YES:-0}" != 1 && -z "$selection" ]]; then
    echo "Already-installed optional models may have package-owned registrations/Modelfiles reconciled; validated model data is reused where possible."
    read -r -p "Review, reconcile, or install optional models now? [y/N]: " review
    case "${review,,}" in
      y|yes)
        echo
        echo "Checking optional model state in parallel; standalone MTP artifacts are included in the same catalog overview. This may take several minutes. Please wait..."
        local optional_status current_count optional_count unavailable_count package_update_count local_drift_count deferred_count
        local mtp_ready_count mtp_missing_count mtp_drift_count
        optional_status="$(bc250 model status all --include-disabled --compact 2>&1 || true)"
        current_count="$(grep -c '\[CURRENT\]' <<< "$optional_status" || true)"
        optional_count="$(grep -c '\[OPTIONAL' <<< "$optional_status" || true)"
        unavailable_count="$(grep -ci '\[OPTIONAL, registration unavailable\]' <<< "$optional_status" || true)"
        package_update_count="$(grep -c '\[PACKAGE UPDATE PENDING' <<< "$optional_status" || true)"
        local_drift_count="$(grep -c '\[DRIFT' <<< "$optional_status" || true)"
        deferred_count="$(grep -ci 'deferred' <<< "$optional_status" || true)"
        mtp_ready_count="$(grep -c '\[FETCHED, VERIFIED\]' <<< "$optional_status" || true)"
        mtp_missing_count="$(grep -c '\[NOT FETCHED\]' <<< "$optional_status" || true)"
        mtp_drift_count="$(grep -c '\[SOURCE DRIFT\]' <<< "$optional_status" || true)"
        echo "Ollama status: current=${current_count:-0} optional=${optional_count:-0} package-update=${package_update_count:-0} local-drift=${local_drift_count:-0} deferred=${deferred_count:-0}"
        echo "MTP status: ready=${mtp_ready_count:-0} not-fetched=${mtp_missing_count:-0} source-drift=${mtp_drift_count:-0}"
        ((unavailable_count == 0)) || echo "  Optional catalog entries unavailable for registration: ${unavailable_count} (non-blocking)"
        echo "Model catalog/status:"
        printf '%s\n' "$optional_status"
        read -r -p "Additional models (index/range/name/recommended/production/all; MTP requires explicit selection; Enter to skip): " selection
        ;;
      *)
        echo "Skipping additional-model review; required package baseline models are installed."
        return 0
        ;;
    esac
  elif [[ -z "$selection" ]]; then
    echo "BC250_MODEL_SELECTION is unset; no additional models selected in non-interactive mode."
    echo "All package baseline models are installed."
    return 0
  fi
  [[ -n "$selection" ]] || { echo "Skipping additional models; required package baseline models are installed."; return 0; }
  BC250_MODELCTL_SUPPRESS_CATALOG=1 BC250_MODELCTL_SUPPRESS_MODE_OUTPUT=1 BC250_MODELCTL_SELECTION_SUMMARY=1 \
    bc250 model install "$selection"
  echo "Managed document sources remain operator-owned under /srv/bc250-documents/."
}

openwebui_boot_enabled() {
  local wanted
  wanted="$(systemctl show -p WantedBy --value open-webui.service 2>/dev/null || true)"
  tr ' ' '\n' <<< "$wanted" | grep -Fxq multi-user.target
}

enable_open_webui_boot() {
  local source="${BC250_OWUI_ENABLE_SOURCE:-/usr/share/bc250-llm-server/openwebui/open-webui-enable.conf}"
  local target="${BC250_OWUI_ENABLE_DROPIN:-/etc/containers/systemd/open-webui.container.d/90-enable.conf}"
  [[ -r "$source" ]] || {
    echo "ERROR: Open WebUI enablement template is missing: $source" >&2
    return 1
  }
  install -D -m0644 "$source" "$target"
  systemctl daemon-reload
  openwebui_boot_enabled
}

hold_open_webui_publication() {
  local target="${BC250_OWUI_ENABLE_DROPIN:-/etc/containers/systemd/open-webui.container.d/90-enable.conf}"
  systemctl stop nginx.service >/dev/null 2>&1 || true
  # open-webui.service is generated by Quadlet and cannot be systemctl-enabled or
  # disabled directly. Removing its [Install] drop-in and re-running the
  # generator through daemon-reload removes the boot dependency instead.
  rm -f "$target"
  systemctl daemon-reload
}

publish_openwebui_after_convergence() {
  local token_file="$1"
  [[ -n "$token_file" && -s "$token_file" ]] || {
    echo "ERROR: cannot publish Open WebUI without a verified administrator credential." >&2
    return 1
  }
  echo "Verifying package-owned Open WebUI desired state before publishing the service."
  if ! bc250 advanced openwebui apply --token-file "$token_file" >/dev/null; then
    echo "ERROR: Open WebUI desired-state apply failed; public/boot publication remains held." >&2
    hold_open_webui_publication
    systemctl stop open-webui.service >/dev/null 2>&1 || true
    return 1
  fi
  if ! bc250 advanced openwebui status --token-file "$token_file" >/dev/null; then
    echo "ERROR: Open WebUI desired-state verification failed; public/boot publication remains held." >&2
    hold_open_webui_publication
    systemctl stop open-webui.service >/dev/null 2>&1 || true
    return 1
  fi
  if ! enable_open_webui_boot; then
    echo "ERROR: Open WebUI boot-enablement drop-in could not be installed; publication remains held." >&2
    hold_open_webui_publication
    systemctl stop open-webui.service >/dev/null 2>&1 || true
    return 1
  fi
  if ! systemctl enable --now nginx.service; then
    echo "ERROR: nginx publication could not be enabled; Open WebUI publication remains held." >&2
    hold_open_webui_publication
    systemctl stop open-webui.service >/dev/null 2>&1 || true
    return 1
  fi
  if ! wait_for_openwebui_front_door; then
    echo "ERROR: nginx is listening but the Open WebUI web interface is not yet usable; HTTP 502/other proxy errors are not readiness." >&2
    hold_open_webui_publication
    systemctl stop open-webui.service >/dev/null 2>&1 || true
    return 1
  fi
  echo "Open WebUI desired state verified; backend and usable web interface are ready."
}


tika_expected_version() {
  printf '%s\n' "${BC250_TIKA_VERSION%-full}"
}

tika_container_image_name() {
  podman inspect --format '{{.ImageName}}' tika 2>/dev/null | head -1 || true
}

tika_container_digest() {
  local image digest
  image="$(tika_container_image_name)"
  digest="$(grep -oE 'sha256:[0-9a-f]{64}' <<< "$image" | head -1 || true)"
  if [[ -z "$digest" && -n "$image" ]]; then
    digest="$(podman image inspect --format '{{.Digest}}' "$image" 2>/dev/null | head -1 || true)"
  fi
  [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] && printf '%s\n' "$digest"
}

tika_running_version() {
  podman exec open-webui python -c '
import urllib.request
print(urllib.request.urlopen("http://tika:9998/version", timeout=5).read().decode("utf-8", "replace").strip())
' 2>/dev/null || true
}

tika_runtime_identity_match() {
  local expected_version observed_version observed_digest
  expected_version="$(tika_expected_version)"
  observed_digest="$(tika_container_digest)"
  observed_version="$(tika_running_version)"
  [[ "$observed_digest" == "$BC250_TIKA_IMAGE_DIGEST" ]] || return 1
  [[ "$observed_version" == *"$expected_version"* ]] || return 1
}

wait_for_tika_runtime_identity() {
  local attempt
  for attempt in {1..30}; do
    tika_runtime_identity_match && return 0
    sleep 1
  done
  return 1
}

application_network_healthy() {
  systemctl is-active --quiet tika.service 2>/dev/null || return 1
  systemctl is-active --quiet open-webui.service 2>/dev/null || return 1
  command -v podman >/dev/null 2>&1 || return 1
  podman exec open-webui getent hosts tika >/dev/null 2>&1 || return 1
  podman exec open-webui getent hosts host.containers.internal >/dev/null 2>&1 || return 1
  podman exec open-webui python -c '
import urllib.request
for url in (
    "http://tika:9998/version",
    "http://host.containers.internal:11434/api/tags",
    "http://host.containers.internal:11435/api/tags",
    "http://host.containers.internal:11437/api/tags",
):
    urllib.request.urlopen(url, timeout=5).read(1)
' >/dev/null 2>&1
}

openwebui_upgrade_backup_helper() {
  local installed=/usr/libexec/bc250-llm-server/backup-upgrade-state.sh
  if [[ -x "$installed" ]]; then
    printf '%s\n' "$installed"
    return
  fi
  printf '%s\n' "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/../maintenance/backup-upgrade-state.sh"
}

openwebui_running_version() {
  curl -fsS --connect-timeout 2 --max-time 3 http://127.0.0.1:3000/api/version 2>/dev/null |
    jq -r '.version // empty' 2>/dev/null || true
}

openwebui_captured_previous_provenance() {
  [[ -r "$OWUI_PREUPGRADE_VERSION_FILE" ]] || return 0
  python3 - "$OWUI_PREUPGRADE_VERSION_FILE" <<'PY_OWUI_CAPTURE'
import json
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
try:
    raw = path.read_text(encoding="utf-8").strip()
except OSError:
    raise SystemExit(0)

version_re = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
try:
    document = json.loads(raw)
except json.JSONDecodeError:
    # 1.13 used a plain version capture with ambiguous provenance. Preserve it
    # only as an unproven hint so it can never suppress a conservative backup.
    if version_re.fullmatch(raw):
        print(f"{raw}\tlegacy-capture\tfalse")
    raise SystemExit(0)

if not isinstance(document, dict) or document.get("schema") != 1:
    raise SystemExit(0)
version = document.get("version")
source = document.get("source")
proven = document.get("proven")
if not isinstance(version, str) or version_re.fullmatch(version) is None:
    raise SystemExit(0)
if source not in {"live-runtime", "previous-capture", "old-package-hint", "legacy-capture"}:
    raise SystemExit(0)
if not isinstance(proven, bool):
    raise SystemExit(0)
print(f"{version}\t{source}\t{'true' if proven else 'false'}")
PY_OWUI_CAPTURE
}

openwebui_previous_provenance() {
  local current='' captured=''
  current="$(openwebui_running_version)"
  if [[ -n "$current" ]]; then
    printf '%s\tlive-runtime\ttrue\n' "$current"
    return 0
  fi
  captured="$(openwebui_captured_previous_provenance)"
  if [[ -n "$captured" ]]; then
    printf '%s\n' "$captured"
  fi
  return 0
}

prepare_openwebui_migration_backup() {
  local data="${OWUI_DATA:-/var/lib/open-webui}" db current source proven provenance helper output backup_from
  db="${OWUI_DB:-$data/webui.db}"
  [[ -f "$db" ]] || return 0
  current=''
  source=''
  proven='false'
  provenance="$(openwebui_previous_provenance)"
  if [[ -n "$provenance" ]]; then
    IFS=$'\t' read -r current source proven <<< "$provenance"
  fi
  if [[ "$proven" == true && -n "$current" && "$current" == "$BC250_OPEN_WEBUI_VERSION" ]]; then
    echo "Open WebUI data is already at version $current; migration rollback snapshot not required."
    rm -f -- "$OWUI_PREUPGRADE_VERSION_FILE"
    return 0
  fi
  helper="$(openwebui_upgrade_backup_helper)"
  [[ -x "$helper" ]] || {
    echo "ERROR: Open WebUI upgrade backup helper is unavailable: $helper" >&2
    return 1
  }
  if [[ "$proven" == true && -n "$current" ]]; then
    echo "Open WebUI migration snapshot: $current -> $BC250_OPEN_WEBUI_VERSION"
    backup_from=$current
  elif [[ -n "$current" ]]; then
    echo "Existing Open WebUI data has an unproven previous-version hint ($current from ${source:-unknown})."
    echo "Creating a conservative rollback snapshot before convergence to $BC250_OPEN_WEBUI_VERSION."
    backup_from=unknown
  else
    echo "Existing Open WebUI data detected; previous runtime version could not be proven."
    echo "Creating a conservative rollback snapshot before convergence to $BC250_OPEN_WEBUI_VERSION."
    backup_from=unknown
  fi
  systemctl stop open-webui.service
  output="$("$helper" "$backup_from" "$BC250_OPEN_WEBUI_VERSION")" || return
  printf '%s\n' "$output"
  OWUI_UPGRADE_BACKUP="${output##*: }"
  [[ -f "$OWUI_UPGRADE_BACKUP" && -f "$OWUI_UPGRADE_BACKUP.sha256" ]] || {
    echo "ERROR: verified Open WebUI upgrade backup was not produced." >&2
    return 1
  }
  rm -f -- "$OWUI_PREUPGRADE_VERSION_FILE"
}

step_8_application_services() {
  heading "8. START APPLICATION SERVICES"
  local firewall_changed=0 tika_was_active=0 owui_was_active=0 unit_refresh_needed=0 tika_identity_refresh=0
  local observed_tika_version='' observed_tika_digest=''
  systemctl is-active --quiet tika.service 2>/dev/null && tika_was_active=1
  systemctl is-active --quiet open-webui.service 2>/dev/null && owui_was_active=1
  for unit in tika.service open-webui.service; do
    if [[ "$(systemctl show -p NeedDaemonReload --value "$unit" 2>/dev/null || true)" == yes ]]; then
      unit_refresh_needed=1
    fi
  done
  systemctl enable --now firewalld.service cyan-skillfish-governor-smu.service
  if systemctl is-active --quiet firewalld.service; then
    if ! firewall-cmd --quiet --permanent --query-service=http; then
      firewall-cmd --quiet --permanent --add-service=http
      firewall_changed=1
    fi
    if ((firewall_changed)); then
      echo "Applying changed firewalld HTTP policy."
      firewall-cmd --quiet --reload
    else
      echo "firewalld HTTP policy is already current; reload skipped."
    fi
  fi
  command -v setsebool >/dev/null 2>&1 && setsebool -P httpd_can_network_connect 1 || true
  # On upgrades the RPM intentionally removes the OWUI boot-enablement drop-in.
  # Keep public HTTP and boot publication held until authenticated desired-state
  # convergence succeeds in step 9. The local service is started only so the
  # package setup helper can perform migration/apply/status verification.
  prepare_openwebui_migration_backup
  hold_open_webui_publication
  # Never interrupt an in-progress history migration to repair a cold network.
  systemctl is-active --quiet open-webui.service || owui_was_active=0
  systemctl start tika.service open-webui.service

  # Reachability alone is not convergence: an upgrade can leave an already-running
  # Tika container on the previous image even after the Quadlet pin changed.
  if ((tika_was_active)) && ! tika_runtime_identity_match; then
    observed_tika_version="$(tika_running_version)"
    observed_tika_digest="$(tika_container_digest)"
    echo "Tika runtime identity differs from the package pin; recreating tika.service."
    echo "  expected version: $(tika_expected_version)"
    echo "  observed version: ${observed_tika_version:-unavailable}"
    echo "  expected digest:  $BC250_TIKA_IMAGE_DIGEST"
    echo "  observed digest:  ${observed_tika_digest:-unavailable}"
    systemctl restart tika.service
    tika_identity_refresh=1
  fi

  # Recreate already-running containers only when package/firewall state changed,
  # Tika identity was stale, or the live private path is unhealthy. A no-op
  # installer rerun should not churn healthy application containers.
  if { ((tika_was_active || owui_was_active)) && ((firewall_changed || unit_refresh_needed)); } || \
     ! application_network_healthy; then
    echo "Refreshing private Podman application networking after configuration reconciliation."
    ((tika_identity_refresh)) || systemctl restart tika.service
    if ((owui_was_active)); then
      systemctl restart open-webui.service
    fi
  else
    echo "Private application endpoints: reachable"
  fi

  echo "Runtime identities: checking..."
  if ! wait_for_tika_runtime_identity; then
    echo "ERROR: Tika runtime identity did not converge to the package pin." >&2
    echo "  expected version: $(tika_expected_version)" >&2
    echo "  observed version: $(tika_running_version || true)" >&2
    echo "  expected digest:  $BC250_TIKA_IMAGE_DIGEST" >&2
    echo "  observed digest:  $(tika_container_digest || true)" >&2
    return 1
  fi
  echo "Tika runtime identity: current ($(tika_expected_version), $BC250_TIKA_IMAGE_DIGEST)"
}


show_plan() {
  heading "BC-250 SETUP PLAN"
  local kernel="" memory="active" swap="pending" cu="operator-controlled live routing" ollama="install/update" reboot="UNKNOWN (pending Fedora update check)"
  kernel="$(pending_kernel || true)"
  "$MEMORY_PROFILE" status --quiet >/dev/null 2>&1 || memory="configure/pending reboot"
  "$SWAP_PROFILE" status --quiet >/dev/null 2>&1 && swap="configured"
  if [[ -x /usr/local/bin/ollama ]] && [[ "$(ollama_version /usr/local/bin/ollama)" == "$BC250_OLLAMA_VERSION" ]]; then
    ollama="current ($BC250_OLLAMA_VERSION)"
  fi
  [[ -z "$kernel" && "$memory" == active ]] || reboot="YES (kernel/TTM activation)"
  printf '  root grow             check/apply if needed\n'
  printf '  Fedora update         check/apply\n'
  printf '  package               %s\n' "$(rpm -q bc250-llm-server.x86_64 2>/dev/null || echo missing)"
  printf '  Ollama                %s\n' "$ollama"
  if [[ -n "$kernel" ]]; then
    printf '  kernel                running %s; installed pending -> %s; repository check/update in step 2\n' "$(uname -r)" "$kernel"
  else
    printf '  kernel                running %s; repository check/update in step 2\n' "$(uname -r)"
  fi
  printf '  TTM profile           %s\n' "$memory"
  printf '  swap                  %s\n' "$swap"
  printf '  40-CU                 %s\n' "$cu"
  local root_available vg_available="n/a" grow_required="NO" source vg
  root_available="$(df -h --output=avail / 2>/dev/null | awk 'NR==2{print $1}' || echo unknown)"
  source="$(findmnt -nro SOURCE / 2>/dev/null || true)"
  if command -v lvs >/dev/null 2>&1 && [[ -n "$source" ]] && lvs "$source" >/dev/null 2>&1; then
    vg="$(lvs --noheadings -o vg_name "$source" | xargs)"
    vg_available="$(vgs --noheadings --units g --nosuffix -o vg_free "$vg" 2>/dev/null | awk '{printf "%.1f GiB", $1}')"
    [[ "$vg_available" == "0.0 GiB" ]] || grow_required="YES"
  fi
  printf '  root filesystem available  %s\n' "$root_available"
  printf '  VG expansion available     %s\n' "$vg_available"
  printf '  root grow required         %s\n' "$grow_required"
  printf '  models                ensure active role models + optional extras\n'
  printf '  Open WebUI            start after models, then apply/status\n'
  printf '  core verification     run before optional power/remote-maintenance setup\n'
  printf '  local maintenance      optional guided setup after core verification\n'
  printf '  Pi / companion         separate optional, default-No guided setup\n'
  printf '  Reboot required        %s\n' "$reboot"
}

wait_for_open_webui() {
  local deadline=$((SECONDS + 900)) current
  while ((SECONDS < deadline)); do
    current="$(openwebui_running_version)"
    [[ "$current" == "$BC250_OPEN_WEBUI_VERSION" ]] && return 0
    if [[ -n "$current" ]]; then
      echo "ERROR: Open WebUI reports $current, expected $BC250_OPEN_WEBUI_VERSION." >&2
      return 1
    fi
    sleep 1
  done
  return 1
}

wait_for_openwebui_front_door() {
  local attempt code
  for attempt in {1..30}; do
    code="$(curl --silent --output /dev/null --write-out '%{http_code}' --connect-timeout 2 --max-time 3 \
      http://127.0.0.1:80/api/version 2>/dev/null || true)"
    [[ "$code" =~ ^2[0-9][0-9]$ ]] && return 0
    sleep 1
  done
  return 1
}

step_9_open_webui() {
  heading "9. CONFIGURE OPEN WEBUI"
  OWUI_SETUP_STATE="retry-required"
  local publish_token=""
  command -v bc250 >/dev/null 2>&1 || {
    echo "Open WebUI setup helper is unavailable; application configuration requires a retry."
    echo "Retry with: sudo bc250 install --models-only"
    return 0
  }
  if ! wait_for_open_webui; then
    echo "Expected Open WebUI version is not ready on 127.0.0.1:3000; package convergence remains held."
    echo "Retry with: sudo bc250 install --models-only"
    return 0
  fi

  rm -f "$OWUI_VERIFY_TOKEN_FILE"
  if [[ -z "$OWUI_TOKEN_FILE" && -s "$DEFAULT_OWUI_TOKEN_FILE" ]]; then
    if validate_owui_token_file "$DEFAULT_OWUI_TOKEN_FILE" 2>/dev/null; then
      OWUI_TOKEN_FILE="$DEFAULT_OWUI_TOKEN_FILE"
    else
      echo "NOTE: legacy/non-API-key package credential detected; sign in once to replace it with a durable Open WebUI API key." >&2
    fi
  fi
  if [[ -n "$OWUI_TOKEN_FILE" ]]; then
    validate_owui_token_file "$OWUI_TOKEN_FILE"
    echo "Applying the package-owned Open WebUI baseline through the protected administrator API."
    if ! bc250 advanced openwebui init --token-file "$OWUI_TOKEN_FILE" --token-output "$OWUI_VERIFY_TOKEN_FILE"; then
      echo "WARNING: Open WebUI API setup failed; public/boot publication remains held." >&2
      hold_open_webui_publication
      systemctl stop open-webui.service >/dev/null 2>&1 || true
      return 0
    fi
    publish_token="$OWUI_VERIFY_TOKEN_FILE"
    [[ -s "$publish_token" ]] || publish_token="$OWUI_TOKEN_FILE"
    if ! publish_openwebui_after_convergence "$publish_token"; then
      return 0
    fi
    OWUI_SETUP_STATE="applied"
    return 0
  fi

  if [[ -n "${OWUI_API_KEY:-}" ]]; then
    echo "Applying the package-owned Open WebUI baseline with OWUI_API_KEY from the environment."
    if ! bc250 advanced openwebui init --token-output "$OWUI_VERIFY_TOKEN_FILE"; then
      echo "WARNING: Open WebUI API setup failed; public/boot publication remains held." >&2
      hold_open_webui_publication
      systemctl stop open-webui.service >/dev/null 2>&1 || true
      return 0
    fi
    if ! publish_openwebui_after_convergence "$OWUI_VERIFY_TOKEN_FILE"; then
      return 0
    fi
    OWUI_SETUP_STATE="applied"
    return 0
  fi

  if [[ "${BC250_ASSUME_YES:-0}" == 1 ]] || ! input_is_interactive; then
    OWUI_SETUP_STATE="skipped"
    hold_open_webui_publication
    echo "Non-interactive install: Open WebUI administrator setup was not attempted; public/boot publication remains held."
    echo "Run later in an interactive terminal:"
    echo "  sudo bc250 install --models-only"
    return 0
  fi

  if yes_no_default_yes "Configure package-owned Open WebUI providers, tasks, document knowledge and model presets now?"; then
    local candidate=""
    candidate="$(owui_token_candidate)"
    if [[ -n "$candidate" ]]; then
      if validate_owui_token_file "$candidate" 2>/dev/null; then
        export BC250_OWUI_TOKEN_FILE="$candidate"
      else
        unset BC250_OWUI_TOKEN_FILE || true
        echo "NOTE: $candidate exists but is not a protected readable Open WebUI API key file; it will not be suggested." >&2
      fi
    fi
    if ! bc250 advanced openwebui init --token-output "$OWUI_VERIFY_TOKEN_FILE"; then
      echo "WARNING: Open WebUI API setup was not completed; public/boot publication remains held." >&2
      echo "Retry with: sudo bc250 install --models-only" >&2
      return 0
    fi
    if ! publish_openwebui_after_convergence "$OWUI_VERIFY_TOKEN_FILE"; then
      echo "Retry with: sudo bc250 install --models-only" >&2
      return 0
    fi
    OWUI_SETUP_STATE="applied"
  else
    OWUI_SETUP_STATE="skipped"
    hold_open_webui_publication
    echo "Skipped. Open WebUI public/boot publication remains held. Run later with: sudo bc250 install --models-only"
  fi
}

maybe_save_default_owui_token() {
  [[ "$OWUI_SETUP_STATE" == "applied" ]] || return 0
  [[ -s "$OWUI_VERIFY_TOKEN_FILE" ]] || return 0
  if [[ -s "$DEFAULT_OWUI_TOKEN_FILE" ]] && validate_owui_token_file "$DEFAULT_OWUI_TOKEN_FILE" 2>/dev/null; then
    return 0
  fi
  if ! input_is_interactive || [[ "${BC250_ASSUME_YES:-0}" == 1 ]]; then
    return 0
  fi
  if ! systemctl is-active --quiet open-webui.service 2>/dev/null; then
    echo "WARNING: Open WebUI is not active; maintenance API-key creation was skipped." >&2
    return 0
  fi
  echo "No protected BC-250 Open WebUI administrator API key is configured."
  if yes_no_default_yes "Create/save one now for maintenance, verification and revalidation?"; then
    if ! bc250 advanced openwebui save-key --token-file "$OWUI_VERIFY_TOKEN_FILE" >/dev/null; then
      echo "WARNING: the maintenance API key was not saved; installation continues without it." >&2
      echo "Retry with a fresh administrator sign-in: sudo bc250 advanced openwebui init --save-default-token" >&2
      echo "For an existing key use: sudo bc250 advanced openwebui save-key --token-file FILE" >&2
      return 0
    fi
    validate_owui_token_file "$DEFAULT_OWUI_TOKEN_FILE"
    echo "Protected BC-250 Open WebUI maintenance API key: CONFIGURED"
  fi
}

print_openwebui_completion_status() {
  case "$OWUI_SETUP_STATE" in
    applied)
      echo "Open WebUI baseline: APPLIED + VERIFIED"
      ;;
    skipped)
      echo "Open WebUI baseline: NOT REQUESTED (run sudo bc250 install --models-only when ready)"
      ;;
    retry-required)
      echo "Open WebUI baseline: RETRY REQUIRED (run sudo bc250 install --models-only)"
      ;;
    *)
      echo "Open WebUI baseline: NOT CHECKED"
      ;;
  esac
}


ensure_optional_ssh_server() {
  local purpose="$1"
  if systemctl cat sshd.service >/dev/null 2>&1; then
    return 0
  fi
  if ! yes_no_default_yes "Install Fedora openssh-server for $purpose?"; then
    echo "$purpose skipped; SSH server is unavailable."
    return 2
  fi
  if ! dnf install -y openssh-server; then
    echo "ERROR: failed to install openssh-server for $purpose." >&2
    return 1
  fi
  if ! systemctl cat sshd.service >/dev/null 2>&1; then
    echo "ERROR: openssh-server was installed but sshd.service is unavailable; $purpose skipped." >&2
    return 1
  fi
}

verify_local_maintenance_setup() {
  local config=/etc/bc250-llm-server/maintenance.env unit mode owner dry_run
  [[ -r "$config" ]] || { echo "ERROR: maintenance configuration is missing or unreadable: $config" >&2; return 1; }
  owner="$(stat -c '%u' "$config" 2>/dev/null || true)"
  mode="$(stat -c '%a' "$config" 2>/dev/null || true)"
  [[ "$owner" == 0 && "$mode" == 600 ]] || {
    echo "ERROR: maintenance configuration must be root-owned mode 0600 (found uid=${owner:-?} mode=${mode:-?})." >&2
    return 1
  }
  bc250 maintenance status >/dev/null
  # Keep in step with maintenance.sh ALL_TIMERS (tests/test_unit_lists_02005.py).
  for unit in owui-backup-config.timer owui-backup-users.timer owui-backup-documents.timer \
      owui-prune.timer owui-warmup.timer bc250-night-shutdown.timer; do
    if systemctl is-enabled --quiet "$unit" 2>/dev/null; then
      systemctl is-active --quiet "$unit" || {
        echo "ERROR: enabled maintenance timer is not active: $unit" >&2
        return 1
      }
    fi
  done
  if systemctl is-enabled --quiet owui-prune.timer 2>/dev/null; then
    dry_run="$(sed -n 's/^DRY_RUN=//p' "$config" | tail -1 | tr -d '\"')"
    [[ "$dry_run" == 1 ]] || {
      echo "ERROR: newly configured upload pruning must remain DRY_RUN=1." >&2
      return 1
    }
  fi
}

verify_pi_companion_setup() {
  id bc250-power-control >/dev/null 2>&1 || { echo "ERROR: Pi power-control account is missing." >&2; return 1; }
  systemctl is-active --quiet sshd.service || { echo "ERROR: sshd is not active after Pi companion setup." >&2; return 1; }
  [[ -r /etc/sudoers.d/bc250-power-control ]] || { echo "ERROR: Pi power-control sudo rule is missing." >&2; return 1; }
  [[ "$(stat -c '%a' /etc/sudoers.d/bc250-power-control 2>/dev/null || true)" == 440 ]] || {
    echo "ERROR: Pi power-control sudo rule must be mode 0440." >&2
    return 1
  }
  command -v visudo >/dev/null 2>&1 && visudo -cf /etc/sudoers.d/bc250-power-control >/dev/null
  bc250 maintenance companion status >/dev/null
}

verify_backup_export_setup() {
  [[ -x /usr/bin/rrsync ]] || { echo "ERROR: /usr/bin/rrsync is unavailable after backup-export setup." >&2; return 1; }
  id bc250-backup-export >/dev/null 2>&1 || { echo "ERROR: backup-export account is missing." >&2; return 1; }
  systemctl is-active --quiet sshd.service || { echo "ERROR: sshd is not active after backup-export setup." >&2; return 1; }
  [[ -d /var/backups/bc250-llm-server/config && -d /var/backups/bc250-llm-server/users ]] || {
    echo "ERROR: backup-export directories are missing." >&2
    return 1
  }
  bc250 maintenance backup-export status >/dev/null
}

step_11_maintenance() {
  heading "11. OPTIONAL LOCAL MAINTENANCE"
  command -v bc250 >/dev/null 2>&1 || {
    echo "Maintenance helper unavailable; skipping optional setup."
    return 0
  }
  if ! input_is_interactive || [[ "${BC250_ASSUME_YES:-0}" == 1 ]]; then
    echo "Non-interactive install: optional local maintenance and Pi/companion setup were not changed."
    echo "Run later with: sudo bc250 maintenance setup"
    echo "                sudo bc250 maintenance companion enable"
    echo "                sudo bc250 maintenance backup-export enable"
    return 0
  fi

  local local_state="NOT CONFIGURED (optional)" companion_state="NOT CONFIGURED (optional)" export_state="NOT CONFIGURED (optional)"
  if [[ -f /etc/bc250-llm-server/maintenance.env ]]; then
    if yes_no "Review or change existing local BC-250 maintenance settings now?"; then
      bc250 maintenance setup
      verify_local_maintenance_setup
      local_state=CONFIGURED
    else
      echo "Existing local maintenance configuration left unchanged."
      local_state=UNCHANGED
    fi
  elif yes_no "Configure local BC-250 maintenance now?"; then
    bc250 maintenance setup
    verify_local_maintenance_setup
    local_state=CONFIGURED
  else
    echo "Local maintenance: NOT REQUESTED"
    local_state="NOT REQUESTED"
  fi

  heading "12. OPTIONAL RASPBERRY PI / COMPANION INTEGRATION"
  if yes_no "Configure Raspberry Pi / companion integration now?"; then
    echo "Restricted Raspberry Pi maintenance access"
    echo "  Prepares a forced-command power-control account and narrow sudo rule."
    echo "  The Pi keeps its private key; Open WebUI/Ollama application ports are not exposed."
    if yes_no_default_yes "Prepare restricted Raspberry Pi maintenance SSH?"; then
      local ssh_rc=0
      ensure_optional_ssh_server "restricted Pi maintenance access" || ssh_rc=$?
      if ((ssh_rc == 0)); then
        bc250 maintenance companion enable
        verify_pi_companion_setup
        companion_state=CONFIGURED
      elif ((ssh_rc == 1)); then
        companion_state=FAILED
      fi
    fi

    echo
    echo "Read-only Raspberry Pi backup export"
    echo "  Lets separate restricted Pi keys pull verified config/users backups only."
    echo "  Local backups continue to work when this remains disabled."
    if yes_no "Prepare read-only Raspberry Pi backup export too?"; then
      if [[ ! -x /usr/bin/rrsync ]]; then
        if yes_no_default_yes "Install Fedora rsync-rrsync for read-only backup export?"; then
          dnf install -y rsync-rrsync
        else
          echo "Backup export skipped; /usr/bin/rrsync is unavailable."
        fi
      fi
      if [[ -x /usr/bin/rrsync ]]; then
        local export_ssh_rc=0
        ensure_optional_ssh_server "read-only backup export" || export_ssh_rc=$?
        if ((export_ssh_rc == 0)); then
          bc250 maintenance backup-export enable
          verify_backup_export_setup
          export_state=CONFIGURED
        elif ((export_ssh_rc == 1)); then
          export_state=FAILED
        fi
      fi
    fi
  else
    if id bc250-power-control >/dev/null 2>&1 && [[ -r /etc/sudoers.d/bc250-power-control ]]; then
      companion_state="UNCHANGED"
      echo "Raspberry Pi / companion integration: UNCHANGED"
    else
      companion_state="NOT REQUESTED"
      echo "Raspberry Pi / companion integration: NOT REQUESTED"
    fi
    if id bc250-backup-export >/dev/null 2>&1; then
      export_state="UNCHANGED"
      echo "Read-only Raspberry Pi backup export: UNCHANGED"
    else
      export_state="NOT REQUESTED"
      echo "Read-only Raspberry Pi backup export: NOT REQUESTED"
    fi
  fi

  echo
  echo "Optional setup verification"
  printf '  Local maintenance: %-9s\n' "$local_state"
  printf '  Pi maintenance:    %-9s\n' "$companion_state"
  printf '  Backup export:     %-9s\n' "$export_state"
  LOCAL_MAINTENANCE_STATE="$local_state"
  COMPANION_STATE="$companion_state"
  BACKUP_EXPORT_STATE="$export_state"
  if [[ "$companion_state" == FAILED || "$export_state" == FAILED ]]; then
    echo "ERROR: selected optional setup did not complete successfully." >&2
    return 1
  fi
}

step_10_verify() {
  heading "10. VERIFY INSTALLATION"
  local verify_status=0 output summary_line warns fails
  if [[ -s "$OWUI_VERIFY_TOKEN_FILE" ]]; then
    output="$(bc250 verify --summary --owui-token-file "$OWUI_VERIFY_TOKEN_FILE" 2>&1)" || verify_status=$?
  else
    output="$(bc250 verify --summary 2>&1)" || verify_status=$?
  fi
  printf '%s
' "$output"
  summary_line="$(grep -E '^Verification: [0-9]+ ok / [0-9]+ warn / [0-9]+ fail' <<< "$output" | tail -1 || true)"
  warns="$(sed -n 's/^Verification: [0-9][0-9]* ok \/ \([0-9][0-9]*\) warn \/ [0-9][0-9]* fail.*/\1/p' <<< "$summary_line")"
  fails="$(sed -n 's/^Verification: [0-9][0-9]* ok \/ [0-9][0-9]* warn \/ \([0-9][0-9]*\) fail.*/\1/p' <<< "$summary_line")"
  if ((verify_status != 0)) || [[ "${fails:-0}" != 0 ]]; then
    CORE_VERIFICATION_STATE="FAIL"
    echo "ERROR: installation verification reported failures; run sudo bc250 verify for the detailed report." >&2
    return 1
  elif [[ "${warns:-0}" != 0 ]]; then
    CORE_VERIFICATION_STATE="WARN — review ${warns} item(s) above"
  else
    CORE_VERIFICATION_STATE="PASS"
  fi
  echo "Detailed diagnostics remain available with: sudo bc250 verify"
}

run_models_only() {
  command -v bc250 >/dev/null 2>&1 || {
    echo "ERROR: bc250 model is unavailable; install the binary RPM first." >&2
    exit 1
  }
  step_6_runtime_topology
  step_7_models
  step_8_application_services
  step_9_open_webui
  maybe_save_default_owui_token
  echo
  echo "Model/runtime reconciliation completed."
  print_openwebui_completion_status
  echo "Transcript: $LOG_FILE"
  [[ "$OWUI_SETUP_STATE" != "retry-required" ]] || return 2
}

print_40cu_completion_status() {
  local indent="${1:-}" manager=bc250-cu-live-manager.service summary routed profile boot_restore
  summary="$("$CU_STATUS" --summary 2>/dev/null || true)"
  routed="$(sed -n 's/^[[:space:]]*Live SPI-routed CUs[[:space:]]*:[[:space:]]*//p' <<< "$summary" | head -1)"
  profile="$(sed -n 's/^[[:space:]]*Saved boot profile[[:space:]]*:[[:space:]]*//p' <<< "$summary" | head -1)"
  [[ -n "$routed" ]] || routed="status unavailable"
  [[ -n "$profile" ]] || profile="NOT CONFIGURED (optional)"

  if systemctl is-enabled --quiet "$manager" 2>/dev/null; then
    boot_restore="ENABLED"
  elif systemctl cat "$manager" >/dev/null 2>&1; then
    boot_restore="DISABLED"
  else
    boot_restore="NOT CONFIGURED"
  fi

  printf '%sLive SPI-routed CUs   : %s\n' "$indent" "$routed"
  printf '%sSaved boot profile    : %s\n' "$indent" "$profile"
  printf '%sBoot restore service  : %s\n' "$indent" "$boot_restore"
}


print_setup_summary() {
  local owui_state="NOT READY" ollama_state="NOT READY" reboot_state="NO" auth_state="NOT CONFIGURED"
  curl -fsS --max-time 3 http://127.0.0.1:3000/api/version >/dev/null 2>&1 && owui_state="BACKEND READY"
  if [[ "$owui_state" == "BACKEND READY" ]] && curl -fsS --max-time 3 http://127.0.0.1:80/api/version >/dev/null 2>&1; then
    owui_state="WEB INTERFACE READY"
  fi
  curl -fsS --max-time 3 http://127.0.0.1:11434/api/version >/dev/null 2>&1 && ollama_state="READY"
  [[ -n "$(pending_kernel || true)" ]] && reboot_state="YES"
  "$MEMORY_PROFILE" status --quiet >/dev/null 2>&1 || reboot_state="YES"
  if command -v needs-restarting >/dev/null 2>&1; then
    if ! needs-restarting -r >/dev/null 2>&1; then reboot_state="YES (package/kernel updates)"; fi
  elif [[ "$reboot_state" == "NO" ]]; then
    reboot_state="NOT CHECKED (needs-restarting unavailable)"
  fi
  if [[ -s "$DEFAULT_OWUI_TOKEN_FILE" ]] && bc250 advanced openwebui status --token-file "$DEFAULT_OWUI_TOKEN_FILE" >/dev/null 2>&1; then auth_state="CONFIGURED"; fi
  echo
  echo "BC-250 SETUP SUMMARY"
  echo
  printf '  Core installation       : COMPLETE
'
  printf '  Core verification       : %s
' "$CORE_VERIFICATION_STATE"
  printf '  Open WebUI service      : %s
' "$owui_state"
  local baseline_state auth_verify_state
  case "$OWUI_SETUP_STATE" in
    applied) baseline_state="APPLIED + VERIFIED"; auth_verify_state="PASS" ;;
    skipped) baseline_state="NOT REQUESTED"; auth_verify_state="NOT RUN" ;;
    retry-required) baseline_state="RETRY REQUIRED"; auth_verify_state="FAIL / RETRY REQUIRED" ;;
    *) baseline_state="NOT CHECKED"; auth_verify_state="NOT RUN" ;;
  esac
  printf '  Open WebUI package baseline : %s
' "$baseline_state"
  printf '  Authenticated verification : %s
' "$auth_verify_state"
  local owui_host
  owui_host="$(hostname -I 2>/dev/null | awk '{print $1}')"
  [[ -n "$owui_host" ]] || owui_host="$(hostname -f 2>/dev/null || hostname 2>/dev/null || true)"
  [[ -n "$owui_host" ]] || owui_host="127.0.0.1"
  if systemctl is-active --quiet nginx.service 2>/dev/null; then
    printf '  Open WebUI URL          : http://%s/\n' "$owui_host"
  else
    printf '  Open WebUI URL          : HELD until package baseline converges\n'
  fi
  printf '  Ollama                  : %s
' "$ollama_state"
  print_40cu_completion_status "  "
  printf '  Reboot required          : %s
' "$reboot_state"
  printf '  Quality revalidation         : NOT RUN
'
  echo
  echo "  Authenticated maintenance:"
  printf '    Open WebUI API key    : %s
' "$auth_state"
  echo
  echo "  Optional features:"
  printf '    Local maintenance     : %s
' "$LOCAL_MAINTENANCE_STATE"
  printf '    Pi / companion        : %s
' "$COMPANION_STATE"
  printf '    Backup export         : %s
' "$BACKUP_EXPORT_STATE"
}

main() {
  parse_arguments "$@"
  require_root
  cleanup_package_python_bytecode
  capture_input_mode
  start_transcript
  trap cleanup_sensitive_runtime EXIT
  [[ -z "$OWUI_TOKEN_FILE" ]] || validate_owui_token_file "$OWUI_TOKEN_FILE"
  if [[ "$INSTALL_MODE" == models ]]; then
    run_models_only
    return
  fi
  show_plan
  step_1_grow_root_filesystem
  step_2_update_fedora
  step_3_install_ollama
  step_4_memory_and_swap
  request_primary_reboot_if_needed
  step_5_check_cu_routing
  step_6_runtime_topology
  step_7_models
  step_8_application_services
  step_9_open_webui
  maybe_save_default_owui_token
  local verify_rc=0
  step_10_verify || verify_rc=$?
  if ((verify_rc == 0)); then
    step_11_maintenance
  else
    echo
    echo "Skipping optional maintenance/companion setup because core verification requires attention."
    LOCAL_MAINTENANCE_STATE="NOT REQUESTED"
    COMPANION_STATE="NOT REQUESTED"
    BACKUP_EXPORT_STATE="NOT REQUESTED"
  fi
  echo
  print_openwebui_completion_status
  print_setup_summary
  echo "Transcript: $LOG_FILE"
  echo
  echo "OVERVIEW"
  echo
  echo "Administration"
  echo "  Open WebUI:     sudo bc250 advanced openwebui status"
  echo "  Models:         sudo bc250 model install"
  echo "  Documents:      bc250 document --help"
  echo "  Maintenance:    sudo bc250 maintenance --help"
  echo "  Documentation:  /usr/share/doc/bc250-llm-server/docs/OPERATIONS.md"
  echo
  echo "Storage & cleanup"
  echo "  sudo bc250 storage --help"
  echo
  completion_emphasis_begin
  echo "NEXT STEPS"
  echo
  echo "System status / validation"
  echo "  Status:              sudo bc250 status"
  echo "  Health:              sudo bc250 health"
  echo "  Verify:              sudo bc250 verify"
  echo "  Quality validation:  sudo bc250 advanced revalidate start"
  echo "  Benchmarking:        bc250 advanced benchmark --help"
  echo
  echo "Setup / repair"
  echo "  Rerun installation:  sudo bc250 install"
  echo
  echo "Models"
  echo "  Install/manage:      sudo bc250 model install"
  echo "  Status:              sudo bc250 model status"
  echo
  echo "Optional improvements"
  echo "  CU routing:          sudo bc250-cu-live-manager"
  completion_emphasis_end
  ((verify_rc == 0)) || return "$verify_rc"
  [[ "$OWUI_SETUP_STATE" != "retry-required" ]] || return 2
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
