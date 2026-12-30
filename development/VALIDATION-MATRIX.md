# BC-250 validation matrix

Current release identity: `bc250-llm-server-0.21.0-1` — source candidate based on `0.20.0-7`. The last accepted package is `bc250-llm-server-0.20.0-6` (DEC-056).

The combined candidate targets Fedora 45, Ollama 0.40.26, Open WebUI 0.14.3 and Tika 4.3.0-full.
Check one upgrade with retained chat history and the saved administrator key.
Confirm active model visibility as an ordinary user, title/tag generation on
11435, K6 retrieval on 11437, Tika Markdown extraction and empty-file rejection.
Repeat convergence and check that additional operator registrations survive.

> **2026-12-28** · `0.21.0-1` development candidate. The `0.20.0-7` build passed and was installed. Partial device evidence is preserved. The owner skipped formal acceptance.

> **2026-11-10, accepted:** `0.20.0-6` DEVICE accepted with documented limitations (DEC-056). Evidence is DEVICE-held; neutral archive names are in the sidechat handovers of 2026-11-10.

| 0.20.0-6 area | DEVICE result | Notes |
|---|---|---|
| BUILD | PASS | GitHub run `42671454649`, blocking gates green; no `release-selection.json`; installed bytes not re-hashed against CI on DEVICE |
| Upgrade / convergence | PASS | `0.20.0-5 → 0.20.0-6`, `bc250 install` with Open WebUI 0.12.5 → 0.13.3 snapshot; `verify` 62 OK / 0 WARN / 0 FAIL, second pass clean |
| Open WebUI 0.13.3 | PASS | Digest matches pin; no desired-state drift; Automations/Calendar disabled; K6 / 1500 / 200 / dense / threshold 0; Tika reachable |
| Ollama 0.40.15 | PASS | Main/task/embedding lanes; bounded generation; GPU-resident; Jina embedding; Agent inactive |
| Governor 0.4.15 | PASS | udev `SYSTEMD_ALIAS`, `BindsTo=`/`After=` ordering, 350–1850 MHz |
| C3 translation attachments | Limitation | `messages[].files` accepted on both roles (upstream discards it before filters; never reaches the model); top-level `files`/`sources` and browser refused |
| D4 Knowledge grep | REVIEW | Escaped/literal queries give grounded answers; structured grep-result match not shown |
| D5 DE/FR presets | REVIEW | Gold subset: 8/8 semantic and source PASS, 7/8 PDF page PASS, 1 DE page REVIEW; live scope evidenced 1/8; mechanical literal score 3/8 |
| D6 supersession | PASS | Disposable root: old revision not retrieved or cited; repeat ingest idempotent |
| D7 stopped translation | Limitation | Partial text shown as finished; Open WebUI skips outlets on cancel |
| D8 reboot | PASS | After `bc250 install`; services, lanes, governor alias, K6 and stored preset bindings survive |
| D9 maintenance | PASS | Prune `DRY_RUN=1` no deletion; two backups, second skips |
| B2 timer | PASS | `owui-backup-documents.timer` enabled and active, other five timers unchanged; scheduled 18:05 run observed (unchanged corpus verified and skipped, `owui-maintenance@backup-documents.service` Result=success); temporary test override removed, packaged schedule confirmed |
| R2 strict JSON | Research | 18/18 raw exact-field JSON on a small synthetic fixture only; `0.20.0-7` adds `usecase --json-mode` and `expected_json_fields` for the real office cases |
| R1 evaluator | Open | 26 classification changes and EN R2 unsigned; `0.20.0-7` adds offline `rescore` (determinism, expected-change check, ledger template) and `adjudication-summary` |

> **2026-11-09, historical candidate:** `0.20.0-6` SOURCE selected/finalized for GitHub/Fedora 44 BUILD. New runtime pins: Open WebUI 0.13.3, Ollama 0.40.15, governor 0.4.15. Admin-private DE/FR RAG testing recipes are examples only; no production roles, retrieval defaults or corpus contents are changed. **Authoritative BUILD and exact-RPM DEVICE acceptance: pending.** The installed `0.20.0-5` has bounded provisional DEVICE checks, not full acceptance; `0.20.0-3` remains last fully accepted DEVICE release. The preceding 0.20.0-5/0.20.0-4 matrix entries are historical to those bytes.

