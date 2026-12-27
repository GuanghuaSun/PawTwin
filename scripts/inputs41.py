"""Install or verify the pinned PawTwin inputs offline using the standard library."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
from stat import S_IFMT, S_IFREG
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED

SOURCE = Path(__file__).resolve().parents[1]
APP = "data/commons27"
MODEL = "models/dinov2-vision.bin"
PHOTOS = "pawtwin-commons32"
ENCODER = "pawtwin-dinov2-small"
WEIGHT = ENCODER + "/dinov2-vision.bin"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local(path):
    path = Path(os.path.abspath(path))
    require(path == path.resolve(), f"Refusing redirected path: {path.name}")
    return path


def sha(path):
    path = local(path)
    require(path.is_file() and path.stat().st_nlink == 1, f"Expected a regular file: {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_manifest(path):
    files = {}
    for line in local(path).read_text(encoding="utf8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([a-zA-Z0-9_./-]+)", line)
        require(match, "Malformed SHA-256 line")
        digest, key = match.groups()
        require(all(part not in ("", ".", "..") for part in key.split("/")), "Unsafe path")
        require(key.casefold() not in {x.casefold() for x in files}, "Duplicate path")
        files[key] = digest
    return files


def manifests(source=SOURCE):
    runtime = read_manifest(source / "assets.sha256")
    notebook = read_manifest(source / "notebooks/inputs.sha256")
    shared = {"ATTRIBUTION.md", "SOURCE_NOTES.md", "catalog.json",
              "queries/cat.jpg", "queries/cat_2.jpg", "queries/dog.jpg", "queries/dog_2.jpg"}
    shared.update(f"gallery/{s}/{s}{i:02}.jpg" for s in ("cat", "dog") for i in range(1,31))
    extra = {f"test/{s}{i:02}.jpg" for s in ("cat","dog") for i in range(1,11)}
    model = {WEIGHT, ENCODER + "/DINOv2-LICENSE.txt", ENCODER + "/MODEL.md"}
    require(set(runtime) == {APP + "/" + k for k in shared} | {MODEL}, "Wrong app inventory")
    require(set(notebook) == {PHOTOS + "/" + k for k in shared | extra} | model,
            "Wrong notebook inventory")
    require(all((runtime[APP+"/"+k] == notebook[PHOTOS+"/"+k]) == (k != "catalog.json")
                for k in shared), "Mixed or mismatched catalogs")
    require(runtime[MODEL] == notebook[WEIGHT], "Wrong checkpoint")
    return runtime, notebook


def extract_pack(archive, expected, stage):
    """Only read reviewed regular members with exact paths and original bytes."""
    with ZipFile(local(archive)) as z:
        members = z.infolist()
        require(len(members) == len(expected) and set(z.namelist()) == set(expected),
                f"Wrong archive contents: {archive.name}")
        for item in members:
            name = item.filename
            require(item.orig_filename == name and item.compress_type == ZIP_STORED
                    and not item.flag_bits & 1 and S_IFMT(item.external_attr >> 16) in (0,S_IFREG)
                    and 0 < item.file_size <= 96 * 1024**2, f"Invalid member: {name}")
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, target.open("xb") as dest:
                shutil.copyfileobj(src, dest, 1024 * 1024)
            require(sha(target) == expected[name], f"SHA-256 mismatch: {name}")


def verify(root, inputs, folders):
    root = local(root)
    for folder in folders:
        base = local(root / folder)
        require(base.is_dir(), f"Missing directory: {folder}")
        for path in base.rglob("*"):
            require(not path.is_symlink(), "Redirected asset")
            if not path.is_dir():
                require(path.relative_to(root).as_posix() in inputs, f"Unexpected file: {path.name}")
    for key, expected in inputs.items():
        require(sha(root / key) == expected, f"SHA-256 mismatch: {key}")


def run(kind, root, packs=None, source=SOURCE):
    runtime, notebook = manifests(source)
    require(kind in ("app","notebook"), "Unknown input profile")
    app = kind == "app"
    root = local(root)
    expected = runtime if app else notebook
    folders = [APP] if app else [PHOTOS, ENCODER]
    if packs is not None:
        # Verify both archives in a new staging tree before touching any live inputs.
        packs = local(packs)
        targets = [APP, MODEL] if app else folders
        for name in targets:
            target = local(root / name)
            require(not target.exists() and not target.is_symlink(), f"Use a new destination for {name}")
        root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".inputs-", dir=root) as td:
            stage = Path(td)
            prefix = APP if app else PHOTOS
            extract_pack(packs / ("app-photos.zip" if app else PHOTOS + ".zip"),
                         {k:v for k,v in expected.items() if k.startswith(prefix + "/")}, stage)
            extract_pack(packs / (ENCODER + ".zip"),
                         {k:v for k,v in notebook.items() if k.startswith(ENCODER + "/")}, stage)
            if app:
                (stage / "models").mkdir()
                (stage / WEIGHT).rename(stage / MODEL)
            verify(stage, expected, folders)
            for name in targets:
                dest = local(root / name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                require(not dest.exists() and not dest.is_symlink(), "Destination already exists")
                (stage / name).rename(dest)
    verify(root, expected, folders)
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("app", "notebook"))
    parser.add_argument("--root", type=Path, help="App checkout (default) or notebook input parent")
    parser.add_argument("--packs", type=Path, help="Install from this directory first. Omit to verify only.")
    args = parser.parse_args()
    if args.kind == "notebook" and args.root is None:
        parser.error("Pass the notebook input parent with --root")
    count = run(args.kind, args.root or SOURCE, args.packs)
    print(f"OK: {args.kind}, {count} SHA-256 checks")


if __name__ == "__main__":
    main()
