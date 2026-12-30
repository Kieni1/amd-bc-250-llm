#!/usr/bin/env bash
# Delete Open WebUI files through its API by age and then total-size ceiling.
set -Eeuo pipefail
umask 0077
OWUI_URL="${OWUI_URL:-http://127.0.0.1:3000}"
OWUI_API_KEY_FILE="${OWUI_API_KEY_FILE:-/var/lib/bc250-llm-server/secrets/openwebui-admin.key}"
MAX_AGE_DAYS="${MAX_AGE_DAYS:-90}"
MAX_TOTAL_GB="${MAX_TOTAL_GB:-20}"
DRY_RUN="${DRY_RUN:-0}"

resolve_owui_api_key() {
  local mode token
  if [[ -L "$OWUI_API_KEY_FILE" ]]; then
    echo "ERROR: Open WebUI token file must not be a symlink: $OWUI_API_KEY_FILE" >&2
    return 1
  fi
  if [[ -f "$OWUI_API_KEY_FILE" ]]; then
    [[ -r "$OWUI_API_KEY_FILE" ]] || {
      echo "ERROR: Open WebUI token file is not readable: $OWUI_API_KEY_FILE" >&2
      return 1
    }
    mode="$(stat -c '%a' "$OWUI_API_KEY_FILE" 2>/dev/null || true)"
    [[ -n "$mode" ]] && (( (8#$mode & 8#077) == 0 )) || {
      echo "ERROR: Open WebUI token file must not be group/world accessible: $OWUI_API_KEY_FILE" >&2
      return 1
    }
    IFS= read -r token < "$OWUI_API_KEY_FILE" || true
  else
    # Compatibility reader for pre-migration maintenance.env files. New setup
    # never writes an inline API key; it uses the package-owned protected file.
    token="${OWUI_API_KEY:-}"
  fi
  [[ -n "$token" && "$token" != REPLACE_WITH_ADMIN_API_KEY && "$token" =~ ^[A-Za-z0-9._~+/=-]+$ ]] || {
    echo "ERROR: Open WebUI maintenance credential is unavailable or malformed." >&2
    echo "Run: sudo bc250 advanced openwebui init --save-default-token" >&2
    return 1
  }
  printf '%s' "$token"
}

OWUI_API_KEY="$(resolve_owui_api_key)" || exit 1

[[ "$MAX_AGE_DAYS" =~ ^[0-9]+$ ]] || { echo "ERROR: MAX_AGE_DAYS must be integer." >&2; exit 1; }
[[ "$MAX_TOTAL_GB" =~ ^[0-9]+$ ]] || { echo "ERROR: MAX_TOTAL_GB must be integer." >&2; exit 1; }
[[ "$DRY_RUN" == 0 || "$DRY_RUN" == 1 ]] || { echo "ERROR: DRY_RUN must be 0 or 1." >&2; exit 1; }
((MAX_AGE_DAYS > 0 || MAX_TOTAL_GB > 0)) || {
  echo "ERROR: MAX_AGE_DAYS and MAX_TOTAL_GB cannot both be disabled (0)." >&2
  exit 1
}

AUTH=(-H "Authorization: Bearer ${OWUI_API_KEY}")
now="$(date +%s)"
max_total_bytes=$(( MAX_TOTAL_GB * 1024 * 1024 * 1024 ))
cutoff=$(( now - MAX_AGE_DAYS * 86400 ))
log(){ printf '%s %s\n' "$(date '+%F %T')" "$*"; }
human_bytes() {
  local bytes="$1"
  if ((bytes < 1024)); then
    printf '%dB' "$bytes"
  elif ((bytes < 1024 * 1024)); then
    printf '%dKiB' "$(((bytes + 1023) / 1024))"
  elif ((bytes < 1024 * 1024 * 1024)); then
    printf '%dMiB' "$(((bytes + 1024 * 1024 - 1) / 1024 / 1024))"
  else
    printf '%dGiB' "$(((bytes + 1024 * 1024 * 1024 - 1) / 1024 / 1024 / 1024))"
  fi
}

tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT
rows_file="$tmpdir/files.tsv"

page=1; fetched=0; expected_total=-1
seen_ids_file="$tmpdir/seen-file-ids"
: > "$seen_ids_file"
while :; do
  json="$tmpdir/page-${page}.json"
  curl --fail --silent --show-error --retry 3 --retry-all-errors \
    --connect-timeout 10 --max-time 60 "${AUTH[@]}" \
    "${OWUI_URL}/api/v1/files/?content=false&page=${page}" > "$json"
  summary="$(python3 - "$json" "$seen_ids_file" <<'PY_PAGE'
import json, sys
from pathlib import Path
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
if isinstance(data, dict):
    items = data.get("items") if isinstance(data.get("items"), list) else data.get("files")
    total = data.get("total", -1)
else:
    items, total = data, -1
if not isinstance(items, list):
    raise SystemExit("API response is not a file list")
try:
    total = int(total)
except (TypeError, ValueError):
    total = -1
seen_path = Path(sys.argv[2])
seen = set(seen_path.read_text(encoding="utf-8").splitlines())
new_ids = []
for item in items:
    if not isinstance(item, dict) or not item.get("id"):
        continue
    file_id = str(item["id"])
    if file_id not in seen:
        seen.add(file_id)
        new_ids.append(file_id)
if new_ids:
    with seen_path.open("a", encoding="utf-8") as handle:
        for file_id in new_ids:
            handle.write(file_id + "\n")
print(len(items), total, len(new_ids))
PY_PAGE
)" || { log "ERROR: invalid Open WebUI file-list JSON; aborting without deletion."; exit 1; }
  read -r page_count page_total new_count <<< "$summary"
  if (( page_total >= 0 )); then
    if (( expected_total < 0 )); then
      expected_total=$page_total
    elif (( page_total != expected_total )); then
      log "ERROR: Open WebUI file total changed while listing; aborting without deletion."
      exit 1
    fi
  fi
  ((page_count > 0)) || break
  fetched=$((fetched + new_count))
  ((expected_total >= 0 && fetched >= expected_total)) && break
  if ((new_count == 0)); then
    if ((expected_total >= 0 && fetched < expected_total)); then
      log "ERROR: Open WebUI pagination stopped making progress before the advertised total; aborting without deletion."
      exit 1
    fi
    break
  fi
  page=$((page + 1))
  ((page <= 10000)) || { log "ERROR: unreasonable Open WebUI pagination depth; aborting."; exit 1; }
done

if ! python3 - "$tmpdir"/page-*.json > "$rows_file" <<'PY_FILES'
import datetime, json, sys

def timestamp(value):
    if value is None: return 0
    if isinstance(value, (int, float)):
        value = float(value)
        if value > 10_000_000_000: value /= 1000
        return int(value)
    try:
        s = str(value).replace("Z", "+00:00")
        return int(datetime.datetime.fromisoformat(s).timestamp())
    except (TypeError, ValueError, OverflowError):
        return 0

def byte_size(value):
    try:
        parsed = int(value)
        return parsed if parsed >= 0 else -1
    except (TypeError, ValueError, OverflowError):
        return -1

rows=[]; seen=set()
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("items") if isinstance(data.get("items"), list) else data.get("files")
    if not isinstance(data, list):
        raise SystemExit("API response is not a file list")
    for f in data:
        if not isinstance(f, dict): continue
        fid=f.get("id")
        if not fid or str(fid) in seen: continue
        seen.add(str(fid))
        ts=timestamp(f.get("created_at"))
        meta=f.get("meta") if isinstance(f.get("meta"), dict) else {}
        size=byte_size(meta.get("size", f.get("size")))
        rows.append((ts, size, str(fid)))
for ts, size, fid in sorted(rows, key=lambda row: (row[0] <= 0, row[0], row[2])):
    print(f"{ts}\t{size}\t{fid}")
PY_FILES
then
  log "ERROR: invalid Open WebUI file-list JSON; aborting without deletion."
  exit 1
fi

mapfile -t rows < "$rows_file"
total=0; unknown_age=0; unknown_size=0
for row in "${rows[@]}"; do
  IFS=$'\t' read -r ts size _ <<< "$row"
  ((ts > 0)) || unknown_age=$((unknown_age+1))
  if ((size >= 0)); then total=$((total+size)); else unknown_size=$((unknown_size+1)); fi
done
age_label="${MAX_AGE_DAYS}d"; ceiling_label="${MAX_TOTAL_GB}GiB"
((MAX_AGE_DAYS > 0)) || age_label=disabled
((MAX_TOTAL_GB > 0)) || ceiling_label=disabled
if [[ "$DRY_RUN" == 1 ]]; then
  log "DRY RUN — no files will be deleted"
fi
log "Files=${#rows[@]} known_total=$(human_bytes "$total") ceiling=${ceiling_label} age=${age_label} dry_run=${DRY_RUN}"
if ((unknown_age > 0 || unknown_size > 0)); then
  log "WARNING: preserving uncertain metadata from automatic pruning (unknown_age=${unknown_age} unknown_size=${unknown_size})."
fi

# MC1: never prune a file referenced by ANY visible Knowledge collection.
# This is deliberately fail-closed if the paginated inventory is unavailable,
# incomplete or changes while scanning. DRY_RUN reads the same (read-only)
# inventory so its plan matches a real run; if the inventory fails there,
# the dry run reports that a real run would abort and plans nothing.
protected_file="$tmpdir/knowledge-file-ids"
knowledge_helper="${BC250_KNOWLEDGE_PRUNE_HELPER:-/usr/libexec/bc250-llm-server/knowledge-prune-refs.py}"
[[ -f "$knowledge_helper" ]] || knowledge_helper="$(dirname -- "$0")/knowledge-prune-refs.py"
if ! OWUI_URL="$OWUI_URL" OWUI_API_KEY="$OWUI_API_KEY" python3 "$knowledge_helper" "$protected_file"; then
  if [[ "$DRY_RUN" == 1 ]]; then
    log "WARNING: Knowledge-linked file safety could not be verified; a real run would abort without deleting. No candidates planned."
    exit 0
  fi
  log "ERROR: Knowledge-linked file safety could not be verified. No remote files deleted."
  exit 1
fi
is_protected() {
  [[ -f "$protected_file" ]] && grep -Fqx -- "$1" "$protected_file"
}
# Linked Knowledge files are outside the upload retention pool entirely.
# They must not drive the size ceiling for ordinary attachments.
protected_count=0
protected_bytes=0
for row in "${rows[@]}"; do
  IFS=$'\t' read -r ts size id <<< "$row"
  if is_protected "$id"; then
    protected_count=$((protected_count+1))
    if ((size >= 0)); then
      protected_bytes=$((protected_bytes+size))
      total=$((total-size))
    fi
  fi
done
log "Knowledge protected=$protected_count excluded=$(human_bytes "$protected_bytes") eligible_known_total=$(human_bytes "$total")"

deleted=0; freed=0; failures=0
delete_one(){
  local ts="$1" size="$2" id="$3" reason="$4" age_label="unknown" size_label="unknown"
  ((ts > 0)) && age_label="$(((now-ts)/86400))d"
  ((size >= 0)) && size_label="$(human_bytes "$size")"
  if [[ "$DRY_RUN" == 1 ]]; then
    log "WOULD delete [$reason] id=$id size=$size_label age=$age_label"
  elif ! curl --fail --silent --show-error --retry 2 --retry-all-errors \
      --connect-timeout 10 --max-time 60 -X DELETE "${AUTH[@]}" \
      "${OWUI_URL}/api/v1/files/${id}" >/dev/null; then
    log "FAILED delete id=$id"
    failures=$((failures+1))
    return 1
  else
    log "deleted [$reason] id=$id size=$size_label"
  fi
  deleted=$((deleted+1))
  if ((size >= 0)); then freed=$((freed+size)); total=$((total-size)); fi
}

remaining=()
for row in "${rows[@]}"; do
  IFS=$'\t' read -r ts size id <<< "$row"
  if (( MAX_AGE_DAYS > 0 && ts > 0 && size >= 0 && ts < cutoff )); then
    if is_protected "$id"; then
      log "PROTECTED Knowledge-linked file id=$id (age); never deleting"
      remaining+=("$row")
    else
      delete_one "$ts" "$size" "$id" "age>${MAX_AGE_DAYS}d" || remaining+=("$row")
    fi
  else
    remaining+=("$row")
  fi
done
if ((MAX_TOTAL_GB > 0)); then
  for row in "${remaining[@]}"; do
    (( total <= max_total_bytes )) && break
    IFS=$'\t' read -r ts size id <<< "$row"
    # Files without a trustworthy age or size are never selected by the
    # storage ceiling. An administrator must review them in Open WebUI.
    ((ts > 0 && size >= 0)) || continue
    if is_protected "$id"; then
      log "PROTECTED Knowledge-linked file id=$id (size); never deleting"
      continue
    fi
    delete_one "$ts" "$size" "$id" "size-ceiling" || true
  done
  if ((total > max_total_bytes)); then
    log "WARNING: known upload total remains above the ceiling; review preserved uncertain files in Open WebUI."
  fi
fi

if [[ "$DRY_RUN" == 1 ]]; then
  log "Done. actual_deleted=0 planned_candidates=$deleted actual_freed=0B planned_freed=$(human_bytes "$freed") remaining_simulated=$(human_bytes "$total") failures=$failures"
else
  log "Done. deleted=$deleted freed=$(human_bytes "$freed") remaining=$(human_bytes "$total") failures=$failures"
fi
(( failures == 0 ))
