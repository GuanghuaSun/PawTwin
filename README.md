# PawTwin | A letter from your pet’s look-alike

**1.0.0-rc.8.3** · English and 简体中文 · CPU only · Local candidate based on `v1.0.0-rc.8.2+licensed.1`

When Milo meets Maple, two look-alike cats start a correspondence. Choose one of three look-alikes, explore what changed the match, save a printable keepsake and send a note. Try it without a pet by opening the mailbox directly. Follow a voluntary gift from a fictional animal’s case to a staff worksheet, reviewer decision and visible balance. **RM0 charged. RM0 received.**

[Try the roles](JUDGE.md) · [Run the analysis](notebooks/PawTwin-Shortlist-Lab.ipynb) · [Writeup](WRITEUP.md) · [Shelter pilot](PILOT.md) · [Release scope](SCOPE.md)

© 2026 Guanghua Sun · [MIT for original software](LICENSE) · [CC BY 4.0 for original writing and letters](LICENSE-DOCS.md) · [Other materials](THIRD_PARTY.md)

**For private testing only.** Keep this build on loopback. It has no public endpoint. Host review and a Pillow security update are still pending.

## Start here

**To inspect the science**, run [Shortlist Lab](notebooks/README.md) on CPU without network access or attached data. It computes HSV from synthetic pixels, ranks measured real-photo scores, compares paired queries and applies a simulated case cap. The independent image-level workflow needs the authorized pictures and weights.

**To test fresh inputs**, use Linux x86-64 with CPython 3.14 and a regular user. Prepare the [18 locked wheels](deploy/dependencies.md) and [two application packs](origins/README.md) outside the checkout. Follow the [offline quick start](deploy/LOCAL.md). Set `WHEELHOUSE` and `PACKS` to their absolute directories. From this checkout run

```bash
python3.14 -IB scripts/local_demo.py --wheels "$WHEELHOUSE" --packs "$PACKS" --check
python3.14 -IB scripts/local_demo.py --wheels "$WHEELHOUSE" --packs "$PACKS"
```

