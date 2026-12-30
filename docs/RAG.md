# Managed office documents and RAG

> **2026-11-09 `0.20.0-6` (DEVICE-accepted 2026-11-10):** Open WebUI 0.13.3 is pinned, including the fix for escaped-punctuation Knowledge searches (`Art\. 40`), without changing K6/1500/200/Jina. DEVICE acceptance needs effective chat-level Knowledge scoping and direct/automatic DE/FR lookup checks; upstream fix presence is not a RAG-quality PASS.


This guide covers the appliance's **local, privacy-oriented managed document workflow** and the RAG
(retrieval-augmented generation) path that makes reviewed office documents searchable in Open WebUI.
For the current managed corpus, German sources are authoritative, French documents are reviewed
translations, and users may query in German, French or English by selecting the appropriate managed Knowledge lane. The workflow uses the package's existing Open WebUI
and Tika services, the main answer lane on `11434`, and the dedicated embedding lane on `11437`. The current package uses Apache Tika 4.3.0-full for Open WebUI document extraction and tells
Open WebUI to use its Tika-4 API contract. Prior device testing with genuine LibreOffice DOCX files confirms that Tika 4 emits real Word bullets as `· item` rather than canonical Markdown `- item`; heading structure, table Markdown, list text/order and retrieved bullet/table facts remain intact, so the package intentionally does not rewrite those markers. It adds no separate vector service or
RAG daemon; document synchronization remains an explicit operator action.

For the Open WebUI 0.14.3 candidate/Tika 4 combination (retained from the 0.12.5 baseline), BC-250 includes a narrow runtime guard for
semantically empty extraction: a Tika HTTP-success response with missing/blank `tk:content` or the literal
`<No text content found>` placeholder is converted into an ingestion failure instead of being stored and
indexed as document text. The user-facing reason states that no usable text was found and notes that the
file may be empty, corrupted, image-only or unsupported. Recoverable malformed documents remain valid when
Tika returns real extracted content. An image-only file is not called corrupt; it is reported as having no
usable extracted text unless OCR is deliberately used through the separate OCR workflow. Revalidate this
compatibility guard whenever the Open WebUI or Tika extraction contract changes.

Open WebUI's duplicate-content protection is an expected Knowledge policy, not an extraction failure. For
the pinned 0.14.3 candidate backend BC-250 intends to present it as: `Duplicate document content — this content is already present
in the knowledge collection.` The original indexed document remains the authoritative copy; regression
harnesses treat this condition as an expected duplicate rejection and should retain the failed upload ID
where possible so cleanup/orphan behavior can be checked separately.

Since 4.2.0, Apache Tika treats request-supplied configuration as untrusted by default and keeps
per-request configuration disabled unless the operator opts in. BC-250 does not opt in: Tika remains
unpublished on the host, attached only to the private container network, capability-dropped and
reachable by the Open WebUI container. The package uses `/tika` and `/version`, not the changed
`/unpack` default. It also keeps the stock Tika server configuration instead of duplicating upstream
server limits in a package-owned JSON file; Open WebUI's 128 MiB upload policy is already materially
stricter than Tika's server request-size default. Add a custom Tika server configuration only if
DEVICE evidence identifies a concrete resource or endpoint problem.

Tika 4.3 changes Markdown formatting of math and table-cell line breaks.
Check content, list order and table facts when comparing extractions across
versions. Existing Knowledge collections are not automatically reindexed.

There are two intentionally separate document paths. The **managed curated corpus** accepts text-native
PDF and DOCX input: source → local extraction/agent normalization → human review → active Markdown →
Open WebUI Knowledge. Both formats use the same provenance, review, validation, activation and revision
contract. Other supported office formats such as XLSX/PPTX remain available through Open WebUI/Tika for
ad-hoc use; importing a DOCX directly in Open WebUI is likewise an ad-hoc path and does not make it part of
the managed corpus.

**Never put confidential documents in this repository.** Keep authoritative
source files under `/srv/bc250-documents/`, Open WebUI-managed copies under
`/var/lib/open-webui/`, and recoverable copies on encrypted operator-controlled
backups. The package contains only blank managed-document templates under
`/usr/share/bc250-llm-server/examples/document/`.

For the office/RAG quality campaign, the prepared public testing PDFs follow an even stricter benchmark boundary: they remain in an operator-supplied external directory and are never copied into Source0, RPM payloads, package fixtures, release ZIPs or git history. The package ships only the corpus schema, a synthetic manifest example, campaign tooling and evidence formats. A corpus manifest records path-safe logical ID, relative filename, SHA-256, size, language/document type, extraction gold and question/evidence annotations. Logical document/question IDs are deliberately filename-safe because benchmark evidence is written under those IDs.

The campaign separates the path deliberately:

```text
external PDF -> Tika extraction quality -> gold evidence/questions
             -> actual product retrieval ranking -> retrieval-only scoring
             -> frozen ranked evidence -> answer-model comparison
```

The retrieval scorer does not recreate Open WebUI chunking. It consumes ranked chunks exported from the product path, so changes to `CHUNK_SIZE`, overlap, Top-K, embedding model or dense/hybrid mode are evaluated only after a clean reindex under one named arm. Step-6 gold annotations are first checked against the exact Tika extraction evidence so retrieval is not scored against passages that the product never extracted. Supported questions contribute Recall/MRR; deliberately unsupported questions are kept for later grounding checks but do not lower retrieval recall simply because no supporting passage exists. Retrieval arms are compared descriptively; Step 9 requires an explicit selection note and freezes the selected arm plus exact manifest/arm/ranking hashes before fixed-evidence model comparison. The earlier K4 arm remains a historical comparison control. The **0.20.0-5 SOURCE** Documents/RAG default is Jina v5, dense, 1500/200 and **Top-K 6** (the currently accepted 0.20.0-3 RPM still uses K4); its measurement is from the direct Open WebUI/Tika path, not yet from the separately normalized managed corpus.

