"""Tyres, water, stones, suspension, loose trim, rain, wiper and wind, all timed by the simulated run and by the same road surface the picture shows.

wheels(run)  -> what every wheel rolls over, 240 Hz: water, pool, dirt, edges of the patches, contact.   Every other function returns mono sources, per axle or per wheel."""
import numpy as np
import route as R, hardpoints as hp
from sound_dsp import *
from sound_engine import up, narrow

POS = ((-hp.TRACK_HALF, hp.Y_FRONT_AXLE), (hp.TRACK_HALF, hp.Y_FRONT_AXLE), (-hp.TRACK_HALF, hp.Y_REAR_AXLE), (hp.TRACK_HALF, hp.Y_REAR_AXLE))       # FL FR RL RR, as in run["load"]


def wheels(run):
    yaw, s, d = run["yaw"], run["s"], run["d"]; c, sn, hr = np.cos(yaw), np.sin(yaw), R.heading(s); W = []
    for w, (wx, wy) in enumerate(POS):
        dx, dy = wx * c + wy * sn, -wx * sn + wy * c; si = s + dx * np.sin(hr) + dy * np.cos(hr); di = d + dx * np.cos(hr) - dy * np.sin(hr); q = R.surface(si, di); touch = clip01(run["load"][:, w] / 500)
        W.append(dict(s=si, d=di, water=np.clip(q["water"], 0, .05), pool=q["pool"] * (q["water"] > .001), dirt=np.maximum(q["dirt"], sst(-.05, .25, q["over"])), patch=q["patch"], touch=touch, load=run["load"][:, w] / 2673.0))
    return W


def splash_env(S, w):
    """How hard this wheel throws water right now, 0..1.3. Starts on the sample where the tyre enters the pool."""
    v = S["run"]["v"]; return np.clip((w["pool"] - .0045) / .022, 0, 1.4) ** .75 * (v / 27) ** 1.6 * w["touch"]


def pools(S, W, seed=31):
    """Per wheel: (thump of the tyre into the water, water against arch and floor). Also returns the list of hits [(t, wheel, strength), ...]."""
    r = np.random.default_rng(seed); n, t, tr = S["n"], S["t"], S["tr"]; out, ev = [], []
    for w, q in enumerate(W):
        e = splash_env(S, q); on = np.nonzero((e[1:] > .10) & (e[:-1] <= .10))[0] + 1; last = -9; th = np.zeros(n); burst = np.zeros(n)
        for i in on:
            if tr[i] - last < .12: continue
            last = tr[i]; j = np.nonzero(e[i:] < .08)[0]; j = i + (j[0] if len(j) else len(e) - i); a = float(e[i:j].max()); k = max(0, i - 2); k = k + int(np.argmax(e[k:i + 1] > .03)); x = float(tr[k]); ev.append((x, w, a)); m = int(.40 * SR); u = np.arange(m) / SR; b = lp(r.standard_normal(m), 130, 1) * 5.5 * np.exp(-u / .045) + .8 * np.sin(2 * np.pi * (66 * u + 1.6 * np.exp(-u / .02))) * np.exp(-u / .040) + bp(r.standard_normal(m), 200, 900, 1) * 1.2 * np.exp(-u / .022); b *= sst(0, .002, u); p = int(x * SR); g = min(m, n - p); th[p:p + g] += a * b[:g]; burst[p:p + g] += (a * np.exp(-u / .070) * sst(0, .003, u))[:g]
        env = up(S, e); body = lp(env, 13, 2) + .75 * np.maximum(lp0(env, 2.6, 1) - .25 * env, 0) + .55 * lp(burst, 22, 1); body = np.maximum(body, 0); x = white(n, r); y = white(n, r)       # the jet, what still runs off the floor, the first slap
        lump = np.exp(.14 * slow(n, r, 11)); top = lp(body, 5, 1); wash = (bp(x, 170, 700, 1) * .70 * body + bp(x, 700, 2600, 1) * (.8 * body + .3 * top) + bp(y, 2600, 11500, 1) * 1.5 * (.4 * body + .9 * top)) * lump; rate = 9000 / SR * np.clip(top, 0, 1.3); clat = sum(conv((r.random(n) < rate / 5) * r.lognormal(0, .45, n), h) for h in [modes(np.exp(r.uniform(np.log(700), np.log(6500), 6)), np.full(6, .0011), r.uniform(.4, 1, 6), .010, r) for _ in range(5)]); out.append((th, wash + .07 * clat))
    return out, sorted(ev)


