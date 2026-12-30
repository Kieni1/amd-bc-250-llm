# Model handling

This project is still pre-1.0 and assumes a **green-field/test appliance**. The
guided installer is allowed to reapply the reviewed project baseline instead of
acting as a non-destructive configuration migration tool. Keep important custom
host settings outside the appliance or document them before rerunning `install`.
Operator Modelfiles under `/etc/bc250-llm-server/models.d/` remain the supported
way to override packaged model definitions.

## Which model should I use?

Most office users should choose a curated Open WebUI **Office** role instead of a raw model ID:

| Need | Recommended role | Backing model/policy |
|---|---|---|
| Routine drafting, rewriting and questions | **Office – Standard** | Gemma 4 E2B production baseline |
| Questions grounded in reviewed local documents | **Office – Documents** | Gemma 4 E4B RAG answer baseline |
| Harder reasoning/general office tasks | **Office – Advanced** | Qwen3.5 9B with thinking enabled; current reliability-tail review remains open |
| Predictable JSON/structured output | **Office – Advanced Structured** | same Qwen base with thinking disabled and separate request policy |
| Explicit German↔French translation | **Translation DE→FR / FR→DE** | Translate-Gemma with fail-closed delivery checks |
| Expensive deep reasoning | **Office – Deep** | GPT-OSS 20B; use when latency/memory cost is justified |
| Coding/agent work | `bc250 advanced agent` | Ornith default on exclusive Agent lane |

Raw `prod-*`, `exp-*`, `agentic-*` and MTP entries are useful for comparison and qualification. They are not a requirement for normal office users, and an experimental catalog entry is not a promotion decision.

## Stores and roles

| Category | Name prefix | Ollama service | Purpose |
|---|---|---|---|
| `production` | `prod-` | `11434` | office, translation, RAG, reasoning |
| `embedding` | `embed-` | `11437` | dedicated local retrieval embeddings |
| `experiments` | `exp-` | `11434` | model/OCR comparisons |
| `task` | `task-` | `11435` | Open WebUI background tasks |
| `agentic` | `agentic-` | `11436` | coding/repository work |
| `mtp` | n/a | standalone llama.cpp runtime | download-only MTP experiments |

Main, task and embedding stores are deliberately separate. The main lane keeps its
selected chat model warm for 20 minutes, the compact task lane unloads after each
request, and the embedding lane keeps the small retrieval model warm for 10 minutes.
This preserves interactive chat latency while keeping background task residency small.
Agent/coding is **exclusive**: `bc250 advanced agent enter` stops main/task/embedding and
starts only 11436; `leave` restores normal mode.

During pre-v1 comparison testing Open WebUI discovers models installed on the normal main (`11434`)
and task (`11435`) providers and maintains package-managed testing records without treating an
unavailable lane as empty. Curated `bc250-office-*` roles remain the product contracts. Raw
production, task and experimental models are visible to ordinary users during development.
Only installed, active models participate in discovery. Embedding and exclusive Agent lanes
remain outside the chat selector. The new Qwen3.6 IQ2_XXS is separate from the retired IQ3_S.

MTP is different from the agent lane: it shares catalog/provenance handling with `bc250 model`, but
its runtime is a standalone opt-in external llama.cpp server rather than an Ollama service lane.
Direct `bc250 advanced mtp run` operation snapshots and drains any resident Ollama models first, then restores
the exact pre-run residency set when the standalone server exits. Qualification/comparison runs
intentionally leave Ollama cold so residency cannot contaminate performance/resource evidence.

The package owns all four Ollama service definitions statically. Normal mode requires main, task and embedding; model registration automatically switches into temporary agent mode when an agentic selection is included and restores normal mode afterwards.

## Inspect, apply, refresh and remove

`bc250 model` separates catalog discovery, state inspection and lifecycle actions:

```bash
bc250 model list                    # ordinary combined catalog view
bc250 advanced agent list           # specialist agent view
bc250 advanced mtp list             # specialist MTP view
# MTP stays opt-in even though it shares the lifecycle manager.
# The interactive installer may prepare it only after an explicit ID/index/range selection:
sudo bc250 model install
sudo bc250 advanced mtp prepare qwen3.5-9b-mtp

# Broad installer groups and generic apply-all convergence never select MTP.
sudo bc250 advanced agent status MODEL
sudo bc250 advanced agent status MODEL --online

sudo bc250 model apply production MODEL
sudo bc250 model apply experiments MODEL
sudo bc250 model apply embedding MODEL
sudo bc250 model apply task MODEL
sudo bc250 advanced agent prepare MODEL

sudo bc250 model refresh experiments MODEL
sudo bc250 model unregister experiments MODEL
sudo bc250 model remove experiments MODEL
sudo bc250 model purge-retired
```

`list` is catalog-only and does not require root. `status` is the read-only runtime
inspection command: it reports source/provenance validity, current-definition and
runtime-Modelfile drift, registration state and a recommended reconciliation action.
Intentionally unselected optional models are reported as `OPTIONAL — not installed` or
`OPTIONAL — source cached, not registered`. Cached source bytes alone do not create desired
active state and do not trigger an apply/refresh recommendation. `PACKAGE UPDATE PENDING` is used when pre-upgrade evidence proves the selected runtime Modelfile still matched the prior package and the new package definition is the only mismatch. `DRIFT` remains reserved for selected/desired runtime state that is missing, locally changed, or otherwise inconsistent. The pre-upgrade record is one-transition evidence: after a model successfully converges, its entry is retired atomically; unrelated pending entries remain, and the file is removed when the last transition is consumed.
`--online` additionally checks moving upstream revisions without mutating local state.
In normal mode the agent Ollama API is intentionally stopped, so full read-only
`status agentic MODEL` may report registration as unavailable/UNKNOWN. That is not a reason
to switch modes merely for inspection: apply/remove operations enter agent mode when needed,
while read-only status leaves the appliance topology unchanged.

