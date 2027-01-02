"""A V10 of the great years: it turns to eighteen and a half thousand, screams, and growls under it.

Two voices on one crank. The first is measured: in a recording of a Ferrari of 2002 every half order of the crank was followed
over the whole range of speed (`v10.npz` holds nothing but these numbers). Its voice
is a ladder on two and a half times the crank, one step for each bank of five, and between the steps, at one and at three and a
half, small tones that growl because no two cylinders agree. The second is calculated, for the ear that is near: ten cylinders on the pipes of RallyBench (Matthew Abides, MIT, unchanged), with what
goes off in them when he lifts.
"""

from functools import cache

from pathlib import Path

import numpy as np

BANKS = ((0, 3, 1, 4, 2), (2, 0, 4, 1, 3))  # which of their runners each cylinder of a bank gets
FILL = np.array((1.00, 0.90, 1.08, 0.95, 1.05, 0.93, 1.02, 1.09, 0.97, 1.04))  # no two cylinders fill alike


@cache
def measured():
    """Turns a second, the level of ninety half orders at each, and the hiss between them; below 9,000 turns the voice of there."""
    d = np.load(Path(__file__).parent / "v10.npz")
    use = d["turns"] >= 145  # he stood at the fence: what the air took from the highest tones on the way is given back
    lift = 1 + 1.1 * np.clip((np.arange(1, 91) / 2 - 7) / 8, 0, 1)
    c, tone, hiss = d["turns"][use], np.array(d["tone"][use], float) * lift, np.array(d["hiss"][use], float)
    for _ in range(2):  # neighbours in speed agree more than one piece of a recording says
        tone = np.exp(np.apply_along_axis(lambda v: np.convolve(np.pad(v, 1, "edge"), (0.25, 0.5, 0.25), "valid"), 0, np.log(tone + 2e-3)))
    return c, tone, hiss


