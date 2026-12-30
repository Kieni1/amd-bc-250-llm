# Durable development decisions

These are development guardrails, not operator procedures. A newer entry may supersede
an older one, but old rationale is retained. Backfilled entries below are grounded in
the package's existing `MODELS.md`, changelog and current implementation; no raw
evidence tarball is invented where it is not present in this source archive.

## DEC-001 — Keep the interactive main lane warm

**Status:** ACTIVE  
**Decision:** Keep normal main-lane residency at 20 minutes rather than unloading
after every request. The lane is a shared product-role lane, not a permanently warm
GPT-OSS lane; whichever production model was used most recently remains resident under
Ollama's normal single-model keep-alive policy.

**Observed:** Historical GPT-OSS evidence records roughly 24–25 s cold load versus
roughly 2–3 s warm response. Making the main lane ephemeral avoided one overlap case
but imposed large-model reload latency on subsequent chat. Maintenance warm-up now
defaults to the routine-office Gemma E2B model, while GPT-OSS remains the deep-reasoning
and worst-case production memory reference.

**Interpretation:** Normal interactive UX depends on warm main-lane residency; task-model
selection must fit safely beside the worst credible warm production model rather than
solving memory pressure by making every chat cold.

**Retest only if:** main-lane model/runtime behavior changes enough to materially alter
cold-load latency or a separately justified product policy changes normal residency.

## DEC-002 — Reject Qwen3.8 4B Distill for the normal task role

**Status:** ACTIVE / RETIRED CANDIDATE  
**Exact model:** `exp-qwen38-4b-distill-empero-q6-k`

**Observed:** Focused task quality improved with a larger output budget, but deliberate
simultaneous residency with warm GPT-OSS caused severe memory pressure and the task
service was OOM-killed.

**Decision:** Keep this exact Distill model out of normal discovery and do not promote
it to the normal task lane. This does **not** apply automatically to the separate active
`exp-qwen38-4b-empero-q6-k` general comparison.

**Retest only if:** a materially smaller revision/quant is evaluated, the physical or
runtime memory topology changes materially, or warm-main residency changes for an
independently justified reason.

## DEC-003 — LFM2.5 1.2B Q6_K is the normal task default

**Status:** ACTIVE  
**Exact model:** `task-lfm25-1.2b-instruct-liquidai-q6-k`

**Observed:** The package history records 15/18 direct quality, 15/18 live Open WebUI
quality, and 9/9 deliberate true-overlap trials beside warm GPT-OSS without additional
swap growth or serious OOM/GPU warnings.

**Decision:** Use LFM2.5 1.2B as the dedicated task default; keep Gemma 3 1B as a
fallback/control rather than reverting because of old baseline familiarity.

**Retest only if:** current task quality regresses, Open WebUI changes the task contract,
or a challenger first beats quality and then proves equal-or-better coexistence.

## DEC-004 — Verify core install before optional maintenance and companion setup

**Status:** ACTIVE  
**Decision:** Full interactive installation runs core appliance verification before
optional maintenance/WOL/Pi/export setup.

**Observed:** Optional maintenance may enable an evening safe-power timer. Enabling that
policy before final installation verification creates an avoidable race between
qualification and power management.

**Retest only if:** the maintenance setup can no longer affect power state before the
installer exits, or installer verification is redesigned with equivalent protection.

## DEC-005 — Use impact-based qualification and temporary specialist lanes

**Status:** ACTIVE

**Decision:** Do not run one giant hardware/quality campaign after every source change.
Use a shared source gate, then qualify only the subsystems affected by the change. Run
full `bc250 advanced revalidate` for meaningful release/milestone qualification or material
runtime/topology changes. Open temporary specialist chats for active quality lanes rather
than maintaining many permanently synchronized specialist handovers.

**Observed:** The project now has independent production roles, a canonical benchmark
result contract, whole-appliance revalidation, Git-only decision memory and several
quality lanes with different acceptance semantics. Older parallel handovers duplicated
current model/package facts and drifted at different rates; documentation/test-only
releases did not create a technical reason to re-run all expensive BC-250 campaigns.

**Interpretation:** Confidence is improved by testing the changed contract deeply, not by
repeating unrelated expensive tests. Shared evidence conventions plus a current
validation matrix preserve cross-lane visibility without copying the whole project state
into every specialist prompt.

**Retest only if:** impact-based qualification misses a cross-lane regression in practice,
or package architecture changes so strongly that most subsystems become coupled again.


## DEC-006 — Strengthen main-model qualification without changing production policy

**Status:** ACTIVE

**Decision:** Keep `prod-gpt-oss20b-ggml-org-mxfp4`, Ollama `0.34.0`, the current
governor/CU policy and current KV defaults while the main-model qualification cycle is
open. Strengthen candidate evidence before considering promotion.

**Required candidate evidence:** backend-aware completion integrity; exact runtime/build
and meaningful flags; KV type; highest-precision feasible KV reference methodology; a
tiny semantic sanity stage; optional 4K/16K context evidence; optional sustained
thermal/CU evidence for finalists; GPU-journal/error capture; gfx1013 runtime-default vs
`n_ubatch=384` comparison when the affected path warrants it; and MTP draft acceptance
evidence when speculative decoding is tested.

**Do not infer yet:** no global KV-default change, no forced F16, no forced 32K tests, no
global `n_ubatch=384`, no governor/CU policy change, no Ollama upgrade and no new main
model promotion without real BC-250 evidence.

**Retest only if:** upstream/runtime changes invalidate one of these gates, or real BC-250
evidence shows that a gate is either insufficient or unnecessarily expensive.

## DEC-007 — Reject Qwen3 4B for the concurrent background-task role

**Status:** ACTIVE / ROLE-SPECIFIC REJECTION  
**Exact model:** `exp-qwen3-4b-lmstudio-q6-k`

**Observed:** Two cheap canonical task screens reached 5/6, making this the strongest
current task-quality challenger. Exact-source task-lane staging then caused global OOM.
A second task-tuned staging attempt bounded to 4096 context and 128 predicted tokens
still caused global OOM during a tiny survival request, killing the warm GPT-OSS main
model and other user services.

**Decision:** Do not spend further qualification time on this model for the concurrent
background-task role on the current 16 GB topology. This is a role-specific rejection;
it does not retire the model from unrelated general/main experiments.

**Retest only if:** the physical/runtime memory envelope changes materially, or a
materially smaller source/quant is being evaluated for the task role.

## DEC-008 — Treat the eight-case DE/FR suite as a translation screening gate

**Status:** ACTIVE

**Observed:** The repaired canonical eight-case German/French screen is saturated:
several materially different candidates reach 8/8. Translate-Gemma E4B and Ministral
both produced 24/24 confirmation evidence; TIR Qwen3.5 9B reached 8/8 when tested with
an explicit non-thinking request contract. Production LFM reproduced known weaknesses
at 6/8. Large 27B/35B models can also reach 8/8 while leaving impractically little
memory headroom.

**Decision:** An 8/8 result means "advance to harder discrimination", not promotion or
model equality. Do not repeat the same canonical screen merely to rank models already
known to saturate it. The next translation decision gate is the harder Stage-2 corpus,
followed by the real authenticated Open WebUI product path for the narrowed finalists.

**Current Stage-2 set:** Translate-Gemma E4B, Ministral 8B, TIR Qwen3.5 9B non-thinking,
and Qwen3.6 35B only as a quality upper-bound comparator.

**Retest only if:** the canonical fixture/evaluator or the tested model definition/request
contract changes materially enough that the earlier screen is no longer comparable.

## DEC-009 — Select Translate-Gemma E4B for bounded translation integration

**Status:** SUPERSEDED BY DEC-010 — historical pre-promotion decision
**Exact model:** `exp-translate-gemma4-sub-e4b-17s-q4-k-xl`

**Observed:** Stage-2E on the authenticated Open WebUI product path compared seven
configurations against the hard DE↔FR corpus. The strongest deployment configuration
was Translate-Gemma with the exact explicit-direction v1 system contract, direction in
the user wrapper, thinking policy omitted and `max_tokens=2048`. It reached 10/16 hard
passes (2/8 DE→FR, 8/8 FR→DE), 16/16 target-language checks and 72/78 advisory semantic
dimensions, with 6.91 s mean wall time, 23.01 s p95 and 8362 MiB minimum MemAvailable.
The 1024-token configuration truncated the long FR→DE case at exactly 1024 output
tokens; the 2048-token configuration completed it at 1376 output tokens.

TIR Qwen3.5 9B also reached 10/16 but only 65/78 semantic dimensions, produced different
outputs on every repeated case, averaged 10.60 s and fell to 5871 MiB minimum
MemAvailable. Forcing `think:false` on Translate-Gemma reproducibly broke the focused
FR→DE `Avoir` case and is therefore rejected for this role.

**Decision at the time of Stage-2E:** Stop broad translation-model comparison. Integrate
Translate-Gemma as two explicit-direction package-owned roles using the exact Stage-2E
system prompt, no forced thinking policy, `max_tokens=2048`, and direction only through
the exact tested user wrapper. The maintainer subsequently accepted the production
identity switch in DEC-010 before post-install package verification. This record remains
the evidence boundary for how the model/configuration was selected; it is not the current
production-state decision.

**Known caveats:** Translate-Gemma still localizes protected DE→FR financial typography,
omits the trailing ordinary-language sentence in one targeted bullet case, and renders
the focused `Avoir AV-19` concept as `AV-19:` rather than an explicit accounting term.
The package does not claim byte-for-byte protected-literal preservation. Numeric
comparison must nevertheless treat locale-equivalent one-decimal forms such as `8.1`
and `8,1` as the same value.

**TIR retest only if:** the integrated Translate-Gemma path cannot meet the required
product contract for a model-level reason, or a materially different TIR model/runtime
becomes available.

**Evidence:** `bc250-translation-stage2e-config-bundle-20260917-232916.tar.gz`,
SHA-256 `63fa90ea1187b7c878da0067d3f0be91e5a9e9faadbb4c919c7ed2a374f80c1c`.

## DEC-010 — Normalize task/translation production identities for 0.11.2-0.2+

**Status:** ACCEPTED — source policy; installed-device verification still required.

**Context:** The task lane has one proven deployable model, LFM2.5 1.2B. The older
Gemma 3 1B fallback/control remains materially weaker. Stage-2E selected Translate-Gemma
E4B and closed the broad translation tournament, while the old LFM production translator
is useful only as a rollback/reference. Keeping all of those identities simultaneously
in active task/production discovery obscures the actual appliance defaults.

**Decision:**

- keep `task-lfm25-1.2b-instruct-liquidai-q6-k` as the sole active task-lane model;
- retire `task-gemma3-1b-unsloth-ud-q4-k-xl` to the source graveyard;
- promote the selected translation weights as
  `prod-translate-gemma4-sub-e4b-17s-q4-k-xl`;
- make the explicit `bc250-office-translation-de-fr` and
  `bc250-office-translation-fr-de` presets the active production translation roles;
- retire the old `prod-lfm25-8b-a1b-liquidai-q6-k` identity and retain the same LFM
  family only as `exp-lfm25-8b-a1b-liquidai-q6-k` for deliberate rollback/comparison;
- retire Hunyuan-MT and Ministral translation-only challengers and the old experimental
  Translate-Gemma alias from routine discovery;
- keep TIR Qwen3.5 9B experimental because it still has a broader office/RAG comparison
  purpose independent of its closed translation deployment path.

**Boundary:** This is a source/catalog promotion based on the accepted Stage-2E evidence
and maintainer decision. It does not claim that the newly named production identity has
already passed the post-install current-release real-device gate. That verification remains
required before calling the new release fully qualified on the appliance.

**Retest only if:** a retired model gains a materially new role, runtime/hardware envelope,
or evidence that directly addresses its recorded rejection/supersession reason.

## DEC-011 — Fail closed on coding-helper completion integrity

**Status:** ACTIVE

**Decision:** `bc250 code` must keep native model reasoning separate from the final
product output. The package uses Ollama `/api/chat` with `think:true`, consumes only
terminal non-empty `message.content`, rejects `done_reason=length` and literal reasoning
markers in final content, and must not replace an existing destination file unless all of
those checks pass. Output replacement remains atomic.

The package default request budget remains 3072 tokens. A larger default is not adopted
merely because one workflow truncated; use `CODING_AGENT_NUM_PREDICT` for bounded
real-device A/B evidence first. Static agent evaluation likewise treats reasoning leakage
as a format failure and must not weaken syntax/requirement checks to hide model misses.

**Why:** real product-path evidence showed that useful final code could be preceded by
reasoning, and that some responses could exhaust the output budget before a complete final
answer. Writing either form directly into a target file violates the coding-helper product
contract even when the underlying model is otherwise capable.

**Retest only if:** Ollama changes the chat completion/thinking contract, the default agent
model changes materially, or bounded BC-250 evidence supports changing the default output
budget.


## DEC-012 — Make model lifecycle state explicit in the public CLI

**Status:** ACTIVE

**Decision:** Treat model management as three explicit states—catalog definition, manager-owned
source/provenance, and Ollama registration—and expose lifecycle verbs that match those states:
`list`, `status`, `path`, `apply`, `refresh`, `unregister`, `remove`, and `purge-retired`.
Do not preserve the pre-0.11.3 `install`/`cleanup`/`resolve` grammar as aliases; legacy forms
produce migration hints instead.

`apply` converges to the current catalog while reusing verified source bytes; `refresh`
explicitly re-fetches source; `unregister` retains verified GGUF/state; `remove` also removes
manager-owned source/state. `status` and `apply` consume the same read-only inspection model so
currentness is not inferred independently by multiple callers.