def film(S, W, seed=32):
    """The wet road under each axle: hiss of the water film and the roar and hum of the block tread. Returns (hiss, roar, hum) for front and rear."""
    r = np.random.default_rng(seed); n = S["n"]; v = S["v"]; out = []
    for ax in (0, 2):
        a, b = W[ax], W[ax + 1]; c = up(S, (a["touch"] + b["touch"]) / 2); wet = up(S, np.convolve(np.sqrt(.0011 + (a["water"] + b["water"]) / 2) / .06, np.ones(7) / 7, "same")); ld = up(S, np.clip((a["load"] + b["load"]) / 2, 0, 2.2)); dirt = up(S, (a["dirt"] + b["dirt"]) / 2); x = white(n, r); hiss = (bp(x, 1500, 9500, 1) + .5 * bp(x, 700, 1500, 1)) * (v / 28) ** 2 * (.45 + .55 * wet) * c * (1 + .12 * slow(n, r, 9)); y = pink(n, r); roar = (bp(y, 55, 260, 1) * 1.5 + peq(bp(y, 260, 1300, 1), 850, 1.2, 5)) * (v / 28) ** 1.5 * (.35 + .65 * ld ** .7) * c * (1 + .9 * dirt) * (1 + .16 * slow(n, r, 7)); cav = reson(y, 212 if ax == 0 else 226, .022) * 9 * (v / 28) * ld * c
        f = v / (2 * np.pi * hp.TYRE_R) * (38 if ax == 0 else 38.0) * (1 + .003 * slow(n, r, 6)); hum = (narrow(n, r, f, 70, .05) + .7 * narrow(n, r, 2 * f, 120, .05) + .45 * narrow(n, r, 3 * f, 170, .05)) * (v / 28) ** 1.4 * ld ** .6 * c * (1 + .3 * slow(n, r, 12)); out.append((hiss, roar + .35 * cav, hum))
    return out


def scrub(S, seed=33):
    """Tyres sliding over the wet surface in the corners: no squeal, a dull tearing."""
    r = np.random.default_rng(seed); n = S["n"]; run = S["run"]; e = up(S, clip01((np.abs(np.degrees(run["slide"])) - 2.5) / 10) + .35 * clip01((np.abs(run["ay"]) - 4.5) / 2.2)); e = lp0(e, 6, 1); return (bp(white(n, r), 300, 1200, 1) + .5 * bp(white(n, r), 1200, 5200, 1) + .5 * bp(white(n, r), 720, 1050, 1)) * np.exp(.14 * slow(n, r, 8)) * e * (S["v"] / 22) ** .8


def stones(S, W, seed=34):
    """Grit thrown into the arches and against the floor, per wheel: a few on clean tarmac, a hail on the washed-out bits."""
    r = np.random.default_rng(seed); n, tr = S["n"], S["tr"]; v = S["run"]["v"]; out = []; K = []
    for j in range(24):
        f0 = np.exp(r.uniform(np.log(260), np.log(1900))); k = 9; fs = f0 * np.sort(np.concatenate([[1], 1 + r.uniform(.3, 9, k - 1)])); m = int(.030 * SR); u = np.arange(m) / SR; h = modes(fs.clip(80, 12000), np.minimum(.0042, 2.6 / fs) * r.uniform(.7, 1.3, k), r.uniform(.3, 1, k) / np.sqrt(np.arange(1, k + 1)), .030, r) * .7; h += bp(r.standard_normal(m + 200), 500, 7500, 1)[200:] * np.exp(-u / .0014) * 1.6; h[:3] *= (.3, .6, .9); K.append(h[:m])
    for w, q in enumerate(W): rate = (v / 27) ** 1.3 * q["touch"] * (3.2 + 210 * q["dirt"] ** 1.5) * (1.0 if w < 2 else .7); m = r.poisson(rate / 240); i = np.repeat(np.arange(len(tr)), m); a = np.minimum(r.pareto(1.9, len(i)) * .16 + .04, 1.5) * (v[i] / 27) ** 1.2; out.append(hits(n, tr[i] + r.uniform(0, 1 / 240, len(i)) + (.012 if w < 2 else .009), a, K, r))
    return out


