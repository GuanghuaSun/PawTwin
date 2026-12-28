"""Stage a small, explicit, offline Linux Docker context outside the repository."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import tempfile


ROOT = Path(__file__).resolve().parents[2]
LOCK = "deploy/requirements-linux-amd64.lock"
PINS = {
    LOCK: "f74ac1baace33a42432eb0b28b0b27a12fe4b4f355ce962672b98bfcfb8d67ea",
    "deploy/packages.json": "5cbd04486e98a816b15eb8f89ed919d8ca529daf1708594304fac9f8333c9172",
    "assets.sha256": "fbd90fe95f8210a6418b280efbb1d8ac6b15c2364781ddce493cb7dedc6e747f",
    "tests/reference41.json": "b3c24417e79ce21dd04715ce4fa0ad36177f1a7f54497ca99cb21ebb5c1a03d1",
}
FILES = """
VERSION LICENSE LICENSE-DOCS.md SCOPE.md THIRD_PARTY.md
deploy/notices/DINOv2-LICENSE.txt deploy/notices/README.md deploy/notices/PHOTO-CREDITS.md
""".split()
MODULES = """
__init__ competition_card competition_flow competition_search
competition_vectors dino_cpu explain45 framing fund_metrics fund47 gallery27_pin gallery27
inference29 link36 mail47 pals47 preprocessing prints45 print_store58 print_schedule62 monitor59 vault59
receipt36 retrieval rooms39 run36 run39 showcase45 studio_ui support
trial34 ux_metrics vit serve55 asgi55
""".split()
WEB = {
    "connect36": "desk.html desk.js owner.html owner.js transparency.css transparency.js",
    "judge39": "app.js index.html role.js style.css",
    "pals47": "bookmark.js card.js mail.css mail.js office.css office.js",
    "shelter35": "base.css budget.css budget.js ledger.js",
    "studio": "framing.js studio.css studio.js",
}
FONTS = {
    "usr/share/doc/fonts-dejavu-core/AUTHORS": "915a742f0b242ea43fcbef934b6d24353b51351470f71d8a8d00c751892fad50",
    "usr/share/doc/fonts-dejavu-core/copyright": "63d3ba759d12804c5b31a9d5940d855c1820d1f5999e6b0872eb1c7ff045fbc9",
    "usr/share/doc/fonts-dejavu-extra/copyright": "63d3ba759d12804c5b31a9d5940d855c1820d1f5999e6b0872eb1c7ff045fbc9",
    "usr/share/doc/fonts-noto-cjk/copyright": "849f4ea9c214fa4ac3593b770c699f387534b11ce671264c1b10d85bdcb5997b",
    "usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc": "b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a",
    "usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf": "e1d733afbbfce842a1b43dced0c9885a76a4e67290dc7e690c4e9b76ebfc7d23",
    "usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf": "3f704f75238454f68a8202e5098cb0687887480dd63d3dc20b34bdbdfa9d9f3f",
    "usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf": "730469e7a8dce387a760160f05e62ddf021870bd277505bbc5b250e909edeabf",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def copy(source, target, expected=None):
    require(source.resolve() == source and source.is_file(), f"Missing or redirected: {source.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    with target.open("rb") as stream:
        actual = file_digest(stream, "sha256").hexdigest()
    require(expected is None or actual == expected, f"Digest mismatch: {source.name}")
    return actual


def stage(dest, wheels, fonts, root=ROOT):
    app = dest / "app"
    paths = {**PINS, **dict.fromkeys(FILES)}
    paths.update({f"src/{name}.py": None for name in MODULES})
    paths.update({f"src/{d}/{file}": None for d, names in WEB.items() for file in names.split()})
    files = {p.relative_to(root).as_posix() for p in (root / "src").rglob("*")
             if p.is_file() and p.suffix in {".py", ".css", ".js", ".html", ".svg"}}
    require(files == {p for p in paths if p.startswith("src/")}, "Review the RC8 source allowlist")
    manifest = {name: copy(root / name, app / name, digest) for name, digest in paths.items()}
    require((app / "VERSION").read_text("ascii").strip() == "1.0.0-rc.8.3", "Wrong release")
    deps = json.loads((app / "deploy/packages.json").read_bytes())
    packages = deps["packages"]
    require(deps["lock_sha256"] == manifest[LOCK] and len(packages) == 18
            and {"uvicorn", "h11", "click", "cryptography"} <= packages.keys(), "Wrong CPU and ASGI lock")
    for item in packages.values():
        name = item["wheel"]
        require(Path(name).name == name and name.endswith(".whl"), "Expected a wheel filename")
        target = dest / "wheels" / name
        copy(wheels / name, target, item["sha256"])
        require(target.stat().st_size == item["wheel_bytes"], "Wheel size mismatch")
    for name, digest in FONTS.items():
        copy(fonts / name, dest / "fonts" / name, digest)
    recipe = {name: copy(root / "deploy/container" / name, dest / name)
              for name in ("Dockerfile", "check50.py")}
    pins = dict(app=manifest, fonts=FONTS, recipe=recipe)
    (dest / "manifest.json").write_text(json.dumps(pins, sort_keys=True, indent=2) + "\n", "ascii")
    # Normalize the context so the non-root service can read a root-staged build.
    for path in dest.rglob("*"):
        path.chmod(0o755 if path.is_dir() else 0o644)
        os.utime(path, (0, 0))
    print(f"Staged {len(paths)} app files, {len(packages)} wheels and {len(FONTS)} font files/notices.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("target", "wheels", "fonts"):
        parser.add_argument("--" + field, type=Path, required=True)
    args = parser.parse_args()
    dest = args.target.absolute()
    require(dest.resolve() == dest and not dest.is_symlink() and not dest.exists()
            and ROOT not in dest.parents and dest.parent.is_dir(), "Choose a new private path outside the checkout")
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        temp = Path(td)
        stage(temp, args.wheels.absolute(), args.fonts.absolute())
        temp.rename(dest)


if __name__ == "__main__":
    main()