| 0.20.0-6 requirement | SOURCE status | BUILD / DEVICE gate |
|---|---|---|
| Release identity | `Version: 0.20.0`, `Release: 6`; selected exact SOURCE bytes | Selected GitHub `workflow_dispatch`, frozen Source0/spec and RPM hashes; install exact artifact |
| Open WebUI 0.13.3 | Immutable OCI digest and migration guard retained; upstream grep patch carried by tagged image | Stopped-state database migration/rollback, real `Art. 40` / `Art\. 40` retrieval, UUID view, final citation and cross-collection scope |
| Translation attachment C3 | Source filter still rejects visible file/source metadata; Block 33 r1 API request was accepted under 0.12.5, root cause unknown | Repeat with actual 0.13.3 filter wiring and API/UI paths using synthetic files; no content-leak inference |
| DE/FR test presets | Administrator-private opt-in recipes, identical existing Gemma E4B base, no collections baked into RPM | GUI binding and **effective** per-language live-chat scope, direct retrieval + final language/citations; FR independently verified |
| Ollama 0.40.15 | SHA-pinned Linux payload; four-lane topology and inference policy unchanged | Vulkan cold-load/embedding/Agent/Deep, cancel/recover, memory and privacy checks |
| Governor 0.4.15 | Tagged source, packaged udev alias and service dependency; no kernel pin | Cold boot/device binding and thermals/power; stock fallback retained |
| Qualification | Focused SOURCE and package checks required for exact bytes | CI lint/RPM `%check`/rpmlint, then exact DEVICE convergence, reboot, maintenance and restore reviews |

> **Historical 2026-11-09 prior runtime WIP (superseded by current 0.20.0-6 SOURCE above):** OWUI 0.13.3, Ollama 0.40.15 and governor 0.4.15 were staged before selecting Release 6; Fedora BUILD and DEVICE qualification remain pending. Provisional 0.20.0-5 K6 configuration/direct retrieval observations remain separate. Legacy validation entries below are historical to their named source and RPM identities.

## Earlier validation history

The exact `0.20.0-3` predecessor is SOURCE/BUILD/DEVICE accepted. Its acceptance established upgrade from accepted 1.13, first and second convergence, reboot persistence, health/verify (62 OK, 0 WARN/FAIL), canonical topology and normal-operator Tika smoke. No replay of historical 1.13→0.20.0-3 qualification is required. A changed candidate requires new BUILD/DEVICE evidence.

The **historical 0.20.0-4 SOURCE scope** was intentionally narrow: promote the Open WebUI Documents/RAG dense K4 default to K6, align campaign-control audit with K6, and harden identified use-case numeric/identifier, strict JSON and completion evaluator checks. Retain Gemma/Jina, 1500/200, threshold 0, model roles, dependencies and hardware policy. For SOURCE, use focused affected tests, preflight/static gates and package-critical checks; GitHub is the authority for the SRPM→RPM build. For DEVICE, prove 0.20.0-3→exact candidate, convergence/idempotence, reboot, effective K6, focused external DE/FR RAG, changed-oracle regressions and normal health/topology. Phase-C office-model research and historical retrieval arm experiments are not release gates.

The rows below retain earlier qualification context, including now-historical 0.20.0-4 next-gate descriptions. They do not authorize BUILD/DEVICE acceptance or replace the current `0.20.0-5` gate table immediately below.

| 0.20.0-5 gate | Current SOURCE state | Evidence still required |
|---|---|---|
| Release identity | spec/contract/workbench bumped to Release: 5 after SOURCE finalization | GitHub `workflow_dispatch` selected SRPM→RPM, then exact-device upgrade from accepted 0.20.0-3 |
| Product baseline | K6 RAG, guarded translation, evaluator hardening and managed-document supersession/ingest fixes | Exact-device RAG and DE/FR translation probes, supersession, permission/credential checks |
| Models | Retired redundant experiments, retained current role defaults, staged optional LFM3/Gemma/Index/TIR/Deep/Heretic candidates | Verify actual downloads/Vulkan/resource envelope; qualify before any production promotion |
| Topology | Agent-safe warmup/profile and safe power, required-model/visibility workflow corrections | Verify Agent session persistence, normal topology and MTP port/safe-power behavior |
| Maintenance | Knowledge-aware fail-closed prune with matching dry run; documents backup (space check, unchanged-skip, retry) and Pi export; staging outside export scopes; SQLite-safe recovery; Pi mirror/snapshot pull and units; hermetic round-trip tests | Validate Open WebUI API pagination, real Pi rsync/SSH/WOL, hardlinked snapshots and replacement restore; rerun setup after upgrade (B2); settle idle browser policy; see `OPEN-FINDINGS.md` DEVICE list |
| SOURCE/BUILD/DEVICE | SOURCE finalized; local preflight/package/scope/guidance gates pass on the final bytes | Blocking CI lint/rpmlint with CI owner, authoritative BUILD and exact RPM DEVICE outstanding |

**Historical matrix (retain for provenance; future-tense 0.20.0-4 claims below are not current instructions):**

