# Ollama

The 0.21.0-1 candidate stages Ollama 0.40.26 under `/usr/local` and keeps the
old binary and libraries until all three normal services report the pinned
version. Failed model creation leaves a hidden registration-pending directory
beside the runtime Modelfile. Run the normal model apply again to reconcile
the local source. The old registered name alone cannot clear that marker.


The Ollama binary is reconciled from the pinned upstream release by `bc250 install`, while the RPM owns all four systemd lane definitions.

The `0.21.0-1` candidate pins **Ollama v0.40.26** using the upstream Linux AMD64
archive and its published SHA-256 in `config/runtime.env`. The accepted `0.20.0-6`
and installed `0.20.0-7` used 0.40.15. Retain the four lanes, one request and
one loaded model per lane, Vulkan selection, KV cache and keep-alive settings.
Preserve the previous runtime and Open WebUI database for rollback.

Historical accepted package standard: **Ollama v0.40.13**. The finalized 0.20.0-5 helper installs that version; the `0.20.0-6` helper now pins **v0.40.15** unless `OLLAMA_VERSION` is deliberately overridden. Release 1.12 refreshed and DEVICE-qualified the runtime bytes without changing the four-lane service topology, context/KV-cache profiles, Vulkan/iGPU selection, keep-alive policy or model set; release 1.13 carries that accepted runtime baseline unchanged. Ollama 0.40.9 improved failure reporting for streamed OpenAI/Anthropic-compatible generation, 0.40.12 updated llama.cpp, and 0.40.13 adds Linux/Windows LFM3 runtime support. The accepted 1.13 package did not promote LFM3; the 0.20.0 line adds explicit LFM3/LFM3-VL candidates while retaining Ollama 0.40.13. Interim 0.20.0-2 DEVICE testing proved normal convergence for the corrected Generalist acquisition and the unchanged four-lane runtime. The frozen 0.20.0-4 SOURCE and the finalized 0.20.0-5 SOURCE retain the 0.20.0-3 DEVICE-accepted Ollama 0.40.13 pin and four-lane architecture. The 0.20.0-5 workbench adds Agent-safe warmup/profile behavior; those changes are not DEVICE-qualified until an exact future RPM is built and tested.

## Install and verify

```bash
sudo bc250 install
ollama --version
sudo systemctl status ollama.service --no-pager -l
curl -fsS http://127.0.0.1:11434/api/version
```

The helper installs the exact package-qualified Linux payload under `/usr/local`. `runtime.env` pins
the release asset URL and SHA-256, and the helper verifies the archive before extraction. It removes the
old `/usr/local/lib/ollama` payload before extracting the replacement, while the RPM-owned systemd units
and lane environment remain authoritative. A recognizable old upstream-generated `/etc/systemd/system/ollama.service`
may be removed; an unknown/custom override is refused rather than overwritten.

After installation the helper starts normal main/task/embedding topology and requires `/api/version` on
ports 11434, 11435 and 11437 to report the exact package version. The exclusive agent lane remains
operator-entered. This deliberately avoids running upstream `install.sh`, which could create service state
that supersedes the appliance-owned unit.

Non-package Ollama payload experiments are development/qualification work and are intentionally not exposed as an appliance command.


The main service uses:

```text
HOME=/var/lib/ollama
OLLAMA_MODELS=/var/lib/bc250-llm-server/ollama/main
OLLAMA_HOST=0.0.0.0:11434
```

The package owns a fixed four-lane service topology. A completed normal appliance runs main, task and embedding; agent remains static/inactive until explicitly entered:

| Lane | Port | Keepalive | Normal boot | Purpose |
|---|---:|---|---|---|
| main | 11434 | `20m` | yes | production chat/RAG answers; keep warm for interactive latency |
| task | 11435 | `0` | yes | Open WebUI title/tag tasks |
| embedding | 11437 | `10m` | yes | retrieval embeddings only |
| agent | 11436 | `5m` | **no** | exclusive coding/agent work |

`ollama-agent.service` has no boot enablement and conflicts with main/task/embedding. The normal lanes also conflict with the agent, so systemd enforces the mode boundary. Use `sudo bc250 advanced agent enter` before coding work and
`sudo bc250 advanced agent leave` afterwards. All lanes share the same BC-250 UMA
pool; the separation controls lifecycle and eviction, not physical memory.
The compact task model remains ephemeral while the main chat model stays warm. This is
intentional: real-device testing showed that the retired task candidate
`exp-qwen38-4b-distill-empero-q6-k` can OOM the task service when it overlaps GPT-OSS,
while making the main lane ephemeral adds a large cold-start penalty to normal chat.
That exact Distill candidate is now retired-source only, not an opt-in packaged
experiment. The similarly named `exp-qwen38-4b-empero-q6-k` general comparison is also
retired from active discovery in the 0.20.0 source line because current Qwen3.5/LFM3/Granite/Spark controls supersede it. GPT-OSS 20B with warm Jina remains the production memory-edge
qualification; re-run it when a package/runtime change could affect residency or UMA
headroom.

