"""Cuts the frames of the shots onto the beats of the song and joins them to one film.

python apps/team/cinema/cut.py <frames folder> <film.mp4> [--song mix.wav]      (film A)
FILM=b python apps/team/cinema/cut.py ...                                          (film B)

`mix.py` makes the sound; it starts with the first frame of the first shot.

A shot may be rendered coarsely (every 8th frame, say): each frame is then held until the next.
"""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

FPS, BPM, END = 24, 87.4, 43.0
# Loud, then nothing. Short, short, long: the wheel is the longest look in the dark. The song's drop is
# beat 24.5, the middle of the crest. From there every cut changes side and size, up to the flash at 38.5.
STARTS = {"flashes": -0.9, "lines": 0.6, "spine": 3.5, "wheel": 6.5, "above": 11.5}
STARTS |= {"face": 14.5, "door": 17.5, "crest": 22.5, "half": 26.5, "halo": 28.5}
STARTS |= {"flank": 30.5, "hero": 33.0, "stadium": 35.5, "stop": 38.5}


# Film B, in frames: Leon's order (section 3 of docs/team-site/SITE-FILM.md). It rests after `open`: there the page speaks.
MACHINE = {"still": 36, "into": 24, "click": 20, "tick": 14, "heart": 40, "names": 82, "teeth": 33, "anchor": 17, "balance": 16, "train": 33}
MACHINE |= {"flight": 66, "open": 33, "close": 88, "lock": 24, "roar": 36, "leaf": 40}
# Film C, in frames: 38 beats. `wind` is one take without a cut. The page plays the five lights before it.
RACE = {"pin": 25, "gone": 24, "beside": 40, "over": 26, "wind": 231, "five": 66, "card": 33, "desk": 91, "low": 41, "off": 50}
# Two short clips for the page, in frames: a watch is wound while the films load; five lamps before film C.
EXTRA = {"wound": 96, "lamps": 112}
# The entrance of the page: a feather falls, writes, and touches the ground.
ENTRANCE = {"feather": 204}
# Which program renders a shot.
WHO = dict.fromkeys(("click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight"), "works.py")
WHO |= dict.fromkeys(("into", "open", "close", "lock", "roar", "leaf"), "parts.py")
WHO |= dict.fromkeys(RACE, "race.py") | {"wound": "works.py", "lamps": "race.py", "feather": "quill.py"}


# Version 3: one film. Shot: beat on which it starts, pictures. This table is the only place for the numbers (F2 of the build book).
_V3 = [
    ("feather", 0), ("g_line", 8), ("g_name", 11), ("g_wheel", 15), ("g_number", 18), ("g_crest", 20), ("g_go", 23), ("door", 24), ("out", 27), ("over", 30), ("down", 38), ("grid", 41), ("stop", 43.5),
    ("into", 46), ("click", 48.4), ("tick", 49.6), ("heart", 50.5), ("names", 52.9), ("teeth", 60), ("anchor", 62), ("balance", 63), ("train", 64), ("flight", 66), ("open_back", 70), ("open_along", 72.5),
    ("open_still", 77.5), ("open_close", 80.4), ("lights", 84), ("race_a", 92), ("race_b", 95), ("race_c", 98), ("race_d", 100), ("race_e", 105), ("race_f", 108), ("race_g", 112), ("race_h", 115),
    ("race_i", 118), ("race_j", 120), ("wings", 122), ("crest", 132), ("paper", 141), ("hand", 145), ("alone", 153), ("click_off", 156), ("", 160),
]  # fmt: skip
_EXACT = {"click": 798, "tick": 818, "heart": 832, "names": 872, "teeth": 988, "anchor": 1021, "balance": 1038, "train": 1054, "flight": 1087, "open_close": 1324}
_FIRST = [_EXACT.get(name, round(beat * 60 / BPM * FPS)) for name, beat in _V3]
V3 = {name: (a, b - a) for (name, _), a, b in zip(_V3[:-1], _FIRST[:-1], _FIRST[1:], strict=True)}
V3_WHO = dict.fromkeys((s for s in V3 if s.startswith("g_")), "box.py") | {"door": "box.py"} | dict.fromkeys(("out", "over", "down", "grid", "stop"), "dusk.py")
V3_WHO |= dict.fromkeys((s for s in V3 if s.startswith("open_")), "opened.py") | dict.fromkeys((s for s in V3 if s.startswith("race_")), "lap.py")
V3_WHO |= dict.fromkeys(("paper", "hand", "alone", "click_off"), "bench.py")
V3_WHO = {shot: V3_WHO.get(shot, "again.py") for shot in V3}
# What F25 puts in the place of the start: the tunnel in one take, the car held back, and the race that comes through it.
V3 |= {"built": (8800, 112), "tunnel": (9000, 234), "rage": (9372, 78), "race_0": (9450, 60)}
_first = 9600
for _name, _n in {"n_line": 48, "n_name": 49, "n_wheel": 82, "n_number": 50 + 16, "n_seat": 49, "n_door": 82, "n_crest": 66, "n_half": 34}.items():
    V3[_name], V3_WHO[_name], _first = (_first, _n), "entry.py", _first + _n
