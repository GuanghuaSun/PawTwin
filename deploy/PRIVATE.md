# Private RC8.3 station

### Stage 63 memory settings

Set `MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=4194304` for the service only, before launching Python. The container and service unit set these values for glibc. Other allocators can behave differently. For a manual start, prefix the existing command with `env MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=4194304`. Avoid global allocator changes. Measure memory.peak and memory.events for the isolated service, then budget separately for the operating system, proxy, monitoring and temporary files. Check the same workload again on the actual host.

### Render scheduling

Use one station with two workers and six slots. Only the first two waiting jobs can swap. Without an active poster, the second ticket may pass the first if it is a poster and the first is smaller. While a poster occupies a worker, the second ticket can pass if it is smaller. Each waiting ticket is protected after one pass, 180 ms since job creation (including persistence time), or cancellation. This affects only the next available worker and cannot interrupt a running draw. Queue and result checks remain at 24 and 35 seconds. They do not impose hard time limits. The shared gallery cache prefers to evict a large layer over a small one when large layers already occupy more than a third of the budget. The pixel budget applies only to retained layers.

The process keeps up to 56 MiB of RGBA pixel data from verified right-hand gallery layers. Allow extra memory for metadata and active tasks. Left-hand photos, inscriptions, and final JPEGs never enter this cache. Restart after changing installed fonts. Keep PAWTWIN_PRINT_PROFILE unset for normal visitors. It exposes private lab measurements of queueing, claims, CPU time, layout, encoding, bypasses and gallery cache hits to an authorized session. Recovery of a ready ticket exposes just the two standard durations.

### Encrypted print inbox

One station owns the SQLite file. The application encrypts job details, image pixels and finished JPEGs. Queue metadata remains readable. Keep the local filesystem, single process, two render threads, DELETE journal, FULL synchronization, foreign keys and secure deletion. Do not enable multiple application processes against the same state directory.

A caller can collect up to six adjacent operations into one transaction. New jobs wait up to 4 ms to collect work when the writer is free. Claims and completed images use a 1 ms window. Those windows do not bound time waiting for disk or a previous batch. Each callback runs inside its own savepoint. A rejected input rolls back to that savepoint. A database failure rolls back the transaction and reports failure to all its callers. No acknowledgement precedes the commit. Publication still checks identity, revision, state and expiry after sealing the JPEG outside the writer lock.

Keep `PAWTWIN_PRINT_PROFILE` unset for ordinary use. In a local diagnostic run, setting it to 1 also reports each submit and finish group size, time inside SQLite commit, and preparation and lock wait for the completed image. A shared commit can appear in multiple requests. Never sum per-request commit times to estimate disk utilization. Test cold backups only after stopping all writers. Process recovery tests do not simulate power loss or disk corruption.

### Station runtime

The single application process has two render workers and one serialized SQLite writer. It keeps a six-job admission limit and 16 inbox entries. Both workers initialize fonts and the JPEG path with synthetic pixels before readiness. A warm-up failure blocks startup. Never configure two processes against the same state volume. Leave the existing key checks, FULL synchronization, authentication and expiration in place.

By default a print reports wait and render durations. Only during an isolated rehearsal, setting `PAWTWIN_PRINT_PROFILE=1` on the process also returns snapshot, input lock, input seal, remaining admission, dispatch and finalization durations for a newly submitted deferred job to its owner. No profile is stored or replayed from the inbox. Leave it unset for normal use. The dashboard still reads only the local aggregate file.

The application uses JPEG and PNG uploads. At startup it rejects preloaded Pillow expression modules and blocks their normal imports for this process. This restricts a feature path. It cannot patch the installed library or isolate arbitrary Python code. Review [the Pillow advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) again before any release outside a local test.

Use the Linux x86-64 build, the 18 hash-locked wheels and the verified local input archives. Keep the station on loopback. Use one process per state directory and disable core dumps. Use simulated activity and non-sensitive demonstration photos only.

## Local rehearsal

Keep the code, private state and private key in three distinct locations. For a **new, disposable** station, run the following as the ordinary service user from the application directory after installing the runtime and inputs. The command refuses to replace an existing key. Never repeat the initialization for an existing station.

```sh
umask 077
ulimit -c 0
export PAWTWIN_STATE="$HOME/.local/share/pawtwin-59"
export PAWTWIN_KEY_FILE="$HOME/.config/pawtwin-59/key"
python -IB - <<'PY'
from pathlib import Path
import os
p = Path(os.environ["PAWTWIN_KEY_FILE"])
p.parent.mkdir(parents=True, mode=0o700, exist_ok=False)
with p.open("xb") as f:
    f.write(os.urandom(32))
    f.flush()
    os.fsync(f.fileno())
PY
python -Bu -m src.serve55
```

Only the absolute key **path** goes in the environment. The key is 32 raw random bytes in an owner-only regular file (0400 or 0600), one link and no symlinks. Its parent and the separate 0700 state directory must be private and owned by the service user. Keep them outside the application tree. A single key must survive restarts with its volume. On initialization a private `.vault59` marker binds the state to that key. An invalid marker, missing key or old non-empty directory without the marker blocks startup. Stop and investigate. Never remove the marker to bypass the check.

## Supervised service and rollback

The systemd template uses `LoadCredential`. Provision its root-only source outside the release, then check the manager's per-service copy, directory ownership, effective permissions and `%d` expansion on the intended host. For a container mount the private directory read-only at `/run/pawtwin-secret` with the key named `key`, readable only by the service UID. Keep its state volume writable and separate. Do not bake secrets into an image, pass their bytes via environment, or include them in logs or state archives. A disposable demo launcher is unsuitable for preserving a station across launches.

Before switching, stop accepting work, drain accepted jobs, allow downloads, close demo rooms and stop the old process. Initialize fresh state. There is no in-place conversion from old plaintext, automatic rotation or multi-key ring. Never reuse the previous state for a new release. To roll back, stop the new service and restore the previous build with its own matching state in isolation. Do not make a new plaintext copy of private work. An encrypted restore needs an intact state snapshot and its matching key. Keep key custody separate, encrypt backups, test an isolated restore, and document access, retention, revocation and deletion before any live use. For a suspected compromise, isolate the station, stop writes and retire the compromised pair under the incident plan. A lost key cannot recover private fields.

## Check without exporting records

From a second shell with the same state path and account, run `python -IB src/monitor59.py "$PAWTWIN_STATE"`. Exit 0 means no active local alarm, 1 means inspect the reported conditions, and 2 means monitoring is missing, stale or invalid. Inspect service state, local readiness, disk space and queue age before restarting. Bound restart attempts. Do not expose the snapshot, probes or admin controls externally. Arrange an independent watchdog and verified notification route before any real launch.

The snapshot is an overwrite-only aggregate, not an incident archive. Field encryption authenticates selected stored content. IDs, times, status, donation simulation amounts and aggregate counters are visible. It cannot secure a compromised running process, browser downloads, host swap, a snapshot with its key or the integrity of the whole database. Logical expiry does not guarantee physical erasure. Restrict host access and use disk protection and TLS independently.
