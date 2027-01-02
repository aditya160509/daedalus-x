/** One run over 20 metres. Method: E. Tatsis, "PiSim", IJIRE 7(6), 2026 (CC BY 4.0). `gas.json` is made by `gas.py`. Own code. */
export interface Gas { gas: number[]; flow: number[]; push: number[]; vapour: number[] }
export interface Car { drag: number; turning: number; mass: number; grade: number }
export interface Run { time: number; t: Float32Array; v: Float32Array; push: Float32Array; drag: Float32Array; top: number; topAt: number; end: number; dry: number }
/** The example car of the paper: newtons at 20 m/s, grams, grams without cartridge, per cent. */
export const EXAMPLE: Car = { drag: 0.985, turning: 5.65, mass: 49.26, grade: 2.25 };
const FULL = 29.589, L = 20, N = 401;

export function race(table: Gas, car: Car): Run {
  const { gas, flow, push, vapour } = table, first = gas[0], step = gas[1] - gas[0], all = gas[gas.length - 1];
  const read = (list: number[], g: number) => {
    const q = (g - first) / step;
    if (q <= 0) return list === vapour ? 1 : list[0] * Math.max(0, g / first);
    const i = Math.min(list.length - 2, q | 0);
    return list[i] + (list[i + 1] - list[i]) * (q - i);
  };
  const whole = car.mass + FULL, rolls = whole * 1e-3 * 9.81 * Math.sin(Math.atan(car.grade / 100)), dt = 2e-4;
  const air = (v: number) => car.drag * (v / 20) ** 2;
  const faster = (v: number, g: number) => (read(push, g) - air(v) - rolls) / ((whole - all + g + car.turning) * 1e-3);
  const out: Run = { time: 0, t: new Float32Array(N), v: new Float32Array(N), push: new Float32Array(N), drag: new Float32Array(N), top: 0, topAt: 0, end: 0, dry: 0 };
  let x = 0, v = 0, g = all, t = 0, k = 1;
  out.push[0] = read(push, g);
  while (x < L) {
    const a = faster(v, g), half = g - read(flow, g) * dt / 2, b = faster(v + a * dt / 2, half);
    const was = x, before = v;
    x += dt * (v + a * dt / 2); v += b * dt; g -= read(flow, half) * dt;
    if (v > out.top) { out.top = v; out.topAt = x; }
    if (!out.dry && read(vapour, g) >= 0.999) out.dry = x;
    while (k < N && x >= (k * L) / (N - 1)) {
      const u = ((k * L) / (N - 1) - was) / (x - was);
      out.t[k] = t + u * dt; out.v[k] = before + (v - before) * u; out.push[k] = read(push, g); out.drag[k] = air(out.v[k]); k++;
    }
    t += dt;
  }
  out.time = out.t[N - 1]; out.end = out.v[N - 1];
  return out;
}
/** Value of a list over the 20 metres at `x` metres. */
export const along = (list: Float32Array, x: number) => {
  const q = Math.min(Math.max(x, 0), L) / L * (N - 1), i = Math.min(N - 2, q | 0);
  return list[i] + (list[i + 1] - list[i]) * (q - i);
};
/** How far the car has come after `t` seconds. */
export const where = (run: Run, t: number) => {
  let lo = 0, hi = N - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (run.t[m] <= t) lo = m; else hi = m; }
  return Math.min(L, (lo + Math.min(1, (t - run.t[lo]) / (run.t[hi] - run.t[lo]))) * L / (N - 1));
};
