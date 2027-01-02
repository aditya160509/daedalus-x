"""The power unit: driver's foot, revs, five cylinders, exhaust, intake, turbo, straight-cut gears. Everything follows sim/run.npz.

state(run)        -> curves at the sample rate: rpm, throttle, ignition, boost, turbo speed, events
exhaust(S), ...   -> dry mono sources at the place where they leave the car (tail pipe, engine bay, gearbox)
Five in line, firing order 1-2-4-5-3, every 144 degrees: the firing note is order 2.5 (221 Hz at 5300, 321 Hz at 7700 rpm). Runners of unequal length
in the manifold and small differences between the cylinders leave the half orders 0.5, 1, 1.5 ... audible: that is the growl of such an engine."""
import numpy as np
import hardpoints as hp
from sound_dsp import *
from scipy.signal import resample_poly
from scipy.interpolate import CubicSpline

TOP = np.array([11.5, 16.5, 21.6, 27.0, 33.0, 40.0])                       # m/s at 8200 rpm, same table as drive.py
LIMIT = 8180.0
ORDER = (0, 1, 3, 4, 2)                                                    # firing order 1-2-4-5-3
RUNNER = np.array([.465, .395, .345, .405, .480])                          # m, valve to turbine, cylinders 1..5 (log manifold, turbo near the middle)
TRIM = np.array([1.00, .94, 1.06, .96, 1.04])                              # how well each cylinder fills


def up(S, a, kind="linear"):
    """240 Hz data -> sample rate."""
    return np.interp(S["t"], S["tr"], a) if kind == "linear" else CubicSpline(S["tr"], a)(S["t"])


