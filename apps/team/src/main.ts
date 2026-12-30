import gsap from "gsap";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import type { Film, Race, Shot, Tier } from "./film/film";
import { BEAT, DETAILS, DOOR, FLOORS, KEYS, LINES, REST, START, STRIKES, type Pose } from "./film/keys";
import { CREST, MARK } from "./mark";
import { fillPage } from "./page";
import { Sound } from "./sound";
import { rises } from "./type";
import "./style.css";

const $ = <T extends Element = HTMLElement>(q: string): T => {
  const e = document.querySelector<T>(q);
  if (!e) throw new Error(`missing ${q}`);
  return e;
};
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ramp = (x: number, a: number, b: number) => clamp((x - a) / (b - a));
const soft = (x: number) => x * x * (3 - 2 * x);
const base = import.meta.env.BASE_URL;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const phone = matchMedia("(hover: none)").matches || innerWidth < 760;
const sound = new Sound(base);

// ---- where each scene sits on the page ----
interface Span { name: string; el: HTMLElement; top: number; height: number }
const spans: Span[] = [...document.querySelectorAll<HTMLElement>("[data-scene]")].map((el) => ({
  name: el.dataset.scene ?? "", el, top: 0, height: 1,
}));
const words = [...document.querySelectorAll<HTMLElement>("[data-show]")].map((el) => {
  const [from, to] = (el.dataset.show ?? "0 1").split(" ").map(Number);
  return { el, on: false, scene: el.closest<HTMLElement>("[data-scene]")?.dataset.scene ?? "", from, to };
});
const pageEl = $(".page");
let pageTop = 0;
let pageEnd = 0;

// ---- the camera path: one smooth curve through every pose, which never overshoots a hold ----
const CHANNELS = 12;
const toRow = (p: Pose): number[] => [...p.p, ...p.t, p.fov, p.shift, p.studio, p.lamp, p.near, p.blur];
let held = { ...START };
const rows = KEYS.map((k) => toRow((held = { ...held, ...k.pose })));
let at: number[] = [];
let slopes: number[][] = [];

function measure(): void {
  const y = scrollY;
  for (const s of spans) {
    const r = s.el.getBoundingClientRect();
    s.top = r.top + y;
    s.height = r.height;
  }
  const r = pageEl.getBoundingClientRect();
  pageTop = r.top + y;
  pageEnd = r.bottom + y;
  at = KEYS.map((k) => {
    const s = spans.find((s) => s.name === k.scene);
    return s ? s.top + k.at * s.height : 0;
  });
  for (let i = 1; i < at.length; i++) at[i] = Math.max(at[i], at[i - 1] + 1);
  const n = rows.length;
  slopes = rows.map(() => new Array<number>(CHANNELS).fill(0));
  for (let c = 0; c < rows[0].length; c++) {
    const d = (i: number) => (rows[i + 1][c] - rows[i][c]) / (at[i + 1] - at[i]);
    for (let i = 1; i < n - 1; i++) {
      const a = d(i - 1);
      const b = d(i);
      slopes[i][c] = a * b <= 0 ? 0 : (2 * a * b) / (a + b);
    }
  }
}

function poseAt(y: number): Pose {
  let i = 0;
  while (i < at.length - 2 && y > at[i + 1]) i++;
  const h = at[i + 1] - at[i];
  const t = clamp((y - at[i]) / h);
  const v = rows[i].map((a, c) => {
    const t2 = t * t;
    const t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * a + (t3 - 2 * t2 + t) * h * slopes[i][c] + (3 * t2 - 2 * t3) * rows[i + 1][c] + (t3 - t2) * h * slopes[i + 1][c];
  });
  return { p: [v[0], v[1], v[2]], t: [v[3], v[4], v[5]], fov: v[6], shift: v[7], studio: v[8], lamp: v[9], near: v[10], blur: v[11] };
}

const progress = (name: string, y: number) => {
  const s = spans.find((s) => s.name === name);
  return s ? (y - s.top) / s.height : 0;
};

const lerpAt = (x: number, xs: number[], ys: number[]) => {
  if (x <= xs[0]) return ys[0];
  for (let i = 1; i < xs.length; i++)
    if (x <= xs[i]) return ys[i - 1] + ((ys[i] - ys[i - 1]) * (x - xs[i - 1])) / (xs[i] - xs[i - 1]);
  return ys[ys.length - 1];
};

