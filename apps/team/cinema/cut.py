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


def frame(beat: float) -> int:
    return round(beat * 60 / BPM * FPS)


def spans(film: str | None = None) -> dict[str, tuple[int, int]]:
    """For each shot, its first frame in the film and how many frames it lasts."""
    for word, shots in (("b", MACHINE), ("c", RACE), ("d", EXTRA), ("e", ENTRANCE)):
        if (film or os.environ.get("FILM")) == word:
            firsts = [sum(list(shots.values())[:k]) for k in range(len(shots))]
            return {shot: (a, n) for a, (shot, n) in zip(firsts, shots.items(), strict=True)}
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