`apply` converges a selected model to the current catalog definition and reuses an
existing verified GGUF whenever possible. `refresh` deliberately fetches source bytes
again before applying the definition. `unregister` removes the Ollama registration and
runtime Modelfile while retaining manager-owned GGUF/state. `remove` additionally removes
that manager-owned GGUF/state. `purge-retired` is restricted to the explicit package
retirement catalog.

Selections accept names, displayed indexes, comma lists, ranges or `all`. Prefer names
in scripts. The category `all` means the combined catalog; it does not itself select every
model. For routine interactive installs, use `sudo bc250 model install`; pressing Enter at the selection prompt cancels without changes. Use `sudo bc250 model apply all all` only when you deliberately mean every eligible
non-MTP model. A moving source revision such as `latest` or `main` is allowed on purpose:
this package is a model-testing tool. The recorded digest identifies the exact artifact currently
installed; it is not a permanent product pin for moving `latest`/`main` sources. `status --online` can
identify an upstream change and `refresh` is the explicit decision to resolve/download the newer artifact,
after which the manager records its new digest/provenance.

To add or override a model, copy the installed template to the operator directory:

```bash
sudo install -m0644 \
  /usr/share/bc250-llm-server/model-management/MODEL-TEMPLATE.Modelfile.example \
  /etc/bc250-llm-server/models.d/exp-example-source-q4-k-m.Modelfile
sudoedit /etc/bc250-llm-server/models.d/exp-example-source-q4-k-m.Modelfile
sudo bc250 model status experiments exp-example-source-q4-k-m
sudo bc250 model apply experiments exp-example-source-q4-k-m
```

A same-name operator Modelfile overrides the packaged definition. The operator directory is
expected to be empty on a stock install; packaged definitions live under
`/usr/share/bc250-llm-server/model-management/modelfiles/`. Keep category prefix, source
metadata, GGUF/FROM and BC-250 parameters consistent with the template; invalid definitions are
rejected before download. Operator definitions must retain the `.Modelfile` suffix; visible
regular files in `models.d` with another suffix are rejected instead of being silently ignored.
Use the canonical category metadata `experiments` for experimental overrides; singular
`experimental` metadata is rejected. `status` makes an override
or Modelfile drift visible before an action is taken.

## Source retention and reindexing

Use the package lifecycle commands rather than deleting source GGUFs or Ollama blobs by
hand. To remove only the registration while keeping a verified source for quick reuse:

```bash
sudo bc250 model unregister production MODEL
sudo bc250 model apply production MODEL
```

To remove registration plus manager-owned source/state:

```bash
sudo bc250 model remove production MODEL
```

Local GGUF models can occupy both source storage and imported Ollama storage;
`sudo bc250 storage status` reports verified duplication and `dedupe` can share identical
XFS extents without deleting either path. `prune-sources` remains a separate, explicit
hash-verified storage action. Remote OCR registrations remain Ollama-managed.

Changing an embedding model, its GGUF bytes, or its query/document prefix scheme requires
an explicit RAG reindex. Since 0.9.7-0.4 the packaged Jina Q4_K_M source uses the refreshed
upstream GGUF carrying `pooling_type` metadata; refresh that model and reindex if an earlier
package copy had already been used for RAG. Keep OCR extraction in the source language and
review Markdown before it enters the active document library. Translation remains a
separate step.

For the full Modelfile metadata/storage contract see [`models/README.md`](models/README.md).
For deployed role presets see [`docs/OPENWEBUI.md`](docs/OPENWEBUI.md),
and for exact command syntax see [`docs/OPERATIONS.md`](docs/OPERATIONS.md).

## Office presets in 0.21.0-1

The seven presets retain the existing five production bases. The general chat
presets start with their direct Ollama system prompt and add role guidance in
Open WebUI. Advanced Structured uses its own format rules. Deep explicitly
requests medium reasoning. Translation keeps the Stage-2E direction prompt
and checks both text representations on completion. See [Open WebUI](docs/OPENWEBUI.md)
for delivery limits and [Benchmarking](docs/BENCHMARKING.md) for paired comparisons.
Historical results below describe the configurations in use when recorded.

## 2026-08-31 benchmark status

> **Historical decision evidence — superseded where later sections say otherwise.**
> Keep the measured results, but use the current catalog/decision sections below for today's lifecycle state.

The production map is now supported by repeatable BC-250 evidence rather than
model size alone. The numbers below are same-board guidance from Ollama 0.33.2
with the package Vulkan profile; they are not cross-machine leaderboard claims.

