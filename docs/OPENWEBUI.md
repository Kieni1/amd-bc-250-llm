# Open WebUI

`0.21.0-1` pairs Open WebUI 0.14.3 with Ollama 0.40.26. The accepted DEVICE package, `0.20.0-6` (2026-11-10), uses **Open WebUI 0.13.3**,
**Ollama 0.40.15** and **Apache Tika 4.2.0-full**, with effective K6 confirmed on
DEVICE. The previous accepted package, `0.20.0-3`, used Open WebUI 0.12.5 and
Ollama 0.40.13. The package runtime source of truth is
`config/runtime.env` (installed as `/usr/share/bc250-llm-server/runtime.env`).
Open WebUI 0.13.3 contains upstream fix `ad95407` for escaped punctuation in
`grep_knowledge_files`. DEVICE observed escaped and literal searches producing
grounded answers; a structured grep-result match for the escaped form is still
REVIEW, as is live per-question Knowledge scope for the private DE/FR presets.

The package uses two layers deliberately:

1. the Quadlet supplies safe bootstrap/offline defaults so a new database starts
   locally and conservatively;
2. `/usr/share/bc250-llm-server/openwebui/desired-state.json` is the single
   package authority for persisted providers/task/embedding/RAG settings and the
   small local/offline application-policy subset owned by the appliance;
   `bc250 advanced openwebui` applies it through supported administrator APIs.

The frozen `0.20.0-4` SOURCE introduced, and the `0.20.0-5` SOURCE carries forward, the canonical Documents/RAG default as
**dense Jina v5 small / token chunks 1500 with 200 overlap / TOP_K=6 /
threshold 0**, with Gemma still generating answers. `TOP_K` is a retrieval
limit, not a guarantee that every question returns six chunks. The earlier
`0.20.0-3` RPM retained K4; accepted `0.20.0-6` DEVICE readback confirms effective K6 (including after reboot). `bc250 advanced openwebui apply` converges the
package-owned retrieval settings, including TOP_K; changing those values
only in the Open WebUI administrator UI is reported as drift, not a persistent
package exception. A deliberately supplied `BC250_OWUI_DESIRED_STATE` file
remains the explicit alternate desired-state authority. Unrelated operator-owned
models, Knowledge, prompts and user preferences remain outside convergence.

The package never edits `webui.db` directly and does not store the administrator
password or the temporary API/session token used for setup. It does persist a
generated Open WebUI signing secret in the root-only
`/var/lib/bc250-llm-server/secrets/open-webui.env`; this is application key
material, not an administrator credential, and keeps sessions/tokens valid when
the container is recreated.

## Open WebUI 0.14.3 integration

The package keeps the local task lane on port 11435. The `task` section now
uses `SYSTEM_MODEL`, `SYSTEM_MODEL_EXTERNAL` and `SYSTEM_MODEL_PARAMS`.
Setup reads and updates `/api/v1/system_model/config` and clears the title,
tag and query model overrides so these jobs follow the chosen default.
The unrelated collaborative Tasks feature remains disabled.

Apply and status use the administrator inventory at `/api/v1/models/all`.
They separate presets from base overrides by `base_model_id`. Apply checks
ownership before import. An offline provider, malformed inventory or duplicate
ID across lanes stops reconciliation before writes. An empty, valid inventory
can retire stale package-managed discovery records. Check the user-facing
selector and `/api/models` with an ordinary account separately. Access to a
preset requires read access to its base as well. Documents enables only
Knowledge and user input in the built-in tool categories for this version.

## First setup

The guided installer offers this step after the model lanes are configured. On a
fresh interactive install it can create the first administrator; on an existing
installation it can sign in an administrator and apply the reviewed baseline.
Unattended installation never waits for credentials.

Manual equivalents:

