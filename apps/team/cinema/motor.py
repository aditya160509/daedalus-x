"""The engine of the race: `v10.py` on the pipes of RallyBench (Matthew Abides, MIT, `rallybench/`, unchanged), driven by our own drive.

Theirs calculates pipes, valves, a turbo, straight-cut gears and the charge that goes off in the exhaust, out of speed and pedal.
It is a rally engine with six gears up to 144 km/h. Ours runs to 300 and turns half as fast again: so it gets our speed in its
measure, and what comes out is played faster by `HIGHER`. The black cars have the same engine, lower and duller.
"""

import sys
import types
from functools import cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
HIGHER = 2.24  # theirs ends at 8,200 turns, ours at 18,400
SHARE = 40.0 / 84.0  # their fastest gear over ours


@cache
def theirs():
    place = str(HERE / "rallybench")
    if place not in sys.path:
        sys.path.insert(0, place)
    sys.modules.setdefault("hardpoints", types.SimpleNamespace(TYRE_R=0.317))
    import sound_engine

    return sound_engine


@cache
def sound(shot: str, k: int, rate: int):
    """The V10 of car `k` (`v10.py`) from the first picture of `shot` on, left and right pipe; who places it turns them.

    Gives an array at `rate`, and the second of the race that its first value belongs to.
    """
    import drive3

    e, r = theirs(), drive3.run(shot, k)
    begin, end = -0.9, min(r["t"][-1] - 0.05, 13.6 if shot == "dive" else 4.6)
    t = np.arange(0, (end - begin) * HIGHER, 1 / 240)  # their clock runs faster than ours, and is slowed down again below
    get = lambda name: np.interp(begin + t / HIGHER, r["t"], r[name])  # noqa: E731
    v = get("v") * SHARE
    gear = np.searchsorted(e.TOP * 0.965, v) + 1
    gear = np.clip(gear, 1, 6)
    for i in range(1, len(gear)):  # no gear for less than a third of a second
        if gear[i] != gear[i - 1] and (gear[max(0, i - 110) : i] != gear[i - 1]).any():
            gear[i] = gear[i - 1]
    push = get("ax") / 13.0 * 4.2
    push = np.where(push > -0.75, np.maximum(push, 4.0), push)  # a racing foot knows two places: all of it, or the brake
    run = {"t": t, "v": v, "ax": push, "ay": get("ay") * 0.15, "gear": gear, "load": np.full((len(t), 4), 2673.0), "slide": get("slide"), "acz": np.gradient(get("z"), 1 / 240) * 3}
    s = e.state(run, seed=32 + k)
    import v10

    higher = HIGHER if k == 0 else HIGHER * (0.88 - 0.02 * k)
    return v10.both(e, s, 21 + k, rate, higher), begin


@cache
def road(shot: str, rate: int):
    """Four wide tyres on a wet road (RallyBench `sound_road.film`): hiss of the water film, roar and hum of the tread, front and rear."""
    import drive3

    e, r = theirs(), drive3.run(shot, 0)
    flat = types.ModuleType("route")
    sys.modules["route"] = flat
    sys.modules["hardpoints"] = types.SimpleNamespace(TYRE_R=0.317, TRACK_HALF=0.655, Y_FRONT_AXLE=1.35, Y_REAR_AXLE=-1.68, WIPER_PARK=0.0, WIPER_END=1.0)
    import sound_road

    begin, end = -0.9, min(r["t"][-1] - 0.05, 13.6 if shot == "dive" else 4.6)
    t = np.arange(0, end - begin, 1 / 240)
    get = lambda name: np.interp(begin + t, r["t"], r[name])  # noqa: E731
    v = np.minimum(get("v"), 84) * 0.55
    n = int(t[-1] * e.SR)
    s = {"n": n, "t": np.arange(n) / e.SR, "tr": t, "T": float(t[-1])}
    s["v"] = np.interp(s["t"], t, v)
    bump = np.abs(np.gradient(get("z"), 1 / 240))
    one = {"touch": np.ones(len(t)), "water": get("water"), "load": 1 + np.clip(bump * 2.0, 0, 1.2), "dirt": 0.08 * np.ones(len(t))}
    out = 0
    for hiss, roar, hum in sound_road.film(s, [one] * 4):
        out = out + 0.9 * hiss + 0.55 * roar + 0.16 * hum
    at = np.arange(0, len(out) - 1, e.SR / rate)
    return np.interp(at, np.arange(len(out)), out) / (np.percentile(np.abs(out), 99.5) + 1e-9), begin


if __name__ == "__main__":
    import land

    land.FOLDER[0] = Path(sys.argv[1])
    from scipy.io import wavfile

    x, _ = sound(sys.argv[2], 0, 44100)
    wavfile.write(sys.argv[3], 44100, np.int16(x / np.abs(x).max() * 30000))
    print(len(x) / 44100, "s")
