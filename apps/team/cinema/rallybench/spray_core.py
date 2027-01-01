"""Water thrown up by the wheels, numpy only (no bpy), used by spray.py.

Every drop is born at a known moment with a known velocity and then follows a closed formula (drag, gravity, wake, turbulence).
So any frame can be computed on its own, in any order and on any machine, and always gives the same picture: nothing pops, nothing has to be simulated in advance.
Water leaves the tyre in coherent sheets and strings: birth density and velocity are smooth noise functions of (time, angle), the drops only sample them.

   sp = Core(t0, seed, amount); d = sp.drops(t) -> P, V, R (metres, m/s);  m = sp.mist(t) -> P, w (m2 of extinction cross-section), age
"""
import math, os
import numpy as np, route as R, hardpoints as hp
HERE = os.path.dirname(os.path.abspath(__file__)); BLK = 30.0; SUB = 16; G = 9.81; F = np.float32
WHEELS = ((-hp.TRACK_HALF, hp.Y_FRONT_AXLE), (hp.TRACK_HALF, hp.Y_FRONT_AXLE), (-hp.TRACK_HALF, hp.Y_REAR_AXLE), (hp.TRACK_HALF, hp.Y_REAR_AXLE))
LIFE, MLIFE = 1.5, 2.6
SS = np.arange(0, R.L, 2.0); SLOPE = np.gradient(R._i(SS, R.Z), SS)                                       # height of the road along the stage
_run = None


def run():
    global _run
    if _run is None: z = np.load(os.path.join(HERE, "..", "sim", "run.npz")); _run = {k: z[k] for k in z.files}
    return _run


def at(name, t, i=None): r = run(); a = r[name] if i is None else r[name][:, i]; return np.interp(t, r["t"], a)


def n1(x, seed):
    """Smooth noise -1..1 on a line."""
    return R.vnoise(x, np.zeros_like(x) + seed * 3.17, 200 + seed)


def n2(x, y, seed): return R.vnoise(x, y, 300 + seed)


def ridge(x, y, seed): return 1 - np.abs(n2(x, y, seed))                         # 1 on thin lines, 0 between them


# ---------------------------------------------------------------- turbulence: displacement field in the coordinates of the moving air
_r = np.random.default_rng(12); EDDY = ((2.6, 2.9), (1.15, 2.3), (.50, 1.6), (.22, 1.0), (.10, .62))          # size m, speed m/s
_K = [(_r.normal(size=(3, 3)), _r.uniform(0, 6.28, (3, 3)), _r.normal(size=(3, 3)), _r.uniform(0, 6.28, (3, 3))) for _ in EDDY]


def eddies(X, t, a, gain, vel=False, first=0):
    """Displacement (and its rate) of air parcels X (n, 3) after a seconds. Each eddy size grows for one turn-over time and then only stirs."""
    D = np.zeros_like(X); V = np.zeros_like(X) if vel else None
    for j, (ln, sp) in enumerate(EDDY):
        if j < first: continue
        k1, p1, k2, p2 = _K[j]; q = 2 * math.pi / ln * .62; T = ln / sp * .9; e = np.exp(-a / T); am = (.34 * ln * (1 - e) * gain).astype(F); Y = X * F(q)
        for c in range(3):
            w1 = Y @ k1[c].astype(F) + np.asarray(p1[c, 0] + t * sp / ln * 1.1, F); w2 = Y @ k2[c].astype(F) + np.asarray(p2[c, 0] - t * sp / ln * .8, F); n = np.sin(w1) * np.cos(w2) * F(1.35); D[:, c] += am * n
            if vel: V[:, c] += (.34 * ln / T * e * gain).astype(F) * n
    return (D, V) if vel else D