const READY = REST * BEAT;
const between = (a: number, b: number, t: number) => a + (b - a) * t;

type P3 = [number, number, number];
const along = ([a, b, c]: readonly [P3, P3, P3], t: number) => a.map((x, i) => (1 - t) ** 2 * x + 2 * t * (1 - t) * (2 * b[i] - (x + c[i]) / 2) + t * t * c[i]) as P3;
/** A camera that is already moving when we cut to it, and still moving when we leave. */
const glide = (t: number) => 0.55 * t + 0.45 * soft(t);

/** The first seconds, told in time and not in scroll. */
function opening(seconds: number): Partial<Shot> {
  const t = seconds / BEAT;
  const none = { slit: null, leak: 0, sweep: null, flash: 0, crowd: 0, garage: false, inside: false, door: 0, sun: 0, roll: 0, start: 0, black: 0 };
  // Every shot comes out of black for a sixth of a beat, so a cut never flashes.
  const cut = (from: number, to: number) => 1 - ramp(t, from, from + 0.16) * (1 - ramp(t, to - 0.1, to));
  if (t < LINES.to) {
    const k = ramp(t, 0, LINES.to);
    return {
      ...none,
      pose: { ...START, p: [between(6.6, 5.2, soft(k)), 0.52, 0], t: [1.7, between(0.8, 0.72, k), 0], fov: 36, studio: 0, near: 0, blur: 0.5 },
      garage: true, inside: true, leak: soft(ramp(t, LINES.from, 2.6)), black: cut(0.3, LINES.to), roll: 60,
    };
  }
  const shot = DETAILS.find((d) => t < d.to);
  if (shot) {
    const k = ramp(t, shot.from, shot.to);
    const { light } = shot;
    return {
      ...none,
      pose: { ...START, p: along(shot.eye, glide(k)), t: along(shot.look, glide(k)), fov: between(shot.fov[0], shot.fov[1], k), studio: 0.006, near: shot.near, blur: shot.blur },
      slit: { at: along(light.at, soft(k)), to: light.to, up: light.up, size: light.size, power: light.power * soft(ramp(k, 0, 0.35)), edge: light.edge },
      black: cut(shot.from, shot.to),
    };
  }
  if (t < DOOR.crest) {
    // Behind the car. The door sinks, and cold light comes in over the top of a black shape.
    const k = ramp(t, DOOR.bang, DOOR.crest);
    return {
      ...none,
      pose: { ...START, p: [between(9.3, 8.6, glide(k)), between(0.42, 0.55, k), 0], t: [5.6, between(0.62, 0.68, k), 0], fov: 26, studio: 0, near: 0.4, blur: 0.8 },
      garage: true, inside: true, door: 0.34 * soft(ramp(t, DOOR.bang + 0.25, DOOR.crest + 0.3)), sun: 1, leak: 1 - ramp(t, DOOR.bang, DOOR.bang + 1.5),
      roll: 5.8, black: cut(DOOR.bang, DOOR.crest),
    };
  }
  if (t < DOOR.arena) {
    // The light runs along the flank, reaches the crest, and the crest answers.
    const k = ramp(t, DOOR.crest, DOOR.arena);
    const run = ramp(t, DOOR.crest, DOOR.flash);
    const after = t - DOOR.flash;
    return {
      ...none,
      pose: { ...START, p: along([[-0.5, 0.33, 1.32], [-0.2, 0.31, 1.28], [0.08, 0.3, 1.16]], glide(k)), t: along([[0.05, 0.28, 0.2], [0.2, 0.26, 0.2], [0.29, 0.25, 0.2]], glide(k)), fov: 25, studio: 0.012, near: 0, blur: 1.2 },
      slit: { at: [between(-1.9, 0.5, run ** 1.6) + 0.5 * Math.max(0, after), 0.95, 1.5], to: [between(-1.4, 0.35, run ** 1.6), 0.25, 0.1], up: [0, 1, 0], size: [0.7, 0.5], power: 14, edge: 5 },
      sweep: between(-1.6, 0.5, run ** 1.6) + Math.max(0, after) * 0.35,
      flash: after < 0 ? ramp(after, -0.12, 0) ** 2 : Math.exp(-after * 1.9),
      black: cut(DOOR.crest, DOOR.arena),
    };
  }
  // Outside. Low and close, off to one side; then back and up, until the house is there and the car is the crest.
  const back = soft(ramp(t, DOOR.arena, REST - 0.5));
  const eye = along([[-3.7, 0.2, 0.85], [-5.6, 0.24, 0.5], START.p as P3], back);
  return {
    ...none,
    pose: { ...START, p: eye, t: [between(0.9, START.t[0], back), between(0.56, START.t[1], back), 0], fov: between(33, START.fov, back), near: between(1.2, START.near, back), blur: between(1, START.blur, back) },
    garage: true,
    door: 1,
    sun: between(0.5, 1, ramp(t, DOOR.arena, 32)) * between(1, 0.6, soft(ramp(t, 36, REST))),
    // It creeps out of the black, and slows down all the way.
    roll: 6.4 * (1 - ramp(t, DOOR.arena - 1, REST - 1.5) ** 1.15) ** 1.6,
    start: STRIKES.reduce((sum, at) => sum + ramp(t, at, at + 0.09), 0),
    crowd: soft(ramp(t, DOOR.arena, DOOR.arena + 2.5)),
    black: 1 - ramp(t, DOOR.arena, DOOR.arena + 0.16),
  };
}

