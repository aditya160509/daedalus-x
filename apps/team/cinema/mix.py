"""The sound of the show: the song is far away, comes closer, holds its breath, lands, and fills it.

Everything is placed from the moment the crest lights up: there the first beat of the song falls.

The engines, the stadium, the heart and the bulbs are recordings (recordings/CREDITS.md). If the team's
own voices lie there as chant-1.mp3, chant-2.mp3 ... (one "Ga-ru-da" each, starting at once), they are laid
over each other into thousands. Until then the chant is calculated, and one hears that.

uv run --no-project --with numpy --with scipy python apps/team/cinema/mix.py <sounds> <out.wav>
"""

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from cut import BPM, END, FPS, STARTS, frame
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

RATE = 44100
HERE = Path(__file__).parent / "recordings"
FIRST = frame(min(STARTS.values()))
LONG = (frame(END) - FIRST) / FPS


def moment(shot: str, part=0.0) -> float:
    """Seconds into the film at which a shot is `part` of the way through."""
    names = [*STARTS, "end"]
    marks = [frame(b) for b in (*STARTS.values(), END)]
    k = names.index(shot)
    return (marks[k] + part * (marks[k + 1] - marks[k] - 1) - FIRST) / FPS


def load(file: Path) -> np.ndarray:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ask = [ffmpeg, "-v", "error", "-i", str(file), "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-"]
    raw = subprocess.run(ask, capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).astype(float)


def low(x: np.ndarray, cut: float) -> np.ndarray:
    return sosfilt(butter(2, cut, fs=RATE, output="sos"), x, axis=0)


def curve(t: np.ndarray, *points: tuple[float, float]) -> np.ndarray:
    """A level that passes through (second, value) and moves smoothly between them."""
    at, value = zip(*points, strict=True)
    k = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    a, v = np.array(at), np.array(value)
    u = np.clip((t - a[k]) / (a[k + 1] - a[k]), 0, 1)
    return v[k] + (v[k + 1] - v[k]) * u * u * (3 - 2 * u)


def band(x: np.ndarray, low_: float, high: float) -> np.ndarray:
    return sosfilt(butter(2, (low_, high), "band", fs=RATE, output="sos"), x, axis=0)


def endless(x: np.ndarray, n: int, over=1.5) -> np.ndarray:
    """A recording made as long as needed, its end faded into its beginning."""
    k = int(over * RATE)
    up = np.linspace(0, 1, k)[:, None]
    loop = x[:-k].copy()
    loop[:k] = x[:k] * np.sqrt(up) + x[-k:] * np.sqrt(1 - up)
    return loop[np.arange(n) % len(loop)]


def level_to(x: np.ndarray, loud: float) -> np.ndarray:
    """Brings a recording to a loudness, whatever it was recorded at."""
    return x * loud / np.sqrt((x**2).mean() + 1e-12)


def voices(n: int, start: float, times: int) -> np.ndarray | None:
    """The team's own chant, many times over: near and far, high and low, never quite together."""
    files = sorted(HERE.glob("chant-*.mp3"))
    if not files:
        return None
    takes, pick, out = [level_to(load(f), 0.1) for f in files], np.random.default_rng(17), np.zeros((n, 2))
    for bar in range(times):
        for _ in range(140):
            x, tune, ear = takes[pick.integers(len(takes))], pick.uniform(0.9, 1.1), pick.uniform(0.1, 0.9)
            k = np.arange(0, len(x) - 1, tune)
            far = pick.uniform(0, 1)
            one = np.stack([np.interp(k, np.arange(len(x)), x.mean(axis=1))] * 2, 1) * (1 - ear, ear)
            one = low(one, 6000 - 4500 * far) * (1 - 0.7 * far)
            i = round((start + bar * 4 * 60 / BPM + pick.normal(0.03, 0.03) + 0.12 * far) * RATE)
            if 0 <= i < n:
                out[i : i + len(one)] += one[: n - i]
    return out / max(1e-9, np.abs(out).max())


