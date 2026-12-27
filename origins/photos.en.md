# PawTwin Commons photos for retrieval checks

84 derived cat and dog photos for a CPU notebook. Individual terms apply.

## Purpose and structure

This fixed sample supports comparison of an image encoder and a color histogram on the same photographs. It contains 87 files.

- `gallery/cat/` and `gallery/dog/` contain 30 reference JPEGs each.
- `queries/` contains four example JPEGs.
- `test/` contains 20 separate JPEGs, ten per species. They stay outside the reference gallery.
- `catalog.json` maps each relative path to provenance, dimensions, license, edits and checksums.
- `ATTRIBUTION.md` and `SOURCE_NOTES.md` preserve creator credits, original sources, revision links and additional review notes. Retain both.

The four examples and 20 test inputs are also used for ranking checks. A repeated query or an altered crop of one photograph is not an independent subject. The sample can test source recovery and sensitivity to framing or brightness. It cannot establish owner satisfaction, identity, breed, need, shelter outcomes or willingness to give. The simulation uses no live animal listings, donor records or preference scores.

## Source and individual terms

The photographs came from [Wikimedia Commons](https://commons.wikimedia.org/). The source inventory records 32 own-work entries and 52 from Flickr. Orientation and size were adjusted as needed. Metadata was removed. Photos were converted to RGB JPEGs. The frozen `SOURCE_NOTES.md` covers three prior Commons crops and two license selections. The [RC8 addendum](RIGHTS.md) documents a third choice. Keep both notices.

| Applicable instrument | Files |
|---|---:|
| [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 19 |
| [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | 49 |
| [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) | 2 |
| [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | 10 |
| [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 4 |

This collection has mixed terms. Each image remains subject to its own source terms. Read the entry for its path in `ATTRIBUTION.md` and `catalog.json` before use. Preserve required authorship, title, notices, source links and license links. Identify changes, including new crops and compositions. A site category such as Other describes this mix and grants no new rights. Check any additional privacy, likeness or trademark requirements. No affiliation, endorsement or individual beneficiary is implied.

## Reproducibility

The reduced catalog SHA-256 is `e5f1b7eacbe536b084e778463446484c04f348bdfdf5f27e4bd406bbd7b6cb1c`. Retain the folder layout and original JPEG bytes. The smaller application gallery has a different catalog. The PawTwin notebook uses a separate DINOv2 checkpoint input. A copy of the original project source license does not replace the image credits.