V3 |= {"dive": (10100, 356), "race_k": (10500, 40)}
V3 |= {"race_m": (10800, 64), "race_n": (10870, 30)}
V3_WHO |= dict.fromkeys(("race_m", "race_n"), "lap.py")
# The entrance in liquid gold (`molten.py`): the same six shots, as long as those of `entry.py`. SWAP decides which of the two is in the film.
for _k, _name in enumerate(("line", "name", "wheel", "number", "door", "crest")):
    V3["m_" + _name], V3_WHO["m_" + _name] = (13000 + 100 * _k, V3["n_" + _name][1]), "molten.py"
# F46: through goes Garuda (`race_q`, `race_r`, after `race_m`), and the storm (`race_s`)
V3 |= {"race_q": (12000, 82), "race_r": (12100, 66), "race_s": (12200, 72)}
V3_WHO |= dict.fromkeys(("race_q", "race_r", "race_s"), "lap.py")
V3 |= {"reach": (12300, 144)}  # the hand from the sky: joins `crest` and `hand`, in the place of `paper`
V3_WHO["reach"] = "giant.py"
V3 |= {"p_open": (10600, 33), "p_close": (10640, 88), "p_lock": (10730, 26)}
V3_WHO |= dict.fromkeys(("p_open", "p_close", "p_lock"), "again.py")
V3_WHO |= {"dive": "lap.py", "race_k": "lap.py"}
V3 |= {"last": (11000, 156)}
V3_WHO["last"] = "again.py"
V3["feather"] = (11200, 186)  # he takes his time again, as in the first film
V3["click_off"] = (11400, 168)  # and at the desk the feather comes back
V3_WHO |= {"built": "tunnel.py", "tunnel": "tunnel.py", "rage": "tunnel.py", "race_0": "lap.py"}


# The film after F23 and F25, in order: every shot, and how many pictures. Times come from here alone.
SECOND = ["feather", "n_line", "n_name", "n_wheel", "n_number", "n_seat", "n_door", "n_crest", "n_half", "out", "over", "down", "grid", "stop", "into"]
SECOND += ["click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight", "built", "tunnel", "rage", "race_0"]
SECOND += ["race_c", "race_d", "race_e", "race_f", "race_g", "race_h", "race_i", "race_j", "wings", "crest", "paper", "hand", "alone", "click_off"]
# `rage` and `race_0` lie over each other for 38 pictures: that is the great transition (`wave.py`).
SECOND = [(s, 40 if s == "rage" else V3[s][1]) for s in SECOND]

# The film after F29: it begins in the middle of the race, and the race goes on where time stopped. `flight` and `p_open` melt for
# `MELT` pictures, `tunnel` and `race_k` lie over each other for `tear.LAP`; both are counted here as the picture that stays.
MELT, TEAR, HUB = 7, 12, 6
THIRD = ["feather", "n_line", "n_name", "n_wheel", "n_number", "n_door", "n_crest", "dive", "click", "tick", "heart", "names", "teeth", "anchor", "balance", "train", "flight"]
THIRD += ["p_open", "p_close", "p_lock", "tunnel", "race_k", "race_m", "race_q", "race_r", "race_e", "race_f", "race_g", "race_s", "race_j", "wings", "crest", "reach", "hand", "alone", "click_off"]
FADE = 16  # so long the light of the number dies over the slits of the shutter
LESS = {"n_number": FADE, "m_number": FADE, "dive": HUB, "flight": MELT, "tunnel": TEAR, "race_f": 14, "race_g": 16}  # so many pictures at the end of a shot are not shown as its own
THIRD = [(s, V3[s][1] - LESS.get(s, 0)) for s in THIRD]


def frame(beat: float) -> int:
    return round(beat * 60 / BPM * FPS)


def spans(film: str | None = None) -> dict[str, tuple[int, int]]:
    """For each shot, its first frame in the film and how many frames it lasts."""
    for word, shots in (("b", MACHINE), ("c", RACE), ("d", EXTRA), ("e", ENTRANCE)):
        if (film or os.environ.get("FILM")) == word:
            firsts = [sum(list(shots.values())[:k]) for k in range(len(shots))]
            return {shot: (a, n) for a, (shot, n) in zip(firsts, shots.items(), strict=True)}
    if (film or os.environ.get("FILM")) == "v3":
        return dict(V3)
    marks = [frame(b) for b in (*STARTS.values(), END)]
    return {shot: (a, b - a) for shot, a, b in zip(STARTS, marks[:-1], marks[1:], strict=True)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("frames", type=Path)
    p.add_argument("film", type=Path)
    p.add_argument("--song", type=Path)
    a = p.parse_args()
    rows: list[str] = []
    first = 0
    for shot, (start, length) in spans().items():
        done = {int(f.stem): f.resolve() for f in (a.frames / shot).glob("*.png")}
        if not done:
            continue
        first = first or start
        held = done[min(done)]
        for i in range(length):
            held = done.get(i, held)
            rows += [f"file '{held}'", f"duration {1 / FPS:.6f}"]
        print(f"{shot}: {len(done)} of {length} frames")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as listing:
        listing.write("\n".join(rows))
    song = ["-i", str(a.song)] if a.song else []
    video = ["-r", str(FPS), "-c:v", "libx264", "-crf", "15", "-preset", "slow"]
    video += ["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    audio = ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    frames = ["-f", "concat", "-safe", "0", "-i", listing.name]
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", *frames, *song, *video, *audio, str(a.film)],
        check=True,
    )
    Path(listing.name).unlink()


if __name__ == "__main__":
    main()