## 1. Back up Open WebUI before knowledge synchronization

If the instance already contains useful data, take a stopped full snapshot. The
normal configuration backup is not a complete Open WebUI knowledge/data backup.

```bash
sudo systemctl stop open-webui.service
sudo tar --xattrs --acls --numeric-owner \
  -C /var/lib \
  -czf /PATH/ON/ENCRYPTED-STORAGE/open-webui-pre-rag-$(date +%F).tar.gz \
  open-webui
sudo systemctl start open-webui.service
```

## 2. Install answer and embedding models

For the current pre-v1 package, Jina v5 remains the default because it is
already the package's retrieval recommendation:

```bash
sudo bc250 model apply production prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl
sudo bc250 model apply embedding embed-jina-v5-small-retrieval-q4-k-m
bc250 model list
```

The packaged Jina Q4_K_M file is the upstream refresh that includes
`pooling_type` GGUF metadata used by current Ollama to identify embedding models.
If an existing test index was built with the older package GGUF, refresh the model with `sudo bc250 model refresh embedding embed-jina-v5-small-retrieval-q4-k-m` and **reindex** that Jina-backed Knowledge data.

Jina v5 uses `CC-BY-NC-4.0`. If the deployment later needs unrestricted
commercial use, select the packaged Apache-2.0 Qwen alternative instead:

```bash
sudo bc250 model apply embedding embed-qwen3-0.6b-q8-0
```

Do not mix embedding models or prefix schemes inside one existing index. Changing
the embedding model, embedding prefixes or chunking requires **reindexing** the
affected Knowledge documents. Changing the extraction engine or fixing source
extraction requires **re-uploading/re-syncing the source content**, because a
reindex works from text Open WebUI already extracted. Standalone chat attachments
likewise need re-uploading when their extracted text must change.

### Embedding prefixes

The package-owned Open WebUI desired state matches Jina:

```text
Query prefix:   "Query: "
Content prefix: "Document: "
```

The previously accepted Open WebUI 0.12.5 persisted these fields through the retrieval API; 0.14.3 needs a DEVICE read-back. BC-250 converges them explicitly so an upgraded database cannot silently retain a prefix scheme that no longer matches the package embedding model. The same values remain in the Quadlet as conservative fresh-database bootstrap defaults.

For Qwen3 Embedding, use an English query instruction and leave the content
prefix empty:

```text
Query prefix: Instruct: Retrieve relevant passages from German, French, and English office documents that answer the query.
Query: [user query]
Content prefix: [empty]
```

Qwen recommends a task-specific instruction on the query side for retrieval,
particularly in multilingual use.

To inspect embedding dimensionality without involving Open WebUI:

```bash
curl -fsS http://127.0.0.1:11437/api/embed \
  -H 'Content-Type: application/json' \
  -d '{
    "model":"embed-jina-v5-small-retrieval-q4-k-m",
    "input":"Query: Welche Kündigungsfrist gilt?"
  }' | jq '.embeddings[0] | length'
```

Both packaged embedding models use up to 1024 dimensions. This request loads the
embedding model, so it is a deliberate operator test rather than part of
`bc250 verify`.

Use `bc250 advanced benchmark embeddings` to compare the packaged models on the same
DE/FR/EN retrieval fixture. It reports Recall@1/@3, MRR, cross-language retrieval
and throughput and rejects inconsistent embedding dimensions; do not select an embedding model on tok/s alone.

## 3. Fresh-install Open WebUI baseline

The reviewed Open WebUI **desired-state configuration**, applied by `sudo bc250 advanced openwebui apply` and the installer, sets the current BC-250 profile. The Quadlet supplies transport/bootstrap settings, not the effective retrieval policy:

| Setting | Moderate standard | Conservative alternative |
|---|---:|---:|
| Extraction engine | Tika | Tika |
| Embedding engine | Ollama | Ollama |
| RAG Ollama URL | `http://host.containers.internal:11437` | same |
| Embedding model | `embed-jina-v5-small-retrieval-q4-k-m` | same |
| Text splitter | Token | Token |
| Markdown header splitting | On | On |
| Chunk min-size target | `0` (disabled) | `0` |
| Chunk size | `1500` | `1000` |
| Chunk overlap | `200` | `100` |
| Top K | `6` | `5` |
| Relevance threshold | `0` | `0` |
| Hybrid search | Off initially | Off initially |
| Embedding batch size | `1` | `1` |
| Embedding save buffer | `1000` chunks | `1000` chunks |
| Async embedding | Off | Off |
| Concurrent embedding requests | `1` | `1` |
| RAG system-context injection | Off | Off |
| Retrieval-query generation | Off for baseline | Off for baseline |
| Reranker | None | None |

The **moderate** 1500/200/Top-K-6 profile is the package standard for the 32K
document model: it gives each retrieval hit more surrounding office-document
context while keeping the injected context well below the model window. The
**conservative** 1000/100/Top-K-5 profile is useful when testing a larger model,
long chat history, tighter memory headroom or a retrieval problem where smaller
chunks are desirable. These are starting points to measure, not fixed quality
claims.

Open WebUI persists many Admin settings in `webui.db`. The installer therefore
offers `bc250 advanced openwebui init`, which applies the reviewed package-owned
provider/task/RAG state through supported APIs. The Quadlet remains the safe
bootstrap baseline. Package-owned retrieval settings, including TOP_K, are **re-converged** by later `apply`/install; administrative UI edits are drift unless placed in a deliberately selected supported alternate desired-state policy.

