# PawTwin | Will the same three portraits survive a brighter photo?

## Start with the analysis notebook

Both notebooks include their own notices. See [MIT for original code](../LICENSE) and [CC BY 4.0 for original prose](../LICENSE-DOCS.md). The RC8.2 licensed edition adds a Markdown notice to Shortlist Lab. Its 21 executable cells are unchanged.

Use [Shortlist Lab](PawTwin-Shortlist-Lab.ipynb) for a **CPU Run All with no attached inputs and no internet**. The 21 code cells use Python 3.10+, NumPy, Pillow 9.1+ and IPython. No API credentials or model download are necessary. The last cell writes `pawtwin-shortlist.json` in the current working directory.

- Change the wall behind a generated cat or dog. Follow the actual HSV fallback from pixels to three suggestions. The drawings are a controlled demonstration.
- Rebuild rankings for real photos from 14,640 measured scalar similarities. Inspect both models’ errors, check 144 original positions and compare perturbations on 20 separate queries. The measured table is embedded as numeric literals. DINOv2 inference took place separately.
- After brightening, the mean paired difference was 1.65 retained suggestions in favor of DINOv2. The 95% percentile interval was 1.30 to 2.00. The mild crop gave a zero gap and a range from −0.30 to +0.30. Each unit represents one query with both methods. These estimates describe this gallery and the sampled queries. They cannot establish personal preference.
- Stress-test the RM50 per-animal cap. Ten hypothetical RM20 gifts need at least five eligible cases. Sampling the 20 measured DINOv2 first positions with replacement gives an expected RM176.07 under the notebook’s choice rule. Sending all attempts to one case leaves only RM36.80 in whole RM20 gifts. Neither figure measures demand.

From the repository root, use `python3.14 -IB scripts/verify_capacity.py --report /path/to/pawtwin-shortlist.json` to verify these four scenarios against an in-memory ledger and an independent combinatorial count. The simulation pools hypothetical intentions across visitors. The live demo code isolates every tester in a separate room.

The clean file has SHA-256 `f16eb1e31926c8114938e2556eb255f5d9586d120140ea34755ac5b8b965048f`. The numerical report uses the same format across both offline rehearsals and has SHA-256 `63224ac647d65c6b780cd2b69937c3aa4ca7835202cb1704245153c4f22161e2`. Reformatting JSON can change its file hash. Check parsed values before diagnosing numerical drift. A private Kaggle draft produced a matching numerical export. Local replay alone cannot prove the identity of the hosted source, a saved public version or an end-to-end rerun of DINOv2. Verify the attached version and its output separately.