# ---------------------------------------------------------------- the driver
def state(run, seed=32):
    r = np.random.default_rng(seed); tr = run["t"]; T = float(tr[-1]); n = int(T * SR); t = np.arange(n) / SR; S = dict(t=t, tr=tr, n=n, T=T, run=run); v, ax, ay, gear, load = run["v"], run["ax"], run["ay"], run["gear"], run["load"]; HZ = 240
    i = np.nonzero(np.diff(gear))[0]; S["shifts"] = [(float(tr[k + 1]), int(gear[k]), int(gear[k + 1])) for k in i]
    # right foot: what the acceleration asks for, played on and off like in a rally car when the speed has to be held
    need = (ax + .55) / (4.2 + .55); hold = sst(.45, .15, np.abs(need - .18)) * (ax > -1.1); foot = np.clip(need, 0, 1); q = 0.0; tel = np.zeros(len(tr)); on = True
    while q < T:
        d = float(np.clip(r.lognormal(np.log(.58 if on else .15), .38), .10, 1.2 if on else .26)); a, b = int(q * HZ), int((q + d) * HZ); tel[a:b] = r.uniform(.80, 1.0) if on else r.uniform(0, .08); q += d; on = not on
    foot = foot * (1 - hold) + hold * tel; foot[ax > 3.3] = 1; foot[ax < -1.6] = 0
    # lifts a little before a hard brake, feeds in out of a corner; in the air he keeps it open
    air = clip01(1 - load.mean(1) / 700); foot = np.maximum(foot, .72 * (air > .55)); k = np.exp(-1 / (.030 * HZ)); y = np.empty(len(foot)); c = foot[0]
    for j, f in enumerate(foot): c = f + (c - f) * (k if f > c else k ** 1.6); y[j] = c
    foot = y; thr = np.interp(t, tr, foot); ign = np.ones(n); clutch = np.zeros(n)
    # revs: locked to the wheels, blended over each change of gear
    light = np.clip(2673 / np.maximum(load.mean(1), 700), .55, 2.4); sl = .982 + (.036 + .032 * hold) * foot * light - .006 * (ax < -2) * light + .018 * clip01((np.abs(np.degrees(run["slide"])) - 3) / 9) * foot; w = np.hanning(17); sl = np.convolve(np.pad(sl, 8, "edge"), w / w.sum(), "valid"); kin = lambda g: up(S, v) / TOP[g - 1] * 8200; slip = up(S, sl); edges = [0.0] + [s for s, _, _ in S["shifts"]] + [T + 1]; gears = [int(gear[0])] + [g for _, _, g in S["shifts"]]; rpm = np.zeros(n); S["gear"] = np.zeros(n, np.int8)
    for (a, b), g in zip(zip(edges[:-1], edges[1:]), gears): m = slice(int(a * SR), min(n, int(b * SR))); rpm[m] = kin(g)[m]; S["gear"][m] = g
    rpm *= slip
    for s, g0, g1 in S["shifts"]:
        a, b = (.050, .045) if g1 > g0 else (.190, .040); i0, i1 = int((s - a) * SR), int((s + b) * SR); m = slice(i0, i1); q = t[m]; k0, k1 = kin(g0)[m] * slip[m], kin(g1)[m] * slip[m]
        if g1 > g0:                                                                             # flat upshift: spark cut, dogs drag the engine down
            w = sst(0, 1, (q - s + a) / (a + b)); rpm[m] = k0 + (k1 - k0) * w; ign *= 1 - sst(s - .056, s - .050, t) * sst(s + .030, s + .024, t); ring = np.maximum(t - s - b, 0); rpm += -150 * np.exp(-ring / .075) * np.sin(2 * np.pi * 9.5 * ring) * (ring > 0)
        else:                                                                                   # clutch, stab on the throttle, next gear in
            u = (q - s + a) / (a + b); w = sst(.18, .70, u) * 1.16 - .16 * sst(.72, 1, u) - .10 * np.sin(np.pi * clip01(u / .22)); rpm[m] = k0 + (k1 - k0) * w; bl = np.exp(-((t - s + .098) / .040) ** 2); thr = np.maximum(thr, .95 * bl); thr *= 1 - .9 * np.exp(-((t - s + .010) / .022) ** 2); ring = np.maximum(t - s - b, 0); rpm += 110 * np.exp(-ring / .085) * np.sin(2 * np.pi * 8.5 * ring) * (ring > 0); clutch = np.maximum(clutch, sst(s - .19, s - .15, t) * sst(s + .02, s - .01, t))
    # wheels off the ground: the engine runs away until the limiter stutters
    fl = np.zeros(len(tr)); c = 0.0
    for j in range(len(tr)): f = air[j] * (foot[j] > .3); c += (7600 * f - c * (0 if f > .5 else 20)) / HZ; fl[j] = min(max(c, 0), 1900)
    rpm = np.minimum(rpm + up(S, fl), LIMIT + 40); S["air"] = up(S, air); S["flare"] = up(S, fl)
    # never quite steady: tyre slip over bumps, foot, torsion
    acz = run["acz"]; rpm += 16 * slow(n, r, 2.5) + 16 * slow(n, r, 13) + 9 * slow(n, r, 34) - 2.5 * lp0(up(S, np.clip(acz, -12, 14)), 14, 1) + 40 * lp0(thr - lp0(thr, 1.2, 1), 9, 1)
    S["rpm"], S["thr"], S["ign"], S["clutch"] = rpm, lp0(thr, 24, 1), ign, clutch; S["load"] = clip01(S["thr"] * (.55 + .45 * sst(4200, 6200, rpm)) * (1 - .55 * S["air"]))
    # turbo: shaft speed has inertia, pressure collapses when the throttle shuts
    k = 48; m = n // k + 1; L = S["load"][::k][:m]; N = np.empty(m); P = np.empty(m); a = .72; b = .5; R_ = rpm[::k] / 7600; dt = k / SR
    for j in range(len(L)): tgt = .34 + .70 * L[j] * min(R_[j], 1.05); a += (tgt - a) * dt / (.22 if tgt > a else .80); b += (L[j] * a - b) * dt / (.10 if L[j] * a > b else .035); N[j], P[j] = a, b
    g = np.arange(len(L)) * k / SR; S["turbo"], S["boost"] = np.interp(t, g, N[:len(L)]), np.interp(t, g, P[:len(L)])
    S["load"] = S["load"] * (.55 + .45 * clip01(S["boost"] / .95)); f = foot; lifts = [float(tr[j]) for j in range(24, len(tr)) if f[j] < .30 <= f[j - 1] and np.interp(tr[j] - .03, g, P[:len(L)]) > .34]; S["lifts"] = [x for j, x in enumerate(lifts) if j == 0 or x - lifts[j - 1] > .15]
    S["cycle"] = np.cumsum(rpm / 120) / SR; S["v"] = up(S, v, "cubic"); return S