## Lane settings in the 0.40.26 candidate

Keep the existing Vulkan device selection, flash attention, q8_0 KV cache,
context sizes and service topology. The package leaves automatic fit, queue
and transfer controls at their upstream defaults. Compare memory readings
only for the same runtime, model, context and workload. Changes in placement
and memory mapping can affect comparisons with older runs.

### RAM prompt cache

The [llama-server options](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
distinguish saved prompts from the active context. A runner can retain earlier
chat states for faster reuse. The packaged systemd services set the following
limits for runners that support these controls.

| Lane | `LLAMA_ARG_CACHE_RAM` (MiB per runner) | `LLAMA_ARG_CTX_CHECKPOINTS` (per slot) |
|---|---:|---:|
| Main and exclusive Agent | 512 | 8 |
| Task and embedding | 0 | Upstream default |

A zero cache disables saving prompts in this RAM cache. Model weights, the
active KV cache and working memory are separate. Returning to an older chat
can take longer when the runner must process its prompt again. The package
does not impose a total process memory limit.

Use `sudo bc250 verify` to compare each unit's configured values with the
packaged defaults, including inactive lanes. `bc250 advanced ollama-profile status`
shows the main service. Service settings describe configuration, not measured
memory use. After changing an override, reload systemd and restart the
affected service when idle. Leave Agent inactive during normal operation.

### Driver and prompt diagnostics

`bc250 verify` warns when the installed x86_64 Mesa Vulkan driver predates
26.3.3. The [Mesa release notes](https://docs.mesa3d.org/relnotes/26.3.3.html)
include a RADV GPU hang fix. Check distributor backports before interpreting
the warning. This advisory does not change the RPM dependency or enable a
testing repository. A logged `truncating input prompt` message also triggers a
warning. Ollama can separately omit older turns from long chats without this
message. A quiet log does not prove that the model saw the entire history.
Shorten the chat and check the original evidence before relying on the answer.

## 0.40.13 accepted runtime and prior DEVICE baseline

Ollama 0.40.15 is the DEVICE-accepted runtime of `0.20.0-6` (2026-11-10). The exact 1.4 device campaign on 0.40.6 proved package-created registrations remained unique and usable before and after supported restart, with no unexpected `llamacpp:` shadow name for the main package-owned registration. Keep those invariants for 0.40.13, and additionally record the 0.40.7+ `renderer`, `parser` and `template_source` fields from `/api/show` as semantic diagnostics. Do not delete or rewrite model-store state merely to make a check pass.
Main generation, task generation, Jina embedding, 8192-context recall, bounded long generation, Deep-to-task
transition and Open WebUI Documents/RAG all passed without kernel/GPU/OOM regression. Most measured workloads
were flat or modestly faster; GPT-OSS decode was about 5% slower but remained within the accepted appliance
envelope. `/api/tags` was measurably slower on this device but only by tens of milliseconds.

The focused Vulkan/UMA, `/api/show`, structured-output and large-library lookup checks were part of the runtime promotion campaign and later exact-device qualification. Those results plus the 1.4 device campaign are historical/baseline evidence for later changed package bytes. Re-run the bounded runtime boundaries that can regress: all normal lanes, local GGUF registration/show/run/restart, embedding, representative long generation, Deep/task transition and memory headroom.

The earlier runtime upgrade also demonstrated why serialized `/api/show` Modelfile/parameter text is not immutable model
identity: those strings can change while canonical model names, sizes and digests remain unchanged. Package
checks therefore use the supported runtime version and stable model/digest provenance rather than old textual
serialization.

The package continues to use the experimental Vulkan backend on BC-250. The stock clean-core verifier requires the effective main Ollama service environment to contain all three package settings:

```text
OLLAMA_VULKAN=1
OLLAMA_IGPU_ENABLE=1
GGML_VK_VISIBLE_DEVICES=0
```

These settings select the intended stock Vulkan/iGPU path and are part of the normal appliance configuration. The 0.40.13 review found no upstream change requiring different values for `OLLAMA_VULKAN=1`, `OLLAMA_IGPU_ENABLE=1`, `GGML_VK_VISIBLE_DEVICES=0`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, Flash Attention, keep-alive policy, or the package's q8/q4 KV-cache profiles. Keep those settings unless exact BC-250 evidence shows a regression.

Ollama 0.40.12 updated llama.cpp; the completed 1.12 DEVICE campaign exercised the 0.40.13 runtime across normal lanes, streaming/residency/error handling and combined RAG without a runtime regression. The 1.13 package does not change those runtime bytes, so DEVICE retesting should focus on the package-owned surfaces changed by 1.13 unless later work alters model/runtime configuration. The 0.40.9 streaming-failure improvement is also a reason to keep benchmark completion/error oracles strict rather than accepting partial output as success.

For more accurate Vulkan free-memory information the upstream docs suggest `cap_perfmon`; this package does **not** grant that capability automatically. An operator may test it deliberately after locating the real binary:

```bash
command -v ollama
sudo setcap cap_perfmon+ep "$(command -v ollama)"
getcap "$(command -v ollama)"
```

Granite 4.2 needs special context discipline on small shared-memory systems: its
GGUF advertises 128K context and an open 0.33.x upstream report documents OOMs on
<=16 GB hosts when that full value is selected. The packaged Granite experiments
therefore retain explicit `PARAMETER num_ctx 32768`; do not remove that bound for
BC-250 comparison runs.

## Runtime profiles

```bash
bc250 advanced ollama-profile status
sudo bc250 advanced ollama-profile balanced
sudo bc250 advanced ollama-profile reset
```

| Profile | Context | KV cache | Parallel/loaded models |
|---|---:|---|---|
| Balanced | 32,768 | q8_0 | 1 / 1 |

`balanced` and `reset` both remove any local profile override and return to the packaged default (q8_0 KV cache). The former `max-context` profile was removed: it changed KV quantisation without increasing the contexts fixed in packaged Modelfiles, and q4_0 KV was not adopted following Advanced/Qwen instability. Both commands use `try-restart` and do **not** activate the main lane during Agent mode. Service defaults do not override individual Modelfile contexts.

## Benchmark API baseline

`bc250 advanced benchmark` previously targeted the DEVICE-accepted Ollama **0.40.13** request schema; the accepted `0.20.0-6` RPM qualified **0.40.15** against the same contracts on DEVICE. Neutral generation
uses the top-level `/api/generate` `system` override without `raw=true`; production
mode omits the override. `think` may be omitted, boolean, or
`low`/`medium`/`high`/`max` where supported by the pinned runtime/model. Embedding tests use `/api/embed` with `truncate=false` on the dedicated 11437
lane; RAG-quality uses 11437 for vectors and 11434 for the answer model. Model
allocation comes from `/api/ps`. The `bc250 advanced benchmark agent` lane and `bc250 advanced code run`
product helper use `/api/chat` on exclusive port 11436. `bc250 advanced code run` requests
`think:true`, consumes only final `message.content`, and fails closed on nonterminal or
output-limit-truncated completion instead of writing a partial file.

The benchmark samples BC-250 temperature and memory/AMDGPU counters during each
request. `RUN_THERMAL=1` adds sustained decode windows; no second `watch` terminal
is required for peak resource values.

## Network exposure

The host listeners let rootful Open WebUI reach Ollama. They are unauthenticated
and must remain blocked from untrusted networks:

```bash
sudo firewall-cmd --list-all
ss -ltnp | grep -E ':(11434|11435|11436|11437)\b'
```

## Updating safely

**0.40.15** is the DEVICE-accepted runtime since `0.20.0-6`; 0.40.13 is the previous baseline. Before accepting the selected RPM, review
release notes and smoke-test each Vulkan update with:

1. a small known-good model;
2. the largest intended model;
3. a representative long prompt; and
4. `sudo bc250 verify` plus the kernel journal.

```bash
BC250_UPDATE_OLLAMA=1 sudo -E bc250 install
sudo bc250 verify
# Comparison/rollback payloads require explicit VERSION + URL + SHA-256; never follow a moving installer.
```

Recent upstream AMD shared-memory reports include Vulkan device loss,
command-submission memory failures and compute-ring timeouts. Verification
prints the exact Ollama version and scans recent Ollama/kernel logs for those
patterns. A smaller `PARAMETER num_batch 128` in a copied operator Modelfile is
a diagnostic for long-prompt prefill failures, not a package-wide default or a
confirmed BC-250 fix.
