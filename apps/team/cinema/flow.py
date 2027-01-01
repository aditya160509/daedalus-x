"""The air of the wind tunnel, from the accepted solution of our own engineering site (run garuda_10mm_settled, 20 m/s).

Run once:    python apps/team/cinema/flow.py <folder with viz.json, viz.bin, velocity.json, velocity.bin> <flow.npz>

Out come, in mm of the real car from its front axle (x to the tail, +y to the driver's right): pressure on the skin, paint
lines, and threads followed through the solved speeds. Each thread knows when the air is where: so smoke can run on it.
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates

NOSE = -48.25  # where our car begins, from its front axle


def signed(x: np.ndarray) -> np.ndarray:
    return (x >> 1).astype(np.int64) ^ -(x & 1).astype(np.int64)


def unpacked_skin(meta: dict, raw: bytes) -> bytes:
    """The web copy keeps each number as the change from the one before, bytes sorted by weight (see `tunnel/packed.ts`)."""
    if "packed" not in meta:
        return raw
    b, out = np.frombuffer(raw, "u1"), bytearray(meta["bytes"])
    for part in meta["packed"]:
        at, n, k = part["at"], part["count"], part["stride"]
        if part["type"] == "u8":
            out[part["offset"] : part["offset"] + n] = raw[at : at + n]
            continue
        whole = signed(sum(b[at + j * n : at + (j + 1) * n].astype(np.uint32) << np.uint32(8 * j) for j in range(4)))
        for j in range(k):
            whole[j::k] = np.cumsum(whole[j::k])
        ready = (whole * part["step"]).astype("<f4") if part["type"] == "f32" else whole.astype("<u4")
        out[part["offset"] : part["offset"] + 4 * n] = ready.tobytes()
    return bytes(out)


def unpacked_air(meta: dict, raw: bytes) -> np.ndarray:
    """Five numbers for each point: speed in three directions, air or car, pressure."""
    nx, ny, nz = meta["dims"]
    b, n = np.frombuffer(raw, "u1").astype(np.uint16), nx * ny * nz
    out = np.empty((5, n), np.float32)
    for c in range(5):
        low = c * 2 * n
        whole = signed(b[low : low + n] | (b[low + n : low + 2 * n] << 8)).reshape(-1, nx).cumsum(1)
        out[c] = (((whole + 32768) % 65536) - 32768).ravel() * meta["packed_step"]
    return out


class Air:
    def __init__(self, folder: Path) -> None:
        m = json.loads((folder / "velocity.json").read_text())
        nx, ny, nz = m["dims"]
        v = unpacked_air(m, (folder / "velocity.bin").read_bytes())[:4].T.reshape(nz, ny, nx, 4)
        solid = v[..., 3] < 0.5
        near = distance_transform_edt(solid, return_distances=False, return_indices=True)
        self.v = np.moveaxis(v[..., :3][tuple(near)], -1, 0)
        self.solid, self.origin, self.step = solid.astype(np.float32), np.array(m["origin_m"]) * 1000, np.array(m["spacing_m"]) * 1000
        self.end = self.origin + self.step * (np.array((nx, ny, nz)) - 1)

    def at(self, p: np.ndarray) -> np.ndarray:
        """Speed over that of the wind; outside the box the plain wind."""
        k = ((p - self.origin) / self.step).T[::-1]
        out = np.stack([map_coordinates(c, k, order=1, mode="nearest") for c in self.v], -1)
        away = (p[:, 0] < self.origin[0]) | (p[:, 0] > self.end[0]) | (np.abs(p[:, 1]) > 122) | (p[:, 2] > self.end[2])
        out[away & (p[:, 0] < self.origin[0] + 1)] = (1, 0, 0)
        return out

    def threads(self, seeds: np.ndarray, before: float, after: float, step=1.6, points=220):
        """Follows the air both ways from the seeds. Gives places, speed and the time of the air, all with the same number of points."""
        ways = []
        for sign, far in ((-1, before), (1, after)):
            p, when = seeds.astype(float).copy(), np.zeros(len(seeds))
            rows, times = [p.copy()], [when.copy()]
            for _ in range(int(far / step)):
                a = self.at(p)
                fast = np.maximum(0.06, np.linalg.norm(a, axis=1))
                b = self.at(p + sign * 0.5 * step * a / fast[:, None])
                speed = np.maximum(0.06, np.linalg.norm(b, axis=1))
                p = p + sign * step * b / speed[:, None]
                p[:, 2] = np.maximum(p[:, 2], 0.5)
                when = when + sign * step / speed
                rows.append(p.copy())
                times.append(when.copy())
            ways.append((np.array(rows), np.array(times)))
        p = np.concatenate([ways[0][0][:0:-1], ways[1][0]])
        t = np.concatenate([ways[0][1][:0:-1], ways[1][1]])
        keep = np.linspace(0, len(p) - 1, points).round().astype(int)
        p, t = p[keep].transpose(1, 0, 2), t[keep].T
        speed = np.linalg.norm(self.at(p.reshape(-1, 3)), axis=1).reshape(t.shape)
        return p.astype(np.float32), speed.astype(np.float32), t.astype(np.float32)


def main(folder: Path, out: Path) -> None:
    meta = json.loads((folder / "viz.json").read_text())
    viz, blob = meta["layers"], unpacked_skin(meta, (folder / "viz.bin").read_bytes())
    read = lambda d: np.frombuffer(blob, {"f32": "<f4", "u32": "<u4", "u8": "u1"}[d["type"]], d["length"], d["offset"])  # noqa: E731
    skin = read(viz["surface"]["positions"]).reshape(-1, 3) * 1000
    shift = np.array((NOSE - skin[:, 0].min(), 0, 0))
    cp = read(viz["surface"]["scalar"])
    paint, cuts = read(viz["oilflow"]["positions"]).reshape(-1, 3) * 1000, read(viz["oilflow"]["offsets"]).astype(int)
    air, pick = Air(folder), np.random.default_rng(26)
    # Smoke: a comb of threads before the nose, and a rake higher up.
    y, z = np.meshgrid(np.linspace(-62, 62, 32), np.r_[np.linspace(3, 30, 8), np.linspace(36, 78, 7)])
    comb = np.stack([np.full(y.size, skin[:, 0].min() - 60), y.ravel(), z.ravel()], -1) + pick.normal(0, (0, 0.6, 0.5), (y.size, 3))
    got = {"smoke": air.threads(comb, 300, 620)}
    # Streamlines that touch the car: seeds a hair over the skin.
    some = skin[pick.choice(len(skin), 1400, replace=False)]
    some[:, 1] *= np.where(pick.random(len(some)) < 0.5, 1, -1)
    middle = np.array((skin[:, 0].mean(), 0, 16))
    out_ = some - middle
    over = some + 2.2 * out_ / np.linalg.norm(out_, axis=1, keepdims=True)
    over[:, 2] = np.maximum(over[:, 2], 2)
    got["near"] = air.threads(over[:520], 150, 330)
    # What turns behind the ends of the wings and the wheels.
    ends = []
    for x, yy, zz, r in ((skin[:, 0].max() - 6, 31, 50, 5), (skin[:, 0].max() - 20, 31, 12, 6), (skin[:, 0].min() + 8, 31, 6, 4)):
        for side in (-1, 1):
            a = pick.uniform(0, 2 * np.pi, 34)
            ends.append(np.stack([np.full(34, x), side * yy + r * np.cos(a) * pick.uniform(0.2, 1, 34), np.maximum(2, zz + r * np.sin(a) * pick.uniform(0.2, 1, 34))], -1))
    got["turning"] = air.threads(np.concatenate(ends), 24, 380)
    kept = {}
    for name, (p, speed, t) in got.items():
        kept |= {f"{name}/p": p + shift, f"{name}/speed": speed, f"{name}/t": t}
        print(name, p.shape, "speed", speed.min().round(2), speed.max().round(2), "x", (p[..., 0].min() + shift[0]).round(), (p[..., 0].max() + shift[0]).round())
    np.savez_compressed(out, skin=(skin + shift).astype(np.float32), cp=cp, paint=(paint + shift).astype(np.float32), cuts=cuts, rub=read(viz["oilflow"]["scalar"]), **kept)
    print("skin", (skin + shift).min(0).round(1), (skin + shift).max(0).round(1), "paint lines", len(cuts) - 1, out.stat().st_size // 1000, "KB")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
