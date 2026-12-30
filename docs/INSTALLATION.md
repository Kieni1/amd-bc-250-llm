# Installation and deployment

> **0.21.0-1** targets Fedora 45 x86_64 with Open WebUI 0.14.3, Apache Tika 4.3.0-full and Ollama 0.40.26. Keep the stopped-state Open WebUI database rollback snapshot and the governor 0.4.15 udev device alias.


This is the canonical installation/deployment guide for the BC-250 LLM appliance. It combines the service/persistence deployment notes with the reviewed kernel-command-line profile so setup details have one operator-facing home.

## Combined upgrade

Install on Fedora 45. The RPM updates the appliance software and leaves the Fedora major-version upgrade to the host administrator. Use the main `.fc45.x86_64.rpm`. The bootstrap checks the package header and installed identity before handing off to the guided installer.

Open WebUI converts existing chat history during the first start. Keep the stopped-service backup, its checksum and the matching old image together. Allow migration to finish before retrying setup. Recovery requires restoring the matching data and image together. Do not start the old image on a converted database. A custom `BC250_OWUI_DESIRED_STATE` must use the new system model fields described in `docs/OPENWEBUI.md`.

After upgrading, run the guided setup to apply the five-file browser limit
to persisted Open WebUI settings. Existing chats with more files can still
be read. Continue in a fresh chat with fewer files.