# ---------------------------------------------------------------- pipes: plane waves, transfer matrices
NF = 1 << 15; FQ = np.fft.rfftfreq(NF, 1 / SR); W = 2 * np.pi * np.maximum(FQ, .5)


def tube(L, r, c, rho, loss=.05, ab=0.0): al = loss + .0028 * np.sqrt(FQ) * .03 / r + ab * (FQ / 1000) ** .7; k = W / c - 1j * al; Z = rho * c / (np.pi * r * r); return np.cos(k * L), 1j * Z * np.sin(k * L), 1j * np.sin(k * L) / Z, np.cos(k * L)
def mul(a, b): return a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3]


def pipes():
    """Impulse responses: valve of cylinder i -> collector pressure (5), collector -> sound at the tail, collector -> pressure inside the pipe under the floor."""
    cu, ru, cd, rd, ct, rt = 690., .80, 600., .39, 560., .44; Zr = ru * cu / (np.pi * .019 ** 2); R = -.70 * np.exp(-.5 * (W / ct * .0345) ** 2) * np.exp(-2j * W / ct * .61 * .0345); Zt = rt * ct / (np.pi * .0345 ** 2); Ze = Zt * (1 + R) / (1 - R)
    down = tube(.95, .034, cd, rd); mid = tube(1.55, .029, cd, rd); rest = mul(tube(.35, .029, ct, rt), mul(tube(.205, .043, ct, rt, .2, 3.6), tube(.21, .0345, ct, rt))); a = mul(down, mul(mid, rest)); Zd = (a[0] * Ze + a[1]) / (a[2] * Ze + a[3]); u_out = 1 / (a[2] * Ze + a[3]); b = rest; Zm = (b[0] * Ze + b[1]) / (b[2] * Ze + b[3]); q = mul(down, mid); p_mid = Zm / (q[2] * Zm + q[3])
    Rt = 2.1e5; k = W / cu - 1j * (.10 + .0028 * np.sqrt(FQ) * .03 / .019); Rv = .86; Yb = [(1 - Rv * np.exp(-2j * k * l)) / (Zr * (1 + Rv * np.exp(-2j * k * l))) for l in RUNNER]; Yv = 1j * W * .55e-3 / (ru * cu * cu); H = []
    for i, l in enumerate(RUNNER): Y = Yv + sum(y for j, y in enumerate(Yb) if j != i) + 1 / (Rt + Zd); H.append(1 / (np.cos(k * l) * Y + 1j * np.sin(k * l) / Zr))
    td = lambda X, d=0: np.fft.irfft(X * np.exp(-1j * W * d), NF)[:int(.30 * SR)] * np.hanning(int(.60 * SR))[int(.30 * SR):]; g = td(u_out / (Rt + Zd) * 1j * W, .0002); m = td(p_mid / (Rt + Zd), .0002); H = [td(h, .0002) for h in H]; e = np.sqrt(sum((h ** 2).sum() for h in H) / 5); return [h / e for h in H], g / np.sqrt((g ** 2).sum()), m / np.sqrt((m ** 2).sum())


def steepen(p, k):
    """Loud waves run faster at their crests: the front turns into a shock. k = seconds of lead per unit of pressure. 4x oversampled."""
    u = resample_poly(p, 4, 1); i = np.arange(len(u), dtype=float); x = np.maximum.accumulate(i - k * SR * 4 * u); y = np.interp(i, x + np.arange(len(u)) * 1e-9, u); return resample_poly(y, 1, 4)[:len(p)]


