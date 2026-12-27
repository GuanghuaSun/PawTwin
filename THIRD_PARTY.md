# Third-party materials and offline inputs

The original-code and original-documentation notices in this checkout apply only to the project's own material. They do not relicense images, weights, third-party text, libraries, fonts, marks, synthetic voices or recordings. No upstream author, photographer, animal or service sponsors this fictional fundraising exercise.

## What the source checkout contains

- [84 photographic credit records](deploy/notices/PHOTO-CREDITS.md) with work titles, creator credits, original and revision links, applicable terms, modifications and hashes of the derived JPEGs. The photographs themselves are external inputs.
- [DINOv2 license text](deploy/notices/DINOv2-LICENSE.txt) for the external checkpoint. Keep this file, the original copyright statement and the model provenance with any authorized copy.
- [Python component inventory](deploy/packages.json) and [installation notes](deploy/dependencies.md). A dependency pin records the tested version and hash. Installed wheels and their bundled components retain their own notices and terms. Preserve any required notices and source offers if distributing a runtime. The source checkout contains no wheels or container images.

## Obtaining the data

The [reconstruction guide](origins/README.md) covers a private local cache and an optional, explicitly authorized download from the original publishers. Read the [photo data card](origins/photos.en.md) and [model data card](origins/model.en.md). Source and app metadata, provenance records, license texts and third-party notices keep their original scope. The app-only category names preserve source context and are not breed annotations for evaluation. Current access terms and the selected destination must be checked before hosting any input. No permission to upload data follows from successful reconstruction.

## Photo sources

The app uses 30 cats, 30 dogs and four examples. The separate image-level notebook also uses 20 separate test uploads. The counts below overlap. Each name in the interface is illustrative.

| Selected terms | App JPEGs | Notebook JPEGs |
|---|---:|---:|
| [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 17 | 19 |
| [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | 36 | 49 |
| [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) | 1 | 2 |
| [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | 8 | 10 |
| [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 2 | 4 |
| **Total** | **64** | **84** |

Keep `ATTRIBUTION.md`, `SOURCE_NOTES.md` and the correct `catalog.json` with each photo pack. Three images are earlier Commons crops. At least three offer multiple licenses. The pinned input notes describe two selections. Read the [additional record](origins/RIGHTS.md) for the third, Catmoscow’s Russian Blue Cat. Each row in the credit list points to a specific page revision. The JPEGs were reoriented and resized as needed, metadata removed, and RGB JPEGs re-encoded. Cards, previews and notebook crops may change framing or compose images. Preserve attribution on cards and provide the applicable credits alongside any separately reused derivative. Keep CC0 provenance for traceability. See [Commons reuse guidance](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia). Check any additional privacy, trademark, endorsement or platform restrictions before sharing.

## DINOv2 ViT-S/14

Copyright (c) Meta Platforms, Inc. and affiliates. The checkpoint is the [pinned Hugging Face file](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/pytorch_model.bin) from [facebook/dinov2-small](https://huggingface.co/facebook/dinov2-small/tree/ed25f3a31f01632728cabb09d1542f84ab7b0056). [Meta's terms](https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/README.md#license) specify the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0). PawTwin renames the file to `dinov2-vision.bin` and leaves its bytes unchanged. Its SHA-256 is `1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050`. Retain the upstream notices and identify subsequent modifications. Recheck the license and any NOTICE file when changing revisions. See [Oquab et al., DINOv2](https://arxiv.org/abs/2304.07193).

## Installing authorized inputs

No download or external service is initiated by [the verifier](scripts/inputs41.py). Obtain or rebuild the exact packs separately. No public download is assumed. Work from a trusted, clean checkout and choose a fresh destination. The following commands use the Python standard library on Linux. Set `PACKS` to the directory containing the reviewed local ZIPs. Set `PAWTWIN_INPUT` to a separate, fresh local directory for the notebook. Keep both outside Git.

| ZIP | Expected layout inside the archive | Usage |
|---|---|---|
| `app-photos.zip` | `data/commons27/` with 64 JPEGs and three metadata files | Three-role app only |
| `pawtwin-commons32.zip` | `pawtwin-commons32/` with 84 JPEGs and three metadata files | Notebook only |
| `pawtwin-dinov2-small.zip` | `pawtwin-dinov2-small/` with weights, `MODEL.md` and `DINOv2-LICENSE.txt` | Both profiles |

```bash
python -I -B scripts/inputs41.py app --packs "$PACKS"
python -I -B scripts/inputs41.py app
python -I -B scripts/inputs41.py notebook --packs "$PACKS" --root "$PAWTWIN_INPUT"
python -I -B scripts/inputs41.py notebook --root "$PAWTWIN_INPUT"
```

Without `--packs` the tool checks existing files only. It accepts the exact uncompressed archive structure, checks both archives before installation and refuses to replace existing target paths. For the app it validates the model pack including both notice files, then installs the weight at `models/dinov2-vision.bin`. Keep the original model pack with its notices. For the notebook both complete directory trees remain intact. When preparing mounted datasets, check that each top-level folder occurs once. The app's original catalog retains references to the extra test photos without their image bytes. The notebook's reduced catalog omits exploratory fields. Swapping them invalidates the [68 runtime hashes](assets.sha256) or [90 notebook hashes](notebooks/inputs.sha256). Check hashes against a trusted source revision before loading the model. A matching hash identifies the bytes and cannot grant rights.

## Other boundaries

The app uses locally available system fonts for text and postcard rendering. No font file is supplied here. DejaVu and Noto CJK or host fonts may affect glyph availability and rendered bytes. Verify the exact font distribution terms and required notices before bundling any fonts.

The separate walkthrough uses [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), voice `af_heart`, the [ONNX conversion](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) and [kokoro-onnx](https://pypi.org/project/kokoro-onnx/0.7.0/). These components, the video, the generated narration and the recording environment are outside this checkout and all three input archives. Review media permissions, attribution and platform disclosure requirements separately.

Do not place user uploads, private ratings, session keys, real payment records or personal data into any release pack. There is no live shelter partner or real transfer of money.