The fresh-install `RAG_TEMPLATE` is intentionally source-grounded: if the retrieved
context does not support the requested fact, it asks the answer model to state that
evidence is insufficient instead of silently falling back to general model
knowledge. Existing database settings can override this template as well.
Keep retrieval-query generation off for the first measured baseline so the user
query reaches retrieval unchanged. Test task-model query rewriting only after the
embedding/chunking baseline is recorded. Do not add a reranker until vector-only
and hybrid-without-reranker results have been measured.

### Measured tuning candidates, not fresh-install defaults

Open WebUI 0.12.5 introduced settings retained in the 0.14.3 candidate that are relevant to this appliance but
remain conservative in the packaged Quadlet:

- `RETRIEVAL_SYSTEM_CONTEXT=false`: enabling it moves retrieved context to a stable
  system-message position and can improve Ollama prefix/KV-cache reuse on follow-up
  questions. Test answer grounding as well as latency before enabling it.
- `CHUNK_MIN_SIZE_TARGET=0`: with Markdown header splitting enabled, a non-zero
  target can merge tiny sections into more coherent chunks. Test `750` and `1000`
  against the package retrieval fixture before reindexing real knowledge bases.
- `RAG_EMBEDDING_BATCH_SIZE=1`: Ollama accepts batched embedding inputs, but larger
  batches can increase memory pressure. Compare `1`, `4`, `8` and `16` on the real
  BC-250 before changing the default.
- `EMBEDDING_BUFFER_SIZE=1000`: The Open WebUI 0.12.5 baseline saves very large document embeddings in bounded 1000-chunk buffers. This is separate from the request batch size; keep the upstream 1000-chunk default explicit unless real BC-250 ingestion evidence justifies a different memory/throughput tradeoff.

Changing chunking or the embedding model requires reindexing affected Knowledge
documents. `RETRIEVAL_SYSTEM_CONTEXT` changes prompt placement rather than stored
embeddings, so it should be tested with a repeated multi-turn RAG conversation.
The package deliberately does not auto-tune these settings.

Use the local quality lanes before and after a tuning experiment:

```bash
bc250 advanced benchmark embeddings
bc250 advanced benchmark rag-quality
bc250 advanced benchmark rag-quality --think true
bc250 advanced benchmark rag-quality --think false
bc250 advanced benchmark generation --profile compare \
  prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl
bc250 advanced benchmark owui-rag OWUI_RAG_MODEL \
  --token-file /var/lib/bc250-llm-server/secrets/openwebui-admin.key
sudo bc250 advanced benchmark owui-embedding-batch --token-file /var/lib/bc250-llm-server/secrets/openwebui-admin.key
sudo bc250 advanced benchmark owui-chunk-min OWUI_RAG_MODEL --token-file /var/lib/bc250-llm-server/secrets/openwebui-admin.key
sudo bc250 advanced benchmark owui-system-context OWUI_RAG_MODEL \
  --token-file /var/lib/bc250-llm-server/secrets/openwebui-admin.key
```

The Open WebUI tuning commands are explicit experiments and restore the observed
package-owned setting before returning. `owui-system-context` performs the repeated
multi-turn comparison through Open WebUI because standalone Ollama generation cannot
reproduce Open WebUI's message placement.

`owui-rag` is the non-tuning product-path qualification. Prefer an exact active Open WebUI
preset such as `bc250-office-documents`. A raw Ollama base-model ID is also accepted when it
maps to exactly one active preset; ambiguous or unknown mappings fail before temporary
Knowledge/upload state is created. The benchmark keeps only a sanitized preset-to-base-model
mapping in its metadata and waits for real Open WebUI HTTP readiness before beginning.

`rag-quality` keeps retrieval, factual/abstention acceptance, output language and citation
as separate checks. The evaluator uses boundary-aware deterministic matching rather than
naïve substrings or an LLM judge; fixtures can enumerate semantic alternatives and numeric
equivalence explicitly. Grouped citations are parsed by member source identity, and the known
`INV-YYYY-NNNN` / `Invoice YYYY-NNNN` office identifier forms compare semantically. A clean
hidden-reasoning output-budget exhaustion with no visible answer is `INCOMPLETE`/retry when no
independent retrieval or semantic defect exists; repetition remains a quality failure. Short
numeric/identifier answers may be recorded as `language_measurable=false` /
`language_not_measurable=true` without becoming a language failure. Its canonical summary also
checks the exact expected case set so missing, duplicate or unexpected rows are structural
failures rather than misleading quality results.

### Current production RAG answer-model decision

The completed 2026-09-19 BC-250 campaign keeps **Office – Documents**
(`bc250-office-documents`) with `prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl` as the production
document/RAG answer role for the current 16 GiB profile. This is primarily a sustained-residency
resource decision, not an answer-quality rejection of Qwen 9B.

| Evidence | Gemma E4B | Qwen 9B | Qwen3.8 27B IQ3_XXS (16K partial) |
|---|---:|---:|---:|
| Broad/direct RAG overall | 94/96 | 93/96 | 5/5 before resource abort; not comparable to full corpus |
| Fact / citation | 95/96 / 95/96 | 95/96 / 94/96 | 5/5 cited cases only |
| Authenticated Open WebUI short path | 36/36 pass | 36/36 pass | not qualified |
| Long-residency result | 42/42 pass | safety-aborted during third subrun | safety-aborted during sustained RAG |
| Minimum / near-abort MemAvailable | ~2766 MiB | ~338 / ~426 MiB | ~280 MiB before abort |
| Production status | document/RAG default | separate higher-quality office role | experimental only; 16K rejected |