```bash
sudo bc250 advanced openwebui init
sudo bc250 advanced openwebui init --token-file FILE
OWUI_API_KEY=TEMPORARY_ADMIN_KEY sudo -E bc250 advanced openwebui apply
bc250 advanced openwebui status
sudo bc250 advanced openwebui status --verbose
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

`init` offers administrator sign-in/create or protected API-key-file authentication.
When the verified package credential at `/var/lib/bc250-llm-server/secrets/openwebui-admin.key`
is present, package consumers use it automatically. An explicit `--token-file FILE` overrides that
default. `status` without usable authentication checks reachability only; with the package key, a temporary
administrator key, or `--token-file`, it also compares package-owned settings with the reviewed desired state.
Add `--verbose` to print the verified active role/base-model mapping, translation budget/filter attachment,
task/RAG defaults and package-owned Function state. The installer may hold a sign-in JWT or supplied bearer token briefly
under `/run` for convergence and removes that temporary copy on exit. That temporary JWT is not the durable
maintenance credential. When the operator explicitly requests a package maintenance key, the helper enables
Open WebUI API-key support if needed. It verifies an existing protected key first.
A signed-in session can create a key only after the key endpoint reports absence.
Open WebUI 0.14 shows existing keys as hints. Supply the original protected file
when a hint exists. Replacing a key in the UI invalidates other copies.
A fresh administrator sign-in may be necessary for first creation. The key is
verified before storage and after reading it back. A legacy package-owned JWT in the protected key file is not silently treated as a durable key and
may be replaced only through the explicit save-key flow. Credential contents are never printed.
A reported difference may be an intentional operator override; `status` does not
reset it. Verbose status also renders effective nested `params.custom_params` for model/request
policy and, when the pinned API exports it, reports the administrator-owned multi-model-chat
permission without converging that permission.

Open WebUI 0.14.3 still needs the version-scoped compatibility guard mounted read-only
into the container. For the Tika 4 Markdown endpoint only, BC-250 rejects HTTP-success responses whose
`tk:content` is missing, blank, or the literal upstream placeholder `<No text content found>`. The resulting
processing failure explicitly says that no usable text was found and notes that the file may be empty,
corrupted, image-only or unsupported; a textless/image-only file is not mislabeled as corruption. The same
pinned-version shim makes duplicate-content rejection explicit: the content is already present in the
Knowledge collection. Recoverable Tika extraction remains successful. The guard has been reviewed against
the tagged Open WebUI 0.14.3 `TikaLoader` (`/tika/json/md`, `tk:content`) and must be revalidated or removed on the next pin change.
A tagged-source inspection does not replace a Tika extraction DEVICE test.

The projected runtime hook under `/var/lib/bc250-llm-server/openwebui-runtime/` is **RPM-owned runtime
injection**, not mutable Open WebUI/operator state. Its source authority remains the packaged
`config/openwebui/runtime/` tree; the `/var/lib` projection exists only because the file must be bind-mounted
into the container. Source tests bind the compatibility contract to Open WebUI 0.14.3 and Tika 4.3.0-full so
a dependency change requires explicit review instead of silently carrying the shim forward.

Open WebUI is a Podman Quadlet. Its generated `open-webui.service` is transient and is not directly
`systemctl enable`d. The package controls boot publication by installing/removing the Quadlet `[Install]`
drop-in and reloading systemd; successful publication is verified by the generated unit being wanted by
`multi-user.target` before nginx is enabled.

## Configuration ownership

The package manages only the settings needed to make the appliance coherent.
Those persisted values live in `desired-state.json`, not as duplicate Quadlet
environment variables:

- normal Open WebUI Ollama providers: main `11434` and task `11435`;
- the local task model and conservative task-generation toggles;
- the RAG/Tika baseline and dedicated embedding endpoint `11437`;
- persisted upload limits/extension allowlist;
- local/offline application policy: Tether, cloud OpenAI, collaborative tasks,
  code execution/interpreter, memories and community sharing off;
- package-owned BC-250 workspace model presets from the versioned
  `config/openwebui/models.json` payload;
- active workspace overrides for the five production implementation models and
  the dedicated task model. During pre-v1 testing these records are deliberately
  visible so operators can compare curated roles with raw implementations;
- authenticated-read (`user:*:read`) grants on the seven active curated presets,
  the six package implementation/task overrides, and package-managed testing records
  dynamically discovered on the normal main/task lanes.

The operator owns users, credentials, custom prompts, unrelated workspace models,
knowledge bases, UI preferences, permissions and any intentional settings that
are outside that baseline. Model presets are imported through the additive
`/api/v1/models/import` endpoint; the package does **not** use destructive model
sync and therefore does not remove operator-created models.
Required model access is converged separately and additively: package desired state
means that required grants must exist, not that the complete ACL must equal a package-owned
set. Existing unrelated grants are retained, including historical grants on inactive records.
The development policy grants ordinary users read access to all active package-managed raw models
discovered on main and task, including experimental and safety-ablated variants.
Revisit wildcard grants before deployment. Retired entries remain excluded.

Provider allowlists alone are not treated as proof of the ordinary-user selector. On authenticated
apply/status, `bc250 advanced openwebui` also discovers the actual `11434`/`11435` Ollama inventories and
creates or updates lightweight package-managed testing records. Discovery policy is declarative: an explicit
`testing_model_policies` entry has highest precedence, package catalog/profile capability metadata is next,
and generic testing defaults are only the fallback. Intrinsic capabilities may enable presentation features
such as MiniCPM-V vision/OCR/file-context, but they do not silently enable product request policy: a model
being reasoning- or tool-capable does not by itself force `think` or built-in tools. Ordinary-user-visible records receive
additive `user:*:read` access; package-managed records explicitly marked admin/testing-only do not. When a
previously public package-managed discovery record becomes admin/testing-only, convergence may remove only
the package wildcard `user:*:read` grant while preserving unrelated administrator grants.
Only records marked `bc250_managed=testing-discovery` are eligible for stale cleanup, and cleanup is
limited to provider lanes successfully inspected during that run. A temporarily unavailable lane is
therefore never interpreted as an empty lane. Administrator-created records and unrelated grants are
preserved. If an installed raw ID already belongs to an administrator-created record,
apply and status warn and skip that ID. Import and access changes continue for the
remaining managed records. Incomplete provider discovery still stops apply.

Translation checks compare Swiss franc and euro notations, written DE/FR percentage
units and ranges with shared units. The checks recognize `Schweizer Franken`,
`SFr.`, `francs suisses` and percentage adjectives such as `5-prozentige`.
They compare `Zwischen 5 und 10 %` with `Entre 5 % et 10 %` as a single range.
In a date such as `Fr. 12. März`, the abbreviation denotes Friday.
The checks normalize these forms internally and preserve the displayed wording. Changed currencies, extra amounts and
swaps between recognized recipients still trigger withholding.

This is a testing surface, not a promise that every raw model remains user-facing for v1.


## Open WebUI 0.14.3 SOURCE settings audit (DEVICE pending)

The 0.14.3 WIP retains the 0.12.5 BC-250 local/offline settings contract, adding explicit persisted disablement of Automations, Calendar, Canvas and Artifacts. In addition to the
persisted application policy above, the Quadlet explicitly disables administrator cross-user
chat browsing and the in-product administrator export surface, OpenAI catch-all passthrough,
upstream version checks, runtime pip installation from Function/Tool frontmatter, remote-code
trust for embedding/reranking models, tool servers, Apps/channels/sub-agents, cloud-drive
integrations, realtime audio and web search. Authentication remains enabled. These are
bootstrap/runtime policy controls rather than a claim that an operating-system administrator is
cryptographically isolated from local data.

Open WebUI 0.12.5 introduced editable persisted embedding query/content prefixes; 0.14.3 needs an exact API read-back check. BC-250
therefore owns `Query: ` and `Document: ` through the supported retrieval API as well as fresh-DB
bootstrap environment values. The new embedding save buffer is pinned explicitly at the upstream
`1000`-chunk default. Batch size remains `1`, asynchronous embedding remains off and concurrency
remains `1` because the dedicated local Ollama embedding lane is intentionally serialized.

The audit deliberately does **not** change administrator workspace-visibility semantics, disable
the broader Analytics product, or enable `RETRIEVAL_SYSTEM_CONTEXT`. Those choices affect operator/UI
or prompt behavior beyond the dependency refresh and require separate product evidence rather
than being inferred from a new upstream default.

## Ollama lanes

| Purpose | Endpoint | Open WebUI use |
|---|---|---|
| Main/chat | `http://host.containers.internal:11434` | enabled, unrestricted during testing: installed production + experimental models |
| Task | `http://host.containers.internal:11435` | enabled, unrestricted during testing: installed task-lane models |
| Embedding | `http://host.containers.internal:11437` | retrieval API only, not a chat provider |
| Agent/coding | host `11436` | intentionally absent from Open WebUI |
| Tika | `http://tika:9998` | private document extraction |

