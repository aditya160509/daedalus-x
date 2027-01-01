"""The sound of rough film 2: the song once, at the place it had in December, and one drop (F23 of the plan).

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
for _name, _n, _ in cut.SECOND:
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
    stop = 470 + sum(cut.V3[s][1] for s in ("out", "over", "down", "grid"))
    beat = lambda f: f * cut.BPM / 60 / FPS  # noqa: E731
    starts = dict(cut.STARTS) | {"halo": 28.5, "flank": beat(470 + cut.V3["out"][1]), "hero": 36.0, "stadium": beat(stop - cut.V3["grid"][1]), "stop": beat(stop)}
    end = beat(stop + cut.V3["stop"][1] + cut.V3["into"][1])
    program = changed(
        "mix.py",
        ("from cut import BPM, END, FPS, STARTS, frame", f"from cut import BPM, FPS, frame\nSTARTS, END = {starts!r}, {end!r}"),
        ("Path(__file__).parent", f"Path({str(HERE)!r})"),
        ("crowd = ours if ours is not None else low(chant(n, stadium - 2 / FPS, 1), 1500)", "crowd = 0.0"),
        ("x = load(file if file.exists() else sounds / f\"{name}.mp3\") * level", 'x = load(file if file.exists() else sounds / f"{name}.mp3") * level * {"engine-near": 0, "engine-pass": 0, "engine-gone": 0, "flash": 0.45}.get(name, 1)'),
        ("put(\"heart\", stop + f / FPS, loud * 1.5", 'put("heart", stop + f / FPS, loud * 0.0'),  # the watch film brings its own
    )
    run(program, {}, str(sounds), str(out))
    return -cut.frame(min(starts.values())) / FPS


def machine(sounds: Path, out: Path) -> None:
    """December's second film: the watch and the five hits, with our lengths. Dry: nothing in it rings."""
    shots = {"still": cut.V3["stop"][1]} | {s: cut.V3[s][1] for s in ("into", "click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight")}
    shots |= {"open": 33, "close": 88, "lock": 24, "roar": 36, "leaf": 40}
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

    v3 = {s: first / FPS for s, (first, _) in cut.V3.items()}
    lay(c, 0, v3["g_line"] - 0.05, 0, 1.0, (0.01, 0.12))
    first = zero + 10 / FPS
    lay(a, first, len(a) / RATE, AT["entrance"], 0.86)
    lay(b, 0, (sum(n for s, n, _ in cut.SECOND[cut.SECOND.index(next(x for x in cut.SECOND if x[0] == "stop")) :][:11]) + 145) / FPS, AT["stop"], 0.62, (0.01, 0.25))
    lay(c, v3["lights"], v3["wings"] + 0.0, AT["lights"], 0.84, (0.05, 0.05))
    lay(c, v3["wings"] - 0.05, len(c) / RATE, AT["wings"] - 0.05, 0.84, (0.05, 0.05))
    mix = np.tanh(mix)
    mix *= 0.89 / np.abs(mix).max()
    wavfile.write(out, RATE, np.int16(mix * 32767))
    level = [20 * np.log10(np.sqrt((mix[i : i + RATE] ** 2).mean()) + 1e-6) for i in range(0, len(mix) - RATE, RATE)]
    for name, at in AT.items():
        print(f"{name:10} {at:6.2f}")
    print(re.sub(r"\s+", " ", " ".join(f"{v:.0f}" for v in level)))
    drop = AT["entrance"] + (cut.frame(24.5) - 10) / FPS
    print(f"drop at {drop:.2f} s, whole {LONG:.2f} s")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
