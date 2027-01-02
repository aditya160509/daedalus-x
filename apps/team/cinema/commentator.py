"""Our own commentator, who loses his calm: commentator.py <folder of plain voices> <out folder>

The words come from Kokoro (Apache 2.0), a preset voice that copies nobody: "It's lights out, and away we GO!" and "Wheel, to wheel! Who's
going to be last on the brakes? THROUGH goes Garuda! UNBELIEVABLE!" It speaks calmly. What makes a shout is done here with WORLD
(Morise, modified BSD): a man who speaks has 110 Hz, one who shouts at a race 330 to 450; his throat is higher, his breath is in the
voice, and the melody climbs to the one word that counts. Then loudspeakers round a track, each a little later than the other.
"""

import sys
from pathlib import Path

import numpy as np
import pyworld
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt

RATE = 44100
# phrase: (melody by share of its time, in Hz), how much faster
SHOUT = {
    "lights": (((0, 235), (0.30, 265), (0.52, 285), (0.72, 330), (0.84, 400), (1, 350)), 1.06),
    "wheel": (((0, 300), (0.35, 345), (0.6, 320), (0.85, 365), (1, 320)), 1.05),
    "who": (((0, 320), (0.4, 345), (0.75, 395), (0.9, 405), (1, 360)), 1.16),
    "through": (((0, 385), (0.16, 420), (0.36, 405), (0.52, 425), (0.72, 470), (0.86, 440), (1, 385)), 1.0),
    "unb": (((0, 370), (0.25, 400), (0.5, 455), (0.75, 430), (1, 340)), 1.0),
}


def shouted(x: np.ndarray, rate: int, melody, quick: float) -> np.ndarray:
    x = x.astype(np.float64)
    loud = np.flatnonzero(np.abs(x) > 0.02)
    x = np.ascontiguousarray(x[max(0, loud[0] - 300) : loud[-1] + 900])
    f0, t = pyworld.harvest(x, rate, f0_floor=60, f0_ceil=420)
    sp, ap = pyworld.cheaptrick(x, f0, t, rate), pyworld.d4c(x, f0, t, rate)
    voiced = f0 > 0
    u = np.linspace(0, 1, len(f0))
    want = np.interp(u, *zip(*melody, strict=True))
    own = np.where(voiced, f0 / np.median(f0[voiced]), 1.0)
    pick = np.random.default_rng(4)
    shake = np.convolve(pick.normal(0, 1, len(f0) + 8), np.ones(9) / 9, "valid") * 0.022  # a voice at its limit is never still
    new = np.where(voiced, want * own**0.55 * (1 + shake), 0.0)
    bins = np.arange(sp.shape[1])
    up = 1.10  # a throat that is pulled up
    sp = np.stack([np.interp(bins / up, bins, row) for row in sp])
    hz = bins * rate / 2 / (sp.shape[1] - 1)
    sp = sp * 10 ** (np.interp(hz, (0, 300, 900, 1800, 3600, 6000, 12000), (-9, -6, 0, 5, 7, 3, -2)) / 10)  # pressed: the strength lies between 1 and 4 kHz
    ap = np.clip(ap + 0.10 * np.interp(hz, (0, 1500, 5000), (0, 0.5, 1))[None], 0, 1)
    y = pyworld.synthesize(new, sp, ap, rate, 5.0 / quick)
    slow = np.sqrt(np.maximum(1e-9, sosfilt(butter(1, 9, fs=rate, output="sos"), y**2)))
    y = y / (slow + 0.30 * slow.max())  # he gives all he has on each syllable
    y = np.tanh(1.5 * y / np.abs(y).max() * 1.3)
    return resample_poly(y, RATE, rate)


def horns(x: np.ndarray) -> np.ndarray:
    """Loudspeakers on masts along the stands: no bass, each farther one later and duller (after the sound team of *F1*)."""
    x = np.concatenate([x, np.zeros(round(1.6 * RATE))])
    dry = sosfilt(butter(2, (260, 6200), "bandpass", fs=RATE, output="sos"), x)
    far = np.stack([dry, dry], 1)
    for side, at, much in ((0, 0.061, 0.34), (1, 0.097, 0.32), (0, 0.188, 0.22), (1, 0.243, 0.20), (0, 0.41, 0.12), (1, 0.52, 0.11), (0, 0.83, 0.06), (1, 0.97, 0.05)):
        n = round(at * RATE)
        far[n:, side] += much * sosfilt(butter(1, 3200 * (1 - 0.8 * at), fs=RATE, output="sos"), dry)[:-n]
    return far


def main(voices: Path, out: Path, who="bm_george") -> None:
    made = {}
    for name, (melody, quick) in SHOUT.items():
        x, rate = sf.read(voices / f"{who}-{name}.wav")
        made[name] = shouted(x, rate, melody, quick)
        print(name, round(len(made[name]) / RATE, 2), "s")
    sf.write(out / "call-lights.wav", 0.85 * (y := horns(made["lights"])) / np.abs(y).max(), RATE)
    # the second cry as one: seconds from the first picture of `race_m`; "through" begins a moment before the third lens takes over
    line = np.zeros(round(11.0 * RATE))
    for name, at, loud in (("wheel", 1.15, 0.72), ("who", 2.75, 0.80), ("through", 5.72, 1.0), ("unb", 7.45, 0.92)):
        i = round(at * RATE)
        line[i : i + len(made[name])] += loud * made[name]
    sf.write(out / "call-through.wav", 0.85 * (y := horns(line)) / np.abs(y).max(), RATE)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:4])