class Track:
    """Contact patches of the four wheels, 480 Hz, extended when needed."""
    HZ = 480.0

    def __init__(self, a, b, puddles=()):
        self.a = max(0.0, a); self.t = t = np.arange(self.a, min(b, run()["t"][-1]), 1 / self.HZ); yaw, sl, d, s = at("yaw", t), at("slide", t), at("d", t), at("s", t); self.wat = np.zeros((4, len(t))); self.up = np.zeros((4, len(t)))
        for w, (wx, wy) in enumerate(WHEELS):
            y = yaw - R.heading(s); self.wat[w] = np.maximum(R.surface(s + wy, d + wx + wy * np.sin(y))["water"], 0); self.up[w] = (at("wz", t, w) - at("ground", t, w)) > .025
            for ps, pl, side, dep in puddles:
                if side * wx > 0: self.wat[w] = np.maximum(self.wat[w], dep * np.exp(-((s + wy - ps) / pl) ** 2 * 1.4))
        self.wat = np.minimum(self.wat, .05); k = int(.08 * self.HZ); self.wat = np.stack([np.convolve(np.pad(q, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid") for q in self.wat])          # the sheet of water does not follow every bump of the pool floor, or the fan flaps from frame to frame

    def get(self, arr, t): return np.interp(t, self.t, arr)


class Core:
    def __init__(self, t0, seed=3, amount=1.0, fine=1.0, puddles=(), film=1.0, air=1.0, pool=1.0):
        self.t0, self.seed, self.k, self.fine, self.film, self.air, self.pool = t0, seed, amount, fine, film, air, pool; self.tr = Track(t0 - MLIFE - .3, t0 + 6.0, puddles); self.blk = {}

    # ---- birth
    def pose(self, t):
        """Car at the times t: ground origin, heading of travel f, right r, body forward bf, body right br, speed."""
        yaw = at("yaw", t); h = yaw - at("slide", t); z = np.zeros_like(t); c = np.stack([at("x", t), at("y", t), at("zb", t)], 1); return c, np.stack([np.sin(h), np.cos(h), z], 1), np.stack([np.cos(h), -np.sin(h), z], 1), np.stack([np.sin(yaw), np.cos(yaw), z], 1), np.stack([np.cos(yaw), -np.sin(yaw), z], 1), at("v", t)

    def when(self, r, b, w, rate):
        """Birth times inside block b. rate(speed, film depth) -> drops per second."""
        tt = (b + (np.arange(SUB) + .5) / SUB) / BLK
        if tt[-1] < self.tr.t[0] or tt[0] > self.tr.t[-1]: return np.zeros(0)
        v = at("v", tt); wat = self.tr.get(self.tr.wat[w], tt); up = self.tr.get(self.tr.up[w], tt) > .5; lam = rate(v, wat) * ~up * self.k / BLK / SUB; n = np.floor(lam + r.random(SUB)).astype(int); return np.repeat(tt, n) + (r.random(int(n.sum())) - .5) / BLK / SUB

    def patch(self, w, t):
        c, f, rt, bf, br, v = self.pose(t); p = c + br * WHEELS[w][0] + bf * WHEELS[w][1]; p[:, 2] = at("ground", t, w); return p, f, rt, v

    def born(self, b):
        if b in self.blk: return self.blk[b]
        out = []; mist = []
        for w in range(4):
            rear = w > 1; sg = -1 if w % 2 == 0 else 1; q = lambda v: (v / 30) ** 1.6
            # ---- 1: film flung off the tread, leaves along the tangent, low angles pass under the flap or the sill
            r = np.random.default_rng((self.seed, 1, w, b)); t = self.when(r, b, w, lambda v, h: (560000 if rear else 430000) * self.film * q(v) * ((.0011 + np.minimum(h, .02)) / .0011) ** .40)
            if len(t):
                n = len(t); p, f, rt, v = self.patch(w, t); g = r.integers(0, 6, n); la = np.where(r.random(n) < .75, (g - 2.5) / 5.4 + r.normal(0, .025, n), r.uniform(-.52, .52, n)); ph = np.radians(2.0) + r.exponential(math.radians(9.5), n) * (1 + .5 * n2(t * 45, la * 3, 1)); ph = np.minimum(ph, 1.2); et = r.uniform(.86, 1.0, n)
                P = p + rt * (la * hp.TYRE_W)[:, None] - f * (hp.TYRE_R * np.sin(ph))[:, None]; P[:, 2] += hp.TYRE_R * (1 - np.cos(ph)) + .006
                side = v * (la * .30 + sg * .030 * (1 + n2(t * 30, la * 2, 2)) + r.normal(0, .016, n) + .05 * n2(t * 110, la * 5, 3)); U = f * (v * (1 - np.cos(ph) * et) * .9)[:, None] + rt * side[:, None]; U[:, 2] += v * et * np.sin(ph) + r.uniform(0, .5, n)
                k = r.random(n) < .22 + 1.05 * np.clip(ridge(t * 95, la * 6, 4) - .35, 0, 1); out.append(self.pack(w, t[k], P[k], U[k], .00040 * np.exp(r.normal(0, .50, n))[k], v[k], f[k], 1.45, r.random(n)[k], .55))
            # ---- 2: squeezed out sideways from under the tyre: low flat strings
            r = np.random.default_rng((self.seed, 2, w, b)); t = self.when(r, b, w, lambda v, h: 460000 * self.film * q(v) * ((.0011 + np.minimum(h, .02)) / .0011) ** .45)
            if len(t):
                n = len(t); p, f, rt, v = self.patch(w, t); sd = np.where(r.random(n) < .68, sg, -sg); be = r.random(n) ** 1.5; wv = n2(t * 70, be * 2 + sd * 7, 5); burst = 1 + .55 * n2(t * 24, sd * 7.0 + 1.3, 16); sp = v * (.10 + .20 * (1 - be) + .10 * wv) * (.30 + .85 * r.random(n) ** .55) * (.72 + .36 * burst); el = np.radians(5 + 44 * be + 9 * n2(t * 120, be * 3 + sd * 5, 6) + 8 * r.random(n) ** 3 + r.normal(0, 2.0, n)); fw = v * (.03 + .20 * r.random(n) + .12 * n2(t * 50, be * 2 + sd * 3, 7))
                P = p + rt * (sd * hp.TYRE_W * .5)[:, None] + f * r.uniform(-.10, .10, n)[:, None]; P[:, 2] += .006; U = rt * (sd * sp * np.cos(el))[:, None] + f * fw[:, None]; U[:, 2] += sp * np.sin(el)
                k = r.random(n) < (.10 + 1.3 * np.clip(ridge(t * 160, be * 4 + sd * 9, 8) - .45, 0, 1)) * np.clip(.35 + .75 * burst, .1, 1.4); out.append(self.pack(w, t[k], P[k], U[k], .00045 * np.exp(r.normal(0, .50, n))[k], v[k], f[k], 1.4, r.random(n)[k], .45))
            # ---- 3: sheets out of standing water
            r = np.random.default_rng((self.seed, 3, w, b)); t = self.when(r, b, w, lambda v, h: (2600000 if not rear else 1500000) * self.pool * q(v) * np.clip(h - .0025, 0, 1) / .024)
            if len(t):
                n = len(t); p, f, rt, v = self.patch(w, t); h = self.tr.get(self.tr.wat[w], t); e = np.clip(h / .028, .30, 1.4) ** .5; sd = np.where(r.random(n) < .62, sg, -sg); be = r.random(n) ** 1.15; q0 = sd * 11.0
                lump = .40 + .55 * n2(t * 6, be * 1.2 + q0, 9); fing = n2(t * 75, be * 1.6 + q0, 10); fine = n2(t * 260, be * 5 + q0, 11)
                sp = v * e * (.46 - .08 * be) * (1 + .26 * lump + .06 * fing + .07 * fine) * (1 + r.normal(0, .018, n)); el = np.radians(9 + 57 * be * (1 + .20 * lump) + 2.2 * fing + r.normal(0, .8, n)); fw = v * (.04 + .24 * be + .10 * fing + .05 * lump + r.normal(0, .006, n))
                P = p + rt * (sd * hp.TYRE_W * .52)[:, None] + f * (.10 + r.uniform(-.03, .03, n))[:, None]; P[:, 2] += .012; U = rt * (sd * sp * np.cos(el))[:, None] + f * fw[:, None]; U[:, 2] += sp * np.sin(el)
                web = ridge(t * 210, be * 2.6 + q0, 12); k = r.random(n) < np.clip(.10 + 1.25 * np.clip(web - .50, 0, 1) * 1.6 + .25 * fing, .02, 1); out.append(self.pack(w, t[k], P[k], U[k], .00085 * np.exp(r.normal(0, .55, n))[k], v[k], f[k], 1.25, r.random(n)[k], .22))
            # ---- 4: pushed ahead of the tyre out of the pool
            r = np.random.default_rng((self.seed, 4, w, b)); t = self.when(r, b, w, lambda v, h: 190000 * self.pool * q(v) * np.clip(h - .006, 0, 1) / .028 * (not rear))
            if len(t):
                n = len(t); p, f, rt, v = self.patch(w, t); la = r.uniform(-.6, .6, n); wv = n2(t * 60, la * 2, 13); sp = v * (1.02 + .24 * r.random(n) + .16 * wv); el = np.radians(5 + 15 * r.random(n) + 7 * n2(t * 130, la * 4, 14)); P = p + rt * (la * hp.TYRE_W)[:, None] + f * .12; P[:, 2] += .012; U = f * (sp * np.cos(el))[:, None] + rt * (v * (la * .30 + r.normal(0, .02, n)))[:, None]; U[:, 2] += sp * np.sin(el); k = r.random(n) < np.clip(1.5 * ridge(t * 170, la * 5, 15) - .7, 0, 1); out.append(self.pack(w, t[k], P[k], U[k], .00075 * np.exp(r.normal(0, .5, n))[k], v[k], f[k], 1.2, r.random(n)[k], .3))
            # ---- mist: parcels of air full of droplets too small to draw
            r = np.random.default_rng((self.seed, 5, w, b)); t = self.when(r, b, w, lambda v, h: 26000 * self.fine * q(v) / max(self.k, 1e-6) * (1.25 if rear else .75))
            if len(t):
                n = len(t); p, f, rt, v = self.patch(w, t); h = self.tr.get(self.tr.wat[w], t); la = sg * .02 + r.normal(0, .085, n); P = p + rt * la[:, None] - f * r.uniform(.05, .42, n)[:, None]; P[:, 2] += r.uniform(.01, .15, n); s0 = 1.0 + 1.0 * n1(t * 8, 21 + w) + .85 * n1(t * 26, 31 + w); wt = np.clip(s0, .06, None) ** 1.35 * (1 + 2.2 * np.clip(h / .025, 0, 1.3)) * self.k
                mist.append(dict(t=t.astype(F), P=P.astype(F), f=f.astype(F), rt=rt.astype(F), v=v.astype(F), w=(wt * 1.5e-4 * self.air / self.fine).astype(F), u=r.random((n, 4)).astype(F), x=np.full(n, WHEELS[w][0] + 0.0, F), rear=np.full(n, rear), jit=r.normal(size=(n, 3)).astype(F)))
        o = {k: np.concatenate([q[k] for q in out]) for k in out[0]} if out else None; m = {k: np.concatenate([q[k] for q in mist]) for k in mist[0]} if mist else None; self.blk[b] = (o, m); return o, m

    def pack(self, w, t, P, U, rad, v, f, life, u, stir):
        """Freeze everything a drop needs for its whole flight. The air next to the car is dragged along with it."""
        k = np.clip(2.5e-4 / rad, .06, 2.2); air = f * (v * (.10 + .14 * u))[:, None]; rel = U - air; s0 = np.linalg.norm(rel, axis=1) + 1e-6; d = dict(t=t, P=P, dir=rel / s0[:, None], s0=s0, k=k, air=air, R=rad, life=life * (.55 + .45 * u) * np.clip((rad / .0004) ** .35, .6, 1.4), stir=stir * np.clip(.0005 / rad, .3, 1.6)); d = {a: np.asarray(x, F) for a, x in d.items()}; d["slope"] = np.interp(at("s", d["t"].astype(float)), SS, SLOPE).astype(F); d["f"] = np.asarray(f, F); d["die"] = self.hit(w, d); return d

    def hit(self, w, d):
        """Age at which the drop meets the body, the wheel-arch liner or the mud flap; 9 if never."""
        die = np.full(len(d["t"]), 9.0, F); wx, wy = WHEELS[w]
        for a in (.004, .008, .012, .017, .022, .028, .035, .043, .052, .062, .075, .09, .11, .14, .18):
            p = self.fly(d, np.full(len(die), a, F), None)[0]; t = d["t"] + a; c, f, rt, bf, br, v = self.pose(t.astype(float)); q = p - c; x, y, z = (q * br).sum(1), (q * bf).sum(1), q[:, 2]; ax = np.abs(x)
            arch = np.zeros(len(x), bool)
            for ox, oy in WHEELS: arch |= ((y - oy) ** 2 + (z - hp.TYRE_R) ** 2 < .385 ** 2) & (ax > .60)
            top = np.where(y > .85, .80 - .10 * np.clip((y - .85) / 1.1, 0, 1), np.where(y > -1.35, 1.44, .92)); half = np.where(z > .88, .77 - .26 * np.clip((z - .88) / .57, 0, 1), np.where((np.abs(np.abs(y) - 1.23) < .47), .905, .80)); body = (y > -1.84) & (y < 2.02) & (z > .235) & (z < top) & (ax < half) & ~arch; flap = (np.abs(y - (wy - .43)) < .022 * 6) & (np.abs(ax - .775) < .125) & (z > (.115 if w > 1 else .16)) & (z < .45) & (y < wy - .36); die = np.where((die > 8) & (body | flap), a, die)
        return die.astype(F)

    # ---- flight
    def fly(self, d, a, t):
        k, s0 = d["k"], d["s0"]; q = 1 + k * s0 * a; sl = np.log(q) / k; vt = np.sqrt(G / k); g = np.minimum(G * a / vt, 12.0); T = F(.34); e = (1 + a / T); P = d["P"] + d["dir"] * sl[:, None] + d["air"] * (3 * T * (np.cbrt(e) - 1))[:, None]; V = d["dir"] * (s0 / q)[:, None] + d["air"] * (e ** F(-2 / 3))[:, None]; P[:, 2] -= vt * vt / G * np.log(np.cosh(g)); V[:, 2] -= vt * np.tanh(g)
        if t is not None: D, W = eddies(d["P"] + d["dir"] * F(.55), d["t"] * F(1), a, d["stir"], True, 1); P += D; V += W
        return P, V

    def drops(self, t, life=LIFE):
        """Everything in the air at time t."""
        b1 = int(math.floor(t * BLK)); b0 = int(math.floor((t - life) * BLK)); PP, VV, RR, AA = [], [], [], []; [self.blk.pop(b) for b in [b for b in self.blk if b < b0 - 60]]
        for b in range(b0, b1 + 1):
            d = self.born(b)[0]
            if d is None: continue
            a = F(t) - d["t"] if False else (t - d["t"].astype(float)).astype(F); k = (a > 0) & (a < d["die"]) & (a < d["life"])
            if not k.any(): continue
            q = {n: x[k] for n, x in d.items()}; P, V = self.fly(q, a[k], t); fade = np.clip((q["life"] - a[k]) / (.35 * q["life"]), 0, 1) ** .6; g = q["P"][:, 2] + ((P - q["P"]) * q["f"]).sum(1) * q["slope"]; m = P[:, 2] > g - .03; PP.append(P[m]); VV.append(V[m]); RR.append((q["R"] * fade)[m]); AA.append(a[k][m])
        if not PP: z = np.zeros((0, 3), F); return z, z, np.zeros(0, F), np.zeros(0, F)
        return np.concatenate(PP), np.concatenate(VV), np.concatenate(RR), np.concatenate(AA)

    def mist(self, t):
        """Air parcels with fine droplets: rise behind the car in its wake, spread, thin out."""
        b1 = int(math.floor(t * BLK)); b0 = int(math.floor((t - MLIFE) * BLK)); PP, WW, AA = [], [], []
        for b in range(b0, b1 + 1):
            m = self.born(b)[1]
            if m is None: continue
            a = (t - m["t"].astype(float)).astype(F); k = (a > 0) & (a < MLIFE)
            if not k.any(): continue
            a = a[k]; P0, f, rt, v, u, x, w, J, rear = m["P"][k], m["f"][k], m["rt"][k], m["v"][k], m["u"][k], m["x"][k], m["w"][k], m["jit"][k], m["rear"][k]; xi = v * a                    # metres the car has moved on since
            # sucked up into the low pressure behind the body, the water of the front wheels only after it has passed the sides
            b0 = np.maximum(xi - np.where(rear, .35, 2.6), 0); rise = 1.95 * (1 - np.exp(-(b0 / 4.2) ** 1.15)) * (.05 + .95 * u[:, 0] ** 1.7) + .16 * u[:, 2] * (1 - np.exp(-xi / .5)); out = np.sign(x) * (1.35 * (1 - np.exp(-np.maximum(xi - np.where(rear, .5, 2.9), 0) / 2.6)) * (u[:, 1] - .60) + .55 * (1 - np.exp(-xi / 9.0)) * u[:, 1] + .22 * (1 - np.exp(-a / .08)) * (u[:, 2] - .20)); T = F(.42); fw = v * (.16 + .26 * u[:, 3]) * 3 * T * (np.cbrt(1 + a / T) - 1)
            P = P0 + f * fw[:, None] + rt * out[:, None]; P[:, 2] += rise; gain = np.clip(xi / 1.2, 0, 1); X = P0 + rt * (out * .6)[:, None]; X = X + f * (fw * .25)[:, None]; X[:, 2] += rise * .55; P = P + eddies(X.astype(F), t, a, gain) * np.array([1, 1, .72], F) + J * (.012 + .055 * np.sqrt(a))[:, None]; z0 = P0[:, 2] - .02; P[:, 2] = z0 + np.abs(P[:, 2] - z0); PP.append(P); WW.append(w * np.clip(a / .03, 0, 1) * np.exp(-a / 1.1) * np.clip((MLIFE - a) / .6, 0, 1)); AA.append(a)
        if not PP: z = np.zeros((0, 3), F); return z, np.zeros(0, F), np.zeros(0, F)
        return np.concatenate(PP).astype(F), np.concatenate(WW).astype(F), np.concatenate(AA).astype(F)
