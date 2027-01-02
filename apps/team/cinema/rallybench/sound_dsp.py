"""Signal kit of the soundtrack: filters, noise, struck bodies, rooms, resampling, dynamics. numpy + scipy only."""
import numpy as np
from scipy.signal import butter, sosfilt, lfilter, oaconvolve, resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d
SR = 48000
db = lambda q: 10 ** (np.asarray(q, float) / 20)
todb = lambda a: 20 * np.log10(np.maximum(np.abs(a), 1e-12))
rms = lambda x: float(np.sqrt(np.mean(np.square(x)) + 1e-24))
clip01 = lambda x: np.clip(x, 0, 1)
sst = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


# ---------------------------------------------------------------- filters (axis 0 = time, works for mono and stereo)
def lp(x, f, o=2): return sosfilt(butter(o, min(f, SR * .49) / (SR / 2), "low", output="sos"), x, axis=0)
def hpf(x, f, o=2): return sosfilt(butter(o, f / (SR / 2), "high", output="sos"), x, axis=0)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a / (SR / 2), min(b, SR * .49) / (SR / 2)], "band", output="sos"), x, axis=0)
def lp0(x, f, o=2, warm=.25):
    """Low pass that starts settled on the first value: for control curves."""
    k = int(warm * SR); return lp(np.concatenate([np.full(k, x[0]), x]), f, o)[k:]


def peq(x, f, q, g):
    w = 2 * np.pi * f / SR; a = np.sin(w) / (2 * q); A = 10 ** (g / 40); b = np.array([1 + a * A, -2 * np.cos(w), 1 - a * A]); c = np.array([1 + a / A, -2 * np.cos(w), 1 - a / A]); return lfilter(b / c[0], c / c[0], x, axis=0)


def shelf(x, f, g, high=True):
    w = 2 * np.pi * f / SR; A = 10 ** (g / 40); s, c = np.sin(w) / 2 * np.sqrt(2), np.cos(w); r = 2 * np.sqrt(A) * s; k = 1 if high else -1
    b = np.array([A * ((A + 1) + k * (A - 1) * c + r), -k * 2 * A * ((A - 1) + k * (A + 1) * c), A * ((A + 1) + k * (A - 1) * c - r)]); a = np.array([(A + 1) - k * (A - 1) * c + r, k * 2 * ((A - 1) - k * (A + 1) * c), (A + 1) - k * (A - 1) * c - r]); return lfilter(b / a[0], a / a[0], x, axis=0)


def reson(x, f, tau):
    """Two-pole resonator with decay time tau (s), about unit gain at its centre."""
    r = np.exp(-1 / (tau * SR)); w = 2 * np.pi * f / SR; return lfilter([(1 - r) * 2 * np.sin(w) if w > .05 else (1 - r) * .1], [1, -2 * r * np.cos(w), r * r], x, axis=0)


def curve_fir(pts, n=4096):
    """Minimum-phase FIR from a drawn curve [(Hz, dB), ...], straight lines over log frequency."""
    f = np.fft.rfftfreq(2 * n, 1 / SR); p = np.array(pts, float); g = np.interp(np.log(np.maximum(f, 1)), np.log(p[:, 0]), p[:, 1]); return minphase(10 ** (g / 20))[:n]