Gemma's continuous arm completed 14 subruns / 42 turns without unload, with roughly 15 MiB swap
growth and no safety or residency failure. Qwen produced correct answers/citations before abort but
reproduced the earlier sustained-memory-pressure behavior on the actual Open WebUI product path.
The Qwen preset remains useful for its separate higher-quality general-office role; it should not
silently replace Gemma as the long-lived document/RAG default on this memory profile.

The long-residency campaign used a 512 MiB MemAvailable safety-abort threshold; that campaign margin
is not the whole-appliance hard floor. The later Qwen3.8 27B IQ3_XXS 16K experiment passed its first
five cited RAG cases but then hit the sustained-memory safety gate, so 16K is rejected on this 16 GiB
profile. The same verified model/GGUF identity is bounded to 8K for explicit experimentation only and
is not a production RAG candidate. The corrected deterministic rescoring above supersedes the earlier
approximate/manual-adjudication summary; full measurements and provenance remain in
`development/model-runs/2026-09-20-rag-qualification-conclusion.md`.

## 4. Authoritative corpus lifecycle and language policy

The package owns a simple filesystem lifecycle below `/srv/bc250-documents`; Open WebUI remains a
derived index, not the source of truth:

```text
/srv/bc250-documents/
├── public/
│   └── COLLECTION/
│       ├── inbox/{german,french,bilingual}/
│       ├── sources/
│       ├── working/
│       ├── active/
│       └── superseded/
└── confidential/
    └── COLLECTION/
        ├── inbox/{german,french,bilingual}/
        ├── sources/
        ├── working/
        ├── active/
        └── superseded/
```

`bc250 document init` creates the collection. Public-source collections default to mode `0750`;
confidential collections default to root-private mode `0700`. `sources/` contains immutable
authoritative inputs, `working/` contains drafts needing review, `active/` contains the only Markdown
eligible for ingestion, and `superseded/` retains previous revisions for audit. Never index both a
source PDF and its normalized Markdown.

For the managed corpus, German is the sole authoritative source language for now. French documents
are translations of an identified German revision. The importer creates separate knowledge bases so
parallel DE/FR chunks do not consume the same Top-K slots:

```text
[PUBLIC] COLLECTION — Originals
[PUBLIC] COLLECTION — Français
[CONFIDENTIAL] COLLECTION — Originals
[CONFIDENTIAL] COLLECTION — Français
```

There is deliberately no automatic query-language router. Attach/select **Originals** for German and
English queries and **Français** for French queries. If source and translation conflict, verify against
the authoritative German source.

## 5. Batch preparation with a mandatory human gate

The supported first-pass workflow is one local command, not a separate conversion framework:

```bash
sudo bc250 document init public municipal-regulations
# copy PDF or DOCX sources into the appropriate inbox lane
sudo bc250 document prepare-batch public municipal-regulations --dry-run
# Prerequisite: the optional local Agent model must already be installed:
sudo bc250 model apply agentic agentic-ornith15-9b-ornith-q5-k-m
sudo bc250 document prepare-batch public municipal-regulations
sudo bc250 document review public municipal-regulations
sudo bc250 document validate public municipal-regulations --include-working
sudo bc250 document activate public municipal-regulations --all-ready
```

`prepare-batch` extracts PDF text locally with `pdfinfo`/`pdftotext` and reads DOCX OOXML locally with the
Python standard library, then uses the exclusive local agent lane on `127.0.0.1:11436` for conservative
normalization. If the agent lane is inactive it enters agent mode for the batch and restores normal topology
afterwards. The normalization model is an **optional Agent add-on**, not part of the baseline install;
install/verify its registration before beginning document preparation. Its coding-Agent profile is
not independent evidence that normalization of legal material is semantically correct; the mandatory
human review remains the acceptance gate.
The agent call uses Ollama `/api/chat` with native thinking kept separate from final `message.content`; truncated, empty, fenced or literal reasoning-contaminated final output is rejected before a draft is written. Fidelity checks run only against that validated final Markdown.
No external OCR, conversion, translation or hosted document API is used. Automation writes **only** to
`working/`; it never promotes generated text directly into `active/`.

Inbox semantics:

- `german/`: produce a `de-CH` authoritative draft.
- `french/`: produce a `fr-CH` translation draft and pair it during review.
- `bilingual/`: produce separate DE and FR drafts sharing the source; do not index mixed-language output.

The local transformation prompt preserves complete substantive wording, original legal numbering, dates,
amounts and identifiers while removing extraction/layout noise. Unique codes, markers and alphanumeric labels
must not be discarded as layout noise unless repeated decorative/page-furniture behavior is clear. Scanned PDFs
with little selectable text are reported as `DEFERRED — OCR required`. Larger text-native sources are split at
bounded paragraph/line boundaries and normalized sequentially; if a thinking-capable Agent exhausts its output
budget, that chunk is retried once without extended thinking. If the retry is still incomplete, the source stays
in `inbox/` and no partial managed draft is published. Genuine processing failures remain `ERROR`. A batch with
deferred or failed inputs exits nonzero, and failure to restore normal Ollama topology also makes the command
fail with a recovery instruction.

`prepare-batch` also persists its automated fidelity result in each new draft as
`bc250_fidelity_status` plus `bc250_fidelity_note`. `pass` means the conservative
critical-token check found no missing, added or changed occurrences; `not-scored` means that check had
no useful tokens to score; `review` means the operator must visually compare the source
and explicitly acknowledge the warning during `bc250 document review` before activation.
Existing documents without these package metadata fields remain valid.

