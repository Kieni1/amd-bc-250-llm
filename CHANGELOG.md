# Changelog

## 0.21.0-1 - 2026-12-30 (final source candidate, unpublished)

- Check million and billion currency units in both translation directions and restore bullets when only the list markers changed.
- Ignore successful browser session renewals and the version check that an open tab sends every minute after the night grace period. Handle nginx forwarding, companion settings and retries across midnight.
- Continue verification if optional key creation fails. Skip pruning setup when no key is available.
- Disable Canvas and Artifacts at startup and in persisted settings. Update completion, upgrade and translation guidance.

- Recognize Swiss currency wording, DE/FR percentage ranges and abbreviated Friday dates. Explain how to recover interrupted uploads after a local edit.
- Set Ruff's Python target to 3.14 and correct the lint findings without suppressions.
- Journal uploads before verification and recover exact matches after an explicitly confirmed reindex. Resume verified replacement pairs.
- Accept DE/FR amount and range equivalents, review isolated sparse pages and normalize layout spacing.
- Preserve administrator-owned raw models, retain native Documents questions and set a 6144-token MiniCPM5 use-case default.
- Bind managed cleanup to a private per-endpoint ledger, verify uploaded files and distinguish manifest state from retrieval quality.
- Preserve PDF page markers, flag complex DOCX features and detect changed values, repeated facts and edits after interactive review.
- Pin full-text handling and tighten evidence, citation and K6 checks.
- Update the seven Office presets while retaining all production weights. Add DE/FR correspondence defaults, date handling, source guidance and a dedicated Structured prompt.
- Isolate pasted translation requests and check completion, amounts and displayed output. Track successful deliveries separately from guard interventions.
- Check Advanced completion and run Deep admission off the event loop with medium reasoning for the Office preset. Redirect indexed searches to Documents before eviction.
- Add matched dense and hybrid K6 retrieval arms and Documents temperature comparisons on fixed evidence.
- Target Fedora 45 and pin Open WebUI 0.14.3 and Tika 4.3.0-full.
- Migrate title and tag settings to the system model API. Preserve existing
  API keys and check discovered model ownership before import.
- Select the main RPM by header, stage the Ollama swap and retry incomplete model registrations.

- Update the pinned Linux AMD64 Ollama payload to 0.40.26.
- Add optional MiniCPM5, Hy-MT3 and Qwen3.6 IQ2_XXS comparisons with 8192-token context.
- Add explicit DE↔FR dispatch for Hy-MT3 and record effective translation settings.
- Show installed active main/task models during development. Restrict active-user
  counts to admins and keep Easter eggs enabled.
- Require a three-part product version and a positive integer RPM release.
- Limit browser chats to five uploads and Deep to three files with 30,000 characters in total. Retain a longer prompt prefix in Office roles.
- Bound saved prompt memory across Ollama lanes and warn about configuration drift, truncation and older Mesa Vulkan packages.
- Fix recursive translation diagnostics and withhold unchecked answers. Recognize additional DE/FR negations.
- Compare the installed Mesa version directly and show Knowledge recovery instructions for files without ledger entries.
- Match everyday DE/FR office forms such as "ist zu bezahlen" with "doit être payé" instead of withholding faithful translations.
- Accept short attachments in Deep without a manual switch and refuse oversized full-text files.
- Accept attachments from temporary chats in Deep.
- Let Deep wait for a running title, tag or search request instead of refusing the message at once.
- Stop withholding translations because of nouns such as "Umzugskosten" or phrases such as "leicht zu finden".
- Recognize the letter opening "Wir haben Ihnen Folgendes mitzuteilen" and check any obligations that follow.
- Describe Gemma reasoning as provider-selected and align latency budgets and Documents replay with the presets.

## 0.20.0-7 - 2026-11-11 (built and installed, formal DEVICE acceptance skipped)

- DEC-059: Swiss Standard German spelling in all production office prompts, and
  deterministic ß→ss for FR→DE translation output.
- DEC-059: Office - Generalist leaves production; its Nemotron weights become the
  admin-only experiment `exp-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k`.
  `apply` removes the retired preset and raw record; the old registration is
  purgeable with `bc250 model purge-retired`.
- N8: idle browser tabs defer the night power action for at most two hours after
  the configured start; the schedule retries every 15 minutes until then.
- Open WebUI interface defaults: German UI for new accounts, new chats on
  Office - Standard, no prompt suggestions, Notes/user status/admin analytics
  off, context compaction pinned off, speech and call buttons off on fresh
  installs.
- User-facing wording: curated preset descriptions are plain German / French
  instead of sampler details; translation attachment refusals and the
  withheld notice are German/French-first (the English withheld marker the
  benchmark detects is kept); `openwebui verify` prints the repair command on
  drift; the DE RAG recipe carries the Swiss spelling rule.
- DEC-058: additive system-prompt candidates (formal address for correspondence,
  plain-text emails/letters, current date; Documents Knowledge-tool, injection and
  citation rules) with `usecase --system-prompts` A/B
  support, a `plain_text` case check and a bundled DE/FR fixture. Production
  prompts are unchanged. Each candidate holds the production prompt once plus
  its additions (an earlier draft repeated the production body; test-enforced).
- DEC-057: office presets carry the exact production Modelfile system prompt, so
  user, folder or voice prompts in Open WebUI no longer replace it; production
  prompts are DE/FR first with English on request.
- Text-only appliance: voice-mode prompt, image generation and image editing are
  pinned off, and all static presets declare `vision: false` (enforced by the web
  interface; Open WebUI 0.13.3 still forwards API image parts).
- DE/FR RAG recipes: `source_prompt` renamed to `system_prompt` and replaced by the
  DEVICE-used DE prompt with Knowledge tool guidance (UUID `file_id`, exact-term grep,
  retry, table of contents vs. article text) plus a page-number rule, and a French
  equivalent; the README says to paste it and not to clone a translation role.
- F-009 tooling: offline `bc250 advanced benchmark rescore` scores frozen use-case
  responses twice with the live scoring function (shared `usecase_acceptance`),
  checks determinism and expected changes, and writes a neutral ledger template;
  `adjudication-summary` validates the filled ledger and summarizes it.
- H1: both translation benchmark paths count only `stop` as a completed
  translation; a missing or unknown finish reason records
  `unverified-completion` and cannot PASS.
- F-010 research arm: `bc250 advanced benchmark usecase --json-mode off|json|schema`
  sends Ollama `format` (JSON mode or schema) for `strict_json` cases only, and
  optional `expected_json_fields` scores field-level correctness separately from
  raw-JSON syntax. The default request is unchanged.
- Record `0.20.0-6` as DEVICE-accepted with documented limitations (DEC-056);
  currentize README, TLDR, INSTALLATION and Open WebUI status.
- C3: the translation filter also refuses request-metadata `files` and an
  `<attached_files>` block replayed into user text. Open WebUI 0.13.3 removes
  `messages[].files` before filters run, so such API references are ignored
  and never reach the model; documented as a limitation with
  normalization-aware tests.
- D7: document that a stopped translation is shown as finished because Open
  WebUI skips filter outlets on cancel.
- B2: `bc250 health` and `bc250 maintenance status` warn when a managed
  document corpus exists and `owui-backup-documents.timer` is not enabled;
  timers are still never enabled by an upgrade (bounded
  maintenance-companion thaw/refreeze).
- Remove WIP-era release-state assertions from the upstream-runtime contract
  test; release identity consistency stays with the documentation contract.
  The stale check failed the advisory CI report after 0.20.0-6 finalization.
- Escape scriptlet names in spec comments (`macro-in-comment`) and add
  narrow rpmlint filters for the private rpm-state transaction marker
  (`%pre install`, `%posttrans rm`, `%postun rm`).
- Correct the third-party notice to the shipped governor v0.4.15 commit and
  add a regression test binding the notice to the runtime pin.
- Currentize 0.20.0-6 status wording in README, TLDR and INSTALLATION; mark
  the Ollama 0.40.15 lane-settings review as open rather than performed.

## 0.20.0-6 - 2026-11-09 (DEVICE accepted 2026-11-10 with limitations, DEC-056)

