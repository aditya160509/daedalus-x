"""Renders one part of the film. Every picture is known by its number in one list; the list is cut into parts.

python film-data/share.py <part> <parts> <out folder>      renders it
python film-data/share.py <part> <parts> --count           only says how many pictures it holds

Two farms of twenty machines eat the same list from its two ends and meet in the middle (`taken.sh`). So the parts at both ends are large
and the ones in the middle small: whoever comes last has little to do, and nobody waits (guided self-scheduling, after an idea of Aditya's).
On each machine two pictures are on their way: while one renders, the next one's scene is built. They never render at the same time.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).parent
CINEMA = HERE.parent / "apps" / "team" / "cinema"
sys.path.insert(0, str(CINEMA))
job = json.loads((HERE / "render.json").read_text())
os.environ["FILM"] = job.get("film", "a")
import cut  # noqa: E402

part, parts = int(sys.argv[1]), int(sys.argv[2])
new = job.get("film") == "v3"
spans, who = (cut.V3, cut.V3_WHO) if new else (cut.spans(), cut.WHO)
if job.get("stills"):  # single pictures: [["crest", 54], ...], counted from 1 as in the script
    frames = [(s, spans[s][1], i - 1) for s, i in job["stills"]]
else:
    frames = [(s, spans[s][1], i) for s in job.get("shots") or spans for i in range(job.get("first", 0) % job["every"], spans[s][1], job["every"])]
# seconds of a picture, measured on these machines in half size
COST = {"race_g": 109, "race_m": 107, "race_e": 103, "tunnel": 102, "dive": 95, "race_k": 85, "race_r": 82, "race_f": 81, "race_q": 74, "reach": 73, "race_s": 69, "race_j": 65, "hand": 53, "wings": 30, "p_open": 29, "alone": 28, "p_close": 25, "n_door": 24, "click_off": 22, "crest": 18, "feather": 7}
cost = [COST.get(s, 42) for s, _, _ in frames]


def cuts() -> list[int]:
    """Where each part begins: equal work times a size that falls from the two ends to the middle."""
    used = min(parts, len(frames))
    size = [0.22 + abs(2 * k - used + 1) / used for k in range(used)]
    edges, done, k, goal = [0], 0.0, 0, size[0] * sum(cost) / sum(size)
    for i, c in enumerate(cost):
        left = len(frames) - i
        if k < used - 1 and i > edges[-1] and (done + c / 2 > goal or left <= used - 1 - k):
            edges.append(i)
            k += 1
            goal += size[k] * sum(cost) / sum(size)
        done += c
    return edges + [len(frames)] * (parts + 1 - len(edges))


edges = cuts()
mine = frames[edges[part] : edges[part + 1]]
if sys.argv[3] == "--count":
    print(len(mine))
    sys.exit()

out, failed, times, todo, hand = Path(sys.argv[3]), [], {}, list(mine), threading.Lock()
env = {**os.environ, "ONE_RENDERS": str(out.resolve() / "render.lock")}
out.mkdir(parents=True, exist_ok=True)


def room() -> int:
    """Free memory in MB."""
    return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) // 1024


def work(second: bool) -> None:
    while True:
        if second:
            time.sleep(6)
            if room() < 7500 and todo:  # no place for two scenes: then one after the other
                continue
        with hand:
            if not todo:
                return
            shot, count, i = todo.pop(0)
        one = [str(CINEMA / who.get(shot, "shoot.py")), str(HERE / "car.npz"), str(HERE), str(out), shot]
        one += ["--run", str(count), str(i), str(i), "1"]
        one += ["--wide", str(job["wide"]), "--samples", str(job.get("more", {}).get(shot, job["samples"]))]
        for again in range(3):  # a crash costs one picture's time, not the film
            begun = time.time()
            done = subprocess.run([sys.executable, *one], check=False, capture_output=True, text=True, env=env)
            if (out / shot / f"{i:04}.png").exists():
                break
            print(f"--- {shot} {i}, try {again + 1}, {room()} MB free\n{done.stdout[-600:]}\n{done.stderr[-1500:]}", flush=True)
        else:
            failed.append(f"{shot} {i}")
            continue
        drew = re.search(r"rendered in ([0-9.]+)", done.stdout)
        times[f"{shot} {i}"] = [round(time.time() - begun, 1), float(drew[1]) if drew else 0]
        if new:
            subprocess.run([sys.executable, str(CINEMA / "air3.py"), str(out / "done"), str(out / shot / f"{i:04}.exr")], check=False)
            if not job.get("raw"):
                (out / shot / f"{i:04}.exr").unlink()


begun = time.time()
both = [threading.Thread(target=work, args=(k == 1,)) for k in range(2 if len(mine) > 1 else 1)]
[t.start() for t in both]
[t.join() for t in both]
(out / "done").mkdir(parents=True, exist_ok=True)
(out / "done" / f"times-{part}.json").write_text(json.dumps(times | {"all of it": [round(time.time() - begun, 1), len(mine)]}))
print(f"part {part}: {len(mine)} pictures in {time.time() - begun:.0f} s, missing: {failed}")
sys.exit(1 if failed else 0)