| Role/model | Current evidence | Decision |
|---|---|---|
| Gemma E2B | ~1.52 GiB resident, ~112 tok/s, very strong long-prompt ingestion | Keep standard-office default |
| Gemma E4B | ~2.77 GiB resident, ~72 tok/s; final RAG campaign: 36/36 short OWUI turns and 42/42 continuous-residency turns with ~2.7 GiB MemAvailable remaining | Keep document/RAG default on the 16 GiB profile |
| LFM2.5 8B-A1B | ~6.83 GiB, ~147 tok/s and strong long-context scaling; `think=false` did not suppress native reasoning | Keep DE<->FR role; judge promotion/retention with `translation` quality |
| Qwen3.5 9B | ~6.86 GiB, ~46 tok/s, strong short-path RAG quality; long-residency OWUI RAG reached the campaign's 512 MiB safety floor after a few subruns | Keep responsive higher-quality assistant role; not the long-lived RAG default on 16 GiB |
| GPT-OSS 20B | ~10.8 GiB, ~80 tok/s and usable medium-reasoning latency in the reviewed run | Keep deep-reasoning role; re-test memory headroom with the new resident embedding lane |
| Jina v5 / Qwen3 Embedding | both 11/13 Recall@1, 13/13 Recall@3 on the harder multilingual near-duplicate fixture | Jina stays baseline; Qwen remains a real licensing/behavior alternative |
| GLM-OCR / OvisOCR2 | GLM ~0.996 mean word F1 vs Ovis ~0.735, both full field recall on the three-page baseline | GLM leads fidelity; Ovis remains speed/structure comparison |
| LFM2.5 1.2B task | 15/18 direct and 15/18 through real Open WebUI with package-owned prompts; 9/9 true-overlap trials beside warm GPT-OSS | Promote as default task model; retain Gemma 3 1B as fallback/control |
| Gemma 3 1B task | 6/18 baseline with systematic language/relevance misses | Retain as the previous low-memory fallback/control, not the default |

## 2026-09-10 quality follow-up

The pre-v1.0 quality pass now separates model-candidate work from the six-phase
whole-appliance revalidation harness. The standalone checks under
`quality-checks/` collect candidate evidence without changing production
defaults or claiming release qualification.

Task-model evidence on the real BC-250:

- packaged Gemma 3 1B: **6/18** across three runs (roughly 2/6 each run);
  failures were mainly genuine language/relevance misses;
- Granite 4.2 3B Q6_K: **2/18** under the packaged contract, with 16
  output-budget diagnostics and frequent reasoning-budget exhaustion before a
  usable final answer;
- Qwen3.8 4B Distill Q6_K: **9/18** under the unchanged 128-token non-title
  contract; eight of nine failures hit the output budget. Earlier clarified
  prompting plus a 256-token non-title budget reached 6/6, but deliberate
  simultaneous residency with warm GPT-OSS OOM-killed the task service.

The 2026-09-12 compact-task follow-up changed that decision. LFM2.5 1.2B first
scored 11/18 with its generic experimental SYSTEM, then 15/18 after removing that
SYSTEM. The no-SYSTEM candidate repeated 15/18 through the real Open WebUI route
only after Open WebUI was given the same package-owned task prompts used by the
direct benchmark; with upstream/default OWUI prompts the live result was only
6/18. Finally, nine deliberate simultaneous GPT-OSS/LFM generations completed
with both models observed resident, no additional swap growth, and no serious
OOM/GPU warnings. `task-lfm25-1.2b-instruct-liquidai-q6-k` is therefore the
package default. At that historical point Gemma 3 1B remained an optional
fallback/control; the current decision below retires it to the retired source set. The exhausted compact task candidates and
the unsafe Qwen3.8 4B task candidate are retired-source entries.

Translation evidence on the actual authenticated Open WebUI path:

- original LFM preset: **45/80**;
- stronger auto-direction prompt: **67/80**, with a regression on the formal
  German-to-French case;
- minimal auto-direction prompt: **69/80**, the best LFM prompt tested so far;
- two explicit direction roles: **69/80**, no net improvement;
- minimal prompt plus temperature 0: **60/80**, making two bad modes
  deterministic.

Those LFM results are historical pre-Stage-2 evidence. Subsequent Stage-2E testing
selected Translate-Gemma and closed the broad translation tournament; see the current
decision section below and `development/model-runs/2026-09-17-translation-stage2e.md`.
The old LFM identity is no longer the production default in this source.

## 2026-09-17 task and translation decisions

Detailed campaign evidence lives under `development/model-runs/`; runtime Modelfiles
remain concise so evidence-note edits do not trigger needless Ollama reconciliation.

### Task role

`task-lfm25-1.2b-instruct-liquidai-q6-k` was the sole active task-lane model when this 2026-09-17 evidence was recorded; the 0.20.0-5 SOURCE also includes optional `task-lfm3-1.7b-liquidai-q6-k` as an unpromoted challenger. Its
promotion evidence remains 15/18 direct, 15/18 through authenticated Open WebUI with
package-owned prompts, and 9/9 true-overlap trials beside warm GPT-OSS. Installed
0.11.3-0.2 still produced one `tags-de` format miss by emitting two JSON objects; 0.11.3-0.3
clarifies the package-owned tag prompt so broad and specific tags share one array and only
one raw JSON object is allowed. The model, strict evaluator and 128-token tag budget are
unchanged pending focused device retest. The previous Gemma 3 1B fallback/control is
retired to the retired source set after its weak ~2/6 current-task behavior.
`exp-qwen3-4b-lmstudio-q6-k` was retained at that time as an experiment but explicitly rejected for
concurrent background-task deployment because both task staging attempts caused global
OOM and warm-main loss. It is now retired from active discovery because the Qwen3.5 compact controls supersede that question.

### German/French translation role

Stage-2E closed the broad translation tournament.
`prod-translate-gemma4-sub-e4b-17s-q4-k-xl` is now the production translation base.
The two Open WebUI production roles are:

- `bc250-office-translation-de-fr`;
- `bc250-office-translation-fr-de`.

Both use the exact Stage-2E system prompt, the package-owned non-global direction
filter, thinking omitted, and `max_tokens=2048`. The selected configuration produced
10/16 hard passes, 16/16 target-language checks and 72/78 advisory semantic dimensions
with 6.91 s mean wall time, 23.01 s p95 and 8362 MiB minimum MemAvailable. The 2048
budget is required because the long FR→DE case truncated at 1024 and completed at 1376
output tokens under the selected configuration.