- Stage Open WebUI 0.13.3 (OCI index digest pinned), including the upstream
  escaped-punctuation `grep_knowledge_files` fix (#33936, `ad95407`). Retain
  the Tika 4 extraction shim after confirming the pinned tagged loader still
  returns placeholder text on semantically empty extraction; live verification
  of Knowledge scope, indexed document retrieval and upgrade migration remains.
- Stage Ollama 0.40.15 (exact upstream AMD64 `.tar.zst` SHA-256) with the
  existing four-lane Vulkan, parallelism, KV-cache and keepalive policies.
  Newly tagged runtime behavior needs an exact-device smoke; post-release
  unreleased llama.cpp fixes are not included or presumed effective.
- Stage tagged Cyan Skillfish governor 0.4.15 with the upstream render-node
  udev alias and matching unit device dependency, preserving 350–1850 MHz,
  voltage, thermal and normal boot policy. Add RPM udev rules reload/trigger.
- These are new `0.20.0-6` SOURCE bytes; no BUILD/DEVICE gate is transferred
  from 0.20.0-5. The spec and release contract now select Release 6.
- Ship two opt-in, administrator-private DE/FR Documents/RAG testing recipes with
  the same packaged Gemma E4B base and no bundled Knowledge IDs or corpora.
  Operator GUI binding and actual live chat-level isolation must be tested.
- Carry the provisional Block 33 r1 C3 translation attachment API rejection
  failure as a DEVICE regression, not an assumed 0.13.3 fix.
- Keep kernel selection dynamic (`uname -r` for patch rebuilds); kernel/ROCm,
  Mesa testing upgrades, MTP parallelism and CUDA/CPU-core unlocks are not promoted.


## 0.20.0-5 - 2026-11-06

- Carry forward the frozen 0.20.0-4 K6 Documents/RAG and evaluator changes without retroactively treating that candidate as BUILD/DEVICE accepted. `0.20.0-3` remains the accepted DEVICE predecessor.
- Harden translation integrity, managed document revision/Knowledge cleanup, model-source and visibility/required classification workflows, and Agent/warmup/profile/safe-power behavior. Preserve production model-role defaults and frozen MTP runtime.
- Prune redundant experiment identities without deleting installed models; stage optional LFM3 and role-specific comparison models. No model is promoted without DEVICE evidence.
- Add fail-closed Knowledge-aware upload pruning, verified managed-document backups and optional Pi export, safer SQLite recovery and Pi pull/shutdown/readiness examples. Off-device backup, restored-secret recovery, real WOL and shutdown policy need DEVICE validation.
- Synchronize current operator/development/frozen-component documentation.
- Replace the Pi backup pull example with a mirror plus hardlinked dated snapshots. Pi storage now grows with distinct archives instead of retention × the BC-250 set. An archive whose sidecar is not yet published is skipped rather than failing the pull. Ship Pi `bc250-pull-backups` (weekdays 18:20) and optional `bc250-request-shutdown` units as examples.
- Stage backups outside the read-only export scopes, publish each sidecar last and clean up stale stages.
- Corpus backups now:
  - check free space;
  - skip an unchanged corpus after re-verifying the newest archive;
  - retry when documents change during the archive.
- Prune dry runs now read the same Knowledge inventory as real runs, so the reviewed plan matches the deletions.
- Remove the unused share copy of the Ollama profiles.
- The installer verification now includes the documents backup timer.
- Upgrades still do not enable new maintenance timers, which is accepted during development (DEC-054). After upgrading, rerun `sudo bc250 maintenance setup` to enable `owui-backup-documents.timer`.
- Secrets escrow remains a documented manual step.
- Add hermetic behaviour tests for:
  - the config backup→restore round trip;
  - the Pi pull;
  - corpus backup and restore;
  - prune dry-run fidelity;
  - installer/contract baseline equivalence;
  - timer-list agreement.
- Deferred findings are listed in `development/OPEN-FINDINGS.md`.
- SOURCE release only: the authoritative GitHub RPM BUILD and exact-RPM DEVICE acceptance are separate gates. `0.20.0-3` remains the last DEVICE-accepted package.

## 0.20.0-4 - 2026-11-05

- Promote the package-owned Open WebUI Documents/RAG default from dense K4 to dense K6, keeping Gemma, Jina v5 small, 1500/200 token chunking, threshold zero and all non-RAG roles unchanged. Qualification on the exact installed RPM remains outstanding.
- Harden the use-case evaluator against unsafe cross-field digit-separator removal, preserve numeric magnitude and currency display equivalence, enforce strict raw JSON only for declared contracts, and reject length-terminated use-case output as completed. Keep repetition and partial-output diagnoses distinct.
- Add focused positive/adversarial SOURCE tests, including repeated desired-state application, numeric/identifier boundaries, strict JSON and translation locale regressions. More extensive semantic-office oracles remain follow-up work rather than a release prerequisite. The benchmark retrieval-control audit is aligned to K6; historical K4 comparison arms are preserved.


## 0.20.0-3 - 2026-11-01

- Finalize the corrective 0.20.0 respin after the 0.20.0-2 DEVICE long run and focused Qwen sampler A/B. `0.20.0-3` is the selected SOURCE candidate; BUILD and exact-RPM DEVICE acceptance remain separate.

- Correct the installed quality-campaign Tika interface after 0.20.0-2 DEVICE testing showed that an ordinary operator invocation cannot see the rootful Quadlet container namespace. `campaign tika-extract` remains operator-owned and now bridges only its Podman access through the package-supported rootful boundary, keeping evidence files unprivileged while Tika remains private.
- Separate translation clock preservation from generic numeric preservation in the benchmark oracle. Locale-equivalent forms such as `18:00` and French `18h00` now compare by semantic clock value while identifiers, currency/percentage literals, modality and standalone numeric values remain strict.
- Reuse one shared translation-preservation helper across direct and Open WebUI qualification and reuse one semantic-time extractor across translation/RAG acceptance, removing duplicated evaluator code without changing the runtime fail-closed translation guard.
- Keep Qwen Advanced on the existing `think=true`, `temperature=0.7`, `top_p=0.8`, `top_k=20`, `min_p=0`, `presence_penalty=1.5`, `repeat_penalty=1.0` policy. A focused 72-vs-72 Advanced DEVICE A/B against the upstream-aligned `1.0/0.95` sampler reduced the aggregate tail rate from 62.5% to 51.39% but did not improve the dominant `advanced-constraint` family, slightly regressed `advanced-insufficient`, and worsened p95 latency/reasoning size; both arms were 72/72 semantically correct, so the candidate does not justify promotion.
- Deliberately thaw/review/refreeze the four stable frozen components: coding-agent now validates Agent model registration before sending source, maintenance pruning reuses the protected package Open WebUI credential instead of storing a second key, OCR exposes read-only status/help, and MTP receives user-facing clarification without runtime changes. Archive-only history remains untouched.
- Refresh current operator documentation around normal day-to-day use, installation success criteria, protected credentials, reset consequences, specialist-tool opt-in boundaries and current interim DEVICE and finalized SOURCE state without reducing historical or engineering detail.

## 0.20.0-2 - 2026-11-01

- Correct the Office - Generalist acquisition defect found on the first 0.20.0 DEVICE convergence: Ollama 0.40.13 rejects AtomicChat's `AD-Q6_K` registry tag because the GGUF is stored under a shard-style repository directory.
- Switch only that candidate from Ollama-managed registry pulling to BC-250-managed Hugging Face acquisition of the exact nested Q6_K GGUF, preserving local SHA-256/state provenance before Ollama registration.
- Extend the shared model source contract with an optional safe relative `remote_path` for manager-owned repository files whose remote location differs from the canonical local basename; bind download, online SHA lookup and source-state drift detection to that path.
- Keep the Generalist model ID, selected weights, runtime sampler, `think=false` request policy, 4096 output ceiling and all other 0.20.0 product behavior unchanged. `0.20.0-1` remains BUILD evidence only and is not DEVICE-accepted.

## 0.20.0-1 - 2026-10-31

- Start the new product-version line at `0.20.0-1`: `Version` now tracks BC-250 product milestones and RPM `Release` restarts at `1` for a new version; exact `0.14.1-1.13` remains the accepted predecessor baseline.
- Refresh the role-specific model campaign against the 2026-10-31 upstream landscape: add official LFM3, Nemotron 3.5 Bolt, Index-Translate, LFM3-VL and Spark-X2.6 candidates together with bounded community/uncensored controls, while retiring nine experiments that no longer answer a live product question.
- Add `Office - Generalist` as a curated 0.20.0 candidate backed by AtomicChat's uncensored Nemotron 3.5 Bolt E4B Q6_K; keep Qwen3.5 9B as the Advanced/Higher Quality implementation and preserve the accepted reasoning-enabled role.
- Integrate reproduced Qwen Advanced DEVICE research by keeping `think=true` and changing only request-level `presence_penalty` from `0.0` to `1.5`; two independent intervention batches were 14/14 PASS, while `think=false` remains rejected by deterministic constraint failures.
- Retain Ornith as the Agent default and make the canonical Bash qualification prompt contract-first: raw Bash only, no Markdown/backticks/fences/labels, exact `#!/usr/bin/env bash` first line. The final DEVICE closure passed the canonical Bash/Python/JSON mini-regression 3/3 with only the Bash wording changed.
- Preserve the current Translate-Gemma model and fail-closed semantic authority; carry the three confirmed recommendation/negation/prohibition failure families into shared direct/Open WebUI regressions rather than restarting the retired EuroLLM comparison. Final DEVICE closure confirmed end-to-end withholding for the newly added temporal-polarity and prohibition→no-obligation failures.
- Add external-data quality-campaign infrastructure for corpus inventory, Tika extraction scoring, gold-evidence validation, retrieval-only comparison/freeze and fixed-evidence replay without packaging the real PDF corpus.
- Harden the new campaign evidence contracts before DEVICE use: require every retrieval ranking row to name its exact arm, reject schema-invalid corpus scalar/null forms consistently at runtime, and reject non-local retrieval fixture identities before comparison/freeze.
- Keep the 1850 MHz normal hardware ceiling. DEVICE A/B showed ~9% prefill gain but ~1% decode gain at 2000 MHz with materially higher power/temperature and a heavy-prefill thermal cutoff, so 2000 MHz remains operator-test-only.

## 0.14.1-1.13 - 2026-10-31

- Carry forward the fully DEVICE-accepted 1.12 dependency/runtime baseline unchanged while hardening the Open WebUI/Tika ingestion boundary: missing, blank or `<No text content found>` extraction now fails with explicit no-usable-text guidance instead of being stored as successful knowledge content.
- Preserve useful Open WebUI migration provenance across RPM upgrade by capturing a reliably knowable previous runtime version before the migration hold stops the old service, and consume that capture only after the stopped-state rollback snapshot is verified.
- Distinguish proven package-originated Modelfile updates from local/unknown runtime drift: RPM `%pre` records hashes only for Modelfiles that still match the previously installed package, `status` reports those sole-definition changes as `PACKAGE UPDATE PENDING`, and unresolved or operator-modified state remains `DRIFT`.
- Clarify optional-model reconciliation UX: the installer now says it may review, reconcile or install optional models, explains that validated model data is reused, and reports package-update and local-drift counts separately.
- Make duplicate Knowledge ingestion an explicit expected policy outcome in reusable dependency-depth tests and present a clearer duplicate-content reason while preserving the original document. Retain the corrected Tika Markdown marker normalization and unambiguous XLSX oracle.
- Refresh current operator/development documentation for exact 1.12 DEVICE acceptance and the bounded 1.13 package-hardening/UX candidate; keep the 1.12 dimensional revalidation, `NOT CHECKED`, support-bundle verification and internal-vs-operator evidence wording patterns.

## 0.14.1-1.12 - 2026-10-30

- Update the package-qualified application stack to Ollama 0.40.13, Open WebUI 0.12.5 and Apache Tika 4.2.0-full with exact Ollama payload checksum and immutable container-image digests; keep governor 0.4.14 unchanged.
- Preserve the established four-lane Ollama topology, Vulkan/iGPU selection, context/KV-cache profiles, model set and retrieval tuning; treat new LFM3 support as runtime capability only, not model promotion.
- Audit the exact 0.40.13/0.12.5/4.2.0 settings surfaces: retain the proven Ollama lane controls without speculative automatic-fit/queue/load overrides, keep Tika on its safer stock 4.2 server defaults behind the private container boundary, and reserve broader Open WebUI administrator/prompt-policy changes for separate evidence.
- Integrate Open WebUI 0.12.5 policy changes explicitly: disable administrator cross-user chat access/export, OpenAI passthrough, upstream version checks and embedding/reranking remote-code trust; keep the existing local/offline feature surface fail-closed.
- Make the Jina query/content prefixes authenticated persisted desired state now that Open WebUI 0.12.5 exposes them through the retrieval API, while retaining the same fresh-database bootstrap values. Pin the new large-document embedding save buffer to 1000 chunks and keep request batch size 1, synchronous embedding and one concurrent request for predictable BC-250 memory use.
- Refresh Tika package-gate qualification to 4.2.0 and make the deterministic `/tika` extraction marker version-neutral; retain the private non-host-published container boundary and avoid an unnecessary `/unpack` compatibility shim.
- Make the post-build advisory suite genuinely unprivileged-hermetic after the first 1.12 GitHub run exposed host-path leakage: sandbox installer runtime/Hugging Face cache paths in tests and unit-test privileged status/token-validation branches without depending on the runner UID.

## 0.14.1-1.11 - 2026-10-30

- Keep current package-owned Modelfiles canonical as `experiments` while retaining cheap read-only normalization of the former `experimental` spelling only for persistent operator-owned Modelfiles; restore retired/archive Modelfiles unchanged for provenance.
- Explicitly thaw/refreeze the frozen MTP input surface to remove the remaining `qwen35-9b` convenience alias and require exact catalog IDs without changing MTP runtime/lifecycle behavior.
- Make revalidation and support-bundle outputs operator-ready: export mode-0600 archives to the invoking working directory by default (or an existing `--output-dir`) without mutating the destination directory, while retaining protected internal revalidation history.
- Harden diagnostic evidence: publish endpoint `.json` only after validation, use `.error.txt` for failed/non-JSON captures, separate final revalidation completion/infrastructure/model-quality/product-integrity/topology-restoration/coverage dimensions, exclude transient progress files from final evidence, and align human summaries with machine state.
- Define `nonthinking-first-pass` as an explicit generation-benchmark `think=false` request; preserve and diagnose literal provider `<think>` contamination rather than silently rewriting raw benchmark evidence.
- Align current operator wording around model quality, translation integrity, topology restoration and unavailable reboot diagnostics; keep the post-1.10 workbench state distinct from exact 1.10 device evidence.
- Add runtime support-bundle export/evidence regression coverage: preserve existing operator-directory ownership/mode, keep exports operator-readable at mode 0600, require every published/archived JSON payload to parse, record inactive endpoints as `.error.txt`, and replace ambiguous `self-verified` completion wording with explicit archive/checksum and JSON-evidence validation results.
- Tighten the Fedora GitHub build workflow: avoid duplicate feature-branch push/PR runs, cancel superseded CI but never explicit workflow-dispatch authority runs, disable checkout credential persistence and DNF weak dependencies, cap job runtime, remove repeated lint/hard-gate tests from the post-build advisory phase, stream advisory failures, and clear the persistent rpmlint changelog warning.

## 0.14.1-1.10 - 2026-10-30

- Replace scattered package-model acquisition/capability facts with a declarative model catalog and schema-2 qualification profiles; packaged Modelfiles remain runtime-parameter authority.
- Make Open WebUI testing discovery and package benchmarks metadata-first, including explicit MiniCPM-V vision/OCR support, metadata-owned embedding/translation benchmark profiles, and package-owned category discovery with name heuristics retained only for unknown external models.
- Add consolidated `bc250 model inspect MODEL --json` / `--effective --json` state, ownership-aware `model remove --explain`, and verified provider-aware cleanup without direct deletion of Ollama shared blobs.
- Update the 1.10 Open WebUI pin from 0.12.3 to 0.12.4 while keeping Ollama 0.40.8, Tika 4.1.0-full, governor 0.4.14 and the existing appliance feature policy unchanged.
- Make pre-1.0 tracking-source semantics internally consistent: active model sources carry no stale package digest pin, schema-4 state separates configured moving refs from acquired byte identity, ordinary `apply` reuses a valid recorded artifact across pinned→tracking/ref migration, and only explicit `refresh` advances `main`/`latest` and records the new SHA-256. Ornith and Jina are migrated from legacy exact-revision pins to the same greenfield tracking policy; immutable revision+digest pinning remains the intended 1.0 stabilization mode.
- Tighten and centralize the metadata contract after the Batch 1-3 coherence audit: `cmd/model_contract.py` performs the semantic catalog/profile validation used by model management, Open WebUI and benchmarks; profiles require the complete role/qualification/exposure surface, catalog ownership must match provider semantics, and Agent preparation metadata is valid only for Agent-category models.
- Remove the historical LFM name-based generation latency exception: latency budgets now follow the resolved `think` request plus package reasoning policy/capability metadata, so the LFM2.5 8B `nonthinking-first-pass` challenger receives the normal non-thinking latency budget.
- Make Agent qualification scope machine-readable with `agent_validation=static-output-contract`; `tools=true` remains an intrinsic capability and does not claim that native Ollama `tool_calls` protocol execution has been device-qualified.

## 0.14.1-1.9 - 2026-10-25

- Unify standalone MTP candidates with the normal interactive model catalog: `bc250 model install` and installer Stage 7 now show indexed MTP state alongside Ollama models, while explicit MTP ID/index/range selection prepares and verifies the download-only GGUF without registering Ollama or starting llama.cpp.
- Preserve the MTP safety boundary: broad `all`, `recommended` and `production` installer groups never acquire MTP, generic combined `apply all` / `refresh all` remain MTP-free, and the standalone runtime/residency-isolation policy is unchanged.
- Harden Managed Documents multi-chunk normalization after 1.8 device acceptance found a semantically incomplete 9-chunk assembly: require deterministic per-chunk identity, reject duplicate normalized chunks, and fail closed when a single-language chunk drops critical legal/numeric/source identifiers so incomplete assembly never publishes a working draft.
- Make Agent-topology restoration transactional across document preparation, including the failure window immediately after entering exclusive Agent mode but before readiness is established; existing normalization/retry/interrupt paths continue to restore normal topology through the outer cleanup guard.
- Clarify interactive review outcomes without changing approval semantics: prompts state the effective-date/edition dependency before approval, and each reviewed draft ends with explicit `RESULT=READY|REVIEW_REQUIRED` plus `READY_TO_ACTIVATE=YES|NO`; command success still means the review interaction completed, not that readiness was granted.

## 0.14.1-1.8 - 2026-10-25

- Add Managed Documents v2: accept text-native PDF and DOCX sources through the same provenance/review/activation contract, normalize larger sources in bounded chunks with safe incomplete handling, expose richer review previews, and add concise lifecycle/corpus-health plus optional read-only Open WebUI Knowledge-sync status.
- Correct package revalidation v4.9 resource sanity so valid performance/telemetry measurements with output/thinking-budget-only `INCOMPLETE` results remain usable evidence; visible-answer quality stays a separate assertion and real infrastructure failure kinds still fail.
- Fix the device-confirmed `bc250 support-bundle` runtime-directory/archive naming defect and tighten privilege guidance, moved-command hints, command-specific model help, OCR/maintenance errors, destructive-operation help, Agent registration wording, public Open WebUI help, CU-manager examples and long human-readable status output.
- Include the post-1.7.1 terminal UX/Ruff corrections; keep Ollama/Open WebUI/Tika/governor versions, model selection, retrieval tuning, runtime topology and persistent state paths unchanged.

## 0.14.1-1.7.1 - 2026-10-23

- Greenfield the public command surface without migrating valuable state: replace `bc250 rag` with `bc250 document`, move specialist/qualification workflows under `bc250 advanced`, and keep existing `/srv/bc250-documents`, model-store and Open WebUI state paths unchanged.
- Consolidate agent/MTP handling around shared `list`/`status`/`prepare` semantics, retain explicit agent topology controls, and remove the duplicate local binary-RPM build path in favor of the SRPM-first release authority.
- Clarify repository ownership: move managed-document lifecycle/OCR into `cmd/documents`, static shipped configuration under `config`, MTP comparison beside its catalog, the CU compatibility patch under `packaging/patches`, document examples under `examples/document`, and reset under `cmd/system`.
- Make the visible retired-model terminology consistent, keep the full model catalog, and retain development history as engineering memory rather than volatile release authority.
- Fix internal document/model topology transitions to traverse the canonical `bc250 advanced agent` dispatcher and add exact cross-dispatch regressions so removed top-level commands cannot strand internal callers.
- Fix the relocated OCR helper's source-tree model-manager fallback, add an exact relocation regression, remove the redundant Open WebUI version constant, and refresh current operator wording around managed documents, Agent topology and 1.7.1 qualification.
- Correct OCR operator guidance so scanned-source OCR remains preprocessing into a reviewed `working/` draft with source provenance rather than bypassing the managed lifecycle into `active/`; clarify transactional activation wording without claiming crash-atomic filesystem semantics.
- Keep runtime/model/retrieval tuning unchanged; exact Fedora 44 build and exact-RPM device acceptance remain required.

## 0.14.1-1.7 - 2026-10-22

- Make managed RAG activation all-or-nothing for the requested batch: validate the projected active corpus before mutation, reject ambiguous same-family/language replacements, and roll back filesystem moves if activation fails.
- Make German the sole managed-corpus authority language for now; French is a translation of an exact German revision. New drafts use stable logical `document_id` plus source-derived `revision_id`, while legacy filename translation links remain readable only for upgrade compatibility.
- Harden managed RAG preparation/review/ingestion with truthful nonzero failure exits, topology-restoration failure reporting, draft-overwrite protection, real calendar validation, safe metadata round-tripping, symlink rejection, Open WebUI response-schema validation and persisted fidelity-review evidence.
- Improve `bc250 rag review`/`status` operator feedback with source-provenance, effective-date/edition/currentness/fidelity visibility and lifecycle validation health. Clarify that the curated managed intake remains PDF-only for now; Open WebUI/Tika continues to handle supported ad-hoc office-document extraction.
- Keep Ollama 0.40.8, Open WebUI 0.12.3, Tika 4.1.0-full, governor 0.4.14, model/retrieval tuning and the SRPM-first Fedora 44 release architecture unchanged.

## 0.14.1-1.6 - 2026-10-22

- Update Ollama from 0.40.6 to 0.40.8 using the exact generic Linux AMD64 payload SHA-256. Keep the established four-lane Vulkan/iGPU, context, concurrency, keep-alive, Flash Attention and KV-cache policies unchanged after reviewing the 0.40.7/0.40.8 upstream changes.
- Treat Ollama 0.40.7+ `renderer`, `parser` and `template_source` `/api/show` fields as additional diagnostic evidence for package/custom-model qualification; retain exact-device Vulkan and registration/restart smoke because the runtime also updates llama.cpp.
- Update Cyan Skillfish governor from 0.4.13 to 0.4.14 at commit `7b08fdcf542d1edd82f3a9077c902038019c9842`; retain the package's existing frequency/thermal/load/safe-point policy because upstream 0.4.14 is an error-handling/graceful-shutdown cleanup rather than a configuration-policy change.
- Update the pinned GitHub `actions/checkout` action from v6.1.0 to v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`) for the current safer fork-checkout behavior and dependency maintenance.

## 0.14.1-1.5 - 2026-10-21

- Refine `bc250 status` so a package-owned pre-convergence/publication hold is reported as `SETUP INCOMPLETE — package runtime convergence pending` instead of being collapsed into runtime mismatch/unavailable; retain strict warnings for real observed version/digest mismatches and expose the setup state in machine-readable `bc250.status.v4`.
- Fix guided-installer Ollama version parsing so multi-line `ollama --version` output cannot turn transient connection wording such as `instance` into a fake observed version; accept only one normalized semantic version or report `unknown`.
- Add four optional challenger profiles without changing production/recommended defaults: LFM2.5 8B A1B Q6_K_XL, LFM2.5 24B A2B Q3_K_XL on the exclusive agent lane, the existing HauhauCS Gemma 4 12B Q4_K_M with pinned provenance/explicit renderer-parser metadata, and MiniCPM-V 4.7 1B as an Ollama-managed document-vision experiment.
- Keep Tika as the supported production document parser; the new vision challenger is experimental and does not replace the reviewed RAG/extraction path.
- Keep the 1.4 SRPM-first authoritative build architecture unchanged, improve its rebuild summary to show actual published binary RPM names, and add machine-greppable per-stage timing for preflight/source/freeze/SRPM/rebuild/payload/rpmlint/evidence plus RPM `%check`.
- Carry forward the exact 1.4 device campaign as baseline evidence: Blocks 1-3 proved install/reboot convergence, 40/40 routing, Ollama 0.40.6 lane/registration persistence, Open WebUI 0.12.3 desired-state/idempotence, managed RAG lifecycle, 3/3 packaged RAG, 12/12 canonical DE↔FR translation, 6/6 production use cases and raw Advanced `6144 -> options.num_predict=6144`; those PASS results do not transfer to changed 1.5 bytes.
- Preserve Ollama 0.40.6, Open WebUI 0.12.3, Tika 4.1.0-full and governor 0.4.13; no core runtime upgrade or graphics architecture change is part of this release.

## 0.14.1-1.4 - 2026-10-20

- Eliminate the duplicate authoritative Rust/governor compilation in GitHub release builds: build the frozen SRPM first, rebuild that SRPM once in an isolated temporary RPM topdir, and publish those exact rebuilt binary/debug RPMs to `dist/`.
- Make the distributed binary RPMs provably the outputs of the published SRPM instead of building one binary set for distribution and a second disposable set only for rebuild evidence.
- Preserve package `%check`, frozen Source0/spec verification, payload validation, blocking configured rpmlint, closed manifests, release evidence and explicit workflow-dispatch release selection.
- Make `make srpm` honor `RPM_TREE_TARGET` so the release path can create an SRPM from the frozen source/spec inputs without a preceding binary build.
- Move GitHub binary/SRPM/release-selection artifact uploads immediately after the hard release gate; run the advisory full quality report afterward so usable artifacts are exposed earlier without weakening validation.
- Remove the remaining Ruff `F841` unused assignment in the RAG transaction regression fixture.

## 0.14.1-1.3 - 2026-10-20

- Update Ollama from 0.34.4 to 0.40.6 using the pinned generic Linux AMD64 payload and SHA-256; keep the package's stock Vulkan/iGPU topology unchanged.
- Update Open WebUI from 0.11.4 to 0.12.3 using the pinned standard OCI index digest.
- Extend the release contract so both Ollama and Open WebUI runtime versions are checked against `config/runtime.env`.
- Explicitly keep new Open WebUI 0.12 network/tool surfaces disabled by default: direct integrations, tool servers/search, channels/encrypted channels, Apps, subagents, realtime voice, web search and Google Drive/OneDrive integrations.
- Preserve unknown/unowned task-configuration fields when converging package task settings so Open WebUI 0.12 schema additions are not erased.
- Retain the pre-existing stopped-state verified Open WebUI backup before migration; Open WebUI 0.12.1 introduced database schema changes, so device qualification must use that rollback boundary.
- Add exact-device upgrade evidence for Ollama 0.40 local-GGUF registration/registry uniqueness across restart, Open WebUI 0.12.3 knowledge/RAG behavior, and the 6144-token Advanced path reaching Ollama as `options.num_predict=6144`.
- Do not enable Open WebUI Skills/Tool Search merely because upstream added them; Skills can consume substantial prompt context in 0.12.3 and Tool Search remains outside the appliance contract.

## 0.14.1-1.2 - 2026-10-19

- Reconcile current release policy and operator guidance with the real blocking gate: Ruff, ShellCheck, scope/current-guidance, package `%check`, configured rpmlint, source/payload evidence and selected-artifact identity remain release blockers, while the broad deterministic suite remains additional quality evidence.
- Derive current NVR from authoritative release sources in validation scripts/tests, populate focused checks for active components, remove the editable handover checksum manifest, and add product-roadmap/release-candidate handovers.
- Keep the stock Fedora graphics architecture and runtime/model pins unchanged; no GFX1013/private-RADV/custom-kernel work is reintroduced.
- Strengthen RAG synchronization with behavior-level fake-API transaction tests, preserving upload-before-cleanup ordering and explicit `--prune` deletion semantics.
- Make RAG ingestion loopback-only by default; remote Open WebUI synchronization now requires `--allow-remote`, and confidential-corpus remote synchronization requires the additional `--allow-confidential-remote` acknowledgement.
- Reject symlink token/credential files across RAG, model, Open WebUI, benchmark, installer and verification surfaces while preserving private regular non-empty file requirements.
- Remove the duplicate internal `rag_import.py` command-line surface and the obsolete `bc250 doctor` compatibility alias; keep `bc250 rag` and `bc250 health` as the canonical public interfaces, with matching completion/documentation.
- Clarify the SRPM gate as an isolated-topdir rebuild in the release environment rather than overclaiming full dependency-closure/self-contained build proof.
- Expand the deterministic suite from 641 to 651 tests across 24 modules; exact GitHub/Fedora 44 build and selected-RPM device acceptance remain separate later evidence states.
- Close the remaining package-gate token-file symlink bypass by preserving path identity through qualification handoff.
- Promote the changed RAG/privacy and qualification tests into the bounded blocking RPM package-critical gate for this release line.
- Align active guidance on the product roadmap immediately after the stock-core baseline; simplification is opportunistic risk reduction, not a prerequisite phase.

## 0.14.1-1 - 2026-10-19

- Return the clean-core line to the normal RPM naming convention: `Version: 0.14.1`, first package `Release: 1`; future package-only revisions increment the integer Release.

- Clean the pre-release source tree around the 0.14.1-1 operating model: replace reconstruction-era active handovers/workbench guidance with release-oriented state, retain the full regression suite, restore the 175-test benchmark module, and keep a bounded package-critical RPM `%check` separate from advisory full-suite quality.
- Make installer test/runtime scratch state explicitly overridable without changing the production `/run/bc250-llm-server` default; isolate source-tarball fixtures from inherited build-helper environment.
- Assign the first clean-core release identity after integrated source validation; Ollama remains pinned at 0.34.4 and no device acceptance is implied by the source bump.
- Separate GitHub CI production from explicit release selection: normal push/PR runs remain CI evidence, while a deliberately selected workflow-dispatch run can emit `release-selection.json` as C9 artifact authority.
- Extend release evidence with Fedora/container/build-tool provenance without pinning the Fedora toolchain.
- Define `BUILD_DIR=/path` as the supported Make-level custom build-root interface; `BC250_BUILD_DIR` is internal to helper scripts.
- Harden the unreleased candidate gate against repeat build iterations: run Ruff/ShellCheck plus current-guidance/scope checks before source preparation/freeze, make configured rpmlint blocking after RPM construction, and keep only the broad behavioral suite advisory.
- Make GitHub/local Fedora build dependencies explicit for release-gate commands instead of relying on base-image composition, and remove Ruff FLY002-shaped literal-join fixtures from current Python source/tests.
- Reconcile current guidance after removal of the experimental GFX path: bounded cleanup is a transition task, while the product roadmap returns to local office RAG/document quality, German–French translation UX and polished local-assistant operation.

## 0.13.1-1.9 - 2026-10-11

- Fix the exact-device Secure Boot detector for EFI systems where `mokutil --sb-state` explicitly reports `This system doesn't support Secure Boot`: expose `disabled-unsupported`, allow GFX1013 preparation for that explicit disabled/unsupported state, and keep enabled or genuinely unknown states fail-closed.
- Fix non-root runtime-identity UX: `bc250 status`/`version` now report package-owned Open WebUI/Tika identity as `NOT INSPECTED (requires sudo)` instead of misclassifying root-Podman visibility limits as runtime drift; privileged status/doctor/verify retain exact version+digest checks.
- Keep the 1.8 Tika convergence/package-gate/provider/read-only benchmark fixes, GFX1013 profile v0.2.1-alpha, model/runtime/CU defaults, benchmark policy and default-OFF policy unchanged.
- Treat the exact 1.8 A1 as historical for this rebuilt package identity; capture a fresh 1.9 A1 before B/A2.

## 0.13.1-1.8 - 2026-10-11

- Fix upgrade convergence so `bc250 install` compares the live Tika version/image digest with the package pin and recreates `tika.service` only when the running container is stale; reachability is no longer reported as runtime convergence.
- Fix the authoritative Tika 4.1 package-gate smoke by using an extraction-safe deterministic marker and retaining the observed extracted text in defect evidence.
- Make GFX1013 build dependency checks provider-aware (including Fedora 44 `zlib-ng-compat-devel` satisfying `zlib-devel`) and make `prepare --check` aggregate independently discoverable blockers without mutation.
- Make `bc250 gfx1013 benchmark status [--json]` strictly read-only when no campaign exists so a status query cannot create/chmod package state or dirty `rpm -V`.
- Expose expected/configured and observed/live Open WebUI/Tika version+digest identity in machine-readable and human status/version output, and make `bc250 verify` validate package-owned runtime identity while keeping release qualification explicitly separate.
- Separate overall appliance health from optional GFX1013 readiness in `bc250 doctor`; normalize canonical NEVRA/epoch JSON fields and soften unavailable restart-helper/optional-catalog wording.
- Simplify the optional-model prompt and reduce RPM transaction setup guidance to one final `sudo bc250 install` action while preserving upgrade migration-safety messaging.
- Keep GFX1013 profile v0.2.1-alpha, lifecycle safety, benchmark policy, model/runtime/CU defaults and default-OFF policy unchanged.

## 0.13.1-1.7 - 2026-10-11

- Add a reboot-aware `bc250 gfx1013 benchmark` campaign for the accepted default-off profile: A1 stock -> B GFX1013 -> A2 restored-stock control, with exact package/kernel/model-digest binding and no automatic lifecycle transitions.
- Keep the performance screen intentionally bounded to Standard + Advanced by default, with optional Deep confirmation; capture cold load, TTFC/TTFA, prompt/decode throughput and run spread plus MemAvailable, swap, memory PSI, GPU clock/temperature, Ollama restarts and kernel GPU-fault signatures.
- Generate machine-readable `report.json` plus a concise `report.txt` comparing A1/B and A2 control drift; any automatic promotion signal is advisory only and GFX1013 remains experimental/default-off pending product-quality and operator review.
- Add `bc250 qualification list [--json]` across package-gate, resilience and GFX A/B evidence, including current/stale applicability where identity can be established.
- Add dry-run-first `bc250 qualification clean`: only terminal evidence can be selected, newest evidence per class is retained, incomplete/resumable campaigns are preserved, and cleanup refuses paths outside package-owned roots.
- Add `bc250 version [--json|--short]`, global `bc250 --version`, and packaged Bash completion for the supported multicall interface.
- Keep the 1.6 GFX1013 safety/rollback/Secure-Boot/runtime-guard architecture and all production model/runtime/CU defaults unchanged.

## 0.13.1-1.6 - 2026-10-10

- Harden the default-off GFX1013 lifecycle with explicit `DISABLED`/`PREPARED`/`PATCHED_BOOT_UNVERIFIED`/`ENABLED`/`STALE_KERNEL`/`ROLLBACK_REQUIRED`/`BROKEN` states, machine-readable status and exact package/kernel drift detection.
- Fail `gfx1013 prepare` closed when Secure Boot is enabled or cannot be established on EFI; the package deliberately does not automate signing keys or MOK enrollment for the locally built `amdgpu` module.
- Add non-destructive `prepare --check`, `disable --check` and `reset --check`, strengthen transactional prepare cleanup, and make recovery prefer a verifiable current-kernel stock BLS entry instead of blindly restoring an obsolete prepared-kernel entry.
- Pin the private RADV ICD to the package-private library, verify Vulkan exposes exact BC-250 PCI `1002:13fe` through RADV before enable, and persist Vulkan identity evidence.
- Guard the Ollama private-RADV override with the patched boot marker plus a privileged runtime identity/hash check so a later stock/stale kernel cannot consume the patched Mesa path.
- Roll back any prepared/active GFX1013 profile before RPM upgrade payload replacement; retain fail-closed stock saved/default + next-boot restoration for reset and final erase.
- Add `bc250 status --json` and read-only `bc250 doctor [--json]` for package, topology, resource, restart, GFX1013, Secure Boot and exact kernel-devel visibility.
- Upgrade the package-gate schema to v2 and bind gate/resilience evidence to the installed RPM, running kernel, qualification-relevant configuration and stable GFX1013 identity so stale PASS evidence cannot silently resume.
- Add one `make release-gate` entry point and use it from Fedora CI for Ruff/ShellCheck, authoritative RPM `%check`, configured rpmlint, binary payload validation and clean SRPM rebuild.

## 0.13.1-1.5 - 2026-10-10

- Add the default-off `bc250 gfx1013 {status|prepare|enable|disable}` lifecycle as package profile `v0.2.1-alpha`, pinned to `DryhoppedIPA/bc250-gfx1013-fix` `0.2.0-alpha` commit `d3e6dc062c34d2523db0abe5741d1f5b0dea00d9`.
- Carry package-owned patch and full-source SHA-256 manifests; select only the three V33 kernel fixes plus Mesa/RADV compute patch 0001, leaving mesh/task, 40-CU, FSR, tuning and unrelated toolkit changes outside this profile.
- Make `prepare` exact-kernel and transactional: verify the matching Fedora kernel SRPM, patch dry-runs, module SHA/vermagic/symbol-version ABI, pinned Mesa source, byte-for-byte stock module restoration and unchanged stock initramfs before staging a dedicated patched initramfs/BLS entry.
- Keep the exact stock BLS entry as the saved/default boot during preparation and stage the patched entry for one boot only; promotion is allowed only from the marked patched boot after private-RADV loader and Ollama restart checks pass.
- Scope private RADV exclusively to `ollama.service`; do not install global Vulkan environment overrides and refuse coexistence with a separate upstream GFX1013 environment generator/state.
- Make disable, factory reset and final RPM erase fail closed: stock saved + next boot must be restored and verified before the Ollama override, patched boot artifacts, private RADV or lifecycle state can be removed.

## 0.13.1-1.4 - 2026-10-10

- Add a package-owned authoritative package-gate capture workflow that derives PASS from exact candidate/installed RPM identity, package verification, restoration/topology, bounded Tika/RAG smoke, safety/secret checks, and a closed SHA256SUMS manifest; there is no operator result override.
- Add the package-owned resilience manager with separate lane and inter-lane barrier state, transactional exact managed-swap refresh, controlled SIGINT/SIGTERM restoration/evidence sealing, early resume identity revalidation, controlled evidence-gap handling, terminal DEFECT/SAFETY semantics, and Lane-26-only post-reboot retry behavior.
- Refresh the package-owned Apache Tika service to immutable `4.1.0-full` digest `sha256:d7607239d4e9c2dc1fd396f41a370576a334aef28f767e5bc5511247a1e1adf7` and bound qualification to service/API reachability, deterministic extraction, one RAG ingest/retrieve smoke, and cleanup.
- Clarify qualification reporting: distinguish BC-250 configuration reboot from OS/package restart state, headline mixed-quality completion without converting it to infrastructure failure, keep infrastructure/quality/product-integrity/restoration/coverage separate, and label sub-512 MiB-but-above-floor memory as PASS with tight diagnostic headroom.
- Preserve the 1.3 reproducible-build contract (UTC Source0 epoch, normalized archive modes, full `sources/` exclusion, ignored checksum sidecars, one authoritative deterministic `%check`, clean outputs, offline Cargo and clean SRPM rebuild gate) without weakening `%check`.
- Keep generation/resilience campaigns bounded and leave GFX1013, richer telemetry, fan-control, undervolt, power-cap and broad model-selection work out of this release.

## 0.13.1-1.3 - 2026-10-09

- Polish installer/status/revalidation UX from exact 1.2 device output: make pre-update reboot state explicitly pending, distinguish optional/unavailable model registration from selected drift, clarify conservative Open WebUI migration snapshots, remove duplicate credential wording, simplify completion commands, and make revalidation quality/product-integrity/resource-pressure wording easier to interpret.
- Make live SPI-routed CUs the operator-facing CU-capacity value and stop presenting kernel/RADV counters as meaningful capacity signals; when live routing cannot be detected, point operators to the live routing manager because additional CUs may be unlockable.
- Make Source0 reproducible across host timezone and irrelevant checkout-mode differences, exclude the complete local `sources/` cache, and ignore generated source-cache checksum sidecars.
- Refactor RPM validation so the normal build performs cheap preflight before `rpmbuild` and the complete deterministic suite once in `%check`; clean disposable RPM outputs before each build and require unambiguous current-artifact selection.
- Force the vendored Cargo build offline and add a release-only generated-SRPM self-contained rebuild gate from a clean temporary RPM topdir.
- Keep Ruff/rpmlint authoritative for their own generic rules instead of duplicating selected linter behavior in custom source validation/tests; retain package-specific invariants and high-value behavioral regressions.

## 0.13.1-1.2 - 2026-10-09

- Tighten semantic-equivalence acceptance so date/time/invoice normalization can satisfy only standalone semantic values; compound required phrases still require their surrounding semantics.
- Broaden firewalld HTTP publication verification to recognize direct TCP/80, ranges containing 80, custom active services, and accepting rich rules while keeping unknown service inspection conservative.
- Distinguish unreadable active-swap inspection from a known-empty swap set in status/verification; destructive swap resize/removal remains fail-closed.
- Clear the reported Ruff findings without suppressions: normalize one-line/semicolon statement style, return the final semantic identifier condition directly (`SIM103`), and restore import ordering in `tests/test_packaging.py` (`I001`), without changing runtime behavior.
- Keep the shared runtime-state helper as a private sourced `0644` shell library without a shebang, preventing rpmlint `non-executable-script` failures; install-manifest validation now rejects future non-executable payloads that carry script shebangs.
- Stop forcing a global UTF-8 locale in the Fedora CI job; package checks use explicit locale settings only where command semantics actually require them.

## 0.13.1-1.1 - 2026-10-08

- Close the Sidechat 15–19 optimization program without changing the qualified residency/lane/context/runtime defaults: keep 32K main context, q8_0 KV, parallel=1, flash attention, automatic num_batch, current full GPU offload, current keep-alive values, Deep pre-eviction and production model identities.
- Promote the independently qualified Documents/RAG retrieval breadth from Top-K 8 to `TOP_K=4`; reject the combined q4_0+TOP_K=4 candidate because Advanced/Qwen became unstable at the existing 6144-token reasoning ceiling under q4_0.
- Extend semantic optional-model status to the inactive Qwen embedding alternative and keep operator-added registrations informational rather than default-package drift.
- Harden benchmark/evaluator semantics: normalize unambiguous office date/time renderings and invoice identifiers, parse grouped citation membership, use required numeric-value membership instead of a last-number heuristic, preserve clean reasoning-budget exhaustion as INCOMPLETE and repetition as a quality defect, and keep task result/persistence authoritative over fleeting residency sampling.
- Distinguish nginx listener, Open WebUI backend and usable front-door readiness; HTTP 502/listener-only state is not ready. Verify zram through the active swap set rather than device existence alone, and parse actual failed systemd units.
- Add explicit non-interactive generation benchmark controls and capture starting MemAvailable, SwapUsed, memory PSI and per-lane Ollama residency in benchmark metadata; revalidation snapshots/checkpoints now retain memory PSI evidence.
- Correct generic CU documentation to require the highest routing profile proven stable on the individual board rather than treating 40/40 as a universal health target.
- Run deterministic repository tests module-by-module in the release validator so module-level mocks/environment changes cannot leak across the suite and slow/failing modules are identified directly.
- Keep Source0/workbench packaging clean after developer validation: recursively exclude pytest/Ruff caches plus `__pycache__`, `*.pyc` and `*.pyo` so developer metadata/bytecode cannot leak into release source archives.
- Harden destructive swap lifecycle operations: if the managed disk swap is active and `swapoff` fails, refuse resize/removal rather than unlinking or replacing the backing file.
- Harden firewall verification so protected internal TCP ports are detected when exposed through numeric ranges, active custom firewalld services, or accepting rich rules—not only exact port tokens.

## 0.13.1-1.0 - 2026-10-03

- Promote the exact-device-qualified 0.12.2 appliance line to the 0.13.1 release series while keeping Ollama 0.34.4, Open WebUI 0.11.4, Tika 4.0.0-full, governor 0.4.13, current model roles, live-CU architecture, RAG policy and structured-output policy unchanged.
- Set `PYTHONDONTWRITEBYTECODE=1` in the canonical `bc250` dispatcher so normal Python-backed product commands do not create unowned `__pycache__`/`*.pyc` files under package-owned `/usr`.
- Add bounded install/upgrade convergence cleanup for stale `__pycache__`, `*.pyc` and `*.pyo` files under `/usr/libexec/bc250-llm-server` and `/usr/share/bc250-llm-server`; no unrelated filesystem trees are touched.
- Replace misleading optional-model `MISSING`/false-`DRIFT` presentation with explicit `OPTIONAL` states for intentionally unselected models, suppress repair advice for those states, and preserve `DRIFT` when an explicitly selected model loses or diverges from runtime state.
- Treat source-graveyard Modelfiles as inert archive content: they are excluded from active model discovery and package installation, but a model that an operator manually registers is handled by normal Open WebUI testing-policy visibility rather than by graveyard/retirement inference. Explicit `sudo bc250 model purge-retired --yes` cleanup remains available.
- Add regression coverage for bytecode hygiene, bounded cleanup, optional-model state transitions and graveyard isolation without coupling tests to specific archived model identities.

## 0.12.2-0.8 - 2026-10-03

- Correct revalidation result semantics after the exact 0.7 fresh-device run: a six-phase run that finishes successfully remains `COMPLETED` when optional Agent coverage is `PARTIAL`; diagnostics, coverage, infrastructure, quality and restoration are reported independently.
- Separate raw translation quality from delivered-product integrity. The direct Translate-Gemma recommendation-strengthening defect remains visible, while an Open WebUI outlet that detects and withholds the unsafe translation is reported as a passing product integrity control instead of a second product quality failure.
- Simplify live-CU operator UX to the actual live-only architecture: report live routing, saved boot profile and boot-restore service; remove misleading `live manager not-found`/performance-profile wording and the last active patched-module compatibility warning.
- Clarify optional Agent verification as an inactive normal-mode lane, and make the installer completion block point to status/management commands rather than telling a fully configured operator to initialize Open WebUI or reinstall baseline models again.
- Audit the exact 0.7 fresh-install dependency closure. Use Fedora `git-core` instead of the larger `git` meta-package; retain Mesa/Vulkan, `umr`, Poppler and Hugging Face dependencies because they back active inference/verification, live CU routing, product RAG/document handling and reviewed model downloads.
- Remove a stale installed-doc reference to a 40-CU build cache, refresh quality/installation guidance with the exact-device findings, and keep runtime/model pins unchanged: Ollama 0.34.4, Open WebUI 0.11.4, Tika 4.0.0-full, governor 0.4.13, Advanced 6144 and Deep 2m.

## 0.12.2-0.7 - 2026-10-03

- Polish the greenfield RPM packaging: install the project and governor license files under distinct basenames, remove redundant Ollama sysusers group metadata, add actual-RPM payload assertions, and run CI `rpmlint` with a narrow documented appliance-policy filter. Normalize prepared SRPM source permissions, represent the tmpfiles-managed RAG document root in the file list, and keep the internal RAG importer non-executable.
- Remove the remaining model-manager migration shim and stale pre-greenfield command spellings from active scripts, tests and current documentation. The public interface remains `bc250 COMMAND`, with `bc250-cu-live-manager`, `bc250-40cu status` and `llm-run-diagnose` as deliberate standalone tools.
- Re-audit the package for removed replacement-AMDGPU assets, compatibility aliases, installed candidate screens, stale documentation paths and rejected EuroLLM experiment payloads. RAG remains a product workflow; engineering candidate screens remain source-only; EuroLLM remains graveyard-only.
- Refresh help text and operator documentation around the live-manager-only CU workflow, product RAG lifecycle, optional-Agent coverage, role-specific structured-output policy and the accepted Translate-Gemma modality limitation with fail-closed product guarding.
- Keep runtime/model pins unchanged: Ollama 0.34.4, Open WebUI 0.11.4, Tika 4.0.0-full, governor 0.4.13, Advanced 6144 and Deep 2m.

## 0.12.2-0.6 - 2026-10-02

- Consolidate the greenfield CLI around `bc250 COMMAND`: remove generated per-command `bc250-*` compatibility aliases, the former public RAG importer compatibility route, trivial model setup wrappers, the standalone temperature/LAN helpers and public memory/swap/Ollama-install/CU-status helpers. Keep `bc250-cu-live-manager` and `bc250-40cu status` as the deliberate CU interfaces; implementation helpers live under package libexec.
- Promote RAG/Documents to a product-relevant active workflow under `bc250 rag`; keep the importer engine internal, remove legacy `plan`/`sync` compatibility subcommands, retain Tika/embedding/examples/benchmarks, and keep RAG qualification in the active development scope.
- Stop installing engineering candidate-screen trees on production appliances while retaining current screens in the source repository. Move the rejected EuroLLM translation challenger fully to the source graveyard/retired catalog and remove its active experiment profile.
- Reduce installed package clutter: remove one-line model setup wrappers, stale documentation/install directories and obsolete public helper aliases while preserving the established FHS split between `/usr/bin`, private `/usr/libexec/bc250-llm-server`, immutable `/usr/share/bc250-llm-server`, configuration under `/etc`, and persistent state under `/var/lib`.
- Add the explicit `Office - Advanced Structured` Open WebUI preset on the production Qwen3.5 9B base. It preserves Advanced's 6144-token budget and sampler set but stores `think=false`; ordinary Advanced remains `think=true`. Standard and Documents strict structured output are qualified with exact schema `format` plus request `temperature=0.0` while preserving normal thinking; Deep is unchanged.
- Keep Open WebUI/Ollama payload translation generic. Open WebUI 0.11.4 already merges correctly placed request/model params and promotes `think`, `format` and `keep_alive` to the Ollama root while mapping `max_tokens` to `options.num_predict`; no `payload.py` policy patch or prompt-text JSON heuristic is introduced.
- Treat the package-default Ornith Agent as an optional add-on rather than a fresh-install prerequisite. Revalidation reports absent Agent coverage as `SKIPPED`/`PARTIAL` without failing core infrastructure; when Agent is installed its exclusive-lane runtime/topology checks remain authoritative infrastructure tests.
- Preserve the production Translate-Gemma role and fail-closed modality guard while documenting the native DE→FR recommendation-strengthening limitation (`sollten` may become `doivent`) as accepted rather than release-blocking. Move Apache-2.0 `exp-eurollm9b-instruct-2512-mradermacher-q4-k-m` to the source graveyard as closed comparison evidence: Round 1 fixed the `sollten` anchor but reproducibly regressed German `muss nicht` to English output, so production Translate-Gemma remains selected and no Round 2 is planned.
- Extend generation benchmark reporting with separate `cold_load_s`, 4K/16K target-vs-actual deep-context aggregates, thermal mean/min/max/first/last/drift summaries and selected-lane completeness checks. These remain measurement/coverage outputs, not synthetic device scores.
- Finish the guided installer footer as a compact `OVERVIEW` plus amber `NEXT STEPS` with CU routing, models, validation and benchmark entry points. Retain Qwen3.6 35B only in the graveyard/retired catalog; no unqualified replacement is promoted.
- Consolidate installed documentation into canonical operator guides (`INSTALLATION`, `HARDWARE`, `OPERATIONS`, `OPENWEBUI`, `BENCHMARKING`, `SECURITY`), promote the changelog and HTTPS example to first-class locations, keep packaging guidance source-only, and retire the obsolete optional GFX1013 compute-queue verifier/documentation path.
- Target RPM release `0.12.2-0.6`; Ollama 0.34.4, Open WebUI 0.11.4, Tika 4.0.0-full, governor 0.4.13, Advanced 6144 and Deep 2m remain unchanged.

## 0.12.2-0.5 - 2026-09-27

- Gate guided Open WebUI publication on authenticated package desired-state convergence: migration/backup first, local OWUI start for apply/status, then verified boot enablement and nginx publication only after package verification. Failed apply/status/enablement/publication remains held and is reported as retry-required instead of silently serving stale model/filter/function state.
- Correct Quadlet boot publication: `open-webui.service` is generator-created/transient and must not be passed to `systemctl enable`; install the Quadlet `[Install]` drop-in, reload the generator, verify `WantedBy=multi-user.target`, then publish nginx. Credential follow-up is skipped whenever convergence/publication failed.
- Persist a real Open WebUI `sk-...` API key for package maintenance instead of the temporary sign-in JWT. Reuse an existing user API key when present, enable API-key support only when the operator opts into the maintenance credential, create one only when absent, and migrate the package's own legacy session-token file only after explicit save-key consent.
- Raise the bounded Advanced candidate from 4096 to `max_tokens=6144` while retaining request-scoped `think=true` and the established sampler contract. Exact-device 4096 propagation was proven; 6144 requires focused stored/effective-request and completion-quality qualification. Clean reasoning-only ceiling exhaustion remains `INCOMPLETE`; repetitive reasoning remains a quality defect.
- Restore ordered, clause-local and polarity-aware translation modality integrity (including negated recommendations, no-obligation and same-clause modality order), bound German `nicht` ownership to each finite modal only until the next protected modal (with preceding negation reserved for participial forms such as `nicht erlaubt` / `nicht verpflichtet`), then fix the FR->DE false positive for faithful French positive `pouvoir` translated as German `kann/können/kannst/könnt` without weakening prohibition or strengthening/weakening checks.
- Record exact-device closure of the Tika 4 DOCX list investigation: genuine Word bullets serialize as `· item`, while headings, tables, list ordering and retrieved facts remain intact; no package rewrite is justified. Close the previously isolated title/tag persistence observation after repeated single-model and Advanced+Deep runs persisted both correctly.
- Preserve the qualified Deep design unchanged: verified pre-Deep task/embedding eviction, `keep_alive=2m`, second-request reuse, idle expiry and later task/embedding cold reload.

## 0.12.2-0.4 - 2026-09-27

- Repair revalidation semantic interpretation for grounded negative answers and FR→DE recommendation modality, classify reasoning-only output-budget exhaustion as `INCOMPLETE`, retain repetition as a separate defect class, aggregate direct/OWUI parity under one root cause, and separate run completion from Infrastructure / Quality / Restoration / Coverage.
- Record effective production-usecase controls (`think`, `num_predict`/max tokens, context and `keep_alive`) and surface compact failure/diagnostic context without changing the 128 MiB hard memory floor.
- Bound Advanced reasoning generation at `max_tokens=4096`; externally supplied exact-device evidence reports OWUI adapter propagation to Ollama `options.num_predict=4096` with no root-level `max_tokens`. The raw outbound capture is not retained in source, so release qualification keeps this as a no-regression check.
- Retire Qwen3.6 35B from the active candidate set, keep Qwen3.8 Unsloth pressure-heavy/admin-only, and align ISTA IQ3_S as the `think=true` quality/reasoning profile while IQ3_XXS remains the deployability profile.
- Restore migration-safe RPM `%pre` behavior: always request `open-webui.service` stop when persistent state exists, prove `ActiveState=inactive`, and fail closed before the new Quadlet can become restart-eligible.
- Add transaction-final `sudo bc250 install` guidance, verifier-derived final PASS/WARN/FAIL state, an explicit setup summary/reboot state, accurate optional-component terminology, optional-model drift counts, and clearer root/VG growth planning.
- Make CU health saved-profile/live-layout based instead of universally requiring 40/40: parse `BC250_WGP_MASKS`, compare all four configured row masks with live SPI masks, treat `--` as intentionally unselected, keep `D!` as a separate inconsistency, distinguish live/saved/boot/persistent states, and label RADV CU count diagnostic-only.
- Add the optional root-only Open WebUI maintenance credential (`0700` secrets directory, `0600` key), atomic no-overwrite creation, live authentication before `CONFIGURED`, automatic package-consumer discovery and explicit-token override.
- Add fail-closed pre-Deep task/embedding eviction through package-owned model-residency APIs and set Deep bounded idle residency to exactly `2m`; preserve four lanes, `OLLAMA_MAX_LOADED_MODELS=1`, and no generic scheduler.
- Make exact-device product/runtime qualification part of candidate acceptance, including browser UX, Advanced quality under the 4096 ceiling, Deep residency/UMA behavior, CU live-layout semantics, migration/runtime behavior, model quality and final restoration. Tika list extraction, intermittent multi-model tags and BTF-warning interpretation remain evidence-first investigations rather than speculative defaults.

## 0.12.2-0.3 - 2026-09-26

- Close the Open WebUI migration restart race by stopping an active OWUI service and removing its boot-enablement drop-in in RPM `%pre`, before the new Quadlet payload or any subsequent daemon-reload can make Open WebUI 0.11.4 restart-eligible. Guided `bc250 install` still creates/verifies the stopped-state rollback snapshot before re-enabling and starting OWUI.
- Make translation modality integrity clause-local rather than document-global, so recommendation/obligation and permission/obligation swaps across adjacent clauses are withheld.
- Treat single-separator three-decimal forms such as `1,234` / `1.234` as numerically ambiguous and require the complete interpretation set to survive translation; collapsing either form to `1234` now fails closed for percentages and currencies.
- Use neutral translation-integrity withholding wording for modality and literal/numeric failures, and make both direct and Open WebUI translation qualification reuse the runtime literal-integrity authority.

## 0.12.2-0.2 - 2026-09-26

- Complete the 0.12.2 translation-boundary repair: recognize full common French present/conditional forms used by recommendation, obligation, permission and prohibition checks, including `devrions`, `devriez`, `devons` and `pouvons`.
- Fix numeric integrity so leading-zero decimals such as `0.125` / `0,125` cannot be normalized to `125`; direct and Open WebUI benchmark paths now consume the package runtime numeric authority instead of carrying independent parsers.
- Make the direct Translate-Gemma benchmark consume the exact packaged system prompt and direction wrappers, and classify recommendation/obligation failures as `modality` instead of `source-leakage`.
- Require `ordinary_user_visible` testing policy values to be real JSON booleans.
- Align automatic Open WebUI migration snapshots with documented full-state semantics by preserving ACLs, xattrs and numeric ownership; document verified restoration and SELinux relabeling.
- Clarify that the runtime translation filter validates identifiers, currency/percentages and bounded modality while date semantic preservation remains qualification coverage.

## 0.12.2-0.1 - 2026-09-26

- Advance the next device candidate to Ollama 0.34.4, Open WebUI 0.11.4 and Cyan Skillfish governor 0.4.13 while retaining Tika 4.0.0-full, the standard Open WebUI image, Mesa/Vulkan, the four-lane topology and `OLLAMA_MAX_LOADED_MODELS=1`.
- Make Open WebUI upgrades rollback-safe: an RPM upgrade with existing OWUI state holds boot enablement, and the guided installer must stop OWUI, pass SQLite integrity, archive the complete persistent tree, validate archive paths/content, create and verify a SHA-256 sidecar, then re-enable/start the new image.
- Harden DE↔FR translation modality with explicit `sollte`/`devrait` recommendation examples and classify recommendation→obligation drift as `modality` rather than `source-leakage`.
- Move production Advanced to a reasoning-enabled Qwen3.5 test candidate (`think=true`) while retaining the existing sampler policy; the new device gate decides whether this quality tradeoff remains.
- Reduce the pressure-heavy Qwen3.6 35B and Qwen3.8 27B Unsloth experimental profiles from 16K to 8K, retain distinct ISTA quality/deployability profiles, and add package-owned role/profile metadata so specialized translation/OCR models are qualified by intended role.
- Retire experimental Gemma4 26B after repeated arithmetic/template failures and output degeneration, and retire the LFM 8B comparison translator after it reproduced the production recommendation→obligation failure; neither remains an active candidate/rollback path.
- Make pressure-heavy large-model OWUI surfaces admin/testing-only (Qwen3.6 35B, Qwen3.8 27B Unsloth and ISTA IQ3_S) while retaining IQ3_XXS as the ordinary-user deployability comparison. ACL convergence removes only the package-owned wildcard read grant from package-managed discovery records and preserves unrelated administrator grants.
- Normalize paired Markdown emphasis plus Unicode spacing/hyphen presentation before semantic literal checks so formatting-only differences do not inflate review/defect counts.
- Parallelize only independent read-only Ollama inventory probes, clarify live 40-CU routing versus optional persistent boot activation, centralize runtime version assertions, and advance revalidation metadata to v4.6 for the new candidate.
- Expand the next-release qualification contract around all curated OWUI stored records, effective outbound model parameters, exact browser journeys, reasoning persistence/background tasks, Tika 4 Markdown structure, structured outputs, large-library lookup and focused Vulkan/UMA restoration.

## 0.12.1-0.6 - 2026-09-25

- Make the pre-v1 model-visibility policy real for ordinary users: discover the current main (`11434`) and task (`11435`) Ollama inventories, create/update package-managed visible testing records with additive `user:*:read` access, remove only stale package-managed discovery records from successfully inspected lanes, and continue excluding embedding/agent lanes from normal chat selection.
- Keep Qwen embedded templates unchanged. Store qualified Qwen3.5/Qwen3.6/Qwen3.8 request defaults and qualification metadata in the existing `config/openwebui/models.json` authority; Open WebUI and production-mode generation benchmarks consume the same request policy, while request-level `think` remains outside Modelfiles. Open WebUI setup now fails closed when package model definitions put request-specific values outside `params.custom_params` (or testing-policy `custom_params`), including previously unknown direct parameters, so misplaced variables cannot silently stop propagating.
- Add bounded translation integrity protection after DE↔FR generation: fail closed for high-confidence recommendation/obligation or permission/obligation drift, lost explicit prohibition, and missing source currency/percentage/identifier values. Date semantics remain qualification coverage rather than a runtime literal check. Currency and percentage preservation compares normalized numeric values so locale-equivalent formatting or currency-code order does not create a false withholding. Expand focused regressions instead of changing the model.
- Improve diagnostics and support UX: `bc250 status` reports `/api/ps` residency per active lane and says reboot recommendation was `not checked` when the optional helper is absent; revalidation v4.5 reports exact installed NEVRA separately from target version; support-bundle captures are bounded by timeout and the produced archive/checksum set is reopened and verified before success.
- Report administrator-owned multi-model-chat state when Open WebUI exposes it, without reconverging administrator permissions. Keep the tested serialized compare behavior, `OLLAMA_MAX_LOADED_MODELS=1`, Deep `keep_alive=0`, normal topology, TTM thresholds, live 40-CU policy, RAG architecture and production model choices unchanged.
- Keep Qwen3.6 35B and Qwen3.8 variants experimental according to device evidence; do not adopt froggeric template repacking, do not promote IQ3_XXS after its arithmetic failure, and defer the optional two-host/model-only profile to a dedicated future release because networking/security/backup ownership would widen the product boundary.

## 0.12.1-0.5 - 2026-09-23

- Repair `bc250 rag prepare-batch` around native-reasoning models: use `/api/chat` with separated thinking, consume only terminal non-empty `message.content`, reject truncation/reasoning markers/outer fences, and run fidelity checks only on validated final Markdown. Preserve unique alphanumeric source identifiers and reject obvious reasoning contamination in `working/` or `active/` validation.
- Improve RAG lifecycle UX without weakening the human gate: expected scan/oversize cases are `DEFERRED` rather than generic failures, summaries separate prepared/deferred/failed counts, review numbering covers pending drafts only, metadata prompts expose the date-or-edition requirement, idempotent init reports converged state, status names `working awaiting review`, and missing/invalid collection diagnostics are explicit.
- Fix `bc250 revalidate status --raw` so the documented machine-readable key/value contract is actually forwarded; advance the command to harness v4.4 while leaving the already-qualified revalidation phases and evidence-bundle format unchanged.
- Make live 40-CU health the primary installer/operator state and optional persistent boot-module state secondary; label `active_cu_number` as non-authoritative for live routing and make the initial kernel plan say repository update evaluation occurs in step 2.
- Harden the GPT-OSS Deep system instruction against factual list-filling: when reliable recall is insufficient, return fewer items and state uncertainty instead of inventing plausible names. No sampling, context, residency, role or runtime-policy change is introduced.
- Align Open WebUI role/tool policy and model visibility for pre-v1 testing: Standard, Advanced, Deep and Translation answer without autonomous built-in knowledge/chat tools; Documents keeps knowledge retrieval as its dedicated product path; all models installed on the normal main/task Ollama providers are selectable for comparison; raw GPT-OSS retains `keep_alive=0`; translation prompts preserve legal/contractual modality.
- Record exact-installed 0.12.1-0.4 evidence as runtime-clean but release-blocked by the RAG preparation contamination and `status --raw` CLI defects; 0.5 requires focused preparation/CLI/UX retest rather than replaying the completed broad model qualification.

## 0.12.1-0.4 - 2026-09-23

- Promote exact-device-qualified Ollama 0.34.2 to the package runtime baseline using the exact Linux payload URL and SHA-256 instead of executing upstream install logic; preserve package-owned main/task/embedding/agent systemd topology and verify the three normal lanes report 0.34.2 after installation.
- Add the `bc250 rag` lifecycle command for local German/French/bilingual corpus bootstrap: three inbox lanes, local agent-assisted text-native PDF normalization into `working/`, interactive metadata review, provenance validation, explicit activation/supersession, status and safe incremental Open WebUI ingestion. Automation never promotes generated drafts directly to `active/`; scanned and over-limit documents are deliberately deferred to OCR/manual split review.
- Expand RAG metadata with document-family, authority-role, review and translation linkage while retaining the then-existing RAG importer plan/sync compatibility workflow. Normalize simple Markdown-escaped synthetic RAG markers so presentation escapes do not create false retrieval failures.
- Remove historical kernel-version warning ranges and follow Fedora's current supported kernel. Correct IOMMU diagnostics from a categorical hardware-failure claim to an outside-qualified-baseline notice, and add focused hints for conflicting tmpfiles/modprobe settings when live TTM limits differ from the required 4194304/4194304 profile.
- Keep production Open WebUI 0.11.3, Jina embedding, Deep `keep_alive=0`, current model policy and the proven 40-CU path unchanged; stock-AMDGPU/live-manager-only 40-CU remains a separate device experiment.

## 0.12.1-0.3 - 2026-09-21

- Keep the proven 0.12.1 model/runtime policy unchanged while improving operator-facing diagnostics and evidence collection.
- Hide the large optional-model catalogue on a converged installer run until the operator explicitly chooses to review/install additional models; noninteractive explicit selections remain supported.
- Add `bc250 support-bundle`, a root-only read-only redacted support archive with package/status/verifier/topology/CU/maintenance/resource evidence, `manifest.json`, and `SHA256SUMS.txt`; it intentionally excludes OWUI credentials, prompts/chats, uploaded document contents, database rows, identity SQL and backup contents.
- Advance `bc250 revalidate` to harness v4.3: final bundles include manifest/checksum evidence, raw combined systemd snapshots explain the expected inactive agent lane in normal mode, accepted context truncation uses policy-aware wording, and completed runs surface diagnostic counts alongside PASS state.
- Improve `bc250 status` by querying `/api/version` on the active Ollama lane and reporting Open WebUI HTTP readiness separately from unit activity.
- Clarify verifier completion when optional/authenticated checks are skipped instead of ending with an unqualified success sentence.
- Defer multi-model/compare policy changes, backup redesign, generic memory admission, RAG lifecycle tooling and broader security hardening until separate evidence justifies them.

## 0.12.1-0.2 - 2026-09-21

- Fix `bc250 revalidate` on 0.12.1 packages: the harness now reads the installed package-owned `VERSION` file instead of retaining the obsolete hard-coded `0.11.3` target.
- Install the package `VERSION` authority under `/usr/share/bc250-llm-server/VERSION` and reject missing or malformed version metadata before qualification starts.
- Keep the 0.12.1 Open WebUI ACL, Deep Reasoning residency, verifier, provenance and runtime behavior unchanged from 0.12.1-0.1.
- Keep Git-only `development/` memory outside deterministic release validation, move pre-v1 patch notes under `development/patchnotes/`, and remove duplicate documentation/version assertions that repeated existing release gates.

## 0.12.1-0.1 - 2026-09-21

- Fix ordinary-user Open WebUI access by converging authenticated-read (`user:*:read`) grants on exactly the six active office presets plus their five hidden production base overrides and the hidden task-model override. ACL convergence is minimum-required/additive: unrelated existing grants are preserved, including grants on inactive legacy records.
- Make `bc250-office-deep-reasoning` set `keep_alive=0`, implementing the exact-device mitigation that unloads GPT-OSS before background title/tag task-model cold loads and avoids the reproduced global-memory-pressure/OOM sequence. Standard and Advanced residency remain unchanged.
- Fix desired-state status so curated presets (`base_model_id != null`) are inspected through `/api/v1/models/export` while hidden base-model overrides (`base_model_id == null`) are inspected through `/api/v1/models/base`; unsupported response shapes now report an inspection compatibility problem instead of false mass drift.
- Distinguish model-preset and base-model-override diagnostics and add a compact healthy model summary without changing the working model import/apply semantics.
- Correct the CU live-manager third-party notice to the actually pinned `a929085d791f126ce76a60eb609610820fb08066` revision and validate the carried patch against the exact prepared upstream archive before RPM preparation.
- Move the durable 0.12.1 Open WebUI regression cases into the established `tests/test_openwebui.py` suite, including the exact 12 production IDs, active/hidden state drift, Deep keep-alive drift, additive ACL behavior, API-shape guarding and token-output hygiene.
- Preserve the accepted RAG/embedding/translation choices, topology, Tika limit, CU policy, maintenance policy, supported reboot path and other exact-2.4-qualified non-OWUI behavior. Exact 0.12.1-0.1 device qualification remains a separate release gate.

## 0.11.3-2.4 - 2026-09-20

- Patch the pinned CU live manager CPU-core-unlock reboot prompt to use `/usr/sbin/reboot` rather than the BC-250 device-proven unreliable `systemctl reboot` invocation; keep the interactive prompt and non-rebooting `--yes` behavior unchanged.
- Record exact installed 2.3 targeted operations acceptance: clean RPM verification, topology/status/verifier recovery UX, baseline-aware identity restore, Tika restart semantics, supported reboot reconstruction, live 40/40 routing and final authenticated 54/0/0 all passed.
- Tighten the package-owned Open WebUI product surface through the existing desired-state path: persistently disable Arena, keep the five production base models plus task model active but hidden from the ordinary selector, and converge local/offline application policy rather than relying only on fresh-database environment defaults.
- Bring persisted upload policy into authenticated apply/status ownership (`FILE_MAX_SIZE=128`, `FILE_MAX_COUNT=20`, package extension allowlist) and compare extension lists order-independently to avoid false drift.
- Preserve the existing Open WebUI provider/preset/task/RAG/translation architecture; do not add an Arena allowlist, model-order/default layer, extra provider/service or general configuration framework.
- Document pinned Open WebUI v0.11.3 OpenAI-style adapter limitations instead of carrying a BC-250-specific container fork: root `max_tokens` is not a reliable Ollama cap, reasoning-token accounting can be zero despite reasoning content, and length termination can surface as `finish_reason=stop`; package-owned hard caps use nested `options.num_predict`.
- Clarify exclusive-agent UX: Open WebUI remains reachable and may still list normal office roles while their backends are intentionally unavailable; restore them with `sudo bc250 agent-mode normal`.
- Close 2.4 as a source-validated release; exact installed 2.4 RPM/device acceptance remains a separate external gate.

## 0.11.3-2.3 - 2026-09-20

- Improve operations UX with actionable operator-overlay recovery guidance, separate local-maintenance and Pi/companion installer decisions, clearer agent transitions, an idempotent `bc250 agent-mode normal` convergence alias, and a topology-aware `bc250 status` summary.
- Preserve safe-power decision semantics while making local protected-port defer messages useful without exposing peer addresses.
- Make verifier degradation reporting distinguish root service failures from dependent unavailable checks; report skipped authenticated Open WebUI verification explicitly without turning optional credentials into failures.
- Make degraded status directly actionable with `sudo bc250 agent-mode normal`, include skipped checks in verifier headline totals, and use the same normal-convergence command in agent-mode guidance.
- Align swap runtime directory creation with the existing package/tmpfiles `0750 root:root` contract to remove intentional RPM verification drift after convergence.
- Clarify scheduled timer history and DRY_RUN prune counters while retaining current-invocation maintenance logs, private backups and fail-safe behavior.
- Make selective identity restore summarize strict integrity, baseline/new foreign-key state and rollback outcome without dumping unrelated pre-existing violations.
- Treat Tika exit status 143 as successful only for its expected SIGTERM/container-stop path so routine restarts do not create a false failed-unit event; unrelated abnormal exits remain failures.
- Avoid the BC-250 device-proven unreliable `systemctl reboot` invocation in package-controlled 40-CU enable/disable paths; retain the existing automatic-reboot contract but invoke `/usr/sbin/reboot`, matching the compatibility path proven reliable on hardware.
- Record exact-2.2 service-restart recovery, externally verified LAN isolation and successful reboot persistence through the supported `reboot` path; do not infer a root cause for the separate `systemctl reboot` crash path beyond the invocation-specific evidence.
- No MTP, RAG, translation, Pi/companion architecture, 40-CU routing policy, or production-model change is introduced. RPM/SRPM build and exact installed-2.3 acceptance remain separate external gates.

## 0.11.3-2.2 - 2026-09-20

- Turn the completed MTP campaign into a small package policy without another framework: the existing MTP TOML catalog now carries `role` and `recommendation` metadata, and normal list output shows the policy alongside the existing disabled/download-only state.
- Set `qwen3.5-9b-mtp` to 16K/draft 2 as the primary fast model, `qwen3.8-27b-ymq-xs-ti-mtp` to 8K/draft 1 as the primary general 27B, and retain HauhauCS Qwen3.8 27B at 8K/draft 2 as the specialist alternative.
- Retire `qwen3.6-27b-mtp` from active MTP discovery because the optimized Qwen3.8 choices now provide better package-facing throughput/headroom/completion efficiency; preserve its exact historical definition in the source-only graveyard. The 35B-A3B stock-envelope failure remains retired.
- Remove ambiguous 27B convenience aliases from `bc250 run-mtp` instead of silently retargeting them after the preferred 27B changed. The unambiguous `qwen35-9b` alias remains for interactive use; recorded evidence should use exact IDs.
- Record the corrected final RAG scoring: Gemma E4B 94/96 overall versus Qwen 9B 93/96 under the fixed retrieval campaign, with Gemma remaining `bc250-office-documents`. The 27B IQ3_XXS 5/5 result stays explicitly partial-before-resource-abort and does not reopen the production RAG decision.
- Keep qualification machinery bounded: no recommendation engine, benchmark-result ingestion, second catalog, automatic promotion/retirement, new RAG residency harness or universal 512 MiB policy is introduced.
- Make repeated local RPM regeneration cheaper without changing package semantics: `scripts/ci-local.sh` defaults to Podman `--pull=missing`, accepts `BC250_BUILD_IMAGE` / `BC250_BUILD_PULL_POLICY`, and skips `dnf install` when a prebuilt builder already contains the required packages. `make clean` remains the normal way to preserve verified upstream source caches.

## 0.11.3-2.1 - 2026-09-20

- Carry the 1.8 support/power fixes forward unchanged into the new release line; no service-topology, production-model, unattended-power-policy, governor/CU, hard-memory-floor or MTP-default change is introduced.
- Complete the RAG tooling integration without growing a second framework: direct RAG evidence now exposes `language_measurable` alongside `language_ok`, while retaining the existing compatibility state; documentation explains that `numeric_values` handles numeric equivalence and existing required/alternative terms express mandatory units or qualifiers.
- Clarify RAG resource semantics: the chronological start/min/end delta is session evidence and may include initial model load, so it is not presented as workload-only resident-memory drift. Existing telemetry, residency snapshot/restore and thresholds remain unchanged.
- Record the final Qwen3.8 27B IQ3_XXS 16K follow-up supplied from BC-250 testing: 5/5 early RAG cases were correct with citations, but MemAvailable progressively fell to about 0.28 GiB before the safety harness aborted; unloading recovered about 13.8 GiB. The same verified model/GGUF remains experimental and bounded to 8K; no duplicate `-8k` identity is added.
- Keep `bc250-office-documents` / Gemma E4B as the production document/RAG default on the 16 GiB profile. Qwen 9B remains the separate higher-quality general-office role; five 27B cases are not treated as broad quality qualification.
- Fix secondary model-manager drift: the installed operator Modelfile template now teaches canonical `experiments`, while historical `experimental` metadata remains readable; make the development CLI contract versionless so it does not become stale on every release.
- Apply the existing private credential-file boundary to Open WebUI benchmark `--token-file` inputs as well: require a non-empty regular file with no group/world access, matching the importer/setup/verifier behavior.
- Do not add the proposed dedicated long-residency benchmark/subrun accounting layer, a second watchdog/telemetry implementation, a new unit-policy schema or a global 512 MiB benchmark failure gate. The completed model-selection campaign and current shared primitives do not justify that maintenance cost.

## 0.11.3-1.8 - 2026-09-20

- Fix the real-device safe-power failure found on installed 1.7: `ss -Htn` endpoints are parsed from the last two fields so an active local SSH session now defers shutdown instead of letting poweroff begin. Power actions use non-blocking systemd requests so the oneshot decision service can finish cleanly.
- Make Pi forced-command shutdown compatible with that SSH guard without weakening it: only the authenticated companion control connection is exempted, the tuple must be found exactly once, configured safe-power/WOL policy is preserved, and any second SSH session, UI/Ollama traffic, protected outbound traffic or active maintenance still defers.
- Fix `bc250-40cu status` / `verify` returning failure solely because persistent 40-CU boot activation is intentionally disabled; live 40/40 routing remains the operational authority.
- Improve model-manager UX discovered during operator use: correct the old `install --all` hint to `apply all all`, explain category `all` versus selection `all`, and reject visible regular files in `/etc/bc250-llm-server/models.d/` that lost their `.Modelfile` suffix instead of silently ignoring them.
- Improve operator status UX: standalone MTP inventory no longer repeats its heading and uses `FETCHED, VERIFIED` / `NOT FETCHED`; protected storage is reported as protected rather than `0`; Ollama version probing follows an active lane; normal-mode agent wording no longer presents intended conflicts as an error.
- Make maintenance status show whether warm-up/night-power are enabled or merely configured, and render sub-MiB prune sizes as B/KiB instead of misleading `0MiB`.
- Change the existing `exp-qwen38-27b-ista-gsq-rco-iq3-xxs` experiment from 16K to 8K context after sustained RAG evidence reached the low-memory safety boundary. The model ID, source GGUF/checksum, sampling and opt-in role are unchanged, so verified source bytes can be reused.
- Record installed 1.7 support/maintenance evidence. Model unregister/re-apply blocks 6/7 were not product failures; their first harness used unprivileged `-f` checks below protected `/var/lib`. Real power/WOL testing remains pending this fixed release.

## 0.11.3-1.7 - 2026-09-19

- Fix `bc250 status` mode derivation: the summary now reuses `bc250 agent-mode status` semantics and can report normal, degraded, stopped or exclusive agent mode instead of calling every agent-inactive state normal.
- Enforce the package credential-file boundary consistently: RAG `--token-file` and Hugging Face model-manager `--token-file` inputs must be non-empty regular files with no group/world access. Environment-provided credentials remain separate ephemeral inputs.
- Make `bc250 code` fail closed when `generate`, `refactor`, `test` or `commit` returns an outer Markdown code fence; `review` and `document` still allow Markdown. Atomic output replacement remains unchanged.
- Make guided-installer completion distinguish core verification from package-owned Open WebUI state (`APPLIED + VERIFIED`, `SKIPPED`, `RETRY REQUIRED`) without turning recoverable Open WebUI setup problems into fatal install failures.
- Preserve conservative safe-power behavior for protected TCP activity on either endpoint, but describe that policy accurately. Remove upload-pruning dependence on an assumed 50-item Open WebUI page size by using zero-record/advertised-total/no-new-ID termination.
- Let top-level `./install --help` work without root, slim the README daily path, mark superseded model tables as historical, and explain intentionally unavailable agent registration state in normal mode.
- Show standalone MTP state read-only in installer Stage 7 without making it selectable or implicitly fetched; direct MTP runs now drain Ollama residency and restore the captured set on exit, while comparison/qualification uses explicit drain-only isolation.
- Fix the reproduced task `tags-en` evaluator gap by accepting `text recognition` / `optical character recognition` within the existing OCR semantic group; thresholds, prompt and model remain unchanged.
- Record exact installed 1.6 full revalidation: 54/0/0 install verify, infrastructure/restoration PASS, FULL coverage, RAG 4/4, successful Jina restoration, and GPT-OSS/Jina policy PASS at 156.266 MiB minimum MemAvailable.
- No production model, MTP default, runtime lane, hard resource threshold, maintenance power policy, RAG role or Open WebUI desired-state change is introduced by this release.

## 0.11.3-1.6 - 2026-09-19
- Preserve the final MTP reference-kit validation/methodology source-only for reproducibility; no benchmark kit is added to the runtime RPM.

- Close the current broad MTP qualification lane in package/development state without changing MTP runtime defaults or normal appliance topology.
- Record YMQ XS-TI Qwen3.8 27B as Phase-1-qualified at 8K/depth 2 with deterministic baseline/MTP quality parity, clean safety/restoration, faster baseline decode and stronger long-generation absolute MTP throughput than the earlier HauhauCS evidence, but lower observed memory headroom.
- Record the corrected draft-depth sweep: keep depth 2 for Qwen3.6 27B and HauhauCS Qwen3.8 27B; keep Qwen3.5 packaged depth 3 while documenting depth 2 as the strongest exploratory candidate pending optional confirmation-grade repeats.
- Preserve the invalid first Phase-2 sweep as repeatability/noise-floor evidence only (roughly 0.01–0.19% throughput CV); sub-percent differences do not justify package-default changes.
- Keep the retired Qwen3.6 35B-A3B stock 8K/full-GPU MTP configuration in the source-only graveyard and do not rerun it unchanged.
- Move active hardware focus to support/maintenance qualification. Additional MTP work is optional and limited to a concrete release decision; no new benchmark framework or broad candidate sweep is added.

## 0.11.3-1.5 - 2026-09-19

- Fix embedding-only RAG residency restoration on Ollama 0.34 by using a non-empty `/api/embed` load probe while preserving each lane's normal/default keep-alive policy.
- Keep restoration fail-closed: exact installed 1.4 proved RAG quality 4/4 but revalidation correctly failed infrastructure when Jina residency could not be restored.
- Simplify all-current required-model installer output to one concise line per category and remove redundant `Done: N model(s) processed.` lines when nothing changed.
- Rename the setup-plan status label to `reboot required` for clearer rerun UX; reboot behavior is unchanged.
- Record exact installed 1.4 installer verification 54/0/0 and preserve the separate `tags-en` 5/6 task-quality miss for review rather than weakening its evaluator.

## 0.11.3-1.4 - 2026-09-19

- Add two bounded Qwen3.8 27B ISTA GSQ/RCO experiments without changing production roles: IQ3_XXS is the deployability/RAG-oriented candidate at 16K with Qwen3.8 non-thinking sampling, while the existing IQ3_S entry becomes the quality-first main-model experiment at a safer 8K with Qwen3.8 thinking-mode sampling. Both are text-only and remain opt-in experiments.
- Add disabled download-only `qwen3.8-27b-ymq-xs-ti-mtp` as a same-class Qwen3.8 MTP challenger to the existing HauhauCS IQ2_M control. Keep context/draft settings matched at 8192/2 so the first device comparison isolates model/quant differences; MTP remains explicit opt-in and hardware-unqualified.

- Record historical exact-0.11.3-0.4 MTP Phase-1 evidence: Qwen3.5 9B, Qwen3.6 27B and HauhauCS Qwen3.8 27B pass same-target baseline-vs-MTP qualification with deterministic parity; the Qwen3.6 35B-A3B stock 8K/full-GPU baseline does not safely fit and should not be rerun unchanged.
- Move the failed Qwen3.6 35B-A3B MTP candidate out of the active catalog into a source-only MTP graveyard. Historical evidence is retained, but routine list/fetch/run/compare no longer exposes a candidate with no current safe retest path.
- Remove the brittle installer unit simulation that expected a mocked package install to create real `/usr/bin` assets; retain a host-independent static boundary check for backup-export SSH preparation instead.
- Keep packaged MTP draft defaults unchanged while corrected Phase-2 optimization continues. The first depth sweep repeated defaults and is noise-floor evidence only; the corrected canary proves the override path works, and `bc250 compare-mtp` now records/verifies requested versus effective draft depth before accepting MTP evidence.

- Record the completed BC-250 RAG finalist campaign. `bc250-office-documents` / Gemma E4B remains the production document/RAG default on the current 16 GiB profile: both finalists passed short authenticated Open WebUI RAG, but Gemma completed 42/42 continuous-residency turns with about 2.7 GiB MemAvailable remaining while Qwen 9B reached the campaign's 512 MiB safety floor after only a few resident subruns. Qwen remains the separate higher-quality general-office option; this is a sustained-memory-margin decision, not a semantic-quality rejection.
- Make RAG residency restoration preserve the starting model **set** while allowing each Ollama service's configured/default keep-alive policy to apply; stop forcing a synthetic 30-minute lifetime when reloading pre-existing models.
- Rename the resident-session summary field from the inaccurate `cumulative_swap_growth_mib` to `swap_peak_delta_mib`, matching its actual definition: peak observed swap minus starting swap.
- Reconcile current development memory with completed deterministic source validation and clarify that port 11434 is an interactive main/product-role lane. GPT-OSS remains the deep-reasoning and worst-case-memory production reference, not a permanently warm universal main model.
- Keep whole-appliance resource thresholds, Open WebUI desired state, model bytes, runtime topology and MTP behavior unchanged. The final RAG hardware evidence was collected on exact installed 0.11.3-0.4 and is not relabelled as 1.4 qualification.

## 0.11.3-1.3 - 2026-09-19

- Make direct `rag-quality` state-preserving: snapshot the starting model residency on the main and embedding Ollama lanes, isolate the benchmark as before, then restore and verify the starting residency set on every exit path. Restoration failure is infrastructure failure rather than a warning.
- Extend the existing telemetry contract instead of adding another sampler: RAG qualification now records per-request MemAvailable start/min/end/drift and swap start/peak/end, and canonical RAG summaries expose the chronological resident-session view including swap peak delta.
- Reload restoration is model-type neutral: the shared Ollama client first tries the normal generation load path and falls back to `/api/embed` for embedding-only registrations.
- Keep the current RAG quality thresholds, 128 MiB hard floor / 512 MiB informational headroom policy, model choices, Open WebUI configuration and long-residency experiment scope unchanged.
- Release 1.3 remains pre-release source work until external RPM build and exact-source BC-250 qualification are completed.

## 0.11.3-1.2 - 2026-09-19

- Fix the model-manager install/convergence output helper so nested header rendering binds the current label/provider explicitly, resolving Ruff B023 without suppressions or behavioral compatibility code.
- Keep `models/modelctl.py` executable in the source artifact (`0755`); the existing RPM install manifest continues to install it as executable mode `0755`.
- Carry forward the 0.11.3-1.1 RAG/Open WebUI/MTP hardening and the unpublished 0.11.3-0.5 installer/maintenance changes unchanged. No model, runtime topology, benchmark policy, or qualification threshold changes are introduced by 1.2.
- Release 1.2 remains pre-release source work until external RPM build and exact-source BC-250 qualification are completed.

## 0.11.3-1.1 - 2026-09-19

- Carry the unpublished 0.11.3-0.5 installer/maintenance and revalidation-diagnostic refinements forward into the next RPM release line; production models, service topology, MTP model/runtime settings and hard resource thresholds remain unchanged.
- Fix deterministic RAG acceptance false negatives by using boundary-aware matching for phrases/dates/numbers/IDs/currency instead of naïve substring checks. Add explicit `required_any_groups` and case-scoped `numeric_values` fixture contracts rather than fuzzy or LLM-based grading.
- Add deterministic RAG language evidence with `match`, `other` and `not-measurable` states. Language-neutral numeric/identifier answers can remain valid without being falsely claimed as a positive language match.
- Keep direct RAG scoring dimensions independent: target retrieval, all-required-source retrieval, fact/abstention, language and citation are recorded separately, with compatibility answer/citation fields retained for existing evidence consumers.
- Add exact expected-case completeness checks to canonical summaries used by `rag-quality`; missing, duplicate or unexpected case IDs are structural failures and remain separate from semantic quality and infrastructure status.
- Make `owui-rag` resolve the real Open WebUI model surface before creating temporary benchmark state: exact active preset IDs are accepted directly, raw Ollama base IDs auto-resolve only when one active preset matches, and ambiguous/unknown selections fail with actionable preset IDs. Only the sanitized active preset-to-base mapping is retained in benchmark metadata.
- Treat Open WebUI HTTP response, not merely service activation, as readiness for the product-path RAG benchmark; allow a bounded five-minute startup window for slow restarts.
- Harden MTP comparison cleanup so process-group signals require proof that the launched llama-server PID is both the session leader and process-group leader; otherwise signal only the direct child.
- Release 1.1 remains pre-release source work until final deterministic/package/archive closure, external RPM build and exact-source BC-250 qualification are complete.

## 0.11.3-0.5 - 2026-09-19

- Improve the guided installer maintenance UX: ask once whether any optional maintenance/Pi setup is wanted, default to no, then keep local BC-250 maintenance and Raspberry Pi integration as independent choices. Existing local policy can be left unchanged explicitly.
- Verify selected optional setup instead of merely printing status: protected maintenance configuration, enabled timer activity, dry-run pruning safety, restricted Pi account/sudo/SSH state and read-only export prerequisites are checked after configuration.
- Replace the long flat installer command tail with compact Validation/benchmark, Models/runtime lanes and Further setup blocks, followed by the installed documentation root and the important `/etc`, `/var/lib`, revalidation-results and installer-log paths.
- Keep revalidation PASS/FAIL policy unchanged while making two non-failing conditions visible under `Diagnostics`: tight resource headroom below 512 MiB MemAvailable (hard failure remains 128 MiB) and accepted use cases that reach their generation output budget.
- Release 0.5 is still an in-progress source iteration; packaging/archive closure and external/device qualification are intentionally pending.

## 0.11.3-0.4 - 2026-09-18

- Harden the experimental MTP lane before its first BC-250 hardware campaign: `bc250 run-mtp` now verifies protected manager state/SHA, refuses an occupied port or stale llama-server, enforces a launch-memory floor, validates runtime flags/access, and launches the external server as the `ollama` service user rather than root.
- Replace unrelated Ollama-vs-MTP timing with a controlled same-target comparison: `bc250 compare-mtp ID` runs the same GGUF sequentially through the same llama.cpp build/settings with MTP disabled and enabled, then records throughput, draft acceptance, memory/swap, runtime/model identity, server logs and kernel/GPU-fault evidence.
- Expand the disabled download-only MTP catalog to a bounded first-campaign set: Qwen3.5 9B, retained Qwen3.6 27B control, HauhauCS Qwen3.8 27B IQ2_M, and Qwen3.6 35B-A3B. MTP remains outside generic convergence and has no Ollama Modelfiles.
- Refine the install-time model pass after a real 0.11.3-0.4 installer smoke: honor catalog suppression, summarize fully current required models, keep current picker rows compact, skip the intentionally inactive agent registration probe, bound other local Ollama registration probes, and keep MTP out of the generic picker/combined `apply all` path entirely. GGUF provenance/SHA behavior is unchanged.
- Keep MTP qualification fail-closed on completion integrity, server survival, kernel-journal capture, severe GPU/kernel faults and draft-acceptance evidence; move the reviewed external llama.cpp starting baseline to `b10964` / v0.4.1 now that Qwen3.8 is in the funnel. No production model, Open WebUI role, normal Ollama topology, quality threshold, CU/governor policy or revalidation acceptance rule changes.

## 0.11.3-0.3 - 2026-09-18

- Restore the install-time model picker to state-rich output by consuming compact shared model-state inspection instead of turning `bc250 model list` back into a runtime/protected-state operation.
- Improve `bc250 model status` UX: `Upstream: not checked` now points to `--online`, while `--verbose` shows catalog source repository, revision and verified local SHA-256 when available.
- Tighten the package-owned Open WebUI tag-generation prompt after repeated real-device `tags-de` double-JSON failures: broad and specific tags must share one `tags` array and the task must emit exactly one raw JSON object with no prose/Markdown. The strict evaluator and 128-token budget are unchanged.
- Make non-severe GPT-OSS/Jina context diagnostics concise and policy-explicit (`previous -> current prompt tokens`, PASS/not-severe) without changing the severe-truncation threshold or qualification outcome.
- Record installed `bc250-llm-server-0.11.3-0.2.fc44.x86_64` revalidation v4.2 as historical device evidence: installer verification 54/0/0, infrastructure/restoration/full coverage PASS, task 5/6 on `tags-de`, and the bounded GPT-OSS/Jina context diagnostic surfaced as intended.
- Keep production model identities, normal service topology, CU/governor policy, Open WebUI role assignments and benchmark thresholds unchanged.

## 0.11.3-0.2 - 2026-09-18

- Repair the `bc250 fetch-mtp` public route after the model-manager grammar rewrite: it now explicitly dispatches to `apply mtp --include-disabled`, so packaged disabled MTP candidates can be downloaded for bounded testing without editing the catalog or making them part of generic convergence.
- Preserve stable global model indexes for the separate MTP TOML catalog, matching the documented selection contract between category and combined views.
- Enforce `--revision` / `--sha256` as true one-model overrides before an `all` selection is split into per-category operations.
- Improve MTP operator flow and evidence guidance: exact fetch/status/run commands, missing-source recovery guidance, explicit download-only removal semantics, and current real-device qualification requirements are documented. MTP remains experimental, disabled by default and unqualified on BC-250 until the external llama.cpp campaign runs.
- Reconcile secondary lifecycle surfaces: package asset discovery now uses unprivileged `bc250 model list`, current handovers agree on Release 0.2, and README/TLDR/model/specialist guidance exposes the explicit disabled-MTP preparation route.
- Keep the deterministic source gate host-independent by removing the jq-backed edge-diagnostic integration case from unit coverage; the RPM still requires `jq`, and that shell/runtime path is qualified on the installed BC-250 instead.
- Keep production model roles, Open WebUI policy, Ollama topology, revalidation v4.2 semantics, governor/CU policy and quality thresholds unchanged.

## 0.11.3-0.1 - 2026-09-18

- Redesign `bc250 model` around explicit catalog/state/lifecycle operations: `list`, `status`, `path`, `apply`, `refresh`, `unregister`, `remove`, and `purge-retired`; keep legacy forms as actionable migration errors rather than aliases.
- Make one shared model-state inspector authoritative for source/provenance validity, runtime Modelfile drift, registration state and optional moving-revision update checks; `apply` consumes the same state that `status` exposes.
- Separate reconciliation from deliberate source refetch: `apply` reuses verified GGUFs and repairs registration/Modelfile drift, while `refresh` explicitly fetches source bytes again. `unregister` keeps manager-owned GGUF/state; `remove` deletes it only after registration removal succeeds.
- Migrate active installer/model wrappers/current quality harnesses and current-facing documentation to the new command contract. Preserve historical campaign/changelog command syntax as historical evidence.
- Advance `bc250 revalidate` to harness v4.2 for the 0.11.3 package target: surface non-severe context truncation as an informational diagnostic, keep the dedicated GPT-OSS/Jina stage as the deep GPT-OSS resource check instead of repeating GPT-OSS in the generic edge sweep, and replace successful intermediate full snapshots with lightweight checkpoints while retaining full preflight/agent/final/failure evidence.
- Keep runtime topology, model definitions, Open WebUI role policy, quality thresholds and the 0.11.2-0.6 coding-agent/task behavior unchanged in this model-manager rewrite.

## 0.11.2-0.6 - 2026-09-18

- Preserve genuine task quality failures without cascading parse failures into misleading language/relevance causes; canonical benchmark summaries and `bc250 revalidate status` now identify failed case IDs and point at their canonical `results.jsonl` evidence.
- Tighten agent static qualification: literal reasoning markers are a format failure, while NUL-safe `xargs -0 -r -n1 basename` is accepted as valid basename extraction and omission of `-r` remains an empty-directory robustness failure.
- Move `bc250 code` from raw `/api/generate` response extraction to `/api/chat` with `think:true`; write only `message.content`, require terminal completion, refuse `done_reason=length`, reject reasoning-marker contamination, preserve exact final-content bytes, and retain atomic file replacement. `CODING_AGENT_NUM_PREDICT` is an explicit positive-integer override; the default remains 3072 pending real-device route/budget qualification.
- Add `agentic-qwen35-4b-khazarai-q6-k` and `agentic-gemma4-e4b-sol-fable-q4-k-m` as opt-in compact challengers. Ornith remains the coding/agent baseline; no candidate is promoted or retired by this release.
- Record the installed `0.11.2-0.5.fc44` full revalidation: infrastructure/restoration/full coverage passed, Open WebUI translation passed, agent passed 3/3, and task remained a real 5/6 quality result because `tags-de` emitted two JSON objects.
- Keep coding-helper source validation host-independent: remove the redundant fake-runtime subprocess case that accidentally required runner `jq`; retain direct contract assertions and packaged shell-syntax validation. Runtime `bc250 code` still requires `jq` as declared by the RPM.

## 0.11.2-0.5 - 2026-09-18

- Fix the installed `bc250 revalidate` `owui-translation` stage: benchmark fixtures now resolve through the package share tree (`/usr/share/bc250-llm-server/benchmark`) instead of deriving a source-only `/usr/examples/...` path from the installed libexec location.
- Move package-resource selection into `benchmark_common.py` and reuse it for category fixtures, Open WebUI translation fixtures and the package-owned Open WebUI desired state. Explicit `BC250_BENCH_FIXTURES` / `BC250_SHARE` overrides stay authoritative, while source-tree runs prefer their own checkout instead of an older installed RPM.
- Add focused regression coverage for source/install/override resource resolution and for the Open WebUI translation command consuming the shared resolver.
- Carry forward the GitHub validation fixes from the 0.4 follow-up: installer tests provide a hermetic `jq` test double instead of depending on the CI image, and `tests/test_openwebui.py` has Ruff-compliant import ordering.
- Keep all model, runtime, topology, quality thresholds and revalidation harness policy unchanged; this is a packaging/qualification reliability release.

## 0.11.2-0.4 - 2026-09-18

- Make active package-owned Open WebUI roles operationally complete by ensuring all of their base models during `bc250 install`; optional selection now means experiments/rollback/agent/other extras rather than models required by active UI roles.
- Advance `bc250 revalidate` to harness v4.1: pin direct Translate-Gemma qualification to the promoted 2048-token budget, add an authenticated canonical `owui-translation` screen through the actual DE→FR / FR→DE role IDs, and show canonical quality-failure causes in the completed dashboard.
- Fix the French task-title semantic fixture to recognize `réglementaire`/`reglementaire`, matching the useful live `Traduction réglementaire` result instead of reporting a false relevance failure.
- Add `bc250 openwebui-setup status --verbose` for human-readable verified role/task/RAG/Function state and make `bc250 verify` require every active Open WebUI role base model to be registered on the main lane.
- Record the real installed `0.11.2-0.3` revalidation baseline and authenticated production translation smoke; keep the production model, Stage-2E prompt/filter, Ollama/KV/CU/governor and power policy unchanged.

## 0.11.2-0.3 - 2026-09-18

- Keep the maintainer-approved Translate-Gemma production switch and reconcile decisions/testing docs so LFM is consistently rollback/reference rather than the current production translator.
- Make `quality-checks/history/` source-only in the RPM; retain historical campaigns for archaeology while the supported current task/translation screens carry forward the relevant safety lifecycle.
- Make Open WebUI translation evidence final-RC recording authoritative after restoration, credential cleanup and archive creation, matching the direct-screen evidence-integrity rule.
- Keep the exact Stage-2E prompt/wrappers, `max_tokens=2048`, omitted thinking policy, task model, runtime topology, CU/governor policy and production model identities otherwise unchanged.

## 0.11.2-0.2 - 2026-09-18

- Make `task-lfm25-1.2b-instruct-liquidai-q6-k` the sole active task-lane model and retire the weak Gemma 3 1B fallback/control to the source graveyard.
- Promote Stage-2E-selected Translate-Gemma to `prod-translate-gemma4-sub-e4b-17s-q4-k-xl`; make the explicit DE→FR / FR→DE Open WebUI roles production roles, retain LFM 8B only as `exp-lfm25-8b-a1b-liquidai-q6-k`, and retire superseded Hunyuan/Ministral/experimental-Translate identities.
- Restore `ollama-embedding.service` coverage in task survival/recovery checks and restore authoritative translation evidence final-RC handling after privacy/archive finalization.
- Refresh `COMMANDS.md` executable fences/privilege coverage, current model/quality docs, validation strategy and durable handovers; remove duplicated dated specialist handovers after preserving their durable evidence.
- Keep runtime/Ollama/KV/CU/governor topology unchanged; the new production translation identity still requires installed-device product-path verification on the BC-250.

## 0.11.2-0.1 - 2026-09-18

- Start the 0.11.2 line from the unpublished Stage-2E translation integration while keeping its exact system prompt, direction wrappers, 2048-token budget and production-promotion boundary unchanged.
- Resolve Ruff findings by removing one unused translation variable/import, using `TypeError` for invalid message container/content types, and making the focused wrapper-test string construction explicit.
- Advance package/revalidation current-version metadata to 0.11.2 while retaining prior 0.11.1 task/translation and operations results as historical evidence.

## 0.11.1-0.11 - 2026-09-17

- Integrate the Stage-2E selected Translate-Gemma configuration as two package-owned candidate Open WebUI roles with the exact explicit-direction v1 system prompt, direction-specific user wrappers, `max_tokens=2048`, and no forced thinking policy; keep the existing LFM translation role production/default pending one bounded final product-path requalification.
- Add one reviewed non-global Open WebUI Filter Function to apply only the tested DE→FR / FR→DE wrapper, reconcile it through supported Functions APIs, and extend desired-state status checks to detect function/preset drift without synchronizing away unrelated operator Functions.
- Fix translation numeric-value parsing so one-decimal locale equivalents such as `8.1` and `8,1` compare as the same value, while retaining Stage-2E's known protected-format and trailing-line caveats rather than weakening acceptance semantics.
- Harden task-model qualification around a one-round cheap screen, a dedicated warm-main tiny survival gate and a post-OOM appliance recovery check. Keep LFM2.5 1.2B Q6_K as the production task model; record Qwen3 4B as quality-promising but unsafe for the concurrent task role after both exact-source and bounded 4K staging caused global OOM/main-model loss.
- Bring German/French translation qualification in line with the current campaign: add `bc250 benchmark translation --think auto|true|false`, record richer reasoning/runtime provenance, require an empty main lane for generic foreground direct screens, and retain the eight-case canonical suite as a screening gate rather than promoting any challenger before harder-corpus/product-path work.
- Retain dated task/translation campaign evidence in `MODELS.md` and Git-only development records rather than modifying runtime Modelfiles for measurement notes. Update operator/development guidance, print evidence archive SHA-256 without creating `.sha256` sidecars, normalize archive ownership, and keep production model/prompt/topology defaults unchanged.
- Fix the new post-OOM task recovery gate so it reloads/warm-checks GPT-OSS by default and distinguishes historical experiment faults from new faults during recovery; redact only the harness's expected local HOME prefix before direct-translation privacy scanning so normal benchmark path output does not suppress valid evidence archives.

## 0.11.1-0.10 - 2026-09-14

- Make `bc250 compare-mtp` return nonzero when either backend fails completion integrity, including a missing terminal state, a pathological repeated reserved/unused-token run, or no usable completion content/reasoning.
- Align MTP reserved-token corruption detection with the generation benchmark so isolated reserved tokens do not count as a pathological run. Missing draft-acceptance counters remain valid inference but are explicitly insufficient for MTP qualification.
- Replace the MTP comparison source-string regression with a focused fake-backend behavior test covering valid completion, reasoning-only completion, absent acceptance telemetry, missing terminal markers, repeated reserved-token corruption and empty output.

## 0.11.1-0.9 - 2026-09-14

- Strengthen main-model generation evidence with backend-aware completion integrity: Ollama responses must reach their terminal state and obvious repeated reserved/unused-token corruption is treated as a runtime failure. Generation metadata now records the effective local Ollama service command/environment and KV cache type where available, plus current CU status and best-effort GPU-kernel journal evidence.
- Add optional `--deep-context` 4K/16K target runs and `--sustained-seconds` thermal/clock stability runs without forcing 32K or changing CU/governor policy. The existing compact `usecase` benchmark remains the tiny semantic sanity gate before expensive candidate qualification.
- Make direct llama.cpp/MTP evidence reproducible: the runner prints exact runtime version/build and launch flags, `UBATCH=384` remains an explicit opt-in gfx1013 stability control, and the comparison reports draft acceptance counts/rate with backend-specific completion integrity.
- Record the main-model qualification policy in Git-only development memory. Production remains GPT-OSS on Ollama 0.34.0 with existing KV, governor and CU defaults; no new main model is promoted.

## 0.11.1-0.8 - 2026-09-13

- Revalidate an existing stored Open WebUI pruning API key before allowing interactive maintenance setup to retain it; invalid stored values now prompt for a replacement rather than bypassing the same character policy applied to newly entered keys.
- Make optional read-only Raspberry Pi backup export independently ensure that Fedora `openssh-server`/`sshd.service` is available, sharing the same small installer helper with restricted Pi maintenance access so skipping the earlier SSH branch cannot abort export setup.
- Correct current-source validation/development references for the 0.8 RPM. Production topology, model defaults, firewall exposure, retention and power-policy defaults remain unchanged.

## 0.11.1-0.7 - 2026-09-13

- Fix `bc250 maintenance contract` after the installed-documentation hierarchy change by resolving the contract from `docs/OPERATIONS.md` under the package doc directory.
- Improve the interactive maintenance/Pi installer flow: clearly separate local BC-250 maintenance from optional Raspberry Pi access/export, use an explicit numbered power-action choice, show the detected WOL interface and address before accepting it, and explain that the setup is safe to rerun.
- Re-prompt locally for invalid yes/no answers, pruning limits, warm-up values, power time/action and network-interface input instead of terminating the entire maintenance setup after earlier sections have already been applied. An IP address entered where a Linux interface name is required now gets a targeted explanation.
- Keep production topology, model defaults, maintenance policy defaults, retention, firewall exposure and quality thresholds unchanged.

## 0.11.1-0.6 - 2026-09-13

- Strengthen the optional backup-export regression coverage by executing each backup producer through its directory-preparation path in a hermetic test and asserting the resulting `0750` installed-group mode plus the `0700` no-package-group fallback, instead of protecting the fix with exact source-code strings.
- Reduce documentation regression checks to durable package-facing invariants rather than accumulating prose assertions: public command names, runnable privileged/read-only examples, revalidation lifecycle, the known retired-vs-active Qwen distinction, source/installed relative links, and exact active-experiment catalog equality remain protected.
- Add concise Git-only review/release guidance so future implementation chats report what changed, what was deliberately deferred, what validation actually ran and any residual risk, and prefer behavior-level regression tests when practical.

## 0.11.1-0.5 - 2026-09-13

- Fix the optional backup-export permission regression: config/users backup producers now preserve the package-owned `0750 root:bc250-backup-export` directory contract when the reserved group exists, while retaining a private `0700` fallback for source-tree/direct execution without that package group. Published artifacts remain `0640` only after the export account is explicitly enabled; rollback backups remain private.
- Reconcile current-facing documentation with the package: core verification is shown before optional maintenance/Pi setup, the retired `exp-qwen38-4b-distill-empero-q6-k` task candidate is no longer described as active, Open WebUI backup wording reflects scheduled verified config/users backups, and the full `bc250 revalidate` lifecycle is documented.
- Preserve repository-relative documentation paths under `/usr/share/doc/bc250-llm-server/` so one link layout works in Git and on the appliance; add staged-installed-document link regression coverage and keep Git-only `development/` bookkeeping out of the binary RPM payload.
- Consolidate `docs/RPM-LAYOUT.md` into `docs/FILESTRUCTURE.md` and `docs/REPACKAGING.md` into `packaging/README.md`; reduce source-subtree quality/experiment READMEs to maintainer guidance while retaining detailed operator/model rationale in their canonical documents.
- Add a small development-memory convention with durable decision records and model-run templates, including explicit retest conditions, so rejected experiments are not repeated merely because current-facing docs are shortened.

## 0.11.1-0.4 - 2026-09-12

- Define maintenance contract version 1 for an external Raspberry Pi companion: office readiness is HTTP :80, Wake-on-LAN is the morning-start mechanism, and `sudo bc250 maintenance request-shutdown` is the stable remote-safe-power interface. The BC-250, not the Pi, remains responsible for deciding whether active SSH/UI/Ollama/maintenance work permits shutdown.
- Add `bc250 maintenance companion status|enable` to prepare a dedicated forced-command power-control account and ensure only the existing office HTTP service plus restricted SSH :22 are available; internal Open WebUI/Ollama ports remain outside the companion contract.
- Add optional `backup-export status|enable` using Fedora `/usr/bin/rrsync` (`rsync-rrsync`) with separate config/users key scopes. Reserve a dormant export group for stable directory permissions and publish new artifacts `0640` only after the export account is explicitly enabled; rollback backups and maintenance secrets remain private.
- Add the maintenance/Pi step to full interactive `bc250 install`, including explicit prompts for WOL/power policy, restricted Pi access and optional `rsync-rrsync`. Non-interactive and `--models-only` installs do not silently enable remote maintenance or backup export.
- Keep backup secondary to office availability/power savings: no Open WebUI API key is required by the Pi, no push-to-Pi credential is introduced, and no new application port is exposed.

## 0.11.1-0.3 - 2026-09-12

- Polish model cleanup without changing deletion semantics: explicitly named targets no longer dump the full category, interactive cleanup shows registration/runtime/source/state actions before confirmation, and `--keep-gguf` previews retained source/state data while `--list` remains discovery-only. Remove the duplicate all-model catalog print.
- Scope manual maintenance output to the current systemd invocation instead of a historical journal tail and remove an internal backup-users table-name line from normal output.
- Preflight the protected Open WebUI API key before manual upload pruning, report the active age/ceiling/dry-run policy without exposing credentials, and avoid expected systemd failure noise when the key is missing or still the placeholder.
- Refresh operator documentation and command examples for the current cleanup/maintenance behavior, including `sudo` where examples use root-owned token files or privileged appliance operations. No lifecycle semantics, retention policy, quality thresholds, service topology, or storage-dedupe behavior changes in this release.

## 0.11.1-0.2 - 2026-09-12

- Move the runtime baseline from Ollama 0.33.3 to 0.34.0 using the commit-pinned official installer (`d8ab4b4f0ca24b51d3a46b3bf4f462e58ce66b1f`) and the existing verified installer SHA-256. Ollama 0.34.0 keeps the same llama.cpp revision as 0.33.3, so this is a greenfield runtime refresh rather than evidence that existing AMD/Vulkan UMA risks are fixed; real BC-250 model-load and coexistence validation remains required.
- Add four packaged main-model experiments: Qwen3.6 35B-A3B UD-IQ3_S, Qwen3.8 27B ISTA GSQ-RCO IQ3_S, Qwen3.8 27B Unsloth UD-IQ3_S, and Gemma 4 26B-A4B i1-IQ3_S. Each Modelfile records the next lower quant to try if the larger candidate cannot load safely.
- Package `quality-checks/main/10-main-model-candidate-matrix.sh` for sequential GPT-OSS-versus-candidate comparison with normal-lane residency cleanup, resource/journal evidence, compare/edge profiles, and source-GGUF retention by default.
- Fix the model-state regression exposed by upgrade/drift evaluation: schema-3 state is now treated as current, harmless sidecar rewrites preserve the `dedupe` map, and re-registration output explains whether source, Modelfile, refresh, or registration state caused reconciliation. Add `--quiet` for scripted install/cleanup and describe inactive agent registrations as deferred rather than broken.
- Keep the field-tested 16 MiB XFS dedupe range but issue all ranges for one source/blob pair through one `xfs_io` process instead of one process per chunk. Storage status/dedupe now separate live manifest-referenced source/blob pairs from transient unreferenced source-hash blobs; the latter are left to Ollama startup pruning rather than being deduped. Source GGUF retention remains the default so re-registration can avoid redownloads.
- Carry forward the prior support-ops retirement/storage patch set (retired catalog cleanup, schema-3 identity, protected-root accounting, canonical dedupe labels, fast source checksum validation) and the two Ruff-oriented translation/catalog fixes.
- Keep the upstream Ollama installer ownership model unchanged: the helper still removes the upstream-generated unit and verifies the RPM-owned unit afterward. Upstream ROCm payload behavior is not changed in this release because it has not yet been qualified as safely suppressible.

## 0.11.1-0.1 - 2026-09-12

- Promote LFM2.5 1.2B Q6_K to the dedicated Open WebUI task lane after 15/18 direct quality, 15/18 live Open WebUI quality with package-owned task prompts, and 9/9 clean true-overlap trials beside warm GPT-OSS; retain Gemma 3 1B as an optional fallback/control.
- Make the package-owned title/tag/retrieval-query prompt templates explicit in Open WebUI desired state and make the direct task benchmark consume that same policy, closing the observed 15/18-direct versus 6/18-live prompt-contract gap.
- Retire the completed/exhausted compact task candidates and unsafe Qwen3.8 4B task candidate to the source-only graveyard with evidence notes; remove obsolete candidate wrappers and keep the generic future-candidate screen aligned to the package task default.
- Preserve task keep_alive=0, warm-main residency, evaluator thresholds and quality rc=3 semantics; no evaluator is weakened to hide the known French-title relevance miss.

## 0.11.0-1.15 - 2026-09-12

- Fix the Translate-Gemma Open WebUI screening showstopper by temporarily extending only an existing restricted main-provider allow-list, preserving unrestricted providers, honoring `prefix_id`, capturing HTTP failures, and restoring both preset and provider policy with effective-model verification. Full provider configuration remains root-only under `/run`; evidence contains redacted snapshots and is scanned for both the admin token and provider credentials.
- Accept the observed valid French formal-office wording `confirmer avoir reçu` while retaining all language, source-leakage, reference, date and numeric-preservation gates. Translation direct/OWUI screens now record stronger runtime/model provenance and machine-readable run manifests; a broader corpus remains required before promotion.
- Add a first-class package retirement catalog and `bc250 model purge-retired`, keeping source graveyard Modelfiles out of normal discovery while safely distinguishing retired package registrations from arbitrary unmanaged models.
- Correct storage accounting for protected roots, add canonical model/lane names to dedupe/prune output, record model identity in schema-3 sidecars, and skip only previously recorded unchanged dedupe pairs. Legacy/unrecorded pairs are reported without claiming physical reclaimability.
- Preserve current production defaults, warm-main/task/embedding residency policy, exclusive agent topology, 16 MiB XFS dedupe ranges, harness-4.0 semantics and quality thresholds.

## 0.11.0-0.20.0 - 2026-09-11

- Harden translation candidate evidence before more real-device comparison: direct screening now uses a 1024-token default, model-appropriate Hunyuan/Translate-Gemma prompt contracts, numeric-value preservation, and correct `rc=3` propagation; authenticated Open WebUI screening adds request/resource telemetry, selected stable-field preset-delta checks, restoration verification, and credential scanning.
- Make compact task candidate screens compare baseline and challenger on the same dedicated task Ollama runtime, record the effective title/tag/query budgets and `keep_alive=0` contract, preserve `rc=3`, reject unknown pre-existing temporary task registrations, and clean the task-lane candidate on exit.
- Harden support operations: automatic upload pruning preserves files with unknown timestamps or sizes, agent-mode transitions verify the promised exclusive service topology, and the then-current model cleanup workflow accepts the same explicit `--host`/`--destination` overrides as installation.
- Move three clearly exhausted comparison definitions (Granite 4.2 8B, Ling 3.0 Tiny, and Defiant-Fable Qwen3.5 9B) into the source-only graveyard and synchronize the active experiment/catalog documentation. Production models, residency policy, harness-4.0 semantics, and quality thresholds are unchanged.

## 0.11.0-1.13 - 2026-09-10

- Add checksum-pinned experimental compact task candidates: LFM2.5 1.2B, MiniCPM5 2B, Qwen3 1.7B and Qwen3.8 2B Distill. The production task default remains Gemma 3 1B until a candidate proves both quality and safe coexistence with warm GPT-OSS.
- Add Hunyuan-MT 7B Q4_K_M and Translate-Gemma 4 Sub E4B Q4_K_XL as translation experiments. LFM2.5 8B-A1B remains production while model comparison continues.
- Install the Batch 1-3D evidence scripts and new standalone task/translation candidate screens under `/usr/share/bc250-llm-server/quality-checks/`. These are deliberately separate from harness-4.0 qualification.
- Add only minimal package coverage for the new quality assets; real model downloads, GPU/runtime quality and Open WebUI mutation checks remain operator-run on the BC-250.

## 0.11.0-1.12 - 2026-09-09

- Preserve the proven 20-minute main-model residency and keep Gemma 3 1B as the lightweight Open WebUI task default after Qwen3.8 4B overlap with GPT-OSS caused a real task-service OOM.
- Promote Ornith 1.5 9B for exclusive agent mode at temperature 0 with 3072-token Bash/Python budgets.
- Keep Jina v5 small as the warm embedding default and retain explicit German/French translation direction in the production LFM model.
- Preserve harness-4.0 architecture and quality return-code semantics while carrying forward the corrected RAG, translation, task, agent and dashboard evaluators.

## 0.11.0-1.11 - 2026-09-08

- Correct post-qualification evaluator false negatives for public-cloud RAG prohibition wording, redundant question identifiers, locale/order-safe currency invariants, formal French prohibition wording, and the DE-to-FR formal-office honorific/invariant-content fixture.
- Enforce language compliance for the German tag task case while retaining separate language and relevance failure reporting.
- Make completed revalidation dashboards use final-state infrastructure/worker wording, clear stale rows when a shorter final frame replaces a running frame, and preserve failed-run diagnostics.
- Report unavailable Ollama registration probes explicitly instead of the ambiguous `setup unknown` label (notably for the normally inactive agent lane).
- Keep the successful 0.11.0-1.10 and 0.11.0-1.11 real-device qualification bundles historical and unchanged; these evaluator/UX corrections apply only to new runs.

## 0.11.0-1.10 - 2026-09-07

- Fix harness-v4 `run_step` execution for declared internal Bash functions so GNU `timeout` runs them inside an exported child Bash rather than treating function names as nonexistent executables.
- Close the real Phase-3 `rc=127` path affecting production sanity, GPT-OSS sanity, Jina residency, and recent device-error checks while preserving the sanitized benchmark wrapper.
- Add deterministic regression coverage for both successful and nonzero internal-function return-code propagation through `run_step`.

## 0.11.0-1.9 - 2026-09-07

- Fix harness-v4 `run_step` so package-qualification commands are sanitized first and GNU `timeout` executes the real benchmark command rather than trying to execute the `qualification_benchmark` Bash function.
- Preserve the original failed phase/stage and failing-step console path across failure finalization; dashboard/status now report the useful failure location, error-context guidance is sudo-safe, and foreground failure output includes the console tail.
- Make executable-source validation Git-safe by requiring the executable bit rather than an exact source `0755` mode; the install manifest continues to enforce installed `0755`.

## 0.11.0-1.8 - 2026-09-07

- Finalize canonical benchmark evidence on SIGINT/harness-timeout interruption across category, generation, runtime and Open WebUI benchmark entry points.
- Require complete resource evidence on every successful Phase-3 measurement; missing context, residency, `MemAvailable`, temperature, or short-decode throughput now makes qualification evidence incomplete.
- Restore `openwebui-benchmark.py` source mode to `0755`, clean the current RAG memory-edge wording, and add focused deterministic regressions for interruption and telemetry completeness.

## 0.11.0-1.7 - 2026-09-07

- Preserve canonical benchmark evidence on initialized-run infrastructure failures across category, generation, runtime and Open WebUI benchmark entry points.
- Correct Phase-3 context qualification to enforce the minimum observed allocated context across successful measurements, and treat missing required thermal telemetry as qualification failure.
- Show run state and coverage in revalidation completion/status output, and make installer revalidation guidance match the authenticated harness-v4 interface.
- Document the conservative gross-edge policy rationale, use static-contract terminology for agent evaluation, and remove stale current-facing 0.10.0 wording.

## 0.11.0-1.6 - 2026-09-06

- Complete Round 2C-2 evidence output: canonical summaries now contain category aggregates, and generation reports warm answer latency, prefill, swap start/peak/end/delta, temperature p95/max and context/output diagnostics.
- Standardize benchmark metadata around package identity, kernel, benchmark version, runtime endpoints/versions, model names/digests, fixture hashes and effective options.
- Split the mixed workflow implementation into `runtime-benchmark.py` for Ollama/coexistence and `openwebui-benchmark.py` for Open WebUI RAG/tuning/restoration.
- Remove stale revalidation compatibility/reboot-era helpers and polish active-run/final wording without changing harness-v4 restoration ownership.
- Treat `bc250 benchmark rag-quality --think true|false` as the canonical thinking-policy comparison; routine revalidation continues to test only the packaged policy.

## 0.11.0-1.5 - 2026-09-06

- Revalidation now qualifies immutable package-owned model roles; operator/stale `prod-*` registrations cannot widen the run.
- Canonical benchmark records distinguish `measurement` from `qualification`; quality summaries derive only from qualification cases.
- Phase 3 now enforces conservative gross-regression gates for decode, residency, context, memory, temperature, device errors, and GPT-OSS/Jina coexistence.
- Full revalidation requires a protected Open WebUI token file validated before run-state creation; `--skip-owui` is an explicit incomplete-coverage mode.
- Final reports aggregate canonical benchmark failure causes, and preflight/final `bc250 verify` checks are hard health gates.
- Open WebUI mutation benchmarks verify configuration readback and temporary knowledge/file cleanup; cleanup/restoration failure is infrastructure failure.
- RAG answer-model residency loss is classified as an infrastructure/coexistence failure rather than a quality failure.

## 0.11.0-1.4 - 2026-09-06

- Complete the Round-2 benchmark-result migration for generation, OCR, RAG, coexistence and Open WebUI tuning workflows using one canonical per-run result directory.
- Remove legacy `bc250 benchmark` aliases and the implicit commandless generation mode; explicit canonical subcommands are now required.
- Remove the private revalidation tuning helper. `num-batch`, concurrency and Open WebUI tuning are explicit benchmark workflows, while harness v4 continues to qualify only packaged defaults.
- Make `results.jsonl`, `summary.json`, `summary.txt`, `meta.json` and copied fixtures the canonical evidence set; CSV remains a category export where useful.
- Improve BC-250 UMA generation summaries with resident size, minimum `MemAvailable`, swap start/peak/end/delta and diagnostic thermal/context warnings.

## 0.11.0-1.3 - 2026-09-06

- Advance `bc250 revalidate` to harness v4.0 and make routine revalidation qualification-only: six phases cover preflight, production roles, resource edge, exclusive agent mode, packaged Open WebUI RAG, and final restoration/reporting.
- Remove routine configuration-decision sweeps and hardware A/B controls from revalidation. `num_batch`, embedding-batch, chunk-min, `RAG_SYSTEM_CONTEXT`, thinking-policy, keepalive, kernel/governor, and experimental-model comparisons belong to explicit benchmark/diagnostic workflows.
- Route benchmark/helper execution through one explicit quality-vs-infrastructure status path: quality `rc=3` remains nonfatal, while other helper/benchmark failures propagate to the worker and restoration.
- Replace the stage-transition heartbeat with a TSV event stream, stage-start timestamp, worker state and last real event age; final status separately reports run state, infrastructure, quality and restoration.
- Qualify the complete live SPI/WGP routing-table health in preflight without requiring a hard-coded numeric CU total.

## 0.11.0-1.2 - 2026-09-06

- Finish the Round-1 agent static-contract correction without executing generated code: nested function/class bodies no longer satisfy Python requirements, `parse_ports` requires recognizable deduplication, and range-bound evidence must be associated with branches that raise `ValueError`.
- Tighten the Bash Modelfile-list contract so `exit 2` must belong to a recognized missing-argument branch and glob implementations must be safe when no `*.Modelfile` exists (`nullglob` or an explicit existence guard).
- Treat per-query embedding Top-3 status as an observational metric rather than a qualification check; the aggregate fixture policy remains the only Jina qualification gate.
- Add adversarial deterministic regressions for duplicate-preserving Python, dead nested AST evidence, unrelated range errors, detached Bash exits, and unsafe empty-directory globbing.

## 0.11.0-1.1 - 2026-09-06

- Fix the production-usecase common-record serialization crash and align reused output paths so CSV, JSONL and generated summaries always describe one invocation.
- Make schema-managed summary generation fail visibly on malformed canonical records instead of silently dropping them.
- Tighten agent static qualification without executing generated code: Python requirements are scoped to the requested function and include range-boundary evidence; the Bash Modelfile fixture checks argument guarding, direct-directory selection, basename extraction, sorting and filtering.
- Move embedding qualification from a hidden per-query Top-3 rule to explicit aggregate Jina policy thresholds in the fixture; experimental embedding comparisons remain measurement-only.
- Classify translation source-language leakage separately from target-language failure, strengthen graveyard-isolation regression coverage, and clarify the active-control-vs-retired-graveyard policy.
- Clarify that the common result envelope rollout is staged: embeddings/task/agent/translation/usecase are migrated first; OCR/RAG/generation keep their established record shapes until the next round.

## 0.11.0-1.0 - 2026-09-06

- Start the pre-1.0 benchmark/revalidation cleanup around the three-command boundary: `bc250 verify` checks current health, `bc250 benchmark` discovers candidates, and `bc250 revalidate` qualifies packaged defaults.
- Add a small common benchmark result envelope (`outcome`, `failure_kinds`, `diagnostics`, `checks`, `metrics`) and adjacent JSON/text summaries without removing the established CSV and JSONL interfaces.
- Fix demonstrated evaluator defects: task relevance now gates parsed task content, translation requires meaningful target-language output with consistent normalization, production use-case acceptance no longer rejects valid intermediate weekday reasoning, and agent results separate raw format, syntax and requirements.
- Canonicalize OCR markup for text-fidelity scoring while keeping table/reading-order structure separate; add embedding hard-case and target-margin diagnostics.
- Record swap start/peak/end plus peak delta so sequential BC-250 UMA runs do not misattribute previously allocated swap to later models.
- Remove disqualified comparison definitions from normal model discovery while retaining their Modelfiles in a source-only graveyard.

## 0.10.0-1.3 - 2026-09-06

- Make repeated installs quieter and more idempotent: reuse one transient Hugging Face authentication decision across normal and agent model groups, suppress the second full model catalog after selection, disable unsupported Xet advisories, avoid no-op Ollama re-enable/restart churn, and restart private Podman services only when configuration changed or the live path is unhealthy.
- Correct 40-CU status semantics: live SPI/WGP routing is the availability signal, while kernel/RADV numeric CU counters are labeled diagnostic; `bc250-40cu status` and `bc250 status` now surface the live routed-CU summary instead of implying that the kernel counter is the active total.
- Align status wording with the verifier for expected BC-250 cpufreq/cpuidle behavior and normal inactive agent mode, and make an unavailable `needs-restarting` helper an explicit unchecked state rather than a pseudo-result.
- Add compact `bc250 verify --summary` output for installer use and remove the duplicated memory/CU/parity report from routine installation; detailed `bc250 verify` and `llm-run-diagnose` remain explicit troubleshooting commands.
- Accept `--owui-token-file` as an alias for `--token-file` in `bc250 openwebui-setup` so credential-file naming is consistent across installer, verifier, revalidation and Open WebUI helpers.

## 0.10.0-1.2 - 2026-09-05

- Refine the guided installer UX: lazy Hugging Face authentication only when model bytes are actually needed, a defaultable protected Open WebUI administrator API-key-file choice without re-entering the detected path, clearer persistent-vs-live 40-CU wording, live-manager service detection, and a concise successful-completion command summary.
- Advance `bc250 revalidate` to v3.9 with a compact foreground dashboard showing elapsed time, numbered application phase, stage, heartbeat age and recent benchmark outcomes while the systemd worker remains authoritative; make `status` human-readable by default with `--raw` for scripts, distinguish the installed harness from the harness that produced the recorded run, and keep routine agent qualification pinned to the package-default Qwen model so catalog additions cannot silently widen or change the run.
- Make revalidation startup quieter by suppressing the transient systemd enable message and replacing duplicate filesystem tables with one storage-headroom line.
- Add `bc250 verify --owui-token-file FILE`, report model registration by normal lane, and classify absent standard CPU cpufreq interfaces as informational when the package SMU governor is healthy instead of producing two non-actionable warnings.
- Add `agentic-gemma4-12b-fable5-tau2-q4-k-m`, `exp-gpt-oss20b-unsloth-ud-q4-k-xl`, and `exp-qwen38-4b-empero-q6-k` as opt-in comparison Modelfiles. Experimental catalog growth remains non-blocking for routine package/revalidation runs and production roles are unchanged.

## 0.10.0-1.1 - 2026-09-05

- Recreate the Tika and Open WebUI Quadlets after installer firewall/Quadlet reconciliation and skip firewalld reloads when the HTTP policy is already current, preventing stale Podman DNS/host-gateway state after updates.
- Add `bc250 install --owui-token-file FILE`; Open WebUI setup now offers token-file choice 3, suggests an existing protected `/root/owui-test.key`, and reuses the transient authenticated token for final desired-state verification without persisting it.
- Split `bc250 verify` container-path diagnostics into private Tika DNS, Tika HTTP, `host.containers.internal` DNS and per-lane Ollama connectivity checks.
- Advance `bc250 revalidate` to v3.8 with an early Open WebUI private-network preflight before model benchmarks, clearer helper failure output, and a live foreground phase/stage indicator; `--detach` retains immediate-return behavior.
- Keep the static `llm-run-diagnose --no-load` report model-neutral instead of selecting an arbitrary installed experiment.
- Reduce update noise by avoiding redundant kernel-devel reconciliation when 40-CU is already prepared and suppressing the redundant full model catalog during baseline task/embedding reconciliation before the single optional selection.

## 0.10.0-1.0 - 2026-09-05

- Stabilize `bc250 revalidate` v3.7 so child benchmark/sampler failures cannot invoke global recovery, successful workers do not delete/reload their own active systemd unit, and bundles retain the harness journal plus shell error context.
- Use the package-facing `bc250-office-documents` Open WebUI workspace model for authenticated chunk/system-context experiments; record helper outcomes and skip tuning when package-owned OWUI state is drifted.
- Increase the direct `rag-quality` answer budget to 1024 tokens by default, classify retrieval/answer/citation/thinking-budget exhaustion separately, and add a diagnostic default-vs-`think=false` A/B without changing the production preset.
- Keep noninteractive generic generation benchmarks production-scoped unless experimental models are explicitly named or `BENCH_INCLUDE_EXPERIMENTS=1` is set.
- Keep experiment documentation validation one-way: documented experiment IDs must exist, but adding another structurally valid `exp-*` Modelfile no longer fails package validation merely because the prose inventory has not yet been expanded.
- Add the Qwen3.8 9B, Qwythos 9B and TIR Qwen3.5 9B non-thinking experimental definitions while leaving production defaults unchanged.
- Keep completed revalidation work state inspectable until `cleanup` or the next `start`; `status` now reports the bundle for the current run.
- Make authenticated OWUI helper errors fail as infrastructure only after their exit/outcome data are written, while quality status `3` remains nonfatal.
- Improve agent acceptance diagnostics and align the Bash fixture with its stated spaces-in-path requirement rather than an unstated arbitrary-newline requirement.

## 0.10.0-0.7.testing - 2026-09-04

- Preflight custom Ollama service overrides before invoking the pinned upstream installer; reject upstream-looking units with operator additions.
- Remove installer-history/package-baseline/network-before-state bookkeeping under the pre-1.0 greenfield contract.
- Add `ensure` semantics to memory and swap helpers and delegate those decisions from `bc250 install`.
- Move persisted Open WebUI providers/task/embedding/RAG settings into one package-owned `desired-state.json` consumed by the supported API helper.
- Simplify normal/agent mode switching around the four static package units and add `bc250 reset` as the preferred full-appliance reset command.
- Correct remaining command privilege/RAG benchmark wording and simplify XFS dedupe restoration so failures propagate without a blind exception catch.
- Refresh source pins without changing the release: Ollama 0.33.3, Apache Tika 4.0.0-full with the Open WebUI Tika-4 API contract, and the current CU live-manager revision; Open WebUI and the governor remain current.

## 0.10.0-0.6.testing - 2026-09-04

- Package all four Ollama lane units, including the main service; the pinned upstream installer supplies the binary but no longer owns service policy.
- Keep Open WebUI non-boot-enabled until the resumed installer has established normal topology and registered the baseline task/Jina models.
- Define normal mode as main + task + embedding and make unified model operations switch temporarily into agent mode when needed.
- Add a lightweight fresh-install lifecycle acceptance test for the primary reboot boundary and model-before-Open-WebUI activation order.

## 0.10.0-0.5.testing - 2026-09-03

- Correct `bc250 revalidate` so benchmark acceptance status `3` remains nonfatal while unexpected benchmark failures propagate to worker recovery; re-establish normal Ollama after the `num_batch` sweep.
- Report the full live CU routing dashboard and classify routed/problem cells without requiring a universal `40/40` count.
- Require successful service quiescing for XFS dedupe and surface restoration failures instead of ignoring them.
- Make `bc250 install` the single owner of Fedora update policy, expand its setup-plan summary, restore source-tree model-setup executability, and clarify the 4K embedding cap comments.

## 0.10.0-0.4.testing - 2026-09-03

Finish the installer/storage pass without widening the runtime architecture. The
repository-root `install` is now a small bootstrap: update Fedora, install the
selected RPM, then hand off to the RPM-owned `bc250 install`. RPM `%post` is
limited to package integration and the persistent Open WebUI signing secret;
service, firewall and SELinux provisioning happens only in the explicit guided
installer.

`bc250 install` shows the current setup plan, avoids no-op root-LV growth and
package/model work where practical, combines Fedora/kernel and TTM preparation
before one primary reboot, and asks for models once using global indexes, names,
ranges, `recommended`, `production` or `all`. A second reboot is requested only
when persistent 40-CU mode is already configured and the prepared replacement
AMDGPU module is not yet running.

Model registration now skips only when the validated source, rendered Modelfile
and correct Ollama-instance registration are all current. Large downloads report
filesystem headroom. New `bc250 storage` tooling reports GGUF/Ollama duplication,
performs explicitly confirmed XFS `FIDEDUPERANGE` sharing on verified pairs,
optionally prunes fully verified offline GGUF source copies, and removes 40-CU
cache trees only for kernels no longer installed. The real XFS experiment
recovered about 46 GiB while retaining both logical GGUF and Ollama paths, so
reflink dedupe is now a supported explicit operation rather than a feasibility
question.

Add `bc250 revalidate` as the packaged, opt-in whole-appliance revalidation
harness. It uses package-native state paths, keeps phase reports inside the final
bundle, recovers the main Ollama service between destructive long-prefill
candidates when needed, and removes transient worker/unit state after a final
tarball is safely written. This remains a pre-1.0 diagnostic tool rather than a
mandatory package validation gate.

## 0.10.0-0.3.testing - 2026-09-03

Tighten the runtime before the installer/storage pass. Bound both dedicated
embedding Modelfiles to the service's 4096-token context so an existing 32K
model definition no longer defeats the small embedding lane. Keep Jina as the
default pending the required same-board retrieval and GPT-OSS coexistence rerun.

Persist Open WebUI's signing secret in package state so container recreation does
not invalidate existing sessions/API credentials. Fix agent boot-state verification
to inspect `UnitFileState`, accepting `static` as the intended non-boot-enabled
state. The already-integrated explicit agent restoration-status handling remains
unchanged.

Make benchmark process status match benchmark meaning: task and agent acceptance
failures now return the existing quality-fail status `3`; translation comparison
normalizes harmless Unicode dash and locale-number formatting, and supports an
explicit source/target direction A/B without changing the production LFM role.

## 0.10.0-0.2.testing - 2026-09-02

Close the remaining installer review gap without changing the appliance runtime
architecture. The guided installer now records whether the **original** stdin was
interactive before `script(1)` creates its transcript pseudo-terminal, propagates
that state into the child process, and uses it for model, Hugging Face and Open
WebUI prompts. A pipe or `/dev/null` therefore stays non-interactive even when the
transcript child itself owns a PTY. Unattended selections continue to come from
the existing `BC250_*_SELECTION` variables; unset categories skip cleanly.

Retain the reviewed agent restoration diagnostics, conservative firewalld/SELinux
ownership handling, Open WebUI response-shape validation and Ruff cleanup from the
0.10.0 release review. The official Ollama install script remains fetched from the
immutable v0.33.2 release commit rather than the moving `ollama.com/install.sh`
entry point, and its expected SHA-256 is now pinned and verified before root
execution. The verified upstream script still downloads versioned Ollama binary
archives over HTTPS without repository-pinned per-asset checksums; document that
remaining boundary instead of overstating it as full end-to-end artifact
verification.

Fedora 44 now publishes kernel `7.1.12-200.fc44`. The 7.1.12 stable delta itself
is a networking/GSO fragment-reassembly panic fix. The intervening 7.1.11 stable
update also contains AMDGPU devcoredump fixes that allocate ring buffers per ring
and avoid a recursive reservation-lock/self-deadlock while formatting a dump after
a hung job. Those changes improve failure diagnostics/recovery paths but do not
provide evidence for changing the measured TTM-only memory profile, 1850-MHz
governor ceiling, Mesa policy or Ollama settings. The 40-CU workflow remains
dynamic and must be prepared against the exact running kernel after an update.

## 0.10.0-0.1.testing - 2026-09-01

Harden the release after validation review. Report failures while restoring
normal Ollama lanes after an agent setup or mode-switch error, preserve unknown
legacy firewalld/SELinux ownership during purge, and let non-TTY model-only runs
use selection variables or skip cleanly. Validate Open WebUI response shapes,
pin its root-executed Ollama installer helper to the signed v0.33.2 release
commit, and clear the release's Ruff findings.

Make the runtime separation explicit around the BC-250's shared-memory limits.
Normal appliance mode uses main Ollama on 11434, task Ollama on 11435 and a
dedicated embedding Ollama on 11437 with a 10-minute keepalive. Coding/agent
work on 11436 is intentionally exclusive: entering agent mode stops the normal
lanes, and leaving it restores them. This avoids treating four independent
Ollama processes as if the 16-GB UMA pool could safely host four large models.
GPT-OSS 20B remains the expected memory-edge production case and should be
re-benchmarked with the dedicated embedding lane after deployment.

Upgrade the digest-pinned Open WebUI baseline to v0.11.3. Add
`bc250 openwebui-setup init|apply|status`, which uses supported Open WebUI admin
APIs to persist the package-owned main/task provider configuration, task model,
dedicated embedding endpoint, reviewed RAG baseline and additive model presets.
Fresh interactive installs can create or sign in the administrator and apply the
baseline without storing credentials. Non-interactive installs never block; an
operator can provide `OWUI_API_KEY` temporarily or run setup later. Package model
imports are additive so unrelated operator models, users, prompts and knowledge
remain operator-owned.

Enable the local/offline Open WebUI application baseline while retaining
firewalld/nginx as the actual security boundary. Verification understands normal
versus exclusive-agent mode, checks the embedding model on 11437 and can perform
an authenticated desired-state comparison only when `OWUI_API_KEY` is supplied.
The package deliberately leaves `RAG_SYSTEM_CONTEXT=false` for a later real-corpus
A/B test. Fedora Mesa 26.2+, ROCm, 2000-MHz operation and model pruning stay documented as future evaluation items
rather than being mixed into this release. No pre-v1 Open WebUI database backup
automation is added.

## 0.9.7-0.11.testing - 2026-08-31

Use the 2026-08-31 reboot-by-reboot Fedora 44 / kernel 7.1.10 revalidation to
simplify the fresh-machine memory profile to `ttm.pages_limit=4194304` and
`ttm.page_pool_size=4194304`. Removing the deprecated explicit `amdgpu.gttsize`
and the full `amdgpu.ppfeaturemask` override did not reduce measured model
throughput, stability or usable GTT on the tested 40-CU board. The installer now
converges older four-argument profiles to this TTM-only baseline; status, verify,
diagnostics and removal keep enough legacy awareness to migrate or clean older
installs safely. Ollama version verification is API-first so a root/systemd
environment without `$HOME` no longer produces a false CLI panic.

Keep the normal governor policy at 350-1850 MHz with busy-flag demand tracking.
The same revalidation found fixed 1750 MHz roughly five percent slower on the
prefill samples, while fixed 1850 stayed close to busy-flag performance. Upstream
`cyan-skillfish-performance-mode --on` selected 2000 MHz despite the configured
1850-MHz normal maximum; the package therefore documents that mode as an explicit
operator override, recommends `--fixed-frequency 1850` for normal fixed-max
comparisons, and verification reports an active clock above the configured range.

Add opt-in, fixture-driven benchmark lanes for DE<->FR office translation and a
small embedding->retrieval->Gemma-E4B grounded-answer acceptance chain. Extend OCR
scoring with recoverable row/field structure and two deterministic harder scans,
report task-model language requirements separately from structural compatibility,
and add an optional cold/warm repeated-prefix generation pair for Ollama 0.33.x
cache measurement. These model/hardware benchmarks are not part of `make validate`.
Open WebUI keeps conservative `RAG_SYSTEM_CONTEXT=false`,
`CHUNK_MIN_SIZE_TARGET=0`, `RAG_EMBEDDING_BATCH_SIZE=1` and asynchronous embedding
disabled until real appliance measurements justify changing them.

Rename the top-level operator guide to `MODELS.md` and record current benchmark
conclusions there, including comparison candidates whose promotion case is now
exhausted without deleting their Modelfiles. Fix the stale OCR-count prose, update
installer/command/RAG/governor/memory documentation, retain the reviewed 40-CU
fork pending a provenance-delta audit, and document a real sustained thermal-soak
procedure separately from the short regression thermal wave.

## 0.9.7-0.10.testing - 2026-08-31

Upgrade the digest-pinned Open WebUI image to v0.11.2, including its reasoning
streaming/tool-state/security fixes. Declare the main/task/agent Ollama backends,
show only production chat models on the enabled main connection, disable direct
browser connections/frontmatter pip installs, and enforce bounded office upload
size/count/extensions. Ollama services created or normalized by the install/setup
helpers set `OLLAMA_NO_CLOUD=1`; older optional task/agent services are left untouched
until their setup helper is rerun.

Make the BC-250 fresh-machine profile explicitly set `amdgpu.gttsize=14750`,
`ttm.pages_limit=4194304`, `ttm.page_pool_size=4194304`, and
`amdgpu.ppfeaturemask=0xffffffff`. Verification now flags `amd_iommu=on`, lingering
`nomodeset`, and community-documented bad kernel ranges. The 16-GiB TTM setting is
kept because it is the project-tested profile, while external BC-250 guidance is
documented alongside it.

Add the model unregister workflow so Ollama registration/unreferenced blob data
can be removed while the local GGUF/state is retained for reuse. Remove
the redundant per-model production/experiment/embedding fetch aliases (MTP keeps
its distinct fetch workflow), retire the `apply-safe` memory alias, centralize
runtime pins in `config/runtime.env`, and stop testing an arbitrary total model
count. The operator-selected Modelfile catalog itself remains unchanged.

Post-audit corrections make the production roles executable rather than merely
documented: restore LFM2.5 as a dedicated implicit DE↔FR translator; add
`bc250 maintenance model-baseline` to store request-level `think=false` for the
production Qwen3.5 base model in Open WebUI without replacing Ollama's native
renderer/parser; and explicitly disable follow-up, autocomplete, web-search-query
and retrieval-query task generation while keeping titles/tags enabled. Paginate
Open WebUI knowledge lookup across all search pages, add a five-case production
role acceptance lane plus a main-instance RAG model-switch latency lane, and fix
the 128-MiB application / 256-MiB nginx upload documentation and stale experiment
catalog prose.

Final installer/model-manager hardening makes the guided `install` script
self-contained when copied beside the RPM, skips the RPM transaction when the
exact package NEVRA is already installed, and lets the RPM post script detect the
official `/usr/local/bin/ollama`. Model administration now exposes only canonical
categories plus `all`; the then-current all-category unregister workflow applies the
retained-source cleanup across every catalog, while `sudo bc250 model list`
reports protected retained GGUFs accurately. Static `--no-load` diagnostics no
longer warn about the deliberately absent resident model, and unpinned Mesa
version differences are reported as reference information rather than package
configuration warnings.

Use the final 2026-08-31 benchmark rerun to tighten interpretation without
changing deployed defaults: GLM-OCR remains the office OCR fidelity leader; the
harder embedding fixture leaves Jina/Qwen tied at 11/13 Recall@1 with the same
two near-duplicate misses; LFM2.5 2.6B is retained as a task challenger after
returning empty tag/query output; and the agent validator now checks small
static semantic requirements instead of calling merely compilable code correct.
Clarify that remote OCR sources remain Ollama-managed main+projector bundles in
0.33.2 rather than misleadingly placing only the main GGUF in the package source
tree.

## 0.9.7-0.9.testing - 2026-08-31

Make **Ollama 0.33.2** the package-standard runtime while keeping the BC-250 on
the same explicit Vulkan/one-model service architecture. The Linux-relevant
0.33.x change is improved cancelled/resumed prefill-cache correctness in 0.33.0;
0.33.1/0.33.2 are mostly MLX/desktop/proxy follow-ups for this appliance. Preserve
top-level `think`, request-time `system`, embedding and unload API behavior.

Make generation prefill and context-capacity points unload the runner first so
the stronger 0.33.x shared-prefix cache cannot distort raw prompt-ingestion
comparisons; bump generation benchmark metadata to 7.4. Keep production sampling
and reasoning policies unchanged. Refresh install/verify/diagnostic text, add a
documented 0.32.15 rollback path and optional Vulkan `cap_perfmon` guidance.

Retain all 28 operator-selected Modelfiles. Update Granite 4.2 experiment comments
to keep their explicit 32K context bound because upstream 0.33.x reports document
128K auto/full-context OOM risk on <=16 GB shared-memory systems; refresh Ling and
Jina runtime notes without changing their model parameters.

## 0.9.7-0.8.testing - 2026-08-31

Use the first full 0.9.7-0.7 production/category run to tighten benchmark
interpretation rather than changing production model profiles. Keep LFM2.5 on
the reasoning-capable latency budget even during explicit `think=false` tests,
reduce natural-stop warning noise, and bump generation metadata to 7.3.

Match Open WebUI 0.11.1 task JSON extraction while retaining a separate strict
raw-JSON signal and an informational language hint. Give agent fixtures enough
shared budget for native reasoning, reject empty final code, and capture thinking,
answer presence, `eval_count` and `done_reason`. Make the embedding fixture harder
with multilingual near-duplicate/conflicting office facts.

Retain the operator's broader experimental comparison pool for the next full
rerun and add compact Modelfiles for Qwen3.8 4B Distill Q6_K, Granite 4.2 3B/8B,
Ling 3.0 Tiny, LFM2.5 2.6B Q6_K as a task challenger, and Qwen2.5-Coder 7B
Q5_K_M (single-file Unsloth GGUF) as a coding baseline. GLM-OCR and OvisOCR2
remain the packaged OCR comparison pair.

## 0.9.7-0.7.testing - 2026-08-30

Correct generation-latency interpretation for reasoning-capable models after the
first full JSONL review. Keep the existing 96/64-token latency cap for explicit
non-thinking profiles, but use 512/384 for policies where reasoning can consume
the shared Ollama `num_predict` budget. Preserve `NUM_PREDICT_LATENCY` as a global
override and add an optional `NUM_PREDICT_LATENCY_THINKING` split override.

Remove the semantic `[reqid ...]` cache-busting text in favor of harmless leading
blank-line prompt variants. Record whether a streamed final answer actually
started plus answer/thinking character counts, warn when a latency request reaches
`done_reason=length` without final content, and persist context-truncation warnings
and near-limit notes in JSONL. Clarify that streamed `/api/chat` records are the
preferred qualitative source for families whose raw `/api/generate` output may
contain native reasoning markers. Generation benchmark metadata is now 7.2.

## 0.9.7-0.6.testing - 2026-08-30

Upgrade the digest-pinned Open WebUI baseline from v0.11.0 to v0.11.1 for its
security/access-control, RAG/knowledge, streaming and native Ollama reasoning-history
fixes while retaining the existing three-Ollama/Tika architecture. Keep Tika on
major version 3 and explicitly leave knowledge-file retention disabled.

Expose the new `TASK_MODEL_PARAMS` control at `{}` rather than introducing an
unmeasured task-sampling profile. Refresh the task benchmark compatibility labels,
RAG/upgrade documentation and smoke-test guidance without changing the compact task
prompts or enabling ORJSON/new agentic Open WebUI features.

## 0.9.7-0.5.testing - 2026-08-30

Harden manager-owned GGUF reuse with schema-2 state metadata: unchanged size,
mtime and ctime use the fast path; changed/legacy state is SHA-256 verified before
reuse. Model cleanup now retains local source files when an Ollama registration
cannot be removed.

Require confirmed model unload before measurements labelled cold, normalize
scheme-less Ollama hosts, and let agent benchmarks inherit deployed sampling by
default (`AGENT_TEMPERATURE` remains an explicit deterministic override).

Make RAG front matter a strict documented YAML subset, require `source_file` to
remain inside its collection's `sources/` directory, and reject active/source
symlink escapes. Protect reusable RPM source archives and the generated Cargo
vendor archive with local SHA-256 sidecars; `sources-check` now verifies them.

Remove the dead sensor logger and obsolete `install-cu-manager` /
`pull-embedding-model` compatibility commands. Rename the narrow speed-only
experiment helper to `bc250 compare-mtp`. CI now runs on pushes and pull requests
and adds Fedora Ruff/ShellCheck before the RPM build. Follow-up hardening catches
malformed Open WebUI sync response types cleanly, rejects tab-indented RAG metadata,
keeps install-manifest sources inside the source tree, and excludes Ruff/Python caches
from handoff/source archives.

## 0.9.7-0.4.testing - 2026-08-30

Fix the reviewed Jina embedding source to the upstream Q4_K_M GGUF carrying
`pooling_type` metadata, paginate the complete Open WebUI upload inventory before
pruning, and make the agent benchmark respect the isolated service residency
policy with guaranteed immediate unload.

Bind benchmark thermal/GPU/VRAM/GTT sampling to one selected AMD DRM device,
use its edge/on-die temperature for the 80/83/85 C thresholds, and bump generation
benchmark metadata to 7.1 for the changed telemetry semantics. Add embedding
dimension validation and exception-safe per-model unload cleanup.

Make OCR quality scoring penalize hallucinated output with token precision/F1 and
normalized character similarity while retaining exact required-field/order checks.
Align compact task fixtures with Open WebUI 0.11.0 message-window/tag/query
behavior, remove the legacy experiment helper's global `think:false`, and set a
fresh-install Open WebUI privacy baseline for sharing, code execution/interpreter
and memories. Clarify that `BENCH_MODE=production` remains a generic
production-configuration comparison; role-specific use-case benchmarking stays
deferred.

## 0.9.7-0.3.testing - 2026-08-30

Add a compact `bc250 benchmark agent` lane for the isolated port-11436 service.
The deterministic fixtures validate Bash/Python syntax and required structured
output without executing model-generated code. This keeps coding correctness
visible without adding a separate benchmark framework or dependency.

Harden embedding/OCR telemetry cleanup so sampler threads are stopped on request
errors. OCR now also reports required-field reading-order score. Task telemetry
and lighter category metadata remain intentionally unchanged.

Refresh benchmark, model and installation documentation, correct the source-tree
benchmark link, add `MODEL.md`, and document the pre-1.0 green-field installer
policy and intentionally flexible model revisions.

## 0.9.7-0.2.testing - 2026-08-30

Refactor `bc250 benchmark` into a thin dispatcher with stdlib-only Python suites
for generation, embeddings, OCR and the isolated Open WebUI task model. Generation
now separates a neutral cross-model mode from production Modelfile behavior, uses
model-family `think` policies compatible with Ollama 0.32.15, records response
JSONL and model digests, and treats short `done_reason=stop` separately from a
normal `length` limit.

Add request-time BC-250 telemetry for peak/p95 temperature, time at 80/83/85 C,
GPU busy/clock range, AMDGPU VRAM/GTT counters, minimum `MemAvailable`, maximum
swap use and Ollama allocation. `RUN_THERMAL=1` adds sustained decode windows.
Resource values are documented as overlapping UMA signals rather than independent
pools.

Add multilingual office fixtures and quality metrics for Jina/Qwen embeddings,
GLM/dots/Ovis/Chandra OCR and Open WebUI 0.11-style title/tag/retrieval-query
tasks. OCR prompts are model-specific and preserve source language.

Correct Qwen3.6 FableVibes to upstream `1.0 / 0.95 / 20` sampling, replace the
production Qwen3.5 stale experimental SYSTEM with the multilingual office prompt,
and add a source-grounded Open WebUI RAG template that reports insufficient
document evidence instead of silently falling back to model knowledge.

## 0.9.6-0.7.testing - 2026-08-27

Make Ollama **0.32.15** the package-standard runtime for BC-250 smoke tests; the
official installer helper now requests that version unless an operator deliberately
sets `OLLAMA_VERSION`. Verification and diagnostics warn, rather than fail, when a
different Ollama runtime is being compared.

Overhaul `bc250 benchmark` around useful BC-250/office measurements instead of a
single generation tok/s figure. The default `moderate` profile now separates cold
model-switch latency, warm latency, loaded decode throughput, document-prefill
throughput, context-capacity/truncation behavior, loaded Ollama allocation and host
memory/swap headroom. `conservative` is a shorter lower-context pass. Optional
embedding benchmarking uses `/api/embed` with a multilingual office batch; OCR
remains a real-page quality test through `bc250 ocr`. Dedicated task/agent stores
can be measured by pointing `OLLAMA_URL` at ports 11435/11436.

Make the fresh-install RAG baseline **moderate** at 1500-token chunks, 200 overlap
and Top K 8. Keep 1000/100/5 as the documented conservative alternative. Retrieval
query generation is disabled for the baseline so embedding/chunking quality is
measured before task-model query rewriting is introduced. Documentation now
distinguishes reindexing from source re-upload/re-sync.

`modelctl.py` removes redundant temporary `hf.co/...` OCR registrations after a
friendly packaged alias is created, while retaining safe status handling if cleanup
cannot occur. the RAG ingestion prune mode can also clear the final stale remote file
when a generated Originals/Français lane has become locally empty.

## 0.9.6-0.6.testing - 2026-08-26

Add the original RAG importer for the operator-owned `/srv/bc250-documents` tree. It
validates active Markdown front matter and source-PDF SHA-256 provenance, then
incrementally syncs each collection into separate Originals and Français Open
WebUI knowledge bases while keeping public/confidential boundaries distinct.
German originals remain authoritative; French translations are intended for
French queries. Remote files removed locally are retained unless `--prune` is
explicitly requested.

The package now creates `/srv/bc250-documents` as `root:root` mode `0750` and
ships a metadata-only Markdown template. No real office documents or API keys
are packaged.

## 0.9.6-0.5.testing - 2026-08-25

Add a privacy-oriented Open WebUI/Tika RAG baseline for German/French/English
office documents without adding another retrieval service or ingesting example
business data. Fresh installs now start with deterministic 1000/100 token
chunking, Top K 5, Markdown-header splitting, vector-only search, sequential
Ollama embeddings and Jina `Query:` / `Document:` prefixes.

`bc250 verify` reports the Open WebUI embedding/extraction defaults and checks
that the configured embedding model is registered with main Ollama without
running an embedding request. The installer points operators to the new RAG
guide after an embedding selection. Documentation covers Open WebUI v0.11.0's
Native-mode knowledge behavior, DE/FR cross-language evaluation, OCR-first
scans, reindexing, confidential data paths and complete stopped-instance
backups. A blank pilot evaluation TSV is packaged; no real documents are.

## 0.9.6-0.4.testing - 2026-08-25

Correct `bc250 ocr install/show` alias validation so an unknown OCR model exits
with status 2 before invoking the model manager or Ollama. Rename the GLM OCR
experiment to `exp-glm-ocr-ggml-q8-0` so its testing name reflects the actual
`ggml-org` source. Existing registrations under the old experimental name are
left untouched and may appear as unmanaged until the operator removes them.

MTP now explicitly adds `--no-cache-idle-slots` when supported alongside
`--cache-ram 0`. CPU power-state diagnostics ignore an unexpanded sysfs CPU
glob on systems where that interface is absent. Multi-command documentation
uses `former temperature helper --once` so the default continuous watcher does not block
following commands. Chandra keeps the currently published dotted upstream GGUF
filename `chandra-ocr-2.Q4_K_M.gguf`.

## 0.9.6-0.3.testing - 2026-08-25

Add four compact experimental office OCR definitions (GLM-OCR, dots.ocr,
OvisOCR2 and Chandra OCR 2) plus `bc250 ocr`, a thin list/install/show/test
wrapper over the shared model manager and main Ollama instance. GLM uses a 16K
context; Chandra remains a Q4_K_M compatibility probe pending real BC-250 image
testing.

Status and verification now report CPU topology, cpufreq driver/governor and
missing cpuidle states without adding CPU-unlock behavior. MTP disables the
llama.cpp RAM prompt cache when that option is available. Benchmarks warn when
`prompt_eval_count` stops growing and label SMU power as uncalibrated. Temperature
monitoring is continuous by default, while legacy diagnostics now match governor
v0.4.12 and the 1850 MHz package default.

## 0.9.6-0.2.testing - 2026-08-25

Correct model reuse so cached GGUF bytes are accepted only when repository,
revision and filename still match their recorded provenance. Modelfile-only
SYSTEM/PARAMETER edits continue to reuse the same bytes, while a changed source
identity triggers a download. Ornith Q5_K_M is pinned to the upstream commit
matching its packaged exact checksum.

Clean Fedora installation can now start its transcript with `tee` before the RPM
provides `util-linux-script`; `/usr/bin/script` is required only when a selected
model download needs visible progress. Guided MTP selection explicitly lists
and opts into its disabled download-only entries.

`bc250 status` again warns when root free space falls below `MIN_FREE_GB`. Model
listing reports known registrations on the wrong Ollama instance, firewall
verification checks every active zone plus accepting rich rules, and cache
cleanup documentation states that journal vacuuming is system-wide.

## 0.9.6-0.1.testing - 2026-08-24

This streamlining update expands the guided model stage to production, task,
agentic, embedding, experiments and MTP through one shared installer path. The
installer checks Fedora's `script` prerequisite before changing the system and
ends with the short `sudo bc250-40cu` next step while leaving CU activation
explicit and board-specific.

Model replacement now reuses an already validated GGUF when only source
metadata changes and rebuilds the Ollama registration; `--refresh` remains the
explicit way to fetch new bytes. Model discovery, validation and Ollama host
selection share fewer code paths without renaming or removing packaged models.

`bc250 status` now combines per-instance model storage, Hugging Face cache,
Podman, journal, memory pressure, zram, disk swap and swappiness visibility.
`bc250 maintenance clean-cache` is an explicitly confirmed rebuildable-cache
cleanup that retains GGUFs, Ollama models and Open WebUI data. Verification
checks the internal Ollama listener shape/firewall policy, CU status reports
stale kernel preparation, and deterministic validation cross-checks upstream
pins against the RPM spec.

## 0.9.5-0.3.testing - 2026-08-24

The optional maintenance stack now has one `bc250 maintenance` command for a
fast backup-only baseline, guided office scheduling, storage/backup status,
manual runs and clean schedule disabling. Local backups persist across missed
timer events and are serialized with idle I/O priority.

Upload pruning retains its safe dry-run default, treats zero as “disable this
rule” instead of “delete everything,” and preserves files whose age or size is
not trustworthy. Warm-up is still opt-in, now follows the current standard
office model and keeps it resident for only 15 minutes by default.

The former suspend-only helper is now an explicit `poweroff` or `suspend`
action. It covers HTTP as well as HTTPS/SSH/Ollama sessions, no longer fails
merely because Wake-on-LAN was not configured, and can require verified WOL
before acting. Documentation distinguishes same-disk recovery points from an
encrypted complete off-machine backup.

## 0.9.5-0.2.testing - 2026-08-24

The guided model stage is divided into four complete phases: production, task,
agentic and embedding. Each phase now lists, prompts and installs before the
next begins, while Hugging Face authentication is prepared only once. The
installer also distinguishes a same-NEVRA reinstall from a different-version
RPM transaction, verifies that the selected RPM is the one installed, avoids
repeating the 40-CU helper's activation message, and runs both verification
reports before returning a failure.

## 0.9.5-0.1.testing - 2026-08-24

Embedding models now use the same strict Modelfile discovery, Hugging Face
download, checksum and Ollama registration path as the chat categories. The
guided installer presents explicit selections for production, task, agentic
and embedding models; it no longer silently installs every discovered model in
a tooling category. Existing compatibility commands remain available.

The current operator-supplied model folder is retained and normalized to the
repository's strict metadata and storage rules. The Jina v5 small retrieval
GGUF is pinned to its verified upstream revision and corrected SHA-256. Current
recommended roles now point to Gemma 4 E2B/E4B, LFM 2.5, GPT-OSS 20B, Jina v5,
Gemma 3 1B and Ornith 1.5 while all other Modelfiles remain selectable for
testing.

## 0.9.4-testing - 2026-08-24

The verifier now prints the exact Ollama version and scans recent Ollama and
kernel journal entries for `ErrorDeviceLost`, command-submission memory errors
and AMDGPU compute-ring timeouts. Ollama Vulkan updates are documented as
reviewed smoke-test candidates rather than automatic recommended baselines; a
smaller per-model `num_batch` is documented only as a diagnostic for the
reported long-prompt timeout case.

The Fedora kernel, governor and existing 40-CU upstream inputs remain unpinned
from runtime kernel versions and otherwise unchanged.

## 0.9.3-testing - 2026-08-23

This integration update pins Open WebUI v0.11.0 by its OCI index digest while
retaining the existing Ollama, private Tika, persistent-data, loopback and
privacy settings. Clean installations initialize the current schema directly.
Because v0.11.0 includes database schema changes, existing installations must
take a complete offline snapshot of `/var/lib/open-webui` before upgrading.

The Fedora kernel workflow remains tied to the kernel actually running, not to
a release number. Installation and 40-CU preparation use `uname -r` and the
matching kernel-devel tree; verification reports the AMDGPU module path and
vermagic and warns when the module must be rebuilt after a kernel update. The
governor remains pinned to v0.4.12 with `fix-freq = false`,
`method = "busy-flag"` and the fresh-install 1850 MHz maximum.

The shell validation entry point no longer depends on `/dev/fd`, allowing the
same checks to run in restricted build environments without changing the test
scope.

## 0.9.2-testing - 2026-08-21

This focused hardware-maintenance update pins Cyan Skillfish governor v0.4.12
at commit `be9537fc36f24b17570088cafa8c79365f80fee8`. Fresh installations keep
the existing conservative usage policy, now expressed as `fix-freq = false`
and `method = "busy-flag"`. Operators should enable `fix-freq` only for the
eight-core GPU-frequency reporting problem; the optional `kernel` usage method
still requires a separately patched compatible kernel.

`bc250 verify` now reports the running kernel, matching kernel-devel/build tree,
AMDGPU module path and vermagic, installed governor version and effective
`fix-freq`/usage-method settings. A kernel/module mismatch produces an explicit
warning to rebuild and reapply the 40-CU module after a Fedora kernel update.
No Fedora kernel release is hard-coded, and the existing Vulkan-oriented Ollama
configuration remains unchanged.

## 0.9.1-testing - 2026-07-23

This operational update adds `bc250 status`, a concise read-only overview of
the kernel, live CU report, governor, all three Ollama instances, web services,
memory, swap, storage and sensors. The existing verifier remains the detailed
pass/fail tool.

The swap profile now reports `vm.swappiness` and accepts an optional
`SWAPPINESS=0..200` override. It records the previous runtime value so profile
removal and full purge can restore it. If the variable is unset, existing
system policy is left alone. Sensor checks now include fan readings and
available PWM controls without installing an experimental fan-control stack.

Fresh installations use a 350–1850 MHz governor range. The 2000 MHz curve point
remains available for deliberate operator overrides, and `%config(noreplace)`
continues to preserve an existing governor configuration during upgrades.

## 0.9.0-testing - 2026-07-22

This update removes duplicated Ollama catalogs and makes each strict
`.Modelfile` the complete discoverable model definition. Packaged templates are
read from `/usr/share`; operator additions and same-name overrides are read
from `/etc/bc250-llm-server/models.d`. Production and experiment downloads
still require an explicit selection, while task and agentic setup keep their
dedicated Ollama instances on ports 11435 and 11436.

MTP retains its TOML because its llama.cpp context and draft-token fields do
not belong in an Ollama Modelfile. Revisions remain flexible and SHA-256
metadata is optional; downloaded files are still hashed and recorded locally.
The build now places source and binary RPMs together in `dist/`, declares the
Fedora `util-linux-script` dependency needed for visible Hugging Face progress,
and includes an installed-files overview.

## 0.8.1-testing - 2026-07-22

This maintenance release adds a bounded, explicit full-purge path, retains
live model-download progress and integrates default-off 40-CU preparation.

### 40-CU preparation

- The guided installer installs development files for the exact running kernel
  and prepares the replacement AMDGPU module without enabling additional CUs.
- Kernel source is cached, repeated builds are skipped, and the module embedded
  in the rebuilt initramfs is inspected before preparation succeeds.
- `status` now distinguishes the on-disk module, initramfs copy and actually
  loaded driver instead of reporting an on-disk patch as active.
- Secure Boot/signature enforcement is detected before an unsigned replacement
  is installed. Activation remains one explicit command and reboot.
- Corrected module verification so `pipefail` cannot misclassify a valid built
  module, and activation now skips the redundant preparation pass when the
  installed and initramfs copies are already verified.
- Added `install --models-only` to resume optional production, task, agentic and
  embedding setup after a reboot or interrupted system-setup run.

### Uninstall

- Added `sudo former uninstall alias`, guarded by a destructive confirmation phrase.
- The purge removes package-owned configuration, all appliance model/UI/cache/
  backup data, isolated Ollama instances, official Ollama installed by this
  setup, containers, network, profiles and generated services.
- It removes CU live-manager persistence and restores verified stock AMDGPU
  module backups for every affected installed kernel before rebuilding module
  metadata and initramfs.
- The guided installer records packages that were absent before its own package
  transactions. Purge removes only that recorded set; it never guesses on an
  upgraded installation without a record.
- Pre-install firewalld HTTP access and the SELinux network boolean are
  recorded and restored instead of being silently reset.
- Filesystem growth and ordinary Fedora upgrades remain irreversible.

## 0.8.0-testing - 2026-07-22

This is the first cleanup step toward 1.0. It keeps the appliance features and
current model set while reducing the two most costly maintenance areas.

### Build

- The source manifest now records pinned commits, URLs and archive names only.
  Per-archive SHA-256 and required-member bookkeeping were removed.
- `make sources` reuses non-empty cached inputs and fetches only missing ones.
- `make clean` preserves the source cache. `make sources-check`,
  `make clean-sources` and `make distclean` make cache handling explicit.
- Release RPM checksums are still generated in `dist/SHA256SUMS`.
- The guided installer excludes Fedora's older Ollama package, verifies safe
  removal of an existing copy, and no longer sends `latest` as a version query
  to the official Ollama installer.
- The RPM now carries a sysusers declaration and provides its own `ollama`
  account capabilities, eliminating the dependency on Fedora's Ollama RPM.

### Models

- Consolidated model fetching, validation, state, registration and cleanup in
  one focused `modelctl.py`; the public command and TOML catalogs remain.
- Model selection accepts stable ids and Ollama display names as well as the
  existing numeric indices and ranges. Invalid selections now fail clearly.
- Minimal source/checksum state is reused for commits, tags, branches and
  `latest`; use `--refresh` when a moving revision should be fetched again.
- Hugging Face authentication is resolved only when a download is required.
  `HF_TOKEN` or `--token-file` is validated as `ollama`; an invalid or missing
  token falls back to anonymous downloads. Tokens are no longer written to
  operator shell files.
- Model-manager messages are line-buffered and Hugging Face downloads retain a
  pseudo-terminal, keeping status and live byte progress ordered in installer
  transcripts.
- Low-space installation now stops with an explicit cleanup command instead of
  offering destructive cleanup in the middle of a download workflow.
- Cleanup is explicit, asks for confirmation, removes local artifacts and
  registrations, and never edits `%config(noreplace)` catalogs.

### Preserved

- All current production, experiment, task, agentic and MTP catalog entries and
  Modelfiles.
- Strict Modelfile name/source/revision/GGUF/path validation and BC-250
  `num_gpu 99` / `num_keep 256` parameters.
- Main Ollama on 11434, task Ollama on 11435 and agent Ollama on 11436.
- Pinned governor, 40-CU unlock and CU live-manager sources.

## 0.7.1-testing - 2026-07-22

This update focuses on operational stability during model installation on a
pre-production BC-250 appliance.

### Why

- Model fetches were brittle when Hugging Face rate limits or private/gated
  access required a token: the previous prompt was one-shot and not clearly
  validated as the `ollama` service account.
- Operators could select models interactively, but nonstandard sudo/TTY setups
  could fall back poorly and make it hard to trust what would be installed.
- State-file reuse is useful, but testing moving revisions sometimes needs a
  single explicit command to force a new GGUF, hash and Ollama registration.
- Low disk space is common on local LLM appliances. The manager should offer a
  safe cleanup path before failing a large download.

### Changed

- The model acquisition workflow now validates `HF_TOKEN` with `hf auth whoami` using the
  `ollama` account.
- If no valid token is available and a TTY exists, the installer offers:
  `[P]ersist`, `[T]his run only` and `[S]kip`.
- Persisted tokens are written to the invoking sudo user's `.bashrc` instead of
  silently targeting root when `SUDO_USER` is available.
- Added `--refresh` to force GGUF download, SHA-256 calculation and Ollama
  registration even when the state file matches.
- Added a low-space cleanup prompt. The default threshold is 30 GiB, or a higher
  explicit/catalog minimum if one is configured; it can be overridden with
  `--cleanup-threshold-bytes` or `BC250_CLEANUP_FREE_BYTES`.
- Added explicit model cleanup for enabled production and
  experiment Ollama models.
- Cleanup removes the Ollama registration, source GGUF and adjacent
  `.bc250.json` state file, then disables the installed TOML catalog entry when
  possible.
- If automatic catalog editing is unavailable or fails, cleanup prints the exact
  `sudoedit` command and model id to disable manually.

### Preserved

- Existing command-line arguments remain supported.
- TOML catalogs remain the only model catalog format.
- State files, Modelfile rendering, strict metadata validation and ordinary
  Ollama registration behavior are preserved.
- Production and experiment downloads remain disabled by default.
- Existing `%config(noreplace)` package behavior is unchanged.