**Why:** the old interface hid materially different operations behind `install --refresh` and
`cleanup --keep-gguf`, made reinstall/update/drift handling unclear to operators, and encouraged
callers to reason about state separately. The package is pre-v1.0 and intentionally chose a
clean contract over compatibility aliases.

**Retest only if:** real operator use shows the new verbs remain ambiguous, a lifecycle operation
cannot be represented without unsafe flag combinations, or a future package state model changes
materially. Do not restore old aliases merely to avoid updating callers/docs.

## DEC-013 — Keep task-tag JSON strict; fix repeated double-object output in the prompt

**Status:** ACTIVE

**Decision:** Keep the existing strict task evaluator and 128-token tag budget. The
package-owned tag-generation prompt must explicitly place broad themes and specific
subtopics together in one `tags` array and require exactly one raw JSON object with no
second object, prose or Markdown.

**Why:** Installed 0.11.2-0.5 and 0.11.3-0.2 both produced the same `tags-de` failure:
the model emitted two individually sensible JSON objects, apparently separating broad
and specific tags. The evaluator correctly rejects that product output. Reclassifying or
loosening the evaluator would hide a real format-contract defect; clarifying the prompt
addresses the demonstrated ambiguity while preserving the acceptance contract.

**Retest only if:** the focused six-case task qualification still shows repeated structural
failure after the 0.11.3-0.3 prompt, Open WebUI changes its task prompt/template contract,
or the production task model changes. Do not increase the budget or relax single-object
JSON merely to make the current model pass.


## DEC-014 — Measure MTP against the same target/runtime and keep the external server unprivileged

**Status:** ACTIVE — source contract; Phase-1 qualification and corrected Phase-2 optimization evidence recorded.

**Decision:** The first MTP qualification campaign compares each selected target GGUF with
the same llama.cpp build, context/cache/ubatch/request settings twice: speculative decoding
disabled, then `draft-mtp` enabled. An unrelated Ollama model is not a valid speedup baseline.
The runner verifies manager-owned source state/SHA, port/process/memory/runtime prerequisites,
and launches the external `llama-server` as the `ollama` service user rather than root.
Qualification evidence must include draft accepted/proposed counts, completion integrity,
throughput, MemAvailable/swap, exact model/runtime identity and severe GPU/kernel faults.
Missing draft-acceptance telemetry is an incomplete MTP qualification, not a silent pass.

The bounded first-campaign set is Qwen3.5 9B, retained Qwen3.6 27B control, HauhauCS
Qwen3.8 27B IQ2_M and Qwen3.6 35B-A3B. All remain disabled/download-only and outside
generic convergence.

**Current evidence note:** That list describes the original campaign design. The 35B stock configuration
subsequently failed baseline memory fit and is retired; YMQ XS-TI was added later and independently
qualified. Corrected Phase-2 testing is complete enough to keep current package defaults unchanged,
with only Qwen3.5 depth 2 remaining as an optional confirmation target. See DEC-021 and
`development/model-runs/2026-09-19-mtp-final-qualification.md`.

**Why:** The pre-hardware helper compared an MTP server to an unrelated Ollama baseline,
which could not isolate speculative-decoding speedup, and it lacked one evidence bundle for
resource/runtime/fault analysis. Manager-owned GGUF permissions also made direct ordinary-user
launch ambiguous. The 0.11.3-0.4 lane resolves those measurement/privilege defects before the
first real campaign without turning MTP into a production dependency.

**Retest only if:** real BC-250 evidence shows a concrete runner/comparison defect, llama.cpp
changes the MTP telemetry/CLI contract, or a candidate requires a materially different runtime
path. Do not keep polishing the framework without hardware evidence.

## DEC-015 — Keep install-time model reconciliation fast, bounded and MTP-safe

**Status:** ACTIVE

**Decision:** `bc250 install` may use the shared model-state inspector to render its optional
ordinary-model picker, but install-time state discovery must not turn into an unbounded runtime
probe or an accidental MTP acquisition path. Generic combined `apply all` / `refresh all`
therefore never select the MTP category. The 1.9 interactive overview may show disabled MTP rows,
but only an explicit MTP ID/index/range may prepare one; broad `all` / `recommended` / `production`
installer groups exclude MTP. `bc250 advanced mtp prepare` / `bc250 model apply mtp ... --include-disabled`
remain direct specialist paths. The known-inactive agent
Ollama lane is skipped during registration discovery, and remaining local registration probes
have a short timeout rather than being allowed to stall setup indefinitely. GGUF integrity is
unchanged: matching schema-4 (or compatible legacy) file identity may use the recorded verified SHA fast path, while
changed/legacy identity still forces a full checksum. Required models that are fully unchanged
may be summarized by category, but any actual download, source metadata/permission repair,
Modelfile drift or registration repair must remain visible.

**Why:** Installed pre-refinement `0.11.3-0.4.fc44` showed correct model state and a clean
54/0/0 verifier, but the optional picker took noticeably long to appear and the initial required
convergence printed a redundant catalog/current-model stream. The same run also demonstrated that
showing disabled MTP indexes without a clear lifecycle distinction created operator ambiguity even
though MTP is a separate experimental llama.cpp lane. The 1.9 refinement resolves that ambiguity by
using standalone status labels and explicit-only MTP selection while retaining broad-group exclusion.
These are UX/runtime probe issues, not reasons to weaken source verification.

**Retest only if:** a bounded active-lane registration timeout causes false UNKNOWN states on a
healthy BC-250, a future topology changes which Ollama lanes are intentionally inactive during
normal setup, or the package deliberately changes MTP from an explicit experiment into normal
appliance convergence. Do not speed setup by skipping checksum validation when recorded file
identity has changed.

## DEC-016 — Keep installer maintenance and companion choices independent and surface marginal PASS evidence

**Status:** ACTIVE — carried forward in 0.11.3-1.7.

**Decision:** The guided full installer must finish core appliance verification before any
optional maintenance or Raspberry Pi work, then present local BC-250 maintenance and Pi/companion
integration as separate choices. Local maintenance can be configured independently; both choices remain optional/default-No, and existing local maintenance may be left unchanged explicitly. Selected optional setup is checked
for its relevant protected configuration/timer/SSH/account/export invariants before the installer
reports success. The completion footer stays concise: one block each for validation/benchmark,
models/runtime lanes and further setup, followed by the installed documentation root and the
important configuration/state/evidence/log paths.

Whole-appliance revalidation keeps its existing acceptance policy. A minimum MemAvailable below
512 MiB but still above the unchanged 128 MiB hard floor is an informational tight-headroom
diagnostic, not a failure. Likewise, a use-case answer that satisfies its acceptance contract but
ends at its output budget remains PASS while being surfaced under `Diagnostics`.

**Why:** Exact installed 0.11.3-0.4 showed that the appliance can be fully healthy while the
installer still asks too many optional questions after the operator has no interest in maintenance
or a Pi. The same revalidation passed 8/8 but exposed two useful marginal facts only in deep
evidence: GPT-OSS/Jina reached 193.36 MiB minimum MemAvailable, and `office-draft-e2b` passed
semantic acceptance with `output-budget`. Hiding those facts makes a green summary look roomier
than the evidence actually is; turning them into failures would instead change policy without a
quality/safety basis.

**Retest only if:** real operators find the new top-level gate hides a necessary fresh-install
choice, selected optional setup can pass the post-check while remaining unusable, or repeated
BC-250 evidence shows the 512 MiB visibility threshold should become an actual qualification
limit. Do not move the 128 MiB hard floor or convert accepted output-budget events into failures
without new evidence and an explicit policy decision.

## DEC-017 — Keep RAG qualification deterministic and dimension-separated

**Status:** ACTIVE — introduced in 0.11.3-1.1 source and carried forward.

**Decision:** Direct `rag-quality` qualification must remain deterministic and reviewable.
Acceptance terms use normalized token boundaries so shorter dates, numbers, identifiers or
currency fragments cannot collide inside larger correct values. Equivalent wording belongs in
explicit fixture metadata (`required_any`, `required_any_groups`, case-scoped `numeric_values`)
rather than fuzzy matching or an LLM judge.

RAG evidence keeps target retrieval, all-required-source retrieval, fact/abstention, language
and citation as independent checks. Language evaluation may report `not-measurable` for short
numeric/identifier-dominated answers; that state may be non-failing but must not be presented as
a positive language match. Canonical RAG summaries also validate the expected case-ID set exactly
once, with structural completeness separate from semantic quality and infrastructure health.

The Open WebUI product-path qualifier must resolve the live model surface before creating
temporary benchmark state. An exact active preset ID is authoritative; a raw Ollama base model
may be mapped only when one active preset matches it. Ambiguous/unknown mappings fail early with
actionable preset IDs. Benchmark evidence retains only the sanitized active
`preset_id -> base_model` mapping, not the raw authenticated model-export response. Open WebUI
readiness is HTTP-based rather than inferred from systemd state.

**Why:** The broader RAG campaign exposed scorer false negatives where `9 November` matched inside
`19 November`, `7 March 2028` inside `17 March 2028`, concise English technical answers lacked
stopwords, and semantically equivalent office wording was rejected. Those are evaluator defects,
not model-quality findings. A deterministic explicit schema fixes the defects without weakening the
quality bar or making benchmark results depend on another model.

**Retest only if:** a demonstrated false positive/negative survives the explicit fixture contract,
new multilingual cases show deterministic language evidence is systematically insufficient, or a
new RAG case type requires an additional independently meaningful scoring dimension. Do not add
fuzzy scoring merely to improve model pass rates.


## DEC-018 — Restore benchmark residency and report resident-session resources

**Status:** ACTIVE — introduced in 0.11.3-1.3 source.

**Decision:** Direct `rag-quality` may isolate the answer and embedding lanes for deterministic
measurement, but it must not leave the appliance in a different Ollama residency state. The
benchmark snapshots the normalized `/api/ps` residency sets before destructive isolation, restores
the same model sets on every exit path, verifies the result, and treats restoration failure as an
infrastructure failure. Reload requests intentionally omit an explicit `keep_alive` so each Ollama
service applies its configured/default lane policy; exact remaining expiry time is not reconstructed. The shared Ollama client owns this lifecycle helper so benchmark callers do
not grow separate unload/reload implementations. Embedding-only registrations are restored through
`/api/embed` when a generation load request is not valid for that model.

RAG resource reporting uses the existing telemetry sampler and chronological aggregation contract.
Each request retains MemAvailable start/min/end and swap start/peak/end; the canonical RAG summary
adds a resident-session view with first start, minimum, final state, MemAvailable end delta and
`swap_peak_delta_mib` (peak observed swap minus starting swap). These are evidence/diagnostic
improvements only; this contract does not introduce a new memory or swap failure threshold.

**Why:** Current RAG testing showed that per-case swap deltas can hide cumulative pressure while a
model remains resident, and external harnesses had to restore residency themselves after isolation.
State restoration and chronological resource visibility are therefore benchmark-integrity concerns,
not model-tuning features. Exact installed 0.11.3-1.4 subsequently confirmed the fail-closed boundary:
RAG quality passed 4/4, but Jina restoration failed because the embedding-only fallback supplied an
empty `/api/embed` input that Ollama 0.34 rejects. Release 1.5 fixes the probe payload without changing
the restoration contract or lane keep-alive policy. Reusing the existing client and sampler keeps the
pre-v1.0 implementation small and avoids a second lifecycle/telemetry framework.

**Retest only if:** Ollama changes its residency/load semantics, a benchmark legitimately needs to
leave residency changed by explicit operator request, or repeated BC-250 evidence justifies a new
resource-policy threshold. Do not turn the current diagnostic values into failures without that
evidence.


## DEC-019 — Keep Gemma E4B as the production RAG answer model on the 16 GiB profile

**Status:** ACTIVE — based on the completed 2026-09-19 BC-250 RAG campaign.

**Decision:** Use `bc250-office-documents` /
`prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl` as the production Open WebUI document/RAG answer
role for the current 16 GiB BC-250 profile. Keep `bc250-office-advanced` /
`prod-qwen35-9b-unsloth-q6-k` available for its separate higher-quality general-office role,
but do not present or preload Qwen 9B as an equivalent long-residency RAG default.

**Observed:** Corrected direct scoring gave Gemma 94/96 overall (95/96 fact, 96/96 language,
95/96 citation, 96/96 retrieval) and Qwen 93/96 overall (95/96 fact, 96/96 language, 94/96
citation, 96/96 retrieval); both also passed 8/8 abstention probes. The authenticated Open WebUI
short path passed 36/36 turns per model. The deciding evidence was sustained residency. Gemma
completed 42/42 continuous-residency turns with about 2.7 GiB MemAvailable remaining and no
safety/residency failure. Qwen had no quality failure before abort, but fell to roughly 338 MiB
minimum MemAvailable and reached the campaign's configured 512 MiB safety floor during the third
subrun.

**Interpretation:** This is a resource-safety/product-role decision, not a Qwen answer-quality
rejection. Gemma provides substantially more sustained-residency margin on the present 16 GiB UMA
profile while retaining comparable RAG quality. The 512 MiB value was the campaign's safety-abort
setting and does not replace the separate whole-appliance revalidation policy.

**Retest only if:** the BC-250 memory profile changes materially, Qwen/model/runtime memory behavior
changes materially, or a future document-answer model provides a clear product benefit that justifies
a new comparison. Do not reopen broad RAG answer-model tournaments without such a trigger.