Known caveats remain evidence, not hidden product claims: DE→FR may localize financial
typography, one targeted bullet case omitted a trailing ordinary-language sentence, and
the focused `Avoir AV-19` case did not produce the preferred explicit `Gutschrift` word.
A focused exact-device regression also showed that German recommendation `sollten` can be
strengthened by the native Translate-Gemma generation into French obligation `doivent`.
The package keeps the clause-local modality integrity guard fail-closed for this class of
strengthening, but the underlying model behavior is accepted as a documented limitation
rather than a release blocker. The EuroLLM 9B challenger fixed the `sollten -> devraient` anchor in Round 1 but reproducibly emitted English for German `muss nicht`; it is therefore retired to the retired source set and no Round 2 is planned. The numeric evaluator correctly
treats locale-equivalent values such as `8.1` and `8,1` as equal without claiming
byte-for-byte formatting preservation.

The former `prod-lfm25-8b-a1b-liquidai-q6-k` identity and its later
`exp-lfm25-8b-a1b-liquidai-q6-k` comparison identity are both retired. Corrected long-run evidence
showed the LFM model reproduces the same recommendation→obligation strengthening as the production
translator, so it is no longer described as a rollback candidate. Hunyuan-MT and Ministral
translation-only challengers are likewise in the retired source set. TIR Qwen3.5 9B remains active
only as a broader office/RAG experiment;
its translation deployment path is closed under current evidence. The old experimental
Translate-Gemma identity is also retired after promotion to the production name.

The 2026-10-31 DEVICE follow-up does not reopen that selection. It reused the package
clause-local modality authority and expanded the documented Translate-Gemma weakness to
three deterministic semantic families: recommendation → obligation strengthening,
negated recommendation / temporal polarity loss, and FR→DE prohibition → no-obligation
weakening. Nine of twelve richer semantic families passed, so this remains a
context-sensitive weakness rather than a blanket modal-translation failure. The package
regression fixture now carries those families and relevant permission/prohibition and
no-obligation controls. Final DEVICE closure confirmed end-to-end Open WebUI withholding
for the newly added temporal-polarity and prohibition→no-obligation failures; the production
translation roles and fail-closed delivery guard remain unchanged.

The Stage-2E evidence archive is
`bc250-translation-stage2e-config-bundle-20260917-232916.tar.gz`, SHA-256
`63fa90ea1187b7c878da0067d3f0be91e5a9e9faadbb4c919c7ed2a374f80c1c`.
Installed `0.11.2-0.3.fc44` first verified the integrated authenticated direction roles,
and installed `0.11.2-0.5.fc44` subsequently completed revalidation v4.1 with the
canonical `owui-translation` stage passing. The Stage-2E hard corpus remains separate
historical selection evidence; the real-device package path is now verified through the
0.5 release.

### 2026-10-31 Qwen3.5 Advanced quality follow-up

A controlled DEVICE block retained the production Advanced `think=true` policy: it passed
15/15 strict office cases at about 32.65 s median, while the same model with only
`think=false` passed 12/15 at about 9.83 s median and failed one constraint-scheduling
case 3/3. The faster non-thinking arm is therefore not a production replacement.

A later reliability run reproduced the intermittent runaway-reasoning/no-final-answer
pathology on the production sampler: the problematic backup task passed 7/8, with the
failed repeat exhausting the full 6144-token budget after about 151.5 s and returning no
visible answer. A minimal intervention changing only request-level `presence_penalty` from
0.0 to 1.5 then passed 14/14 twice independently, including 8/8 backup, 4/4 constraint
and 2/2 structured cases in each batch. The first controlled comparison reduced median
backup latency from about 91.6 s to 48.1 s and reasoning volume from about 13.9k to 7.7k
characters.

The completed 0.20.0-2 DEVICE long run showed that this intervention did **not**
eliminate the full Advanced reasoning-tail family. Across 430 completed requests,
Structured was 172/172 PASS with about 0.59 s median wall time and no tail observations.
Advanced completed 258 requests: 104 PASS, 154 REVIEW and 153 known repeated-reasoning/
tail observations (~59%), with about 31.9 s median wall time and a ~127.5 s maximum.
`advanced-constraint` was 86/86 REVIEW; `advanced-backup` was 51/86 REVIEW; and
`advanced-insufficient` was 17/86 REVIEW.

A focused DEVICE A/B then compared the current `temperature=0.7, top_p=0.8` control
against Qwen3.5-9B's upstream-aligned `temperature=1.0, top_p=0.95` thinking sampler with
all other request policy held constant. Both arms were 72/72 semantically correct. The
candidate reduced the aggregate tail rate from 62.5% to 51.39%, but `advanced-constraint`
remained 100% tailing, `advanced-insufficient` regressed slightly, and p95 wall time and
reasoning size worsened. The result is therefore mixed rather than a promotion win.

0.20.0-3 retains the current `think=true`, `temperature=0.7`, `top_p=0.8`, `top_k=20`,
`min_p=0.0`, `presence_penalty=1.5`, `repeat_penalty=1.0`, 6144-token Advanced policy and
records the repeated-reasoning/latency family as a known model-quality REVIEW. Preserve
all three Advanced cases for future model/settings comparisons. Advanced Structured remains
its separately qualified `think=false` policy with `presence_penalty=0.0`.

### Production residency follow-up

