"""A light meter for finished pictures (after StudioBinder's lighting lesson): meter.py <folder>/<shot> ...
ratio   stops between the bright and the dark part of the picture (light to shadow)
key     how much of it is dark (under 5 % linear light): high means low key
subject how many stops our gold is brighter than what is round it
warm    colour of lights against colour of shadows, in stops of red over blue: warm light over cold shadow is a big plus number
burnt / dead   percent without any drawing left, white and black"""
import glob, os, sys
import numpy as np
from PIL import Image

print(f"{'shot':10} ratio  key  subject warm  burnt dead")
for d in sys.argv[1:]:
    R = []
    fs = sorted(glob.glob(d + "/*.png"))
    for f in fs[:: max(1, len(fs) // 12)]:
        a = np.asarray(Image.open(f).convert("RGB").resize((480, 270), Image.BOX), float) / 255
        rows = a.max((1, 2)) > 0.02  # without the bars
        if rows.sum() < 60:
            continue
        a = a[rows]
        l = a**2.2
        y = l @ (0.2126, 0.7152, 0.0722)
        s = np.sort(y.ravel())
        hi, lo = s[int(0.97 * len(s)) :].mean(), s[int(0.10 * len(s)) : int(0.30 * len(s))].mean()
        gold = (a[..., 0] > 1.25 * a[..., 2]) & (a[..., 0] > a[..., 1]) & (a[..., 1] > 1.12 * a[..., 2]) & (y > 0.02)
        sub = np.log2((np.percentile(y[gold], 80) + 1e-3) / (np.median(y[~gold]) + 1e-3)) if gold.mean() > 0.004 and (~gold).any() else np.nan
        rb = lambda m: np.log2((l[m][:, 0].mean() + 1e-3) / (l[m][:, 2].mean() + 1e-3))
        R.append((np.log2((hi + 1e-3) / (lo + 1e-3)), (y < 0.05).mean(), sub, rb(y >= np.percentile(y, 85)) - rb(y <= np.percentile(y, 40)), (a.min(-1) > 0.97).mean() * 100, (a.max(-1) < 0.02).mean() * 100))
    if R:
        m = np.nanmean(R, 0)
        print(f"{os.path.basename(d):10} {m[0]:5.1f} {m[1] * 100:4.0f}% {m[2]:6.1f} {m[3]:5.1f} {m[4]:6.1f} {m[5]:4.0f}")