def ride(S, W, seed=35):
    """Body and suspension, driven by the simulated wheel loads: drumming of the shell, knocks of the dampers, both tyres over the edge of a patch, and the landing."""
    r = np.random.default_rng(seed); n, tr = S["n"], S["tr"]; run = S["run"]; drum = np.zeros(n); knock = np.zeros(n); ev = []
    for w, q in enumerate(W):
        x = hpf(up(S, q["load"], "cubic"), 14, 2); drum += lp(x, 140, 2) + 2.2 * bp(white(n, r), 45, 260, 1) * lp(np.abs(x), 30, 1); L = q["load"]; c = np.nonzero((L[1:-1] > 1.75) & (L[1:-1] >= L[:-2]) & (L[1:-1] > L[2:]))[0] + 1; last = -9
        for i in c:
            if tr[i] - last < .07: continue
            last = tr[i]; ev.append((float(tr[i]), w, float(min(L[i] - 1.35, 6))))
        # a wheel dropping back on the road
        c = np.nonzero((q["touch"][1:] > .5) & (q["touch"][:-1] <= .5))[0]
        for i in c: ev.append((float(tr[i]), w, .55))
        # patch edges: 9 mm step
        e = np.nonzero(np.diff(np.sign(q["patch"])) != 0)[0]
        for i in e: ev.append((float(tr[i]), w, .30 * float(q["touch"][i]) * float(run["v"][i] / 27)))
    K = []
    for _ in range(12): m = int(.11 * SR); u = np.arange(m) / SR; K.append((modes(np.exp(r.uniform(np.log(60), np.log(900), 9)), r.uniform(.004, .009, 9), r.uniform(.3, .8, 9), .11, r)[:m] * .5 + lp(r.standard_normal(m + 300), 190, 1)[300:] * 3.6 * np.exp(-u / .017) + bp(r.standard_normal(m + 300), 190, 900, 1)[300:] * 1.7 * np.exp(-u / .009) + bp(r.standard_normal(m + 300), 900, 3600, 1)[300:] * .34 * np.exp(-u / .004)) * sst(0, .0022, u))
    knock = hits(n, [e[0] for e in ev], [e[2] ** 1.15 for e in ev], K, r)
    # everything at once when all four come down
    land = np.zeros(n); tot = run["load"].sum(1) / 2673 / 4; i = np.nonzero((tot[1:-1] > 3.0) & (tot[1:-1] >= tot[:-2]) & (tot[1:-1] > tot[2:]))[0] + 1; L_ = []
    for j in i:
        if L_ and tr[j] - L_[-1][0] < .06: continue
        L_.append((float(tr[j]), float(tot[j])))
    for x, a in L_: m = int(.6 * SR); u = np.arange(m) / SR; b = np.sin(2 * np.pi * np.cumsum(30 * np.exp(-u / .03) + 41) / SR) * np.exp(-u / .075) * 1.5 + lp(r.standard_normal(m), 160, 1) * np.exp(-u / .070) * 7 + bp(r.standard_normal(m), 160, 1100, 1) * np.exp(-u / .032) * 1.9 + bp(r.standard_normal(m), 1100, 5200, 1) * np.exp(-u / .014) * .8; p = int((x - .012) * SR); land[p:p + m] += min(a / 4, 1.3) * b[:max(0, min(m, n - p))]
    return drum, knock, land, ev, L_


