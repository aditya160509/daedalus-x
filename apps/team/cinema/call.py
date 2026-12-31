"""The call at the start, as it comes out of the loudspeakers of a stadium: call.py <voice.wav> <out.wav>

The voice is Kokoro's (Apache 2.0), a preset one that copies nobody. "It's lights out, and here we go!"
"""

import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

rate, x = wavfile.read(sys.argv[1])
x = x.astype(float) / (np.iinfo(x.dtype).max if x.dtype.kind == "i" else 1)
x = resample_poly(x, 44100 * 100, rate * 109)  # a little higher and faster: somebody who shouts
loud = np.flatnonzero(np.abs(x) > 0.03)
x = np.concatenate([x[loud[0] : loud[-1] + 2000], np.zeros(44100 * 2)])
x = sosfilt(butter(3, (320, 4200), "bandpass", fs=44100, output="sos"), x)  # a horn has no bass
slow = np.sqrt(np.maximum(1e-6, sosfilt(butter(1, 12, fs=44100, output="sos"), x**2)))
x = np.tanh(3.2 * x / (slow + 0.25 * slow.max()) * 0.5)  # pressed, and a little torn
far = np.stack([x, x], 1)
for side, at, much in ((0, 0.083, 0.42), (1, 0.121, 0.38), (0, 0.236, 0.24), (1, 0.291, 0.22), (0, 0.47, 0.11), (1, 0.55, 0.10)):  # stand after stand
    n = round(at * 44100)
    far[n:, side] += much * sosfilt(butter(1, 2600 * (1 - at), fs=44100, output="sos"), x)[:-n]
far *= 0.8 / np.abs(far).max()
wavfile.write(sys.argv[2], 44100, (far * 32767).astype(np.int16))
print(round(len(far) / 44100, 2), "s")
