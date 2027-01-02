"""NVIDIA's sound check (`qc_sound.py`) on our mix: where it stops, jumps or clips. Run in film-work:
blender/bin/python sound_check.py out/mix12b.wav"""
import json
import sys

import numpy as np

sys.path[:0] = ["ref/nanolize/nano-code2video/harness/kit/qc", "../apps/team/cinema"]
import cut
import qc
import qc_sound
from scipy.io import wavfile

rate, x = wavfile.read(sys.argv[1])
at, n = [], 0
for _, k in cut.THIRD:
    at.append(n)
    n += k
found = qc_sound.analyse(x.astype(np.float64) / 32768, rate, qc.DEFAULTS, n, 24, at[1:])
for f in found[0]:
    print(f["kind"], f["time"], json.dumps(f["measure"]))
