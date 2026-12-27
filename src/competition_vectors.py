"""Optional DINOv2 cache for verified postcard references only."""

from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from . import vit


DEFAULT_CACHE = vit.ROOT / "artifacts" / "studio" / "dinov2-commons27.bin"
_ROWS, _DIM = 60, 384
_SIZE = _ROWS * _DIM * 4


def _identity(gallery_sha, references):
    packages = {}
    for name in ("torch", "torchvision", "transformers", "numpy", "Pillow"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    spec = dict(format="pawtwin-dinov2-v1", gallery=gallery_sha,
                rows=[row[:3] for row in references], source=vit.SOURCES["dinov2"],
                preprocess=vit.PREPROCESS["dinov2"], crop=224, batch=vit.BATCH,
                shape=(_ROWS, _DIM), dtype="<f4", packages=packages)
    return sha256(json.dumps(spec, sort_keys=True).encode()).digest()


def _valid(matrix, count):
    return (matrix.shape == (count, _DIM) and matrix.dtype == np.float32
            and np.isfinite(matrix).all() and np.abs(matrix).max() <= 1.00001
            and np.allclose(np.linalg.norm(matrix, axis=1), 1, rtol=0, atol=1e-5))


def _usable(path):
    try:
        # Do not follow a redirected cache directory or replace a special file.
        return (path.parent.resolve() == path.parent.absolute() and not path.is_symlink()
                and (not path.exists() or path.is_file()))
    except (OSError, RuntimeError):
        return False


def _read(path, key):
    # Read a bounded, fixed-size record. Never deserialize a shape or Python object.
    try:
        if not _usable(path):
            return None
        with path.open("rb") as stream:
            checksum, raw = stream.read(32), stream.read(_SIZE + 1)
    except OSError:
        return None
    if len(raw) != _SIZE or checksum != sha256(key + raw).digest():
        return None
    matrix = np.frombuffer(raw, dtype="<f4").reshape(_ROWS, _DIM)
    return matrix if _valid(matrix, _ROWS) else None


def _write(path, key, matrix):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = matrix.astype("<f4", copy=False).tobytes()
    temp = NamedTemporaryFile(dir=path.parent, delete=False)
    part = Path(temp.name)
    try:
        with temp:
            temp.write(sha256(key + raw).digest() + raw)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def get_vectors(encoder, gallery_sha, references, *, cache_path=None, open_image=None):
    """Call only after checking the approved gallery and local model weights."""
    def photo(row):
        return row[3] if open_image is None else open_image(row[3])

    if (encoder.method != "dinov2" or len(references) != _ROWS
            or any(not row[0].startswith("cat/" if i < 30 else "dog/")
                   for i, row in enumerate(references))):
        raise ValueError("Expected the 60 verified DINOv2 references in species order")
    path = DEFAULT_CACHE if cache_path is None else Path(cache_path)
    key = _identity(gallery_sha, references)
    matrix = _read(path, key)
    if matrix is not None:
        # Warm single-image inference and check agreement with the stored batch.
        probe = np.asarray(encoder.encode(photo(references[0])))
        if (probe.shape == (_DIM,) and _valid(probe[None, :], 1)
                and np.allclose(probe, matrix[0], rtol=0, atol=2e-5)):
            return matrix, "hit"

    # Keep the original two 30-image indexes' batch boundaries, including tails.
    blocks = []
    for start in (0, 30):
        for i in range(start, start + 30, vit.BATCH):
            images = [photo(row) for row in references[i:min(i + vit.BATCH, start + 30)]]
            block = np.asarray(encoder.batch(images))
            if not _valid(block, len(images)):
                raise ValueError("Invalid DINOv2 gallery vectors")
            del images
            blocks.append(block)
    matrix = np.concatenate(blocks)
    matrix.setflags(write=False)
    try:
        if not _usable(path):
            return matrix, "uncached"
        _write(path, key, matrix)
    except OSError:
        return matrix, "uncached"
    return matrix, "built"
