"""Recover the two notebook inputs from pinned originals. Only fetch uses the network."""
from argparse import ArgumentParser
from hashlib import sha256, file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
PHOTO = "pawtwin-commons32"
MODEL = "pawtwin-dinov2-small"
CHECKPOINT = "dinov2-vision.bin"
MODEL_URL = ("https://huggingface.co/facebook/dinov2-small/resolve/"
             "ed25f3a31f01632728cabb09d1542f84ab7b0056/pytorch_model.bin")
MODEL_SHA = "1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050"
MODEL_SIZE = 88_297_097
JPEG_MAX = 16_000_000
MANIFEST_SHA = "029157970ebd39630ba5dcbf5ac29f87804d879b1ae52d8491f038839368a3f5"
ARCHIVES = {
    PHOTO + ".zip": "a4e3f43997e6f1f98b31de31c597c01ae0293de2beca83a6f841c8eb4c22ad0e",
    MODEL + ".zip": "bd3e30414af3a4c5ddb6262ac5def51a3375f63a3bc11bb009dda533d0f84e0f",
}
HF_HOSTS = {"huggingface.co", "cas-bridge.xethub.hf.co", "cdn-lfs.hf.co",
            "cdn-lfs-us-1.hf.co", "cdn-lfs.huggingface.co", "us.aws.cdn.hf.co"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def local(path):
    path = Path(path).absolute()
    require(path.resolve() == path and not path.is_symlink(), "Use direct paths without links or '..'")
    return path


def verify_file(path, digest, maximum=None):
    path = local(path)
    require(path.is_file(), "Missing regular file: " + path.name)
    size = path.stat().st_size
    require(maximum is None or size <= maximum, "Oversize input: " + path.name)
    with path.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == digest, "Wrong SHA-256: " + path.name)
    return size


def notices(source):
    return {
        PHOTO + "/catalog.json": HERE / "sources.json",
        PHOTO + "/ATTRIBUTION.md": HERE / "ATTRIBUTION.md",
        PHOTO + "/SOURCE_NOTES.md": HERE / "SOURCE_NOTES.md",
        MODEL + "/MODEL.md": HERE / "MODEL.md",
        MODEL + "/DINOv2-LICENSE.txt": source / "deploy/notices/DINOv2-LICENSE.txt",
    }


def inventory(source=HERE.parent):
    manifest = source / "notebooks/inputs.sha256"
    verify_file(manifest, MANIFEST_SHA)
    files = {key: sha for sha, key in
             (line.split("  ", 1) for line in manifest.read_text("ascii").splitlines())}
    for key, path in notices(source).items():
        verify_file(path, files[key])
    rows = json.loads((HERE / "sources.json").read_bytes())
    require(len(rows) == len({r["page_id"] for r in rows.values()}) == 84, "Wrong photo inventory")
    for key, row in rows.items():
        require(type(row["page_id"]) is int and row["page_id"] > 0, "Invalid page ID")
        require(row["original_url"].startswith("https://upload.wikimedia.org/wikipedia/commons/"),
                "Only original Commons media URLs are supported")
        require(row["sha256"] == files[PHOTO + "/" + key], "Inconsistent photo manifest")
    require(len(files) == 90 and files[MODEL + "/" + CHECKPOINT] == MODEL_SHA, "Wrong input set")
    return rows, files


def jobs(rows):
    for row in rows.values():
        yield (f'originals/{row["page_id"]}.jpg', row["original_url"], row["original_sha256"], JPEG_MAX)
    yield CHECKPOINT, MODEL_URL, MODEL_SHA, MODEL_SIZE


def validate_contact(contact):
    require(re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}/[A-Za-z0-9_./@~-]*", contact)
            and len(contact) <= 200, "Supply your public HTTPS contact page without tokens or parameters")


def hf_url(url):
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and parsed.netloc in HF_HOSTS and not parsed.fragment,
            "Unrecognized model delivery host or scheme")


class RestrictedRedirect(HTTPRedirectHandler):
    def __init__(self, model):
        self.model = model

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(self.model, "Unexpected photo redirect. Check the Commons file history.")
        hf_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, path, digest, limit, contact):
    model = url == MODEL_URL
    require(model or url.startswith("https://upload.wikimedia.org/wikipedia/commons/"),
            "Unexpected content origin")
    # The only starting URLs come from the verified inventory or the pinned checkpoint.
    agent = "PawTwinInputBot/1.0" if model else f"PawTwinInputBot/1.0 ({contact})"
    opener = build_opener(ProxyHandler({}), RestrictedRedirect(model))
    req = Request(url, headers={"User-Agent": agent})
    with opener.open(req, timeout=60) as response:
        require(response.status == 200, "Incomplete upstream response")
        if model:
            hf_url(response.geturl())
        else:
            require(response.geturl() == url, "Unexpected photo origin")
        length = response.headers.get("Content-Length")
        require(length is None or 0 < int(length) <= limit, "Unexpected content length")
        with NamedTemporaryFile(dir=path.parent) as tmp:
            total = 0
            hashed = sha256()
            while block := response.read(65_536):
                total += len(block)
                require(total <= limit, "Upstream file exceeded its size limit")
                hashed.update(block)
                tmp.write(block)
                if not model:
                    time.sleep(len(block) / 1_000_000)
            require(hashed.hexdigest() == digest, "Source changed. Review the original file history.")
            tmp.flush()
            # Atomic, no-clobber publication in a user-controlled Linux cache.
            os.link(tmp.name, path)


