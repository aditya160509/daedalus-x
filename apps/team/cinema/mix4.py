"""The sound of rough film 3: the song once, at the place it had in December, and one drop (F23 of the plan).

python apps/team/cinema/mix4.py <sounds> <folder of silverstone.npz> <out.wav>

Three mixers that work are put on one clock: `mix.py` from the first lamp to the moment time stops, `mix_b.py` for the watch and
the closing of the car, `mix3.py` for feather, start, race, wings and desk. Afterwards it prints the level of each second:
quiet, quiet, nothing, drop is a shape that one can see.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cut
import numpy as np
from cut import FPS
from scipy.io import wavfile

HERE = Path(__file__).parent
RATE = 44100
AT, _a = {}, 0
for _name, _n in cut.THIRD:
    AT[_name] = _a / FPS
    _a += _n
LONG = _a / FPS


def changed(file: str, *pairs) -> str:
    text = (HERE / file).read_text()
    for old, new in pairs:
        if old not in text:
            raise ValueError(f"{file} has no {old[:50]!r} any more")
        text = text.replace(old, new)
    return text


def entrance(sounds: Path, out: Path) -> float:
    """December's first film without its dream at the beginning, without its calculated chant. Gives where its clock has 0."""
    import dive

    stop = 470 - cut.V3["n_half"][1] + dive.STOPS
    beat = lambda f: f * cut.BPM / 60 / FPS  # noqa: E731
    starts = dict(cut.STARTS) | {"stop": beat(stop)}
    end = beat(stop + cut.V3["dive"][1] - dive.STOPS)
    program = changed(
        "mix.py",
        ("from cut import BPM, END, FPS, STARTS, frame", f"from cut import BPM, FPS, frame\nSTARTS, END = {starts!r}, {end!r}"),
        ("Path(__file__).parent", f"Path({str(HERE)!r})"),
        ("crowd = ours if ours is not None else low(chant(n, stadium - 2 / FPS, 1), 1500)", "crowd = 0.0"),
        ("x = load(file if file.exists() else sounds / f\"{name}.mp3\") * level", 'x = load(file if file.exists() else sounds / f"{name}.mp3") * level * {"engine-near": 0, "engine-pass": 0, "engine-gone": 0, "engine-wet": 0, "engine-revs": 0, "cheer": 0, "flash": 0.0}.get(name, 1)'),
        ("level_ * 0.09", "level_ * 0.0"),  # two small bells on the eyes of the nose: nothing goes ting in this film
        ("put(\"heart\", stop + f / FPS, loud * 1.5", 'put("heart", stop + f / FPS, loud * 0.0'),  # the watch film brings its own
    )
    run(program, {}, str(sounds), str(out))
    return -cut.frame(min(starts.values())) / FPS


def machine(sounds: Path, out: Path) -> None:
    """December's second film: the watch and the five hits, with our lengths. Dry: nothing in it rings."""
    import dive

    shots = {"still": 10, "into": cut.V3["dive"][1] - cut.HUB - dive.STOPS - 10} | {s: cut.V3[s][1] - cut.LESS.get(s, 0) for s in ("click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight")}
    shots |= {"open": 33, "close": 88, "lock": cut.V3["p_lock"][1], "roar": 36, "leaf": 40}
    program = changed(
        "mix_b.py",
        ("from cut import BPM, FPS, MACHINE, spans", f"import cut\nfrom cut import BPM, FPS, spans\ncut.MACHINE.clear()\ncut.MACHINE.update({shots!r})\nMACHINE = cut.MACHINE"),
        ("at = names + k * BEAT\n", "at = names + k * MACHINE['names'] / FPS / 5 + 0.04\n"),
        ("put(\"latch1\", still + 22 / FPS", 'put("latch1", into + 20 / FPS'),
        ("round((still + (14 + 11 * a**1.6) / FPS) * RATE)", "round((into + (4 + 15 * a**1.6) / FPS) * RATE)"),
        ('        x = load(file if file.exists() else sounds / f"{name}.mp3")\n', '        x = load(file if file.exists() else sounds / f"{name}.mp3")\n        if name == "tick-near":\n            x = low(x, 2200)\n        if name == "winding":\n            return\n'),
    )
    run(program, {"FILM": "b"}, str(sounds), str(out))


def run(program: str, more: dict, *words: str) -> None:
    import os

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(program)
    subprocess.run([sys.executable, f.name, *words], check=True, env=os.environ | {"PYTHONPATH": str(HERE)} | more)


# How loud each place shall be: dB of its mean, and not of its peak. The garage whispers, the drop hits, the race screams.
WANTED = {"feather": -29, "n_line": -26, "n_name": -23, "n_wheel": -20, "n_number": -17, "n_door": -16, "n_crest": -10, "dive": -9.5, "click": -22, "tick": -22, "heart": -21, "names": -19, "teeth": -18, "anchor": -17, "balance": -17, "train": -16, "flight": -14.5, "p_open": -13.5, "p_close": -13, "p_lock": -13, "tunnel": -9.5, "race_k": -7.5, "race_m": -8, "race_q": -7.5, "race_r": -7.5, "race_s": -7.5, "race_e": -7.5, "race_f": -8.5, "race_g": -7.5, "race_j": -10, "wings": -13, "crest": -14.5, "reach": -17, "hand": -28, "alone": -29, "click_off": -26}