## DEC-020 — Keep new Qwen3.8 27B candidates bounded and role-specific

**Status:** ACTIVE — candidates now have current BC-250 evidence; production roles remain unchanged.

**Decision:** Add ISTA GSQ/RCO IQ3_XXS as an opt-in deployability/RAG-oriented text experiment and
retune the already-packaged ISTA IQ3_S entry as the quality-first main-model experiment. IQ3_XXS
was introduced at 16K with the upstream Qwen3.8 non-thinking sampling profile and is intended to be
called with `think=false`; DEC-024 supersedes that initial context with the safer current 8K default.
IQ3_S starts at 8K with the upstream thinking profile and is intended for
`think=true`. Neither changes the production Gemma E4B RAG role, Open WebUI desired state or current
GPT-OSS/Qwen production roles. Vision projectors and MTP payloads are deliberately excluded from
these Ollama experiments so first BC-250 evidence isolates text-model deployability/quality.

Add `qwen3.8-27b-ymq-xs-ti-mtp` as a disabled/download-only native-MTP challenger to the existing
HauhauCS Qwen3.8 27B IQ2_M control. Keep both at 8192 context and draft depth 2 for the first device
comparison. Exact IDs remain the evidence contract; no convenience alias is added for the YMQ
challenger.

**Why:** ISTA currently publishes IQ3_XXS as a 10.1 GB strong all-round point and IQ3_S as an 11.8
GB recommended/task-lossless point. The YMQ XS-TI file is about 10.2 GB, close to the 10.32 GB
HauhauCS IQ2_M control, and provides a same-class architecture-aware mixed-precision MTP comparison.
These are explicit product questions, not production promotions: can a dense Qwen3.8 27B provide
useful quality/deployability on the 16 GiB appliance, and does the YMQ MTP quant improve the Qwen3.8
27B speed/quality tradeoff under matched runtime settings?

**Current evidence update:** YMQ XS-TI now passes BC-250 MTP Phase-1 qualification at 8K/depth 2
with deterministic baseline/MTP parity and clean safety/restoration. It showed faster baseline decode
and stronger absolute long-generation MTP throughput than the earlier HauhauCS evidence, but lower
observed memory headroom; do not equate smaller GGUF size with lower runtime memory. The IQ3_XXS 16K RAG follow-up then produced five correct cited answers before memory pressure
progressively collapsed to roughly 0.28 GiB MemAvailable and the safety harness aborted; unloading
recovered roughly 13.8 GiB. This rejects the 16K configuration on the current 16 GiB profile but is
not enough evidence to promote the model on quality. The two ISTA Ollama experiments remain opt-in
and still require role-specific product-quality/headroom qualification before any production
promotion.

**Retest only if:** an Ollama candidate is being considered for a production role or upstream
artifacts/runtime materially change. Final MTP package selection is recorded separately in DEC-026.



## DEC-021 — Treat MTP Phase 2 as optimization, not requalification

**Status:** SUPERSEDED BY DEC-026 — preserve as the pre-final-selection optimization record.

**Decision:** Treat `qwen3.5-9b-mtp`, `qwen3.6-27b-mtp` and
`qwen3.8-27b-hauhaucs-mtp` as Phase-1-qualified MTP configurations under the reviewed llama.cpp
Vulkan contract. Retire `qwen3.6-35b-a3b-mtp` from the active MTP catalog: the stock
8192-context / full-GPU configuration is a confirmed safety-fit failure before MTP inference, and
there is no current product-driven retest hypothesis. Preserve its exact definition in the
source-only MTP graveyard plus the historical model-run evidence. Phase 2 changes only the
draft-depth parameter family and is optimization of already working configurations.

Do not select a new draft-depth default from the first long Phase-2 sweep: that campaign accidentally
repeated catalog defaults and therefore provides repeatability/noise-floor evidence only. Require
approximately >=1.0% balanced improvement over the current catalog default before changing a depth,
with quality, completeness, safety, restoration and both 256/1024-token speedups passing. Tiny
sub-percent changes remain noise unless later evidence proves otherwise.

The package comparison harness must record catalog/requested/effective draft depth and prove the
requested MTP depth appears in the actual llama-server flags before inference evidence is accepted.
The corrected hardware canary already proved an override can reach effective depth 1; that canary
is plumbing evidence, not a depth-selection benchmark.

**Why:** The original three candidates and YMQ now demonstrate useful speculative decoding with
deterministic baseline/MTP parity. The corrected sweep answered the broad draft-depth question for
Qwen3.6 and HauhauCS and identified only one material unresolved default candidate: Qwen3.5 depth 2.
The 35B stock failure remains a baseline memory-fit limit rather than an MTP-performance result.

Corrected Phase-2 testing now supports keeping depth 2 for Qwen3.6 27B and HauhauCS Qwen3.8 27B.
Qwen3.5 depth 2 is the strongest exploratory candidate and exceeded the measured noise floor by a
material margin, but keep packaged depth 3 until confirmation-grade repeats are available if a
default change matters. YMQ XS-TI independently passes Phase-1 at depth 2; further YMQ depth tuning
is optional and only justified if preferred-role promotion is being considered.

**Retest only if:** changing Qwen3.5's package default requires confirmation-grade evidence, a
rigorous same-current-package YMQ/HauhauCS comparator is needed, YMQ is being promoted, the
model/quant/runtime changes materially, or a materially new product/hardware/runtime condition creates
a justified retest hypothesis. Do not rerun the retired 35B stock configuration unchanged.

## DEC-022 — Protect explicit credential files consistently

**Status:** ACTIVE — introduced in 0.11.3-1.7.

**Decision:** Any explicit package credential-file argument used for Open WebUI or Hugging Face
authentication must fail closed unless the target is a regular, non-empty file with no group/world
permission bits (normally mode `0600`). The RAG importer and model manager enforce the same contract
already used by Open WebUI setup/verification. Environment variables such as `OPEN_WEBUI_API_KEY`
and `HF_TOKEN` remain separate ephemeral credential inputs and are not subjected to filesystem
permission checks.

Do not silently chmod an operator-supplied secret and do not accept a permissive file merely because
the documentation recommends mode 0600. Report the path/mode problem without printing secret
contents.

**Why:** A source review found that Open WebUI setup/verification enforced private token files while
the RAG ingestion path and model-manager token-file path simply read them. The inconsistent implementation
made the package's credential-hygiene promise weaker at exactly the operator boundary where a leaked
API/HF token matters.

**Retest only if:** a supported credential provider requires a non-file secret transport, Fedora
permission semantics materially change, or a specific integration needs an explicitly documented
ACL-based alternative. Do not weaken the default private-file rule for convenience.


## DEC-023 — Keep MTP standalone and isolate Ollama residency explicitly

**Status:** ACTIVE — introduced in the final 0.11.3-1.7 source refinement.

**Decision:** Keep MTP as a standalone opt-in external llama.cpp runtime, not another persistent
Ollama/service lane. The model manager owns only catalog/provenance/source lifecycle for MTP. The
installer shows MTP in the normal indexed interactive model overview. MTP is still never fetched
implicitly: only an explicit MTP ID/index/range in `bc250 model install` (or the specialist prepare
path) may prepare it, while broad installer groups and generic combined convergence exclude MTP.

Before any MTP llama.cpp launch, snapshot every reachable package Ollama lane and drain all resident
models so unified-memory headroom and performance are not contaminated. A direct operator
`bc250 advanced mtp run` owns the temporary lifecycle and restores the exact pre-run residency set on exit,
using each lane's configured/default keep-alive behavior. `bc250 advanced mtp compare` and specialist
qualification use `drain-only` isolation and intentionally leave Ollama cold afterward. Neither path
changes normal/agent service topology. Restoration failure on the direct path is a command failure.

**Why:** MTP competes for the same ~16 GiB UMA as Ollama. Warm Ollama residency can invalidate both
fit and throughput evidence. At the same time, turning MTP into another persistent service/mode would
add lifecycle complexity without a product requirement. The split preserves clean experimental
isolation while keeping normal operator use state-preserving. The 1.9 UX refinement treats MTP as a
first-class catalog entry for discovery/explicit preparation without weakening that runtime boundary.

**Retest only if:** the external llama.cpp runtime or Ollama unload/load APIs change, MTP becomes a
first-class product role, or real-device evidence shows restoration/isolation is unreliable.

## DEC-024 — Bound ISTA Qwen3.8 IQ3_XXS to 8K on the 16 GiB profile

**Status:** ACTIVE.

**Decision:** Change `exp-qwen38-27b-ista-gsq-rco-iq3-xxs` from 16K to 8K context while
keeping its model identity, verified GGUF, non-thinking sampling and opt-in experimental role
unchanged. Do not create a parallel `-8k` catalog identity for the same source artifact.

**Why:** Sustained RAG qualification on the BC-250 showed the 16K variant answering its first
five RAG cases correctly with citations while MemAvailable fell from roughly 3.17 GiB after early
residency to ~0.67 GiB after case 5 and ~0.28 GiB before the next request, where the safety harness
aborted. Unloading recovered roughly 13.8 GiB. The operator subsequently attempted an 8K duplicate definition for
the same GGUF; the cleaner green-field contract is one model identity with the safer current
context default, which also lets `apply` reuse the existing verified source without a re-download.

**Retest only if:** runtime/model memory behavior changes materially or a concrete product need
requires larger context with measured headroom.


## DEC-025 — Make companion shutdown self-exemption exact and keep public SSH protected

**Status:** ACTIVE — introduced in 0.11.3-1.8.

**Decision:** Treat either endpoint of an established connection on a protected port as activity,
using the final two `ss` fields rather than fixed column numbers. The public
`bc250 maintenance request-shutdown` path never exempts its caller: an interactive SSH session
therefore defers shutdown. The dedicated `bc250-power-control` forced-command identity preserves
OpenSSH's `SSH_CONNECTION` tuple through its exact sudo rule and invokes the package-internal
`request-shutdown-companion` path. Safe-power may ignore only that validated tuple; every second
SSH connection and all other protected activity still defer. After all guards pass, request the
system power action with systemd's non-blocking mode so the decision service can finish cleanly.

**Why:** Exact installed 1.7 device testing proved the fixed-field parser missed the local SSH
endpoint and began a poweroff during an active administrator session. Correcting the parser without
a companion-specific boundary would then make the Pi's own forced SSH session self-deferring. A
general `--ignore-ssh` switch would be too broad; the exact authenticated tuple keeps human sessions
protected while allowing the restricted control identity to request the same BC-250-owned policy.

**Retest only if:** OpenSSH/sudo environment handling, `ss` output semantics, the companion identity,
or the safe-power transport changes. The next exact installed current release must first prove public
SSH defer and healthy 40-CU return-code behavior. Companion-only/second-SSH and real idle S5/WOL are
required before unattended poweroff is enabled, not as automatic gates for unrelated releases.

## DEC-026 — Encode the final MTP selection in the existing catalog

**Status:** ACTIVE — final package-facing MTP policy from the completed BC-250 campaign.

**Decision:** Keep MTP standalone, disabled/download-only and outside broad installer/Open WebUI/
Ollama convergence. The common interactive model overview may expose MTP with global indexes, but
only explicit ID/index/range selection prepares it. Use the existing MTP TOML catalog as the single runtime source for context,
draft and a deliberately small package-policy pair: `role` plus `recommendation`. The active set is:

```text
qwen3.5-9b-mtp             primary / fast         ctx 16384  draft 2
qwen3.8-27b-ymq-xs-ti-mtp  primary / general-27b  ctx 8192   draft 1
qwen3.8-27b-hauhaucs-mtp   alternative / specialist ctx 8192 draft 2
```

Retire `qwen3.6-27b-mtp` from active discovery while preserving its exact source definition and
positive historical qualification in the source-only graveyard. Keep `qwen3.6-35b-a3b-mtp` retired
for the already-proven stock-envelope memory-fit failure. Do not silently retarget ambiguous 27B
convenience aliases; remove them and require exact 27B IDs.

**Why:** Confirmation-grade Qwen3.5 testing selected depth 2: 256-token throughput was effectively
unchanged from depth 3 while 1024-token MTP throughput improved by about 9%, with higher acceptance
and slightly more memory headroom. YMQ depth 1 materially outperformed depth 2 at both reviewed
output sizes, kept about 2.8--3.0 GiB free-memory class and passed parity-quality checks. HauhauCS
retains a distinct short-output/parity niche. Qwen3.6 27B no longer has a strong package-facing niche
after the optimized Qwen3.8 results.

**Boundary:** `role` / `recommendation` are operator-presentation policy only. They do not alter
`enabled=false`, acquisition behavior, topology or automatic model selection. There is no benchmark
result ingestion, recommendation engine or automatic promotion/retirement state machine.

**Retest only if:** the external llama.cpp runtime/model artifacts/hardware envelope change
materially, or a concrete product workload shows the selected fast/general/specialist split is no
longer useful. A symmetric three-repeat YMQ depth-1 confirmation is optional evidence, not a release
gate.



## DEC-027 — Use the BC-250 reboot compatibility invocation for package-controlled reboot paths

**Status:** ACTIVE — exact-2.3 device evidence accepted; remaining pinned-upstream call patched in 0.11.3-2.4.

**Decision:** On BC-250 package paths that intentionally initiate a real reboot, do not invoke
`systemctl reboot`. Preserve the existing command contract where it is still appropriate, but use
`/usr/sbin/reboot` (operator-facing form: `sudo reboot`) because that invocation is repeatedly proven
reliable on the target appliance. Do not create a generic reboot wrapper merely to encode this rule.