def fetch(cache, rows, contact, *, allow_network=False):
    require(allow_network, "Network access requires --allow-network")
    validate_contact(contact)
    cache = local(cache)
    local(cache / "originals").mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = []
    for key, url, digest, limit in jobs(rows):
        path = local(cache / key)
        if path.exists():
            verify_file(path, digest, limit)
        else:
            pending.append((path, url, digest, limit))
    for index, (path, url, digest, limit) in enumerate(pending):
        if index:
            time.sleep(5)
        print(f"Retrieving {index+1}/{len(pending)}: {path.name}", flush=True)
        try:
            download(url, path, digest, limit, contact)
        except HTTPError as error:
            delay = error.headers.get("Retry-After", "unspecified")
            if not re.fullmatch(r"[a-zA-Z0-9 ,:-]{1,48}", delay):
                delay = "unspecified"
            raise ValueError(f"Stopped at HTTP {error.code}. Respect Retry-After ({delay}).") from None
    return {"new": len(pending), "verified_cache": len(rows) + 1 - len(pending)}


def convert(original, row):
    from PIL import Image, ImageOps
    require(local(original).is_file(), "Missing original: " + original.name)
    with original.open("rb") as f:
        raw = f.read(JPEG_MAX + 1)
    require(len(raw) <= JPEG_MAX and sha256(raw).hexdigest() == row["original_sha256"],
            "Wrong original: " + original.name)
    with Image.open(BytesIO(raw)) as src:
        require(src.format == "JPEG" and src.width * src.height <= 40_000_000, "Unexpected source")
        image = ImageOps.exif_transpose(src).convert("RGB")
    require(list(image.size) == row["original_size"], "Wrong source dimensions")
    edge = max(1440, int(max(image.size) * 722 / min(image.size)) + 1)
    image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    image.info.clear()
    out = BytesIO()
    image.save(out, "JPEG", quality=93, subsampling=0, optimize=True)
    data = out.getvalue()
    require(list(image.size) == row["size"] and sha256(data).hexdigest() == row["sha256"],
            "Nonmatching derived JPEG. Check Pillow and libjpeg-turbo against the lock.")
    with Image.open(BytesIO(data)) as check:
        require(not check.getexif() and not {"comment", "icc_profile", "xmp"} & check.info.keys(),
                "Unexpected metadata in derived image")
    return data


def verify(output, files):
    root = local(output)
    expected = {"inputs/" + key: sha for key, sha in files.items()}
    expected.update({"packs/" + key: sha for key, sha in ARCHIVES.items()})
    if (root / "packs/app-photos.zip").exists():
        expected["packs/app-photos.zip"] = "3d285d461517c61cc51be9b694f2b74fa0d248d3250a23a9acb109815c85632d"
    dirs = {p.as_posix() for key in expected for p in Path(key).parents if p != Path(".")}
    actual = {local(p).relative_to(root).as_posix() for p in root.rglob("*")}
    require(actual == set(expected) | dirs, "Missing or extra paths in output")
    for key, digest in expected.items():
        verify_file(root / key, digest)
    return {"input_files": len(files), "zip_sha256": ARCHIVES}


def build(originals, weights, output, source=HERE.parent):
    rows, files = inventory(source)
    verify_file(weights, MODEL_SHA, MODEL_SIZE)
    output = local(output)
    require(not output.exists(), "Use a new output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "finished"
        inputs = stage / "inputs"
        packs = stage / "packs"
        packs.mkdir(parents=True)
        for key, path in notices(source).items():
            (inputs / key).parent.mkdir(parents=True, exist_ok=True)
            (inputs / key).write_bytes(path.read_bytes())
        (inputs / MODEL / CHECKPOINT).write_bytes(weights.read_bytes())
        for key, row in rows.items():
            data = convert(originals / f'{row["page_id"]}.jpg', row)
            target = inputs / PHOTO / key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for name in (PHOTO, MODEL):
            with ZipFile(packs / (name + ".zip"), "x") as archive:
                for key in sorted(k for k in files if k.startswith(name + "/")):
                    info = ZipInfo(key, date_time=(1980, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, (inputs / key).read_bytes())
        report = verify(stage, files)
        require(not output.exists(), "Output appeared during build")
        stage.rename(output)
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("inventory")
    network = actions.add_parser("fetch")
    network.add_argument("--allow-network", action="store_true", required=True)
    network.add_argument("--contact", required=True)
    offline = actions.add_parser("build")
    for mode in (offline, network):
        mode.add_argument("--cache", required=True, type=Path)
    for mode in (offline, actions.add_parser("verify")):
        mode.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        rows, files = inventory()
        if args.action == "inventory":
            result = [{"cache": key, "url": url, "sha256": sha} for key, url, sha, _ in jobs(rows)]
        elif args.action == "fetch":
            result = fetch(args.cache, rows, args.contact, allow_network=args.allow_network)
        elif args.action == "verify":
            result = verify(args.output, files)
        else:
            result = build(args.cache / "originals", args.cache / CHECKPOINT, args.output)
        print(json.dumps(result, indent=2))
    except ValueError as error:
        parser.error(str(error))
    except OSError as error:
        parser.error(f"I/O failed ({type(error).__name__}). Check paths, service status and permissions.")


if __name__ == "__main__":
    main()
