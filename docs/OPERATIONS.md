# Operations and maintenance

> **0.21.0-1** updates Open WebUI to 0.14.3 and Tika to 4.3.0-full. Preserve the stopped-state database rollback snapshot and protected secrets. After Ollama 0.40.26 convergence, verify the lanes and model registrations. Users manage their own credentials during development. There is no additional escrow service.


This is the canonical operator reference for day-to-day administration. It combines the public command reference, maintenance procedures and the companion interface contract.

## Command reference

`bc250 COMMAND [ARGUMENTS...]` is the canonical appliance interface. Greenfield releases do not install per-command `bc250-*` compatibility aliases. Two deliberate CU commands remain standalone because they wrap the upstream live-routing tool.

### Public interface

| Command | Purpose |
|---|---|
| `bc250` | Canonical appliance dispatcher |
| `bc250 install` | Apply/resume appliance setup |
| `bc250 status` | Concise read-only appliance status; `--json` is machine-readable |
| `bc250 version` | Exact installed package/runtime identity; `--json` is machine-readable |
| `bc250 health` | Read-only appliance health diagnostics; `--json` is machine-readable |
| `bc250 verify` | Detailed local verification |
| `bc250 support-bundle` | Redacted support evidence archive |
| `bc250 storage` | Report/dedupe/prune package-owned storage |
| `bc250 reset` | Confirmed greenfield appliance reset |
| `bc250 model` | Model catalog and lifecycle |
| `bc250 document` | Managed document corpus lifecycle and knowledge synchronization |
| `bc250 ocr` | Experimental office OCR helper |
| `bc250 advanced` | Advanced/specialist and qualification command namespace |
| `bc250 advanced openwebui` | Initialize/apply/check package-owned Open WebUI state |
| `bc250 advanced ollama-profile` | Main Ollama runtime profile |
| `bc250 maintenance` | Backups, safe power/WOL and optional companion integration |
| `bc250 advanced benchmark` | Explicit model and appliance benchmarks |
| `bc250 advanced revalidate` | Whole-appliance qualification harness |
| `bc250 advanced qualification` | Capture, inventory, or conservatively prune package-owned qualification evidence |
| `bc250 advanced resilience` | Run/resume bounded resilience lanes 20–26 |
| `bc250 advanced agent` | Agent model management plus explicit exclusive-lane topology controls |
| `bc250 advanced code run`, `bc250 advanced code commit`, `bc250 advanced code review` | Optional coding-agent workflows |
| `bc250 advanced mtp compare`, `bc250 advanced mtp prepare`, `bc250 advanced mtp run` | Optional MTP workflows |
| `bc250-cu-live-manager` | Interactive live WGP/CU configuration |
| `bc250-40cu status` | Compact CU routing verification |
| `bc250 advanced benchmark parity` | Detailed model-run diagnostic |

Use `bc250 --help` for the grouped command list. Commands that modify host or service-owned data normally require `sudo`.

### Common operator workflows

For normal office operation, prefer the smallest supported command that answers the question:

```bash
# "Is the appliance okay?"
sudo bc250 status
sudo bc250 health
sudo bc250 verify

# "What package/runtime am I actually running?"
bc250 version

# "Are maintenance/backups configured?"
sudo bc250 maintenance status

# "What model state is installed?"
sudo bc250 model status production --compact

# "What managed document state is active?"
sudo bc250 document status
```

Do not start full qualification, Agent mode, MTP, OCR or destructive storage/reset operations merely as a routine health check. Those commands exist for explicit development, recovery or specialist work and can intentionally mutate runtime state.

### Qualification evidence inventory

Use `bc250 advanced qualification list [--json]` to inventory package-gate and resilience
evidence. `bc250 advanced qualification clean` is dry-run by default and selects only old terminal
evidence while retaining the newest records per class; add
`--apply` only after reviewing the exact paths. Symlinked or out-of-root paths are
refused.


### Guided installer

Repository bootstrap:

```bash
sudo ./install [RPM-FILE-OR-DIRECTORY]
```

The bootstrap does only two things: local RPM install/update, then
`exec bc250 install`. Fedora update policy belongs to the packaged installer. The RPM itself does not run the appliance installer
from `%post`.

Packaged orchestrator:

```bash
sudo bc250 install
sudo bc250 install --models-only
sudo bc250 install --owui-token-file FILE
```

For an RPM upgrade with an existing Open WebUI database, RPM `%pre` unconditionally requests OWUI stop, proves `ActiveState=inactive`, and holds its boot drop-in before the new Quadlet can restart. `bc250 install` is the supported continuation: it verifies the stopped-state rollback snapshot before re-enabling/starting the new image. See `OPERATIONS.md` for restore steps. Migration naming uses only proven runtime-version evidence; an old-package runtime pin is retained as a diagnostic hint but cannot suppress a snapshot or claim that the database has already run under that version.

Normal mode prints a setup plan covering root growth, Fedora/package/Ollama,
TTM/swap, 40-CU, storage headroom, models, Open WebUI and reboot state; it applies
only pending work where practical and
combines kernel update plus TTM configuration before the primary reboot. After
that reboot CU routing remains an explicit operator step through the live manager. The base
Open WebUI Quadlet is intentionally dormant across the primary reboot; after
all active role base models plus task/Jina defaults are reconciled, the installer adds
its small `[Install]` drop-in,
reloads systemd and starts Open WebUI. CU routing does not require a package-managed reboot; configure it separately with the live manager after the core appliance is ready.

The installer ensures every base model required by active package-owned Open WebUI
roles, plus the task and embedding defaults, without printing the full catalog. Agent models are
optional add-ons and are not downloaded by baseline reconciliation. Fully unchanged required models are summarized
by category; downloads or repairs remain verbose. Model management temporarily enters exclusive
Agent mode when explicitly managing an Agent add-on and restores normal mode afterward. It then presents
one indexed compact overview across production/experiment/task/agent/embedding entries and standalone
MTP candidates. Fully current Ollama rows collapse to `[CURRENT]`, the intentionally inactive agent
lane is shown as deferred without waiting on that stopped Ollama instance, and MTP rows use standalone
source state such as `[FETCHED, VERIFIED]` / `[NOT FETCHED]`. An explicit MTP ID/index/range selection
prepares and verifies the download-only GGUF; it does not register Ollama or start llama.cpp. Broad
`recommended`, `production` and `all` selections exclude MTP, as do generic combined `apply all` /
`refresh all`. The optional prompt explicitly says **review, reconcile, or install** because already-installed
optional models may need a package-owned registration/Modelfile update after an RPM upgrade; verified
model data is reused wherever possible. Use global indexes, ranges, exact names, `recommended`, `production` or `all`; Enter
skips optional extras only. `bc250 advanced mtp prepare ID` remains the direct specialist path.
For non-TTY runs use `BC250_MODEL_SELECTION`. The original stdin mode is retained
across transcript PTY creation, so unattended runs never become interactive by
accident. `BC250_HF_ANONYMOUS=1` forces anonymous Hugging Face downloads. The model manager
asks for an optional Hugging Face token only when a download is actually needed;
a no-op update with current model sources does not ask for one.
`BC250_UPDATE_OLLAMA=1` explicitly reinstalls the package-qualified Ollama payload. The completion summary separates
core installation/verification from package-owned Open WebUI state and reports the latter as
`APPLIED + VERIFIED`, `SKIPPED`, or `RETRY REQUIRED`; a nonfatal Open WebUI setup problem is no
longer hidden behind an unconditional whole-install success message. Completion then prints a plain
`OVERVIEW` followed by an amber `NEXT STEPS` block for CU routing, model reconciliation and validation.

### Models

The model manager deliberately separates read-only discovery/state inspection from
mutating lifecycle operations:

```bash
bc250 model list [--include-disabled] [--source PATH] [--modelfile-dir PATH]
sudo bc250 model status [CATEGORY] [SELECTION] [--online] [--verbose|--compact]
bc250 model path CATEGORY ID
bc250 model inspect ID [--category CATEGORY] [--json]
sudo bc250 model inspect ID [--category CATEGORY] --effective [--json]

sudo bc250 model apply CATEGORY [SELECTION] [OPTIONS]
sudo bc250 model refresh CATEGORY [SELECTION] [OPTIONS]
sudo bc250 model unregister CATEGORY [SELECTION] [--host HOST[:PORT]] [--destination PATH] [--yes]
sudo bc250 model remove CATEGORY [SELECTION] [--host HOST[:PORT]] [--destination PATH] [--yes]
sudo bc250 model purge-retired [--yes]
```

Lifecycle categories are `production`, `experiments`, `task`, `agentic`, `embedding`, `mtp`
and `all`. Ordinary `bc250 model list` uses the combined `all` view; specialist Agent/MTP list views
are exposed through `bc250 advanced`. Legacy aliases are intentionally not accepted. Selections accept a full
model name, displayed global catalog index, comma list, range such as `0,2-4`,
`recommended`, `production`, or `all`. Prefer full names in long-lived automation.

#### Discovery and state

`list` is catalog-only and does not require `sudo`. Ordinary display defaults to the combined
`all` catalog and shows stable global indexes without probing protected GGUF/state or Ollama
registration state. Specialist agent/MTP filtered views live under `bc250 advanced`; the shared
manager still accepts category filters internally so those workflows do not duplicate catalog code.
Add `--include-disabled` only when deliberately inspecting disabled opt-in MTP definitions.

