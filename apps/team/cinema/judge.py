"""Says no to a picture that breaks the limits in docs/team-site/ENTRANCE-FILM.md.

It never says yes: eyes do that.

python apps/team/cinema/judge.py <picture> ...
"""

import sys

import numpy as np
from PIL import Image


def judge(file: str) -> bool:
    rgb = np.asarray(Image.open(file).convert("RGB"), dtype=float) / 255
    light = rgb @ (0.2126, 0.7152, 0.0722)
    hot = rgb[light >= np.quantile(light, 0.998)].mean(axis=0)
    limits = {
        "clipped": ((rgb.max(axis=2) > 0.985).mean(), 0.005),
        "near white": ((light > 0.92).mean(), 0.02),
        "milk in the shadows": (np.quantile(light, 0.05), 0.08),
        "empty black": ((light < 0.02).mean(), 0.6),
        "hottest gold has gone white": (hot[2] / hot[0], 0.75),
    }
    wrong = [
        f"{name} {value:.3f} (limit {most})"
        for name, (value, most) in limits.items()
        if value > most
    ]
    print(
        f"{file.split('/')[-1]}: median {np.median(light):.3f}, hottest {hot.round(2)}. "
        f"{'; '.join(wrong) or 'within limits'}"
    )
    return not wrong


sys.exit(0 if all([judge(f) for f in sys.argv[1:]]) else 1)
