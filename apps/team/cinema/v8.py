"""A V8 that rages, out of the pipes of RallyBench (Matthew Abides, MIT, `rallybench/sound_engine.py`, unchanged).

Theirs has five cylinders in a line and one pipe. Ours has two banks of four with a flat crank: left and right fire in turn, each
bank has its own manifold and its own pipe, and the two are never quite alike. That is where the growl comes from. Pressure in
the pipes, the shock of loud waves, charge that goes off when he lifts, air box and gears are calculated as they do it.
"""

from functools import cache

import numpy as np

BANKS = ((0, 3, 1, 4), (2, 0, 4, 1))  # which of their runners each cylinder of a bank gets
FILL = np.array((1.00, 0.90, 1.08, 0.95, 1.05, 0.93, 1.02, 1.09))  # no two cylinders fill alike


def sound(e, S: dict, seed: int) -> np.ndarray:
    """Two columns: left and right pipe. `S` is what their `state` or our `revving` gives."""
    from scipy.signal import fftconvolve

    r, n = np.random.default_rng(seed), S["n"]
    conv = lambda x, h: fftconvolve(x, h)[:n]  # noqa: E731
    runner, tail, _ = e.pipes()
    c8 = S["cycle"] * 8
    k_all = np.arange(1, max(2, int(c8[-1])))
    at = np.interp(k_all, c8, S["t"])
    load, rpm = np.interp(at, S["t"], S["load"]), np.interp(at, S["t"], S["rpm"])
    spark = np.interp(at, S["t"], S["ign"]) * ~((rpm > e.LIMIT - 130) & (k_all % 4 < 2))
    rough = r.standard_normal(len(k_all))
    strong = np.clip(1 + (0.07 + 0.20 * (1 - load) ** 1.4) * (rough + 0.35 * np.roll(rough, 8)), 0.15, 2.2) * FILL[k_all % 8]
    fired = np.r_[0, strong * (0.13 + 0.87 * spark * (0.42 + 0.58 * load))]
    breath = np.r_[0, strong * (0.35 + 0.65 * load)]
    out = []
    for bank in (0, 1):
        col, flow = np.zeros(n), np.zeros(n)
        for j in range(4):
            c = 2 * j + bank
            x = c8 - c
            turn = np.floor(x / 8).astype(np.int64)
            k = np.clip(turn * 8 + c, 0, len(fired) - 1)
            angle = (x / 8 - turn) * 720
            u = np.maximum(angle, 0) / (25 - 7 * S["load"])
            q = fired[k] * u * u * np.exp(2 * (1 - np.minimum(u, 60)))
            q += 0.20 * breath[k] * np.where((angle > 25) & (angle < 265), np.sin(np.pi * np.clip((angle - 25) / 240, 0, 1)) ** 2, 0)
            flow += q
            col += conv(q, runner[BANKS[bank][j]])
        col = e.hpf(col, 18, 1)
        col /= np.percentile(np.abs(col), 99.5) + 1e-9
        # what was not burnt goes off in the pipe when he lifts, and after each cut of the spark
        lifted = np.clip((0.22 - S["load"]) / 0.22, 0, 1) * (S["rpm"] > 4300)
        bangs, m = np.zeros(n), int(0.06 * e.SR)
        for i in np.nonzero(r.random(len(at)) < np.interp(at, S["t"], lifted) * 0.10 + 0.25 * (spark < 0.5))[0]:
            a = int((at[i] + r.uniform(0.001, 0.004)) * e.SR)
            b = np.exp(-np.arange(m) / e.SR / (0.007 + 0.008 * r.random())) * r.standard_normal(m) * 0.4
            w = int(0.0016 * e.SR)
            b[:w] += np.sin(np.pi * np.arange(w) / w) ** 1.5 * 1.6
            b = b[: max(0, n - a)]
            bangs[a : a + len(b)] += r.lognormal(-0.4, 0.5) * b
        hot = e.steepen(col + bangs, 0.00050)
        jet = e.bp(r.standard_normal(n), 600, 9000, 1) * np.maximum(e.lp(np.maximum(flow, 0), 1800, 1), 0) ** 1.7
        out.append(conv(hot + 0.22 * jet * (0.3 + 0.7 * S["load"]), tail))
    out = np.stack(out, 1)
    out /= np.percentile(np.abs(out), 99.5) + 1e-9
    late = int(0.0011 * e.SR)
    out = np.stack([out[:, 0] + 0.55 * np.r_[np.zeros(late), out[:-late, 1]], out[:, 1] + 0.55 * np.r_[np.zeros(late), out[:-late, 0]]], 1)
    box = e.intake(S)[:n]
    teeth = e.gearbox(S)[:n] if "run" in S else 0
    box = box / (np.percentile(np.abs(box), 99.5) + 1e-9)
    # chest: the lowest orders once more, pushed until they are fat; and the whole thing into a tape that cannot take it
    chest = np.tanh(3.0 * np.stack([e.lp(out[:, c], 210, 2) for c in (0, 1)], 1))
    mix = np.tanh(1.5 * out) + 0.55 * chest + 0.30 * box[:, None]
    if "run" in S:
        mix += 0.12 * (teeth / (np.percentile(np.abs(teeth), 99.5) + 1e-9))[:, None]
    loud = (0.22 + 0.78 * S["load"] ** 0.7) * (0.45 + 0.55 * np.clip(S["rpm"] / 7500, 0, 1))
    return mix * loud[:, None]


@cache
def revving(feet: tuple, seconds: float, rate: int, higher: float, seed=5) -> np.ndarray:
    """He stands and plays with the pedal: `feet` are (second, how far down). Revs follow with the weight of the engine."""
    import motor

    e = motor.theirs()
    n = int(seconds * higher * e.SR)
    t = np.arange(n) / e.SR
    steps = np.arange(0, seconds * higher, 1 / 240)
    foot = np.interp(steps / higher, *zip(*feet, strict=True))
    rev, now = np.zeros(len(steps)), 0.0
    for i, p in enumerate(foot):  # up like a whip, down a little slower; the limiter stutters
        goal = 1500 + 7000 * p if steps[i] / higher > feet[1][0] else 0
        now += (goal - now) * (0.040 if goal > now else 0.016)
        rev[i] = min(now, e.LIMIT - 20)
    rpm = np.interp(t, steps, rev) + 25 * np.interp(t, steps, np.random.default_rng(seed).standard_normal(len(steps)))
    thr = np.interp(t, steps, foot)
    S = {"t": t, "n": n, "T": float(t[-1]), "rpm": np.maximum(rpm, 60), "thr": thr, "ign": (rpm > 350).astype(float), "load": np.clip(0.10 + 0.95 * thr, 0, 1)}
    S["cycle"] = np.cumsum(S["rpm"] / 120) / e.SR
    return slower(sound(e, S, seed), e.SR, rate, higher)


def slower(x: np.ndarray, theirs: int, rate: int, higher: float) -> np.ndarray:
    at = np.arange(0, len(x) - 1, higher * theirs / rate)
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
