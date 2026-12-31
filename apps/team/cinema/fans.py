"""Makes the crowd: people with coats, hair, hands and faces who cheer, clap and hold up a phone.

The bodies come from `people.py` of Leon Lin's city-after-dark (MIT, see licenses/), which is run
from a copy of that project and not kept here. New are the poses of a crowd, and the way out to Blender.

python apps/team/cinema/fans.py <city-after-dark/city> <people.npz>     (numpy, scipy, numba)
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

CITY = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(CITY), str(CITY / "kit")]
import mats  # noqa: E402
import people as p  # noqa: E402

_upper = p._upper


def _taller(c, d, j):
    """The original looks for cloth up to the neck only. Raised sleeves are higher than that."""
    f, low, high, hem = _upper(c, d, j)
    room = 0.12 * d["k"]
    ends = np.array([*j["wri"], *j["elb"]])
    return f, np.minimum(low, ends.min(0) - room), np.maximum(high, ends.max(0) + room), hem


p._upper = _taller

# Pose, which arm does what, how far the knees give, how far the head goes back.
POSES = ("cheer", "cheer", "fist", "phone", "clap", "cheer", "phone", "clap", "fist", "wait", "wait", "phone")


def pose(kind: str, seed: int):
    c = p._char(seed)
    c |= {"umb": None, "bag": None, "arms": None, "asw": 1.0}
    d, r = p._dims(c), np.random.default_rng(seed + 501)
    tall, leg = c["H"], d["th"] + d["sh"]
    give = {"cheer": 0.985, "fist": 0.975}.get(kind, 0.992) - r.uniform(0, 0.012)
    side = 1 if r.random() < 0.5 else -1
    hips = np.array([0.012 * tall * side, 0, d["ha"] + leg * give])
    pelvis = p.rot(1, -2.0 * side, r.uniform(-8, 8))
    chest = p.rot({"cheer": 5, "fist": 2, "phone": 1}.get(kind, -4), 3.0 * side, r.uniform(-9, 9))
    head = p.rot({"cheer": 12, "fist": 6, "phone": 9, "clap": 2}.get(kind, -2), r.uniform(-5, 5), r.uniform(-16, 16))

    def high(s, x, y, z, curl, palm=(0, 1, 0)):
        where = np.array([s * x * tall, y * tall, z * tall])
        return {"ik": where, "pole": (s, -0.15, -0.35), "f": (s * 0.12, 0.12, 1), "p": palm, "curl": curl}

    rest = {"fk": (4 + r.uniform(-3, 5), 8, 16 + r.uniform(0, 14))}
    if kind == "cheer":  # both arms up, never equally high
        wide = r.uniform(0.13, 0.27, 2)
        arms = [high(s, wide[i], r.uniform(0.0, 0.1), r.uniform(1.03, 1.14), r.choice((8, 18, 84))) for i, s in enumerate((1, -1))]
    elif kind == "fist":
        arms = [high(1, r.uniform(0.12, 0.18), 0.09, 1.1, 88), rest]
    elif kind == "phone":
        arms = [high(1, 0.075, 0.17, 0.985, 46, (0.1, 1, 0)), rest]
        if r.random() < 0.4:
            arms[1] = high(-1, 0.02, 0.175, 0.965, 46, (-0.1, 1, 0))
    elif kind == "clap":
        gap = r.uniform(0.018, 0.07)
        arms = [{"ik": np.array([s * gap * tall, 0.18 * tall, 0.73 * tall]), "pole": (s, -0.5, -0.8),
                 "f": (-s * 0.25, 0.5, 0.85), "p": (-s, 0.1, 0), "curl": 14} for s in (1, -1)]  # fmt: skip
    else:
        arms = [rest, dict(rest)]
    if r.random() < 0.5 and kind == "fist":  # left-handed
        arms = [rest, high(-1, r.uniform(0.12, 0.18), 0.09, 1.1, 88)]
    feet = [(np.array([s * 0.055 * tall, r.uniform(-0.03, 0.05) * tall, d["ha"]]), p.rot(0, 0, -s * r.uniform(6, 18)),
             0.0, np.array([s * 0.2, 1, 0])) for s in (1, -1)]  # fmt: skip
    lift = [0.03 * tall if a.get("ik") is not None and a["ik"][2] > 0.9 * tall else 0 for a in arms]
    j = p._assemble(c, d, hips, pelvis, chest, head, feet, arms, lift)
    j["G"], j["ph"] = None, 0.0
    return c, d, j


def make(kind: str, seed: int, fine: float | None, coarse: int | None):
    c, d, j = pose(kind, seed)
    m = p._build(c, d, j, fine or 1.0, lod=coarse, umb=False)
    screen = None
    if kind == "phone":
        hand = j["hf"][0]
        screen = j["wri"][0] + hand["f"] * 0.10 + hand["p"] * 0.03
    v, n, _, t, k = m.arrays()
    return v, n, t, k, list(m.mats), screen


def main() -> None:
    out, names = {}, []

    def one(job):
        level, i, kind, seed, fine, coarse = job
        return level, i, make(kind, seed, fine, coarse)

    near = [("near", i, kind, i + 14 * (i % 3), 0.42, None) for i, kind in enumerate(POSES * 2)]
    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(one, near))
    p._LO[0] = True  # the far ones: a few hundred triangles each
    far = [("far", i, kind, i + 14 * (i % 5), None, 620) for i, kind in enumerate(POSES * 3)]
    done += [one(job) for job in far]
    for level, i, (v, n, t, k, look, screen) in done:
        where = {name: names.index(name) if name in names else (names.append(name) or len(names) - 1) for name in look}
        out[f"{level}{i}/v"], out[f"{level}{i}/n"] = v.astype(np.float32), n.astype(np.float32)
        out[f"{level}{i}/t"] = t.astype(np.int32)
        out[f"{level}{i}/k"] = np.array([where[name] for name in look], np.int16)[k]
        if screen is not None:
            out[f"{level}{i}/phone"] = screen.astype(np.float32)
        print(level, i, POSES[i % 12], len(t), "triangles, high", round(float(v[:, 2].max()), 2))
    out["names"] = np.array(names)
    out["paint"] = np.array([(*mats.REG[n]["col"], mats.REG[n]["rough"]) for n in names], np.float32)
    np.savez_compressed(sys.argv[2], **out)


if __name__ == "__main__":
    main()