The 2.3 repository-native source review found and changed the two persistent 40-CU enable/disable
`systemctl reboot` calls. Exact-2.3 installed-package acceptance then found a third reachable call
inside the pinned upstream CU live manager: its interactive CPU-core-unlock reboot prompt. That
upstream source is materialized only during RPM prep, so 2.4 corrects it through the existing
`packaging/patches/cu-live-manager-rpm-paths.patch`, replacing only that command with `/usr/sbin/reboot`. The
interactive prompt remains intact and upstream `--yes` remains non-rebooting.

**Why:** Exact installed 2.2 testing repeatedly distinguished `COMMAND=/usr/sbin/systemctl reboot`
from `COMMAND=/usr/sbin/reboot`. The former completed shutdown, started a new kernel and progressed
through substantial early boot before the retained journal ended and boot history recorded a crash;
the latter repeatedly reconstructed services, network, timers, firewalld, live 40/40 routing and a
clean authenticated verifier. Exact installed 2.3 again passed the supported `sudo reboot` path.
The evidence does not identify Tika, nginx, Ollama, networking, CU reconstruction, kernel restart or
generic systemd shutdown as the root cause, so the package change remains invocation-specific.

**Retest only if:** a future systemd/Fedora/hardware change proves `systemctl reboot` equivalent and
reliable on this appliance, or the package changes reboot ownership/contract. Exact 2.4 needs only a
bounded package/source-path check for the patched live-manager CPU-unlock workflow; do not
deliberately rerun the known-bad invocation merely to reproduce the failure again.

## DEC-028 — Make the Open WebUI product surface role-oriented and persist package policy

**Status:** ACTIVE — exact-2.3 Open WebUI investigation; implemented in 0.11.3-2.4.

**Decision:** Use the existing authenticated Open WebUI desired-state helper as the single package
authority for the persisted application values that define the BC-250 local-office contract. Keep
Arena disabled. Persist the existing local/offline defaults for external OpenAI, direct connections,
code execution/interpreter, memories and community sharing, and converge the upload size/count/
extension policy rather than relying only on fresh-database environment bootstrap values.

Keep the five production base models plus the dedicated task model active because package presets and
background tasks depend on them, but add package-owned workspace model overrides with
`meta.hidden=true` so the ordinary model selector presents curated office roles instead of
implementation details. Provider allowlisting remains a backend-availability mechanism; it is not
used as a substitute for UI hiding.

**Boundary:** This is an extension of the existing additive desired-state contract, not a second Open
WebUI configuration system. Unrelated operator models/users/prompts/knowledge remain untouched. Do
not add a custom Arena pool, model-order/default/pinning policy, CORS redesign, another provider/
service, direct DB edits or a generic configuration framework without a concrete product requirement.
`ui.enable_signup=false` remains the existing single-user bootstrap outcome rather than gaining a
second signup-control mechanism solely for this decision. Allowed-extension comparisons are
order-insensitive.

**Why:** Exact installed 2.3 product-path testing found the appliance functionally healthy but exposed
three ownership gaps: upstream-default Arena remained visible, raw production/task models were visible
alongside curated roles, and persisted upload/local-offline values could drift after database-side
administration without package status noticing. The supported Open WebUI APIs already expose all
three boundaries, so a small extension of current convergence is simpler and more honest than new
architecture.

**Retest only if:** Open WebUI changes its persisted config/model-override API semantics or the package
intentionally changes its role-based product surface. Exact 2.4 needs one bounded authenticated
apply/status/UI check plus harmless drift/reconvergence; it does not require another model campaign.

## DEC-029 — Keep pinned Open WebUI OpenAI-style adapter outside the external appliance contract

**Status:** ACTIVE — exact-2.3 attribution evidence; documented in 0.11.3-2.4.

**Decision:** Do not vendor-patch the pinned Open WebUI v0.11.3 container solely to make its
`/api/chat/completions` Ollama adapter a general external OpenAI-compatible BC-250 API. The package
uses that endpoint for bounded product-path testing, but does not advertise it as an external
integration contract. Package-owned callers that need a hard generation cap use Ollama-native nested
`options.num_predict`; keep the separately device-tested Open WebUI preset `params.max_tokens` path
unchanged.

Document the v0.11.3 limitations: root OpenAI-style `max_tokens` is not reliably propagated to Ollama,
`reasoning_tokens=0` can coexist with generated reasoning content, and Ollama length termination can
be surfaced as `finish_reason=stop`. Do not infer resource bounds or truncation/reasoning semantics
from those affected fields.

**Why:** Exact-device A/B attribution isolated these behaviors to the Open WebUI v0.11.3 adapter;
Ollama and the same models obeyed native `num_predict`. Carrying three container-code patches would
turn the appliance into an Open WebUI fork for a surface the package does not currently promise.
The safer pre-v1.0 boundary is explicit documentation plus native options in package-owned bounded
clients.

**Retest only if:** the appliance intentionally advertises Open WebUI's OpenAI-style endpoint as an
external contract, a newer pinned Open WebUI version is evaluated, or a package-owned caller starts
depending on root `max_tokens` / reasoning-token / finish-reason semantics. In that case qualify all
three adapter semantics together rather than fixing one field in isolation.



## DEC-030 — Retire failed long-run candidates and make pressure-heavy OWUI experiments admin-only

**Status:** ACCEPTED — 0.12.2-0.3 source policy; exact-device verification remains required.

**Context:** Corrected long-run scoring removed prior harness noise and left repeatable model-level
quality/resource signals. Experimental Gemma4 26B showed wrong/template-contaminated arithmetic and
output degeneration. Experimental LFM 8B reproduced the same DE→FR recommendation→obligation
strengthening as the production translator, so it is not a credible rollback solution. Qwen3.6 35B,
Qwen3.8 27B Unsloth and ISTA IQ3_S remained useful experiments but repeatedly operated with much
tighter UMA headroom than is desirable for routine ordinary-user selection. ISTA IQ3_XXS retained
the better deployability profile.

**Decision:**

- move Gemma4 26B and experimental LFM 8B to the source graveyard and add both identities to the
  installed retired-model catalog;
- remove the inactive legacy LFM Open WebUI preset and its dedicated quality-check wrappers; generic
  candidate screens remain available for deliberate archaeology;
- keep Qwen3.6 35B, Qwen3.8 27B Unsloth and ISTA IQ3_S package-managed in OWUI but
  admin/testing-only by default; keep ISTA IQ3_XXS as the ordinary-user 27B deployability comparison;
- on package-managed discovery records only, the package may remove its own historical `user:*:read`
  grant when changing a model to admin/testing-only, while preserving every unrelated administrator
  grant;
- normalize paired Markdown emphasis and Unicode presentation before semantic literal matching so
  formatting-only review noise does not become a model-quality defect.

**Boundary:** This does not alter production Gemma E2B/E4B, GPT-OSS Deep, lane architecture,
`OLLAMA_MAX_LOADED_MODELS=1`, or the no-generic-scheduler decision. Model/runtime acceptance remains
part of the new exact-device 0.12.2 campaign.

## DEC-031 — Keep q8_0 KV and promote RAG TOP_K=4 after integrated acceptance

**Status:** ACTIVE — Sidechats 15–19 closed.

**Decision:** Keep the production main-lane KV cache at `q8_0` and promote the packaged Open WebUI/Documents RAG retrieval breadth from `TOP_K=8` to `TOP_K=4`. Keep 32K main context, `OLLAMA_NUM_PARALLEL=1`, flash attention enabled, automatic `num_batch`, current full GPU offload, current keep-alive values, Deep pre-eviction and current production model identities.

**Why:** Sidechat 16 found q4_0 promising in isolated context/KV measurements and Sidechat 18 found TOP_K=4 independently valid. Sidechat 19 then rejected the combined candidate because Advanced/Qwen repeatedly exhausted the full 6144-token reasoning budget with no visible answer under q4_0, including one repetition defect. The failures were not explained by memory/OOM/GPU/kernel safety. TOP_K=4 itself continued to pass direct/OWUI RAG and balanced A/B quality, so it is promoted alone.

**Evaluator/tooling consequences:** preserve clean empty-visible reasoning exhaustion as `INCOMPLETE`, repetition at the same ceiling as quality failure; normalize unambiguous date/time surface forms; compare required numeric values by semantic membership rather than a last-number heuristic; do not fail persisted task title/tag results solely because the ephemeral task model escaped residency sampling; record starting swap/PSI/residency state in performance evidence.

**Retest only if:** Ollama/Qwen request construction, model identity, KV implementation, Advanced reasoning policy, Documents retrieval contract or RAG retrieval policy changes materially. Do not rerun the closed q4_0 discovery campaign merely because a new RPM is built.

## DEC-032 — Fail closed on managed-document chunk assembly and make Agent cleanup transactional

**Status:** ACTIVE — 0.14.1-1.9.

**Decision:** Multi-chunk managed-document normalization must prove chunk identity before assembly and must not publish a working draft when chunk output is missing, duplicated or loses critical legal/numeric/source identifiers for a single-language source. Chunk identity metadata is temporary processing metadata and is stripped before the working Markdown is written. Bilingual normalization retains mandatory human fidelity review rather than applying language-ambiguous token ownership checks.

Entering exclusive Agent topology for document preparation is a transaction: once an Agent-entry command has been attempted, readiness failure must attempt normal-topology restoration before returning an error; after successful entry, the existing outer cleanup guard owns restoration across model lookup, normalization failures, retry exhaustion and interrupts.

Interactive review keeps rc=0 as “review interaction completed” for compatibility. Readiness is a lifecycle state, not an exit-code synonym, so the CLI emits explicit `RESULT=READY|REVIEW_REQUIRED` and `READY_TO_ACTIVATE=YES|NO` lines and automation must assert those states or the resulting metadata.

**Why:** Exact 1.8 device acceptance found a nine-chunk DOCX that completed normalization but assembled with duplicated/missing sections, and an intentional unreachable-Agent path that could leave the appliance in exclusive Agent mode. Both are product-safety defects because successful command progression could otherwise leave either semantically incomplete document state or the wrong runtime topology.

**Retest only if:** document chunking/normalization, Agent topology entry/cleanup, or review readiness semantics change. Use a synthetic multi-chunk source with unique per-chunk markers plus an unreachable/readiness-failure control; do not rerun unrelated runtime/model campaigns solely because this contract is touched.

## DEC-033 — Separate intrinsic model facts, BC-250 qualification policy and runtime parameters

**Status:** ACTIVE — pre-1.0 model-management architecture.

**Decision:** Package-owned Ollama models use `models/model-catalog.json` as the authority for
intrinsic/acquisition facts: provider, source identity, source policy/reproducibility, ownership,
runtime lane and stable capabilities. Packaged Modelfiles are runtime-only templates and remain the
sole authority for runtime parameters/samplers. `models/model-profiles.json` schema 2 is the authority
for BC-250 qualification limits, intended/comparison roles, recommended status and product/testing
policy. MTP retains its separate TOML acquisition catalog but uses the same capability/ownership
vocabulary and has matching qualification profiles.

Every active package model is migrated immediately rather than maintaining mixed old/new metadata.
Reasoning capability is expressed independently as `verified`, `candidate` or `unsupported`; product
roles decide separately whether a request should enable reasoning. Context metadata distinguishes an
informational native maximum from the BC-250 qualified target and product default; unknown upstream
maximums remain null rather than being guessed.

During the pre-1.0 greenfield phase, every active package model source uses `tracking` so explicit
`refresh` can pick up newer upstream artifacts for continued capability evaluation. Tracking package entries
intentionally do not carry an enforced catalog digest. Schema-4 local state separates the current catalog
`configured_ref` from the acquired artifact identity (`resolved_revision` when known plus `acquired_sha256`).
Ordinary `apply` validates repository, filename and recorded bytes, then reuses that artifact even when an older
pinned sidecar recorded an immutable commit and the new catalog now says `latest`/`main`; it upgrades metadata
without silently changing model bytes. Only explicit `refresh` advances a tracking source. `status --online` uses
source policy rather than the literal ref name, so moving refs such as `main` and `latest` are both comparable.
The `pinned` policy remains implemented for the 1.0 stabilization step, where an immutable revision plus
package-owned digest can be required without changing the schema.

`bc250 model inspect MODEL --json` is the consolidated machine-readable metadata view.
`--effective` additionally reads protected current state and renders effective runtime parameters from
the Modelfile; the human format is convenience output rather than a parser contract.

**Why:** The catalog now includes heterogeneous text, embedding, Agent, OCR/vision, provider-managed
and standalone MTP models. Name heuristics and duplicated source/profile/runtime facts would make
OWUI, benchmark and lifecycle tooling progressively harder to reason about. One authority per kind of
fact allows later consumers to become declarative without changing the runtime lane architecture.


## DEC-034 — Consumers use package model metadata before heuristics

**Status:** ACTIVE — pre-1.0 model-management architecture.

**Decision:** Open WebUI testing discovery and package benchmarks consume the model contract introduced
by DEC-033. For testing-model discovery, precedence is explicit `testing_model_policies`, then catalog/profile
metadata, then generic defaults. Intrinsic capabilities may expose appropriate testing surfaces such as
vision/OCR/file-context, but do not automatically turn on role/request policy such as `think` or built-in tools.
The OCR benchmark selects packaged model kind from `benchmark_kinds` + `ocr_profile`; name heuristics are a
fallback only for unknown external models. MiniCPM-V is the first multimodal model using this declarative path.
`cmd/model_contract.py` is the shared semantic validator for package catalog/profile metadata. `modelctl`,
Open WebUI setup and benchmark consumers all use that validator; malformed ownership, lane, capability,
qualification or missing-profile state is a package error rather than a consumer-specific fallback.