| Area | Current state | Next evidence |
|---|---|---|
| Release identity | `0.20.0-3` is accepted SOURCE/BUILD/DEVICE; `0.20.0-4` is the selected SOURCE candidate | authoritative selected Fedora 44 GitHub BUILD for 0.20.0-4, then exact-RPM DEVICE acceptance |
| Clean-core architecture | active GFX/private-RADV/package-owned patched-kernel surface absent | maintain absence during bounded package work |
| 1.12 DEVICE baseline | dependency-depth A–E complete: Open WebUI 0.12.5, Ollama 0.40.13, Tika 4.2.0, malformed-input containment, RAG endurance/restarts, full authenticated revalidation and final health accepted | do not reopen broad 1.12 testing unless a changed 1.13 surface invalidates it |
| 1.13 ingestion hardening | DEVICE PASS: valid/recoverable ingestion preserved; binary-corrupt and image-only no-text inputs fail without placeholder indexing; duplicate rejection is explicit | reopen only if ingestion/shim/dependency behavior changes |
| 1.13 upgrade provenance | DEVICE PASS for observed upgrade/convergence and package-update/local-drift summary; pre-upgrade operator-modified Modelfile exclusion remains honestly NOT_TESTED | retain the limitation; cover it on a future natural upgrade when practical rather than reinstalling 1.12 |
| Optional-model UX | installer says review/reconcile/install, reuses validated data and separates package-update from local-drift counts | exercise upgrade with installed optional models whose packaged Modelfile changed |
| Duplicate-content policy | duplicate Knowledge content is expected rejection, not infrastructure failure; reusable harness recognizes the exact policy outcome | duplicate upload remains explicit, original document remains usable, failed-upload cleanup/orphan state checked where evidence is available |
| Harness corrections | Tika Markdown escapes normalized narrowly; XLSX marker/oracle unambiguous; no-text placeholder is not successful content | retain these semantics in future dependency-depth reuse |
| GitHub authority | selected `0.20.0-3` BUILD accepted; push/PR runs remain CI evidence only | require a new selected `workflow_dispatch` build for `0.20.0-4`; no automatic BUILD evidence transfer |
| Product-quality work | Phase B retrieval and Phase C RAG comparison completed; K6 promoted for 0.20.0-4 SOURCE, DE/FR co-primary | focused exact-candidate DEVICE K6/evaluator regression; broader office-model research remains independent |
| Model-quality follow-up | Qwen Advanced remains on the current 0.7/0.8 sampler after a focused 72-vs-72 A/B found mixed reliability evidence; repeated-reasoning/latency remains REVIEW. Translate-Gemma remains fail-closed and the clock-rendering oracle false positive is corrected in 0.20.0-3 SOURCE | preserve the three Advanced cases for future model/settings comparisons; on exact 0.20.0-4 DEVICE check the changed K6/evaluator surfaces plus normal final state |
| Campaign Tika DEVICE path | 0.20.0-2 operator invocation looked in the rootless Podman namespace while Open WebUI/Tika are rootful Quadlets; privileged adjacent execution proved the package runtime path itself works | 0.20.0-3 accepted the operator-owned rootful Podman bridge; 0.20.0-4 only needs bounded regression |
| Translation clock preservation | runtime fail-closed guard remains identifiers/currency/percentages/modality; benchmark quality grading now treats clock values semantically | repeat the known `18:00` → `18h00` case and modality cases with machine evidence; semantic clock equivalence must pass without weakening standalone numeric checks |

## Current stop conditions

### Blocking current-release coherence

Stop release creation for:

- inconsistent Version/Release/source identity;
- dirty/unbound authoritative Git source;
- current operator/release guidance contract drift;
- development-scope consistency failure;
- Ruff or ShellCheck failure;
- Source0/spec integrity failure;
- package-critical `%check` failure;
- configured rpmlint failure;
- RPM payload mismatch;
- authoritative frozen-SRPM rebuild failure, or failure to publish its exact rebuilt binaries, in the release environment;
- missing/ambiguous artifact identity.

### Advisory/historical material

Do not stop artifact production solely for:

- archive-only wording or historical evidence prose;
- unchanged historical development-scope hashes;
- unrelated noncritical behavioral findings from the broad advisory suite;
- historical campaign expectations.

Current operator/release guidance is not "documentation-only" when it defines release or safety behavior; contradictions there are blocking coherence defects.


### Next-release model metadata/benchmark contract

