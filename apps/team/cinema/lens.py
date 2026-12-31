"""Glow as a lens makes it: from the light itself, before the picture is made of it.

Blender writes what the camera received, with lamps a hundred times as bright as paper. A small share of that light
strays in the glass: near every lamp a little, over the whole picture a breath. Only then the picture is developed.
The order follows `optics.py` of NVIDIA's rally film (see licenses/). `finish.py` adds what lies on the film: grain.
"""

import os
import tempfile
from pathlib import Path

import bpy
import numpy as np

STRAYS = ((0.0022, 0.050), (0.010, 0.030), (0.045, 0.018))  # how far (share of the width), and how much of the light
RED = 0.018  # what comes back through the film from behind it
MOST = 48.0


def _soft(x: np.ndarray, sigma: float) -> np.ndarray:
    """A blur in two passes. Wide ones are made on a smaller picture: nobody can see the difference."""
    k = max(1, int(sigma / 4))
    if k > 1:
        h, w = x.shape[0] // k * k, x.shape[1] // k * k
        small = np.pad(x, ((0, (h + k - x.shape[0]) % k), (0, (w + k - x.shape[1]) % k), (0, 0)), "edge")
        small = small.reshape(small.shape[0] // k, k, small.shape[1] // k, k, -1).mean((1, 3))
        soft = _soft(small, sigma / k)
        at = [np.clip((np.arange(n) + 0.5) / k - 0.5, 0, m - 1) for n, m in zip(x.shape[:2], soft.shape[:2], strict=True)]
        for axis in (0, 1):
            a = np.floor(at[axis]).astype(int)
            b = np.minimum(a + 1, soft.shape[axis] - 1)
            t = (at[axis] - a).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1)).astype(np.float32)
            soft = np.take(soft, a, axis) * (1 - t) + np.take(soft, b, axis) * t
        return soft
    r = int(3 * sigma) + 1
    line = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    line = (line / line.sum()).astype(np.float32)
    for axis in (0, 1):
        pad = [(r, r) if a == axis else (0, 0) for a in range(3)]
        y = np.pad(x, pad, "edge")
        x = sum(v * np.take(y, np.arange(i, i + x.shape[axis]), axis) for i, v in enumerate(line))
    return x


def develop(file: Path) -> None:
    """Takes the picture just rendered, lets its light stray, and writes it as `file` with the look of the scene."""
    scene = bpy.context.scene
    raw = Path(tempfile.mkdtemp()) / "raw.exr"
    kept = scene.render.image_settings.file_format
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode, scene.render.image_settings.color_depth = "RGB", "32"
    bpy.data.images["Render Result"].save_render(str(raw), scene=scene)
    image = bpy.data.images.load(str(raw))
    wide, high = image.size
    light = np.empty(wide * high * image.channels, np.float32)
    image.pixels.foreach_get(light)
    light = np.nan_to_num(light.reshape(high, wide, -1)[..., :3]).clip(0, None)
    strong = np.minimum(light, MOST)
    out = light * (1 - sum(v for _, v in STRAYS))
    for far, much in STRAYS:
        out += much * _soft(strong, far * wide)
    hot = np.maximum(strong.mean(2, keepdims=True) - 0.8, 0)
    out += RED * _soft(hot, 0.0035 * wide) * np.array((1.0, 0.24, 0.07), np.float32)
    new = bpy.data.images.new("developed", wide, high, alpha=False, float_buffer=True)
    new.colorspace_settings.name = image.colorspace_settings.name
    new.pixels.foreach_set(np.concatenate([out, np.ones((high, wide, 1), np.float32)], 2).ravel())
    scene.render.image_settings.file_format = "PNG" if kept != "PNG" else kept
    scene.render.image_settings.color_mode, scene.render.image_settings.color_depth = "RGB", "16"
    file.parent.mkdir(parents=True, exist_ok=True)
    half = file.with_name(file.stem + ".part.png")
    new.save_render(str(half), scene=scene)
    os.replace(half, file)
    raw.unlink()
    raw.parent.rmdir()