Destructive model lifecycle is ownership-aware. `remove --explain` is read-only and reports registration,
source and state ownership. Actual removal uses Ollama's supported registration removal and verifies post-state;
BC-250 deletes manager-owned GGUF/state/runtime files as applicable but never unlinks Ollama shared blob files
by pathname. Provider-specific source semantics remain intentionally different while the operator receives one
consistent lifecycle command surface.

**Why:** The model fleet now mixes manager-owned GGUFs, provider-owned multimodal assets, Agent/embedding/MTP
lanes and different capabilities. Metadata-first consumers eliminate repeated name heuristics and incorrect
filesystem assumptions while preserving the critical separation between what a model can do and what a product
role chooses to request.


## DEC-035 — Finish metadata-first model consumer integration and move Open WebUI to 0.12.4

**Status:** ACTIVE — 0.14.1-1.10 candidate.

**Decision:** Package benchmark discovery uses the DEC-033 model contract before model-name prefixes.
Embedding input-prefix behavior and the packaged TranslateGemma benchmark prompt profile are explicit
catalog capabilities. Generic generation discovery admits packaged normal-lane generation models by
metadata and excludes OCR/task/embedding/Agent implementations without deriving those roles from names.
Name-based logic remains only as compatibility fallback for operator-supplied/external models that are not
in the package catalog. Packaged models without an explicit request policy do not infer a `think` request
from their family/name; capability and request policy remain separate authorities.

Release 0.14.1-1.10 updates the digest-pinned Open WebUI runtime from 0.12.3 to 0.12.4. No new
Open WebUI feature surface is enabled by that version bump; package feature policy remains unchanged.

**Why:** Batch 1 established one authority per model fact and Batch 2 taught the largest consumers to read
it. Leaving package-model benchmark selection/profile behavior name-derived would preserve duplicate
implicit policy and make future model additions require evaluator edits. The 0.12.4 runtime update is small
and is intentionally kept independent of the model-contract architecture.


## DEC-036 — Benchmark latency follows request/qualification policy and Agent validation is explicit

**Status:** ACTIVE — 0.14.1-1.10 candidate.

**Decision:** Remove the historical generation-benchmark exception that selected the larger reasoning
latency budget merely because a model name contained `lfm`. Explicit `think=false` always uses the normal
latency budget. When `think` is omitted, packaged models use qualification policy and reasoning capability
metadata: deliberately non-thinking policies such as `nonthinking-first-pass` use the normal budget, while
reasoning-capable/unknown cases retain the conservative larger budget. Unknown external models remain
conservative rather than receiving package-specific assumptions.

Agent model profiles explicitly declare `agent_validation=static-output-contract`; all non-Agent profiles
declare `not-applicable`. Catalog `tools=true` remains an intrinsic capability statement. The current
package-owned Agent benchmark proves static output format/syntax/required-structure behavior and does not
claim native Ollama `tool_calls` protocol execution has been qualified.

**Why:** Model-family name heuristics conflict with the declarative model contract introduced by DEC-033/034
and specifically over-budget the LFM2.5 8B `nonthinking-first-pass` challenger. Separately, tool capability
and proven validation scope must stay distinct so challenger acceptance cannot silently overstate what the
Agent benchmark actually exercises.


## DEC-037 — Bind metadata-first model management to release 1.10 and keep tracking advancement explicit

**Status:** ACTIVE — 0.14.1-1.10 candidate.

**Decision:** The metadata-first model-management work is a new package release, `0.14.1-1.10`; accepted 1.9 device evidence remains a regression baseline and must not be reused as identity evidence for changed 1.10 bytes. `cmd/model_contract.py` is the shared semantic validator for catalog/profile metadata consumed by model management, Open WebUI and benchmarks. Missing profiles, invalid ownership/lane/capability combinations and malformed qualification metadata are package errors, not consumer-specific fallbacks.

Tracking-source state uses schema 4. It records the catalog `configured_ref`, `source_policy`, acquired SHA-256 and a resolved revision when known. A valid manager-owned tracking artifact remains current when package policy moves from an old immutable commit sidecar to `latest`/`main`; ordinary `apply` migrates metadata and repairs registration/runtime state without downloading replacement bytes. Explicit `refresh` is the only normal lifecycle command that advances a valid tracking artifact to the current moving ref. Pinned sources continue to require exact revision/digest agreement.

**Why:** Reusing release 1.9 for materially changed model-management/Open WebUI behavior would make build/device evidence ambiguous. Treating a pinned→tracking metadata migration as source drift would also let installer convergence silently download different upstream bytes, contradicting the explicit-refresh contract. Central semantic validation prevents the catalog from having different meanings in lifecycle, benchmark and Open WebUI consumers.

**Retest only if:** package identity, source-policy/state migration, shared model-contract validation, model lifecycle, benchmark metadata consumption or Open WebUI model discovery changes. Bind device acceptance to the exact selected Fedora 44 1.10 RPM.

## DEC-038 — Refreeze MTP with exact catalog IDs only

**Status:** ACTIVE — carried into 0.14.1-1.12.

**Decision:** Explicitly thaw the frozen MTP command/input surface only to remove the remaining
`qwen35-9b` convenience alias. `bc250 advanced mtp run`, prepare/status guidance and the underlying
model lifecycle now require exact catalog IDs such as `qwen3.5-9b-mtp`. No model source, context,
draft-depth, runtime, lifecycle or comparison behavior changes as part of this thaw. After exact-ID
regressions and development-scope validation pass, refreeze `models/mtp/**` at the new baseline.

**Why:** The project is pre-1.0 and the alias duplicated model identity without protecting persistent
operator state. Because MTP is a frozen surface, the cleanup is governed as a bounded thaw/refreeze
rather than as generic greenfield normalization.


## DEC-039 — Make `nonthinking-first-pass` an explicit benchmark request and preserve provider contamination

**Status:** ACTIVE — carried into 0.14.1-1.12.

**Decision:** In the package generation benchmark, a model profile declaring
`reasoning_request_policy=nonthinking-first-pass` resolves `--think auto` to an explicit
Ollama `think=false` request. The normal non-thinking latency budget remains unchanged.
If the provider/model template nevertheless serializes a leading literal `<think>...</think>`
block into the raw response while the structured thinking field is empty, the benchmark
preserves that raw response and records `reasoning-present-despite-think-false` plus
`reasoning_contamination=literal-think-block`. It does not silently strip or rewrite provider
output.

**Why:** Exact 1.10 DEVICE recovery evidence showed that LFM2.5 8B can return literal reasoning
inside the response even when called with `think=false`. The profile field is request policy, so
`nonthinking-first-pass` should produce the request it names. At the same time, generation
benchmarking is provider/runtime evidence rather than a product-presentation filter; hiding raw
reasoning there would make evidence less truthful. Product/UI handling remains a separate role/UI
contract and is not inferred from capability metadata or benchmark cleanup.

**Retest only if:** generation think-policy resolution, the LFM2.5 qualification profile, Ollama
reasoning serialization, or product presentation of testing models changes.


## DEC-040 — Separate protected internal state from operator-export evidence

**Status:** ACTIVE — carried into 0.14.1-1.12.

**Decision:** Revalidation and support-bundle workflows keep package-private working/history state under package-controlled `/var/lib`/`/run` paths, but final artifacts intended for transfer are exported to the invoking operator. The default export target is the invoking working directory, with explicit `--output-dir` support; existing operator-selected directories are never chmod/chowned as a side effect. Exported archives are owned by the invoking user and mode `0600`. Endpoint evidence is published as `.json` only after successful JSON parsing; failed/non-JSON captures use diagnostic files instead. Revalidation machine state exposes independent completion, infrastructure, model-quality, product-integrity, topology-restoration and coverage dimensions. Human summaries keep suite-level outcomes separate from individual qualification-case counts, describe FULL coverage as execution scope rather than quality success, and distinguish raw translation-model failure from successful delivery-integrity withholding.

**Why:** Root-only internal state is appropriate for service/recovery operation, but an operator-facing export must be directly transferable and must not mutate unrelated filesystem policy. Evidence filenames and completion wording must also truthfully describe what has actually been validated so automated consumers can trust the artifact contract.

**Retest only if:** export destination/ownership semantics, support/revalidation evidence serialization, manifest/result dimensions, or final artifact validation changes.


## DEC-041 — Refresh application runtimes without changing appliance topology

**Status:** ACTIVE — accepted in exact 0.14.1-1.12 DEVICE baseline.

**Decision:** Release 1.12 updates the package-qualified runtime pins to Ollama 0.40.13, Open WebUI 0.12.5 and Apache Tika 4.2.0-full while retaining the existing four-lane Ollama topology, Vulkan/iGPU settings, context/KV-cache profiles, model set, RAG chunking/top-K policy and persistent-state paths. Open WebUI 0.12.5 is integrated as a policy-bearing upgrade rather than a tag-only change: BC-250 disables administrator cross-user chat access/export, OpenAI passthrough, upstream version checks and remote-code trust for local embedding/reranking models; pins the new document-embedding save buffer to 1000 chunks; and converges the Jina `Query: ` / `Document: ` prefixes through the new persisted retrieval API. Tika keeps its private, capability-dropped container boundary and moves to the 4.2.0 full image by immutable OCI index digest; its deterministic qualification marker is version-neutral.

**Why:** The three upstream releases provide security/stability/runtime improvements without requiring a topology redesign. Open WebUI 0.12.5 also turns previously environment-only embedding prefixes into persisted administrator state, so relying on bootstrap environment alone would allow upgraded databases to drift from the package Jina retrieval contract. Explicit fail-closed settings make upstream defaults irrelevant to the appliance policy. Tika 4.2.0 strengthens server-side limits and request-config trust by default; the package uses `/tika`, not the changed `/unpack` default, so no compatibility shim is justified. Ollama 0.40.13 changes runtime bytes/llama.cpp and adds LFM3 capability, but runtime support does not imply model promotion.

**Retest:** completed on exact 1.12 DEVICE across normal Ollama lanes/runtime lifecycle, Open WebUI migration/roles, persisted embedding prefixes, broad Tika extraction, malformed input, real RAG ingestion/endurance/restarts and final authenticated revalidation. Reopen only when later changes affect those surfaces.

## DEC-042 — Treat 1.12 as accepted runtime baseline and make 1.13 a bounded package/UX hardening release

**Status:** ACTIVE — accepted on exact 0.14.1-1.13 DEVICE candidate.

**Decision:** Release 1.13 keeps the exact 1.12 Ollama/Open WebUI/Tika pins, four-lane topology,
model catalog and RAG tuning unchanged. It fixes package-owned semantics and operator presentation
around the accepted runtime: semantically empty Tika extraction fails instead of becoming successful
placeholder content; the failure names no usable extracted text without assuming corruption; duplicate
Knowledge content is described as intentional duplicate rejection; known prior Open WebUI version
provenance is preserved across the migration hold; and optional-model status distinguishes a proven
older package-generated Modelfile (`PACKAGE UPDATE PENDING`) from local/unknown `DRIFT`.

Package-update classification is evidence-based. RPM `%pre` records a runtime Modelfile hash only when
the previously installed model manager proves that runtime file still matches the old package definition.
The new manager compares the untouched runtime file with that captured hash before using the package-update
label. Missing evidence, a changed hash, source drift or registration drift never gets relabelled as an
expected package update.

**Why:** The completed 1.12 DEVICE campaign accepted the dependency/runtime stack and identified no reason
to reopen the architecture. Its remaining actionable product defect and several operator-clarity findings
sit at package boundaries. Fixing those narrowly improves correctness and upgrade comprehension without
mixing in the separate model/RAG quality campaign or changing already accepted runtime bytes.

**DEVICE result:** exact 1.13 passed the focused changed-surface campaign, reboot persistence, final health/verify and full packaged revalidation infrastructure/product-integrity/restoration dimensions. One non-blocking boundary remains honestly `NOT_TESTED`: pre-upgrade exclusion of an operator-modified runtime Modelfile from package provenance; do not reinstall 1.12 solely to manufacture that coverage.

**Retest only if:** no-text/duplicate ingestion semantics, Open WebUI migration provenance, model
Modelfile provenance/status classification or optional-model reconciliation UX changes.

## DEC-043 — Make upgrade provenance confidence-bearing and one-shot

**Status:** ACTIVE — carried into 0.20.0-1 source candidate.

**Decision:** Open WebUI migration provenance distinguishes a version proven by a live runtime or preserved proven capture from a version merely declared by the old installed package. Only proven evidence may establish that persistent application state crossed a runtime-version boundary or suppress a conservative migration snapshot. An old package pin remains a diagnostic hint. Package-generated runtime Modelfile provenance likewise explains one package transition only: successful reconciliation atomically consumes that model entry, unrelated pending entries remain, and the state file disappears when the final transition is consumed.

The pinned Open WebUI/Tika compatibility hook is version-scoped. Source contracts bind it to the dependency versions it was written for so a future dependency bump requires explicit review. Its `/var/lib/bc250-llm-server/openwebui-runtime/` projection is RPM-owned runtime injection, not mutable operator/application state.

**Why:** Interrupted upgrades can leave RPM metadata ahead of the runtime version that actually opened the persistent database. Treating declaration as proof can suppress a rollback snapshot incorrectly. Transition evidence also becomes misleading if it survives after convergence. Confidence and lifecycle therefore belong in the provenance contract itself.

