"""Turns the crest and the wordmark into height maps.

1 on the drawing, falling softly over its edge.

uv run --no-project --with numpy --with scipy --with pillow --with cairosvg \
    python apps/team/cinema/marks.py <out folder>
"""

import io
import re
import sys
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

SOURCE = Path(__file__).parents[1] / "src" / "mark.ts"
WIDE = 2048
EDGE = 0.004  # width of the slope, as a part of the picture


def main(out: Path) -> None:
    drawings = dict(re.findall(r"export const (\w+) = `(.*?)`", SOURCE.read_text(), re.S))
    for name in ("CREST", "MARK"):
        svg = (
            drawings[name]
            .replace("currentColor", "#fff")
            .replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        )
        flat = cairosvg.svg2png(svg.encode(), output_width=WIDE, background_color="#000")
        on = np.pad(np.asarray(Image.open(io.BytesIO(flat)).convert("L")) > 127, WIDE // 32)
        inside, outside = distance_transform_edt(on), distance_transform_edt(~on)
        height = np.clip((inside - outside) / (2 * EDGE * WIDE) + 0.5, 0, 1)
        height = height * height * (3 - 2 * height)
        Image.fromarray((height * 65535).astype(np.uint16)).save(out / f"{name.lower()}.png")
        print(name, height.shape, f"{on.mean():.0%} covered")


main(Path(sys.argv[1]))