The review step shows source/draft paths, source SHA/provenance status, title, stable `document_family`,
language/authority, exact revision identity, effective date/edition, currentness, DE/FR linkage, persisted
fidelity state and a normalized-content preview before asking for edits. Use `--full-body` to display the complete
draft during review; `--metadata-only` deliberately suppresses the preview. A source SHA failure blocks readiness
immediately. Review numbering covers only drafts that still need review, and the prompts make the
effective-date-or-edition requirement explicit. For legal, financial or technical sources, compare the complete
normalized draft with the original source before marking it ready. The agent output is an editorial proposal,
not an authoritative transformation until reviewed.

Activation is explicit and all-or-nothing for the requested batch. The complete projected active corpus is
validated before any filesystem mutation; ambiguous multiple replacements for the same `document_family` and language are rejected. A reviewed replacement supersedes the previous active revision while retaining old evidence, and a runtime move failure rolls back the activation transaction. After activation, **run `sudo bc250 document ingest`** to remove known superseded revisions from the Knowledge index. A DE revision with an active FR translation must be updated together with the matching FR re-translation in the same activation batch (or supersede FR first); otherwise the translation-of reference correctly fails closed.

`bc250 document status [SCOPE [COLLECTION]]` gives the concise operator view: active documents, drafts that
need review, ready drafts, pending inbox sources, superseded revisions, currentness-review count, paired DE/FR
families and lifecycle validation health. Add `--verbose` for source/fidelity/inbox detail. Add `--knowledge`
(with an administrator API key) for a **read-only** Open WebUI Knowledge diff showing whether managed Knowledge
matches the local manifest or has pending add/update/stale/missing work. This check never uploads, creates or prunes content. A match does not establish that a search will return the intended evidence.

## 6. Markdown metadata, validation and ingestion

PDF preparation retains numbered `[Page N]` markers. A page with fewer than
25 non-whitespace characters is sparse. If more than half the pages are sparse,
preparation defers the source for inspection and local OCR. A page-count mismatch
also stops preparation. Otherwise, sparse pages are listed for mandatory review.
Compare each against the original. Intentional blanks need no OCR. A text-rich
page can still contain unreadable images.

The fidelity check normalizes layout spacing and joins identifiers wrapped at a
hyphen. For an unnumbered source chunk the normalizer restores Markdown
bullets when a generated list starts at 1 and every item matches the source
bullet list in order. Other numbering changes remain subject to review.
Repeated values removed with decorative headers trigger manual review
when occurrence counts change. Missing or newly introduced distinct critical
values in a single-language multi-chunk source still stop preparation.

DOCX extraction keeps paragraph and table row order. Headers, notes, tracked edits,
numbering, drawings and merged cells trigger review because the text can be incomplete.

Compare amounts, percentages, dates, legal references, identifiers and recipients with
the original. Counts catch duplicated or missing values. They cannot establish which
amount belongs to which row or whether a translation is correct. Always review bilingual
drafts. Interactive approval records `bc250_review_sha256` for the trimmed Markdown
body. Run review again after editing. Manual Markdown still requires explicit
`review_required: false`, valid provenance and a nonempty body.

Use compact front matter like the packaged template:

```yaml
---
document_id: "biel_ortspolizeireglement_de-CH"
revision_id: "biel_ortspolizeireglement_de-CH_sha256_[SOURCE_SHA256]"
document_family: "biel_ortspolizeireglement"
title: "Ortspolizeireglement der Stadt Biel (OPolR)"
organisation: "Stadt Biel"
language: "de-CH"
authority_role: "authoritative"
document_type: "Ortspolizeireglement"
edition: "Stand 1. Januar 2023"
effective_from: "2023-01-01"
status: "currentness-not-verified"
review_required: false
source_file: "130101_Ortspolizeireglement_der_Stadt_Biel.pdf"
source_sha256: "[64-HEX-SHA256]"
normalization: "Mechanical/local-agent extraction cleanup; source wording preserved"
bc250_fidelity_status: "not-scored"
bc250_fidelity_note: "No automated critical-token result recorded for this manual example"
---
```

`document_id` is the stable logical identity for one language representation; `revision_id` identifies the exact source revision and is source-SHA-derived for new managed drafts. For a French translation, use `authority_role: "translation"` and set `translation_of` to the exact reviewed German `revision_id`, not a filename. Legacy filename references remain readable for upgrade compatibility, but they are not allowed to silently retarget a replaced German revision and should be converted during review. Preserve source article/paragraph identifiers exactly; never invent replacement legal numbering merely to make retrieval IDs unique. Extra package metadata may use `bc250_*` keys so the schema can evolve without accepting arbitrary YAML.

`bc250 document validate` verifies source-file confinement, SHA-256 provenance, shared DE-authority/FR-translation rules, review state, unique revision identities, translation linkage, real calendar dates, persisted fidelity state, and one active revision per document-family/language. `bc250 document status [SCOPE [COLLECTION]]` adds an operator summary of inbox/source/working/active/superseded counts, working drafts awaiting review versus ready, pending fidelity acknowledgement, active currentness warnings, DE/FR pairing and overall lifecycle validation `PASS`/`WARN`/`FAIL`. An explicitly requested collection that does not exist is an error rather than a successful empty status. `effective_from` and `approved_on`, when present, must be real canonical `YYYY-MM-DD` dates rather than merely matching the character shape. A French translation may additionally carry `relation.type: translation-pair` and `relation.source_language: de-*`; contradictory relation metadata is rejected. `currentness-not-verified` is deliberately a warning, not an automatic failure; ambiguity should remain visible to the operator rather than be silently invented.