- Generation latency selection must follow resolved `think` behavior plus package qualification/capability metadata; packaged LFM models receive no family-name exception.
- Historical `exp-lfm25-8b-a1b-unsloth-q6-k-xl` `nonthinking-first-pass` evidence remains provenance only; that model is retired from the active 0.20.0 campaign. Current auto-think tests use active profile metadata, including explicit non-thinking Qwen3.5 4B and the new Generalist policy.
- Every Agent profile declares `agent_validation=static-output-contract`; non-Agent profiles declare `not-applicable`.
- `tools=true` is capability metadata only. The existing Agent benchmark does not qualify native Ollama `tool_calls` execution.

| 0.20.0 model-campaign refresh | official/community LFM3, Nemotron, Index-Translate, Spark, Defiant, LFM3-VL and NeoHorse definitions are package-managed; nine exhausted experiments are retired; Office - Generalist is explicit new desired state | SOURCE catalog/profile/Modelfile/Open WebUI/benchmark contract tests; 0.20.0-2 already proved Generalist acquisition/convergence and Agent restoration, while remaining role/model-quality, translation/OCR and campaign evidence stays scoped to the final changed candidate |
| 0.20.0 Generalist provenance | AtomicChat uncensored Nemotron is behavior-modified community provenance, not interchangeable with official NVIDIA Bolt; Q6_K + 1.0/0.95 + `think=false`/4096 is the proposed product contract | DEVICE compare against Standard/Advanced office controls, include benign refusal/instruction fidelity, multilingual DE/FR, repetition/visible-answer reliability, memory/load and latency before acceptance |
| 0.20.0 Advanced sampler | normal Advanced/raw Qwen remains `think=true` with 0.7/0.8/top-k-20 but request-level `presence_penalty=1.5`; Advanced Structured remains think=false / presence-penalty 0.0 | focused DEVICE regression against the known backup/constraint/structured cases and packaged revalidation after install |
| 0.20.0 Agent prompt policy | Ornith retained; canonical Bash qualification prompt is contract-first; Python/JSON fixtures unchanged | final closure must prove Bash improvement plus no Python/JSON regression and topology restoration |
| Hardware performance policy | 1850 MHz remains normal ceiling; 2000 MHz gives ~9% prefill but ~1% decode gain and hit thermal cutoff under heavy prefill | no higher-clock work; keep 2000 MHz operator-test-only and report prefill/decode separately |
| Post-1.13 Open WebUI provenance confidence | structured capture distinguishes proven live/previous runtime evidence from an old-package hint; only proven equality may skip migration backup | source tests plus focused DEVICE upgrade/interrupted-upgrade regression in the next candidate |
| Post-1.13 package Modelfile transition evidence | successful model reconciliation consumes only that model's pre-upgrade entry and removes empty state | source state/apply tests plus focused DEVICE reconciliation check |
| Quality campaign control audit | campaign manifest matches exact current Modelfile parameters, role request policy and RAG desired state without mutating production | `bc250 advanced benchmark campaign audit` |
| External corpus inventory | external PDF directory is inventoried without copying corpus data; hashes/sizes/PDF-header sanity/byte-identical duplicates are recorded and annotation remains explicit | `campaign corpus-inventory` on an external directory |
| External corpus boundary | corpus manifest accepts only safe relative external files and verifies SHA-256/size; real PDFs are never package fixtures | campaign corpus validation + packaging/source review |
| Tika extraction quality | extraction scored independently from embedding/generation and raw response/text retained as evidence | `campaign tika-extract` on external corpus |
| Gold evidence binding | gold questions/support anchors are non-empty and present in the exact Tika extraction evidence for the same locked corpus; coverage is reported without an invented balance threshold | `campaign gold-validate` |
| Retrieval-only quality | ranked chunks scored for R@1/R@3/R@5, MRR, support/conflict/exact values and language pairs without generation | `campaign retrieval-score` using a named fresh-index arm |
| Retrieval comparison/freeze | only results from the exact same corpus/arm authority can be compared; no automatic winner; selected arm requires explicit rationale and input hashes are frozen | `campaign retrieval-compare` then `campaign retrieval-freeze` |
| Fixed evidence comparison | exact retrieved chunks are exported only from the frozen retrieval contract and replayed unchanged across answer models | `campaign fixed-export` then `campaign fixed-replay` |
| Translation semantic regression | direct and Open WebUI translation benchmarks reuse the package clause-local modality authority; precise recommendation/negation/prohibition mismatch reasons remain in evidence | source metamorphic tests plus next-candidate direct/Open WebUI translation DEVICE qualification |
| Qwen Advanced policy A/B | COMPLETE: 72 Advanced observations/arm; both 72/72 semantically correct; aggregate tails 62.5% → 51.39%, but constraint stayed 100%, insufficient regressed slightly, and candidate p95 latency/reasoning worsened | retain current 0.7/0.8 production sampler; keep repeated-reasoning/latency as REVIEW and preserve the comparison prompts |