**Retest only if:** Open WebUI migration capture/snapshot logic, package Modelfile reconciliation, provenance state format, or the pinned compatibility-hook dependency contract changes.

## DEC-044 — Establish the model/RAG campaign as an external-data measurement contract

**Status:** ACTIVE — carried into 0.20.0-1 source candidate.

**Decision:** The next model/RAG campaign begins with measurement infrastructure rather than immediate model integration. Current production Modelfiles, product request policies, task prompts and RAG desired state are snapshotted as controls and audited for drift. Real testing PDFs remain external; the package stores only schema/tooling plus corpus hashes/metadata/gold annotations in run evidence. Tika extraction is evaluated before embeddings, retrieval is scored without answer generation from ranked chunks produced by the actual product path, and fixed retrieved evidence is replayed only after retrieval is frozen. Named retrieval arms require a fresh index and remain bounded rather than forming a Cartesian experiment grid. Challenger names in the campaign manifest are proposals until a concrete package-managed DEVICE campaign requires their integration.

Deliberately unsupported questions remain useful for later grounding tests but are not included in Recall/MRR aggregates because no relevant passage exists by definition. Fixed-evidence exports retain the ranking-export digest so answer-model comparisons can prove they consumed the same retrieval evidence.

**Why:** This separates extraction, retrieval and answer-model failures; preserves a reproducible DE/FR-first control baseline; and keeps the real benchmark corpus out of git, Source0 and RPM payloads. It also prevents benchmark convenience code from becoming an accidental second retrieval implementation.

**Retest only if:** campaign control semantics, external-corpus boundary, retrieval scoring, fixed-evidence format or production role/RAG controls change.


## DEC-045 — Separate campaign development from DEVICE execution and require an explicit retrieval freeze

**Status:** ACTIVE — carried into 0.20.0-1 source candidate.

**Decision:** Main-chat/workbench development may add quality-campaign commands, schemas and source tests while a separately built package is still undergoing DEVICE qualification, but those source changes are not DEVICE evidence and commands that exist only in the workbench must not be presented as available on the currently installed candidate. The real PDF corpus remains external and may be safely retained on the appliance, but authoritative corpus/Tika/retrieval evidence is produced only by an installed candidate that actually contains the corresponding campaign tooling.

The campaign sequence is enforced in the tooling: Step-5 Tika evidence is bound to corpus hashes before Step-6 gold evidence can qualify; gold support anchors must exist in the exact extracted text; scored retrieval arms may be compared descriptively but no winner is selected automatically; Step 9 requires an explicit operator/reviewer selection note and freezes the selected arm plus exact manifest/arm/ranking hashes. Fixed-evidence export consumes that frozen retrieval contract rather than an arbitrary ranking file.

**Why:** Mixing workbench development with sidechat DEVICE qualification can accidentally turn planned commands or model-quality observations into claims about installed bytes. Likewise, allowing fixed-evidence generation directly from an arbitrary retrieval export would weaken the campaign order and make later model comparisons harder to reproduce. Explicit source/DEVICE separation plus a one-way retrieval freeze keeps provenance and attribution intact.

**Retest only if:** campaign command availability/evidence boundaries, Tika-to-gold binding, retrieval comparison/freeze semantics, or fixed-evidence provenance changes.

## DEC-046 — Preserve closed model-selection evidence and reuse the translation semantic authority

**Status:** ACTIVE — carried into 0.20.0-1 source candidate.

**Decision:** Completed DEVICE quality evidence remains an input to the next campaign and must not be
silently restarted as if it were unresolved. For Qwen3.5 Advanced, retain the production `think=true`
policy: the controlled 2026-10-31 block passed 15/15 strict cases versus 12/15 for `think=false`; the
faster non-thinking arm failed one constraint-scheduling task 3/3. The remaining Qwen investigation is
frequency/severity of excessive or repetitive thinking, not a global thinking on/off decision.

The broad translation tournament also remains closed under its historical evidence. Translate-Gemma stays
the production control and EuroLLM stays retired after its Round-1 `muss nicht` language-switch stop
criterion. New translation evidence expands regression coverage rather than reopening that old selection:
recommendation→obligation strengthening, negated recommendation/temporal-polarity loss and
prohibition→no-obligation weakening are deterministic known Translate-Gemma failure families. Package
benchmarks must use the same clause-local modality authority as the product delivery guard instead of
ad-hoc substring/adjacency matching, and should preserve the precise semantic mismatch in evidence.

The Agent incumbent/challenger comparison is now closed without promotion. Ornith achieved 12/18
strict PASS across two runs and remained strong on Python/JSON, while the packaged Qwen3.5 4B
challenger achieved only 5/18 despite being much faster. Ornith's narrow Bash raw-output weakness
is addressed by a contract-first canonical Bash qualification prompt; the stronger file-direct wording
is rejected because it produced a no-final-answer failure. Ornith remains the Agent default.

**Why:** Repeating already-closed selection questions wastes DEVICE time and can erase important negative
candidate evidence. Reusing one semantic authority also prevents evaluator drift: the recent custom
translation harness demonstrated false failures when it required contiguous words even though the modality
was correct. Precise shared semantics plus raw evidence are more trustworthy than multiple independent
literal parsers.

**Retest only if:** the production Qwen reasoning policy/sampler changes; materially new Qwen evidence
overturns the controlled constraint result; translation semantic authority changes; a materially different
translation candidate enters a real DEVICE campaign; or a future Agent candidate establishes a genuine
promotion case.


## 2026-10-31 — Refresh the 0.20.0 model campaign and add a separate Generalist candidate

**Decision:** Refresh the active package-managed candidate set from the 2026-10-31 upstream scan. Add official/community LFM3, Nemotron, Index-Translate, Spark-X2.6, LFM3-VL, Defiant-Fable and NeoHorse candidates; retire nine experiments that no longer answer a distinct product question. Deliberately reactivate Defiant-Fable because the current campaign now includes community/uncensored controls; retain its historical retirement record rather than rewriting it.

Add `prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k` as a new **Office - Generalist** production candidate and curated Open WebUI role. Do not repoint Standard, Documents, Advanced/Higher Quality, Deep, Translation, task or embedding roles. The Generalist candidate uses AtomicChat's behavior-modified Q6_K weights, NVIDIA's 1.0/0.95 sampler, request-level `think=false`, and a 4096-token output ceiling. Its community/safety-ablated provenance is part of the qualification contract; the upstream harmless-prompt KL limitation must not be hidden by the package naming.

Use upstream/model-specific sampler contracts where clear: Liquid LFM3/LFM3-VL low-temperature general profile; Index-Translate greedy + no thinking; NeoHorse published agent sampler; Spark 1.0/0.95; Qwen3.5 4B complete non-thinking profile. Keep production Qwen3.5 9B reasoning enabled, but integrate the later reproduced minimal `presence_penalty=1.5` intervention for the normal Advanced/raw higher-quality policy; do not broaden that change to Advanced Structured without separate evidence.

**Why:** The prior catalog accumulated controls whose questions are already answered, while the new small-model/translation/grounding/vision/Agent releases create sharper role-specific hypotheses. A separate Generalist role allows the user-directed uncensored Nemotron evaluation without erasing the accepted Qwen Advanced control. Retirement reduces test cost and cognitive load without deleting provider/operator data.

**Required evidence:** New definitions are SOURCE/package state only until a later exact RPM is built and installed. DEVICE qualification must cover provider acquisition/registration, Open WebUI desired state, DE/FR office quality, visible-answer reliability, latency/memory, behavior drift/refusal characteristics for community variants, translation integrity for Index, OCR/vision for LFM3-VL, and Agent raw-format/topology behavior for NeoHorse.

## DEC-047 — Start the 0.20 product line and integrate the closed quality/performance research

**Status:** ACTIVE — 0.20.0-1 source candidate.

**Decision:** The next product milestone is `Version: 0.20.0`, `Release: 1`. From this point, product
features/behavior advance RPM `Version`, a new product version begins at release 1, packaging-only fixes
increment `Release`, and later product bugfix/feature milestones advance patch/minor version. Do not use
an RPM `Epoch` merely to rename the pre-1.0 line. Exact `0.14.1-1.13` remains the accepted predecessor
baseline; its BUILD/DEVICE evidence does not transfer to 0.20.0-1.

For Qwen3.5 Advanced, retain `think=true` and the existing 0.7/0.8/top-k-20 sampler but change only
request-level `presence_penalty` from 0.0 to 1.5. The original runaway/no-final-answer pathology was
reproduced (7/8 on the problematic task, one 6144-token exhaustion), while the minimal intervention
passed 14/14 twice independently and preserved the reasoning-sensitive controls. Advanced Structured
remains its separately qualified `think=false`, presence-penalty-0.0 policy until separately retuned.

For Agent qualification, retain Ornith and put the strict Bash output contract before the task: raw Bash
only, no Markdown/backticks/fences/labels/explanation, exact `#!/usr/bin/env bash` first line. The
Qwen3.5 4B Agent challenger is not promoted because its reliability regression was broader than Ornith's
format-only weakness. The final DEVICE closure confirmed the canonical Bash/Python/JSON mini-regression at 3/3 PASS with only the Bash wording changed.

For hardware policy, retain 1850 MHz as the normal production ceiling. The bounded 2000 MHz A/B improved
short prompt/prefill throughput by about 9% but decode by only about 1%, increased power/temperature, and
hit the thermal cutoff under heavy sustained prefill. Keep 2000 MHz as an explicit operator experiment
and report prefill and decode separately rather than as one generic LLM-performance number.

**Why:** These are reproduced, bounded findings with clear product meaning. Integrating the minimal Qwen
and Agent changes now gives the final closure block an exact source contract to verify, while preserving
the accepted model roles, translation fail-closed boundary and safe hardware default.

**Required evidence:** the final research closure handover is consumed. Freeze/build exact 0.20.0-1 and run focused DEVICE regression for the changed Qwen/Agent/translation/model-registration/Open WebUI surfaces before promoting the candidate to accepted release state.

## DEC-047 — Own nested AtomicChat Generalist acquisition in modelctl and advance RPM Release

**Status:** ACTIVE — 0.20.0-2 corrective source candidate.

**Decision:** Keep `prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k` as the Office - Generalist candidate with the same AtomicChat Q6_K weights, model ID, sampler and request policy, but change its acquisition provider from `ollama-hf` to manager-owned `ollama`. The AtomicChat repository stores the selected GGUF under `NVIDIA-Nemotron-3.5-Bolt-E4B-Uncensored-AD-Q6_K/`; Ollama 0.40.13 rejects the corresponding registry tag as a sharded GGUF during normal convergence. Add an optional safe `source.remote_path` to the shared model contract so modelctl can download that exact nested Hugging Face file, store it under the canonical local basename, record the remote path plus acquired digest in manager state and create the friendly Ollama registration from the local file. `ollama-hf` entries remain provider-owned and continue to use `provider_ref`.

Advance RPM `Release` from `1` to `2` while keeping `Version: 0.20.0`. The correction changes package acquisition/integration mechanics for an otherwise unchanged 0.20 product candidate; it does not introduce a new product feature or model-selection decision. The successful 0.20.0-1 GitHub build remains BUILD evidence for those bytes but DEVICE acceptance did not complete because first convergence failed before normal topology was established.

**Why:** The failure is deterministic provider/layout incompatibility, not a model-quality result. Direct Hugging Face acquisition is the upstream-documented way to obtain the selected GGUF and fits BC-250's existing manager-owned tracking/source-provenance semantics. A generic repository-relative path field is clearer and safer than special-casing one repository or teaching the model manager to merge arbitrary shards.

**Retest only if:** nested manager-owned Hugging Face acquisition/state semantics change, AtomicChat relocates the selected file, the Generalist model/role changes, or a future Ollama version is deliberately adopted with a qualified provider-managed path.

## DEC-048 — Make campaign Tika privilege explicit and separate clock semantics from numeric translation grading

**Status:** ACCEPTED in exact 0.20.0-3 SOURCE/BUILD/DEVICE.

**Decision:** Keep the packaged rootful Open WebUI/Tika Quadlet topology unchanged and keep Tika private. `bc250 advanced benchmark campaign tika-extract` remains an ordinary operator command. The campaign keeps corpus/evidence handling in the invoking user context and crosses only the package-owned Podman boundary through a narrowly scoped `sudo` call; it validates the rootful `open-webui` container before extraction and reports an explicit boundary/authentication failure instead of falling through to the operator rootless namespace. Do not require the whole benchmark command to run as root and do not publish Tika on a host port merely to avoid the namespace boundary.

For translation qualification, keep the runtime fail-closed integrity filter unchanged. Move semantic clock preservation into shared benchmark-only logic so locale-equivalent forms such as `18:00` and `18h00` compare as the same clock value. The two existing 18:00 modality fixtures declare that clock value as a preservation requirement instead of misusing generic `numeric_values=18`. Direct and Open WebUI qualification share the same preservation helper, and the existing semantic time extractor is shared rather than duplicated.

Qwen Advanced remains `think=true`, `presence_penalty=1.5` with the existing `temperature=0.7`, `top_p=0.8` sampler. The completed 0.20.0-2 long-run soak established the reliability question: 258 Advanced requests produced 154 REVIEW results and 153 repeated-reasoning/tail observations, while Structured was 172/172 PASS. A later focused 72-vs-72 Advanced DEVICE A/B against the upstream-aligned `temperature=1.0`, `top_p=0.95` sampler preserved semantic correctness on both arms but produced mixed reliability evidence: aggregate tails improved by 11.11 percentage points, the dominant `advanced-constraint` case did not improve, `advanced-insufficient` regressed slightly, and p95 wall/reasoning tails worsened. Therefore 0.20.0-3 retains the current sampler and records the tail family as a known model-quality REVIEW rather than promoting the candidate.