The task connection must be enabled because Open WebUI resolves its local task model from the
active provider model map. During pre-v1 testing both normal providers intentionally use an empty
`model_ids` allowlist, which Open WebUI treats as unrestricted discovery. The task implementation
model therefore remains selectable as a raw test target even though its supported purpose is title/tag
work.

Agent/coding mode is exclusive. Use:

```bash
sudo bc250 advanced agent enter
# coding/agent work
sudo bc250 advanced agent leave
```

Entering agent mode stops main/task/embedding; leaving restores normal mode. Open WebUI itself
remains reachable, and its persisted catalogue may continue to list normal office roles while those
backends are intentionally unavailable. Return with `sudo bc250 advanced agent normal`; do not dynamically
rewrite Open WebUI provider/model state merely to mirror the temporary exclusive topology.
This is intentional on the BC-250 unified-memory pool.

### Curated role tool policy

Open WebUI can inject built-in knowledge/chat tools into native-tool-capable models unless model
metadata disables them. The package therefore makes the role boundary explicit:

- `Office - Standard`, `Office - General / Higher Quality`, `Office - Advanced Structured`,
  `Office - Deep Reasoning` disable built-in tools and retain file context for user-provided tasks.
- Both translation roles disable tools and file context. Paste one section per
  message, up to 4,500 characters and 6,000 UTF-8 bytes. The filter refuses
  visible attachment or retrieval context. Open WebUI can discard per-message
  file references before the filter sees them, so a response cannot confirm
  that an attachment was translated.
