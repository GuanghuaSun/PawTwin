# Private RC8.3 container rehearsal

Read [the private state and key instructions](../PRIVATE.md) before starting a container. The image launches `src.serve55` as PID 1 with one Uvicorn process. Keep its listener on the internal loopback. Requests use short-lived room state, so independent application workers and replicas cannot safely serve the same room. The process handles SIGTERM and should finish its outstanding work before the container is removed. Use at least 45 seconds for the stop deadline. Test readiness separately from liveness.

This recipe exercises a disposable three-role station on Linux amd64. Every request stays inside the container. There is no listening port on the host. Use a **dedicated, disconnected Docker engine** with BuildKit, local image storage and CPU and memory cgroup support. The command examples assume that the operator already has an isolated engine. They do not install Docker, change any service or publish an image.

## 1. Gather the external inputs

Use an authorized local cache. The source archive includes the recipe and checksums. Keep the following files outside the checkout.

- Load the official `python:3.14.4-slim-trixie` linux/amd64 image into the private engine from a trusted offline export. The [Dockerfile](Dockerfile) pins the platform manifest digest `sha256:2409290aa375de35f6492db84c700067d5c4c2aacfaf770c155d7528fb68bcf1`. The private build uses no earlier PawTwin image.
- Point `WHEELHOUSE` at the 18 exact wheel archives listed in [packages.json](../packages.json). The [CPU and ASGI lock](../requirements-linux-amd64.lock) pins their hashes. See the [dependency guide](../dependencies.md).
- Point `FONTROOT` at a local directory containing the eight paths in `FONTS` in [prepare50.py](prepare50.py), starting with `usr/share/`. Extract the following Ubuntu packages into a private staging area. Select only the listed font files and matching notices. The staging tool checks every selected file and notice against SHA-256. The original licensing files remain in the image under `/usr/share/doc/`.

| Ubuntu archive | SHA-256 |
|---|---|
| fonts-dejavu-core_2.37-8build1_all.deb | `f4606b12eb41ddf7932d3a1ebc2019f9bbf90d0824943a2dc0c77a00f43019f2` |
| fonts-dejavu-extra_2.37-8build1_all.deb | `4ace5d598c94873a989611744ff99d0697e0c33ffa617b9a478bee16245524f9` |
| fonts-dejavu-mono_2.37-8build1_all.deb | `bf5ad873961972ea8f1299ef99c1854715e68d9aa798830fb78c5b222ddeb4b9` |
| fonts-noto-cjk_20240730+repack1-1build1_all.deb | `be378a571b8f49b4b9146f7d13b31990950d35ee3e0bf1999f554c3ed5670dc0` |

- Set `PACKS` to the private directory holding `app-photos.zip` and `pawtwin-dinov2-small.zip`. See the [reconstruction guide](../../origins/README.md), the [photography credits](../notices/PHOTO-CREDITS.md) and the [model notice](../notices/README.md). The independent test photos are unnecessary for this smoke test. The 64 demo images, catalog, two provenance files and checkpoint stay outside the image. Read the [third-party scope](../../THIRD_PARTY.md) before preparing copies. Any distribution needs a separate review of the base OS, interpreter, dependencies, fonts, model and photographs.

## 2. Stage and build offline

Run Bash from the source root with Python 3.11 or newer on the host. Set `PROOF_HOST` explicitly to a disposable private Unix socket. Disconnect the engine itself from the internet before building. The Docker build network flag controls build steps, while a builder may still use its own network to resolve a base image.

```bash
set -euo pipefail
: "${PROOF_HOST:?Set the isolated Docker socket URL}"
: "${WHEELHOUSE:?Set the wheel directory}"
: "${FONTROOT:?Set the local root of the font tree}"
: "${PACKS:?Set the verified input pack directory}"
[[ "$PROOF_HOST" == unix:///* ]]
d=(docker --host "$PROOF_HOST")
umask 077
work="$(mktemp -d /var/tmp/pawtwin-rc8.XXXXXXXX)"
python3 -I -B deploy/container/prepare50.py --wheels "$WHEELHOUSE" \
  --fonts "$FONTROOT" --target "$work/context"
python3 -I -B scripts/inputs41.py app --root "$work/runtime" --packs "$PACKS"
chmod -R a+rX "$work/runtime/data" "$work/runtime/models"
sha256sum "$work/context/manifest.json"
"${d[@]}" build --network=none --pull=false --platform=linux/amd64 \
  --build-arg=SOURCE_DATE_EPOCH=1798243200 -t pawtwin:rc83-local-proof "$work/context"
```