The managed lifecycle rejects symlinked inbox entries, working/active Markdown and source
files instead of following them as root. This keeps preparation and activation confined to
the package-owned corpus tree.

Before ingestion, use `bc250 document validate`/`status` to review the local lifecycle state without contacting Open WebUI. Then sync only reviewed `active/*.md` files:

```bash
sudo bc250 document ingest
# Optional: --token-file /PATH/TO/PRIVATE-OVERRIDE.key
```

`ingest` validates the lifecycle schema before using the package-pinned Open WebUI incremental
knowledge API. Start with empty managed collections. Keep the private, operator-owned
`.bc250_sync.json` (0600) at the corpus root with its matching corpus. It records
the endpoint, Knowledge and file IDs, scope, lane, revision, source and Markdown
hashes, verification state and effective indexing configuration fingerprint. No API
token is saved there. Use the same operator and endpoint for status and ingestion.

Ingest stages uploads across lanes before cleanup. It checks paginated membership,
processing completion, reported file hashes and final diffs. Automatic replacement
requires a verified managed file. Automatic retirement also requires an identical
archived Markdown file. Unknown remote-only files remain searchable. **Explicit
`--prune` can remove unrelated remote-only files**, even from an empty local lane.
Review the remote inventory first. Removing an entire local collection still requires
administrative review of its remote Knowledge base.

Each returned upload ID is recorded as pending before verification. If a request
fails, pause edits and rerun `sudo bc250 document ingest`. If you already made
edits, save a copy outside the active tree, restore the staged file matching the
reported SHA-256, finish ingestion and then reapply the changes through review.
A staged replacement
can resume when both IDs, lane, hashes and index settings still match the ledger.
An unexplained duplicate blocks sync. Inspect both copies before resolving it.

For a missing ledger, a lost upload response or an existing collection from
`0.20.0-7`, restore a matching backup or rebuild into empty collections. To keep
an existing collection, first check its membership and permissions and reindex it
under the intended settings. Then run the following command only when you can
confirm that reindex for all matching active files.

```bash
sudo bc250 document ingest --adopt-reindexed
```

This command records your reindex confirmation and verified matches locally.
It cannot prove the historical indexing settings. It never uploads, creates or
deletes remote files. Missing files wait for ordinary ingest. Changed files,
ambiguous names, incomplete processing or a mismatched reported hash block
adoption. If the local document has changed, save the edits separately, restore
the exact uploaded revision, adopt it after reindexing and then review and ingest
the edits as a new revision.

**Existing collections from `0.20.0-7`** can contain superseded revisions with no
ledger entry. Adoption records only matches to active files. Older remote-only
revisions remain searchable. Compare their IDs and revisions against your archive,
remove confirmed obsolete copies individually in Open WebUI Knowledge and inspect
`sudo bc250 document status --knowledge` before relying on answers.
Use a separate normal ingest after adoption. Adoption and pruning are mutually
exclusive.

If status reports `REINDEX REQUIRED`, rebuild the affected indexes under the intended
settings, check permissions and run representative searches. The fingerprint covers
embedding engine/model and prefixes, splitter, chunk geometry, header splitting
and extraction engine. It cannot detect replacement weights under an unchanged tag.

The default credential is the protected package admin key under `/var/lib/bc250-llm-server/secrets/`. An explicit `--token-file` override must be a non-empty private regular file (normally `0600`) and must not be a symlink; neither key is stored in the corpus.

Incremental-sync responses are validated before filenames or remote file IDs are used. A
missing/malformed knowledge ID, filename, stale-file ID, deletion ID or count is treated as
an API-contract failure and stops ingestion rather than being silently interpreted.

Ingestion is loopback-only by default (`127.0.0.1`, `localhost`, or `::1`). A non-loopback Open WebUI endpoint requires the explicit `--allow-remote` override because the API credential, document content and knowledge metadata leave the appliance. If the corpus contains a `confidential/` collection with an active lane, remote ingest requires `--allow-confidential-remote` as a second explicit override, including an empty active lane that may participate in prune convergence.

The former compatibility interface is removed. All corpora use the `bc250 document`
lifecycle commands above.

### OCR workflow for scanned office documents

Keep the managed-document and ad-hoc extraction paths distinct:

```text
Managed text-native PDF or DOCX
→ bc250 document prepare-batch
→ working/
→ human review
→ validate
→ activate
→ Open WebUI Knowledge

Ad-hoc office document (DOCX/XLSX/PPTX/etc.)
→ Open WebUI/Tika extraction

Scanned or image-only source
→ bc250 ocr
→ operator-reviewed OCR text
→ proper managed working draft with source provenance
→ review
→ validate
→ activate
```

Use OCR only for image-only or poorly extracted scans. OCR is preprocessing: it
produces text for an operator to review, not a valid managed document and not a
replacement for the answer model. Text-native managed PDF and DOCX sources use
`bc250 document prepare-batch`; Tika remains the Open WebUI/ad-hoc office-document
path rather than the managed preparation path. **Evidence boundary:** the accepted Tika extraction,
retrieval and K6 comparison applies to direct Open WebUI uploads, not to this
managed PDF/DOCX → normalized Markdown pipeline. A separate bounded managed-path
retrieval qualification is still required; use only external DEVICE-resident corpus
material and keep its document specifics outside source/workbench artifacts.

Current OCR test set:

| Model | Starting use |
|---|---|
| `exp-glm-ocr-ggml-q8-0` | current fidelity leader on packaged office fixtures |
| `exp-ovisocr2-abiray-q8-0` | faster page-to-Markdown/table alternative |

