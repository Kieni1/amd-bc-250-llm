# Security and hardening

The default profile is for a trusted LAN. Choose the controls below before the
host enters a shared, guest, routed or otherwise untrusted network.

## Close LAN web access

```bash
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --permanent --remove-service=http
sudo firewall-cmd --reload
```

Open WebUI remains local at `http://127.0.0.1:3000`.

## Restrict HTTP to one subnet

Replace both examples with the active zone and intended office subnet:

```bash
ZONE=public
TRUSTED_CIDR=192.168.1.0/24
sudo firewall-cmd --zone="$ZONE" --permanent --remove-service=http
sudo firewall-cmd --zone="$ZONE" --permanent \
  --add-rich-rule="rule family=ipv4 source address=$TRUSTED_CIDR service name=http accept"
sudo firewall-cmd --reload
sudo firewall-cmd --zone="$ZONE" --list-all
```

## Raspberry Pi maintenance access

`sudo bc250 maintenance companion enable` deliberately keeps the office web path
on HTTP :80 and ensures SSH :22 is available for a forced-command maintenance
key. It does not open Open WebUI :3000 or Ollama :11434-:11437. Treat SSH :22
as an administrative surface: keep password authentication policy appropriate for
the site, pin the BC-250 host key on the Pi, and use the package-generated
forced-command `authorized_keys` scope rather than a general Pi shell key. If the
Pi address is stable, adding `from="PI_IP"` to that key is an additional useful
restriction.

The Pi should use the package-generated forced-command key, which invokes the
internal `request-shutdown-companion` path and exempts only that authenticated
control SSH connection. Human operators use `sudo bc250 maintenance request-shutdown`,
and their SSH session remains protected activity. Do not grant the Pi raw
`systemctl poweroff`, because that bypasses the package's active-session and
maintenance checks. See [`OPERATIONS.md`](OPERATIONS.md).

## Check Ollama exposure

```bash
sudo systemctl is-active firewalld
sudo firewall-cmd --list-all
curl -f http://SERVER_IP/
```

Ollama ports `11434`–`11437` have no authentication and must remain blocked
from untrusted networks. The wildcard host listeners are intentional so the
rootful Open WebUI container can use `host.containers.internal`; firewalld is
the LAN boundary. `bc250 verify` warns about unexpected listener shapes or an
inactive/incorrect firewall and checks protected internal TCP ports against direct port entries,
covering ranges, active custom firewalld service definitions and accepting rich rules. If an active
zone or referenced service definition cannot be inspected, verification fails closed instead of
claiming the LAN boundary is clean. A remote `curl -f http://SERVER_IP/` check still validates intended
HTTP reachability from a second LAN machine.

## Protected Open WebUI package credential

Package workflows that need authenticated local Open WebUI access share the root-only credential at
`/var/lib/bc250-llm-server/secrets/openwebui-admin.key`. Treat this as an appliance secret:

- do not copy it into shell history, documentation or `maintenance.env`;
- do not relax its permissions or replace it with a symlink;
- regenerate/reconcile it with `sudo bc250 advanced openwebui init` rather than hand-editing it;
- maintenance stores only the credential **path** plus pruning/backup policy. A legacy inline maintenance key is read only for upgrade compatibility and is removed by maintenance setup once the protected package credential is available.

This credential is for local package automation; it does not make Open WebUI or the unauthenticated Ollama ports safe for external exposure.

## Confidential documents and knowledge bases

For confidential RAG use, require authentication, keep knowledge bases private
or restricted to the necessary users/groups, disable public/open sharing, and
leave cloud model/API connections and web search disabled unless an operator
explicitly approves them. `/var/lib/open-webui/webui.db`, `uploads/` and
`vector_db/` contain or derive from confidential material; protect their backups
accordingly. The `0.20.0-5` SOURCE adds a managed-document source archive
and optional scope-limited read-only Pi export. Encrypt the off-device copies:
these archives may contain confidential business data. The exported archives
deliberately omit the original Open WebUI encryption secret and package admin
key; preserve the original secret separately in secure escrow if encrypted
fields must survive replacement-device recovery. Keep the authoritative `/srv/bc250-documents` tree `root:root` mode `0750`; the importer creates private knowledge bases owned by the Open WebUI API-key account and does not publish them. Configure group access explicitly after sync. See [`RAG.md`](RAG.md).

## Add HTTPS or stop services

Follow [`HTTPS.md`](HTTPS.md) for encrypted access. Do not expose Open WebUI's
first-registration page before creating the administrator account.

To retain data while stopping the stack:

```bash
sudo rm -f /etc/containers/systemd/open-webui.container.d/90-enable.conf
sudo systemctl daemon-reload
sudo systemctl stop open-webui.service tika.service nginx.service
sudo systemctl disable --now ollama.service ollama-task.service ollama-embedding.service ollama-agent.service
```

For the normal appliance, restore all three normal Ollama lanes together with `sudo bc250 advanced agent leave`; use `enter` only for exclusive coding tests. Rerun `sudo bc250 install` to restore Open WebUI boot enablement after deliberately removing its Quadlet drop-in.


## Package-owned Open WebUI Function

The two Translate-Gemma production translation roles use one package-owned, non-global
Open WebUI Filter Function (`bc250_translation_direction`) to prepend the exact tested
direction wrapper to the current text user message. Open WebUI Functions execute Python
inside the application server, so treat any Function as executable server code. The
package-owned filter is intentionally tiny: it performs no network, filesystem, process,
credential or tool access and is attached only to the two production translation presets.
`bc250 advanced openwebui apply` restores its reviewed source and active/non-global state;
`status` reports drift. Do not mark it global or replace it with unreviewed community
code on a confidential appliance.

## Open WebUI local/offline policy

Open WebUI is configured with `OFFLINE_MODE=true` and `HF_HUB_OFFLINE=1`, with
automatic embedding/reranking/Whisper model updates disabled. This reduces
application-initiated outbound traffic but is not a network isolation boundary.
Keep firewalld/nginx policy authoritative. `bc250 advanced openwebui` may use an explicit
temporary administrator credential for one invocation, while `init`/package automation can establish
the protected root-only credential documented above. Neither mechanism changes the network boundary.
Agent/coding mode is exclusive and the agent service remains disabled at boot.

The `0.21.0-1` candidate disables Canvas and Artifacts alongside Automations and Calendar in both the container and persisted Open WebUI settings. Applying the package baseline resets all four to disabled.

`0.20.0-6` runtime (DEVICE-accepted, effective controls verified): Open WebUI 0.13.3 defaults Automations and Calendar to enabled. Both are disabled in the Quadlet and in package-owned persisted `application` desired state (`automations.enable` and `calendar.enable`). Validate the effective controls on DEVICE before promoting the runtime.