The 2026-08-31 production run predates the dedicated 11437 embedding service.
Jina is small and all three normal services remain active. GPT-OSS 20B is the
memory-edge production case, so re-run production/use-case and long-context
measurements with the embedding model warm after changes that can affect runtime
residency. Later real-device testing showed that GPT-OSS remained healthy after an
ephemeral Qwen3.8 task request, but deliberate simultaneous GPT-OSS + Qwen3.8
residency OOM-killed the task service. Making every main request ephemeral avoided
that overlap but imposed roughly large-model cold-load latency on subsequent chat,
so the package keeps the proven warm main lane. The later LFM2.5 1.2B Q6_K task
model passed true overlap without additional swap growth and replaced Gemma as the
default; the unsafe Qwen3.8 4B task candidate removed from active discovery and recorded in the current retirement registry. Agentic/coding
results are separate because agent mode is exclusive by design.

### Retired / exhausted catalog

The source-only retired set is for models with no current routine promotion path. Retired
Modelfiles are not packaged or discovered. Their canonical manager-owned identities are
mirrored in `models/retired-models.json` so stale installed registrations remain
distinguishable from operator-created unmanaged models and can be removed safely with
`bc250 model purge-retired`.

The historical retired-Modelfile archive contains 21 definitions, while the live retirement registry also records newer retirements without rewriting that archive. Important role changes are:

| Model | Why it is retired from routine discovery |
|---|---|
| `task-gemma3-1b-unsloth-ud-q4-k-xl` | superseded by the proven LFM 1.2B task model; current task quality remained about 2/6 |
| `prod-lfm25-8b-a1b-liquidai-q6-k` | former production translation identity superseded by production Translate-Gemma |
| `exp-translate-gemma4-sub-e4b-17s-q4-k-xl` | experimental identity retired after the same selected weights were promoted under the production name |
| `exp-hunyuan-mt-7b-mungert-q4-k-m` | translation-only challenger behind Translate-Gemma with reproducible CHF preservation weakness |
| `exp-ministral3-8b-unsloth-ud-q5-k-xl` | translation-only finalist superseded when Stage-2E selected Translate-Gemma |
| `exp-eurollm9b-instruct-2512-mradermacher-q4-k-m` | translation challenger retired after Round 1 reproducibly returned English for German `muss nicht` despite fixing the modality anchor |
| `exp-qwen38-4b-distill-empero-q6-k` | task quality was promising but simultaneous warm-main residency OOM-killed the task service |
| `task-lfm25-2.6b-liquidai-q6-k` | superseded by the smaller promoted LFM2.5 1.2B task model |

Other older retired entries remain documented by their Modelfiles, decision history and
retired catalog. Do not resurrect them because of an isolated benchmark score; require a
new role, changed hardware/runtime envelope or other explicit retest condition.

Active experiments must retain a current comparison purpose. The 2026-11-05 OPEN WIP review further prunes redundant comparisons; only ISTA IQ3_XXS remains for the Deep fit gate. The official LFM3 1.7B is now a dedicated non-default task-lane challenger. OCR, embedding, translation and Agent remain separate qualification tracks. Prior 2026-10-31 choices below are preserved as dated history, not a current inventory.

Use the role-specific lanes before changing defaults:

```bash
bc250 advanced benchmark usecase
bc250 advanced benchmark translation
bc250 advanced benchmark rag-quality
bc250 advanced benchmark embeddings
bc250 advanced benchmark ocr
bc250 advanced benchmark task
bc250 advanced benchmark agent
```

Agent profiles declare `agent_validation=static-output-contract`. This means the package
has qualified static Bash/Python/JSON/tool-format output contracts, not native Ollama
`tool_calls` execution. `tools=true` describes intrinsic model capability only.

## Active experiment catalog

This is the canonical operator-facing list of packaged `exp-*` registrations. It is
validated against `models/modelfiles/`; retired/retired-source models are listed
separately below.

<!-- ACTIVE_EXPERIMENTS:BEGIN -->
```text
exp-gemma4-12b-unsloth-qat-ud-q4-k-xl
exp-gemma4-e4b-sc117-heretic-qat-q4-k-xl
exp-glm-ocr-ggml-q8-0
exp-hy-mt3-7b-tencent-q4-k-m
exp-index-translate-2b-indexteam-q4-k-m
exp-index-translate-9b-indexteam-q4-k-m
exp-minicpm5-15b-a2.5b-openbmb-q4-k-m
exp-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k
exp-ovisocr2-abiray-q8-0
exp-qwen35-9b-llmfan46-heretic-q6-k
exp-qwen36-35b-a3b-unsloth-ud-iq2-xxs
exp-qwen38-27b-ista-gsq-rco-iq3-xxs
exp-spark-x26-4b-xhtoken-q4-k-m
exp-tir-qwen35-9b-nonthinking-v2-q6-k
```
<!-- ACTIVE_EXPERIMENTS:END -->

## Development comparisons in 0.21.0-1

Three additional tracking recipes use the main lane and 8192-token context. Their weights
are acquired only by explicit selection. Ordinary users can see installed experiments
during development. None is recommended or bound to an Office preset.

| Experiment | Comparison | Request settings |
|---|---|---|
| OpenBMB MiniCPM5 15B-A2.5B Q4_K_M | Advanced and Structured | Thinking on for Advanced, explicitly off for Structured |
| Tencent Hy-MT3 7B Q4_K_M | Translate-Gemma DE↔FR | Translation benchmark, thinking off, matched 2048-token limit |
| Unsloth Qwen3.6 35B-A3B UD-IQ2_XXS | Standard and Documents | Thinking off, presence penalty 1.5, task and embedding resident |

