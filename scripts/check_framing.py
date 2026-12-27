"""Measure target recovery on 30 controlled two-photo scenes with known left and right panels."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("dinov2", "hsv")
EDGE = 480


def scenes():
    """Pair by stable photo ID before scoring. Each licensed portrait appears once."""
    from PIL import Image, ImageOps
    from src.gallery27 import verified_bytes
    from src.retrieval import read_upload

    for species in ("cat", "dog"):
        for n in range(1, 31, 2):
            ids = [f"{species}{i:02d}" for i in (n, n+1)]
            with Image.new("RGB", (EDGE * 2, EDGE)) as scene:
                for side, pid in enumerate(ids):
                    with read_upload(verified_bytes(f"gallery/{species}/{pid}.jpg")) as photo:
                        with ImageOps.fit(photo, (EDGE, EDGE), Image.Resampling.LANCZOS) as panel:
                            scene.paste(panel, (side * EDGE, 0))
                # Re-encode the entire scene once. The comparator sees the identical decoded input.
                with BytesIO() as stream:
                    scene.save(stream, "JPEG", quality=88, subsampling=2)
                    with read_upload(stream.getvalue()) as decoded:
                        yield species, ids, decoded


def summarize(rows):
    scores = {}
    for method in METHODS:
        subset = [r for r in rows if r["method"] == method]
        if len(subset) != 60 or len({r["target"] for r in subset}) != 60:
            raise ValueError("Incomplete or repeated target")
        hits = {}
        for metric, n in (("first", 1), ("top3", 3)):
            before = [r["target"] in r["center"][:n] for r in subset]
            after = [r["target"] in r["focused"][:n] for r in subset]
            hits[metric] = dict(center=sum(before), focused=sum(after),
                                gains=sum(y and not x for x, y in zip(before, after)),
                                losses=sum(x and not y for x, y in zip(before, after)))
        scores[method] = hits
    return scores


def evaluate():
    sys.path.insert(0, str(ROOT))
    from src import competition_search as search, competition_vectors
    from src.competition_flow import _crop
    from src.retrieval import pixel_hash

    rows = []
    with TemporaryDirectory() as temporary:
        competition_vectors.DEFAULT_CACHE = Path(temporary)/"vectors"/"gallery.bin"
        for method in METHODS:
            if search.warmup(method) != "ready":
                raise RuntimeError(f"Failed to verify and initialize {method}")
        for species, ids, scene in scenes():
            original = pixel_hash(scene)
            for method in METHODS:
                engine = search.get_engine(method)

                def top3(image):
                    matches = engine.search(image, species, original_hash=original)["matches"]
                    if len(matches) != 3:
                        raise ValueError("Unexpected shortlist")
                    return [r["pet_id"] for r in matches]

                center = top3(scene)
                for target, x in zip(ids, (250, 750)):
                    with _crop(scene, 0, [x, 500]) as square:
                        focused = top3(square)
                    rows.append(dict(method=method, scene=ids, target=target, x=x,
                                     center=center, focused=focused))
    return dict(scope="constructed_two_photo_recovery", constructed_scenes=30, targets=60,
                subjects_per_scene=2, inputs_sha256=sha256((ROOT/"assets.sha256").read_bytes()).hexdigest(),
                protocol="Adjacent same-species IDs, 480px centered square tiles. One JPEG at Q88. "
                         "One center ranking per pair. One known target center per tile. No extra trim.",
                limits="Shared gallery sources and ideal target positions. No new owners or animal labels. "
                       "Two correlated targets per scene. Results do not estimate field performance.",
                scores=summarize(rows), rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New local JSON path. No image bytes are written.")
    args = parser.parse_args()
    os.environ.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1",
                      HF_HUB_OFFLINE="1", PAWTWIN_DINO_BACKEND="torch")
    report = evaluate()
    if args.output:
        with args.output.open("x", encoding="utf8") as out:
            json.dump(report, out, indent=2, sort_keys=True)
            out.write("\n")
    print(json.dumps(report["scores"], sort_keys=True))


if __name__ == "__main__":
    main()