def chant(n: int, start: float, times: int) -> np.ndarray:
    """Ga, ru, da: three beats and a breath, by some seventy voices of our own making."""
    pick, out, beat = np.random.default_rng(9), np.zeros((n, 2)), 60 / BPM
    vowels = {"a": ((760, 1.0), (1180, 0.6), (2550, 0.22)), "u": ((330, 1.0), (850, 0.45), (2250, 0.1))}
    long = int(0.62 * RATE)
    t = np.arange(long) / RATE
    for _ in range(70):
        pitch = pick.choice((98, 110, 123, 147, 196, 220)) * pick.uniform(0.95, 1.05)
        ear, loud, late = pick.uniform(0.15, 0.85), pick.uniform(0.4, 1), pick.normal(0.02, 0.028)
        size = pick.uniform(0.93, 1.1)
        for bar in range(times):
            for k, vowel in enumerate("aua"):
                at_ = start + (bar * 4 + k) * beat + late + pick.normal(0, 0.012)
                bend = pitch * (1 + 0.05 * np.exp(-t * 9) - 0.05 * t + 0.008 * np.sin(33 * t + k))
                phase = np.cumsum(bend) / RATE
                voice = 2 * (phase % 1) - 1 + 0.25 * pick.standard_normal(long)
                voice = sum(band(voice, f * size * 0.88, f * size * 1.13) * a for f, a in vowels[vowel])
                voice *= np.clip(t / 0.035, 0, 1) * np.exp(-np.clip(t - 0.3, 0, None) * 11)
                i = round(at_ * RATE)
                if 0 <= i < n:
                    voice = voice[: n - i, None] * (1 - ear, ear) * loud
                    out[i : i + len(voice)] += voice
    # The bowl answers.
    late = int(0.11 * RATE)
    for k, level in enumerate((0.45, 0.3, 0.2, 0.12), 1):
        out[late * k :] += low(out[: n - late * k, ::-1], 2600 / k) * level * 0.6
    return out / max(1e-9, np.abs(out).max())