def rattle(S, seed=36):
    """Loose things: belt buckles, door cards, the co-driver's lamp. They answer to the jolts of the body."""
    r = np.random.default_rng(seed); n, tr = S["n"], S["tr"]; z = np.abs(S["run"]["acz"]); jerk = np.abs(np.gradient(S["run"]["acz"], tr)); x = np.maximum(z / 7, jerk / 420); i = np.nonzero((x[1:-1] > .62) & (x[1:-1] >= x[:-2]) & (x[1:-1] > x[2:]))[0] + 1; T_, A_ = [], []
    for j in i:
        a, q, g = float(min(x[j], 2.2)), float(tr[j]) + r.uniform(.002, .02), r.uniform(.018, .05)
        for _ in range(r.integers(2, 7)): T_.append(q); A_.append(a * r.uniform(.4, 1)); q += g; g *= r.uniform(.6, .95); a *= .72
    mk = lambda fs, tau, lo, hi, nz: (lambda m: modes(np.array(fs) * r.uniform(.85, 1.2), np.array(tau) * r.uniform(.7, 1.3), r.uniform(.4, 1, len(fs)), .03, r, .05)[:m] * .55 + bp(r.standard_normal(m + 200), lo, hi, 1)[200:] * np.exp(-np.arange(m) / SR / nz))(int(.03 * SR)); metal = [mk((1730, 2480, 3390, 4310, 5600, 7100, 8800), (.0040, .0036, .0030, .0026, .0020, .0016, .0012), 1800, 9000, .0016) for _ in range(10)]; card = [mk((330, 520, 810, 1270, 1900), (.0050, .0042, .0032, .0022, .0014), 300, 2600, .0026) for _ in range(10)]; y = .5 * hits(n, T_, A_, metal, r) + hits(n, np.array(T_) + .004, np.array(A_) * .8, card, r)
    return y


def rain(S, seed=37):
    """Drops on the thin roof and on the glass. Strength from the same curve that wets the windscreen (motion.npz)."""
    import os
    r = np.random.default_rng(seed); n, tr = S["n"], S["tr"]; fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim", "motion.npz")
    try: z = np.load(fn); q = np.interp(tr, z["t"], z["rain"])
    except Exception: s = S["run"]["s"]; q = np.interp(s, [0, 60, 230, 300, 420, 470, 560, 690, 760, 1604], [.80, .92, .86, .62, .70, .60, .34, .45, .85, .85])
    v = S["run"]["v"]; out = []
    for rate, lo, hi, tau, fine in ((520, 250, 1300, .0060, bp(white(n, r), 500, 5000, 1)), (900 * (.4 + .6 * v / 28), 1500, 7000, .0016, bp(white(n, r), 900, 9000, 1))):
        m = r.poisson(q * rate / 240); i = np.repeat(np.arange(len(tr)), m); y = hits(n, tr[i] + r.uniform(0, 1 / 240, len(i)), r.lognormal(0, .7, len(i)), [drop(r, lo, hi, tau) for _ in range(40)], r); out.append(y / (y.std() + 1e-9) + .7 * fine / fine.std() * up(S, q))
    return out[0], out[1], up(S, q)


def drop(r, lo, hi, tau):
    """One drop: a burst of noise around its own pitch, never a ring."""
    m = int(5 * tau * SR); u = np.arange(m) / SR; f = np.exp(r.uniform(np.log(lo), np.log(hi))); return bp(r.standard_normal(m + 200), f * .62, f * 1.7, 1)[200:] * np.exp(-u / tau / r.uniform(.7, 1.4)) * sst(0, .0003, u) * np.linspace(1, 0, m) ** .5


