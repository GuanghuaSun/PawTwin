"""Local, process-wide retrieval resources for the PawTwin competition demo."""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import Condition, Lock, Thread
from time import monotonic, perf_counter

import numpy as np
from PIL import Image, ImageOps

from .retrieval import SearchService, ShortlistBaseline
from . import gallery27
from .gallery27_pin import GALLERY_SHA as _GALLERY_SHA
from .competition_vectors import get_vectors
from .inference29 import inference_gate
from .retrieval import (EXTENSIONS, HSV, MAX_BYTES, MAX_PIXELS, GalleryIndex, load_encoder,
                        pet_id, pixel_hash, read_image, read_upload)
from .vit import digest


GALLERY = gallery27.ROOT / "gallery"


class ModelUnavailable(RuntimeError):
    """The chosen model could not load or run. The caller decides whether to switch."""


class GalleryUnavailable(RuntimeError):
    """The approved local gallery is missing, changed, or incomplete."""


def _check_gallery():
    # Require verified credits even if the reference pixels have not changed.
    if GALLERY == gallery27.ROOT / "gallery":
        if gallery27.gallery_digests(gallery27.catalog()) != _GALLERY_SHA:
            raise GalleryUnavailable("Gallery and attribution disagree")
    manifest = []
    for species, expected in _GALLERY_SHA.items():
        folder = GALLERY / species
        if GALLERY.is_symlink() or folder.is_symlink() or not folder.is_dir():
            raise GalleryUnavailable("Missing or linked gallery")
        files = sorted(p for p in folder.iterdir() if p.suffix.lower() in EXTENSIONS)
        if len(files) != 30 or any(p.is_symlink() or not p.is_file() or p.stat().st_size > MAX_BYTES
                                   for p in files):
            raise GalleryUnavailable("Unexpected gallery contents")
        fingerprint = sha256()
        for path in files:
            checksum = digest(path)
            fingerprint.update(path.name.encode("utf-8") + b"\0" + bytes.fromhex(checksum))
            manifest.append((species + "/" + path.name, checksum))
        if fingerprint.hexdigest() != expected:
            raise GalleryUnavailable("Unverified gallery photos")
    return tuple(manifest)


def preview(image):
    """Encode a preview without caching the caller's pixels."""
    small = ImageOps.contain(image, (560, 560), Image.Resampling.LANCZOS) if max(image.size) > 560 else image
    buf = BytesIO()
    small.save(buf, "JPEG", quality=84)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@dataclass(frozen=True)
class _Portrait:
    source: bytes
    pixels: str
    url: str
    hsv: np.ndarray

    def open(self):
        """Give each consumer its own lazy handle to the verified original."""
        image = Image.open(BytesIO(self.source), formats=["JPEG", "PNG"])
        # Only ordinary, orientation-free RGB JPEGs can skip normalization.
        if image.format == "JPEG" and image.mode == "RGB" and "exif" not in image.info:
            image.info.clear()
            return image
        image.close()
        return read_upload(self.source)


_portrait_lock = Lock()
_checks = ThreadPoolExecutor(max_workers=3, thread_name_prefix="pawtwin-preview")


def candidates(engine, matches):
    """Bound the number of parallel gallery reads and preserve ranking order."""
    return list(_checks.map(engine.candidate, matches[:3]))


@lru_cache(maxsize=1)
def _prepare_references(folder, manifest):
    """Called under the portrait lock, only with the approved content manifest."""
    assets = {}
    for name, expected in manifest:
        path = folder / name
        if folder.is_symlink() or path.parent.is_symlink() or path.is_symlink():
            raise GalleryUnavailable("Linked reference")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if sha256(data).hexdigest() != expected:
            raise GalleryUnavailable("Gallery changed during warm-up")
        # Limit the lifetime of full-size decoded pixels to one reference.
        with read_upload(data) as image:
            hsv = HSV.encode(image)
            hsv.setflags(write=False)
            assets[name] = _Portrait(data, pixel_hash(image), preview(image), hsv)
    return assets


def build_index(references, species, encoder):
    """Reuse the exact HSV features extracted while preparing previews."""
    entries = [(name, pet, fp, asset.hsv if encoder is HSV else encoder.encode(asset.open()))
               for name, pet, fp, asset in references
               if name.startswith(species + "/")]
    return GalleryIndex(species, encoder, entries, [])


def _timed_search(service, photo, original_hash, generation=None):
    """Time only query preprocessing and feature extraction, once per search."""
    encoder = service.index.encoder
    elapsed = None

    def encode(image):
        nonlocal elapsed
        start = perf_counter()
        vector = encoder.encode(image)
        elapsed = perf_counter() - start
        return vector

    # Shallow copies keep the weights and gallery shared, the timer request-local.
    index = replace(service.index, encoder=replace(encoder, encode=encode))
    report = replace(service, index=index).search(photo, original_hash=original_hash, generation=generation)
    report["encode_seconds"] = elapsed
    return report