/** What the film shows at a place in the page. Only the opening knows about time; the rest also runs backwards. */
function shotAt(y: number, race: Race, live: number | null, since = 99): Shot & { clock: number; frozen: boolean } {
  const p = (n: string) => progress(n, y);
  const h = p("hero"), i = p("fire"), a = p("apart"), w = p("wind"), l = p("run"), g = p("wings");
  // The page is a stretch of time: it starts with the cartridge, stands still while the car is taken
  // apart, and is over at the finish line.
  const part = 0.1 * ramp(i, 0.26, 0.98) + 0.3 * ramp(w, 0.04, 1) + 0.6 * ramp(l, 0.0, 0.75);
  const clock = live ?? part * race.time_s;
  const v = lerpAt(clock, race.t, race.v) / race.peak_m_s;
  const running = clock > 0 && clock < race.time_s;
  const frozen = a > 0 && w < 0;
  // The floor: find the change we are in, or the last one that is over.
  let floor = 1, next = 1, wipe = 0;
  for (const f of FLOORS) {
    const s = spans.find((s) => s.name === f.scene);
    if (!s) continue;
    const t = (y - (s.top + f.at * s.height)) / (innerHeight * 0.42) + 0.5;
    if (t >= 1) floor = next = f.dark;
    else if (t > 0) (next = f.dark), (wipe = soft(t));
  }
  const last = y > pageTop;
  const first = opening(h < 0.6 ? since : 99);
  const opens = h < 0.42;
  // The end is the first picture again. One beat of the wings, and its wind puts the lamps out.
  const beat = Math.sin(Math.PI * soft(ramp(g, 0.33, 0.46)));
  const ending = l > 0.79 && !last;
  // At the partners, a hand puts the car down and lets go of it.
  const q = ramp(p("partners"), -0.2, 0.42);
  const put = 1 - soft(ramp(q, 0, 0.62));
  const leave = ramp(q, 0.76, 1);
  return {
    pose: poseAt(y),
    slit: null,
    leak: 0,
    sweep: null,
    flash: 0,
    crowd: h < 0.42 ? 1 : ending ? ramp(l, 0.82, 0.97) * (1 - ramp(g, 0.37, 0.445)) : 0,
    garage: (h < 0.6 && h <= 0.42) || (l > 0.79 && g < 0.47 && !last),
    inside: false,
    door: 1,
    sun: ending ? 0.6 * ramp(l, 0.84, 0.95) * (1 - ramp(g, 0.385, 0.445)) : 0.6,
    roll: 0,
    lampX: 0,
    lampY: 0,
    power: 1,
    alone: last ? 0.25 : l > 0.76 ? 0.75 : a > 0.5 && w < 0 ? 0 : 0.5,
    scan: a > 0 && a < 0.2 ? -0.2 + 1.4 * ramp(a, 0.03, 0.15) : -1,
    start: h < 0.6 ? (h > 0.42 ? 0 : 5) : ending && g < 0.47 ? 5 * soft(ramp(l, 0.84, 0.95)) - 5 * ramp(g, 0.385, 0.445) : -1,
    held: last ? 1.1 * put ** 1.6 : 0,
    open: soft(ramp(q, 0.64, 0.76)),
    gone: last && q > 0 ? 6 * leave ** 3 : 99,
    pin: i > -0.4 && i < 0.6 ? soft(ramp(i, 0.02, 0.27)) * 1.0 - 1.4 * soft(ramp(i, 0.29, 0.36)) : 0,
    // Lights out; and at the line, nothing at all.
    black: Math.max(ramp(h, 0.42, 0.44) * (1 - ramp(i, -0.12, 0.05)), ramp(l, 0.752, 0.757) * (1 - ramp(l, 0.84, 0.95))),
    shake: running && l > 0 ? v * ramp(l, 0, 0.7) : 0,
    apart: soft(ramp(a, 0.15, 0.33)) * (1 - soft(ramp(a, 0.88, 0.99))),
    laid: soft(ramp(a, 0.5, 0.68)) * (1 - soft(ramp(a, 0.86, 0.96))),
    air: last ? 0 : Math.max(ramp(w, 0.02, 0.18) * (1 - ramp(l, -0.03, 0.0)), ramp(g, -0.02, 0.1)),
    wing: last ? 0 : ramp(g, 0.04, 0.31),
    beat: last ? 0 : beat * 0.85,
    touch: w > 0.05 && l < 0 ? 1 : 0,
    track: l > 0 && l < 0.79 ? 1 : 0,
    distance: lerpAt(clock, race.t, race.x) * 10,
    speed: running && !frozen ? v : 0,
    charge: 0,
    burst: live !== null ? (l > 0 ? live * 3 : 0) : a < 0.5 ? ramp(i, 0.27, 1) * 1.9 : 0,
    lift: 0,
    decal: last ? 1 : 0,
    floor, next, wipe,
    leanX: 0,
    leanY: 0,
    clock,
    frozen,
    ...(opens && since < READY ? first : {}),
  };
}