def close_water(S, X, seed=43):
    """Only the water, close and wide, for the layer that shows nothing but the drops: rain on the glass left and right of the ear, fat single drops, the blade passing from side to side, the floor when a wheel meets a pool."""
    n = S["n"]; ear = []; one = lambda x: x / (x.std() + 1e-9)
    for k in (0, 1):
        r = np.random.default_rng(seed + k); T = S["T"]; mk = lambda rate, lo, hi, tau: one((lambda c: hits(n, r.uniform(0, T, c), r.lognormal(0, .7, c), [drop(r, lo, hi, tau) for _ in range(40)], r))(r.poisson(rate * T))); ear.append(mk(900, 1500, 7000, .0016) + .8 * mk(120, 250, 1200, .006) + 1.1 * one(bp(white(n, r), 900, 9000, 1)))
    y = np.stack([ear[0] + .35 * ear[1], ear[1] + .35 * ear[0]], 1) * .05
    try: import wiper; a = np.asarray(wiper.wiper_angle(S["t"][::200]), float); a = np.interp(S["t"], S["t"][::200], 2 * (a - a.min()) / np.ptp(a) - 1)
    except Exception: a = np.zeros(n)
    p = [th + .9 * sp for th, sp in X["pools"]]; floor = np.stack([p[0] + p[2] + .4 * (p[1] + p[3]), p[1] + p[3] + .4 * (p[0] + p[2])], 1); return y, pan(hpf(X["rub"], 1100, 2), .8 * a) + pan(X["tick"] * .5, .7 * a), floor


def wiper_sound(S, seed=38):
    """Follows assets/wiper.py: rubber over wet glass as fast as the blade moves, the flip of the lip at both ends, the linkage and the motor."""
    r = np.random.default_rng(seed); n, t, tr = S["n"], S["t"], S["tr"]
    try: import wiper; P, K = wiper.PERIOD, wiper.STROKE; g = np.arange(0, S["T"] + .02, .002); a = np.asarray(wiper.wiper_angle(g), float); w = np.gradient(a, g)
    except Exception as e: print("wiper.py not usable, using the plain law:", e); P, K = 1.18, .54; g = np.arange(0, S["T"] + .02, .002); p = np.mod(g, P); s = np.where(p < K, p / K, np.where(p < 2 * K, 2 - p / K, 0)); a = -1.28 + 2.47 * .5 * (1 - np.cos(np.pi * s)); w = np.gradient(a, g)
    e = np.interp(t, g, np.abs(w) / np.abs(w).max()); up_ = np.interp(t, g, (w > 0).astype(float)); x = white(n, r); m = np.arange(int(S["T"] / P) + 2) * P; top, park, go = m + K, m + 2 * K, m + 2 * K + (P - 2 * K)
    judder = 1 + .10 * np.sin(2 * np.pi * np.cumsum(24 + 20 * e) / SR + 1.6 * slow(n, r, 30)) * e; rub = (bp(x, 260, 900, 1) * .8 + bp(x, 900, 2600, 1) * (.55 + .45 * up_) * e + .5 * bp(x, 2600, 8500, 1) * e ** 2) * e ** 1.2 * judder * np.exp(.2 * slow(n, r, 9)); flip = []
    for _ in range(6): k = int(.06 * SR); u = np.arange(k) / SR; flip.append(bp(r.standard_normal(k + 300), 130, 700, 1)[300:] * np.exp(-u / .009) * 1.5 + bp(r.standard_normal(k + 300), 900, 4800, 1)[300:] * np.exp(-u / .0035) * 1.1 + bp(r.standard_normal(k + 300), 1200, 3000, 1)[300:] * np.exp(-((u - .024) / .004) ** 2) * .45)
    tick = hits(n, np.concatenate([top, park, go]), np.concatenate([np.full(len(m), .8), np.full(len(m), 1.0), np.full(len(m), .35)]) * r.uniform(.85, 1.1, 3 * len(m)), flip, r); mot = bp(white(n, r), 130, 480, 1) * (.4 + .6 * e); return rub, tick, mot, dict(top=top, park=park)


def wind(S, seed=39):
    r = np.random.default_rng(seed); n = S["n"]; v = S["v"]; x = pink(n, r); y = white(n, r); gust = np.exp(.30 * slow(n, r, 1.3) + .16 * slow(n, r, 6)); return (lp(x, 260, 1) * .9 + .22 * bp(y, 450, 2600, 1)) * (v / 28) ** 2.3 * gust