Record the resolved revision and actual file digest for each comparison. Normal apply reuses
a valid source. Use explicit refresh to track a newer revision. Review the respective model
and quantizer notices before redistributing any weights. Raw chat bypasses the curated
translation delivery checks.

## Earlier comparison decisions

The superseded
Google naive 12B Q4_0 source was retired under its original identity; replacement is
`exp-gemma4-12b-unsloth-qat-ud-q4-k-xl` at **16K** context and requires real K6 RAG
quality, latency and concurrent-lane memory tests before any decision. The official
LFM3 1.7B Q6_K contender has moved from experiment/main into `task-lfm3-1.7b-liquidai-q6-k`
on the **11435 task lane**, with 4096 context, `think=false` qualification and no fixed SYSTEM
prompt. Production task LFM2.5 1.2B remains unchanged.

The retired catalog now includes the ten low-value `exp-*` controls rejected by the review,
the old LFM3 experiment identity, the old Google Gemma 12B identity and the legacy Qwen2.5
Coder 7B Agent model. Removing a catalog definition **does not delete device registrations or GGUFs**;
retired cleanup is separate, explicit and confirmation-gated (`sudo bc250 model purge-retired`).
The historical Modelfiles archive is deliberately unchanged. Index-Translate 2B remains an
unpromoted conditional efficiency candidate: **test it only if 9B proves better than the production
translation role**. Do not automatically broaden the live test matrix.

**Licensing:** catalog entries carry selected upstream license identifiers and caution notes;
inspect with `bc250 model inspect MODEL --json`. Jina v5 small's **CC BY-NC 4.0** means
commercial use requires the appropriate rights, regardless of whether the operator is a nonprofit.
Qwen3 Embedding 0.6B (Apache 2.0) stays as an explicit alternative requiring reindexing and
retrieval qualification. LFM3 and production LFM2.5 use the vendor's LFM Open License v1.0;
review its current conditions before commercial distribution. Heretic GGUF derivatives carry
community provenance and must not be treated as production-qualified by publisher statistics.

Both Heretic controls are visible during development. For comparable results use
`bc250 advanced benchmark` with thinking disabled. The Qwen control’s
upstream source is llmfan46's `Qwen3.5-9B-ultra-uncensored-heretic-v2-GGUF` (Q6_K). Confirm the pull
succeeds on DEVICE before relying on it; `v1` is a separate upstream build with different refusal/KL
figures.

**Deferred** (not active catalog): Apertus 1.5 8B translation trial until a suitable
*instruct* GGUF with verified Ollama 0.40.13/Vulkan execution is demonstrated; currently
indexed text variants do not satisfy that gate. No additional OCR or Agent model added.
Apertus Q8 alone is memory-tight and cannot be accepted on upstream benchmarks.

Suggested short DEVICE funnel: task LFM3 vs LFM2.5 → Index-Translate 9B vs Translate-Gemma
(DE/FR numbers, dates, CHF, article references) → Gemma 12B K6 RAG + residency → TIR
Structured → ISTA IQ3_XXS Deep → two experimental Heretic controls. **No default role changes
without DEVICE acceptance**.

## Historical: 2026-10-31 model-campaign refresh (superseded inventory)

> Dated 2026-10-31 SOURCE state only. The active model inventory above and the 2026-11-05 OPEN WIP review supersede the experiment names and candidate counts in this section; retired entries below are historical evidence, not selectable current models.

The then-planned workbench added candidates only where they answered a current product question. The then
curated **Office - Generalist** candidate (from `0.20.0-7` the experiment `exp-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k`, DEC-059) was `prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k`,
using the AtomicChat Q6_K safety-ablated Nemotron Bolt weights with NVIDIA's 1.0/0.95 sampler and a
request-level `think=false` / 4096-output product policy. It is intentionally separate from the accepted
Qwen3.5 Advanced/Higher Quality role and requires DEVICE qualification before it becomes accepted product
evidence. AtomicChat reports materially altered refusal behavior and also discloses a harmless-prompt KL
gate miss; treat that as part of the qualification burden, not as a hidden equivalence to official Bolt.
The AtomicChat Q6_K file is stored under a repository subdirectory whose Ollama registry tag is treated as
sharded by Ollama 0.40.13. BC-250 therefore owns this candidate's source acquisition: modelctl downloads
the exact repository-relative GGUF path, records the acquired digest in manager state, and registers the
local file with Ollama. This is an acquisition/provenance correction only; the selected weights, sampler,
role policy and model ID are unchanged.

Role-specific additions:

- `exp-lfm3-1.7b-liquidai-q6-k` and `exp-lfm3-1.7b-atomicchat-uncensored-q6-k`: official and safety-ablated fast-office controls at 32K qualified context using Liquid's `temperature=0.1`, `top_k=50`, `repeat_penalty=1.1` general profile.
- `exp-nemotron35-bolt-e4b-nvidia-q4-k-m`: official Documents/RAG grounding challenger, distinct from the uncensored Generalist candidate.
- `exp-index-translate-2b-indexteam-q4-k-m` / `exp-index-translate-9b-indexteam-q4-k-m`: dedicated translation challengers, greedy `temperature=0` with request-level thinking disabled and the Index explicit-direction prompt.
- `exp-lfm3-vl-2b-liquidai-q6-k`: compact document-vision/OCR challenger using Liquid's 0.1/1.0/50/1.1 profile; 8K is the initial BC-250 qualification target even though the upstream model supports 128K.
- `exp-spark-x26-4b-xhtoken-q4-k-m` / `exp-spark-x26-4b-abenzerps-uncensored-iq3-m`: official and community compact-reasoning wildcards at a conservative 32K target; upstream defaults are 1.0/0.95 and DE/FR fit must be proven locally.
- `exp-qwen35-9b-davidau-defiant-fable-q6-k`: deliberately reactivated community/uncensored Qwen control because the campaign scope changed; this does not rewrite its historical retirement. Its runtime sampler follows the publisher's general thinking profile without adding a package-specific penalty. Upstream advertises optional vision through a separate projector, but this package entry is intentionally text-only because that projector is not part of its managed execution contract.
- `agentic-neohorse1-9b-tokenrhythm-q4-k-m` / `agentic-neohorse1-9b-uncensored-mradermacher-q4-k-m`: official/community Agent candidates using the NeoHorse published 1.0/0.95/top-k20/presence-1.5 thinking profile on the exclusive Agent lane.

