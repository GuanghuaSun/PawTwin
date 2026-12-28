# PawTwin RC8 | Offline review of the HTTPS profile

This local template also admits the Pen Pals UI, framing and chapter controls, the 60 catalog photo previews and the role-scoped POST to `/pals`. Check these routes again before a hosted release. Earlier RC5 runtime measurements do not certify this profile.

These files describe a short, single-host simulation. The [application](../../README.md) already contains the same room countdown and privacy notices for both entry paths. Use the reviewed tree directly. No overlay, private launcher or source patch is needed. The application has no real payment processor. One operator can open every role in a room.

## Review locally

From the checkout root, use Python 3.14 and a Linux shell. The renderer uses the standard library. It checks the exact bytes of the [nginx template](nginx.conf.in), [application unit](pawtwin.service) and [gateway unit](pawtwin-edge.service) before substituting literal values. It never reads keys, opens sockets, changes installed configuration or starts a service.

```bash
set -euo pipefail
umask 077
candidate="$(mktemp -d /var/tmp/pawtwin-review.XXXXXXXX)"
python3.14 -IB deploy/edge/render.py
python3.14 -IB deploy/edge/render.py --render > "$candidate/nginx.conf"
python3.14 -IB deploy/edge/render.py --verify "$candidate/nginx.conf"
```

The default candidate listens on `127.0.0.1:9443` with TLS for `pawtwin.test` and forwards HTTP to `127.0.0.1:8739`. Verification compares every byte against a fresh render using the same arguments. This check covers template integrity and substitution only. It does not verify DNS, a live certificate, OS permissions, installed services or network reachability. Verify the complete checkout against a trusted release manifest first. Keep generated files outside version control.

## Host layout for a separately approved rehearsal

| Component | Assumptions |
|---|---|
| Host | Dedicated IPv4 Linux host with systemd, cgroup v2, a private runtime filesystem and maintained nginx with TLS support. Review package security updates and test on the exact target. |
| Application | A single `pawtwin` process runs `python -B -u -m src.serve55` from `/opt/pawtwin/current` with the locked environment at `/opt/pawtwin/venv`. Keep the tree and environment administrator-owned and read-only to the service. Prepare [authorized inputs](../../THIRD_PARTY.md) separately. The unit verifies the inputs before startup, so missing weights block startup. |
| State | Only the application writes `/var/lib/pawtwin` and `/run/pawtwin-app`. Room ledgers and the vector cache are separate from source. Keep one writer. Stop new rooms and drain active sessions before changing versions. |
| Gateway | A separate `pawtwin-edge` account reads `/etc/pawtwin-edge/nginx.conf`, `fullchain.pem` and `key.pem` from that directory. Limit private-key access to the administrator and gateway group. Use mode 0640 for the key. Keep the private runtime path `/run/pawtwin-edge` on temporary storage. Never package credentials. |
| Isolation | Both accounts need separate groups and disabled interactive login. The unit files request a 1280 MiB application cap and a 128 MiB gateway cap. Confirm actual resource, IP and file restrictions on the host. Budget extra memory for the OS. |

Only a separately approved external preview may use `--external-preview` together with `--prerequisites-confirmed`, a dedicated lower-case DNS name via `--host` and `--port 443`. This produces an IPv4 all-interface candidate. Those flags record an operator decision and cannot establish ownership or permission. Require a controlled domain, trusted certificate and tested renewal, private management access, default-deny host and provider firewalls, and a reviewed release and rollback plan. Keep the upstream port private. Do not add an alternate HTTP listener, proxy chain, CDN or shared hosting without a new review.

## Acceptance and failure handling

1. Keep external traffic closed. Validate service syntax with `systemd-analyze verify` on a prepared host with the expected executable paths. Validate the rendered configuration with `nginx -t` in an isolated context with the matching certificate and protected runtime directory. Do not enable either unit during a source review.
2. Check that only the intended host and HTTPS origin reach the gateway. API calls require JSON. Requests with query strings and direct access to health probes are blocked. The gateway limits creation, concurrent requests and request sizes. The upload ceiling is 20,975,616 bytes including the JSON envelope and base64. The control limit is 4,096 bytes.
3. Check `/readyz` on the private upstream. Wait for both methods and storage to be ready. Unit ordering alone cannot establish readiness. Verify a sample search, postcard, simulated gift, rejected self-approval, separate approval and receipt. Confirm the ledger survives an application restart, old role grants are revoked, and closing the room removes its records.
4. Keep role links, headers, photos, IP addresses and request bodies out of telemetry. The gateway suppresses access logs and forwarding of arbitrary request headers. Check temporary files, swap, crash reports, backups and provider logging separately. Rooms expire after 30 minutes by default. Deletion does not erase downloaded cards or guarantee media sanitization.
5. Halt admission on isolation failures, privacy incidents or inconsistent payment messaging. Retain only redacted diagnostics. Roll back source, environment, inputs and configuration together after checking state compatibility. Remain offline if no validated rollback exists.

The template and units are review material. No certificate, deployment account or running endpoint is included.