def minphase(mag):
    """Impulse response with this magnitude (rfft bins) and the smallest delay."""
    n = 2 * (len(mag) - 1); c = np.fft.irfft(np.log(np.maximum(mag, 1e-7)), n); w = np.zeros(n); w[0] = w[n // 2] = 1; w[1:n // 2] = 2; return np.fft.irfft(np.exp(np.fft.rfft(c * w)), n)


def conv(x, ir):
    """Causal convolution, same length as x. mono*mono, mono*stereo or stereo*stereo."""
    n = len(x)
    if x.ndim == 1 and ir.ndim == 2: return np.stack([oaconvolve(x, ir[:, c])[:n] for c in range(ir.shape[1])], 1)
    if x.ndim == 2: return np.stack([oaconvolve(x[:, c], ir[:, c] if ir.ndim == 2 else ir)[:n] for c in range(x.shape[1])], 1)
    return oaconvolve(x, ir)[:n]


# ---------------------------------------------------------------- noise
def white(n, r): return r.standard_normal(n)


def pink(n, r, lo=20.0):
    m = int(2 ** np.ceil(np.log2(max(n, 2)))); X = np.fft.rfft(r.standard_normal(m)); f = np.fft.rfftfreq(m, 1 / SR); y = np.fft.irfft(X / np.sqrt(np.maximum(f, lo)), m)[:n]; return y / y.std()


def slow(n, r, f, o=1):
    """Smooth random curve, about unit variance, moving at up to f Hz."""
    k = 400; m = n // k + 8; fs = SR / k; w = r.standard_normal(m + 200); s = sosfilt(butter(o, min(f / (fs / 2), .98), "low", output="sos"), w)[200:]; s /= s.std() + 1e-9; return np.interp(np.arange(n) / k, np.arange(m), s)


# ---------------------------------------------------------------- struck things
def modes(fs, taus, amps, dur, r=None, spread=0.0):
    """Sum of decaying partials."""
    t = np.arange(int(dur * SR)) / SR; y = np.zeros(len(t))
    for i, (f, d, a) in enumerate(zip(fs, taus, amps)):
        if r is not None: f, a, p = f * (1 + spread * r.standard_normal()), a * np.exp(.35 * r.standard_normal()), r.uniform(0, 2 * np.pi)
        else: p = i * 1.7
        y += a * np.sin(2 * np.pi * f * t + p) * np.exp(-t / d)
    k = min(len(y), int(.0004 * SR)); y[:k] *= np.linspace(0, 1, k); e = min(len(y), int(.004 * SR)); y[-e:] *= np.linspace(1, 0, e); return y


def hits(n, t, a, kernels, r=None):
    """Places kernels at the times t (s) with gains a; kernels are dealt out at random. Cheap for thousands of events."""
    t = np.asarray(t, float); a = np.asarray(a, float); i = np.round(t * SR).astype(int); ok = (i >= 0) & (i < n); i, a = i[ok], a[ok]; y = np.zeros(n)
    if not len(i): return y
    k = np.arange(len(i)) % len(kernels) if r is None else r.integers(0, len(kernels), len(i))
    for j, h in enumerate(kernels):
        m = k == j; c = int(m.sum())
        if c == 0: continue
        if c < 40:
            for p, g in zip(i[m], a[m]): q = min(len(h), n - p); y[p:p + q] += h[:q] * g
        else: y += conv(np.bincount(i[m], a[m], n), h)
    return y


# ---------------------------------------------------------------- rooms
def cabin_ir(r, size=(1.35, 2.2, 1.12), src=(0, .9, .45), mic=(.25, -.55, .75), refl=.62, tau=(.017, .009), dur=.12, late=.30):
    """Small tin box: image sources (left/right ear 17 cm apart, turned a little outwards) plus a diffuse tail that dies faster at the top."""
    n = int(dur * SR); out = np.zeros((n, 2)); L = np.array(size); s = np.array(src) + L * (.5, .5, 0); m0 = np.array(mic) + L * (.5, .5, 0)
    for e, dx in ((0, -.085), (1, .085)):
        m = m0 + (dx, 0, 0)
        for ix in range(-3, 4):
            for iy in range(-2, 3):
                for iz in range(-3, 4):
                    p = np.array([2 * np.ceil(ix / 2) * L[0] + (-1) ** ix * s[0], 2 * np.ceil(iy / 2) * L[1] + (-1) ** iy * s[1], 2 * np.ceil(iz / 2) * L[2] + (-1) ** iz * s[2]]); d = p - m; q = np.sqrt(d @ d); i = q / 343 * SR; k = int(i); o = abs(ix) + abs(iy) + abs(iz)
                    if k + 1 < n: g = refl ** o / max(q, .35) * (1 + .35 * (d[0] / q) * (1 if e else -1)) * r.uniform(.8, 1.2) * (1 if o == 0 else r.choice([1, 1, -1])); out[k, e] += g * (1 - i + k); out[k + 1, e] += g * (i - k)
    t = np.arange(n) / SR; w = r.standard_normal((n, 2)); w = .60 * w + .55 * w.mean(1, keepdims=True); lo, hi = lp(w, 700), hpf(w, 700); tail = (lo * np.exp(-t / tau[0])[:, None] * 1.2 + hi * np.exp(-t / tau[1])[:, None]) * sst(.002, .010, t)[:, None]
    out += tail * late * np.sqrt((out ** 2).sum() / (tail ** 2).sum()); return out / np.sqrt((out ** 2).sum(0).mean())


def forest_ir(r, near=6.0, rt=1.5, dur=2.2, open_=0.0, slaps=()):
    """Echo of a wood: scattered by trunks (weak in the bass, soft at the top), sparse at first, then dense. slaps = [(s, gain), ...] edge of the wood across a clearing."""
    n = int(dur * SR); t = np.arange(n) / SR; t0 = 2 * near / 343; out = np.zeros((n, 2)); bands = [(120, 300, .55, .75), (300, 800, 1.0, 1.0), (800, 2000, .85, .92), (2000, 5000, .42, .66), (5000, 11000, .14, .40)]
    dens = np.clip(t / .18, .004, 1) ** 1.3                                                             # share of filled samples grows with time
    for a, b, g, k in bands:
        w = r.standard_normal((n, 2)) * (r.random((n, 2)) < dens[:, None] * .5) / np.sqrt(dens[:, None] * .5); w = .75 * w + .25 * w.mean(1, keepdims=True); env = np.exp(-6.9 * np.maximum(t - t0, 0) / (rt * k)) * sst(t0 * .8, t0 * 1.3 + .02, t); out += bp(w, a, b) * (g * env)[:, None]
    for s, g in slaps:
        i = int(s * SR); k = min(n - i, int(.16 * SR)); q = np.arange(k) / SR; w = r.standard_normal((k, 2)) * (np.exp(-((q - .03) / .022) ** 2) + .4 * np.exp(-q / .05))[:, None]; e = np.zeros((n, 2)); e[i:i + k] = w; e = bp(e, 260, 2600); out += e * g * np.sqrt((out ** 2).sum() / ((e ** 2).sum() + 1e-9))
    return out / np.sqrt((out ** 2).sum(0).mean())


# ---------------------------------------------------------------- time warp, level, dynamics
def warp(x, pos):
    """Reads x at fractional sample positions, cubic (Catmull-Rom). Outside = silence."""
    i = np.floor(pos).astype(np.int64); f = pos - i; p = np.concatenate([np.zeros(2), x, np.zeros(4)]); i = np.clip(i, -2, len(x)) + 2; a, b, c, d = p[np.maximum(i - 1, 0)], p[i], p[i + 1], p[np.minimum(i + 2, len(p) - 1)]
    return b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))


