# Reproduce the PawTwin inputs from their original sources

This folder contains the recipe, public source metadata, credits and two data cards. Images and weights stay outside the code tree. Run from the root of the verified source release on Linux. Use the [locked notebook environment](../notebooks/README.md) with CPython 3.14, Pillow 13.0.0 and libjpeg-turbo 3.2.0. Other JPEG encoders can change bytes.

## Choose an input route

1. If both authorized ZIPs are already available, follow the [offline notebook guide](../notebooks/README.md). Skip the fetch and build commands below.
2. If you already have the original files, put them under the cache paths printed by `inventory`. Skip `fetch`. Only `build` needs Pillow. The cache should be private, outside this checkout, and on a Linux filesystem supporting hard links.
3. If you have permission to retrieve these sources and network access is allowed, the optional `fetch` command retrieves only missing files directly from the publishers. Run on a preparation machine. The notebook itself stays offline.

```sh
work=$(mktemp -d)
cache="$work/cache"
output="$work/rebuilt"
python -IB origins/rebuild.py inventory
```

Review [the photo card](photos.en.md), [credits](ATTRIBUTION.md), [source notes](SOURCE_NOTES.md), [the model card](model.en.md) and [upstream notices](MODEL.md) first. The output catalog is a byte copy of [sources.json](sources.json). Match each Commons page ID and original SHA-256 to the inventory. Use `originals/<page_id>.jpg` and `dinov2-vision.bin` within the cache. Originals can contain embedded location data. Keep them local and limit retention.

### Optional online preparation

Check current [media access rules](https://wikitech.wikimedia.org/wiki/Robot_policy), [User-Agent requirements](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy), applicable robots directives and publisher terms before use. Set `CONTACT` to your own public HTTPS contact page. Wikimedia receives it in the User-Agent. Avoid private details, tokens and query strings. This command is opt-in and separate from evaluation.

```sh
python -IB origins/rebuild.py fetch --cache "$cache" \
  --contact "${CONTACT:?Set a public HTTPS contact page}" --allow-network
```

Run only one copy. Requests are sequential with a five-second gap. Media reads are paced at about 1 MB/s. Only original files can match this study. The model URL pins a [specific checkpoint revision](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/pytorch_model.bin). Only selected HTTPS model delivery hosts can receive redirects. No account, proxy configuration or token is used by the tool. It stops on errors. Honor any Retry-After and publisher restrictions before considering a retry. A rerun verifies and skips complete cached files. Partial files must restart. If a source changes, look for a matching historical version via the recorded source page and [file history](https://www.mediawiki.org/wiki/API:Imageinfo). Never replace a digest to force acceptance. If the original cannot be recovered, this run is blocked.

### Offline build and checks

```sh
python -IB origins/rebuild.py build --cache "$cache" --output "$output"
python -IB origins/rebuild.py verify --output "$output"
export PACKS="$output/packs"
export PAWTWIN_INPUT="$output/inputs"
```

Allow about 1 GB of free space for the originals, outputs and temporary files. The destination must be new. The builder checks original hashes, corrects orientation, converts to RGB, resizes, drops metadata and encodes JPEGs with quality 93 and full chroma resolution. It checks all [90 input files](../notebooks/inputs.sha256) and both ZIP hashes before publishing the local output directory. Only two subdirectories are needed.

- `inputs/` contains the two package trees. Mount these read-only for a local notebook replay. Preserve the catalog, credits, model notices and [Apache 2.0 license](../deploy/notices/DINOv2-LICENSE.txt). The [notebook guide](../notebooks/README.md) describes the CPU runner and expected measurements.
- `packs/` holds the two reproducible ZIPs for authorized offline transfer. For the separate app pack, run `python -IB origins/app_pack.py --inputs /path/to/rebuilt/inputs --packs /path/to/rebuilt/packs`. The app-only provenance fields restore the old catalog and do not enter the ranking.

## Rights and service boundaries

Carry the [additional license record](RIGHTS.md) alongside the original notes. The source-only analysis notebook needs no separate hosted inputs. Follow each photo's [individual terms](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) and keep attribution and change notices. The project license cannot grant rights in third-party images or weights. This recipe avoids project-hosted binary copies. A local build or hash match does not clear uploads, private dataset creation or redistribution. Review [Kaggle's terms](https://www.kaggle.com/terms), applicable competition rules and [dataset metadata requirements](https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets_metadata.md) before any hosted use. A single dataset license field cannot silently replace these separate rights. A hosted offline replay still needs two authorized mounted inputs. Local verification alone cannot establish their availability or a successful hosted run.