The staging directory uses an explicit source list. A changed dependency, wheel or font fails validation. A changed source inventory requires review of that list. The build installs offline wheels through a temporary BuildKit mount. The image includes the installed packages and notices, the app, its numeric checks and the runtime verifier. The verifier checks every pinned package notice and renders four CJK glyphs to test font coverage. The restrictive permissions on `$work` keep the extracted private inputs inaccessible to other host users. Use the manifest hash to compare inputs across runs. Different engines may serialize image metadata differently.

## 3. Exercise both model paths

Use a fresh private station for each run. The check creates one synthetic visitor, runs two example photos, compares the ordered results and scores with the local reference and exercises a fictional per-pet ledger. It closes only its own room. Do not reuse the smoke command against a shared service.

```bash
run_proof() (
  set -euo pipefail
  local models="$1"
  shift
  cid="$("${d[@]}" run --detach --pull=never --network=none --read-only \
    --cap-drop=ALL --security-opt=no-new-privileges:true --pids-limit=128 \
    --cpus=2 --memory=2g --memory-swap=2g \
    --tmpfs=/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777 \
    --mount="type=bind,source=${KEYDIR:?Set a private UID 10001 directory with a 32-byte key file},target=/run/pawtwin-secret,readonly" \
    --tmpfs=/state:rw,noexec,nosuid,nodev,size=128m,uid=10001,gid=10001,mode=0700 \
    --mount="type=bind,source=$work/runtime/data,target=/app/data,readonly" \
    --mount="type=bind,source=$models,target=/app/models,readonly" \
    "$@" pawtwin:rc83-local-proof)"
  trap '"${d[@]}" rm --force "$cid" >/dev/null' EXIT
  for attempt in {1..150}
  do
    status="$("${d[@]}" inspect --format '{{.State.Health.Status}}' "$cid")"
    if [[ "$status" == healthy ]]
    then
      "${d[@]}" exec "$cid" python -IB /opt/pawtwin/check50.py smoke
      "${d[@]}" stop --signal=SIGTERM --time=45 "$cid"
      [[ "$("${d[@]}" inspect --format '{{.State.ExitCode}}' "$cid")" == 0 ]]
      exit 0
    fi
    sleep 1
  done
  echo "Readiness timeout" >&2
  exit 1
)
run_proof "$work/runtime/models"
mkdir -m 755 "$work/runtime/empty"
run_proof "$work/runtime/empty" --env=PAWTWIN_HSV_DRILL=1
```

The primary check requires 68 matching inputs, HTTP 200 from `/readyz`, both models and 12 reference positions. The deliberate missing-model drill requires a completely empty, read-only model directory, 67 matching inputs, an available HSV service, HTTP 503 from `/readyz` and six reference positions. A substituted checkpoint never qualifies. Docker health uses `/healthz` for availability. Check strict readiness separately before claiming DINOv2 is usable.

The image runs as UID and GID 10001. Room databases and vector caches live on temporary memory-backed mounts. Removing the container drops that state. Close the disposable engine and discard its private scratch directory and the separate `$work` directory when finished. A short smoke test does not establish long-term capacity, public network readiness, financial processing or user demand.

## 4. Decide whether to advance

Keep the image private. Preserve the build manifest, image ID and aggregate test result for the exact source revision under review. Stop on any digest mismatch, unexpected fallback, incorrect simulated balance or missing credit. Review the trusted inputs before rebuilding. A healthy Docker status by itself permits HSV fallback.

This disconnected profile has no browser URL. The [separate HTTPS review](../edge/README.md) covers a host process behind a gateway. Its loopback address belongs to a different network namespace. Combining these profiles would require a separate private upstream design and new end-to-end tests for routing, authorization, storage, resource limits, rollback and certificate handling. Never expose the application port directly.