Open [the local preview](http://127.0.0.1:8739/) once ready. Choose **Start a private demo**, then **Open owner view**. Leave the role selector open. The [walkthrough](JUDGE.md) follows Maple through all three roles. Ctrl+C removes the temporary working copy. The application never downloads a model or a photograph.

**For operators**, use the [disconnected Docker rehearsal](deploy/container/README.md) or inspect the separate [HTTPS profile](deploy/edge/README.md). Both are for private testing. The app has no organization accounts or real payment processor.

## What happens when a photo changes?

The first three portraits are the suggestions a visitor sees. How many of those portraits survive a minor edit? For each of 20 photos outside the four demo examples, we searched the same-species gallery twice with each method. We counted the original three portraits that also appeared after the edit, regardless of order. Each row has 60 possible returns per method.

| Edit | DINOv2 | HSV color | More returns with DINOv2 / tie / more with HSV, by photo |
|---|---:|---:|---:|
| Brightness × 1.2 | 58 | 25 | 18 / 2 / 0 |
| Center crop to 90% of each side | 54 | 54 | 5 / 10 / 5 |
| JPEG quality 55 | 58 | 58 | 2 / 16 / 2 |
| Long edge reduced to 160 pixels | 51 | 59 | 1 / 11 / 8 |

Two equal totals can hide different experiences. For the 90% crop, the two methods retained different counts on ten pictures even though both totals are 54. A thumbnail can keep the first suggestion while changing the others. This is why the app warns about enlargement. We kept the choice of method in the visitor’s hands.

The [offline analysis](notebooks/PawTwin-Shortlist-Lab.ipynb) reconstructs the first two rows from measured similarities. The separate [image test](scripts/check_photos.py) also examines JPEG, thumbnails and occlusion. In 4 of 80 quadrant probes a new search would put a portrait outside the original three first. The interactive explanation holds the three candidates fixed. It cannot tell you which animal a person would prefer.

## What happens when many people choose one pet?

Ten hypothetical RM20 offers would leave RM184 for care if every case had enough space. A single case capped at RM50 net can accept only two of those whole offers. That leaves RM36.80. If each offer independently samples one of the 20 queries uniformly with replacement, then picks one of its three portraits uniformly, the expected net is RM181.37. Nine offers under that same policy yield RM163.71. All cases start empty and share a ledger in this calculation. In the app, demo rooms are separate. A full case never redirects a gift.

Try the [three roles](JUDGE.md) to see how a reviewed expense appears on a letter. A volunteer can verify the simulation with the [rehearsal plan](PILOT.md). Actual giving, return visits and shelter staffing remain open questions. The [writeup](WRITEUP.md) explains the operating assumptions and experimental limits.

## What changes when you select a portrait

- **One verified gallery.** Frozen DINOv2 ViT-S/14 runs on the CPU and produces 384 values per image. The app compares normalized vectors within species. The 192-bin HSV histogram provides a color baseline and fallback. Tap the photo to place a square over the intended pet. If the print selection has a short edge below 256 pixels, DINOv2 must enlarge it before cropping. A reminder suggests replacing a thumbnail with an original or reducing the crop. It never changes the selected model. The gold box shows the DINOv2 field. The explanation masks one quadrant at a time and measures score changes for the existing shortlist. The same pet ID follows the selected match into the studio, correspondence and case record.
- **Two ways to keep a memory.** The studio produces personalized postcard, poster and phone wallpaper JPEGs. The pen pal view produces downloadable PNG letters in English or Chinese. After a simulated expense passes review, the reader can add a care stamp to a letter. The stamp carries no amount, order ID or payment claim. A prompt, the recipient and the turn select a prewritten reply. Free text receives a general response. A public story code on the saved PNG can continue a chapter in a new room without carrying over the old nickname, messages, gifts or subscription. Fast-forward demonstrates scheduled letters in the room without sending email or charging a card.
- **Three permissions.** Each tab gets a role credential. The server checks it on every action. One tester controls the role selector. A real shelter would require separate authenticated staff and reviewer accounts. The owner session may expire after 15 idle minutes. Room expiry applies independently of the simulated case clock.
- **Two ledgers in one room.** The shared fund reconciles monthly totals and a separate feeding log. Pet-specific gifts reserve space against a net cap. Staff enter the simulated net amount for each order, then draft expenses or closure. The server checks the exact quote and revision. A real deployment would need independent evidence of settlement. Reviewers can approve or reject a draft. Only approved expenses change the balance. The case endpoint `POST /pals` uses the same room access checks as the studio. The office response excludes private correspondence.

Use only authorized images without personal details. The server processes a photo copy in session memory and temporarily saves print inputs and results as described above. Room records include nicknames, messages, simulated amounts and status. Close the room with **End and delete**. Downloads remain on your device and may include your chosen name and message. Keep the app on loopback.

## Running the local service

RC8.3 uses a single Uvicorn ASGI process on IPv4 loopback. CPU and SQLite work run in a bounded thread pool. Uploads, readiness checks and room cleanup have separate controls. The analysis notebook is unchanged. This build also tests how thumbnail resizing, JPEG compression and partial occlusion affect the rankings.

The app moves photo preparation into a short-lived, same-origin browser worker when supported. A local canvas fallback handles missing capabilities, failures or timeouts. Both paths send a bounded, redrawn PNG without the original file name or EXIF.

The studio keeps the three unrounded DINOv2 scores with an in-memory crop fingerprint and model generation until the first successful explanation, edit, reset or expiry. They are neither sent to the browser nor stored in the ledger. A changed crop, model or candidate order triggers a fresh baseline. The four original occlusion probes, HSV and the display precision are unchanged.

Keep the single locked Uvicorn process on loopback. Use a new private state directory and an external file holding 32 random bytes. Missing or invalid keys block startup. Never start this version on the old plaintext directory. Close the original demo rooms and drain unclaimed work first.

Two print workers share six admission slots. Each draws an in-memory synthetic sample before readiness. The SQLite inbox commits encrypted print inputs before acknowledgement. Warm-up adds startup work. See [local operating limits](deploy/PRIVATE.md) before using the station.

AES-256-GCM protects selected RGB pixels, print details, completed JPEGs, pen-pal nicknames and custom notes, and shared fund monthly drafts, published reports and review history in SQLite. Individual case drafts stay hidden from supporters until approval. Case categories, order status, amounts, IDs, timestamps, authorization digests and catalog vectors remain in plain text. Use non-sensitive demo material only. Unclaimed prints expire after at most ten minutes or at room expiry. Keep the original tab open until the image arrives. Renewal cancels unclaimed work. Offline expiry runs at next startup. Local statistics live in a private monitor59.json file. See [operations](deploy/PRIVATE.md).

The local deployment candidate uses setuptools 84.2.1. The station blocks ordinary imports of Pillow's optional ImageMath modules. Pillow 13.0.0 itself is still subject to [an upstream advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Keep the review open until there is an appropriate remediation and a new release check.

## Manual installation for image-level work

Run the remaining shell examples from the directory containing this README. Use Linux x86-64 with CPython 3.14, venv, pip, system fonts and SQLite. The locked application wheels require glibc 2.34 or newer. The separate notebook environment needs glibc 2.34 or newer. Keep the environment and temporary state on the Linux filesystem.

The source tree omits gallery images, weights, wheels, room data and private experiments. Obtain authorized copies of `app-photos.zip` and `pawtwin-dinov2-small.zip` for the app. The full experiment also uses `pawtwin-commons32.zip`. To reconstruct the archives from the 84 authorized originals and unchanged checkpoint, follow the [rebuild instructions](origins/README.md). Once the two notebook packs exist, use the same output directory to build the app pack.

```bash
python3.14 -IB origins/app_pack.py --inputs "$output/inputs" --packs "$output/packs"
```

Use a fresh disposable copy of the source. This manual path installs verified inputs into that copy. Set `WHEELHOUSE` to the absolute path to the [locked application wheels](deploy/dependencies.md) and `PACKS` to the absolute path to the reviewed archives. The installation below uses local files only.

```bash
set -euo pipefail
umask 077
: "${WHEELHOUSE:?Provide the wheel directory}"
: "${PACKS:?Provide the archive directory}"
work="$(mktemp -d /var/tmp/pawtwin.XXXXXXXX)"
python3.14 -m venv "$work/app"
py="$work/app/bin/python"
"$py" -I -B -m pip --isolated install --no-index --no-cache-dir \
  --only-binary=:all: --require-hashes --find-links "$WHEELHOUSE" \
  -r deploy/requirements-linux-amd64.lock
"$py" -I -B -m pip check
"$py" -I -B scripts/inputs41.py app --packs "$PACKS"
"$py" -B -m unittest discover -s tests -v
"$py" -I -B scripts/verify_app41.py
export PAWTWIN_DINO_BACKEND=torch
export PAWTWIN_STATE="$work/state"
mkdir -m 700 "$work/secret"
export PAWTWIN_KEY_FILE="$work/secret/key"
"$py" -IB -c 'import os, pathlib; os.umask(0o077); pathlib.Path(os.environ["PAWTWIN_KEY_FILE"]).open("xb").write(os.urandom(32))'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=4194304 "$py" -B -m src.serve55
```

The installer checks 68 application inputs. On subsequent runs omit `--packs "$PACKS"` to check the installed files. In a second terminal, run `curl -fsS http://127.0.0.1:8739/readyz`. Strict readiness requires both retrieval methods and working storage. Only an intentional HSV drill may start without the model. An HSV-only service may pass `/healthz` while failing `/readyz`. Open [the standalone preview](http://127.0.0.1:8739/) and use the [walkthrough](JUDGE.md). To change the standalone port, set both `PAWTWIN_PORT` and `PAWTWIN_PUBLIC_PORT` to the same unused port before starting the server. Stop with Ctrl+C.

## Verify retrieval and the two notebook scopes

The application smoke test uses four examples on a temporary HTTP server. To compare all 24 inputs against the [frozen retrieval reference](tests/reference41.json), stop the standalone server and run these commands in the same shell. Use a fresh input destination.

```bash
"$py" -I -B scripts/inputs41.py notebook --packs "$PACKS" --root "$work/input"
"$py" -I -B scripts/verify_app41.py --input "$work/input"
```

Across two methods, three positions and 24 queries, the comparison covers 144 ranked positions. The HTTP score tolerance is 0.00006 to allow for rounding. Use the role walkthrough to check letters, the two funds and reviewer decisions.

- `"$py" -IB scripts/check_framing.py` builds 30 two-animal scenes from the application gallery and compares the original results with a square selection over each known source. These are constructed diagnostics with two related targets per scene.
- `"$py" -IB scripts/check_photos.py --input "$work/input"` verifies the inputs and measures JPEG compression, thumbnail resizing and the four explanation masks. Provide the [complete offline input set](THIRD_PARTY.md) separately. The last line contains scalar measurements, reference IDs and a summary. No photo or vector is exported.
- `node scripts/check_entry.mjs` verifies the five concentration scenarios against the ranking reference, a separate dynamic program and controlled score changes. Use Node 22 or later. This includes equal choice among the first three, an additional sensitivity check beyond the Notebook.
- `python3.14 -IB scripts/verify_capacity.py` calls the restricted ledger in memory and independently enumerates the distribution of accepted gifts in four hypothetical scenarios. Add `--report /path/to/pawtwin-shortlist.json` to compare with the analysis notebook.
- The [image experiment](notebooks/pawtwin_rc5.ipynb) independently computes embeddings and scores. Follow the [notebook instructions](notebooks/README.md) to rebuild all 14,640 measurements. For the packaged analysis notebook, compare the numerical report to the digest in the [replay guide](notebooks/README.md). This comparison cannot establish public visibility or verify upstream image processing.

## Distribution

See the [release scope](SCOPE.md), [external material register](THIRD_PARTY.md) and [photo source addendum](origins/RIGHTS.md). Keep any user data, runtime state, photographs, weights and virtual environments outside the source archive. Use the [terms for mixed files](SCOPE.md) when reusing a story or a notebook. No public service, partnership or contest submission is implied.