Eight no-longer-useful experiments are removed from the active source set: `exp-qwen3-4b-lmstudio-q6-k`,
`exp-gpt-oss20b-davidau-neo-mxfp4-moe4`, `exp-gpt-oss20b-unsloth-ud-q4-k-xl`,
`exp-qwen38-4b-empero-q6-k`, `exp-qwen38-9b-empero-q6-k`, `exp-qwen38-27b-unsloth-ud-iq3-s`,
`exp-gemma4-12b-hauhaucs-uncensored-q4-k-m`, and `exp-lfm25-8b-a1b-unsloth-q6-k-xl`.
Retirement changes current package discovery/definitions only; it does not authorize deleting operator/provider model data. The historical `models/modelfiles-retired/` archive is not rewritten by this cleanup; current retirement identity is recorded in `models/retired-models.json`.

The existing `exp-qwen35-4b-unsloth-q6-k` non-thinking control now carries the complete upstream
non-thinking sampler (`0.7/0.8/top-k20/min-p0/presence-1.5/repeat-1`) and explicit `think=false`
qualification policy. Existing production Qwen3.5 9B is **not** retuned here: DEVICE evidence still
supports keeping `think=true`, while repetition/verbosity frequency remains a separate investigation.

## Historical: 2026-10-21 optional challenger additions

Release 1.5 adds comparison profiles only; no production/default role changes.

- `exp-lfm25-8b-a1b-unsloth-q6-k-xl`: pre-1.0 tracking local GGUF, 8K first-pass context, explicit `lfm2` renderer/parser. Treat thinking/tool capability as unproven for this imported quant until device qualification. Its `nonthinking-first-pass` qualification policy also controls benchmark latency budgeting; family-name heuristics do not override `think=false` or the package profile.
- `agentic-lfm25-24b-a2b-unsloth-q3-k-xl`: pre-1.0 tracking 10.9 GB-class local GGUF on the exclusive agent lane, `lfm2-thinking`, bounded 8K context / 3072 output. It is an always-reasoning/tool-oriented challenger, not a normal chat-lane model.
- `exp-gemma4-12b-hauhaucs-uncensored-q4-k-m`: existing pre-1.0 tracking challenger retained with explicit `gemma4-large` renderer, `gemma4` parser and thinking capability metadata. Q4_K_M is intentional for this QAT-oriented release; each acquisition records the actual downloaded SHA-256 in state.
- `exp-minicpm-v47-1b-openbmb-q4-k-m`: Ollama-managed HF document-vision/OCR experiment so multimodal/projector assets stay paired. It is not a Tika replacement.

Promotion requires BC-250 evidence for registration/capabilities, visible output, memory/load/throughput, office DE↔FR integrity, grounded RAG behavior and the role-specific vision/tool tests. Generic leaderboard scores are insufficient.

## Agent/coding lifecycle

`agentic-ornith15-9b-ornith-q5-k-m` remains the package-default Agent when that add-on is
explicitly installed, but Agent is not part of the core appliance install baseline. The 2026-10-31 final DEVICE closure confirmed the contract-first Bash prompt alongside unchanged canonical Python/JSON prompts at 3/3 PASS. Starting with
Current revalidation reports the Agent phase as optional coverage unavailable/skipped
when no Agent model is installed; that does not fail the core appliance. If Agent is present,
revalidation still qualifies its exclusive lane and runtime/topology faults remain real
infrastructure failures.
Installed `0.11.2-0.5.fc44` passed the canonical agent benchmark 3/3 during full revalidation.
Separate product-path evidence then showed why static benchmark success is not sufficient:
a coding helper that writes reasoning or a truncated final answer into a file is a product
contract failure even when the cleaned body is useful. Source `0.11.2-0.6` therefore
separates native thinking from final content through `/api/chat` and fails closed on
nonterminal/truncated/reasoning-contaminated output.

The next comparison funnel keeps Ornith as baseline, Qwable 9B as a serious challenger,
and adds Qwen3.5 4B Q6_K plus Gemma 4 E4B Q4_K_M as compact challengers. Gemma 4 12B
remains available for one final comparison only if the E4B result leaves that useful.
Qwen2.5-Coder 7B is not moved to the retired set in this source because the raw campaign
archive was not supplied to this integration pass. No weights are deleted by catalog
status changes.

## Current comparison policy

Qwen request policy is request-level, not a Modelfile `think` parameter. Corrected GPU-backed
paired tests found no demonstrated product benefit from replacing the embedded Qwen3.6/Qwen3.8
templates with froggeric v22.5: directly paired visible output/reasoning was byte-identical and timing
differences were noise-level. Keep embedded templates unless a concrete history/tool-call defect is
reproduced. Qualified request defaults and experimental qualification metadata live in the existing
Open WebUI model-policy document and are also consumed by production-mode benchmark requests.