def firing(S, seed=21):
    """One entry per firing: time, cylinder, strength, lateness. Part load burns unevenly, full load evenly."""
    r = np.random.default_rng(seed); c5 = S["cycle"] * 5; K = np.arange(1, int(c5[-1])); tk = np.interp(K, c5, S["t"]); g = lambda a: np.interp(tk, S["t"], a); load, ign, rpm, air = g(S["load"]), g(S["ign"]), g(S["rpm"]), g(S["air"]); cyl = np.array(ORDER)[K % 5]; rough = .085 + .17 * (1 - load) ** 1.4; w = r.standard_normal(len(K)); w = w + .35 * np.roll(w, 5)
    a = np.clip(1 + rough * w, .15, 2.2); a *= np.where(r.random(len(K)) < .035 * (1 - load) ** 1.5, .25, 1); a *= TRIM[cyl]; lim = (rpm > LIMIT - 130) & (K % 3 != 0); fuel = ign * ~lim
    late = np.abs(r.standard_normal(len(K))) * (2.0 + 7 * (1 - load) ** 1.5) + r.standard_normal(len(K)) * 1.2; cut = np.maximum.accumulate(np.where((ign < .5) | lim, tk, -9)); back = tk - cut; a *= np.where((back > 0) & (back < .035), 1.35, 1)
    return dict(k=K, t=tk, cyl=cyl, a=a, late=late, load=load, fuel=fuel, rpm=rpm, back=back)


def exhaust(S, seed=22):
    """Tail pipe (sound pressure outside, close to the tip) and pressure inside the pipe under the floor; normal firing at full load is about 1."""
    r = np.random.default_rng(seed); F = S["fire"]; n, cyc = S["n"], S["cycle"]; H, G, M = pipes(); col = np.zeros(n); flow = np.zeros(n); A = np.concatenate([[0], F["a"] * (.13 + .87 * F["fuel"] * (.42 + .58 * F["load"]))]); D = np.concatenate([[0], F["a"] * (.35 + .65 * F["load"])]); J = np.concatenate([[0], F["late"]]); load = S["load"]; w1 = 25 - 7 * load
    for c in range(5):
        x = cyc * 5 - c; e = np.floor(x / 5).astype(np.int64); k = np.clip(e * 5 + c, 0, len(A) - 1); th = (x / 5 - e) * 720 - J[k]; u = np.maximum(th, 0) / w1; blow = u * u * np.exp(2 * (1 - np.minimum(u, 60))); push = np.where((th > 25) & (th < 265), np.sin(np.pi * np.clip((th - 25) / 240, 0, 1)) ** 2, 0); q = A[k] * blow + .20 * D[k] * push; flow += q; col += conv(q, H[ORDER[c]])
    col = hpf(col, 18, 1); ref = np.percentile(np.abs(col[load > .9]), 99.5) if (load > .9).any() else np.abs(col).max(); col /= ref; flow = flow / 1.2
    # unburnt charge going off in the pipe: on the overrun, after the spark cut, on the limiter
    over = clip01((.20 - load) / .20) * (F_at(S, "rpm") > 4700); po = np.interp(F["t"], S["t"], over) * (.35 + 1.3 * sst(-.3, .8, np.interp(F["t"], S["t"], slow(n, r, 1.6)))); cutb = (F["back"] > .004) & (F["back"] < .045); p = np.where(cutb, .42, po * .13); hit = np.nonzero(r.random(len(p)) < p)[0]; big = cutb[hit] | (r.random(len(hit)) < .20); tb = F["t"][hit] + r.uniform(.001, .004, len(hit)); ab = np.where(big, r.lognormal(np.log(.95), .38, len(hit)), r.lognormal(np.log(.24), .50, len(hit))).clip(.08, 2.4); S["bangs"] = list(zip(tb.tolist(), ab.tolist())); bn = np.zeros(n)
    for x, a in zip(tb, ab):
        i = int(x * SR); w = int((.0011 + .0009 * r.random()) * SR); q = np.sin(np.pi * np.arange(w) / w) ** 1.5; m = int(.06 * SR); e = np.exp(-np.arange(m) / SR / (.007 + .008 * r.random())); b = np.zeros(m); b[:w] = q; b -= .38 * np.exp(-np.arange(m) / SR / .0035) * (np.arange(m) > w * .6); b += .22 * bp(r.standard_normal(m), 90, 2600) * e; j = min(m, n - i); bn[i:i + j] += a * b[:j]
    wall = col + 1.5 * bn; hot = steepen(wall, .00042); jet = bp(white(n, r), 600, 9000, 1) * np.maximum(lp(np.maximum(flow, 0), 1800, 1), 0) ** 1.7; tail = conv(hot + .24 * jet * (.30 + .70 * load), G); return tail, conv(hot, M), bn