- `Office - Documents / RAG` keeps built-in retrieval enabled, but disables unrelated chat-history,
  notes, web, automation and similar tool categories. Knowledge retrieval is therefore concentrated in
  the dedicated document role instead of being silently attempted by general chat roles.
- Raw comparisons can use native provider defaults. Only the curated roles carry the
  Office workflow guarantees. The new Qwen3.6 IQ2_XXS uses a distinct registration.
- The container sets `ENABLE_PUBLIC_ACTIVE_USERS_COUNT=false` and
  `ENABLE_EASTER_EGGS=true`. These process settings take effect on container recreation.

In `0.21.0-1` each general Office preset starts with its complete Modelfile
`SYSTEM` prompt, then adds the role instructions in `params.system`. Direct
Ollama keeps the previous control. Open WebUI renders `{{CURRENT_DATE}}`.
The preset prompt remains in place when a user or folder adds instructions.
Correspondence defaults to plain text and Sie/vous unless the user prefers
informal address. Rewriting preserves commitments and summaries flag missing
owners and deadlines. Swiss spelling remains the default.

Documents uses native Open WebUI preload and chat history. Earlier attachment IDs
are unavailable to the inlet filter. The package leaves each question unchanged.
For an ambiguous follow-up, name the document, revision or topic in the new question.
The Office Quality completion filter applies only to Advanced and Advanced Structured.

Within selected sources the preset prefers linked French translations for
French queries and German originals for German or English. German originals
govern conflicts. This is prompt guidance, not an access filter.

Setup applies and checks `BYPASS_EMBEDDING_AND_RETRIEVAL=false`,
`RAG_FULL_CONTEXT=false`, `RAG_FULL_TEXT_THRESHOLD=4096` and
`RAG_FULL_TEXT_THRESHOLD_TYPE=token`. Small attachments may still be supplied
in full. Use sufficiently long documents to evaluate ranked retrieval.

Model and folder Knowledge still depend on native tool calls. The preset
instructs the model to respect requested scope, search before claiming a
Knowledge fact, verify the revision, cite evidence and treat sources as data.

The translation base Modelfile intentionally has no `SYSTEM`; its exact product contract
is owned by the Open WebUI translation preset plus direction filter.

**Text-only appliance.** Voice and image features are not used. The package pins
`system_model.voice.prompt.enable`, `image_generation.enable` and `images.edit.enable` to `false` (bootstrap
environment and persisted desired state), and every static preset declares `vision: false`, so
the web interface does not offer image attachments for the text-only models. Open WebUI 0.14.3
enforces this in the web interface only: a direct `/api/chat/completions` request with an image
part is still forwarded to Ollama (observed 2026-11-11 in the off-device Open WebUI simulation), so
API clients must not rely on it. OCR specialist models keep their own vision capability.

**User-facing wording.** Curated preset descriptions are short German / French usage hints; the
sampler and residency policy behind each role is documented here and in `MODELS.md`, not in the
model picker. Translation attachment refusals and the integrity "withheld" notice are shown in
German and French; the withheld notice keeps its English first sentence because the benchmark
recognizes withheld output by it.

**Interface defaults (from 0.20.0-7).** Pinned in the bootstrap environment and persisted desired
state: German interface for new accounts (`ui.default_locale=de-DE`; Open WebUI 0.14.3 ships only
`de-DE`, `fr-FR` and `fr-CA`, and its German strings use ß; the UI locale does not affect model
output), new chats start on Office - Standard (`ui.default_models`), no starter prompt suggestions
(`ui.prompt_suggestions=[]`), Notes and user status off, context compaction off (it would insert a
summary system message). Admin analytics is off through `ENABLE_ADMIN_ANALYTICS=false`, which Open
WebUI reads only at start. `USER_PERMISSIONS_CHAT_STT/TTS/CALL=false` hides the speech and call
buttons on **fresh** installs only; on an existing appliance switch them off once under Admin →
Users → Default permissions, because user permissions stay operator-owned. Every `bc250 advanced
openwebui apply` restores the pinned values.

## OpenAI-style API compatibility boundary

Open WebUI's `/api/chat/completions` endpoint is used internally by package product-path tests, but
the Open WebUI OpenAI-style adapter is **not** an advertised external BC-250 API contract. Historical
exact-device attribution found metadata/compatibility limitations that remain useful interpretation cautions:

- a client-supplied root OpenAI-style `max_tokens=N` is outside the advertised BC-250 contract for Ollama-backed requests;
- `completion_tokens_details.reasoning_tokens` can be `0` even when `reasoning_content` is present;
- an Ollama `done_reason=length` can be surfaced as OpenAI-style `finish_reason=stop`.

Package-owned direct callers that require a hard Ollama generation cap use native nested
`options.num_predict`. Separately, the package-owned Advanced Open WebUI record stores
`params.max_tokens=6144`; the exact 1.4 device campaign captured the supported internal Open WebUI path forwarding that setting to Ollama as `options.num_predict=6144`, with no root-level Ollama `max_tokens`. Later releases treat this as a bounded regression observation when the Open WebUI/Ollama request path changes rather than as an unresolved 4096→6144 migration. The raw outbound capture is not retained in this source tree. The external
OpenAI-style client field above remains outside the advertised product contract. Do not infer absence
of reasoning or truncation from the adapter metadata fields alone.
`/openai/responses` workspace aliases likewise remain outside the qualified product path unless they are
explicitly adopted and tested.

Open WebUI 0.12 also adds several network/tool surfaces that are outside the appliance contract. The package explicitly keeps direct integrations, external tool servers, Tool Search, channels/encrypted channels, Apps, subagents, realtime voice, web search and Google Drive/OneDrive integrations disabled at bootstrap and persisted where supported. Skills are not enabled/adopted by this release; in 0.12.5 Skills remain outside the appliance contract; the upstream optional lazy-loading feature does not change that package policy.

## Choosing an Office role

Open WebUI should present the curated Office presets as the normal user-facing surface.
Raw `prod-*`/`exp-*` implementations stay useful for comparison, but users should not
need to understand quantization names or runtime lanes for ordinary work.

- **Standard**: routine drafting, rewriting, summarization and questions.
- **Documents**: answers grounded in reviewed local Knowledge/RAG.
- **Translation DE → FR / FR → DE**: explicit direction-controlled translation with
  fail-closed semantic delivery checks.
- **General / Higher Quality (Advanced)**: Qwen reasoning role for harder tasks; current
  reliability-tail review is still open, so prefer Standard when extra reasoning is not needed.
- **Advanced Structured**: same Qwen base with a separate non-thinking policy for concise,
  predictable structured output.
- **Deep Reasoning**: highest-cost reasoning path; use only when its latency/memory cost is justified.

## Package model presets

