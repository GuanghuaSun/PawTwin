"""CPU-only forward pass for PawTwin's verified DINOv2-S/14 checkpoint.

Only unmasked RGB crops at the fixed competition input size are supported.
All weights and the interpolated positions are read-only during inference.
"""

from types import SimpleNamespace

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from .inference29 import measuring_probes


def pixels(image, spec):
    """Reproduce the reference resize, center crop, rescale, and normalization."""
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    short = min(rgb.size)
    size = tuple(spec["shortest"] * n // short for n in rgb.size)
    resized = rgb.resize(size, Image.Resampling.BICUBIC)
    x, y = ((n - 224) // 2 for n in size)
    data = np.asarray(resized.crop((x, y, x + 224, y + 224)))
    # The reference rescales in float64 before normalizing in float32.
    data = data.astype(np.float64)
    data *= 1 / 255
    data = data.astype(np.float32)
    data -= np.asarray(spec["mean"], dtype=np.float32)
    data /= np.asarray(spec["std"], dtype=np.float32)
    return data.transpose(2, 0, 1)


def _shapes():
    shapes = {"embeddings.cls_token": (1, 1, 384), "embeddings.mask_token": (1, 384),
              "embeddings.position_embeddings": (1, 1370, 384),
              "embeddings.patch_embeddings.projection.weight": (384, 3, 14, 14),
              "embeddings.patch_embeddings.projection.bias": (384,),
              "layernorm.weight": (384,), "layernorm.bias": (384,)}
    for i in range(12):
        prefix = f"encoder.layer.{i}."
        for n in (1, 2):
            shapes[prefix + f"norm{n}.weight"] = (384,)
            shapes[prefix + f"norm{n}.bias"] = (384,)
            shapes[prefix + f"layer_scale{n}.lambda1"] = (384,)
        for name, out_size, in_size in (("attention.attention.query", 384, 384),
                                        ("attention.attention.key", 384, 384),
                                        ("attention.attention.value", 384, 384),
                                        ("attention.output.dense", 384, 384),
                                        ("mlp.fc1", 1536, 384), ("mlp.fc2", 384, 1536)):
            shapes[prefix + name + ".weight"] = (out_size, in_size)
            shapes[prefix + name + ".bias"] = (out_size,)
    return shapes


def build(state, spec):
    """Called with an already verified, memory-mapped CPU state dict."""
    shapes = _shapes()
    if (state.keys() != shapes.keys() or spec["patch"] != 14 or spec["shortest"] != 256
            or any(t.shape != shapes[k] or t.dtype != torch.float32 or t.device.type != "cpu"
                   for k, t in state.items())):
        raise ValueError("Unexpected DINOv2-S/14 checkpoint or geometry")

    # The 37 x 37 training grid always becomes 16 x 16 in this application.
    with torch.inference_mode():
        pos = state["embeddings.position_embeddings"]
        grid = pos[:, 1:].reshape(1, 37, 37, 384).permute(0, 3, 1, 2)
        dense = F.interpolate(grid, size=(16, 16), mode="bicubic", align_corners=False)
        positions = torch.cat((pos[:, :1], dense.flatten(2).transpose(1, 2)), dim=1)

    def transform(*, images, return_tensors, input_data_format):
        if return_tensors != "pt" or input_data_format != "channels_last":
            raise ValueError("Expected the competition RGB to PyTorch conversion")
        # Fill the final contiguous buffer directly. Keep only one source crop at a time.
        batch = np.empty((len(images), 3, 224, 224), dtype=np.float32)
        for i, image in enumerate(images):
            batch[i] = pixels(image, spec)
        return SimpleNamespace(pixel_values=torch.from_numpy(batch))

    def norm(x, prefix):
        return F.layer_norm(x, (384,), state[prefix + ".weight"], state[prefix + ".bias"], eps=1e-6)

    def linear(x, prefix):
        return F.linear(x, state[prefix + ".weight"], state[prefix + ".bias"])

    def forward(*, pixel_values):
        n = pixel_values.shape[0]
        occlusion = measuring_probes()
        if occlusion and (n != 4 or not torch.is_inference_mode_enabled()):
            raise ValueError("Occlusion requires exactly four inference probes")
        patch = "embeddings.patch_embeddings.projection."
        tiles = F.conv2d(pixel_values, state[patch + "weight"], state[patch + "bias"], stride=14)
        cls = state["embeddings.cls_token"].expand(n, -1, -1)
        x = torch.cat((cls, tiles.flatten(2).transpose(1, 2)), dim=1) + positions
        del tiles
        compact = torch.is_inference_mode_enabled()
        for i in range(12):
            prefix = f"encoder.layer.{i}."
            y = norm(x, prefix + "norm1")
            # Six attention heads share one 384-dimensional token.
            q, k, v = (linear(y, prefix + "attention.attention." + kind)
                       .reshape(n, 257, 6, 64).transpose(1, 2) for kind in ("query", "key", "value"))
            del y
            attn = F.scaled_dot_product_attention(q, k, v)
            del q, k, v
            # After the last attention all remaining operations are token-wise.
            # Preserve the full attention shape to keep the pinned CPU kernel.
            if occlusion and i == 11:
                attn = attn[:, :, :1]
                x = x[:, :1].contiguous()
            y = linear(attn.transpose(1, 2).reshape(n, -1, 384).contiguous(),
                       prefix + "attention.output.dense")
            del attn
            if compact:
                # Only mutate request-local temporaries, never inputs or weights.
                x.add_(y.mul_(state[prefix + "layer_scale1.lambda1"]))
                del y
                hidden = linear(norm(x, prefix + "norm2"), prefix + "mlp.fc1")
                F.gelu(hidden, out=hidden)
                y = linear(hidden, prefix + "mlp.fc2")
                x.add_(y.mul_(state[prefix + "layer_scale2.lambda1"]))
                del y
            else:
                x = x + state[prefix + "layer_scale1.lambda1"] * y
                hidden = F.gelu(linear(norm(x, prefix + "norm2"), prefix + "mlp.fc1"))
                x = x + state[prefix + "layer_scale2.lambda1"] * linear(hidden, prefix + "mlp.fc2")
                del y
            del hidden
        # A view of a single token can otherwise keep the entire activation buffer alive.
        pooled = norm(x, "layernorm")[:, 0].clone(memory_format=torch.contiguous_format)
        return SimpleNamespace(pooler_output=pooled)

    return forward, transform