/** `up` is the same for an upright phone, where the whole floor is turned. The parts that get their name on the floor, and which side of them it stands on (in part heights). */
const TAGS: { part: string; name: string; dx: number; dy: number; up: [number, number] }[] = [
  { part: "nose", name: "Nose", dx: 0, dy: 0.34, up: [0, 0.25] }, { part: "body", name: "Body", dx: 0, dy: 0.34, up: [0, 0.86] },
  { part: "rearwing", name: "Rear wing", dx: 0, dy: 0.34, up: [0, 0.14] }, { part: "halo", name: "Halo", dx: 0, dy: 0.2, up: [0, -0.325] },
  { part: "wheel_front_right", name: "Wheels", dx: -0.19, dy: 0.2, up: [0, 0.19] }, { part: "bearing_4", name: "Bearings", dx: 0.05, dy: 0.07, up: [0.02, 0.48] },
  { part: "ballast", name: "5.24 g of tungsten", dx: 0.0, dy: -0.12, up: [0, 0.15] },
];

async function start(): Promise<void> {
  for (const m of document.querySelectorAll(".mark")) m.innerHTML = MARK;
  for (const m of document.querySelectorAll(".crest")) m.innerHTML = CREST;
  fillPage(base);
  measure();
  const gate = $("#gate");
  let shown = 0;
  let real = 0;
  const tick = setInterval(() => {
    shown = Math.min(real, shown + Math.max(1, (real - shown) * 0.2));
    gate.style.setProperty("--done", String(shown / 100));
  }, 30);
  const open = () => {
    clearInterval(tick);
    document.body.classList.add("ready");
    document.body.classList.remove("loading");
    dispatchEvent(new Event("film-ready"));
  };

  let film: Film;
  let race: Race;
  try {
    const { Film } = await import("./film/film");
    const tier = (new URLSearchParams(location.search).get("tier") as Tier | null) ?? (phone ? "low" : "high");
    ({ film, race } = await Film.open($<HTMLCanvasElement>("#film"), base, tier, (part) => (real = part * 100)));
  } catch (error) {
    console.warn("3D is not available here, showing pictures instead", error);
    flat();
    open();
    return;
  }
  run(film, race);
  await new Promise((r) => setTimeout(r, 250));
  // Browsers keep quiet until someone presses something, and the opening is cut to music: so we ask, once.
  const query = new URLSearchParams(location.search);
  if (!calm && !["keep", "lit", "t", "at"].some((k) => query.has(k)) && !location.hash) {
    const choose = $("#choose");
    real = shown = 100;
    gate.style.setProperty("--done", "1");
    gate.setAttribute("aria-label", "Choose how to watch");
    void sound.fetch("run").catch(() => undefined);
    choose.hidden = false;
    $("#loud").focus({ preventScroll: true });
    const loud = await new Promise<boolean>((done) => {
      $("#loud").addEventListener("click", () => done(true), { once: true });
      $("#quiet").addEventListener("click", () => done(false), { once: true });
    });
    if (loud) {
      $("#sound").click();
      await sound.ready("run", 8000);
    }
  }
  open();
}