def pan(x, p):
    """Mono to stereo, p = -1 left .. 1 right, scalar or curve, constant power, centre = unity."""
    p = np.clip(p, -1, 1); return np.stack([x * np.sqrt(1 - p), x * np.sqrt(1 + p)], 1)


def compress(x, thr=-20.0, ratio=2.0, att=.012, rel=.16, knee=6.0, makeup=0.0, side=None):
    """Feed-forward compressor on the stereo sum, control rate 2 kHz."""
    k = 24; s = x if side is None else side; e = np.mean(np.square(s), axis=1) if s.ndim == 2 else np.square(s); m = len(e) // k + 1; e = np.pad(e, (0, m * k - len(e))).reshape(m, k).mean(1); L = 10 * np.log10(e + 1e-12); o = L - thr; g = np.where(o < -knee / 2, 0, np.where(o > knee / 2, o, (o + knee / 2) ** 2 / (2 * knee))) * (1 - 1 / ratio); a, b = np.exp(-k / SR / att), np.exp(-k / SR / rel); y = np.empty(m); c = 0.0
    for i, q in enumerate(g): z = a if q > c else b; c = q + (c - q) * z; y[i] = c
    g = db(makeup - np.interp(np.arange(len(x)), np.arange(m) * k + k / 2, y)); return x * (g[:, None] if x.ndim == 2 else g)


def peak4(x):
    """Largest absolute value around every sample after 4x oversampling (stereo linked)."""
    x = x[:, None] if x.ndim == 1 else x; u = np.abs(resample_poly(x, 4, 1, axis=0)).max(1); u = np.pad(u, (0, 4 * len(x) - len(u))) if len(u) < 4 * len(x) else u[:4 * len(x)]; return u.reshape(-1, 4).max(1)


def limit(x, ceil=-1.2, look=.0022, slow_=.045):
    """True-peak limiter with look-ahead; two time constants, so single bangs do not pump the engine."""
    for _ in range(3):
        need = np.minimum(1, db(ceil) / np.maximum(peak4(x), 1e-9))
        if need.min() > .9995: break
        a, b = int(look * SR) | 1, int(slow_ * SR) | 1; s = uniform_filter1d(uniform_filter1d(minimum_filter1d(np.sqrt(need), 2 * b + 1), b), b); rest = np.minimum(1, need / np.maximum(s, 1e-6)); q = uniform_filter1d(uniform_filter1d(minimum_filter1d(rest, 2 * a + 1), a), a); x = x * (s * q)[:, None]
    return x


def soft(x, k=1.0): return np.tanh(x * k) / k


def fade(n, a=0, b=0):
    """Envelope of n samples with cosine ramps of a and b seconds."""
    e = np.ones(n); i, j = min(int(a * SR), n), min(int(b * SR), n)
    if i: e[:i] *= .5 - .5 * np.cos(np.pi * np.arange(i) / i)
    if j: e[-j:] *= .5 + .5 * np.cos(np.pi * (np.arange(j) + 1) / j)
    return e