Managed document collections from `0.20.0-7` lack a sync ledger. If
`bc250 document status --knowledge` or `ingest` reports an unmanaged file,
preserve edits separately and restore the exact uploaded revisions. Check
membership and permissions, reindex under the intended settings and run
`sudo bc250 document ingest --adopt-reindexed` once. Follow the
[Knowledge recovery guide](RAG.md#6-markdown-metadata-validation-and-ingestion)
before resuming normal ingest. A fresh, empty collection needs no adoption.

Plan for users to sign in again. For the packaged same-origin proxy, leave **Admin Panel > Settings > General > WebUI URL** empty when people use several addresses. If set, use the browser origin including `http://` or `https://`, hostname and any non-default port. A mismatch can interrupt live chat updates.

Keep the old backups for rollback. `restore-users` refuses an identity backup when its schema revision differs from the running database. Once the upgraded installation works, make a fresh backup with `sudo bc250 maintenance run backup`.

Some interrupted chats may fail after conversion with `Error processing chat payload: 'role'` ([open-webui#36889](https://github.com/open-webui/open-webui/issues/36889)). Count chats with missing or empty roles on the upgraded database using this read-only query.

```bash
sudo sqlite3 -readonly /var/lib/open-webui/webui.db "SELECT COUNT(DISTINCT chat_id) FROM chat_message WHERE role='' OR role IS NULL;"
```

This count identifies possible cases. Start a new conversation if an affected chat fails.

Ollama extracts into temporary space under `/usr/local` before stopping services. Keep space for the compressed archive and both runtime trees. A failed runtime switch attempts to restore the previous files and active units. If recovery fails, the installer prints the retained staging path.

## Deployment and service layout

The default deployment is a pre-production service for one trusted office LAN.
It is not suitable for direct Internet exposure. The accepted DEVICE package is
`0.20.0-6` (10 November 2026, with documented translation limitations). The installed `0.20.0-7` was superseded for development without formal acceptance. Install only a selected, hash-verified GitHub RPM under the normal gates.

### Check the stack

```bash
sudo bc250 status
sudo bc250 verify
sudo systemctl status \
  cyan-skillfish-governor-smu.service \
  ollama.service open-webui.service tika.service nginx.service
curl -f http://SERVER_IP/
```

Open `http://SERVER_IP/` from the trusted LAN. The guided installer can initialize the Open WebUI administrator and package-owned API baseline;
it becomes the administrator.

### What a healthy installation looks like

After installation and any requested reboot, a normal appliance should be easy to recognize:

- `sudo bc250 status` shows the normal main/task/embedding topology and no unexpected Agent mode;
- `sudo bc250 health --json` completes without a product-health failure;
- `sudo bc250 verify --summary` completes cleanly;
- Open WebUI loads through nginx on the trusted LAN, while ports `11434`–`11437` remain blocked by the firewall;
- the Open WebUI administrator credential is stored only in the protected package credential path and is reused by package maintenance/document tooling instead of copied into operator policy files;
- optional specialist tools (Agent, OCR and MTP) stay inactive until an operator explicitly uses them.

If these checks disagree, stop before importing important office data and use the relevant troubleshooting section in [`OPERATIONS.md`](OPERATIONS.md).

### Services and ports

| Service | Listener | Purpose |
|---|---|---|
| nginx | `SERVER_IP:80` | Trusted-LAN entry point |
| Open WebUI | `127.0.0.1:3000` | Local UI behind nginx |
| Ollama main | `0.0.0.0:11434` | Production chat, experiments and answer models |
| Ollama task | `0.0.0.0:11435` | Background task model |
| Ollama embedding | `0.0.0.0:11437` | Dedicated retrieval embeddings |
| Ollama agent | `0.0.0.0:11436` | Exclusive coding/agentic mode; inactive in normal mode |
| Tika | private container network | Document extraction |

The rootful Open WebUI container requires the host Ollama listeners. The RPM
does not open ports `11434`–`11437` in firewalld; keep them blocked from
untrusted networks. If firewalld is disabled, enabled Ollama instances are
reachable on all configured host interfaces.


### Fresh-install dependency footprint

The BC-250 RPM itself is small, but a minimal Fedora installation can pull a substantial dependency closure on first install. The active product intentionally requires the Mesa/Vulkan stack, `umr` for live CU routing, Poppler for managed PDF preparation (managed DOCX extraction uses Python OOXML support) and the Hugging Face client for reviewed model downloads. The package uses `git-core` rather than the larger `git` meta-package because only the Git CLI is required. Do not remove compute or document dependencies merely to reduce the transaction count; qualify any dependency change against the feature that uses it.

After the guided installer completes, CU status is expressed in the live-only terms used by the product: **CU live routing**, **saved boot profile**, and **boot restore service**. A missing saved profile/service means the optional live-CU boot restore has not yet been configured; it does not mean the `bc250-cu-live-manager` command is missing.

### Persistent data

```text
/var/lib/bc250-llm-server      GGUFs, rendered Modelfiles and Ollama stores
/var/cache/bc250-llm-server    Hugging Face download and package working caches
/var/lib/open-webui            Accounts, chats, uploads and vector state
/var/backups/bc250-llm-server  Verified local backups and rollback copies
```

Local backups contain private office data and share the appliance disk. Copy
them to encrypted office-controlled storage for protection against disk loss.
Take a complete stopped-service snapshot of `/var/lib/open-webui` before an
Open WebUI upgrade.

The Open WebUI Quadlet uses a private `:Z,U` volume mount. Let Podman apply the
container label when the service starts; do not recursively relabel the data as
ordinary host content.

### Preflight for large models

```bash
sudo bc250 status
free -h
swapon --show
df -h / /var/lib/bc250-llm-server
```

See [`HARDWARE.md`](HARDWARE.md) for the reviewed unified-memory profile and
[`SECURITY.md`](SECURITY.md) for network closure options.

## Kernel command line

The reviewed fresh-machine LLM profile is:

```text
ttm.pages_limit=4194304 ttm.page_pool_size=4194304
```

`sudo bc250 install` owns this profile, applies it with `grubby` across installed kernels and pauses for the required reboot when necessary.

The package deliberately no longer adds `amdgpu.gttsize=14750` or
`amdgpu.ppfeaturemask=0xffffffff`. Controlled BC-250 evidence showed the TTM-only
profile preserved the intended large GTT aperture and tested Ollama/Vulkan behavior.
`amdgpu.gttsize` is also deprecated upstream. Applying the package profile removes
those older overrides so upgrades converge on one reviewed state.

BC-250 safety checks:

- IOMMU is not required by the qualified LLM baseline. Do not force `amd_iommu=on` on an unqualified BIOS configuration; a BIOS-enabled SVM/IOMMU setup must be qualified separately;
- `nomodeset` is installation-only and must be removed once Mesa/AMDGPU is ready;
- follow the current supported Fedora kernel; the package no longer carries historical kernel-version warning ranges;
- the community recommends a 512 MiB dynamic UMA framebuffer; this package does
  not rewrite BIOS settings;
- the gaming-oriented `mitigations=off` suggestion is intentionally not applied
  by this local office-document appliance.

Always verify after reboot with `sudo bc250 status`, `sudo bc250 verify`, and a representative model load.

Community cross-check: [ElektricM BC-250 kernel guide](https://elektricm.github.io/amd-bc250-docs/linux/kernel/)
and [quick reference](https://elektricm.github.io/amd-bc250-docs/reference/quick-reference/).
