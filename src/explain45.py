"""Request-local explanations of a fixed PawTwin shortlist, without changing its order."""
from colorsys import hsv_to_rgb
from contextlib import ExitStack
from math import isfinite

import numpy as np
from PIL import Image, ImageStat

from .inference29 import probe_batch
from .preprocessing import center_crop
from .retrieval import HSV
from .vit import PREPROCESS


def _swatch(index):
    """Use bin midpoints. The HSV encoder pools all near-neutral shades."""
    h, tail = divmod(int(index), 16)
    s, v = divmod(tail, 4)
    hue = (h + .5) / 12
    saturation = (s * 64 + 31.5) / 255 if s else 0
    value = (v * 64 + 31.5) / 255
    return "#" + "".join(f"{round(255*x):02x}" for x in hsv_to_rgb(hue, saturation, value))


def _colors(query, target):
    """Factor the actual HSV cosine into nonnegative contributions, not area shares."""
    terms = query * target
    if terms.shape != (192,) or not np.isfinite(terms).all() or np.any(terms < 0):
        raise ValueError("Invalid HSV feature")
    total = float(terms.sum())
    if total <= 0:
        return 0.0, []
    top = np.argsort(-terms, kind="stable")[:3]
    swatches = [dict(hex=_swatch(i), share=round(float(terms[i]) / total, 6))
                for i in top if terms[i] > 0]
    return round(min(1.0, total), 6), swatches


def _input_square(photo):
    """Keep the 256 square whose inner 224 pixels are exactly the DINOv2 model input."""
    shortest = PREPROCESS["dinov2"]["shortest"]
    if shortest != 256:
        raise ValueError("Check the occlusion grid against DINOv2 preprocessing")
    size = tuple(shortest*n // min(photo.size) for n in photo.size)
    x, y = ((n - shortest) // 2 for n in size)
    with photo.resize(size, Image.Resampling.BICUBIC) as resized:
        return resized.crop((x, y, x+shortest, y+shortest))


def _measure(photo, encoder, preview, *, need_baseline):
    """Four probes in one batch, regardless of the number of returned matches."""
    with ExitStack() as stack:
        square = stack.enter_context(_input_square(photo))
        field = stack.enter_context(square.crop((16, 16, 240, 240)))
        pixel = tuple(round(x) for x in ImageStat.Stat(field).mean)
        probes = []
        for y in (16, 128):
            for x in (16, 128):
                masked = stack.enter_context(square.copy())
                masked.paste(pixel, (x, y, x+112, y+112))
                probes.append(masked)
        baseline = encoder.encode(square) if need_baseline else None
        with probe_batch():
            variants = encoder.batch(probes)
        if (variants.shape != (4, 384) or not np.isfinite(variants).all()
                or (need_baseline and (baseline.shape != (384,) or not np.isfinite(baseline).all()))):
            raise ValueError("Invalid DINOv2 features")
        return preview(field), baseline, variants


def _similarity(vector, reference):
    raw = float(vector @ reference)
    if not isfinite(raw):
        raise ValueError("Invalid reference")
    return min(1.0, max(-1.0, raw))


def _strongest(drops):
    """Suppress tiny or effectively tied peaks instead of inventing a winner."""
    first, second = sorted(range(4), key=drops.__getitem__, reverse=True)[:2]
    if drops[first] >= .001 and round(drops[first]-drops[second], 6) >= .001:
        return first
    return None


def evidence(photo, method, encoder, pairs, preview, *, baseline_scores=None):
    """Return plain JSON scalars and a preview. No model state or upload is retained."""
    if method == "dinov2":
        if baseline_scores is not None and (len(baseline_scores) != len(pairs)
                or any(not isfinite(s) or not -1 <= s <= 1 for s in baseline_scores)):
            raise ValueError("Invalid shortlist scores")
        url, original, variants = _measure(photo, encoder, preview, need_baseline=baseline_scores is None)
    elif method == "hsv":
        with center_crop(photo) as field:
            url = preview(field)
    else:
        raise ValueError("Unsupported method")
    colors = HSV.encode(photo)
    items = []
    for i, (reference, palette) in enumerate(pairs):
        color_score, swatches = _colors(colors, palette)
        score, drops = color_score, []
        if method == "dinov2":
            score = _similarity(original, reference) if baseline_scores is None else baseline_scores[i]
            drops = [round(score - _similarity(row, reference), 6) for row in variants]
        items.append(dict(score=round(score, 6), color_score=color_score, colors=swatches,
                          drops=drops, strongest=_strongest(drops) if drops else None))
    return dict(method=method, preview=url, items=items)