/** No 3D on this device: the same story with rendered pictures. */
function flat(): void {
  document.body.classList.add("flat");
  $("#film").hidden = true;
  const still = $<HTMLImageElement>("#still");
  still.hidden = false;
  const seen = new Set<string>();
  for (const w of words) if (!seen.has(w.scene)) (seen.add(w.scene), w.el.setAttribute("data-flat", ""));
  const pickStill = () => {
    measure();
    const now = spans.filter((s) => s.top <= scrollY + innerHeight / 2).at(-1)?.name ?? "hero";
    const file = ["hero", "fire", "apart", "wind", "run", "wings", "partners"].includes(now) ? now : "hero";
    const url = `${base}film/still-${file}.webp`;
    if (!still.src.endsWith(url)) still.src = url;
  };
  addEventListener("scroll", pickStill, { passive: true });
  pickStill();
}

function run(film: Film, race: Race): void {
  const type = rises(calm);
  const keep = new URLSearchParams(location.search).has("keep"); // hold full quality, for screenshots
  film.calm = calm || keep;
  let started = false;
  const query = new URLSearchParams(location.search);
  const fixed = query.get("t"); // ?t=2.5 holds the opening at that second, for checks
  let since = fixed ? Number(fixed) : calm || query.has("lit") ? 99 : 0; // seconds of the opening
  addEventListener("film-ready", () => {
    started = true;
    if (since < 1) sound.drop("run");
  });
  let before: ReturnType<typeof shotAt> | null = null;
  let wasRacing = false;
  /** The sound follows the same numbers as the picture, so it can never drift from it. */
  const score = (s: ReturnType<typeof shotAt>, y: number) => {
    if (!sound.on) return;
    const hush = s.charge;
    const dark = 1 - s.black;
    const P = (n: string) => progress(n, y);
    // One low note from the start to the finish; the melody only when the wings are there.
    sound.layer("ember", P("run") < 0 && (since > READY || P("hero") > 0.42) ? 0.8 * (0.35 + 0.65 * dark) : P("wings") > -0.1 && P("wings") < 0.1 ? 0.5 : 0);
    // The team's own track lands with the launch and is cut dead at the line.
    const racing = P("run") >= 0 && P("run") < 0.752;
    if (racing && !wasRacing) sound.drop("run");
    wasRacing = racing;
    // In the opening the track is heard through the closed door, and the door lets it out. At rest it waits outside.
    const at = since / BEAT;
    const early = P("hero") < 0.42 && !calm;
    // Muffled, but never so much that the small speaker of a phone has nothing left to play.
    const heard = at < DOOR.bang ? 850 + 30 * at : at < REST ? 1400 + 16600 * ramp(at, DOOR.bang + 0.5, DOOR.flash) ** 2 : between(18000, 3200, ramp(at, REST, REST + 6));
    const level = at < DOOR.bang ? 0.62 : at < REST ? 0.62 + 0.3 * ramp(at, DOOR.bang, DOOR.flash) : between(0.9, 0.5, ramp(at, REST, REST + 6));
    sound.layer("run", racing ? 0.85 : early ? level : 0, 1, early && !racing ? heard : 18000);
    sound.layer("wings", P("wings") > 0.05 && y < pageTop + innerHeight ? ramp(P("wings"), 0.05, 0.32) : 0, 1, 1200 + 14000 * ramp(P("wings"), 0.06, 0.36));
    sound.layer("pad", s.frozen || (P("wind") > 0 && P("run") < 0) ? 0.5 : 0, 1, 1800 + s.apart * 8000);
    sound.layer("spark", 0.3 * s.apart * (1 - hush));
    sound.layer("pulse", P("wind") > 0.3 && P("run") < 0 ? 0.25 : 0);
    sound.layer("air", Math.max(s.air * 0.24, s.speed * 0.8, s.lift * 0.35), 0.8 + s.speed * 0.8, 1400 + s.speed * 9000 + s.air * 2200);
    sound.layer("roll", s.speed * 0.3, 0.7 + s.speed);
    const b = before;
    if (b) {
      if (b.held > 0.01 && s.held <= 0.01) sound.play("set0", 0.8, 0.8);
      if (Math.floor(s.start + 0.3) > Math.floor(b.start + 0.3)) (sound.play("hit", 0.35, 1.5, 0, 0.1), sound.play("latch0", 0.5, 0.6));
      if (b.black < 0.5 && s.black >= 0.5 && P("hero") < 1) sound.play("latch1", 1, 0.5);
      if (s.door > 0.002 && s.inside && b.door <= 0.002) (sound.play("hit", 0.9, 0.8), sound.play("close", 0.9, 0.6));
      if (s.flash >= 0.5 && b.flash < 0.5) (sound.play("hit", 0.8, 1.25), sound.play("pass", 0.4, 1.6));
      if (s.pin > 0.3 && b.pin <= 0.3) sound.play("metal0", 0.35, 0.7);
    }
    before = s;
    if (!b) return;
    const steps = (v: number) => Math.floor(v * 9);
    if (steps(s.apart) !== steps(b.apart) && s.apart > 0.02) {
      const k = steps(s.apart);
      sound.play(k % 3 === 0 ? "metal0" : k % 3 === 1 ? "latch0" : "latch1", 0.42, 0.85 + (k % 5) * 0.09, ((k * 7) % 5) / 2.5 - 0.8);
    }
    if (s.apart < 0.02 && b.apart >= 0.02) {
      sound.play("close", 1);
      sound.play("hit", 0.55);
    }
    if (s.laid > 0.02) {
      const k = Math.floor(s.laid * 8);
      if (k !== Math.floor(b.laid * 8)) sound.play(k % 2 ? "set0" : "latch1", 0.4, 0.9 + (k % 4) * 0.08, ((k * 3) % 5) / 2.5 - 1);
    }
    // Every lamp over the track (one every 13 units, GAP in film/lights.ts) is heard, and the finish is heard as silence.
    if (s.track > 0.3 && Math.floor(s.distance / 13 + 0.5) !== Math.floor(b.distance / 13 + 0.5)) sound.lamp(s.speed);
    if (s.clock >= race.time_s && b.clock < race.time_s) {
      sound.play("hit", 0.9, 0.7);
      sound.hush();
    }
    if (s.beat > 0.5 && b.beat <= 0.5) sound.play("pass", 0.5, 0.55, 0, 1);
    if (s.clock > 0 && b.clock === 0) {
      sound.play("burst", 1.4);
      sound.play("hit", 0.9);
      sound.play("pass", 0.75, 1, 0, 1);
    }
    void y;
  };
  const lenis = calm ? null : new Lenis({ lerp: 0.12, wheelMultiplier: 0.9, anchors: true });
  let mouseX = 0.5, mouseY = 0.5, leanX = 0, leanY = 0, film_y = scrollY, film_v = 0;

  // The big moments run on by themselves, slowly, once someone has scrolled into them. Any touch of the
  // wheel, a key or a finger takes over at once.
  const SELF: { scene: string; from: number; to: number; pace: number }[] = [
    { scene: "hero", from: 0.43, to: 1, pace: 0.42 },
    { scene: "fire", from: 0, to: 0.97, pace: 0.094 },
    { scene: "apart", from: 0.02, to: 0.15, pace: 0.025 },
    { scene: "wind", from: 0.05, to: 0.95, pace: 0.032 },
    { scene: "run", from: 0, to: 1, pace: 0.076 },
    { scene: "wings", from: 0, to: 0.62, pace: 0.043 },
  ];
  let handsOff = 0;
  let owed = 0;
  let pace = 0;
  const held = () => ((handsOff = performance.now()), (pace = 0));
  for (const kind of ["wheel", "touchstart", "touchmove", "keydown", "pointerdown"]) addEventListener(kind, held, { passive: true });
  const drive = (dt: number, y: number, now: number) => {
    if (calm || keep || live !== null || document.documentElement.classList.contains("menu")) return;
    const here = SELF.find((s) => {
      const p = progress(s.scene, y);
      return p >= s.from && p < s.to;
    });
    const want = here && now - handsOff > 900 ? here.pace * (spans.find((s) => s.name === here.scene)?.height ?? 0) : 0;
    pace += (want - pace) * (1 - Math.exp(-dt * 1.6));
    if (pace < 4 || !want) return void (owed = 0);
    owed += pace * dt;
    if (owed < 1) return;
    const by = Math.floor(owed);
    owed -= by;
    if (lenis) lenis.scrollTo(scrollY + by, { immediate: true, force: true });
    else scrollBy(0, by);
  };
  const point = (e: PointerEvent) => {
    mouseX = e.clientX / innerWidth;
    mouseY = e.clientY / innerHeight;
    film.aim(mouseX, mouseY);
  };
  addEventListener("pointermove", point, { passive: true });
  addEventListener("pointerdown", point, { passive: true });
  addEventListener("touchmove", (e) => {
    mouseX = e.touches[0].clientX / innerWidth;
    mouseY = e.touches[0].clientY / innerHeight;
    film.aim(mouseX, mouseY);
  }, { passive: true });

  let live: number | null = null; // seconds into a run at true speed
  let wait = 0;
  $("#real").addEventListener("click", () => ((live = 0), (wait = 0.5), sound.play("latch0", 0.9)));
  let flying = -1;
  const fly = () => {
    if (flying < 0) {
      flying = 0;
      sound.play("rise", 0.5);
      setTimeout(() => sound.play("pass", 0.7, 0.8), 900);
    }
  };
  $("#fly").addEventListener("click", fly);
  let typed = "";
  addEventListener("keydown", (e) => {
    if (e.target instanceof HTMLInputElement) return;
    typed = (typed + e.key.toLowerCase()).slice(-6);
    if (typed === "garuda") fly();
  });

  const menu = $("#open");
  const toggle = (on: boolean) => {
    document.documentElement.classList.toggle("menu", on);
    menu.setAttribute("aria-expanded", String(on));
    menu.textContent = on ? "Close" : "Menu";
  };
  menu.addEventListener("click", () => toggle(menu.getAttribute("aria-expanded") === "false"));
  $("#menu").addEventListener("click", () => toggle(false));
  addEventListener("keydown", (e) => e.key === "Escape" && toggle(false));

  $("#skip").addEventListener("click", () => (since = READY));

  const button = $("#sound");
  button.addEventListener("click", () => {
    const on = sound.toggle();
    button.textContent = on ? "Sound on" : "Sound off";
    button.setAttribute("aria-pressed", String(on));
  });

  addEventListener("film-logo", (e) => film.sponsor((e as CustomEvent<HTMLCanvasElement | null>).detail));
  dispatchEvent(new Event("film-wants-logo"));

  const resize = () => {
    film.resize();
    measure();
  };
  addEventListener("resize", resize);
  new ResizeObserver(measure).observe(pageEl);
  resize();
  void document.fonts.ready.then(measure);

  const canvas = $("#film");
  const tags = TAGS.map((t) => {
    const e = document.createElement("span");
    e.textContent = t.name;
    $("#tags").append(e);
    return e;
  });
  let last = performance.now();
  let slow = 0, quick = 0, behind = "";
  // For checks: ?at=apart:.2 opens the film at one place.
  const jump = new URLSearchParams(location.search).get("at")?.split(":");
  if (jump) requestAnimationFrame(() => {
    const s = spans.find((s) => s.name === jump[0]);
    if (s) scrollTo(0, s.top + Number(jump[1] ?? 0) * s.height);
  });

  const frame = (now: number) => {
    requestAnimationFrame(frame);
    lenis?.raf(now);
    const raw = (now - last) / 1000;
    last = now;
    const dt = Math.min(raw, 0.05);
    const y = scrollY;

    for (const w of words) {
      const p = progress(w.scene, film_y);
      const on = started && (w.scene !== "hero" || since > READY - 0.2) && p >= w.from && p < w.to;
      if (on !== w.on) {
        w.on = on;
        w.el.classList.toggle("on", on);
        if (on) type.show(w.el);
      }
    }
      const covered = y >= pageTop && y + innerHeight <= pageEnd;
    canvas.style.visibility = covered ? "hidden" : "visible";

    if (live !== null) {
      if (wait > 0) wait -= raw;
      else live += raw;
      if (live > race.time_s + 1.4 || progress("run", y) > 0.76 || progress("run", y) < 0.01) live = null;
    }
    // The camera has weight: it follows the page like a heavy thing on a good spring, and never overshoots.
    if (Math.abs(y - film_y) > innerHeight * 2.5 || calm || keep) (film_y = y), (film_v = 0);
    else {
      const stiff = 9;
      const pull = (film_y - y + film_v / stiff) * stiff;
      const e = Math.exp(-stiff * dt);
      const from = film_y - y;
      film_y = y + (from + (film_v + stiff * from) * dt) * e;
      film_v = (film_v - stiff * (film_v + stiff * from) * dt) * e;
      void pull;
    }
    if (started && !fixed) {
      // With sound on, the music is the clock: every cut stays on its beat, however fast this computer is.
      const heard = since < READY && y <= 40 ? sound.time("run") : null;
      const free = since + Math.min(raw, 0.25) * (y > 40 && since < READY ? 5 : 1);
      since = heard !== null && Math.abs(heard - since) < 0.7 ? Math.max(since, heard) : free;
    }
    const shot = shotAt(film_y, race, live === null ? null : Math.min(live, race.time_s), since);
    drive(dt, y, now);
    if (covered) {
      if (sound.on) for (const l of ["pulse", "air", "roll"] as const) sound.layer(l, 0);
      return;
    }

    if (!calm && !phone) {
      leanX += (mouseX - 0.5 - leanX) * (1 - Math.exp(-dt * 3));
      leanY += (0.5 - mouseY - leanY) * (1 - Math.exp(-dt * 3));
    }
    shot.leanX = leanX;
    shot.leanY = leanY;
    if (flying >= 0) {
      flying += dt / 4.2;
      const up = Math.sin(Math.min(1, flying) * Math.PI);
      shot.lift = up * up * 1.1;
      shot.air = Math.max(shot.air, up * 0.0);
      if (flying >= 1) flying = -1;
    }
    // The page behind the picture has the floor's colour too, and all words over the picture its opposite.
    const dark = (shot.wipe > 0.5 ? shot.next : shot.floor) > 0.5;
    const ground = dark ? "#0b0a09" : "#ffffff";
    if (ground !== behind) {
      const root = document.documentElement;
      root.style.background = behind = ground;
      root.style.setProperty("--fg", dark ? "#f6f1e7" : "#0d0d0d");
    }
    document.body.classList.toggle("opening", since < READY - 0.6 && y < 40);
    document.body.classList.toggle("film", dark && y < pageTop - innerHeight * 0.6);
    film.render(shot, dt, now / 1000);

    score(shot, y);

    if (shot.laid > 0.5) {
      TAGS.forEach((t, i) => {
        const at = film.screen(t.part);
        const a = film.screen("body");
        const b = film.screen("bearing_4");
        const unit = Math.hypot(a.x - b.x, a.y - b.y) / 1.042; // a length on the floor, for the offsets
        const [dx, dy] = innerWidth < innerHeight ? t.up : [t.dx, t.dy];
        tags[i].style.transform = `translate3d(${(at.x + dx * unit).toFixed(1)}px,${(at.y + dy * unit).toFixed(1)}px,0) translateX(-50%)`;
      });
    }

    // Keep it smooth: give up a little sharpness after a second of slow frames, take it back later.
    if (raw < 0.25 && !keep) {
      slow = raw > 1 / 42 ? slow + 1 : Math.max(0, slow - 1);
      quick = raw < 1 / 55 ? quick + 1 : 0;
      if (slow > 40) (film.ease(0.85), (slow = 0));
      if (quick > 900) (film.ease(1.1), (quick = 0));
    }
  };
  requestAnimationFrame(frame);
  document.addEventListener("click", (e) => e.target instanceof Element && e.target.closest("a, button") && sound.play("tick", 0.6));
  if (keep) Object.assign(window, { film, race, shotAt, lerpAt, hold: (t: number) => (since = t) });
}

void start();