Production roles stay stable until a measured replacement wins its real use case.
The present comparison pool is deliberately small. The historical 2026-10-31 campaign
below is not an active-model selection authority.

| Model | Current test purpose |
|---|---|
| `exp-gemma4-12b-unsloth-qat-ud-q4-k-xl` | Unsloth 12B QAT UD K6 Documents/RAG quality and resident-memory candidate (16K) |
| `exp-glm-ocr-ggml-q8-0` / `exp-ovisocr2-abiray-q8-0` | local OCR fidelity leader and structure/speed alternative; test tables/forms once |
| `exp-index-translate-9b-indexteam-q4-k-m` | DE/FR main translation challenger; explicit amounts/dates/article/length guard |
| `exp-index-translate-2b-indexteam-q4-k-m` | conditional efficiency trial **only after** 9B wins |
| `exp-tir-qwen35-9b-nonthinking-v2-q6-k` | Advanced Structured non-thinking format/latency control |
| `exp-qwen38-27b-ista-gsq-rco-iq3-xxs` | exclusive/near-exclusive Deep quality and 16GB fit gate |
| `exp-spark-x26-4b-xhtoken-q4-k-m` | one bounded compact reasoning wildcard run |
| `exp-qwen35-9b-llmfan46-heretic-q6-k` | experimental text uncensored Advanced control (not promoted) |
| `exp-gemma4-e4b-sc117-heretic-qat-q4-k-xl` | experimental text Generalist/Standard QAT comparison (not promoted) |
| `task-lfm3-1.7b-liquidai-q6-k` | non-default **task** challenger, 4K, strict task JSON and warm-main coexistence |
| `agentic-ornith15-9b-ornith-q5-k-m` | existing Agent default |

Package-owned model metadata is deliberately split by authority. `models/model-catalog.json` owns
intrinsic Ollama-model facts: acquisition identity, provider/source ownership, runtime lane and
capabilities. Packaged Modelfiles own runtime parameters only. `models/model-profiles.json` schema 2
now covers every active model (plus MTP) and owns BC-250 qualification limits, intended/comparison
roles, recommended status and request/test policy. Agent profiles explicitly report
`agent_validation=static-output-contract`; this is narrower than intrinsic `tools=true` and does not
claim native Ollama `tool_calls` execution has been qualified. Use `bc250 model inspect MODEL --json` for the
consolidated view and `sudo bc250 model inspect MODEL --effective --json` when current protected
source/registration state and the rendered runtime parameters are required. During the pre-1.0
greenfield phase, all active package model sources use tracking policy. Tracking sources deliberately
carry no catalog checksum pin: `apply` reuses the locally recorded digest, while explicit `refresh` may accept
new upstream bytes and records their new SHA-256 in state. Pinned sources retain an immutable revision plus
package-owned digest. Qualification should select probes from the intended/comparison role rather than
inferring product purpose from names or generic Ollama capabilities. Repeated successful unload/recovery is
not a memory leak, but repeated sub-512 MiB recovery is still a profile-quality signal: distinguish
leak/unload failure, successful-but-excessively-tight operation, and comfortable operation.

GLM-OCR, OvisOCR2 and MiniCPM-V use the package-owned OCR benchmark path. Model-kind
and default category selection are metadata-first for package models; name heuristics are only a fallback
for unknown external models. Embedding query/document prefix profiles and the packaged TranslateGemma
prompt profile are likewise catalog-owned rather than inferred from package model names. MiniCPM-V declares
text+image modalities plus OCR capability explicitly, so OWUI testing
discovery and the benchmark no longer need to guess its role from its name. Do not infer fit
from GGUF size alone on the BC-250: the 16 GB CPU/GPU pool must also hold KV/cache,
runtime and the OS. Draft/MTP heads are not standalone Ollama role models. Packaged MTP entries have no Ollama
Modelfiles and remain excluded from combined `apply all` / `refresh all` convergence regardless of
their enabled flag. They are nevertheless shown in the same indexed `bc250 model install` overview;
an explicit MTP ID/index/range selection there is a preparation request and downloads/verifies the
GGUF only. `bc250 advanced mtp prepare` / explicit `apply mtp` remain equivalent specialist paths.

The completed MTP campaign now has a small package-facing policy in the existing MTP catalog:

| Active MTP ID | Package policy | Context | Draft |
|---|---|---:|---:|
| `qwen3.5-9b-mtp` | primary fast model | 16384 | 2 |
| `qwen3.8-27b-ymq-xs-ti-mtp` | primary general 27B | 8192 | 1 |
| `qwen3.8-27b-hauhaucs-mtp` | specialist alternative | 8192 | 2 |

`qwen3.6-27b-mtp` is retired from the active/recommended lane because the optimized Qwen3.8
choices provide better absolute throughput, memory headroom and practical completion efficiency.
Its historical passing result is preserved in the source-only MTP retired set. The stock
`qwen3.6-35b-a3b-mtp` 8K/full-GPU configuration remains retired for memory fit.

The MTP `role` / `recommendation` fields are presentation/policy metadata only: all active entries
remain disabled/download-only and excluded from broad installer groups plus `apply all` convergence.
The interactive installer can prepare one only through an explicit MTP ID/index/range selection;
`bc250 advanced mtp prepare [SELECTION]` remains the direct specialist preparation boundary. `bc250 advanced mtp compare ID`
remains the same-target qualification path and `bc250 advanced mtp run ID` the manual runtime/debug path.
Use exact IDs for 27B models; the ambiguous 27B convenience aliases were removed rather than
silently retargeted after the package preference changed.