Use `bc250 ocr` for reproducible OCR preparation rather than exposing OCR models
as normal chat models:

```bash
bc250 ocr list
sudo bc250 ocr status glm
sudo bc250 ocr install glm
bc250 ocr show glm
bc250 ocr test glm /PATH/TO/ONE-SCANNED-PAGE.png
```

`list` is package/catalog discovery. `status` shows whether the selected OCR source and
Ollama registration are actually current, while `show` asks Ollama for the registered
runtime metadata. `test` does not modify Open WebUI Knowledge or the managed corpus; it
prints OCR output for operator review. Use the engine names reported by `bc250 ocr list`.
For the current experimental OCR workflow, process page images individually, preserve
page order, and review
the OCR output against the source. If that text should enter the managed corpus,
retain the exact source file under the collection's `sources/`, create a proper
Markdown draft under `working/` using the packaged `examples/document/document-template.md`
metadata/provenance contract (including the source SHA-256 and an OCR normalization
note), then run `bc250 document review`, `validate`, and `activate`. Never write raw
`bc250 ocr test` output directly to `active/`. Do not index both the scan and its
reviewed normalized Markdown derivative.

OCR prompts should **transcribe and preserve the source language**. Do not ask the
OCR model to translate, summarize or rewrite German/French/English content during
extraction. Translation or interpretation belongs in the downstream LLM step.
Preserve headings, paragraphs, tables, numbers, dates and reading order where the
model supports them.

For a comparable regression check, run `bc250 advanced benchmark ocr`. It uses packaged
DE/FR/mixed office-page fixtures with model-specific prompts and reports token precision/recall/F1, character similarity, exact-field/order scores and resource telemetry. Use `bc250 ocr test ENGINE REAL-PAGE.png` on a
representative scan corpus before choosing the production OCR path.

Multimodal OCR GGUFs require their matching image/projector path where applicable;
`bc250 ocr` should own those model-specific invocation details. Open WebUI can be
used for ad-hoc visual A/B tests, but its chat output should not become the
canonical RAG source without the same review/cleanup step.

## 7. Retrieval mode: Open WebUI 0.12.5 baseline; 0.14.3 candidate requires DEVICE checks

Use the package-owned **`Office - Documents / RAG`** preset for ordinary document questions.
It is based on `prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl`, keeps File Context available, and
enables the Knowledge builtin while leaving unrelated cloud/tool surfaces disabled. Do not create a
second preset merely to reproduce the package baseline.

For a managed collection, `bc250 document ingest` creates/synchronizes separate Open WebUI knowledge
bases named `[SCOPE] COLLECTION — Originals` and `[SCOPE] COLLECTION — Français`. Attach the relevant
knowledge base in the chat and use **Focused Retrieval** for a growing library. Use **Full Context** only
for one short document that comfortably fits the model context.

The exact 1.4 device baseline proved the Open WebUI 0.12.3 document path and package-owned local-first
policy. Later releases use that result only as regression context: the selected exact RPM must still
reconfirm ordinary-user knowledge retrieval, grounded answers and citation behavior after relevant
package/runtime changes. Do not enable unrelated builtin tools or switch the appliance to legacy tool
calling merely to make document retrieval work.

The packaged Gemma Modelfile already tells the answer model to treat retrieved
context as primary evidence, preserve names/numbers/dates, identify conflicts
and say when evidence is insufficient.

## 8. Evaluate retrieval separately from generation

Copy the installed blank template somewhere private and fill it with your test
questions:

```bash
cp /usr/share/bc250-llm-server/examples/document/pilot-evaluation.tsv \
  /PATH/ON/PRIVATE-STORAGE/rag-pilot.tsv
```

Include German→German, French→French and cross-language DE↔FR questions; exact
dates, amounts, names and reference numbers; conflicting versions; and questions
whose answer is absent. For every result record whether the correct source and
passage were retrieved before judging the generated answer.

If retrieval selected the wrong passage, changing the answer model usually does
not fix the retrieval problem. Tune extraction, prefixes, chunking, Top K or
hybrid search first.

## 9. Observe memory and model switching

During indexing and questions:

```bash
watch -n 2 bc250 status
```

In another terminal:

```bash
sudo journalctl -fu ollama.service -u ollama-embedding.service
```

Inspect what Ollama actually keeps resident:

```bash
curl -fsS http://127.0.0.1:11434/api/ps | jq
```

After the pilot:

```bash
sudo bc250 verify
sudo du -sh /var/lib/open-webui
sudo du -sh /var/lib/open-webui/uploads \
  /var/lib/open-webui/vector_db 2>/dev/null
```

Normal operation separates the answer and embedding runners: main Ollama
keeps `OLLAMA_MAX_LOADED_MODELS=1` on 11434, while the small embedding model lives
on dedicated 11437 with a 10-minute keepalive. This prevents indexing from
evicting the active production answer model while still keeping concurrency
bounded per process.

Inspect both pools when qualifying memory headroom:

```bash
curl -fsS http://127.0.0.1:11434/api/ps | jq
curl -fsS http://127.0.0.1:11437/api/ps | jq
bc250 advanced benchmark rag-cycle embed-jina-v5-small-retrieval-q4-k-m \
  prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl
```

The RAG cycle now records whether a warm Gemma E4B answer model remains resident
while Jina runs on the dedicated embedding service. GPT-OSS 20B remains the
dedicated production memory-edge qualification. Rerun it after a candidate
promotion or material runtime change.

## 10. Second phase: hybrid search