def orders(turn: np.ndarray, load: np.ndarray, rate: int, seed: int) -> np.ndarray:
    """The measured voice at `turn` (turns a second for each sample). Each tone breathes by itself: combustion is no oscillator."""
    r, n = np.random.default_rng(seed), len(turn)
    c, tone, hiss = measured()
    crank = np.cumsum(turn) / rate
    slow = np.arange(0, n + 512, 256)
    at = np.interp(slow, np.arange(n), turn)
    lie = np.clip(np.interp(at, c, np.arange(len(c))), 0, len(c) - 1.001)
    i, w = lie.astype(int), (lie % 1)[:, None]
    now = tone[i] * (1 - w) + tone[i + 1] * w
    out, where = np.zeros((n, 2)), np.arange(n)
    smooth = np.hanning(9) / np.hanning(9).sum()
    for h in range(tone.shape[1]):
        level = now[:, h]
        if level.max() < 3e-3:
            continue
        level = level * np.clip((0.46 * rate - at * (h + 1) / 2) / 2000, 0, 1)
        wander = [np.convolve(r.standard_normal(len(slow) + 8), smooth, "valid") * 1.9 for _ in range(3)]
        loud = np.interp(where, slow, level * np.exp(0.30 * wander[0]))
        for side in (0, 1):
            phase = np.interp(where, slow, 0.55 * wander[1 + side]) + r.uniform(0, 0.6) * side + 2.4 * h * h  # a fixed shape, no click
            out[:, side] += loud * np.sin(2 * np.pi * crank * (h + 1) / 2 + phase)
    # between the tones: gas. Its colour is measured too, and it comes in the beat of the firing
    spectrum = np.interp(np.fft.rfftfreq(8192, 1 / rate), np.arange(1, 91) / 2 * 240.0, hiss[len(c) // 2], left=0, right=hiss[len(c) // 2][-1] * 0.5)
    colour = np.fft.fftshift(np.fft.irfft(spectrum)) * np.hanning(8192)
    from scipy.signal import fftconvolve

    beat = 0.72 + 0.28 * np.cos(2 * np.pi * 5 * crank)
    gas = np.stack([fftconvolve(r.standard_normal(n), colour, "same") for _ in (0, 1)], 1)
    gas *= hiss[len(c) // 2].mean() * 5 / (gas.std() + 1e-9)
    return (out + gas * beat[:, None]) * (0.30 + 0.70 * load)[:, None]


def sound(e, S: dict, seed: int) -> np.ndarray:
    """Two columns: left and right pipe. `S` is what their `state` or our `revving` gives."""
    from scipy.signal import fftconvolve

    r, n = np.random.default_rng(seed), S["n"]
    conv = lambda x, h: fftconvolve(x, h)[:n]  # noqa: E731
    runner, tail, _ = e.pipes()
    c8 = S["cycle"] * 10
    k_all = np.arange(1, max(2, int(c8[-1])))
    at = np.interp(k_all, c8, S["t"])
    load, rpm = np.interp(at, S["t"], S["load"]), np.interp(at, S["t"], S["rpm"])
    spark = np.interp(at, S["t"], S["ign"]) * ~((rpm > e.LIMIT - 130) & (k_all % 5 < 2))
    rough = r.standard_normal(len(k_all))
    strong = np.clip(1 + (0.07 + 0.20 * (1 - load) ** 1.4) * (rough + 0.35 * np.roll(rough, 10)), 0.15, 2.2) * FILL[k_all % 10]
    fired = np.r_[0, strong * (0.13 + 0.87 * spark * (0.42 + 0.58 * load))]
    breath = np.r_[0, strong * (0.35 + 0.65 * load)]
    out = []
    for bank in (0, 1):
        col, flow = np.zeros(n), np.zeros(n)
        for j in range(5):
            c = 2 * j + bank
            x = c8 - c
            turn = np.floor(x / 10).astype(np.int64)
            k = np.clip(turn * 10 + c, 0, len(fired) - 1)
            angle = (x / 10 - turn) * 720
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


def both(e, S: dict, seed: int, rate: int, higher: float) -> np.ndarray:
    near = slower(sound(e, S, seed), e.SR, rate, higher)
    n = len(near)
    t = np.arange(n) / rate * higher
    load = np.interp(t, S["t"], S["load"])
    spark = np.interp(t, S["t"], S["ign"])
    far = orders(np.interp(t, S["t"], S["rpm"]) * higher / 60, load * (0.25 + 0.75 * spark), rate, seed + 50)
    far = np.tanh(1.5 * far / (np.percentile(np.abs(far), 99.5) + 1e-9))
    near = near / (np.percentile(np.abs(near), 99.5) + 1e-9)
    loud = (0.25 + 0.75 * load**0.7) * (0.50 + 0.50 * np.clip(np.interp(t, S["t"], S["rpm"]) / 7500, 0, 1))
    return (0.78 * far + 0.42 * near) * loud[:, None]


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
        goal = 1900 + 6600 * p if steps[i] / higher > feet[1][0] else 0
        now += (goal - now) * (0.055 if goal > now else 0.024)
        rev[i] = min(now, e.LIMIT - 20)
    rpm = np.interp(t, steps, rev) + 25 * np.interp(t, steps, np.random.default_rng(seed).standard_normal(len(steps)))
    thr = np.interp(t, steps, foot)
    S = {"t": t, "n": n, "T": float(t[-1]), "rpm": np.maximum(rpm, 60), "thr": thr, "ign": (rpm > 350).astype(float), "load": np.clip(0.10 + 0.95 * thr, 0, 1)}
    S["cycle"] = np.cumsum(S["rpm"] / 120) / e.SR
    return both(e, S, seed, rate, higher)


def slower(x: np.ndarray, theirs: int, rate: int, higher: float) -> np.ndarray:
    at = np.arange(0, len(x) - 1, higher * theirs / rate)
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
