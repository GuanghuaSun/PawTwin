"""Reconstruct the application archive from the same independently obtained notebook inputs."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import inputs41 as verify

ARCHIVE = "3d285d461517c61cc51be9b694f2b74fa0d248d3250a23a9acb109815c85632d"


def catalog(source, index):
    # Reproduce the app's fixed metadata field order without passing extra fields to retrieval.
    require = verify.require
    require(set(index["extra"]) == set(source) and len(source) == 84, "Unexpected photo inventory")
    entries = {}
    for name, extra in index["extra"].items():
        require(set(extra) == {"breed","category","new_to_study"} and not source[name].keys() & extra.keys(),
                "Unexpected catalog fields")
        all_fields = {**source[name], **extra}
        require(set(all_fields) == set(index["order"]), "Check column ordering")
        entries[name] = {key:all_fields[key] for key in index["order"]}
    payload = dict(version=27, pillow="13.0.0", assets=entries)
    return (json.dumps(payload, ensure_ascii=False, indent=2)+"\n").encode()


def assemble(inputs, packs):
    inputs, packs = verify.local(inputs), verify.local(packs)
    verify.require(not packs.is_relative_to(inputs) and packs.is_dir(), "Use a separate existing pack folder")
    verify.run("notebook",inputs)
    rows = json.loads((inputs/verify.PHOTOS/"catalog.json").read_bytes())
    index = json.loads((ROOT/"origins/app-index.json").read_bytes())
    meta = catalog(rows,index)
    payload = BytesIO()
    with ZipFile(payload,"w") as out:
        for name, digest in sorted(verify.manifests()[0].items()):
            if not name.startswith(verify.APP+"/"):
                continue
            key = name.removeprefix(verify.APP+"/")
            raw = meta if key=="catalog.json" else (inputs/verify.PHOTOS/key).read_bytes()
            verify.require(sha256(raw).hexdigest()==digest, "Wrong input for "+key)
            member = ZipInfo(name, date_time=(1980,1,1,0,0,0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            out.writestr(member,raw)
    verify.require(sha256(payload.getbuffer()).hexdigest()==ARCHIVE, "Archive differs from RC5")
    target = verify.local(packs/"app-photos.zip")
    if target.exists():
        verify.require(verify.sha(target)==ARCHIVE, "Refusing to replace an existing file")
    else:
        with target.open("xb") as out:
            out.write(payload.getbuffer())
    return ARCHIVE


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--packs", type=Path, required=True)
    args = parser.parse_args()
    print(assemble(args.inputs,args.packs), " app-photos.zip")
