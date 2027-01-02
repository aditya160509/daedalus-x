"""What flickers, and how it is calmed. Works on finished pictures in a row.

steady.py measure <folder of a shot>...     how much is left of a picture when its neighbours are moved onto it
steady.py calm <folder of a shot> <out>     each picture with a share of its two neighbours, where they truly show the same thing

Neighbours are moved by optical flow (DIS, OpenCV). Where the flow there and back does not agree something was hidden before: there
nothing is mixed. What is mixed may not leave the range of colours round the pixel, so there are no ghosts. The grain is not touched:
only what lies between the two fine and coarse sizes of a flicker (2 to 24 pixels) is calmed.
"""

import sys
from pathlib import Path

import cv2
import numpy as np


def read(file) -> np.ndarray:
    return cv2.imread(str(file)).astype(np.float32) / 255


def grey(a) -> np.ndarray:
    return cv2.cvtColor((cv2.GaussianBlur(a, (0, 0), 1.0) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)


FLOW = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)


def moved(a: np.ndarray, b: np.ndarray):
    """`b` laid onto `a`, and where that can be trusted (0 to 1)."""
    ga, gb = grey(a), grey(b)
    there, back = FLOW.calc(ga, gb, None), FLOW.calc(gb, ga, None)
    h, w = ga.shape
    x, y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mx, my = x + there[..., 0], y + there[..., 1]
    put = cv2.remap(b, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    again = cv2.remap(back, mx, my, cv2.INTER_LINEAR)
    wrong = np.linalg.norm(there + again, axis=-1)
    fast = np.linalg.norm(there, axis=-1)
    inside = (mx > 1) & (mx < w - 2) & (my > 1) & (my < h - 2)
    trust = np.clip(1.5 - wrong / (0.5 + 0.04 * fast), 0, 1) * inside
    return put, cv2.GaussianBlur(trust.astype(np.float32), (0, 0), 1.5)


def band(a) -> np.ndarray:
    return cv2.GaussianBlur(a, (0, 0), 1.0) - cv2.GaussianBlur(a, (0, 0), 12.0)


def measure(folder: Path) -> tuple:
    files = sorted(folder.glob("*.png"))
    left = []
    for p, q, r in zip(files, files[1:], files[2:], strict=False):
        if int(r.stem) - int(p.stem) != 2:
            continue
        a, (x, t), (y, u) = read(q), *(moved(read(q), read(o)) for o in (p, r))
        both = np.minimum(t, u) > 0.7
        if both.mean() < 0.05:
            continue
        off = np.abs(band(a) - band((x + y) / 2)).mean(-1)[both]
        left.append((float(off.mean()) * 255, float(np.percentile(off, 99)) * 255, int(q.stem)))
    return left


def calm(folder: Path, out: Path, much=0.66) -> None:
    out.mkdir(parents=True, exist_ok=True)
    files = {int(f.stem): f for f in folder.glob("*.png")}
    for k, file in sorted(files.items()):
        a = read(file)
        total, weight = a.copy(), np.ones(a.shape[:2] + (1,), np.float32)
        low = cv2.erode(cv2.GaussianBlur(a, (0, 0), 0.8), np.ones((5, 5)))
        high = cv2.dilate(cv2.GaussianBlur(a, (0, 0), 0.8), np.ones((5, 5)))
        for other in (k - 1, k + 1):
            if other in files:
                b, t = moved(a, read(files[other]))
                near = np.exp(-((np.abs(cv2.GaussianBlur(a - b, (0, 0), 3)).max(-1) / 0.06) ** 2))  # a flash is no flicker
                w = (t * near * much)[..., None]
                total, weight = total + np.clip(b, low - 0.01, high + 0.01) * w, weight + w
        mixed = total / weight
        cv2.imwrite(str(out / file.name), np.clip((a + band(mixed) - band(a)) * 255 + 0.5, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    if sys.argv[1] == "calm":
        calm(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        for d in sys.argv[2:]:
            left = measure(Path(d))
            if left:
                worst = max(left, key=lambda v: v[1])
                print(f"{d}: {np.mean([v[0] for v in left]):.2f} of 255 in the middle, worst hundredth {np.mean([v[1] for v in left]):.1f}, most at picture {worst[2]} ({worst[1]:.1f})")