**Why:** DEVICE evidence distinguishes two issues cleanly. The Tika failure is an installed-interface defect caused by rootless/rootful Podman namespace mismatch, not Tika extraction quality. The `18:00`/`18h00` result is the opposite: the product preserved the clock semantics, while the benchmark conflated a time component with a standalone number. Fixing each at its correct layer preserves the product/runtime boundary and reduces duplicated evaluator code.

**Retest only if:** the container privilege/topology model changes, campaign extraction stops using the Open WebUI container path, translation preservation semantics change, or the runtime integrity guard deliberately expands to clock values.

## DEC-049 — Deliberately thaw, refresh and refreeze stable specialist/maintenance components

**Status:** CLOSED — bounded 2026-11-01 maintenance pass completed; all four components refrozen after review.

**Decision:** Explicitly thaw the four components marked `frozen` in `development/DEVELOPMENT-SCOPE.json` for one bounded consistency/usability review, while leaving every `archive_only` component untouched. Refreeze them immediately after the justified changes below and record fresh baselines rather than allowing an incidental frozen-hash update.

- **coding-agent:** keep Ornith and the canonical Agent lifecycle unchanged. Before sending source text, the helper now proves the Agent API is reachable **and** the configured coding model is actually registered. Failure guidance names the supported `prepare → enter` or `normal → prepare → enter` recovery sequence. The README separates active candidates from retired historical challengers and reminds users that generated code remains untrusted until reviewed/tested.
- **maintenance-companion:** remove new-setup duplication of the Open WebUI administrator API key. Pruning now uses the protected package credential path (`/var/lib/bc250-llm-server/secrets/openwebui-admin.key`), rejects unsafe token-file states, and stores only `OWUI_API_KEY_FILE` plus policy in `maintenance.env`. A valid legacy inline key remains a compatibility reader only when the protected file is absent; once the shared credential exists, setup removes the legacy inline copy.
- **MTP:** retain implementation/runtime behavior. Expand the frozen README so ordinary users can see that MTP is an optional specialist comparison path, understand direct-run versus compare residency behavior, and understand that the reviewed external llama.cpp revision is a compatibility reference rather than a hidden package runtime dependency.
- **OCR:** keep OCR experimental and separate from normal Tika Documents/RAG. Add a read-only `bc250 ocr status glm|ovis` path and improve help/docs so `list`, `status`, `install`, `show` and `test` have distinct operator meanings.

**Why:** Frozen means “stable until deliberately reopened”, not “never review again”. Current package evolution created a real maintenance credential duplication and left some specialist help behind the current Agent/model-manager UX. The explicit thaw prevents accidental hash churn, while immediate refreeze preserves the purpose of the scope governor. Archive-only material is historical provenance and is not normalized to current conventions.

**Refrozen baselines:** coding-agent `397e67671587634d3891019a1781eaf6ffa69537343608bb915ed37cb49959d6`; maintenance-companion `bd3b214c72448deff40bce16174e41a0de314b05f6c3dc47c914772249ee3631`; MTP `487b9373378f252605d8468dc02272bad5fa5af7882b1c9f146639c0398e9385`; OCR `f48cf1ef230b3cafe1c50466ff5a608f67c67b69ebdaa3eb37f7fc0da793d64d`.

**Retest only if:** a listed thaw condition is met again, one of the watched cross-component interfaces changes, or new DEVICE evidence identifies an actual defect in these stable paths. Documentation/test maintenance outside a frozen implementation hash does not by itself justify another thaw.


## DEC-050 — Compare Qwen Advanced against the upstream general-thinking sampler before changing product policy

**Status:** CLOSED — focused DEVICE comparison complete; retain current production policy.

**Decision:** Keep the current Advanced request policy (`think=true`, `temperature=0.7`, `top_p=0.8`, `top_k=20`, `min_p=0.0`, `presence_penalty=1.5`, `repeat_penalty=1.0`, 6144-token ceiling). Do not promote the upstream-aligned `temperature=1.0`, `top_p=0.95` candidate from this evidence. Keep the three Advanced cases `advanced-backup`, `advanced-constraint` and `advanced-insufficient`, plus the two Structured controls, as the stable comparison set for future model/settings work.

**Evidence:** The focused DEVICE run completed 72 Advanced observations per arm with zero request CHECK_ERRORs and 72/72 semantic correctness for both. Aggregate tail rate improved from 45/72 (62.5%) to 37/72 (51.39%), difference -11.11 percentage points with approximate 95% CI [-27.18, +4.96]. The effect was not consistent: `advanced-backup` improved 70.83% → 33.33%, `advanced-constraint` stayed 100% → 100%, and `advanced-insufficient` moved 16.67% → 20.83%. Candidate median wall time was similar (38.52 s → 39.39 s), while p95 wall worsened 87.69 s → 110.04 s and p95 reasoning chars worsened 13,695 → 16,703. Structured controls remained 24/24 semantic PASS with zero tail events. JSON/JSONL evidence audit passed. Final privileged health/status captures were unavailable because the sudo timestamp expired after the long read-only run; that is environment evidence and does not invalidate the A/B.

**Why:** The candidate shows a real benefit on one workload but no improvement on the dominant failure family, a slight regression on another, and worse upper-tail cost. That is not a clear product-level reliability win. The existing sampler therefore remains the least disruptive qualified control, while the repeated-reasoning/latency family remains an explicit model-quality REVIEW.

**Retest only if:** the Advanced sampler/policy changes, the Qwen3.5 weights/runtime changes materially, or a later candidate replaces Qwen for the Higher Quality role. Do not run another generic soak without a new concrete hypothesis.

## DEC-051 — Promote K6 for Documents/RAG; retain model roles and separate Phase-C model research

**Status:** SOURCE FINALIZED for 0.20.0-4 — authoritative BUILD and exact-candidate DEVICE evidence pending.

**Decision:** Promote only the package-owned dense RAG retrieval `TOP_K` default from 4 to 6. Retain Jina v5 small, token chunks `1500/200`, threshold zero, Gemma Documents/RAG generation and all other production model/request policies. The DEVICE external-corpus retrieval and end-to-end comparison motivates the product change; representative returned-count behavior and upgrade persistence still require exact-candidate DEVICE qualification. `TOP_K` is a limit rather than a required exact returned count. Keep the package-authoritative desired-state semantics and documented explicit desired-state override.

**Evaluator scope:** Correct confirmed SOURCE numeric/identifier false matches and completion/strict-format false passes with case-specific checks and preservation of raw evidence. Do not use provisional Phase-C office-model scoring to change production models or thinking/output-budget settings. DE/FR remain co-primary; English remains the secondary office-quality control.

**Release boundary:** SOURCE has been prepared under `0.20.0-4`. GitHub/Fedora 44 selected BUILD and exact-RPM DEVICE acceptance remain separate and are not yet claimed.

## DEC-053 — Synchronize 0.20.0-5 operator guidance without release promotion (OPEN WIP, 2026-11-06)

**Status:** DOCUMENTATION-ONLY OPEN WIP; not SOURCE release finalization, BUILD or DEVICE acceptance.

**Decision:** `0.20.0-3` remains the last DEVICE-accepted package. The previous `0.20.0-4` SOURCE and evidence remain frozen and historical. The planned next RPM is `0.20.0-5`; its metadata bump, authoritative GitHub RPM and exact DEVICE trials have not yet been performed. Current docs may describe implemented WIP source features but must distinguish those from installed proof. Historical release/test/decision records remain unchanged.

**Boundary:** Frozen Agent/MTP READMEs receive bounded documentation-only refreezes. This does not authorize executable changes, model promotion or runtime qualification. Maintenance browser-activity shutdown policy stays conservative until the owner decides; real Pi/WOL/backup restore evidence remains open.

## DEC-052 — Prune inactive model controls and qualify role-specific replacements (OPEN WIP, 2026-11-05)

**Status:** ACTIVE WIP DECISION, not SOURCE/BUILD/DEVICE release evidence.
**Decision:** Preserve all production roles. Retire redundant experiment identities, the old
Google 12B naive Q4 and legacy Qwen2.5 coding Agent; keep only one ISTA 27B quant.
Retain OCR leader/alternative and narrowly scoped DE/FR translation/structured controls.
Stage official LFM3 1.7B as a **non-default task-lane** candidate, Unsloth Gemma 12B QAT
UD as the Documents/RAG candidate and two *admin-only* Heretic controls. Use the
existing guarded, case-based DEVICE funnel rather than leaderboards for promotion.

**Licensing boundary:** Jina v5 small carries a CC BY-NC 4.0 restriction; commercial
products need proper authorization or a qualified/reindexed Apache-2.0 alternative.
LFM Open License v1.0 requires review against deployment circumstances.

**Safe retirement:** catalog removal is not uninstall/delete. The live retirement registry
records exact old identities and source paths; `purge-retired` remains confirmation-gated.
Archived Modelfiles and previously accepted 0.20.0-3 DEVICE evidence are not rewritten.

**Unresolved:** Apertus 1.5 *instruct* GGUF/Vulkan verification; model trials, actual
memory, throughput, licensing clearance and any future production promotion require
separate gates. This decision does not thaw MTP or maintenance components.

## DEC-054 — Finalize 0.20.0-5 SOURCE; accept B2 for development, secrets escrow documentation-only (2026-11-06)

**Status:** SOURCE FINALIZED for `0.20.0-5`. The authoritative GitHub/Fedora 44 BUILD and exact-RPM DEVICE acceptance are pending and not claimed.

**Decision:**
- Release the cumulative 0.20.0-5 SOURCE after the full review fixes:
  - B1: Pi mirror with hardlinked snapshots, skipping incomplete pairs, units shipped;
  - N1: faithful prune dry run;
  - N2/N3: backup staging, space check, unchanged-skip and retry;
  - N5, N6 and N11;
  - hermetic behaviour tests.
- **B2 accepted during development (owner):** RPM upgrades do not enable newly added maintenance timers. The operator reruns `bc250 maintenance setup`. This recurs for every future timer, so it is noted at `maintenance.sh` `BACKUP_TIMERS` and must be solved before v1.0.
- **B3, documentation-only (owner):** `WEBUI_SECRET_KEY` and the package secrets are escrowed manually off-device as documented. This supersedes the MC3 variant with a root-only local secrets backup.
- Remaining findings are recorded in `development/OPEN-FINDINGS.md`.

**Boundary:** no model promotion and no change to production model roles.
- `maintenance-companion` received a bounded thaw and refreeze.
- `coding-agent`, `mtp` and `ocr` stay frozen and unchanged.
- `0.20.0-3` remains the last DEVICE-accepted package.


## DEC-055 — Finalize 0.20.0-6 SOURCE with pinned runtime refresh and private language-scoped RAG testing choices (2026-11-09)

**Status:** SOURCE FINALIZED / BUILD and DEVICE PENDING.

**Decision:** Assign the next natural RPM identity `0.20.0-6` to the already-staged
Open WebUI 0.13.3, Ollama 0.40.15 and governor 0.4.15 runtime refresh.
The upstream Open WebUI escaped-punctuation fix is part of the tagged image,
not a hand-edited running container. Introduce two inert, opt-in administrator-
private DE/FR Documents/RAG testing recipes sharing the current Gemma E4B base,
with neither uploaded corpus content nor fixed Knowledge collection IDs in source.
Only actual UI-bound live-chat tests establish collection isolation; API metadata
readback alone is insufficient. Preserve the production Documents role and K6.

**Evidence separation:** Block 33 r1 under the previous 0.12.5 runtime exposed
a translation-role API attachment rejection failure, without proving content
was supplied to the model. Recheck 0.13.3 API and browser routing before
claiming remediation; do not infer a security incident or DEVICE acceptance.
The installed 0.20.0-5 DEVICE evidence is provisional. GitHub build selection,
new-runtime tests, rollbacks and reboot are future gates for 0.20.0-6.


## DEC-056 — Accept 0.20.0-6 on DEVICE with documented translation limitations (2026-11-10)

**Status:** ACCEPTED in exact `0.20.0-6` SOURCE/BUILD/DEVICE (owner decision, 2026-11-10).

**Decision:** `bc250-llm-server-0.20.0-6` is the accepted package. BUILD: Fedora 44
GitHub run `42671454649` passed all blocking release-gate stages; no
`release-selection.json` was produced for that run (accepted for the testing phase).
DEVICE: upgrade `0.20.0-5 → 0.20.0-6`, `bc250 install` migration (Open WebUI
0.12.5 → 0.13.3), `verify` twice clean, runtime refresh checks, managed-document
supersession, bounded maintenance checks, post-install reboot persistence and B2
timer activation passed. `0.20.0-3 → 0.20.0-6` remains untested on DEVICE.

**Limitations accepted with the package:**
- **C3:** Open WebUI 0.13.3 removes `messages[].files` in `process_messages_with_output()`
  before filter inlets run. A translation API request carrying them is answered from
  the pasted text; the reference never reaches the model. Top-level `files`/`sources`
  and browser attachments are refused. `0.20.0-7` additionally refuses the surviving
  metadata and `<attached_files>` surfaces.
- **D7:** on Stop, Open WebUI saves the partial stream as finished and skips filter
  outlets, so no integrity check or incomplete marker can be applied.

