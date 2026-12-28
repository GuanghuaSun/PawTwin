"""Local DINOv2-S/14 embedding extraction. No network or alternate model backend."""
from hashlib import file_digest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DIMENSIONS = {"dinov2": 384}
WEIGHTS = {"dinov2": ROOT / "models" / "dinov2-vision.bin"}
SOURCES = {
    "dinov2": ("facebook/dinov2-small", "ed25f3a31f01632728cabb09d1542f84ab7b0056",
               88297097, "1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050"),
}
PREPROCESS = {
    "dinov2": dict(shortest=256, mean=[0.485, 0.456, 0.406],
                   std=[0.229, 0.224, 0.225], patch=14, output="pooler_output"),
}
BATCH = 4


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(name):
    path = WEIGHTS[name]
    if (path.resolve() != path or not path.is_file() or path.stat().st_size != SOURCES[name][2]
            or digest(path) != SOURCES[name][3]):
        raise ValueError("Missing or invalid DINOv2 weights. Check the authorized model input.")


def unit_vectors(matrix, n, dim):
    matrix = np.asarray(matrix, dtype=np.float32)
    if matrix.shape != (n, dim) or not np.isfinite(matrix).all():
        raise ValueError("Unexpected vision embeddings")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or np.any(norms < 1e-8):
        raise ValueError("Invalid embedding length")
    return matrix / norms


def _model(name):
    import torch

    # Construct shapes only. Assign the file-backed tensors without a second RAM copy.
    state = torch.load(WEIGHTS[name], map_location="cpu", weights_only=True, mmap=True)
    from .dino_cpu import build
    return build(state, PREPROCESS[name])


class VisionEncoder:
    """CPU-only vision inference. No text inputs, labels, online APIs or fine-tuning."""

    def __init__(self, name):
        if name not in DIMENSIONS:
            raise ValueError("Unknown vision encoder")
        verify(name)
        self.name = name
        try:
            self.model, self.transform = _model(name)
        except ImportError as error:
            raise RuntimeError("Install the locked CPU dependencies") from error

    def batch(self, images):
        import torch
        if not images:
            raise ValueError("Provide at least one image")
        vectors = []
        with torch.inference_mode():
            for i in range(0, len(images), BATCH):
                group = images[i:i+BATCH]
                # Limit temporary buffers for extremely narrow uploads before resizing.
                if any(max(p.size) > 64 * min(p.size) for p in group):
                    raise ValueError("Image is too narrow for a square crop")
                x = self.transform(images=group, return_tensors="pt", input_data_format="channels_last")
                y = self.model(pixel_values=x.pixel_values)
                vectors.append(getattr(y, PREPROCESS[self.name]["output"]).numpy())
                del x, y
        return unit_vectors(np.concatenate(vectors), len(images), DIMENSIONS[self.name])

    def __call__(self, image):
        return self.batch([image])[0]