`inspect MODEL --json` is the authoritative consolidated package metadata view: source policy,
provider/ownership, lane, intrinsic capabilities and BC-250 qualification stay distinct from
Modelfile runtime parameters and product-role request policy. Add `--effective` with `sudo` to
include protected source/registration state plus parameters parsed from the rendered runtime
Modelfile. Pretty text is operator-facing; JSON is the machine-readable contract.

`status` is the read-only runtime inspector and normally runs with `sudo` because
manager-owned GGUF/state trees are protected. It evaluates the same state contract that
`apply` consumes: source presence and checksum/provenance validity, whether the selected
definition differs from the rendered runtime Modelfile, registration state on the
category-owned Ollama lane, and the recommended next action. When upstream state has not
been checked, normal output points to `--online`. `--verbose` adds source repository,
revision, verified local SHA-256 when available, and resolved paths. `--compact` uses the
same inspection contract but keeps healthy interactive views short: ordinary fully-current
entries render as `[CURRENT]`, inactive agent entries render as deferred, and non-current
entries keep the detailed source/Modelfile/registration reason. Local registration probes are
bounded; the known-inactive agent lane is skipped during normal status-all inspection.
`--online` checks catalog-policy `tracking` sources such as `latest` or `main` without downloading or
modifying the local model. `pinned` policy is reported as pinned rather than mislabelled as needing an update.
When normal mode is active, the agent API is intentionally stopped; full
`status agentic MODEL` therefore may show registration as unavailable/UNKNOWN. Read-only status
does not switch runtime modes merely to inspect it.

`path` is the narrow machine-readable resolver used by package tooling. It prints the
resolved source path and MTP context/draft metadata for one exact model and is not a
lifecycle action.

#### Lifecycle operations

`apply` means **make the selected model match the current catalog definition**. `all` has
two different positions by design: the category `all` means the combined catalog, while the
selection `all` means every eligible entry. Therefore `sudo bc250 model apply all` displays
the combined catalog and prompts, while `sudo bc250 model apply all all` explicitly selects
every eligible non-MTP model.

For routine interactive model management, use `sudo bc250 model install`; it shows the
combined non-MTP catalog with current state, accepts model numbers, ranges, or groups, and
pressing Enter cancels with no changes.

It reuses
a verified existing GGUF when source identity and recorded state still match, repairs
Modelfile/registration drift without an unnecessary download, and downloads only when the
source is missing or invalid. Agentic selections temporarily enter exclusive agent mode
and restore normal mode afterward.

`refresh` is the explicit source-update/reinstall operation. It deliberately refetches
source bytes and then performs the same reconciliation as `apply`. Use it when
`status --online` reports a changed moving source or when you intentionally want to
replace otherwise valid cached bytes. For package `tracking` sources, refresh accepts the current upstream
bytes and records their calculated SHA-256 in local state; `pinned` sources enforce the catalog digest.
It is not an automatic side effect of `apply`.

`unregister` removes the Ollama registration and rendered runtime Modelfile while
retaining manager-owned GGUF plus `.bc250.json` provenance/state where those exist. It is
the correct operation when you want to free the Ollama registration/store reference but
retain verified source for a later fast `apply`. Remote OCR sources are Ollama-managed and
therefore have no separate package-local GGUF/state pair to retain.

`remove` removes the registration/runtime Modelfile and then manager-owned GGUF/state. Use
`bc250 model remove CATEGORY MODEL --explain` for a read-only provider-aware plan showing registration,
source and state ownership before mutation; it does not require root. Actual removal uses Ollama's supported
`rm` path for registrations and verifies post-state. For Ollama-managed HF/provider assets, BC-250 may remove
its friendly/stale provider registration but never unlinks files inside Ollama's shared blob store by pathname;
shared-layer reclamation remains Ollama-owned. A failed or unverifiable registration removal leaves
manager-owned local source intact and returns failure. Destructive commands preview their effects and require
confirmation unless `--yes` is supplied; an omitted selection never silently turns into destructive `all`.
If a model was applied with `--host` or `--destination`, pass the same override to `unregister`/`remove`.

`purge-retired` is separate from ordinary removal. It targets only models named in the
package retirement catalog, previews canonical identity/registration/source state, and
fails closed on unavailable or misplaced registration state. It never selects arbitrary
unmanaged operator models.
Retired/non-user-visible native registrations are lifecycle residue, not active Open WebUI
base-model desired state. They remain hidden from ordinary users and can be reported or removed
through the model lifecycle without making an otherwise converged Open WebUI baseline appear
misconfigured.

#### Apply / refresh options

Common options for `apply` and `refresh`:

- `--quiet`: suppress repeated catalog/topology-transition chatter for scripts;
- `--revision REVISION`: one-model source revision override;
- `--sha256 DIGEST`: require an exact downloaded-file checksum;
- `--host HOST[:PORT]`: override the target Ollama API;
- `--destination PATH`: override the manager-owned GGUF root;
- `--min-free-bytes BYTES`: require free space before downloading;
- `--token-file PATH`: read a Hugging Face token from a non-empty regular file that is not group/world accessible (normally mode `0600`);
- `--include-disabled`: allow disabled MTP entries to be selected for an explicit `mtp` category operation; combined `apply all` / `refresh all` never include MTP;
- `--modelfile-dir PATH`: add a Modelfile search directory; the installed operator overlay
  `/etc/bc250-llm-server/models.d/` rejects visible regular files without a `.Modelfile` suffix
  so typos cannot disappear silently; the error lists offending operator-owned files and tells
  the operator to move/rename/remove them before rerunning `sudo bc250 install`;
- `--source PATH`: use another MTP TOML catalog.

Remote experimental `hf.co/...` definitions do not accept local-GGUF revision/checksum/
destination overrides because Ollama owns their model/projector blobs. Hugging Face
authentication is requested only when a manager download actually needs it.

#### MTP lifecycle

MTP entries are download-only inputs for a standalone opt-in llama.cpp runtime and remain outside
generic combined convergence. The interactive installer displays them in the same global indexed
catalog as Ollama models. An explicit MTP ID/index/range selection there prepares/verifies the GGUF;
broad `recommended`, `production` and `all` groups do not select MTP. Combined `apply all` / `refresh
all` also never select MTP even when `--include-disabled` is supplied. Use the installer explicitly,
the `mtp` category, or the specialist helper to prepare one:

```bash
bc250 advanced mtp list
sudo bc250 advanced mtp prepare qwen3.5-9b-mtp
sudo bc250 model status mtp qwen3.5-9b-mtp --include-disabled --verbose
LLAMACPP=/opt/llama.cpp/build/bin/llama-server bc250 advanced mtp compare qwen3.5-9b-mtp
```

`bc250 advanced mtp run` drains resident Ollama models before launching standalone llama.cpp. Direct operator
runs restore the exact pre-run residency set when llama.cpp exits; `bc250 advanced mtp compare` uses the
qualification `drain-only` policy and intentionally leaves Ollama cold after evidence capture.

Running `sudo bc250 advanced mtp prepare` without a selection shows the disabled experiment entries
and prompts for one. It maps to `bc250 model apply mtp --include-disabled`; the explicit
helper is therefore safe to use without editing `/etc/bc250-llm-server/mtp-models.toml`.
`refresh mtp ... --include-disabled` deliberately re-fetches source bytes. MTP has no
Ollama registration, so `unregister mtp` is invalid; `remove mtp ID` removes only the
manager-owned source/state after confirmation.

Keep `enabled = false` for candidates that should remain hidden from ordinary combined status
views. `bc250 model install` deliberately includes those opt-in entries so an operator can see and
explicitly choose them; ordinary combined status still requires `--include-disabled` to expose them.
The combined mutation path excludes the MTP category regardless of that flag; setting an entry true
is an operator visibility policy choice, not a qualification or promotion signal.

The manager records schema-4 source/model/category identity plus `source_policy`, `configured_ref`, `resolved_revision` when known, acquired SHA-256 and file stat metadata. Schema 1/2/3 state remains readable and is upgraded during reconciliation. Unchanged stat metadata can use the validated fast path; changed or legacy identity still forces a full checksum before reuse. Repository and GGUF filename always have to match. `pinned` sources additionally require the configured revision/digest; `tracking` sources deliberately keep a valid recorded artifact across configured-ref migration until explicit `refresh`, preventing ordinary installer/apply convergence from silently advancing upstream bytes.

### Managed Documents lifecycle

```bash
sudo bc250 document init public COLLECTION
sudo bc250 document prepare-batch public COLLECTION --dry-run
sudo bc250 document prepare-batch public COLLECTION
sudo bc250 document review public COLLECTION
sudo bc250 document validate public COLLECTION --include-working
sudo bc250 document activate public COLLECTION --all-ready
sudo bc250 document status
sudo bc250 document status public COLLECTION --knowledge [--token-file FILE]
sudo bc250 document ingest [--token-file FILE] [--prune] [--url URL --allow-remote [--allow-confidential-remote]]
```