class _Engine:
    """Share one encoder across species. No query pixels or scores are cached."""

    def __init__(self, method):
        self.method = method
        self._generation_key = object()
        self._lock = inference_gate(method)
        self._retired = False
        self._services = {}
        self._photos = {}
        try:
            manifest = _check_gallery()
            with _portrait_lock:
                self._portraits = _prepare_references(GALLERY, manifest)
        except (OSError, ValueError) as error:
            raise GalleryUnavailable("Cannot read gallery") from error
        # Always verify local weights before reading the derived vector cache.
        encoder = load_encoder(method)
        references = [(name, pet_id(Path(name)), asset.pixels, asset)
                      for name, asset in self._portraits.items()]
        self.cache_state = "memory"
        vectors = None
        if method == "dinov2" and encoder.batch is not None:
            vectors, self.cache_state = get_vectors(encoder, _GALLERY_SHA, references, open_image=_Portrait.open)
            if self.cache_state != "hit":
                # The first visitor uses batch size one, unlike the gallery build.
                encoder.encode(references[0][3].open())
        for species in _GALLERY_SHA:
            if vectors is None:
                index = build_index(references, species, encoder)
            else:
                entries = [(*row[:3], vector) for row, vector in zip(references, vectors, strict=True)
                           if row[0].startswith(species + "/")]
                index = GalleryIndex(species, encoder, entries, [])
            if index.skipped or len(index.entries) != 30 or len({r[2] for r in index.entries}) != 30:
                raise GalleryUnavailable("Incomplete or duplicate gallery")
            for name, pet, fingerprint, vector in index.entries:
                self._photos[name] = (pet, fingerprint)
                vector.setflags(write=False)
            self._services[species] = SearchService(index)

    def _invalidate(self, state):
        # Exceptions can reference a user's photo. Only retain a short status string.
        with _changed:
            if _engines.get(self.method) is self:
                if state == "gallery_error":
                    _stop_gallery()
                    return
                del _engines[self.method]
                _state[self.method] = state
                _changed.notify_all()

    def check_current(self):
        """A request may still hold a reference to a retired engine after a retry."""
        if self._retired:
            raise GalleryUnavailable("The gallery was invalidated")

    def _verified_path(self, match):
        self.check_current()
        name = match.get("file") if isinstance(match, dict) else None
        if not isinstance(name, str) or name not in self._photos or name not in self._portraits:
            raise GalleryUnavailable("Unknown gallery file")
        pet, expected = self._photos[name]
        if match.get("pet_id") != pet:
            raise GalleryUnavailable("Mismatched gallery identity")
        path = GALLERY / name
        if GALLERY.is_symlink() or path.parent.is_symlink() or path.is_symlink():
            raise ValueError("Linked reference")
        return path, self._portraits[name], expected

    def candidate(self, match):
        """Verify the original bytes on every hit. No shared PIL object escapes."""
        try:
            path, asset, expected = self._verified_path(match)
            with path.open("rb") as stream:
                if asset.pixels != expected or stream.read(len(asset.source) + 1) != asset.source:
                    raise ValueError("Changed reference")
            image = asset.open()
            self.check_current()
            # Only verified, immutable gallery assets may supply a shared right-hand layer.
            image._pawtwin_reference = asset
            return image, asset.url
        except (OSError, ValueError) as error:
            self._invalidate("gallery_error")
            raise GalleryUnavailable("Gallery changed since warm-up") from error

    def thumbnail(self, match):
        """Uncached reference path retained for verification and legacy benchmarks."""
        try:
            path, _, expected = self._verified_path(match)
            photo = read_image(path)
            if pixel_hash(photo) != expected:
                raise ValueError("Changed reference")
        except (OSError, ValueError) as error:
            self._invalidate("gallery_error")
            raise GalleryUnavailable("Gallery changed since warm-up") from error
        photo.info.clear()
        self.check_current()
        return photo

    def _validate_query(self, photo, species):
        if species not in ("cat", "dog"):
            raise ValueError("Expected cat or dog")
        if (not isinstance(photo, Image.Image) or photo.mode != "RGB" or min(photo.size) < 1
                or photo.width * photo.height > MAX_PIXELS):
            raise ValueError("Expected a decoded RGB photo up to 32 megapixels")
        if self.method == "dinov2" and max(photo.size) > 64 * min(photo.size):
            raise ValueError("Image is too narrow for a square crop")

    def explain(self, photo, species, files, *, baseline=None):
        """Explain one server-side shortlist with the same resource gate as ranking."""
        from .explain45 import evidence

        self._validate_query(photo, species)
        if (not isinstance(files, (tuple, list)) or not 1 <= len(files) <= 3
                or not all(isinstance(f, str) for f in files) or len(set(files)) != len(files)):
            raise ValueError("Expected one to three distinct candidate IDs")
        index = self._services[species].index
        vectors = {row[0]: row[3] for row in index.entries}
        if not all(f in vectors and f in self._portraits for f in files):
            raise GalleryUnavailable("Unknown candidate for this species")
        pairs = [(vectors[f], self._portraits[f].hsv) for f in files]
        with self._lock.explanation():
            self.check_current()
            try:
                scores = None
                if (self.method == "dinov2" and isinstance(baseline, ShortlistBaseline)
                        and baseline.generation is self._generation_key and baseline.species == species
                        and baseline.files == tuple(files) and baseline.digest == pixel_hash(photo)):
                    scores = baseline.scores
                result = evidence(photo, self.method, index.encoder, pairs, preview, baseline_scores=scores)
            except (OSError, RuntimeError, ValueError, ArithmeticError) as error:
                # A failed explanation must not retire a working search service.
                raise ModelUnavailable("No explanation available") from error
            self.check_current()
            return result

    def search(self, photo, species, *, original_hash=None):
        self._validate_query(photo, species)
        with self._lock:
            self.check_current()
            try:
                result = _timed_search(self._services[species], photo, original_hash, self._generation_key)
            except Exception as error:
                self.check_current()
                self._invalidate("model_error")
                raise ModelUnavailable("Local inference failed") from error
            self.check_current()
            return result


