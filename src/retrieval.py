"""Verified image decoding and the two production retrieval paths."""
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .preprocessing import center_crop

EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_PIXELS = 32_000_000
MAX_BYTES = 20 * 1024 * 1024


def read_image(path: Path) -> Image.Image:
    """Decode one local photo, apply phone orientation and flatten alpha on white."""
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("file exceeds 20 MiB")
    return _decode(path)


def read_upload(data: bytes) -> Image.Image:
    """Decode the upload entirely in memory, dropping EXIF and location metadata."""
    if len(data) > MAX_BYTES:
        raise ValueError("file exceeds 20 MiB")
    image = _decode(BytesIO(data))
    image.info.clear()
    return image


def _decode(source) -> Image.Image:
    try:
        with Image.open(source, formats=["JPEG", "PNG"]) as raw:
            if raw.width * raw.height > MAX_PIXELS:
                raise ValueError("image exceeds 32 megapixels")
            if getattr(raw, "is_animated", False):
                raise ValueError("choose a single still image")
            image = ImageOps.exif_transpose(raw)
            if "A" in image.getbands() or "transparency" in image.info:
                rgba = image.convert("RGBA")
                image = Image.new("RGB", rgba.size, "white")
                image.paste(rgba, mask=rgba.getchannel("A"))
            return image.convert("RGB")
    except (Image.DecompressionBombError, OSError, SyntaxError) as error:
        raise ValueError("unreadable or unsafe JPEG/PNG") from error


def pixel_hash(image: Image.Image) -> str:
    """Ignore filenames and metadata when identifying exact duplicates."""
    digest = hashlib.sha256(str(image.size).encode())
    digest.update(image.tobytes())
    return digest.hexdigest()


def hsv_feature(image: Image.Image, *, mask: Image.Image | None = None) -> np.ndarray:
    """Extract a unit-length 12 x 4 x 4 histogram from a central RGB crop."""
    crop = center_crop(image)
    pixels = crop.resize((96, 96), Image.Resampling.BILINEAR)
    rgb = np.asarray(pixels, dtype=np.float64).reshape(-1, 3)
    if mask is not None:
        if mask.size != image.size or mask.mode != "L":
            raise ValueError("HSV mask must match the input image")
        active = center_crop(mask).resize((96, 96), Image.Resampling.NEAREST)
        rgb = rgb[np.asarray(active).ravel() > 0]
        if not len(rgb):
            raise ValueError("Empty foreground for HSV")
    r, g, b = rgb.T
    high, low = rgb.max(axis=1), rgb.min(axis=1)
    delta = high - low

    # Hue in sixths of a circle. Ties give the same hue on either branch.
    numerator = np.where(high == r, g - b, np.where(high == g, b - r, r - g))
    offset = np.where(high == r, 0, np.where(high == g, 2, 4))
    hue = (offset + numerator / np.maximum(delta, 1)) % 6
    saturation = 255 * delta / np.maximum(high, 1)

    # Avoid treating a slight tint on white or gray fur as a distinct hue.
    h_bin = np.where(saturation < 64, 0, np.floor(2 * hue))
    s_bin = np.floor(saturation / 64)
    v_bin = np.floor(high / 64)
    indices = (16 * h_bin + 4 * s_bin + v_bin).astype(int)
    counts = np.bincount(indices, minlength=192)
    return counts / np.linalg.norm(counts)


@dataclass(frozen=True)
class Encoder:
    label: str
    method: str
    encode: Callable[[Image.Image], np.ndarray]
    batch: Callable[[list[Image.Image]], np.ndarray] | None = None


HSV = Encoder("HSV", "hsv_12x4x4_cosine", hsv_feature)


def load_encoder(name: str) -> Encoder:
    if name == "hsv":
        return HSV
    if name == "dinov2":
        from .vit import VisionEncoder
        model = VisionEncoder(name)
        return Encoder("DINOv2 ViT-S/14", name, model, model.batch)
    raise ValueError(f"Unknown encoder: {name}")


@dataclass
class GalleryIndex:
    species: str
    encoder: Encoder
    entries: list[tuple[str, str, str, np.ndarray]]
    skipped: list[dict]


def pet_id(path: Path) -> str:
    """Use e.g. luna__front.jpg and luna__side.jpg for views of the same pet."""
    return path.stem.split("__", 1)[0].strip().casefold()


def rank_all(index: GalleryIndex, query_hash: str, vector: np.ndarray, excluded=()):
    """All encoders produce unit vectors. Preserve negative cosine scores."""
    excluded = set(excluded)
    ranked, skipped = [], index.skipped.copy()
    for name, identity, fingerprint, feature in index.entries:
        if fingerprint == query_hash:
            # Exclude this animal's other photos even if encountered earlier.
            excluded.add(identity)
        score = float(np.clip(vector @ feature, -1, 1))
        ranked.append((score, name, identity, fingerprint))

    # Break ties by filename. Never show two views of the same animal.
    matches, seen_ids, seen_images = [], set(), set()
    for score, name, identity, fingerprint in sorted(ranked, key=lambda row: (-row[0], row[1])):
        if identity in excluded:
            reason = "same animal or image as query"
        elif identity in seen_ids:
            reason = "another view of the same pet"
        elif fingerprint in seen_images:
            reason = "duplicate image"
        else:
            seen_ids.add(identity)
            seen_images.add(fingerprint)
            matches.append({"pet_id": identity, "file": name, "score": score})
            continue
        skipped.append({"file": name, "reason": reason})
    return {
        "method": index.encoder.method,
        "species": index.species,
        "eligible_pets": len(seen_ids),
        "matches": matches,
        "skipped": skipped,
    }


@dataclass(frozen=True, repr=False)
class ShortlistBaseline:
    """Private to one in-memory studio. No pixels, embeddings or model references."""
    generation: object
    digest: str
    species: str
    files: tuple[str, ...]
    scores: tuple[float, ...]


def rank(index: GalleryIndex, query_hash: str, vector: np.ndarray, excluded=(), *, generation=None):
    report = rank_all(index, query_hash, vector, excluded)
    if generation is not None and index.encoder.method == "dinov2":
        # Capture full precision before either the report or the UI rounds the score.
        top = report["matches"][:3]
        report["_baseline"] = ShortlistBaseline(generation, query_hash, index.species,
                                                tuple(m["file"] for m in top),
                                                tuple(m["score"] for m in top))
    report["matches"] = [dict(item, score=round(item["score"], 6)) for item in report["matches"][:3]]
    return report


@dataclass(frozen=True)
class SearchService:
    """The reference index is shared. The query, image fingerprint and scores are local."""
    index: GalleryIndex

    def search(self, image: Image.Image, *, original_hash=None, generation=None) -> dict:
        if image.mode != "RGB":
            raise ValueError("Expected an orientation-corrected RGB image")
        excluded = {pet for _, pet, digest, _ in self.index.entries if digest == original_hash}
        vector = self.index.encoder.encode(image)
        return rank(self.index, pixel_hash(image), vector, excluded, generation=generation)