The default root is `/srv/bc250-documents`. Each collection has `inbox/german`, `inbox/french`,
`inbox/bilingual`, `sources`, `working`, `active` and `superseded`. Agent-assisted batch preparation is
local-only and stops at `working/`; reviewed Markdown must be explicitly activated before ingestion. Text-native PDF and DOCX sources share the same provenance/review contract. Native agent thinking is separated from final Markdown through Ollama `/api/chat`; truncated, empty, fenced or reasoning-contaminated final content is rejected. Larger text-native sources are normalized in bounded chunks, with one no-thinking retry for a chunk that exhausts the Agent generation budget. Multi-chunk output carries a deterministic per-chunk identity during normalization; missing identity, duplicate normalized chunks, or dropped critical legal/numeric/source identifiers in a single-language chunk make the whole preparation non-publishable. The source remains in `inbox/`, no partial working draft is created, and normal Ollama topology is restored even when failure occurs immediately after Agent entry or during normalization. Bilingual normalization still requires the documented human fidelity review because language-specific token ownership cannot be inferred safely. Scanned PDFs remain deferred to the OCR preprocessing workflow.

Keep the private corpus-root `.bc250_sync.json` with the corresponding corpus backup.
Use the same operator for ingestion and status. An interrupted replacement can leave
two remote copies. Retry normal ingestion with unchanged inputs. It verifies
journaled pairs before cleanup. Compare IDs and checksums before any manual
removal. For an existing corpus without a ledger, use `ingest --adopt-reindexed`
only after confirming a reindex under the current settings. Restore the exact
uploaded revision before adoption and finish pending uploads before new edits.
Check Knowledge for obsolete remote copies from earlier releases. See
[RAG recovery](RAG.md#6-markdown-metadata-validation-and-ingestion) for details.
Only use `--prune` when every remote-only file in scope can be removed.

Interactive `document review` requires either an effective date or an edition/version before a draft can become ready. The final per-draft lines are `RESULT=READY|REVIEW_REQUIRED` and `READY_TO_ACTIVATE=YES|NO`; exit status 0 means the interactive review completed successfully, not that the draft was approved. Automation must assert the resulting lifecycle state rather than command rc alone.

`status` presents concise corpus health; `--verbose` adds source/fidelity/inbox detail and `--knowledge` performs a read-only Open WebUI Knowledge diff without uploading or pruning content. `validate` checks provenance, review state, document identity, active revision conflicts and obvious native-reasoning marker contamination. `ingest` sends
only `active/*.md` through the existing incremental Open WebUI knowledge API. The API key is never packaged;
`--token-file` must be a non-empty private regular file and must not be a symlink. Ingestion is loopback-only by default. `--allow-remote` is required for a non-loopback Open WebUI endpoint; when the corpus contains a confidential collection with an active lane, remote ingest additionally requires `--allow-confidential-remote`, including for an empty lane that may be pruned. These overrides mean API credentials, document content and knowledge metadata leave the appliance. Use `--prune` only when stale remote documents should be removed. The former compatibility interface is removed; new and existing corpora use the product lifecycle above.

### Experimental OCR

```bash
bc250 ocr list
sudo bc250 ocr status glm|ovis
sudo bc250 ocr install glm|ovis
bc250 ocr show glm|ovis
bc250 ocr test glm|ovis IMAGE
```

OCR models stay in the normal `experiments` category and main Ollama instance;
there is no OCR daemon or separate model store. The package benchmark recognizes GLM-OCR, OvisOCR2 and
MiniCPM-V from catalog capability metadata; MiniCPM's text+image/OCR declaration also drives testing OWUI
vision exposure without enabling unrelated built-in tools. GLM/Ovis use remote `hf.co/...`
imports so Ollama can manage the required vision projector; unlike text-only
models, their source files therefore live in the Ollama blob store rather than
`/var/lib/bc250-llm-server/gguf/`. The helper tests one image and
prints extracted text/Markdown for comparison. GLM is the measured fidelity
leader and OvisOCR2 remains the faster structured-document alternative. Test DE/FR/EN
letters, invoices, forms and table-heavy scans before using OCR output for RAG.

The RPM statically owns `ollama.service` on `11434`, `ollama-task.service` on `11435`,
`ollama-embedding.service` on `11437` and exclusive `ollama-agent.service` on
`11436`. Normal mode requires main + task + embedding. `bc250 model` switches
modes automatically for package-managed agent registration and restores normal
mode afterwards; `bc250 advanced agent enter|leave` is the explicit runtime switch.
Each lane keeps its own model store. Revision/checksum overrides still require
one selected model.

See [`../MODELS.md`](../MODELS.md) for model roles/swapping and
[`../models/README.md`](../models/README.md) for the detailed Modelfile contract.


### Storage

```bash
sudo bc250 storage status
sudo bc250 storage dedupe [--yes]
sudo bc250 storage prune-sources [--yes]
```

Detailed `status` accounting requires elevated access to the protected model
stores; an unprivileged invocation reports that accounting as unavailable rather
than returning false zeroes. Privileged status distinguishes verified pairs whose
dedupe state is recorded from legacy/unrecorded live pairs without claiming the latter
are physically undeduplicated. Unreferenced source-hash Ollama blobs are reported
separately and excluded from dedupe targets; normal Ollama startup pruning is expected
to remove those transient imports. `dedupe` requires XFS with `reflink=1`; it verifies
manager state/source hashes and uses kernel-verified 16 MiB `FIDEDUPERANGE` sharing
while retaining both paths. Successful pairs are recorded in schema-4 sidecars and
unchanged recorded pairs are skipped on later runs. Normal interactive use requires
typing `DEDUPLICATE`; `--yes` is for deliberate automation. Compare `df` before
and after because `du` may still account a shared extent to both logical files.

`prune-sources` is a separate, destructive alternative: it hashes both source and
registered Ollama blob before removing an offline manager-owned GGUF/state pair,
never MTP download-only sources.

### Runtime profiles

Memory/TTM and swap safety profiles are package-owned implementation details reconciled by `bc250 install`. Operators normally inspect their effects with:

```bash
sudo bc250 status
sudo bc250 verify
free -h
swapon --show
```

The package defaults to 2 GiB zram plus a 16 GiB disk swap safety margin. `bc250 verify`
checks the active swap set, so an initialized `/dev/zramN` that is absent from `swapon --show`
is reported as not active swap. Verification also parses the actual failed-systemd-unit rows
rather than treating the command exit code as proof that no units failed. Package-managed disk-swap
resize/removal is fail-closed: if active-swap state cannot be read or an active swap file cannot be
deactivated, the helper refuses to unlink or replace its backing file. The main Ollama runtime remains explicitly selectable:

```bash
bc250 advanced ollama-profile status
sudo bc250 advanced ollama-profile balanced
sudo bc250 advanced ollama-profile reset
```

### CU routing

Normal setup and verification deliberately use only two operator commands:

```bash
sudo bc250-cu-live-manager
sudo bc250-40cu status
```

The live manager owns board-specific WGP selection, saved masks and boot restore. The
`bc250-40cu` wrapper intentionally exposes only `status`; live SPI-routed CU count is
diagnostic and are not the live-routing authority. The package no longer builds or
installs a replacement AMDGPU module.

See [`HARDWARE.md`](HARDWARE.md) before changing GPU routing.

### Verification and monitoring

```bash
sudo bc250 status
sudo bc250 status --json
sudo bc250 health
sudo bc250 health --json
sudo bc250 support-bundle
sudo bc250 verify
sudo bc250 verify --summary
sudo bc250 verify --owui-token-file FILE
sudo bc250 advanced openwebui status --verbose --owui-token-file FILE
RUN_MODEL_TESTS=1 sudo bc250 verify
sudo bc250 advanced benchmark parity --no-load
MODEL=MODEL_NAME LOAD_SECONDS=120 NUM_PREDICT=2000 sudo bc250 advanced benchmark parity
sensors
bc250 advanced benchmark generation
sudo bc250 advanced revalidate start
sudo bc250 advanced revalidate start --output-dir /path/to/existing/export-dir
sudo bc250 advanced revalidate start --skip-owui
sudo bc250 advanced revalidate status
sudo bc250 advanced revalidate status --raw  # machine-readable key=value state
sudo bc250 advanced revalidate abort
sudo bc250 advanced revalidate cleanup
sudo bc250 advanced qualification capture --candidate-rpm /path/to/candidate.rpm --token-file FILE
sudo bc250 advanced resilience status --campaign-dir /var/lib/bc250-llm-server/resilience/campaign-...
```

`sudo bc250 status --json` emits schema `bc250.status.v4` with installed package, kernel,
service topology, runtime identity, memory/swap/PSI, failed-unit and restart-diagnostic
state. `bc250 health` layers read-only PASS/WARN/FAIL diagnostics over that state,
including `rpm -V`, runtime topology, runtime identity, memory headroom and
exact running-kernel `kernel-devel` availability; run it with `sudo` to include
the full package verifier.

`bc250 status` derives `normal`, `degraded`, `stopped` and exclusive `agent` topology from the same
classifier used by `bc250 advanced agent topology`; a concise `Overall` / `Runtime mode` summary appears
near the top. It does not call a machine "normal" merely because the agent unit is inactive.
Unexpected degraded normal topology also prints the supported convergence command
`sudo bc250 advanced agent normal` so the status output is directly actionable.
If the optional reboot diagnostic helper is absent, the reboot recommendation is reported as
`not checked` rather than as uncertain appliance health. `bc250 status` also distinguishes an active
Open WebUI systemd unit from HTTP application readiness, queries the active Ollama lane's
`/api/version` endpoint rather than inferring the server version from CLI output, and reports current
`/api/ps` residency per Ollama lane so memory-sensitive investigations can see what is actually loaded.

`sudo bc250 support-bundle` creates a mode-0600 timestamped archive in the invoking
operator's current working directory by default. `--output-dir DIR` selects another existing
directory without changing that directory's owner or mode. The archive is owned by the invoking
operator so it can be copied off the appliance without another sudo step. It reuses existing status, verifier,
maintenance, topology and CU commands, adds bounded resource/failure evidence, and writes
`manifest.json` plus `SHA256SUMS.txt`. Individual command captures are bounded by
`BC250_SUPPORT_CAPTURE_TIMEOUT` (20 seconds by default) and record `TIMEOUT` distinctly. Endpoint
captures are published as `.json` only after JSON parsing succeeds; unavailable or invalid endpoints are
recorded as sibling `.error.txt` diagnostics instead. Before reporting success the command validates every
published JSON payload, validates the checksum set, creates the archive, reopens it, validates the archived
checksum set again and reparses the archived JSON payloads. Completion output states those checks
explicitly rather than using the broader `self-verified` wording. It intentionally excludes OWUI credentials, prompts, chat content,
uploaded document contents, database rows, identity SQL and backup contents. Use `--output-dir DIR`
when the archive should be written elsewhere.

`bc250 advanced revalidate` harness v4.9 is the root-only systemd-backed package
qualification workflow. A full
`sudo bc250 advanced revalidate start --owui-token-file FILE` follows a compact six-phase
dashboard. Use `--skip-owui` only for an explicitly partial Open WebUI coverage
run. The token file must be a protected readable regular file and is authenticated
before run state is created. The worker remains systemd-owned; Ctrl-C detaches and
`--detach` returns immediately. The dashboard reports stage elapsed time, worker
state and the age of the last real progress event rather than treating a periodic
heartbeat as progress. Run completion is independent from coverage: if all required
phases finish normally, the run is `completed` even when the optional Agent is not
installed and coverage is PARTIAL.
Harness v4.9 also surfaces non-failing observations under a separate `Diagnostics`
section. This includes non-severe context truncation, a MemAvailable minimum below the
512 MiB tight-headroom diagnostic threshold while still above the unchanged 128 MiB hard
floor, and accepted use cases that reach their generation output budget. These diagnostics
do not weaken or replace the existing infrastructure/quality gates. Intermediate successful phases use lighter
checkpoints while high-value topology/restoration boundaries retain full snapshots.

Revalidation tests only promoted package defaults. Configuration-decision work
(`num_batch`, embedding batch, chunk-min, `RETRIEVAL_SYSTEM_CONTEXT`, thinking-policy,
keepalive, kernel/governor and experimental-model A/B) belongs to explicit
benchmark/diagnostic commands. The preflight also requires a parseable live SPI/WGP
routing table with no unexpected `D!` cells. If a saved `BC250_WGP_MASKS` profile is
configured, the four live SPI row masks must match it exactly; no saved profile is a valid
optional state. Intentionally unselected `--` cells are not faults, and health does not
hard-code `40/40`.

Benchmark quality exit `3` is recorded and nonfatal. Other benchmark/helper errors
are infrastructure failures and enter the single top-level restoration/finalization
path. Authenticated packaged Open WebUI qualification accepts
`--owui-token-file FILE` and now exercises both the production DE↔FR role/filter path
and the packaged RAG path. The direct translation stage pins the promoted 2048-token
budget; the Open WebUI stage sends source text through the real production role IDs rather
than rebuilding the Filter contract in the harness. Final bundles remain under
`/var/lib/bc250-llm-server/revalidation/results/` as protected canonical history. A second
mode-0600 operator export is written to the invoking working directory by default, or to the existing
directory selected with `--output-dir`; the export is owned by the invoking operator. Each bundle includes
a small `manifest.json` and `SHA256SUMS.txt` covering its evidence files. Endpoint captures publish a
`*.json` file only after JSON validation; failed/non-JSON captures use a sibling `.error.txt`. Expected nonzero raw
`systemctl status` results are annotated when the agent lane is intentionally inactive in
normal mode. Completed work remains inspectable until `cleanup` or a later `start`.

`bc250 advanced revalidate status` is human-readable by default and reports the exact installed package NEVRA
separately from the target source version and harness identity. It separates the installed
harness/worker state from the recorded last-run result; `--raw` preserves the
key/value form for scripts. `abort` requests termination of the current systemd-owned
run through the harness recovery/finalization path; `cleanup` removes completed work
state after its result bundle is no longer needed. Neither command is a substitute
for ordinary service stop/start management. `bc250 status` is a short overview including CPU
topology/power-state exposure, RAM, memory pressure, zram, disk swap, swappiness
and appliance storage. `bc250 verify` is the detailed pass/fail check and accepts
`--owui-token-file FILE` for the authenticated package-owned Open WebUI drift check.
Verifier totals report `ok / warn / fail / skipped`; optional/unavailable checks are never counted
as passes or failures, and their individual `[SKIP]` line explains why they did not run.
The detailed verifier also checks that every active package-owned Open WebUI role has its
base model registered on the main Ollama lane. `watch -n 1 sensors` can refresh
second by default; use `--once` only when a single sample is useful. Verification includes kernel/module alignment, CU state, Ollama version,
internal Ollama listener/firewall policy, service health and recent Vulkan/AMDGPU failure patterns. a remote `curl -f http://SERVER_IP/` check
runs on a client; `HTTP_PORT` changes its expected web port.

Every benchmark invocation writes one isolated result directory containing canonical
`results.jsonl`, `summary.json`, `summary.txt`, `meta.json` and copied deterministic
fixtures. Categories with a useful table also write `results.csv`. Existing non-empty
output directories are rejected; use `--output-dir DIR` to select a path.

Canonical public benchmark commands are explicit; there is no commandless generation
default and no legacy alias layer:

```bash
bc250 advanced benchmark generation --profile compare MODEL...
bc250 advanced benchmark generation --profile edge --mode production MODEL...
bc250 advanced benchmark generation --profile thermal MODEL...
bc250 advanced benchmark generation --deep-context MODEL...
bc250 advanced benchmark generation --profile thermal --sustained-seconds 180 MODEL...
bc250 advanced benchmark embeddings [MODEL ...]
bc250 advanced benchmark ocr [MODEL ...]
bc250 advanced benchmark task [MODEL ...]
bc250 advanced benchmark usecase [MODEL ...]
bc250 advanced benchmark translation [--think auto|true|false] [MODEL ...]
bc250 advanced benchmark rag-cycle EMBED_MODEL ANSWER_MODEL
bc250 advanced benchmark rag-quality --think true [EMBED_MODEL ANSWER_MODEL]
bc250 advanced benchmark rag-quality --think false [EMBED_MODEL ANSWER_MODEL]

sudo bc250 advanced agent enter
bc250 advanced benchmark agent MODEL --ollama-url http://127.0.0.1:11436
sudo bc250 advanced agent leave
# explicit idempotent normal-topology convergence/recovery alias:
sudo bc250 advanced agent normal

# Agent benchmark qualification is static output/syntax/tool-format only.
# It does not qualify native Ollama tool_calls execution; inspect agent_validation for the machine-readable boundary.

bc250 advanced benchmark concurrency MAIN_MODEL EMBED_MODEL
bc250 advanced benchmark num-batch MODEL [MODEL ...]
bc250 advanced benchmark owui-translation --token-file FILE
bc250 advanced benchmark owui-rag MODEL --token-file FILE
bc250 advanced benchmark owui-embedding-batch --token-file FILE
bc250 advanced benchmark owui-chunk-min MODEL --token-file FILE
sudo bc250 advanced benchmark owui-system-context MODEL --token-file FILE
```

Open WebUI benchmark `--token-file` inputs must be non-empty regular files with no
group/world access (normally mode `0600`), matching the package credential-file boundary.

The Open WebUI tuning commands are explicit experiments: they save the observed
package-owned setting, change only the named benchmark setting, use temporary
knowledge/file state, and restore the original value. Restoration failure is an
infrastructure failure. Routine revalidation does not run these A/B sweeps.

For `owui-rag`, `MODEL` can be either an exact active Open WebUI preset ID or a raw Ollama
base model that maps to exactly one active preset. Resolution happens through authenticated
Open WebUI metadata before temporary benchmark knowledge/upload state is created. Ambiguous
or unknown base-model selections fail early and report matching/valid preset IDs rather than
falling through to a generic Open WebUI `Model not found` response.

Generation and coexistence reporting emphasizes resident size, minimum
`MemAvailable`, swap start/peak/end/delta, temperature and request outcomes. Generation
also records completion-integrity state, effective local Ollama runtime/KV evidence when
available, current CU status and best-effort kernel GPU-error evidence. `--deep-context`
adds approximate 4K/16K targets with actual `prompt_eval_count` as the authority;
`--sustained-seconds` makes the thermal lane continue to a minimum elapsed time. VRAM/GTT
remain diagnostic Vulkan counters and must not be interpreted as independent additive
memory pools on the BC-250. See [`../docs/BENCHMARKING.md`](../docs/BENCHMARKING.md)
for result schema, category contracts and the package-pinned Ollama request policy. The installed copy is
`/usr/share/doc/bc250-llm-server/docs/BENCHMARKING.md`.

### Open WebUI setup

```bash
sudo bc250 advanced openwebui init
sudo bc250 advanced openwebui init --token-file FILE
sudo bc250 advanced openwebui init --owui-token-file FILE  # alias
OWUI_API_KEY=TEMPORARY_ADMIN_KEY sudo -E bc250 advanced openwebui apply
bc250 advanced openwebui status
sudo bc250 advanced openwebui status --token-file FILE
OWUI_API_KEY=TEMPORARY_ADMIN_KEY sudo -E bc250 advanced openwebui status
sudo bc250 advanced openwebui save-key --token-file FILE
```

A plain `init` does not save a maintenance key. If optional key creation fails,
installation continues to verification. For a new key, sign in again with
`sudo bc250 advanced openwebui init --save-default-token` and complete setup
promptly. Open WebUI normally requires a sign-in within the previous five minutes
to create a key. For an existing key, use `save-key --token-file FILE` with
the original protected key file. The displayed hint cannot recover it.
Rerun `sudo bc250 maintenance setup` if upload pruning was skipped.

`init` can create the first administrator, sign in an existing administrator or
use a protected administrator API-key file. The guided installer exposes the same
choice and automatically uses the verified package credential at
`/var/lib/bc250-llm-server/secrets/openwebui-admin.key` when available. An explicit protected token file overrides it. It applies the package-owned main/task provider, dedicated embedding, task/RAG, reviewed
package-owned Open WebUI Functions and additive model-preset baseline. The package also owns the
persisted local/offline application policy that matters to the appliance contract: Tether and collaborative tasks are disabled,
external OpenAI/direct/code-execution/interpreter/memory/community-sharing features remain disabled,
and upload count/size/extension limits are converged through supported Open WebUI APIs. During the
pre-v1 testing phase both normal Ollama providers are unrestricted and the raw production/task model
overrides are visible, so installed main/task models can be selected directly for comparison. Curated
Office roles remain the supported product paths. `status` verifies those persisted values, testing
visibility/tool-policy metadata, package Function source/state and package-owned preset fields needed
by the selected production translation contract. The optional maintenance API key is persisted only when the operator requests it, at the root-only package credential path; token contents are never printed. The persisted credential is a real Open WebUI `sk-...` API key, not the temporary JWT returned by sign-in/signup. Existing API keys are reused instead of rotated; an absent key is created through the supported API-key endpoint after enabling API-key support. Other temporary credentials/tokens are not persisted by the package. Unrelated operator models, users, prompts and knowledge are not
synchronized away. RPM upgrades that cross an Open WebUI version with existing state hold OWUI
startup until the guided installer has produced and verified the stopped-state migration rollback
archive. See [`OPERATIONS.md`](OPERATIONS.md) for archive semantics and restoration.

Agent mode is separate from Open WebUI:

```bash
bc250 advanced agent topology
sudo bc250 advanced agent enter
sudo bc250 advanced agent leave
sudo bc250 advanced agent normal
```

Entering agent mode stops main/task/embedding and starts only the 11436 coding
backend; `leave` restores normal mode. Open WebUI remains reachable, but its persisted catalogue may
still list normal office roles while their backends are intentionally unavailable. `normal` is an
idempotent convergence alias for the same restoration path and is useful when repairing an unexpected
partial-normal topology.

The Open WebUI `/api/chat/completions` OpenAI-style adapter is not an advertised
external BC-250 compatibility contract. Device attribution found that root `max_tokens` is not a
reliable Ollama cap and that reasoning-token / length-finish metadata can be misleading. Package-owned
callers use native nested `options.num_predict` when a hard generation cap is required; see
[`OPENWEBUI.md`](OPENWEBUI.md) for the precise compatibility boundary.

### Maintenance

```bash
sudo bc250 maintenance setup [--defaults]
sudo bc250 maintenance status
sudo bc250 maintenance contract
sudo bc250 maintenance companion {status|enable}
sudo bc250 maintenance backup-export {status|enable}
sudo bc250 maintenance request-shutdown
sudo bc250 maintenance run {backup|prune|all}
sudo bc250 maintenance clean-cache
sudo bc250 maintenance disable
```

`request-shutdown` is the public operator command. When it is invoked over an
interactive SSH session, that session is protected activity and the request should
defer; normal output identifies a local protected SSH connection without printing peer
address details. `companion enable` prints a restricted key whose internal forced command
exempts only its own authenticated SSH connection; the internal command is not a
general operator interface.

The full installer presents local maintenance and Raspberry Pi/companion integration as
separate optional decisions after core verification. Local maintenance can be configured
independently. Both top-level choices remain optional/default-No, and Pi/companion setup remains
separate. Selected setup receives
post-configuration checks. `setup --defaults` enables verified local
configuration, identity and managed-document backups only. Manual maintenance runs show
only the current systemd invocation instead of a historical journal tail. Timer status uses
`last_scheduled=` so a successful manual run is not confused with timer history. Upload
pruning preflights the protected package Open WebUI credential before starting its unit. New maintenance setup does **not** ask the operator to copy a second API key into `maintenance.env`; it uses `/var/lib/bc250-llm-server/secrets/openwebui-admin.key` through `OWUI_API_KEY_FILE`. If you request pruning without a key, interactive setup resets it to dry-run, disables the pruning timer and continues to other tasks. A missing, symlinked, malformed or too-broadly-readable token file fails before pruning and never prints the credential. Existing pre-migration `OWUI_API_KEY=` configuration remains a read-only compatibility path; once the protected package key exists, rerunning pruning setup removes that legacy inline copy. `clean-cache` requires confirmation and removes only rebuildable
Hugging Face cache, dangling Podman images and old **system-wide** journal archives;
model and Open WebUI data are retained. Interactive setup can also configure dry-run
upload pruning, model warm-up and an after-hours power action. `companion enable`
prepares restricted SSH :22 access for the stable safe-shutdown request and keeps
HTTP :80 as the office-readiness endpoint; it does not expose internal Ollama/UI
ports. `backup-export enable` is optional and requires `/usr/bin/rrsync` from the
Fedora `rsync-rrsync` package. Maintenance policy is stored in root-readable
`/etc/bc250-llm-server/maintenance.env`; the Open WebUI API key itself stays in the separate root-only package secrets directory rather than being duplicated into that policy file.

**Pruning safety (MC1):** `DRY_RUN=1` is the default. Dry and real runs both
obtain the complete paginated Knowledge-base/file inventory from the installed
Open WebUI API first. They exclude all linked file IDs, so the dry-run plan matches what a real
run would delete. A real run fails closed without DELETE requests if the API is unavailable or changes while
listing. A dry run reports that case as a warning and plans no candidates. This inventory
path must be checked on the installed Open WebUI 0.14.3 candidate before enabling destructive
pruning. An unindexed attachment is eligible only under the configured age/size rules.
An idle browser tab currently counts as activity for safe shutdown, as does an active
Agent session or MTP traffic on 8090. No idle-browser timeout has been introduced. A
Pi that cannot actually wake the powered-off device must not be treated as proven WOL.
`companion enable` does not force-start an inactive firewalld service.

### Coding and experiments

```bash
bc250 advanced code run MODE INPUT [OUTPUT] [TASK...]
bc250 advanced code commit [--yes]
bc250 advanced code review OWNER/REPOSITORY PR_NUMBER [--output FILE] [--post]
LLAMACPP=/opt/llama.cpp/build/bin/llama-server bc250 advanced mtp compare MTP_ID
LLAMACPP=/opt/llama.cpp/build/bin/llama-server bc250 advanced mtp run MTP_ID
```

`MODE` is `generate`, `refactor`, `review`, `document`, `test` or `commit`.
For file-producing `generate`, `refactor` and `test` modes, and for the structured `commit` mode,
`bc250 advanced code run` fails closed when the final answer is wrapped in an outer Markdown code fence. It does
not silently strip the fence because that would hide a model output-contract failure. `review` and
`document` continue to allow Markdown.

`CODING_AGENT_MODEL` selects an installed agentic model; `OLLAMA_HOST`/`OLLAMA_URL`
override its endpoint, and `CODING_AGENT_NUM_PREDICT` overrides the positive output
token budget (default 3072). Prepare the model in normal mode, enter Agent mode for the task, and restore normal topology afterwards. `bc250 advanced code run` first verifies that the Agent API is reachable **and** that the configured model is registered, then uses `/api/chat` with `think:true` and writes only terminal non-empty `message.content`. It returns `3` and leaves an existing output file unchanged if completion is nonterminal, stops at `done_reason=length`, or final content contains literal reasoning markers. Coding helpers do not stage, push, approve or merge without the command's explicit local action.

Prepare a candidate first with `sudo bc250 advanced mtp prepare ID`; the explicit helper exposes
the packaged disabled experiments without making them part of normal convergence.

`bc250 advanced mtp compare` is a controlled same-target qualification helper: it starts the
same GGUF through the same external llama.cpp build and runtime settings first with
MTP disabled, then with `draft-mtp` enabled. `NUM_PREDICT` and `PROMPT` may override
the bounded completion probe. The result bundle records throughput, terminal
completion integrity, draft accepted/proposed counts and acceptance percentage,
minimum available memory, swap growth, model/source identity, llama.cpp identity and
relevant kernel/GPU faults. Missing MTP draft-acceptance telemetry is insufficient
qualification evidence rather than inference corruption. Use `bc250 advanced benchmark` for
category quality/correctness comparisons. MTP requires a compatible external
llama.cpp server binary through `LLAMACPP`; `PORT`, `CTX`, `DRAFT_N_MAX` and optional
`UBATCH` override runtime values. When supported, the runner passes `--cache-ram 0`
and `--no-cache-idle-slots` to avoid shared serialized prompt-cache state and its RAM
reservation.

### Reset / package removal

```bash
sudo bc250 reset [--yes]
```

The greenfield reset removes BC-250-owned runtime state, profiles, official Ollama
and verified CU changes after dedicated confirmation while preserving
`/srv/bc250-documents`. It does not reconstruct historical host ownership, roll
back Fedora upgrades or shrink filesystems. Ordinary
`dnf remove bc250-llm-server.x86_64` retains persistent data. Read
[`RESET.md`](RESET.md) first.

### Installed documentation and important paths

The RPM installs operator documentation under:

```text
/usr/share/doc/bc250-llm-server/
```

Start with `README.md`, `TLDR.md`, `docs/OPERATIONS.md`, `MODELS.md` and
`docs/FILESTRUCTURE.md`. Important live paths are `/etc/bc250-llm-server/` for package
configuration, `/var/lib/bc250-llm-server/` for manager/runtime state,
`/var/lib/bc250-llm-server/revalidation/results/` for protected canonical revalidation history (operator export copies go to the invocation/output directory), and
`/var/log/bc250-llm-install.log` for the guided-installer transcript.

## Office maintenance

Maintenance is optional and disabled by the RPM. It is designed to preserve
local privacy, bound storage growth and avoid unnecessary power use on a small
office appliance.

### Fast safe setup

```bash
sudo bc250 maintenance setup --defaults
sudo bc250 maintenance run backup
sudo bc250 maintenance status
```

This enables verified local configuration and identity backups only. It does
not delete uploads, warm a model, configure Wake-on-LAN or schedule a power
action.

For those optional choices, use the guided setup:

```bash
sudo bc250 maintenance setup
```

A full interactive `sudo bc250 install` presents local BC-250 maintenance and Raspberry
Pi/companion integration as separate optional decisions after core verification. Local
maintenance can be configured independently; Both top-level choices remain optional/default-No, and Pi/companion setup remains separate. Existing
local maintenance can be left unchanged explicitly. Selected setup is verified before the
installer finishes. The companion path deliberately uses only office HTTP :80 and
restricted SSH :22; Wake-on-LAN itself does not require a host firewall port.

Re-running setup updates the existing private configuration. Disable all
maintenance and power timers without deleting data with:

```bash
sudo bc250 maintenance disable
```

### Backups and privacy

`backup-config` uses SQLite's online backup API, verifies integrity and writes a
SHA-256 sidecar. It includes Open WebUI accounts, settings and chats but excludes
bulky uploads, vector data and caches. `backup-users` is a selective identity
export and contains password hashes, API keys and access-control data.
`backup-documents` preserves the **managed RAG source of truth** under
`/srv/bc250-documents` (sources, active and superseded revisions, collection
metadata and provenance), using a verified archive and sidecar at 18:05 daily.
Open WebUI uploads and embeddings are rebuildable by `bc250 document ingest`.
These three backups are not a full appliance image or a backup of GGUF weights.

The Open WebUI encryption secret (`/var/lib/bc250-llm-server/secrets/open-webui.env`)
and the package admin credential are intentionally **excluded** from readable
Pi export. Preserve the original `WEBUI_SECRET_KEY` separately in secure encrypted
off-device escrow if recovering encrypted settings/MFA is required. Do not add
secrets to the rrsync-readable backups or support bundles. After an approved
replacement-device restore, re-establish the package admin API key with the
Open WebUI initialization/key-saving workflow. Losing the original secret can make
encrypted Open WebUI fields unrecoverable.

Backups under `/var/backups/bc250-llm-server` remain local by default. Treat
them as confidential recovery points, not protection against theft or disk failure
unless the Pi has actually pulled and SHA-verified copies. Prepare restricted export:

```bash
sudo bc250 maintenance backup-export status
sudo dnf install rsync-rrsync       # only if export is actually wanted
sudo bc250 maintenance backup-export enable
```

The export uses read-only `/usr/bin/rrsync` over restricted SSH :22 with separate
config/users/documents key scopes; private keys remain on the Pi. Rollback
archives and `/etc/bc250-llm-server` secrets are never exported. Setup refuses to
silently activate a previously disabled firewalld service. The producer reserves
export group ownership and publishes artifacts as 0640 only after the read-only
export account is enabled.

Before upgrading Open WebUI or moving the complete instance, take a stopped
filesystem snapshot. On a package upgrade with an existing Open WebUI database, RPM `%pre`
unconditionally requests `open-webui.service` stop, proves `ActiveState=inactive`, and removes its
boot-enablement drop-in before the new Quadlet payload or a later daemon-reload can make the new image restart-eligible. The automatic
RPM-migration snapshot uses the same ownership, ACL and xattr-preserving tar semantics before
the new image is allowed to start:

```bash
sudo systemctl stop open-webui.service
sudo tar --xattrs --acls --numeric-owner -C /var/lib \
  -czf /ENCRYPTED-BACKUP/open-webui-full-$(date +%F).tar.gz open-webui
sudo systemctl start open-webui.service
```

For RPM migrations the verified automatic archive and `.sha256` sidecar are written
under `/var/backups/bc250-llm-server/rollback/openwebui/`. To restore one after a
failed migration, keep Open WebUI stopped, verify the sidecar, move the failed tree
out of the way, extract the archive as root with ACL/xattr/ownership preservation,
restore the current SELinux labels, verify SQLite integrity and only then start the
service:

```bash
sudo systemctl stop open-webui.service
cd /var/backups/bc250-llm-server/rollback/openwebui
sudo sha256sum -c openwebui-FROM-to-TO-TIMESTAMP.tar.gz.sha256
sudo mv /var/lib/open-webui /var/lib/open-webui.failed-$(date +%F_%H%M%S)
sudo tar --xattrs --acls --numeric-owner -C /var/lib \
  -xzf openwebui-FROM-to-TO-TIMESTAMP.tar.gz
sudo restorecon -RF /var/lib/open-webui
sudo sqlite3 /var/lib/open-webui/webui.db 'PRAGMA integrity_check;'
sudo systemctl start open-webui.service
```

The integrity command must print `ok`. Keep the moved failed tree until the restored
instance has been verified; it is diagnostic evidence, not the authoritative rollback
copy.

Restore helpers require confirmation, verify checksum sidecars and create
rollback data before replacement. Configuration restore remains strict about the
restored database integrity. Identity restore also requires `PRAGMA integrity_check`
to succeed, but compares the post-restore `foreign_key_check` set with the captured
pre-restore baseline: unrelated pre-existing violations do not block the identity
subset restore, while any newly introduced foreign-key violation fails closed and
triggers the existing automatic rollback.
Successful identity restore output reports the strict integrity result, the captured baseline
foreign-key violation count and `New FK violations: 0`. A failed validation reports only newly
introduced violations needed for diagnosis and explicitly confirms successful automatic rollback;
it does not dump the unrelated baseline set.

### Open WebUI package baseline

Open WebUI package-owned provider/task/RAG/model-preset state is now managed by
`bc250 advanced openwebui`, not the maintenance scheduler:

```bash
sudo bc250 advanced openwebui init
OWUI_API_KEY=TEMPORARY_ADMIN_KEY sudo -E bc250 advanced openwebui status
```

The Qwen3.5 workspace preset is imported additively with request-level
`custom_params.think=true` for the current Advanced product policy; unrelated operator models and settings are not synchronized away.
The temporary administrator credential is not stored by this helper.

### Storage and retention

```bash
sudo bc250 status
sudo bc250 storage status
sudo bc250 model status production
sudo bc250 maintenance clean-cache
sudo bc250 maintenance run prune
sudo journalctl -u owui-maintenance@prune-uploads.service -n 100 --no-pager
```

With `DRY_RUN=1`, prune output starts by stating that no files will be deleted and
separates actual deletion/freed counters from planned candidate/simulated values.

`bc250 status` is the shared storage view for GGUFs, the main/task/embedding/agent Ollama stores,
Hugging Face cache, Open WebUI, Podman and journal usage. `clean-cache` requires
confirmation and removes rebuildable Hugging Face cache, dangling container
images and old system-wide journal archives; it does not delete GGUFs, Ollama
models or Open WebUI data. The journal vacuum affects archived logs for the
whole host, not only BC-250 services.

Model weights are never deleted automatically. Use `sudo bc250 model unregister` when source should be retained, or
`sudo bc250 model remove` when manager-owned source/state should also be deleted. `bc250 storage dedupe` requires the affected model/UI
services to quiesce successfully and reports any restoration failure. It retains both a validated
source GGUF and its Ollama blob while sharing identical XFS extents; `df` shows
reclaimed physical capacity even if `du` counts both logical files. Upload pruning is a separate
maintenance workflow: it enumerates Open WebUI pages until the API returns zero records, an advertised
total is reached, or pagination stops discovering new file IDs. It does not assume a fixed Open WebUI
page size; uncertain metadata remains preserved rather than selected for deletion.

`bc250 storage prune-sources` removes only hash-verified offline source copies after matching an
Ollama blob and requires explicit confirmation.

Upload pruning calls Open WebUI's authenticated delete API so database, file
and vector state stay aligned. A manual `run prune`/`run all` preflights the protected
API key before starting the prune unit and reports the current age/ceiling/dry-run
policy without exposing the credential. It starts with `DRY_RUN=1`; review the current
run output before setting `DRY_RUN=0` in root-readable
`/etc/bc250-llm-server/maintenance.env`.

- `MAX_AGE_DAYS=0` disables the age rule.
- `MAX_TOTAL_GB=0` disables the known-size ceiling.
- Both rules cannot be disabled together.
- Unknown timestamps or sizes are preserved and reported.
- `MIN_FREE_GB` is the warning threshold shown by `sudo bc250 status`; it never
  deletes data.

Use generous retention and agree the policy with office users before enabling
deletion.

### Raspberry Pi maintenance companion

The Pi is primarily an availability/power companion, not a second appliance
controller. The BC-250 owns the decision whether shutdown is safe. Prepare the
server side with:

```bash
sudo bc250 maintenance companion enable
sudo bc250 maintenance companion status
sudo bc250 maintenance contract
```

`companion enable` enables the SSH server and configures firewalld only when it is already active; it does not force-enable a deliberately inactive firewalld service. It keeps HTTP
`:80` available as the office-readiness endpoint, and prepares a dedicated
`bc250-power-control` account whose authorized key must use the forced command
printed by the helper. It does **not** open `3000` or Ollama ports
`11434`-`11437`.

The stable operator request is:

```bash
sudo bc250 maintenance request-shutdown
```

When invoked interactively over SSH, that SSH session is protected activity and the request
should defer. The restricted Pi key printed by `companion enable` instead uses the package
internal forced-command path, which exempts **only that authenticated control SSH connection**
from the same safe-power decision. The internal path still applies the configured protected ports,
power action and Wake-on-LAN requirement from `maintenance.env`; it does not use a weaker default
policy. If the authenticated tuple cannot be found exactly once in the live TCP table, the power
request fails closed. Any second SSH session still blocks shutdown.

The request runs the same package safe-power policy as the night timer. The TCP guard is
deliberately conservative: if either endpoint of an established connection matches a protected
port (SSH/UI/Ollama plus configured web ports), automatic poweroff is deferred. This includes
selected outbound activity such as HTTPS downloads; the log therefore reports **protected TCP
activity**, not only inbound UI sessions. Active
maintenance, SSH, UI or Ollama traffic can therefore defer shutdown. A Pi should
never replace this with an unconditional remote `systemctl poweroff`.

The external machine owns its weekday morning WOL schedule and readiness retry
policy. Verify a real poweroff-to-WOL boot before relying on unattended nightly
poweroff. The complete shared interface is in
[`OPERATIONS.md`](OPERATIONS.md).

### Electricity use

Model warm-up is off by default because it runs inference and keeps a model
resident. When enabled, the default warm-up uses the standard office model with
a 15-minute keep-alive.

After-hours `poweroff` or `suspend` is also opt-in. The helper defers while
backup, prune, warm-up, SSH, web or Ollama activity is detected and retries every
15 minutes for two hours (nine attempts from the configured start, by default
18:30–20:30). **Open browser tabs (N8, DEC-059):** connections on the web ports
80/443/3000 defer only for `BROWSER_DEFER_MINUTES` (default 120) after
`NIGHT_POWER_START`. After that, an idle tab no longer blocks the power action,
unless nginx logged requests within `BROWSER_ACTIVE_MINUTES` (default 15). An
open tab checks `GET /_app/version.json` every minute and renews its session with
`POST /api/v1/auths/sessions/refresh/browser` roughly every 14 minutes. Only
these two requests are ignored for 2xx responses. The version check also
accepts 304 (unchanged). Failed requests, other recent requests and ambiguous
recent log entries defer the action.
The check accounts for the nginx loopback connection to port 3000. A missing
log supplies no activity evidence. Retries after midnight run Tuesday through
Saturday for a Monday through Friday start. Companion shutdown requests use
the same browser settings as the timer. Ollama, SSH, Agent, maintenance
jobs and outbound HTTPS still defer at any time. `poweroff` normally saves more energy; `suspend` must first be
tested on the board. Requiring Wake-on-LAN makes the power action refuse to run
when WOL setup is not verified.

An automatic power action needs a deliberate morning restart path: tested WOL,
firmware scheduling, a managed smart plug or someone on site. When guided power
saving is enabled, configuring WOL is now the default recommendation and sets
`REQUIRE_WOL=1`; the power action then refuses to run if WOL setup cannot be
verified.

### Timers

```bash
systemctl list-timers 'owui-*' 'bc250-night-shutdown.timer'
sudo bc250 maintenance run backup
sudo bc250 maintenance run all
sudo bc250 maintenance status
```

| Task | Default schedule | State after `setup --defaults` |
|---|---|---|
| Configuration backup | Daily 17:45 | Enabled |
| Identity backup | Daily 18:00 | Enabled |
| Managed documents backup | Daily 18:05 | Enabled |
| Upload prune | Daily 18:10 | Disabled, dry-run |
| Model warm-up | Weekdays 07:35 | Disabled |
| Idle power action | Weekdays from 18:30, every 15 min until 20:30 | Disabled |

Backup timers are persistent and run after the next boot if missed. Prune,
warm-up and power timers are non-persistent. Manual `run` output is scoped to the
just-completed systemd invocation, so older journal history does not bury the result.
All storage jobs share one lock and use idle I/O scheduling.

## Maintenance companion contract

<!-- BEGIN BC250_MAINTENANCE_CONTRACT -->

Contract version: **1**

This document defines the stable BC-250-facing interface for a small external
maintenance companion such as a Raspberry Pi. The BC-250 remains responsible
for office-service behavior and deciding whether shutdown is safe. The Pi may
wake and observe the appliance, request a safe shutdown, and optionally pull
published backup artifacts.

### Responsibility boundary

| Responsibility | Owner |
|---|---|
| Office LLM service | BC-250 |
| Decide whether shutdown is safe | BC-250 |
| Automatic after-hours shutdown | BC-250 |
| Morning Wake-on-LAN | External companion |
| Verify office readiness after wake | External companion |
| Produce local backups | BC-250 |
| Optional off-device backup copy/retention | External companion |

The external companion must not use raw `systemctl poweroff` as its normal
remote-control interface. Use the package safe-power request instead.

### Network/readiness contract

The office-facing readiness endpoint is:

```text
HTTP http://<BC250_HOST>/
TCP 80
```

Administrative/restricted maintenance SSH is TCP 22. The following are internal
appliance ports and are not part of the companion readiness contract:

```text
3000
11434
11435
11436
11437
```

Enabling the companion therefore needs only the existing office HTTP service and
SSH. Wake-on-LAN is an Ethernet magic packet and does not require opening a host
firewall UDP port.

### Wake-on-LAN contract

The BC-250 package owns NIC WOL configuration. A configured interface should
report:

```text
Wake-on: g
```

The external companion owns its wake schedule, retry policy and broadcast
address. Before automatic BC-250 poweroff is relied upon, perform a real
powered-off/S5 Wake-on-LAN test on the installed hardware.

### Safe shutdown contract

The stable external request is:

```bash
sudo bc250 maintenance request-shutdown
```

That request delegates to the package safe-power policy. The BC-250 may defer
shutdown while maintenance, SSH, UI or Ollama activity is present. A defer is a
normal safe outcome, not a reason for the external companion to force poweroff.

Prepare the restricted SSH side with:

```bash
sudo bc250 maintenance companion enable
sudo bc250 maintenance companion status
```

The package prints the exact forced-command `authorized_keys` template. The
power-control key is scoped to the package-internal
`restrict,command="/usr/bin/sudo /usr/bin/bc250 maintenance request-shutdown-companion"`
path. That path preserves the OpenSSH `SSH_CONNECTION` tuple and exempts only that
one authenticated control connection from the protected-TCP test; the tuple must be found exactly
once or the request fails closed. The companion path still uses the configured safe-power ports,
power action and WOL requirement, and any second SSH session still defers shutdown. Operators continue to use the public
`sudo bc250 maintenance request-shutdown` command. Do not use the internal companion
command as a general bypass.

Private keys remain on the external companion. If the Pi has a stable address,
the operator may additionally add an OpenSSH `from="PI_IP"` restriction. Pi-side
SSH should pin the BC-250 host key and use `IdentitiesOnly=yes`; those Pi-local
settings are not stored by this package.

### Local backup producer contract

Configuration backups are published under:

```text
/var/backups/bc250-llm-server/config/
  owui-config-YYYY-MM-DD_HHMMSS.tar.gz
  owui-config-YYYY-MM-DD_HHMMSS.tar.gz.sha256
```

Identity backups are published under:

```text
/var/backups/bc250-llm-server/users/
  owui-users-YYYY-MM-DD_HHMMSS.sql.gz
  owui-users-YYYY-MM-DD_HHMMSS.sql.gz.sha256
```

Managed document backups are published under:

```text
/var/backups/bc250-llm-server/documents/
  bc250-documents-YYYY-MM-DD_HHMMSS.tar.gz
  bc250-documents-YYYY-MM-DD_HHMMSS.tar.gz.sha256
```

Only an artifact with its matching SHA-256 sidecar is a complete exportable
pair. These are **not** a full system image: they exclude rebuildable uploads/vector/cache data, model stores and private encryption secrets.

**How backups are published:**
- Producers stage in the root-only `/var/backups/bc250-llm-server/.stage/`. It is on the same volume as the backups but outside every export scope.
- Each producer publishes the archive first and its sidecar last, so an archive without a sidecar is still being written.
- Stages left by a killed run are removed after one day.

**Corpus backup rules:**
- If the managed corpus is unchanged since the newest verified archive, the documents backup verifies that archive and skips a new one. `maintenance status` then counts the verification as a fresh backup.
- The backup refuses to start without room for the uncompressed corpus plus `BC250_BACKUP_RESERVE_MB` (default 1024).
- If documents change while it archives, it retries (up to three attempts) so the published archive is one consistent state.

**After upgrading from 0.20.0-3 or 0.20.0-4:** rerun `sudo bc250 maintenance setup`. An upgrade never enables
maintenance timers by itself, so the corpus backup timer `owui-backup-documents.timer` stays off on a host that enabled backups earlier.
`maintenance status` then warns that no Documents backup was found.

Optional read-only export is prepared with:

```bash
sudo bc250 maintenance backup-export enable
sudo bc250 maintenance backup-export status
```

Fedora 45 supplies `/usr/bin/rrsync` in the `rsync-rrsync` package. The package
is not silently installed; when needed use:

```bash
sudo dnf install rsync-rrsync
```

The export account/group is `bc250-backup-export`. Export is read-only through
SSH/rrsync, uses separate config/users/documents key scopes, does not expose rollback
backups or maintenance secrets, and does not require another firewall port. The
forced-command scopes are:

```text
restrict,command="/usr/bin/rrsync -ro /var/backups/bc250-llm-server/config"
restrict,command="/usr/bin/rrsync -ro /var/backups/bc250-llm-server/users"
restrict,command="/usr/bin/rrsync -ro /var/backups/bc250-llm-server/documents"
```

Use independent Ed25519 keys for power control, config backup, users backup and documents backup.
One compromised key should not silently expand into another maintenance scope.

### Backup permissions when export is enabled

| Path/artifact | Group | Mode |
|---|---|---:|
| `/var/backups/bc250-llm-server` | `bc250-backup-export` | `0710` |
| `config/` | `bc250-backup-export` | `0750` |
| `users/` | `bc250-backup-export` | `0750` |
| `documents/` | `bc250-backup-export` | `0750` |
| published config/users/documents artifacts | `bc250-backup-export` | `0640` |

`rollback/` remains private. If backup export is not enabled, the reserved group has
no user members and config/users/documents artifacts remain private `0600`; the `0750`
directories still retain the dormant group so later export enablement does not require
permission repair after every backup run.

### Open WebUI credentials

The external companion does not need an Open WebUI API key for WOL, readiness,
safe shutdown or backup transport. The canonical local maintenance credential is the package-owned root-only file `/var/lib/bc250-llm-server/secrets/openwebui-admin.key`; `maintenance.env` stores only `OWUI_API_KEY_FILE` plus policy values. A legacy inline `OWUI_API_KEY=` is still read for upgrade compatibility when the protected package key is absent, but new setup never writes one and removes the inline copy once the shared protected credential is available.

### Schedule and retention convention

Cross-machine schedules use local `Europe/Zurich` wall-clock time unless a site
deliberately configures otherwise. The BC-250 owns after-hours shutdown timing;
the external companion owns morning wake timing. Do not duplicate shutdown
policy on the companion.

Current BC-250 local backup defaults are configuration at 17:45, identity at
18:00 and managed documents at 18:05, with local retention counts of 7, 14 and 7 respectively. These are producer
policy defaults, not proof that a new backup exists. A Pi should discover complete
artifact/sidecar pairs and may keep a different, longer off-device retention.


### Raspberry Pi pull and controlled replacement recovery (SOURCE-only recipe)

Install the provided Pi examples from `examples/raspi-wol/` (installed under
`/usr/share/bc250-llm-server/examples/raspi-wol/`):

- `bc250-pi-ssh-config.example`: use a verified, pinned `known_hosts`, unique keys and
  `IdentitiesOnly yes`.
- `pull-bc250-backups.sh` with `bc250-pull-backups.service`/`.timer`: weekdays at 18:20.
- `request-bc250-shutdown.sh` with the optional `bc250-request-shutdown.service`/`.timer`:
  disabled unless enabled on the Pi.
- `wake-bc250.sh` with `bc250-wake.service`/`.timer`: optional HTTP :80 readiness retries
  when `BC250_READINESS_URL` is set.

The pull mirrors each read-only scope into `mirror/` (following the BC-250 retention set)
and then records a dated snapshot of the verified archive/sidecar pairs. The snapshot uses
hardlinks, so an archive already held in an earlier snapshot costs no extra space.
Pi storage therefore grows with the number of *distinct* archives over the retention window
(`BC250_PI_BACKUP_KEEP`, default 14), not with retention × the BC-250 set.

An archive whose sidecar is not yet published (the BC-250 is still writing it) is skipped
with a warning and collected by the next pull. A scope without any verified pair, an rsync
failure or a checksum mismatch makes the pull exit non-zero and records no snapshot; the
mirror keeps whatever was transferred. The pull's SSH session defers the BC-250's 18:30
power attempts until it finishes, which is intended.

The request client calls the package's restricted forced-command SSH account; exit 0 may
mean **deferred** rather than powered off. The Pi timers are examples to copy, not
automatically installed. First test host-key trust, the rrsync scopes, one off-device
pull, poweroff and a real WOL wake.

For a replacement disk or host, install a compatible release and stop Open WebUI
before restoring. Copy only verified backup+sidecar pairs from the Pi onto a
root-private local directory and verify with `sha256sum -c`. Preserve or restore
the **original** Open WebUI encryption secret from separate encrypted escrow
before starting the recovered database. The existing helpers are explicitly
invokable as root (they are not yet a promoted `bc250 maintenance restore` CLI):

```bash
sudo systemctl stop open-webui.service
sudo /usr/libexec/bc250-llm-server/restore-config.sh /PRIVATE/owui-config-DATE.tar.gz
# Use restore-users.sh only when doing a selective identity recovery into a
# schema-compatible database; config restore already includes account rows.
```

The managed document archive is a separate source-of-truth restore: check that
the archive contains only safe regular files/directories, then extract as root
into an **empty** `/srv/bc250-documents`, preserving owner and metadata. After
Open WebUI and its original secret are restored, re-establish the admin key,
start Open WebUI and run managed-document status/ingest to rebuild Knowledge and
embeddings. Do not overwrite a nonempty live corpus or restore across schema
revisions without a separate operator review. Restore and Pi procedures still
require a bounded non-destructive DEVICE exercise before production reliance.

### Compatibility

Breaking this interface requires increasing the contract version. Deployment
values such as IP address, MAC address, public-key fingerprint, wake time and Pi
retention policy do not by themselves change the contract version.

<!-- END BC250_MAINTENANCE_CONTRACT -->

## Expected versus observed runtime identity

Release 1.8 distinguishes package configuration from live container identity. `bc250 status`, `bc250 status --json` and `bc250 version` expose the expected and observed Open WebUI/Tika versions and image digests plus a match state. A reachable but stale package-owned container is therefore visible instead of being mistaken for convergence.

Release 1.8 keeps that privileged verification unchanged but fixes the non-root view. Because the package-owned Podman containers live in root's store, an ordinary user cannot authoritatively inspect their image digests. Non-root status/version therefore report `NOT INSPECTED (requires sudo)` and do not degrade appliance health solely for missing privilege. Run the same command with `sudo` when exact observed version/digest identity is required.

`sudo bc250 install` checks Tika after starting the package services. If an already-running Tika container has a version or image digest different from the package pin, only `tika.service` is recreated for that identity mismatch; healthy matching Tika is left running. The installer verifies the expected runtime identity before declaring convergence.

When the optional `needs-restarting` helper is absent, status reports `Reboot required: NOT CHECKED (needs-restarting unavailable)` rather than treating that absence as a health failure.

### Upload-pruning safety gate (0.20.0-5 SOURCE)

Open WebUI's Files API enumerates files that may be referenced by Knowledge.
Before deleting any eligible file, `prune-uploads.sh` now retrieves the complete
paginated Knowledge-base list and each base's paginated `/files` references.
Every referenced file ID is protected; an API failure, invalid pagination,
unstable total or unavailable helper aborts before any deletion. This SOURCE
change is not permission to enable `DRY_RUN=0` in production without confirming
the Knowledge API response and access scope on DEVICE. `DRY_RUN=1` gives a
Files-only candidate preview; it does **not** yet subtract Knowledge-protected
IDs, so the actual live policy may delete fewer files than the preview suggests.
The existing scheduled power policy (including established browser TCP
sessions) remains unchanged pending operator decisions and DEVICE evidence.
