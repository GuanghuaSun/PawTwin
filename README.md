# PawTwin | A letter from your pet’s look-alike

**1.0.0-rc.8.2** · English and 简体中文 · CPU only · Source edition `v1.0.0-rc.8.2+licensed.1`

© 2026 Guanghua Sun · [MIT for original software](LICENSE) · [CC BY 4.0 for original writing and letters](LICENSE-DOCS.md) · [Other materials](THIRD_PARTY.md)

RC8.2 moves photo preparation into a short-lived, same-origin browser worker when supported. A local canvas fallback handles missing capabilities, failures or timeouts. Both paths send a bounded, redrawn PNG without the original file name or EXIF. The ranking model, interface, study and fictional cases are unchanged from RC8.

Give Milo a photo and he can find a pen pal. Choose one of three look-alikes, explore what changed the match, save a printable keepsake and send a note. Try it without a pet by opening the mailbox directly. Follow a voluntary gift from a fictional animal’s case to a staff worksheet, reviewer decision and visible balance. **RM0 charged. RM0 received.**

[Try the roles](JUDGE.md) · [Run the analysis](notebooks/PawTwin-Shortlist-Lab.ipynb) · [Writeup](WRITEUP.md) · [Shelter pilot](PILOT.md) · [Release scope](SCOPE.md)

## Start here

**To inspect the science**, run [Shortlist Lab](notebooks/README.md) on CPU without network access or attached data. It computes HSV from synthetic pixels, ranks measured real-photo scores, compares paired queries and applies a simulated case cap. The independent image-level workflow needs the authorized pictures and weights.

**To test fresh inputs**, use Linux x86-64 with CPython 3.14 and a regular user. Prepare the [12 locked wheels](deploy/dependencies.md) and [two application packs](origins/README.md) outside the checkout. Follow the [offline quick start](deploy/LOCAL.md). Set `WHEELHOUSE` and `PACKS` to their absolute directories. From this checkout run

```bash
python3.14 -IB scripts/local_demo.py --wheels "$WHEELHOUSE" --packs "$PACKS" --check
python3.14 -IB scripts/local_demo.py --wheels "$WHEELHOUSE" --packs "$PACKS"
```

Open [the local preview](http://127.0.0.1:8739/) once ready. Choose **Start a private demo**, then **Open owner view**. Leave the role selector open. The [walkthrough](JUDGE.md) follows Maple through all three roles. Ctrl+C removes the temporary working copy. The application never downloads a model or a photograph.

**For operators**, use the [disconnected Docker rehearsal](deploy/container/README.md) or inspect the separate [HTTPS profile](deploy/edge/README.md). Both are for private testing. The app has no organization accounts or real payment processor.

## Manual installation for image-level work

Run the remaining shell examples from the directory containing this README. Use Linux x86-64 with CPython 3.14, venv, pip, system fonts and SQLite. The locked application wheels require glibc 2.28 or newer. The separate notebook environment needs glibc 2.34 or newer. Keep the environment and temporary state on the Linux filesystem.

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
"$py" -B -m src.run39
```

The installer checks 68 application inputs. On subsequent runs omit `--packs "$PACKS"` to check the installed files. In a second terminal, run `curl -fsS http://127.0.0.1:8739/readyz`. Strict readiness requires both retrieval methods and working storage. A degraded HSV-only service may pass `/healthz` while failing `/readyz`. Open [the standalone preview](http://127.0.0.1:8739/) and use the [walkthrough](JUDGE.md). To change the standalone port, set both `PAWTWIN_PORT` and `PAWTWIN_PUBLIC_PORT` to the same unused port before starting the server. Stop with Ctrl+C.

## What the components share

- **One verified gallery.** Frozen DINOv2 ViT-S/14 runs on the CPU and produces 384 values per image. The app compares normalized vectors within species. The 192-bin HSV histogram provides a color baseline and fallback. Tap the photo to place a square over the intended pet. The gold box shows the DINOv2 field. The explanation masks one quadrant at a time and measures score changes for the existing shortlist. The same pet ID follows the selected match into the studio, correspondence and case record.
- **Two ways to keep a memory.** The studio produces personalized postcard, poster and phone wallpaper JPEGs. The pen pal view produces downloadable PNG letters in English or Chinese. A prompt, the recipient and the turn select a prewritten reply. Free text receives a general response. A public story code on the saved PNG can continue a chapter in a new room without carrying over the old nickname, messages, gifts or subscription. Fast-forward demonstrates scheduled letters in the room without sending email or charging a card.
- **Three permissions.** Each tab gets a role credential. The server checks it on every action. One tester controls the role selector. A real shelter would require separate authenticated staff and reviewer accounts. The owner session may expire after 15 idle minutes. Room expiry applies independently of the simulated case clock.
- **Two ledgers in one room.** The shared fund reconciles monthly totals and a separate feeding log. Pet-specific gifts reserve space against a net cap. Staff verify orders and draft expenses or closure. Reviewers can approve or reject a draft. Only approved expenses change the balance. The case endpoint `POST /pals` uses the same room access checks as the studio. The office response excludes private correspondence.

Use only authorized images without personal details. The server processes a photo copy in session memory. Room records include nicknames, messages, simulated amounts and status. Close the room with **End and delete**. Downloads remain on your device and may include your chosen name and message. Keep the app on loopback.

## Verify retrieval and the two notebook scopes

The application smoke test uses four examples on a temporary HTTP server. To compare all 24 inputs against the [frozen retrieval reference](tests/reference41.json), stop the standalone server and run these commands in the same shell. Use a fresh input destination.

```bash
"$py" -I -B scripts/inputs41.py notebook --packs "$PACKS" --root "$work/input"
"$py" -I -B scripts/verify_app41.py --input "$work/input"
```

Across two methods, three positions and 24 queries, the comparison covers 144 ranked positions. The HTTP score tolerance is 0.00006 to allow for rounding. Use the role walkthrough to check letters, the two funds and reviewer decisions.

- `"$py" -IB scripts/check_framing.py` builds 30 two-animal scenes from the application gallery and compares the original results with a square selection over each known source. These are constructed diagnostics with two related targets per scene.
- `python3.14 -IB scripts/verify_capacity.py` calls the restricted ledger in memory and independently enumerates the distribution of accepted gifts in four hypothetical scenarios. Add `--report /path/to/pawtwin-shortlist.json` to compare with the analysis notebook.
- The [image experiment](notebooks/pawtwin_rc5.ipynb) independently computes embeddings and scores. Follow the [notebook instructions](notebooks/README.md) to rebuild all 14,640 measurements. A previous numerical replay on Kaggle tested a different file. No hosted run of this edition is claimed.

## Distribution

See the [release scope](SCOPE.md), [external material register](THIRD_PARTY.md) and [photo source addendum](origins/RIGHTS.md). Keep any user data, runtime state, photographs, weights and virtual environments outside the source archive. Use the [terms for mixed files](SCOPE.md) when reusing a story or a notebook. No public service, partnership or contest submission is implied.