def F_at(S, k): return S[k]


def intake(S, seed=23):
    """Induction: hollow roar through the scoop and the air box, only with an open throttle."""
    r = np.random.default_rng(seed); n = S["n"]; cyc = S["cycle"]; p = np.zeros(n); lo = S["load"]
    for c in range(5): th = ((cyc - c / 5 + .5) % 1) * 720; p += TRIM[ORDER[c]] * np.where(th < 230, np.sin(np.pi * np.clip(th / 230, 0, 1)) ** 2, 0)
    p = hpf(p, 30, 1); p /= rms(p); thr = S["thr"]; tone = np.tanh(1.3 * p * thr * np.exp(.25 * slow(n, r, 60))); hiss = white(n, r) * np.maximum(.35 + p, 0) ** 1.4; y = tone * .45 + .85 * hiss * thr ** 1.2; y = peq(peq(peq(bp(y, 120, 4200, 1), 255, 1.4, 4), 610, 1.6, 6), 1180, 1.8, 5); return y * (.05 + .95 * thr ** 1.5) * (S["rpm"] / 7500) ** 1.5


def clatter(S, seed=24):
    """Valve gear, pistons, gearbox housing: short metallic knocks at every firing and every valve closing."""
    r = np.random.default_rng(seed); F = S["fire"]; n = S["n"]; y = np.zeros(n)
    for c in range(5):
        m = F["cyl"] == c; h = modes((780, 1130, 1640, 2210, 2900, 3850, 5200), (.0042, .0036, .0030, .0024, .0019, .0014, .0009), (.9, 1, .9, .8, .6, .45, .3), .03, r, .06); y += hits(n, F["t"][m] + .0009, F["a"][m] * (.35 + .65 * F["load"][m] * F["fuel"][m]) * np.exp(.30 * r.standard_normal(m.sum())), [h])
    k = F["t"]; tv = np.concatenate([k + .0011 + .0002 * r.standard_normal(len(k)), k + .0023 + .0002 * r.standard_normal(len(k))]); y += .5 * hits(n, tv, np.exp(.4 * r.standard_normal(len(tv))), [modes((2600, 3700, 5100, 6900), (.0012, .0010, .0008, .0005), (.6, .9, .7, .5), .012, r, .1) for _ in range(6)], r); return y * (S["rpm"] / 7000) ** 1.4


def narrow(n, r, f, width, sharp=1.0):
    """Tone that is alive: a carrier with random phase and strength, 'width' Hz wide. Real whistles and gears never hold a clean sine."""
    ph = 2 * np.pi * np.cumsum(f) / SR; a, b = slow(n, r, width, 2), slow(n, r, width, 2); return (sharp + (1 - sharp) * a) * np.sin(ph + .9 * b) + (1 - sharp) * b * np.cos(ph)