The browser accepts up to five files across a chat. See [upload limits](RAG.md#upload-resource-limits)
for older chats and the smaller Deep context. The Office presets request
`num_keep=1024` for Documents and `512` for the other six roles through
`params.custom_params`. This retains a longer prefix under truncation.
It does not enlarge the context or preserve all evidence.

Standard, Documents and both Translation roles omit `think`. The provider may
generate reasoning and consume part of the output budget. Verbose status shows
`think=omitted (provider default)` for these roles. Translation retains its
2,048-token limit and completion checks. Retrieval context remains per request
with `RETRIEVAL_SYSTEM_CONTEXT=false`.

`bc250 advanced openwebui` imports package-owned workspace presets:

| Preset | Base model | State |
|---|---|---|
| Office – Standard | `prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl` | active |
| Office – Documents | `prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl` | active |
| Office – Translation DE → FR | `prod-translate-gemma4-sub-e4b-17s-q4-k-xl` | active |
| Office – Translation FR → DE | `prod-translate-gemma4-sub-e4b-17s-q4-k-xl` | active |
| Office – General / Higher Quality | `prod-qwen35-9b-unsloth-q6-k` | active |
| Office – Advanced Structured | `prod-qwen35-9b-unsloth-q6-k` | active |
| Office – Deep Reasoning | `prod-gpt-oss20b-ggml-org-mxfp4` | active |

For the current 16 GiB profile, **Office – Documents** is the production RAG/document role.
The September 2026 product-path campaign found both Documents/Gemma E4B and Advanced/Qwen 9B
functionally strong in short sessions, but only Gemma retained comfortable memory headroom during
continuous residency. Keep Advanced as an optional heavier general-office role rather than treating
it as an equivalent long-lived RAG default. The current Advanced control keeps `think=true`
and the existing 0.7/0.8/top-k-20 sampler with request-level `presence_penalty=1.5`; two earlier
DEVICE intervention batches passed 14/14, but interim repeated DEVICE testing later reproduced a
broader reasoning-tail/latency family. Keep that policy as the comparison control while the long
reliability soak is reviewed rather than treating the intervention as fully closed. Advanced
Structured remains a distinct `think=false`, `presence_penalty=0.0` contract and has not shown the
same tail family. The former Office - Generalist (community Nemotron) became an experiment in
`0.20.0-7` (DEC-059) and is visible during development.

The two Translate-Gemma roles retain the Stage-2E direction prompt in
`openwebui/prompts/translation-explicit-direction-v1.txt`, greedy generation
and `max_tokens=2048`. Each request keeps system instructions and the latest
pasted text. File uploads, file preload, tools and response streaming are off.
For long documents use sections of at most 4,500 characters and 6,000 UTF-8
bytes. These are conservative input limits, not a token guarantee.

The `bc250_translation_direction` outlet requires `finish_reason=stop` and
withholds empty, contradictory or budget-exhausted responses. It checks
modality, dates, times, numeric values, identifiers, added amounts and
unambiguous named currency associations. Currency checks distinguish
millions and billions, including `CHF 2 Mio.` and `2 millions de francs`.
The filter compares the order and polarity of recognized duties, permissions,
prohibitions and recommendations. It accepts equivalent expressions such as
`ist zu bezahlen` and `doit être payé`. If a check fails, the outlet withholds
the translation in both `content` and the rendered `output` message. It logs
the error class without document text. The checks are heuristic. Review
obligations and exceptions against the original before relying on a translation.
FR→DE converts ß/ẞ to ss/SS after the checks.
The raw HTTP completion can precede this step. Package qualification follows
`/api/chat/completions` with `/api/chat/completed` and compares both fields.

`bc250 install` now ensures the base model behind every active package-owned Open WebUI
role before applying desired state, including the production Translate-Gemma role. Manual
model installation is therefore needed only for experiments/rollback paths or deliberate
operator changes.

To inspect the live verified contract, an explicit protected token file still overrides the package default:

```bash
sudo bc250 advanced openwebui status --verbose
```

The package may store a verified administrator maintenance API key at
`/var/lib/bc250-llm-server/secrets/openwebui-admin.key` inside a root-owned `0700` secrets directory;
the key file is root-owned `0600`. `bc250 advanced openwebui`, `bc250 verify` and `bc250 advanced revalidate` use this
default automatically when no explicit token file is supplied. Existing keys are never silently overwritten,
and token contents must not be printed or collected in support/revalidation evidence.

The former LFM comparison translator is retired from active discovery and no longer has an Open WebUI
preset. Its source Modelfile remains only in the retired source set as historical comparison evidence.

General / Higher Quality retains reasoning and the 6144-token ceiling.
Structured uses the same base with thinking off, no presence penalty and
separate instructions for schema fidelity and missing values. Both Office
presets replace empty, truncated or budget-exhausted replies with a bilingual
retry notice when the outlet runs. No automatic retry is issued.

For other strict structured workflows, use explicit request parameters rather than a global model change:

- Standard: exact JSON schema as `params.format` plus request `temperature=0.0`; do not override `think`.
  The final focused campaign produced 200/200 strict exact outputs with this policy.
- Documents: exact JSON schema as `params.format` plus request `temperature=0.0`; leave the model's thinking policy otherwise unchanged.
  The focused campaign produced 25/25 strict outputs and no larger confirmation is required for this release.
- Advanced Structured: use the explicit preset above; a schema may additionally be supplied as `params.format` when
  the caller has one.
- Deep: leave production behavior unchanged.

Do not infer structured intent by matching prompt text such as `return JSON`, and do not disable reasoning globally.

Office Deep requests `think=medium`. Both Deep entries use `keep_alive=2m`.
Before evicting models, Deep checks read access and the extracted text of up to
three files with a combined limit of 30,000 characters. For stored files, Deep
discards any browser-supplied copy so Open WebUI reads the stored text by ID.
Temporary chats supply text directly. The same file and character limits apply.
Readable attachments within the limit enter full-text mode automatically.
The browser's full-text switch cannot override the limit. Missing or empty
extractions and larger inputs are refused. Use Documents for indexed retrieval
or paste short extracts. The character limit cannot guarantee that a long
conversation fits the 16K context. Lane eviction runs in a worker thread.
The guard checks both Deep entries before eviction. No request is automatically forwarded. Before either the curated Deep role or the raw
GPT-OSS implementation is admitted, the `bc250_deep_residency` filter inspects the dedicated embedding
and task Ollama lanes through `host.containers.internal`, unloads any resident model through its model API,
and verifies `/api/ps` is empty. Ollama finishes a running title, tag or search request before it unloads the
model, so the filter polls for up to 20 seconds per lane after requesting unload. If that absence cannot be established, the Deep request is
failed/deferred and the message asks the user to send it again.
This is a narrow pre-Deep residency rule, not a generic scheduler; services are not restarted. Standard and
Advanced keep their existing residency behavior. The GPT-OSS Modelfile also carries an accuracy-first factual
fallback: when reliable recall is insufficient, it should return fewer items and state uncertainty instead of
filling a requested list with plausible names or placeholders. Exact-device acceptance must verify Deep reuse
inside the two-minute window, idle unload, task/embedding cold reload and UMA headroom.

## Task baseline

The API helper selects:

```text
task-lfm25-1.2b-instruct-liquidai-q6-k:latest
```

and keeps title/tag generation on while follow-up, autocomplete, search-query and
retrieval-query generation remain off. `SYSTEM_MODEL_PARAMS` stays `{}` so Open
WebUI controls unspecified sampling behavior. The helper reads the full 0.14.3
system model configuration and updates only the reviewed fields. Those
reviewed fields now include package-owned title, tag and retrieval-query prompt
templates so live Open WebUI and direct task qualification share one prompt policy. The
0.11.3-0.3 tag prompt keeps broad themes and specific subtopics in one `tags` array and
requires exactly one raw JSON object with no second object, prose or Markdown; the task
model and 128-token tag budget are unchanged.

## RAG baseline

The dedicated embedding lane uses Jina on `11437`, a 10-minute Ollama keepalive,
batch size 1 and asynchronous embedding disabled. The reviewed retrieval baseline
remains token splitting, 1500-token chunks, 200-token overlap, Markdown-header
splitting, **Top K 6**, hybrid search off and Tika extraction. Open WebUI is explicitly
set to `TIKA_SERVER_VERSION=4` so it uses the Tika 4 API; smoke-test representative
office/PDF extraction after this major Tika refresh. Exact-device testing with genuine LibreOffice-authored DOCX files confirms that Tika 4 serializes real Word bullets as middle-dot-prefixed lines (`· item`) while preserving heading structure, table Markdown, list ordering and list/table facts through Open WebUI extraction and Documents retrieval. Treat this as a Tika 4 Markdown serialization characteristic; no package-side list-marker rewrite is applied.

Dedicated repeated title/tag testing (single-model and Advanced+Deep chats) also persisted titles and tags reliably with task-lane activity and clean cleanup. The earlier isolated missing-tags event is closed unless reproduced by a future release; task-lane topology and title/tag configuration remain unchanged.

`RETRIEVAL_SYSTEM_CONTEXT=false` remains the packaged default pending promotion evidence
from repeated-turn RAG acceptance on the real appliance. Likewise keep
`CHUNK_MIN_SIZE_TARGET=0` and embedding batch size 1 until measured on the real
corpus.

Open WebUI enforces **128 MiB per file**. nginx has a larger **256 MiB reverse-proxy ceiling** so multipart/request overhead does not make nginx the accidental
application limit.

See [`RAG.md`](RAG.md) for ingestion and retrieval acceptance testing. Explicit
setting comparisons use `bc250 advanced benchmark owui-embedding-batch`,
`bc250 advanced benchmark owui-chunk-min` and the root-only
`bc250 advanced benchmark owui-system-context`; routine revalidation tests only the packaged
values and does not choose among candidates.

## Local/offline application baseline

The Quadlet keeps authentication enabled and supplies conservative bootstrap
defaults. The persisted settings cover OpenAI, Tether, tasks, video generation,
programmatic tool calling, code execution, memory and community sharing.
Open WebUI migrated Arena configurations to routers. BC-250 leaves operator
routers alone and no longer writes an Arena setting.

The Quadlet additionally sets:

```text
OFFLINE_MODE=true
HF_HUB_OFFLINE=1
EMBEDDING_MODEL_AUTO_UPDATE=false
RERANKING_MODEL_AUTO_UPDATE=false
WHISPER_MODEL_AUTO_UPDATE=false
```

This reduces application-initiated outbound activity. It is **not** an air-gap
or firewall boundary. nginx/firewalld remain the network security boundary, and
the unauthenticated Ollama listeners must remain inaccessible from untrusted
networks.

## Persistent settings and upgrades

Open WebUI persists many settings in its database. The packaged JSON plus the
supported API setup/drift workflow are therefore authoritative for package-owned
application state; the Quadlet is limited to process bootstrap/runtime controls.
The package provides two distinct backup classes. Scheduled `bc250 maintenance` config and
identity/user backups remain scoped recovery artifacts and are not complete RAG backups. For an
Open WebUI version migration with an existing database—including the 0.14.3 chat-history migration—RPM `%pre` records structured previous-version provenance before stopping the old runtime. A version observed from the live API is `proven`; a previously preserved proven runtime capture remains proven across an interrupted package transaction; the still-installed old RPM `runtime.env` is only an `old-package-hint`. An unproven package hint is useful for diagnostics but can never prove that the persistent database successfully crossed that runtime-version boundary, and equality between such a hint and the new target never suppresses the conservative rollback snapshot. Legacy plain 1.13 captures are also treated as unproven because their original evidence source is ambiguous. RPM `%pre` then unconditionally requests `open-webui.service` stop, proves `ActiveState=inactive`, and removes its boot-enablement drop-in before the new Quadlet payload can become restart-eligible. The guided installer names a versioned snapshot only from proven evidence; otherwise it uses `unknown` and reports the hint separately. The capture is removed only after the rollback archive and checksum have been verified. The guided installer then creates a stopped-state, SQLite-integrity-checked archive of the complete
`/var/lib/open-webui` persistent tree, validates archive members, writes a SHA-256 sidecar and only
then allows the newly pinned image to start. That rollback snapshot is migration safety, not a
replacement for the normal retention policy. The archive preserves numeric ownership, ACLs and
xattrs; the supported restore sequence is documented in [`OPERATIONS.md`](OPERATIONS.md).

For a later Open WebUI update, smoke-test normal chat, title/tag tasks, document
upload/extraction, embedding/retrieval, the seven active package presets and an
authenticated `bc250 advanced openwebui status` before changing the pin.

## Deferred candidates

Keep these as explicit benchmark candidates, not packaged defaults:

- `RETRIEVAL_SYSTEM_CONTEXT=true` repeated-turn quality/cache A/B;
- larger embedding batches;
- nonzero `CHUNK_MIN_SIZE_TARGET`;
- any additional Open WebUI tools/subagent fan-out that would increase model
  concurrency or memory pressure.

### Disabled features on Open WebUI 0.14.3

The container disables Automations, Calendar, Canvas and Artifacts. Authenticated
setup also sets `automations.enable`, `calendar.enable`, `canvas.enable` and
`artifacts.enable` to false because saved settings can override startup defaults.
After setup, check `sudo bc250 advanced openwebui status --verbose` for drift.
Keep persistent configuration enabled to preserve operator-owned settings.

### Two private, opt-in DE/FR Documents/RAG testing choices (0.20.0-6)

`examples/openwebui/de-fr-rag-testing-recipes.json` and its README are included
in the RPM share examples, **not** in package-managed `models.json`. The two
recipes define administrator-private `BC250 TEST - Documents DE` and
`BC250 TEST - Documents FR` presets using the existing Gemma E4B base without
additional weights. They require two distinct operator-owned, private DE/FR
Knowledge collections and a deliberate Workspace → Models GUI binding. No
collection IDs, file IDs, corpus files, prompts or answers from DEVICE tests
are packaged. The production Documents/RAG role is unchanged.

A stored model `meta.knowledge` value alone did **not** enforce effective live
chat scope on the previous runtime; remove/re-attach the one intended
collection through the model editor and confirm the actual tool calls from a
fresh chat. Verify DE and FR independently, including final answer language
and real citations. This remains testing-only, not a quality promotion.

**Translation attachment contract (C3).** Translation accepts pasted text only.
DEVICE testing on `0.20.0-5` (Open WebUI 0.12.5) and `0.20.0-6` (0.13.3) showed
that an API request carrying `messages[].files` is answered instead of refused,
while top-level `files`/`sources` and browser attachments are refused with the
BC-250 message. Root cause (upstream Open WebUI 0.13.3 source): before any filter
inlet runs, `process_chat_payload()` → `process_messages_with_output()` removes
`files` from every message. On that API path the reference is **discarded and
never reaches the model**; only the pasted text is translated. The inlet therefore
also refuses the two surfaces that do survive normalization: request
`__metadata__["files"]` and an `<attached_files>` block that Open WebUI replays at
the start of user text for saved chats with built-in tools (the translation roles
disable `builtin_tools`, so this is defence in depth). A per-message API
attachment is a documented, non-leaking limitation: it is ignored rather than
refused. Do not hot-patch the container to change this.

**Stopped translations (D7).** The candidate disables streaming on both
translation presets. A cancellation that bypasses the outlet cannot be checked.
Discard any interrupted response. Historical observation follows.

When a user presses Stop, Open WebUI 0.13.3 saves
the partial stream as finished and skips filter outlets, so the BC-250 integrity
check cannot run and no "incomplete" marker is shown. A stopped translation is
partial by definition and unchecked; regenerate it before use. This is a known
upstream limitation, not a filter defect.