Only after recording the vector-only baseline, enable Hybrid Search and repeat
the same evaluation set. Open WebUI combines BM25 keyword matching with vector
retrieval, which is particularly useful for exact clauses, invoice/document
numbers, product names, abbreviations and German compound terms.

Keep the reranker disabled for this second phase. A reranker adds memory and
latency and should earn its place through measured retrieval improvement.

## 11. Privacy, access and backups

- Require Open WebUI authentication.
- Keep confidential knowledge bases private/restricted and grant access only to
  the required users or groups.
- Disable public/open sharing for confidential material.
- Keep cloud model/API connections and web search disabled for confidential
  document work unless an operator deliberately approves them.
- Do not expose Tika or Ollama ports to untrusted networks.
- Treat `/var/lib/open-webui/webui.db`, `/var/lib/open-webui/uploads/` and
  `/var/lib/open-webui/vector_db/` as confidential data.
- In the `0.20.0-5` SOURCE, scheduled maintenance includes a separate verified
  `backup-documents` archive of authoritative `/srv/bc250-documents` sources,
  reviewed active/superseded Markdown and collection provenance. Local archives
  are **not** off-device recovery until verified copies have been pulled to the Pi.
- `bc250 maintenance run backup` still **does not** back up Open WebUI `uploads/`
  or `vector_db/`. Recreate those from the restored corpus using managed-document
  ingest and a clean reindex; take an encrypted stopped snapshot of the entire
  `/var/lib/open-webui` tree if that derived live state must also be preserved.
- Reinstating an Open WebUI database on a new host needs the original signing/encryption
  secret from **separate private escrow**; it is intentionally not in the Pi export.
  Never assume a config backup alone is a complete disaster-recovery proof.
- For a replacement-device procedure and Pi pull scope, see
  [`OPERATIONS.md`](OPERATIONS.md). Restoration and Pi/WOL are not DEVICE-qualified yet.

## Choosing the document path

| Material | Preferred starting approach |
|---|---|
| One short document | Full Context |
| A few documents for one task | Attach to the chat |
| Growing office library | Focused RAG, then test hybrid search |
| Exact tables/accounting data | Deterministic database/SQL query |
| Exact clause/reference lookup | Hybrid keyword + vector retrieval |
| Scanned documents | OCR first, then RAG |
| Frequently changing confidential knowledge | RAG rather than fine-tuning |

Fine-tuning is not a substitute for a document store with citations and
revocable data. GraphRAG or an external vector database would add complexity
without a demonstrated benefit for this single-machine pilot.

## References

- [Open WebUI environment configuration](https://docs.openwebui.com/reference/env-configuration/)
- [Open WebUI RAG and File Context behavior](https://docs.openwebui.com/features/chat-conversations/rag/)
- [Open WebUI Knowledge retrieval modes](https://docs.openwebui.com/features/workspace/knowledge/)
- [Open WebUI API endpoints](https://docs.openwebui.com/reference/api-endpoints/)
- [Open WebUI API keys](https://docs.openwebui.com/features/authentication-access/api-keys/)
- [Jina v5 small retrieval model card](https://huggingface.co/jinaai/jina-embeddings-v5-text-small-retrieval)
- [Qwen3 Embedding 0.6B GGUF model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF)
- [GLM-OCR GGUF](https://huggingface.co/ggml-org/GLM-OCR-GGUF)
- [OvisOCR2 GGUF](https://huggingface.co/Abiray/OvisOCR2-GGUF)

## Upload resource limits

Open WebUI's browser allows up to **five files per chat**, counted across
messages, with a 128 MiB limit per file. `ALLOWED_FILE_EXTENSIONS` lists the
supported formats. Remove a sixth attachment before sending. If an older chat
already contains more than five, it remains readable. Start a new chat with
only the needed files to continue. API clients must enforce their own limit.

The automatic full-text threshold is 4,096 tokens per attachment. Five files
at that threshold plus six 1,500-token passages total 29,480 tokens. That
leaves 3,288 in a 32,768-token Documents context for instructions, source
wrappers, history, the question and output. This estimate uses the retrieval
tokenizer. Model tokenization, forced full text and tool output can change it.
A file count alone cannot guarantee that all evidence reaches the model.

Use a fresh Documents chat and prefer three or four files when each is near
the threshold. An overlong prompt can
lose text from the middle while the source list still looks complete. Deep
has a 16K context and accepts at most three readable files with 30,000
extracted characters in total. It checks access and size before switching to
full text. Dense content and long history can still exhaust the context.
For long documents prefer indexed retrieval in Documents.

Knowledge-base synchronization is still intended for curated bulk content and has
its own lifecycle. `RAG_EMBEDDING_BATCH_SIZE`
remains 1 until the BC-250 embedding benchmark demonstrates that larger Ollama
batches improve throughput without memory or compatibility regressions.

For the 0.14.3 runtime candidate, recheck Knowledge API pagination and membership read-back before allowing destructive upload pruning; the existing fail-closed inventory was verified against the older 0.12.5 API and its source file is frozen in this WIP. This is an installed-runtime compatibility gate, not permission to enable destructive pruning during tests.

### DE / FR private test-role configuration (0.20.0-6)

The product Documents role remains one combined DE/FR retrieval role. The RPM
adds **two optional admin-only test recipes** under `examples/openwebui/` for
separate DE and FR Knowledge scopes with the same Gemma E4B weights. They do
not install weights, index corpora, create Open WebUI presets or set collection
IDs automatically. Follow the recipe README to bind one private Knowledge
collection per language through the UI, then verify effective chat-level scope
and citations (the FR test must not inherit the German result). Retain K6,
1500/200, hybrid off, threshold zero and Jina embedding unchanged.