def main(sounds: Path, out: Path) -> None:
    n = round(LONG * RATE)
    t = np.arange(n) / RATE
    lines, door, drop = moment("lines"), moment("door"), moment("crest", 0.5)
    shut, half, stadium, stop = moment("face", 0.68), moment("half"), moment("stadium"), moment("stop")
    halo, flank, hero = moment("halo"), moment("flank"), moment("hero")
    mix = np.zeros((n, 2))

    def put(name: str, at: float, level: float, cut: float | None = None, ear=0.5, shape=None) -> None:
        file = HERE / f"{name}.mp3"
        x = load(file if file.exists() else sounds / f"{name}.mp3") * level * np.array((2 - 2 * ear, 2 * ear)).clip(0, 1)
        x = low(x, cut) if cut else x
        if shape:
            x = x * curve(np.arange(len(x)) / RATE, *shape)[:, None]
        a = round(at * RATE)
        skip, a = max(0, -a), max(0, a)
        x = x[skip : skip + max(0, n - a)]
        mix[a : a + len(x)] += x

    # The song, looped so that its first beat is the drop.
    whole, loop = load(sounds / "run.mp3"), 16 * 60 / BPM
    lead = max(0, len(whole) / RATE - loop) / 2
    one = whole[round(lead * RATE) : round((lead + loop) * RATE)]
    song = one[(np.arange(n) - round(drop * RATE)) % len(one)]
    # It is heard through walls that get thinner: one copy per wall, faded into each other.
    # A phone plays little below 500 Hz, so even the thickest wall lets something through.
    open_ = curve(t, (0, 0), (moment("wheel"), 0.9), (moment("face"), 2), (door + 0.9, 1), (drop - 0.2, 2.4))
    open_ = np.where(t >= drop, 3, open_)
    level = curve(
        t,
        (0, 0.0),
        (lines + 0.5, 0.0),
        (lines + 1.6, 0.14),
        (moment("spine"), 0.22),
        (moment("above"), 0.42),
        (shut - 0.06, 0.58),
        (shut, 0.0),
        (door + 0.9, 0.0),
        (door + 2.0, 0.26),
        (drop - 0.36, 0.5),
        (drop - 0.14, 0.0),
    )
    # After the drop the song leads. It makes room for the engine and is gone with the flash.
    level = np.where(t >= drop, curve(t, (0, 0.9), (halo, 0.9), (hero + 0.6, 0.82), (stadium, 0.8), (LONG, 0.8)), level)
    level = np.where(t >= stop, 0, level)
    for k, cut in enumerate((650, 1500, 3800, None)):
        share = np.clip(1 - np.abs(open_ - k), 0, 1)[:, None]
        mix += (low(song, cut) if cut else song) * share * level[:, None]
    # Air: the room at first, then the hall behind the door.
    air = load(sounds / "air.mp3")
    air = air[np.arange(n) % len(air)]
    breath = (lines + 0.3, 0.0), (lines + 1.5, 0.4), (shut, 0.3), (door, 0.1), (door + 2.4, 0.9)
    mix += air * curve(t, (0, 0), *breath, (drop - 0.2, 1.0), (drop - 0.1, 0), (LONG, 0))[:, None]
    # The stadium: a real one. Gone at once with the dream, let in by the door, all of it outside.
    people = endless(level_to(load(HERE / "stadium.mp3"), 0.16), n)
    far = curve(t, (0, 0), (door + 0.4, 0.0), (door + 2.6, 0.35), (drop - 0.2, 0.5), (drop - 0.13, 0), (half - 0.3, 0),
                (half + 0.1, 0.55), (halo + 0.5, 1.1), (hero, 1.0), (stadium, 1.25), (stop, 1.6))  # fmt: skip
    far = np.where(t < lines - 0.04, 0.5, far)
    near = np.clip((t - (half - 0.3)) / 1.0, 0.25, 1) * (t > drop) + (t < lines)
    mix += (people * near[:, None] + low(people, 700) * np.clip(1 - near, 0, 1)[:, None] * 1.8) * far[:, None]
    put("cheer", half + 0.15, 0.30, None, 0.5, ((0, 0), (1.2, 0.5), (1.9, 1.0), (4.5, 0.75), (stop - half, 1.0)))
    # The dream: an engine beside one's ear, over one's head, and away.
    put("engine-near", 0.0, 0.85, None, 0.32, ((0, 0.6), (0.08, 1), (0.42, 1), (0.5, 0.25), (2, 0)))
    peak = np.abs(load(HERE / "engine-pass.mp3")).max(axis=1).argmax() / RATE
    put("engine-pass", 17 / FPS - peak, 1.15, None, 0.6)
    put("engine-gone", 18 / FPS, 0.75, None, 0.55)
    for f in (10, 18):
        put("flash", f / FPS, 2.4)
    edge = round((lines - 1 / FPS) * RATE)
    mix[edge : round((lines + 0.17) * RATE)] = 0  # silence cuts in a frame before the picture
    put("latch0", lines + 5 / FPS, 0.5)
    put("rise", moment("spine") - 0.33, 0.10, 2500)
    put("roll", moment("wheel") - 0.25, 0.22, 900)
    put("rise", moment("above"), 0.10, 3500, 0.2)
    for f, level_, ear in ((15, 0.5, 0.42), (21, 0.38, 0.58)):
        ding = np.arange(round(0.9 * RATE)) / RATE
        tone = sum(np.sin(2 * np.pi * q * ding) * np.exp(-ding * d) for q, d in ((3136, 9), (6410, 16), (8900, 24)))
        a = round((moment("face") + f / FPS) * RATE)
        mix[a : a + len(tone)] += tone[: n - a, None] * (1 - ear, ear) * level_ * 0.09
    put("latch1", door - 4 / FPS, 1.0)
    put("roll", door + 0.15, 0.8, 4000)
    rise = len(load(sounds / "rise.mp3")) / RATE
    put("rise", drop - 0.14 - rise, 0.7)
    mix[round((drop - 3 / FPS) * RATE) : round(drop * RATE)] = 0  # real silence
    put("hit", drop, 1.0)
    # The engine wakes under the light on the crest, and then tells the rest: it starts, it is all around
    # us, it answers the crowd twice, and it climbs until it is cut.
    put("engine-start", drop + 0.25, 0.34, 420, 0.5, ((0, 0), (0.6, 0.5), (1.6, 1), (3.2, 0.9), (5.6, 0.5), (8, 0)))
    put("engine-start", half + 0.1, 0.9, 2600, 0.45, ((0, 0), (0.12, 1), (1.4, 0.8), (3.2, 0.7), (4.6, 0.4), (6, 0)))
    put("engine-wet", flank + 0.4, 0.26, None, 0.6)
    put("engine-revs", hero + 0.45, 0.30, 7000, 0.42, ((0, 0), (0.05, 1), (1.4, 0.8), (2.0, 0.25), (6, 0)))
    climb = load(HERE / "engine-climb.mp3").mean(axis=1)
    tune = np.clip((t - stadium) / (stop - stadium), 0, 1)
    where = np.cumsum(np.where((t >= stadium - 0.2) & (t < stop), 0.62 + 0.85 * tune**1.3, 0))
    risen = np.interp(where, np.arange(len(climb)), climb)
    mix += low(np.stack((risen, risen), 1), 6500) * (0.05 + 0.24 * tune**1.6)[:, None] * np.clip((t - stadium + 0.2) / 0.3, 0, 1)[:, None]
    # Flashbulbs: a small dry crackle for some of the cameras, then all of them.
    pick = np.random.default_rng(3)
    for at_ in np.sort(pick.uniform(half + 0.2, stop - 0.05, 70)):
        put("flash", at_, pick.uniform(0.15, 0.6), None, pick.uniform(0.1, 0.9))
    put("roll", half + 0.2, 0.35, 700)
    ours = voices(n, stadium - 2 / FPS, 1)
    crowd = ours if ours is not None else low(chant(n, stadium - 2 / FPS, 1), 1500)
    mix += crowd * (0.62 if ours is not None else 0.30)
    # Every camera at once, and with it everything is over: cut, not faded.
    mix[round(stop * RATE) :] = 0
    for k in range(26):
        put("flash", stop + pick.uniform(0, 0.03), pick.uniform(0.2, 0.7), None, pick.uniform(0, 1))
    put("hit", stop, 0.35, 160)
    # A large quiet place, and a heart in it. One beat of the song apart: 24, 40.5 and 57 frames.
    room = endless(level_to(load(sounds / "air.mp3"), 0.01), n)
    mix += room * np.clip((t - stop - 0.25) / 1.2, 0, 1)[:, None]
    for f, loud in ((24, 0.95), (40.5, 1.1), (57, 1.25), (73.4, 1.25)):
        put("heart", stop + f / FPS, loud * 1.5, 260, 0.5, ((0, 1), (0.5, 1), (0.62, 0), (2.6, 0)))

    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    mix *= 0.93 / np.abs(mix).max()
    mix[-RATE // 50 :] *= np.linspace(1, 0, RATE // 50)[:, None]
    wavfile.write(out, RATE, (mix * 32767).astype(np.int16))
    for a, b, what in (
        (0, lines - 0.05, "race"),
        (lines, lines + 0.17, "silence"),
        (lines + 0.5, moment("spine"), "lines"),
        (moment("above"), shut, "before the door"),
        (door + 1.5, drop - 0.5, "door"),
        (drop - 0.12, drop - 0.01, "held breath"),
        (drop, half, "the drop"),
        (half, stadium, "way out"),
        (stadium, stop, "stadium"),
        (stop + 0.4, stop + 0.95, "nothing"),
        (stop + 1.0, LONG, "heart"),
    ):
        x = mix[round(a * RATE) : round(b * RATE)]
        print(f"{what:16} {20 * np.log10(np.sqrt((x**2).mean()) + 1e-9):6.1f} dB")
    print(f"door {door:.2f} s, drop {drop:.2f} s, long {LONG:.2f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