def turbo(S, seed=25):
    """Whistle of the compressor, hiss of the air, and the flutter when the throttle shuts against the boost."""
    r = np.random.default_rng(seed); n, t = S["n"], S["t"]; N, P = S["turbo"], S["boost"]; f = 9300 * N * (1 + .004 * slow(n, r, 9)); pc = 2 * np.pi * S["cycle"] * 5; am = (1 + .30 * slow(n, r, 14)) * (1 + .30 * np.sin(pc) * S["load"]); whistle = (narrow(n, r, f, 55, .35) + .20 * narrow(n, r, f / 6, 30, .3)) * am * clip01(N - .30) ** 1.6 + .85 * bp(white(n, r), 4200, 11500) * clip01(N - .35) ** 2 * (.25 + .75 * P) * (1 + .35 * np.sin(pc)); flut = np.zeros(n)
    for x in S["lifts"]:                                                                    # surge: the air runs back through the wheel, 35 times a second and slowing down
        a = float(np.interp(x - .03, t, P)); i = int((x + .020) * SR); m = min(int(.75 * SR), n - i)
        if m < 2000: continue
        u = np.arange(m) / SR; back = np.maximum.accumulate((S["thr"][i:i + m] > .45) & (u > .06)); f0 = r.uniform(34, 41) * np.exp(-u / 1.3) * (1 + .05 * slow(m, r, 12)); q = np.cumsum(f0) / SR; am = (.5 - .5 * np.cos(2 * np.pi * q)) ** 1.6; w = r.standard_normal(m); b = bp(w, 480, 1700, 1) + .75 * bp(w, 1700, 3600, 1) + .30 * bp(w, 3600, 8000, 1) + .14 * narrow(m, r, 1250 - 260 * am, 120, .1); flut[i:i + m] += a ** 1.3 * b * am * np.exp(-u / (.10 + .13 * a)) * lp((~back).astype(float), 25, 1)
    # wastegate at full boost: a rasp in time with the exhaust pulses
    p = np.zeros(n)
    for c in range(5): th = ((S["cycle"] - c / 5) % 1) * 720; p += np.exp(-((th - 34) / 26) ** 2)
    gate = bp(white(n, r), 600, 4200, 1) * p * sst(.72, .92, P); return whistle, flut, gate


def gearbox(S, seed=26):
    """Straight-cut gears: the driven wheel of the selected gear, transfer case, final drive. Pitch follows the road speed, strength the torque.
    The teeth are pressed together by the firing pulses, so the whine carries the roughness of the engine."""
    r = np.random.default_rng(seed); n = S["n"]; v = S["v"]; wheel = v / (2 * np.pi * hp.TYRE_R); out = wheel * 4.89 * (1 + .006 * slow(n, r, 7) + .003 * slow(n, r, 30)); teeth = np.array([37, 34, 31, 29, 27, 25])[S["gear"] - 1]; tq = np.abs(S["load"] * 1.15 - .16) * (.2 + .8 * S["ign"]) * (1 - .8 * S["clutch"]); tq = lp0(tq, 40, 1); a = .12 + .88 * tq ** .8; ps = 2 * np.pi * np.cumsum(out) / SR; pw = 2 * np.pi * np.cumsum(wheel) / SR; y = np.zeros(n); fire = np.zeros(n)
    for c in range(5): th = ((S["cycle"] - c / 5) % 1) * 720; fire += TRIM[c] * np.exp(-((th - 75) / 42) ** 2)
    press = (.25 + 1.5 * fire * (.35 + .65 * S["load"])) * np.exp(.38 * slow(n, r, 42)) * (1 + .34 * np.sin(ps) + .20 * np.sin(2 * ps + 1) + .14 * np.sin(pw * 4))
    for mult, tw, amp, wd in ((1, teeth, 1.0, 16), (2, teeth, .50, 34), (3, teeth, .26, 60), (1, 33, .50, 18), (2, 33, .24, 40), (1, 9, .60, 9), (2, 9, .36, 18), (3, 9, .22, 28), (5, 9, .10, 40)): y += amp * narrow(n, r, out * tw * mult, wd, .55)
    rub = bp(white(n, r), 900, 5200, 1) * np.maximum(press - .3, 0) * .30; rat = bp(white(n, r), 1300, 4200, 1) * np.maximum(np.sin(ps * 4), 0) ** 3 * (1 - S["load"]) * .45      # sliding teeth; backlash chatter on the overrun
    return (y * press + rub + rat) * a * (v / 28) ** 1.1


def distant(rpm, load, seed=29):
    """The engine through a wall or a closed door: no note gets through, only the throb of the uneven firing (orders 0.5 and 1) in the low end. rpm and load at the sample rate."""
    n = len(rpm); r = np.random.default_rng(seed); ph = 2 * np.pi * np.cumsum(rpm / 120) / SR + .5 * slow(n, r, 14); beat = 1 + .85 * np.sin(ph) + .60 * np.sin(2 * ph + 1.1) + .30 * np.sin(5 * ph + .4); return (lp(hpf(pink(n, r), 42, 2), 150, 2) + .10 * bp(white(n, r), 150, 700, 1)) * np.maximum(beat, .05) * (.40 + .60 * load)
