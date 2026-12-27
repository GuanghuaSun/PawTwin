"""Verified Wikimedia Commons assets for the competition studio."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1] / "data" / "commons27"
SAMPLES = ("cat", "dog", "cat_2", "dog_2")
LICENSES = {"CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
            **{"CC BY " + v: f"https://creativecommons.org/licenses/by/{v}/"
               for v in ("2.0", "2.5", "3.0", "4.0")}}
FIELDS = ("title", "attribution", "url", "license", "license_url", "page_id")


def validate_record(name, item):
    if not re.fullmatch(r"(?:gallery/(cat|dog)/\1\d{2}|queries/(?:cat|dog)(?:_2)?|test/(?:cat|dog)\d{2})\.jpg", name):
        raise ValueError(f"Unexpected asset key: {name}")
    species = Path(name).stem[:3]
    if (item["species"] != species or type(item["page_id"]) is not int or item["page_id"] <= 0
            or not all(isinstance(item[key], str) and item[key].strip() and item[key].isprintable()
                       for key in ("author", "attribution", "title", "changes", "breed", "category"))
            or item["license"] not in LICENSES or item["license_url"] != LICENSES[item["license"]]
            or not item["url"].startswith("https://commons.wikimedia.org/wiki/File:")
            or urlsplit(item["original_url"]).netloc != "upload.wikimedia.org"
            or not item["original_url"].startswith("https://upload.wikimedia.org/wikipedia/commons/")
            or not all(re.fullmatch("[a-f0-9]{64}", item[k]) for k in ("original_sha256", "sha256"))
            or min(item["size"]) < 720 or not 1024 <= max(item["size"]) <= 1920):
        raise ValueError(f"Incomplete or unsupported license or source: {name}")


def validate_catalog(rows):
    pages, originals, hashes = set(), set(), set()
    for name, item in rows.items():
        validate_record(name, item)
        pages.add(item["page_id"])
        originals.add(item["original_sha256"])
        hashes.add(item["sha256"])
    if min(len(pages), len(originals), len(hashes)) != len(rows):
        raise ValueError("Duplicate source or derivative across splits")
    for species in ("cat", "dog"):
        expected = {f"gallery/{species}/{species}{i:02}.jpg" for i in range(1, 31)}
        if {n for n in rows if n.startswith(f"gallery/{species}/")} != expected:
            raise ValueError("Incomplete gallery")
    if {n for n in rows if n.startswith("queries/")} != {f"queries/{s}.jpg" for s in SAMPLES}:
        raise ValueError("Incomplete examples")


def gallery_digests(rows):
    result = {}
    for species in ("cat", "dog"):
        group = sha256()
        for name, row in sorted(rows.items()):
            if name.startswith(f"gallery/{species}/"):
                group.update(Path(name).name.encode() + b"\0" + bytes.fromhex(row["sha256"]))
        result[species] = group.hexdigest()
    return result


def _bytes(path, maximum):
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("Missing or redirected asset")
    with path.open("rb") as stream:
        data = stream.read(maximum+1)
    if len(data) > maximum:
        raise ValueError("Oversize asset")
    return data


@lru_cache(maxsize=1)
def _parse(raw, expected):
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Photo credits or their manifest changed")
    rows = json.loads(raw)["assets"]
    validate_catalog(rows)
    return rows


def catalog():
    from .gallery27_pin import CATALOG_SHA
    return _parse(_bytes(ROOT / "catalog.json", 512 * 1024), CATALOG_SHA)


def verified_bytes(name):
    item = catalog()[name]
    data = _bytes(ROOT / name, 8 * 1024 * 1024)
    if sha256(data).hexdigest() != item["sha256"]:
        raise ValueError(f"Unverified image: {name}")
    return data


def credit(name, *, rows=None):
    """Copy attribution fields, optionally from this request's verified catalog."""
    item = (catalog() if rows is None else rows)[name]
    return {key: item[key] for key in FIELDS}


def card_credit(side, row, cropped=False):
    # Use permanent Commons page IDs so the filename can change upstream.
    source = "commons.wikimedia.org/?curid=" + str(row["page_id"])
    edits = "cropped, resized & composed" if cropped else "resized & composed"
    return (f'{side}   {row["title"]}   /   {row["attribution"]}',
            f'{source}    /    {row["license"]}  {row["license_url"]}    /    {edits}')