**Carried as REVIEW, not blockers:** D4 structured grep-result match for the escaped
form; D5 live per-question Knowledge scope (1/8 evidenced); one DE gold PDF-page
judgment; unobserved scheduled 18:05 documents backup.

**B2 policy:** the package never enables maintenance timers on upgrade. From
`0.20.0-7`, `bc250 health` and `bc250 maintenance status` warn when a managed corpus
exists and `owui-backup-documents.timer` is not enabled.

**Boundary:** no model promotion, no production-role or K6 change. R1 (F-009) and R2
(F-010) remain non-blocking research tracks.


## DEC-057 — Office presets carry the Modelfile system prompt; text-only appliance pins (2026-11-10)

**Status:** SOURCE finalized in `0.20.0-7` (2026-11-11); DEVICE check pending.

**Decision:** Each office preset sets `params.system` to the exact `SYSTEM` text of its production
Modelfile (test-enforced equality). This supersedes the earlier choice that presets add no system
prompt. Reason: Ollama uses a Modelfile `SYSTEM` only when the request has none, and Open WebUI
0.13.3 sends a system message for user Settings/Chat Controls prompts, folder prompts and voice
mode, which silently removed the whole product prompt. Open WebUI's own guidance treats the preset
system prompt as the per-model authority; with it set, user text is added after the product prompt.

**Wording:** production prompts are DE/FR first, English on request. Instruction text stays in
English. Swiss spelling: see DEC-059.

**Text-only pins:** `task.voice.prompt.enable`, `image_generation.enable` and `images.edit.enable`
false in bootstrap and desired state; `vision: false` on all static presets. User permissions are
not changed.

**Campaign controls:** the DE/FR wording redefines the Standard, Generalist candidate, Documents, Advanced, Structured
and Deep quality-campaign controls (`system_prompt_sha256` updated in `examples/benchmark/quality-campaign.json`).
Control results from before this change are not directly comparable with new runs; F-009 rescoring of
frozen responses is unaffected.

**Interface defaults (owner, 2026-11-10):** `ui.default_locale=de-DE` (no `de-CH` UI locale exists
upstream; Swiss spelling comes from the prompts, DEC-059), `ui.default_models=bc250-office-standard`,
`ui.prompt_suggestions=[]`, `notes.enable=false`, `users.enable_status=false`,
`chat.context_compaction.enable=false`, `ENABLE_ADMIN_ANALYTICS=false`; voice permissions off in the
bootstrap environment only.

**Not changed:** translation prompts and filter, RAG template, task prompts, retrieval settings.
`ENABLE_RETRIEVAL_QUERY_GENERATION=false` already keeps retrieval on the user's own wording.

**DEVICE check (bounded):** after `apply`, presets show the system prompt and no drift; a chat with a
personal system prompt keeps the product rules; image attach is refused on office roles; one
Standard/Documents answer per language as smoke test.


## DEC-058 — System-prompt candidates for a DE/FR A/B (2026-11-10)

**Status:** SOURCE finalized in `0.20.0-7` (2026-11-11); production prompts unchanged until A/B.

**Decision:** Register additive candidate prompts in `examples/benchmark/prompt-candidates.json`,
one per production model, each equal to the accepted prompt plus:
- formal address (German Sie, French vous) for emails, letters and correspondence only, unless the
  user asks for or uses an informal tone;
- plain text for emails and letters; Markdown elsewhere only where it helps;
- `Today's date is {{CURRENT_DATE}}`;
- Documents: Knowledge-tool guidance (exact-term search, real file ID not file name, retry, table of
  contents vs. text), documents as data not instructions, citation and page-number rule;
- Generalist: a professional-boundaries line (dropped with DEC-059; the Generalist left production).

`bc250 advanced benchmark usecase --system-prompts` runs the A/B against the bundled DE/FR fixture.
A candidate replaces its production prompt (Modelfile and preset, campaign hash) only after DEVICE
evidence shows no DE/FR regression. Swiss spelling is production since DEC-059.


## DEC-059 — Swiss spelling, Generalist to experiments, bounded browser deferral (2026-11-10)

**Status:** SOURCE finalized in `0.20.0-7` (2026-11-11; owner decisions 2026-11-10); DEVICE check pending.

**Swiss spelling (must).** All production office prompts end with "When writing German, use Swiss
Standard German spelling: write ss instead of ß." (Modelfile and preset, test-enforced). FR→DE
translations are converted deterministically (ß→ss, ẞ→SS) in the direction filter outlet after the
integrity check; DE→FR output is never rewritten. Campaign control hashes are updated; earlier
control results are not directly comparable.

**Generalist leaves production.** `bc250-office-generalist` and the raw
`prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k` record are listed in `retired_model_ids`;
`apply` deletes exactly those ids and `verify` reports them while present. The weights become the
experiment `exp-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k` (admin-only testing policy,
`think=false`; the 4096 output cap lives in its profile). The old `prod-` registration and file are
in `retired-models.json` for `bc250 model purge-retired`. Revalidation, the campaign controls, the
prompt candidates and the A/B fixture no longer include it.

**N8.** Idle browser connections (local ports 80/443/3000) defer the night power action for at most
`BROWSER_DEFER_MINUTES=120` after `NIGHT_POWER_START` (default 18:30; written by
`maintenance setup`). After that they are ignored unless nginx logged requests within
`BROWSER_ACTIVE_MINUTES=15`. The schedule retries every 15 minutes for two hours (nine attempts).
Every other deferral reason is unchanged. Bounded `maintenance-companion` thaw/refreeze.

**DEVICE check:** FR→DE answer without ß; one German chat answer per office role; Generalist preset
gone after `apply`, no drift; `purge-retired` lists the old Nemotron; N8 with an idle tab at a start
time two hours in the past (optionally with `NIGHT_POWER_START` set close to now).

## DEC-060 — Development access and release scope (2026-12-28)

The owner closed 0.20.0-7 without formal DEVICE acceptance. Preserve its build and
partial evidence. 0.20.0-6 remains the last accepted package. Start the new feature
version at 0.21.0-1. Keep the Fedora 44 build contract and current Open WebUI,
Tika and governor pins. Refresh the upstream Ollama binary to 0.40.26.

Expose all active installed main/task models during development, including the
former Generalist and optional task model. Review read grants before deployment.
Restrict active-user counts to administrators, retain Easter eggs and leave
personal credentials with users. No separate escrow mechanism is introduced.

MiniCPM5, Hy-MT3 and Qwen3.6 IQ2_XXS are opt-in experiments. Preserve incumbent
models, K6 and production prompts. Reject unknown translation profile names.

### Upstream references reviewed on 28 December 2026

The [Ollama release](https://github.com/ollama/ollama/releases/tag/v0.40.26)
provides the Linux AMD64 archive digest used in runtime.env. Open WebUI
[environment flags](https://github.com/open-webui/open-webui/blob/v0.13.3/backend/open_webui/env.py)
control public counts and Easter eggs independently of persisted preferences.

These repository snapshots identify the reviewed metadata. They are separate from
the revision actually resolved when a tracking source is downloaded.

- [OpenBMB MiniCPM5](https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B-GGUF/tree/b88a7997e986940c7c55bb6f584ff73d2322ae66) · Q4_K_M
- [Tencent Hy-MT3](https://huggingface.co/tencent/Hy-MT3-7B-GGUF/tree/4447cb3fa166b0a9b7219fe942a7fa979ac46423) · Q4_K_M, [default translation template](https://huggingface.co/tencent/Hy-MT3-7B)
- [Unsloth Qwen3.6](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF/tree/a483e9e6cbd595906af30beda3187c2663a1118c) · UD-IQ2_XXS

## DEC-061 — Combined Fedora and runtime update (2026-12-29)

The owner requested one development build covering all four updates. This
supersedes the platform and runtime holds in DEC-060. The candidate stays
0.21.0-1. Fedora 45 is the build and host target. Retain the governor,
Ollama topology and model selection from DEC-060.

- [Ollama 0.40.26](https://github.com/ollama/ollama/releases/tag/v0.40.26) uses the upstream Linux AMD64 archive digest.
- [Open WebUI 0.14.3](https://github.com/orgs/open-webui/packages/container/open-webui/1800230092?tag=v0.14.3) uses the standard image index. Its [system model router](https://github.com/open-webui/open-webui/blob/v0.14.3/backend/open_webui/routers/system_model.py) replaces the old title/tag configuration path. The [model router](https://github.com/open-webui/open-webui/blob/v0.14.3/backend/open_webui/routers/models.py) exposes saved presets and base overrides together. [API key hints](https://docs.openwebui.com/reference/api/users/) must never trigger automatic replacement.
- [Apache Tika 4.3.0-full](https://hub.docker.com/layers/apache/tika/4.3.0-full/images/sha256-877baa00c9d3af6106224467c7c3e15a11a676ec0c81681edf9fd6d54c400e7e) uses the Linux AMD64 manifest. The tagged [Tika loader](https://github.com/open-webui/open-webui/blob/v0.14.3/backend/open_webui/retrieval/loaders/main.py) still substitutes a placeholder for absent Markdown. Keep the empty extraction guard.

Use a single combined validation pass. Restore matching database and image
together if history conversion must be reversed. Preserve operator grants and
refuse discovery collisions. A failed Ollama registration stays pending until a
successful create and read-back.

## DEC-062 — Office production pipeline (2026-12-29)

The owner requested the reviewed changes in the same unmerged candidate.
This supersedes the preset hold in DEC-058 and DEC-060. The raw Modelfile
prompts remain the direct comparison controls. Track each proposed Open WebUI
prompt separately in the campaign, including both Qwen policies.

Keep all weights, dense Jina K6, 1500/200 chunks and Documents temperature 1.0.
Add a matched hybrid K6 comparison and fixed-evidence temperatures 0.3, 0.5
and 1.0. Short attached follow-ups use a bounded prior user topic in Documents.
Global query generation remains off. The
[Knowledge guide](https://docs.openwebui.com/features/knowledge/) distinguishes
chat preload from native searches on model and folder Knowledge.

Use independent pasted translation sections. Verify completion and synchronize
the two representations described by the
[Open WebUI outlet contract](https://docs.openwebui.com/reference/plugins/functions/).
Report guard interventions separately from successful translations. The source
limit and recipient checks are conservative heuristics. Neither verifies meaning.
Advanced and Structured flag unfinished replies. Deep reserves medium reasoning
for the Office preset and directs indexed file requests to Documents before
evicting the embedding and task models.

## DEC-063 — Unpublished 0.21.0-1 review corrections (2026-12-30)

Reopen and refreeze only `maintenance-companion` for the reviewed changes to
`safe-power.sh`, `maintenance.sh` and `prune-uploads.sh`. Keep DEC-059's two-hour
default. Distinguish successful browser renewals from user requests, account
for nginx forwarding, pass the same timing policy to the companion and schedule
post-midnight retries on the following day. Leave SSH, model activity, Agent,
maintenance and Wake-on-LAN checks in place. Skip optional pruning setup when
there is no key, reset dry-run and disable the pruning timer. Pruning itself still checks the protected credential.

The 36-file baseline changes from
`e42c42295347d19ced91176e65df6ce2996b4a47dd2e74af963825a3a31e8518` to
`4a40088beb369018118978cd9e05d756edfd90c546bafea48340ae11c40487e9`.

Optional key creation must allow installation verification to proceed.
Apply the existing disabled feature policy to Canvas and Artifacts in both
the container and the persisted application baseline. Preserve the development
model visibility policy. Supersede the follow-up sentence in DEC-062. Open
WebUI strips per-message file metadata before the inlet filter, so Documents
keeps the user's question without inferring an earlier attachment scope.

## DEC-064 — Prompt memory and attachment limits (2026-12-30)

Keep the unpublished 0.21.0-1 identity. Apply a 512 MiB saved prompt cache
and eight checkpoints to main and exclusive Agent. Disable saved prompt RAM
on task and embedding. The Agent unit belongs to the active runtime boundary.
Its ports, lifecycle and the frozen coding workflow stay unchanged.

Reduce browser chat uploads to five and check Deep's three full-text files
before eviction. These are count limits. The actual input budget depends
on tokenizer, history and retrieved evidence. Request a longer retained
prefix only on Office presets. Preserve raw Modelfiles, model selection,
tracking references, explicit reasoning choices and output caps. Correct
the omitted Gemma reasoning labels and avoid assuming a short latency budget.
Keep flash attention enabled and Mesa guidance advisory. Saved prompt limits
do not establish the cause of earlier memory pressure.

## DEC-065 — Review 6 corrections for the unpublished candidate (2026-12-30)

Reopen `maintenance-companion` only for `cmd/maintenance/safe-power.sh`.
Open WebUI 0.14.3 polls `GET /_app/version.json` every minute.
After the browser grace period ignore successful responses and HTTP 304
for that GET. Ignore only 2xx responses for the existing session renewal POST.
Other protected activity and uncertain recent log entries still defer shutdown.
Refreeze the 36 files from `4a40088beb369018118978cd9e05d756edfd90c546bafea48340ae11c40487e9`
to `e8c88668f730550ab056601ae8cc340b39409561a38d6921a22a96ac24749938`.

Keep the Deep three-file guard from DEC-064 and measure up to 30,000
extracted characters in total. Check read access before eviction. Preserve
the explicit adoption and reindex confirmation required for existing Knowledge.
Protect the ordered DE/FR obligation, permission and prohibition checks against
recursion and withhold the translation if the outlet cannot check it.