Entry build 1 retains both notebooks without changes. The [additional image tests](../README.md#verify-retrieval-and-the-two-notebook-scopes) require the complete authorized inputs. Its staff worksheet also tests equal choice among the three suggestions for each of the 20 queries. Run `node scripts/check_entry.mjs` at the project root to compare the five worksheet scenarios with an independent count.

## Optional independent check from original images

To validate the table itself, use the approved local packets and the locked local Python 3.14 environment in **Local CPU replay** below. From the source root, run the following after setting up `py` and `work` in that section. Use an unused output directory outside the checkout and input roots.

```bash
"$py" -IB scripts/rebuild_scores.py --inputs "$work/input" --output "$work/scalars"
```

The [rebuild tool](../scripts/rebuild_scores.py) checks the two notebook files and the 90 input digests. It runs the frozen eight image-level cells and collects all candidate scores on the way through the original ranker. It parses the analysis table as data, then compares scores by edit, species, query, method and candidate. It writes only `observations.json` and `rebuild.json`. Neither file is needed by Shortlist Lab.

The maximum permitted absolute error is 0.000001 for float32 DINOv2 scores and 0.000000000001 for float64 HSV scores, with no relative tolerance. These are engineering limits on raw cosine scores before UI rounding. They are each smaller than half the narrowest adjacent gap through rank four in the corresponding reference. The tool also requires exact agreement on all 1,464 top-three positions across 488 searches and all 360 known source ranks. Even a tiny error cannot excuse a rank change. A tolerated numerical difference is recorded separately from byte identity. The expected scalar table has SHA-256 `93c14e06fd24af1e645f75f9b1023a3916d859524230d310db2af478741f303f`.

The following archived workflow describes the separate photo-level experiment. Its asset permissions, input requirements and historical license notices apply to that workflow. Check release scope separately for new material.

# PawTwin | Reproduce the RC5 retrieval experiment

[Open the clean notebook](pawtwin_rc5.ipynb). Its eight Python cells contain the complete CPU inference and evaluation code. It uses a frozen DINOv2 model, a color histogram baseline and licensed images. It makes no external requests, imports no application modules and trains no model. A successful local replay leaves the hosted Kaggle check outstanding.

## Two input folders

The source does not contain photo or model bytes. See the [input distribution plan](../origins/README.md). Use approved copies of both inputs. Keep every path under each package root and verify the [90 file digests](inputs.sha256) before the run. Identify the two versions by their SHA-256 digests below. If a host repacks files, check the extracted files individually.

| Folder | Contents |
|---|---|
| `pawtwin-commons32/` | 60 gallery photos, four examples, 20 test photos, the reduced catalog, attribution and source notes |
| `pawtwin-dinov2-small/` | The unchanged checkpoint named `dinov2-vision.bin`, `MODEL.md` and `DINOv2-LICENSE.txt` |

| Version anchor | SHA-256 |
|---|---|
| `pawtwin-commons32/catalog.json` | `e5f1b7eacbe536b084e778463446484c04f348bdfdf5f27e4bd406bbd7b6cb1c` |
| `pawtwin-dinov2-small/dinov2-vision.bin` | `1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050` |

The app uses a different catalog and a smaller photo set. Avoid substituting its gallery folder. The image pack retains each Commons creator, source, edits and individual CC0 or CC BY terms. The original [DINOv2 ViT-S/14 checkpoint](https://huggingface.co/facebook/dinov2-small/tree/ed25f3a31f01632728cabb09d1542f84ab7b0056) is credited to Meta Platforms, Inc. and affiliates under [Apache 2.0](../deploy/notices/DINOv2-LICENSE.txt). No endorsement is implied. © 2026 Guanghua Sun. See [MIT](../LICENSE) for original code cells and [CC BY 4.0](../LICENSE-DOCS.md) for original prose. The final Markdown cell carries the standalone notice. This edition updates input and replay instructions, retaining the earlier stability study and all eight code cells.

## Local CPU replay

Run from the source root on Linux x86-64 with CPython 3.14 and glibc 2.34 or later. The [notebook lock](requirements-linux-amd64.lock) covers the complete local Jupyter environment including PyTorch CPU, NumPy, Pillow, nbclient and ipykernel. Use it separately from the smaller application environment. To prepare wheels on a matching host, follow the [wheel instructions](../deploy/dependencies.md) with `notebooks/requirements-linux-amd64.lock` in both `grep` commands and a separate directory for all 48 archives. Set `PACKS` to the directory with the two authorized ZIPs. Set `WHEELHOUSE` to the directory with the locked wheels, including the CPU build of torch.

```bash
set -eu
: "${PACKS:?Set PACKS to the archive directory}"
: "${WHEELHOUSE:?Set WHEELHOUSE to the wheel directory}"
work="$(mktemp -d /var/tmp/pawtwin-kernel.XXXXXXXX)"
export TMPDIR="$work"
python3.14 -m venv "$work/kernel"
py="$work/kernel/bin/python"
"$py" -I -B -m pip --isolated install --no-index --no-cache-dir \
  --find-links "$WHEELHOUSE" --only-binary=:all: --require-hashes \
  -r notebooks/requirements-linux-amd64.lock
"$py" -I -B -m pip check
"$py" -I -B scripts/inputs41.py notebook --packs "$PACKS" --root "$work/input"
"$py" -I -B scripts/run_notebook43.py --input "$work/input" --output "$work/output"
printf 'Results in %s\n' "$work/output"
```

With an existing input tree, omit `--packs "$PACKS"` and pass the actual input path to both commands. Always select a new output folder outside the inputs. The [runner](../scripts/run_notebook43.py) checks the notebook bytes, launches the selected interpreter in an empty directory, verifies the execution order and recalculates the output checks. It writes `executed.ipynb`, `pawtwin-check.json` and `run.json`. Keep these local. The reviewed clean notebook has SHA-256 `8fadd646a2ec119bfe15589695b0e5d3daec917edfb5138dadd04d2c2756b702`. A future authorized platform run should start with that clean file.

## Hosted CPU preflight

Keep the materials local by default. Before considering a hosted run, review the current platform and competition terms, including any change to visibility after submission. Confirm permission for each package, including any model rehosting, and ensure that the intended audience can access both exact versions with their credits. The source licenses do not authorize uploading third-party materials. Record both input identifiers, version numbers and digests. If permission is unresolved, continue locally.

For an approved hosted replay, use a fresh CPU notebook with those two inputs and internet off. The notebook automatically locates a unique verified catalog and checkpoint under `/kaggle/input`. To test a different local mount in Jupyter, set `PAWTWIN_INPUT` to the common parent before launching. Use Python 3.10+ with Pillow supporting `Resampling`, NumPy and PyTorch supporting scaled dot-product attention and weights-only loading. The local wheel lock targets one particular runtime. Record actual versions printed by the first cell on any other system.

Restart the kernel and run all eight code cells in order. Preserve `pawtwin-check.json` from the working directory. Check the versions, all three agreement flags, aggregate results and per-photo rankings. A mismatch should trigger inspection of the input digests, decoding, image resampling and numerical backend. Keep the discrepancy for review. An executed local copy cannot establish hosted reproducibility.

## Expected checks

| Experiment | DINOv2 | HSV |
|---|---:|---:|
| Source in top three, brightness ×1.2 | 60/60 | 53/60 |
| Source in top three, center crop keeping about half of each dimension | 60/60 | 49/60 |
| Source in top three, upper-left quarter | 57/60 | 48/60 |
| Test-photo suggestions kept, 90% center crop | 54/60 | 54/60 |
| Test-photo suggestions kept, brightness ×1.2 | 58/60 | 25/60 |

For `gallery/dog/dog18.jpg`, both methods rank the source tenth in the upper-left stress test. The 180 source-recovery queries reuse 60 gallery originals. The separate follow-up counts how many of each method's own three suggestions survive each change to 20 test photos, ignoring order. Its 60 possible retained suggestions per change come from 20 photos. The four examples are excluded here.

Three independent checks of ordered records must agree with the reference. The 144 positions cover 24 uncropped inputs, two methods and three results. The recovery and stability records preserve ordered filenames, so even permutations invisible in aggregate hit counts are detectable.

| JSON field | Expected result |
|---|---|
| `agrees`, `trials_match`, `stability_matches` | All true |
| `order_sha256` | `3e3ee514c3e9d54d7acb3edf13c72ee6d793191d6209acc2112b5f5faa89abda` |
| `trials_sha256` | `2c7aa58d638562fa44fb532be0c7d9bc7b32fe64c2ce66d3bba70fa760d8e823` |
| `stability_sha256` | `a9f2ad9543cd5881f5161d674b671b24839787c205bae66cf0a5ca29e1dd5780` |

These experiments measure implementation consistency, source recovery and shortlist stability. Owner preferences and willingness to support a shelter require independent evidence.
