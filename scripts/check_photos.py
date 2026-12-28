"""Offline sensitivity audit of the production ranker on approved photos. No payments or visitors."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "b3c24417e79ce21dd04715ce4fa0ad36177f1a7f54497ca99cb21ebb5c1a03d1"
METHODS = ("dinov2", "hsv")
VIEWS = ("jpeg55", "long160")


def check(ok, note):
    if not ok:
        raise ValueError(note)


def changed(photo, view):
    from PIL import Image
    from src.retrieval import read_upload
    if view == "jpeg55":
        with BytesIO() as data:
            photo.save(data, "JPEG", quality=55, subsampling=2, optimize=False)
            return read_upload(data.getvalue())
    check(view == "long160", "Unknown test")
    shape = tuple(max(1, round(d * 160 / max(photo.size))) for d in photo.size)
    return photo.resize(shape, Image.Resampling.LANCZOS)


def interval(rows, view):
    # Sample photos within each species. The two methods always see the same draw.
    groups = [[r[view]["dinov2"]["kept"] - r[view]["hsv"]["kept"]
               for r in rows if r["species"]==species] for species in ("cat", "dog")]
    check(list(map(len,groups))==[10,10], "Check the evaluation split")
    rng = Random(6401)
    draws = sorted(sum(rng.choice(g) for g in groups for _ in g)/20 for _ in range(5000))
    return dict(mean=sum(map(sum,groups))/20, low=draws[124], high=draws[4874],
                by_query=dict(Counter(v for g in groups for v in g)))


def cover(photo, species, engine, initial):
    """Check fixed candidates against a separate pass over the full gallery."""
    from PIL import Image, ImageStat
    from src.retrieval import rank_all, pixel_hash
    names = [r["file"] for r in initial["matches"]]
    evidence = engine.explain(photo,species,names,baseline=initial["_baseline"])
    # Reconstruct the 256 square independently of the explanation's probe code.
    scale = tuple(d*256//min(photo.size) for d in photo.size)
    x,y = ((d-256)//2 for d in scale)
    index = engine._services[species].index
    outcomes = []
    with photo.resize(scale,Image.Resampling.BICUBIC) as resized, \
            resized.crop((x,y,x+256,y+256)) as square:
        with square.crop((16,16,240,240)) as field:
            mean = tuple(round(t) for t in ImageStat.Stat(field).mean)
        for j in range(4):
            a,b = 16+(j%2)*112,16+(j//2)*112
            with square.copy() as masked:
                masked.paste(mean,(a,b,a+112,b+112))
                ordered = rank_all(index,pixel_hash(photo),index.encoder.encode(masked))["matches"]
            check(len(ordered)==30,"Unexpected mask candidate count")
            truth = {v["file"]:v["score"] for v in ordered}
            fixed = sorted([(round(e["score"]*1e6)-round(e["drops"][j]*1e6),i)
                            for i,e in enumerate(evidence["items"])],key=lambda row:-row[0])
            residual = max(abs(s/1e6-truth[names[i]]) for s,i in fixed)
            check(residual<=.000060, "Masked scores disagree")
            margin = fixed[0][0]-fixed[1][0]
            if margin>=1000:
                check(names[fixed[0][1]]==max(names,key=truth.get),"Masked leader changed")
            full = ordered[0]["file"]
            outcomes.append(dict(tile=j, first=full.split("/")[-1].split(".")[0],
                          outside=full not in names, full_change=full!=names[0],
                          lead=None if margin<1000 else fixed[0][1], margin_micro=margin,
                          max_error=round(residual,9), selected_micro=next(s for s,i in fixed if i==0)))
    return outcomes


def measure(root, expected):
    from src import competition_search as search
    from src.retrieval import read_image
    engines = {name:search.get_engine(name) for name in METHODS}
    audit = []
    for key in sorted(expected):
        separate = key.startswith("test/")
        species = Path(key).name[:3]
        folder = root/"pawtwin-commons32" if separate else ROOT/"data/commons27"
        entry = dict(key=key,species=species,original={},split="evaluation" if separate else "examples")
        with read_image(folder/key) as image:
            entry["long_side"] = max(image.size)
            for method,engine in engines.items():
                initial = engine.search(image,species)
                names = [row["pet_id"] for row in initial["matches"]]
                check(names==[Path(path).stem for path,_ in expected[key][method]], "Original order drift")
                entry["original"][method] = names
                if method=="dinov2":
                    entry["masks"] = cover(image,species,engine,initial)
            if separate:
                for view in VIEWS:
                    entry[view] = {}
                    with changed(image,view) as edited:
                        for method,engine in engines.items():
                            original = entry["original"][method]
                            ids = [r["pet_id"] for r in engine.search(edited,species)["matches"]]
                            check(len(set(ids))==3,"Changed gallery size")
                            entry[view][method] = dict(names=ids, kept=len(set(ids)&set(original)),
                                                      first=ids[0]==original[0])
        audit.append(entry)
    return audit


def summarize(audit):
    data = [r for r in audit if r["split"]=="evaluation"]
    masks = [m for r in data for m in r["masks"]]
    check(len(audit)==24 and len(data)==20 and len(masks)==80,"Incomplete probes")
    result = {}
    for view in VIEWS:
        result[view] = {method:dict(retained=sum(r[view][method]["kept"] for r in data),
                                     first_kept=sum(r[view][method]["first"] for r in data))
                        for method in METHODS}
        result[view]["paired"] = interval(data,view)
    result["masks"] = dict(count=len(masks),outside=sum(m["outside"] for m in masks),
        changes=sum(m["full_change"] for m in masks),too_close=sum(m["lead"] is None for m in masks),
        different_fixed=sum(m["lead"] in (1,2) for m in masks),
        queries_with_outside=sum(any(m["outside"] for m in r["masks"]) for r in data),
        max_error=max(m["max_error"] for m in masks))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True,help="Verified notebook input root")
    args=parser.parse_args()
    root=args.input.resolve(strict=True)
    os.umask(0o077)
    os.environ.update(PAWTWIN_DINO_BACKEND="torch",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",
                      MKL_NUM_THREADS="2",HF_HUB_OFFLINE="1")
    raw=(ROOT/"tests/reference41.json").read_bytes()
    check(sha256(raw).hexdigest()==REFERENCE,"Check reference")
    verify=[sys.executable,"-IB",str(ROOT/"scripts/inputs41.py")]
    for options in [["app"],["notebook","--root",root]]:
        subprocess.run([*verify,*options],check=True,cwd=ROOT)
    sys.path.insert(0,str(ROOT))
    from src import competition_vectors as vectors
    with TemporaryDirectory(prefix="pt-photo-audit-") as temp:
        vectors.DEFAULT_CACHE=Path(temp)/"cache.bin"
        rows=measure(root,json.loads(raw))
    print(json.dumps(dict(summary=summarize(rows),rows=rows,reference=REFERENCE,
                          driver=sha256(Path(__file__).read_bytes()).hexdigest()),
                     sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