_changed = Condition()
_state = {"dinov2": "idle", "hsv": "idle"}
_engines = {}
_generation = 0


def _stop_gallery():
    """Called under _changed. Invalidate both methods and all outstanding builds."""
    global _generation
    _generation += 1
    for engine in _engines.values():
        engine._retired = True
    _engines.clear()
    for method, state in _state.items():
        if state != "idle":
            _state[method] = "gallery_error"
    _changed.notify_all()


def verified_credit(name):
    return verified_credits([name])[0]


def verified_credits(names):
    """Validate one catalog snapshot and return fresh credits in ranking order."""
    with _changed:
        generation = _generation
    try:
        rows = gallery27.catalog()
        return [gallery27.credit(name, rows=rows) for name in names]
    except (OSError, ValueError, KeyError) as error:
        with _changed:
            if generation == _generation:
                _stop_gallery()
        raise GalleryUnavailable("Cannot verify gallery credit") from error


def status(method="dinov2"):
    """Return idle, loading, ready, model_error or gallery_error without waiting for inference."""
    if method not in ("dinov2", "hsv"):
        raise ValueError("Expected dinov2 or hsv")
    with _changed:
        return _state[method]


def _prepare(method, generation):
    # Do expensive work outside the condition so HSV can run during DINOv2 startup.
    with _changed:
        if generation != _generation:
            return
    started = monotonic()
    try:
        engine = _Engine(method)
    except GalleryUnavailable:
        state = "gallery_error"
    except Exception:
        state = "model_error"
    else:
        state = "ready"
    with _changed:
        if generation != _generation:
            # A newer build may already be running or ready after an explicit retry.
            return
        if state == "gallery_error":
            _stop_gallery()
        else:
            if state == "ready":
                _engines[method] = engine
            _state[method] = state
            _changed.notify_all()
    cache = getattr(engine, "cache_state", "memory") if state == "ready" else "unavailable"
    print(f"PawTwin warmup {method}: {state} cache={cache} elapsed={monotonic()-started:.2f}s", flush=True)


def get_engine(method="dinov2"):
    """Return the requested singleton, waiting for any in-flight build of that method."""
    with _changed:
        current = status(method)
        if "gallery_error" in _state.values():
            raise GalleryUnavailable("The verified gallery is unavailable")
        generation = _generation
        if current == "idle":
            _state[method] = "loading"
            build = True
        else:
            build = False
    if build:
        _prepare(method, generation)
    with _changed:
        _changed.wait_for(lambda: generation != _generation or _state[method] != "loading")
        if generation != _generation or _state[method] == "gallery_error":
            raise GalleryUnavailable("The verified gallery is unavailable")
        if _state[method] != "ready":
            raise ModelUnavailable("The requested local model is unavailable")
        return _engines[method]


def warmup(method="dinov2"):
    """Synchronously initialize on the calling thread, without querying a user photo."""
    try:
        get_engine(method)
    except GalleryUnavailable:
        return "gallery_error"
    except ModelUnavailable:
        return "model_error"
    return status(method)


def start_warmup(method="dinov2"):
    """Start one background build. A page rerun never retries a failed model."""
    with _changed:
        current = status(method)
        if "gallery_error" in _state.values():
            return "gallery_error"
        if current == "idle":
            _state[method] = "loading"
            try:
                Thread(target=_prepare, args=(method, _generation),
                       name=f"pawtwin-{method}", daemon=True).start()
            except RuntimeError:
                _state[method] = "model_error"
                _changed.notify_all()
        return _state[method]


def retry(method="dinov2"):
    """Explicitly retry a failure without evicting a healthy or loading engine."""
    with _changed:
        if status(method) == "model_error":
            _state[method] = "idle"
        for key, state in _state.items():
            if state == "gallery_error":
                _state[key] = "idle"
        return start_warmup(method)


def start_demo():
    """Prepare both paths without blocking the UI or switching a user's selection."""
    start_warmup("hsv")
    start_warmup("dinov2")
