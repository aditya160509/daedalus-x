"""Cuts the frames of the seven shots onto the beats of the song and joins them to one film.

python apps/team/cinema/cut.py <frames folder> <film.mp4> [--song loop.mp3]

The song is a loop of 16 beats with a little silence at both ends, as MP3 has

A shot may be rendered coarsely (every 8th frame, say): each frame is then held until the next.
"""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

FPS, BPM, END = 24, 87.4, 26.5
STARTS = {"lines": 0.6, "spine": 4.5, "wheel": 8.5, "above": 12.5}
STARTS |= {"hole": 16.5, "door": 18.5, "crest": 22.5}


def frame(beat: float) -> int:
    return round(beat * 60 / BPM * FPS)


def spans() -> dict[str, tuple[int, int]]:
    """For each shot, its first frame in the film and how many frames it lasts."""
    marks = [frame(b) for b in (*STARTS.values(), END)]
    return {shot: (a, b - a) for shot, a, b in zip(STARTS, marks[:-1], marks[1:], strict=True)}


def seconds(file: Path) -> float:
    ask = ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(file)]
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    return float(subprocess.run([ffprobe, *ask], check=True, capture_output=True).stdout)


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
    song = []
    if a.song:
        loop, rate = 16 * 60 / BPM, 48000
        lead = max(0, seconds(a.song) - loop) / 2
        begin, long = first / FPS, len(rows) / 2 / FPS
        song = ["-i", str(a.song), "-af"]
        song += [
            f"aresample={rate},atrim=start={lead}:duration={loop},asetpts=PTS-STARTPTS,"
            f"aloop=-1:size={round(loop * rate)},atrim=start={begin}:duration={long},"
            f"asetpts=PTS-STARTPTS"
        ]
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
