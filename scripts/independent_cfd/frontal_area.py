"""Frontal area (projection on the y-z plane) of a case's STL surfaces, rasterised at 0.05 mm."""
import json, struct, sys
import numpy as np
from PIL import Image, ImageDraw

def read_stl(p):
    data = open(p, 'rb').read()
    if data[:5] == b'solid' and b'facet' in data[:300]:
        v = [list(map(float, l.split()[1:])) for l in data.decode().splitlines() if l.strip().startswith('vertex')]
        return np.array(v).reshape(-1, 3, 3)
    n = struct.unpack('<I', data[80:84])[0]
    a = np.frombuffer(data[84:84 + 50 * n], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
    return a['v'].reshape(-1, 3, 3).astype(float)

case = sys.argv[1]
tris = np.concatenate([read_stl(f"{case}/constant/triSurface/{g}.stl") for g in ("body", "wheelsF", "wheelsR")])
res = 5e-5
yz = tris[:, :, 1:]
lo = yz.reshape(-1, 2).min(0)
px = ((yz - lo) / res).round().astype(int)
W, H = px.reshape(-1, 2).max(0) + 2
img = Image.new('1', (int(W), int(H)), 0)
d = ImageDraw.Draw(img)
for t in px:
    d.polygon([tuple(p) for p in t], fill=1, outline=1)
A = np.asarray(img).sum() * res * res
g = json.load(open(f"{case}/geom.json")); g["frontal_area_m2"] = A
json.dump(g, open(f"{case}/geom.json", "w"), indent=1)
print(case, f"{A*1e6:.1f} mm^2")