def finished(x: np.ndarray) -> np.ndarray:
    """The level rides with the shots, slowly enough that no ear notices a hand; what sticks out after that is held, not cut."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d

    step = round(0.02 * RATE)
    at = {**AT, "": LONG}
    names = list(AT)
    gain = np.zeros(len(x) // step + 2)
    for i, name in enumerate(names):
        a, b = round(at[name] * RATE), round((at[names[i + 1]] if i + 1 < len(names) else LONG) * RATE)
        now = 10 * np.log10((x[a:b] ** 2).mean() + 1e-9)
        gain[a // step : b // step + 1] = np.clip(WANTED[name] - now, -14, 16)
    drop = round((AT["n_crest"] + 33 / FPS) * RATE) // step  # before the drop it holds its breath: two levels in one shot
    first = round(AT["n_crest"] * RATE)
    for a, b, want in ((first, drop * step, -24.0), (drop * step, round(AT["dive"] * RATE), -7.5)):
        gain[a // step : b // step] = np.clip(want - 10 * np.log10((x[a:b] ** 2).mean() + 1e-9), -14, 16)
    hard = gain.copy()
    gain = gaussian_filter1d(gain, 0.22 / 0.02, mode="nearest")
    for cut_ in (drop, round(AT["click"] * RATE) // step, round(AT["race_k"] * RATE) // step):  # here it may jump: the picture does too
        gain[cut_ : cut_ + 20], gain[cut_ - 20 : cut_] = hard[cut_ : cut_ + 20], hard[cut_ - 20 : cut_]
    x = x * 10 ** (np.interp(np.arange(len(x)), np.arange(len(gain)) * step, gain) / 20)[:, None]
    x = np.tanh(x * 0.9) / 0.9
    top = maximum_filter1d(np.abs(x).max(1), round(0.006 * RATE))  # looks three milliseconds ahead
    hold = np.minimum(1.0, 0.90 / np.maximum(top, 1e-6))
    slow = hold[::32].copy()
    for i in range(1, len(slow)):
        slow[i] = min(slow[i], slow[i - 1] + (1 - slow[i - 1]) * 0.008)
    hold = np.minimum(np.interp(np.arange(len(x)), np.arange(len(slow)) * 32, slow), hold)
    return np.clip(x * hold[:, None], -0.93, 0.93)


SEAM = 18.25  # in the three beats that are left out behind it lies the only hole of the song, where it holds its breath


def main(sounds: Path, data: Path, out: Path) -> None:
    folder = Path(tempfile.mkdtemp())
    zero = entrance(sounds, folder / "a.wav")
    machine(sounds, folder / "b.wav")
    subprocess.run([sys.executable, str(HERE / "mix3.py"), str(sounds), str(data), str(folder / "c.wav")], check=True)
    a, b, c = (wavfile.read(folder / f"{k}.wav")[1].astype(float) / 32768 for k in "abc")
    mix = np.zeros((round(LONG * RATE), 2))

    def lay(x, first: float, last: float, at: float, loud: float, fade=(0.01, 0.01)) -> None:
        i, j, k = round(first * RATE), round(last * RATE), round(at * RATE)
        part = x[i:j].copy() * loud
        for n, side in ((round(fade[0] * RATE), 1), (round(fade[1] * RATE), -1)):
            u = np.sin(np.linspace(0, np.pi / 2, max(2, min(n, len(part)))))[:, None] ** 2
            if side == 1:
                part[: len(u)] *= u
            else:
                part[-len(u) :] *= u[::-1]
        part = part[: max(0, len(mix) - k)]
        mix[k : k + len(part)] += part

    lay(c, 0, LONG, 0, 0.84)
    first = zero + 10 / FPS
    import dive

    gone = cut.V3["n_seat"][1] / FPS  # the picture with the glove is out: here the sound is joined, in the quiet before the door
    # Three beats are out of the song here. At the door one heard it: 8 dB between both sides. Now the seam is soft and what follows is lifted to it.
    seam, half = SEAM - AT["n_line"], 0.28
    a = a * 10 ** (np.interp(np.arange(len(a)) / RATE, (first + gone + seam - half - 0.01, first + gone + seam - half, first + gone + seam + 3.4), (0, 4.5, 0)) / 20)[:, None]
    lay(a, first, first + seam + half, AT["n_line"], 0.90, (0.01, 2 * half))
    lay(a, first + gone + seam - half, len(a) / RATE, SEAM - half, 0.90, (2 * half, 0.01))
    still = AT["dive"] + dive.STOPS / FPS
    lay(b, 0, AT["tunnel"] - still, still, 0.66, (0.01, 0.2))
    mix = finished(mix)
    import mix3

    i, j = (round((AT["race_s"] + v) * RATE) for v in mix3.QUIET)  # the second of zero: no engine, no rain, no breath, nothing
    edge = round(0.006 * RATE)
    mix[i : i + edge] *= np.linspace(1, 0, edge)[:, None]
    mix[i + edge : j] = 0
    wavfile.write(out, RATE, np.int16(mix * 32767))
    level = [20 * np.log10(np.sqrt((mix[i : i + RATE] ** 2).mean()) + 1e-6) for i in range(0, len(mix) - RATE, RATE)]
    for name, at in AT.items():
        print(f"{name:10} {at:6.2f}")
    print(re.sub(r"\s+", " ", " ".join(f"{v:.0f}" for v in level)))
    drop = AT["n_crest"] + 33 / FPS
    print(f"drop at {drop:.2f} s, whole {LONG:.2f} s")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
