import gsap from "gsap";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import type { Film, Race, Shot, Tier } from "./film/film";
import { FLOORS, KEYS, START, type Pose } from "./film/keys";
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

/** What the film shows at a place in the page. Nothing here remembers anything, so it runs backwards too. */
function shotAt(y: number, race: Race, live: number | null): Shot & { clock: number } {
  const p = (n: string) => progress(n, y);
  const h = p("hero"), i = p("fire"), a = p("apart"), w = p("wind"), l = p("run"), g = p("wings");
  // The page is a stretch of time: it starts with the cartridge, stands still while the car is taken
  // apart, and is over at the finish line.
  const part = 0.1 * ramp(i, 0.06, 0.95) + 0.3 * ramp(w, 0.04, 1) + 0.6 * ramp(l, 0.02, 0.72);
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
  return {
    pose: poseAt(y),
    lampX: 0,
    lampY: 0,
    power: 1,
    alone: a > 0 && !last ? 0 : last ? 0.25 : 1 - 0.55 * soft(ramp(h, 0.5, 1)),
    scan: a > 0 && a < 0.2 ? -0.2 + 1.4 * ramp(a, 0.07, 0.19) : -1,
    word: 1 - soft(ramp(h, 0.42, 0.78)),
    apart: soft(ramp(a, 0.17, 0.33)) * (1 - soft(ramp(a, 0.86, 0.99))),
    laid: soft(ramp(a, 0.42, 0.64)) * (1 - soft(ramp(a, 0.84, 0.95))),
    air: last ? 0 : Math.max(ramp(w, 0.08, 0.22) * (1 - ramp(l, 0.0, 0.1)), ramp(l, 0.86, 1)),
    wing: last ? 0 : ramp(g, 0.06, 0.46),
    beat: last ? 0 : Math.sin(Math.PI * soft(ramp(g, 0.47, 0.66))) * 0.85,
    touch: w > 0.1 && l < 0.05 ? 1 : 0,
    track: ramp(l, 0.0, 0.1) * (1 - ramp(l, 0.86, 0.97)),
    distance: lerpAt(clock, race.t, race.x) * 10,
    speed: running && !frozen ? v : 0,
    charge: 0,
    burst: live !== null ? (l > 0 ? live * 3 : 0) : a < 0.02 ? ramp(i, 0.06, 1) * 1.9 : 0,
    lift: 0,
    decal: last ? 1 : 0,
    floor, next, wipe,
    leanX: 0,
    leanY: 0,
    clock,
  };
}

/** `up` is the same for an upright phone, where the whole floor is turned. The parts that get their name on the floor, and which side of them it stands on (in part heights). */
const TAGS: { part: string; name: string; dx: number; dy: number; up: [number, number] }[] = [
  { part: "nose", name: "Nose", dx: 0, dy: 0.34, up: [0, 0.25] }, { part: "body", name: "Body", dx: 0, dy: 0.34, up: [0, 0.86] },
  { part: "rearwing", name: "Rear wing", dx: 0, dy: 0.34, up: [0, 0.14] }, { part: "halo", name: "Halo", dx: 0, dy: 0.2, up: [0, -0.325] },
  { part: "wheel_front_right", name: "Wheels", dx: -0.19, dy: 0.2, up: [0, 0.19] }, { part: "bearing_4", name: "Bearings", dx: 0.05, dy: 0.07, up: [0.02, 0.48] },
  { part: "ballast", name: "5.24 g of tungsten", dx: 0.0, dy: -0.12, up: [0, 0.15] },
];

/** Every digit stands in a cell of its own, so a running number never shakes. */
function digits(el: HTMLElement, text: string): void {
  while (el.children.length < text.length) el.append(document.createElement("i"));
  [...text].forEach((c, i) => {
    const e = el.children[i] as HTMLElement;
    if (e.textContent !== c) e.textContent = c;
    e.className = c === "." ? "dot" : "";
  });
}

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
  let started = false;
  const intro = { power: calm || new URLSearchParams(location.search).has("lit") ? 1 : 0 };
  addEventListener("film-ready", () => {
    gsap.to(intro, { power: 1, duration: 2.6, delay: 0.25, ease: "power2.inOut" });
    setTimeout(() => (started = true), calm ? 0 : 1100);
  });
  let before: ReturnType<typeof shotAt> | null = null;
  /** The sound follows the same numbers as the picture, so it can never drift from it. */
  const score = (s: ReturnType<typeof shotAt>, y: number) => {
    if (!sound.on) return;
    const hush = s.charge; // everything holds its breath before the launch
    sound.layer("pad", 0.55 * (1 - hush * 0.85), 1, 1800 + s.apart * 8000);
    sound.layer("spark", 0.3 * s.apart * (1 - hush));
    sound.layer("pulse", Math.max(s.air * 0.3, s.speed > 0 ? 0.6 : 0) * (1 - hush));
    sound.layer("air", Math.max(s.air * 0.24, s.speed * 0.8, s.lift * 0.35), 0.8 + s.speed * 0.8, 1400 + s.speed * 9000 + s.air * 2200);
    sound.layer("roll", s.speed * 0.3, 0.7 + s.speed);
    const b = before;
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
  const lenis = calm ? null : new Lenis({ lerp: 0.1, anchors: true });
  let mouseX = 0.5, mouseY = 0.5, leanX = 0, leanY = 0, lampX = -0.75, lampY = 0, touched = -1e9;
  const point = (e: PointerEvent) => {
    mouseX = e.clientX / innerWidth;
    mouseY = e.clientY / innerHeight;
    touched = performance.now();
    film.aim(mouseX, mouseY);
  };
  addEventListener("pointermove", point, { passive: true });
  addEventListener("pointerdown", point, { passive: true });
  addEventListener("touchmove", (e) => {
    mouseX = e.touches[0].clientX / innerWidth;
    mouseY = e.touches[0].clientY / innerHeight;
    touched = performance.now();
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

  const small = $("#small"), still = $("#frozen"), time = $("#time"), speed = $("#speed"), canvas = $("#film");
  const keep = new URLSearchParams(location.search).has("keep"); // hold full quality, for screenshots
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
      const p = progress(w.scene, y);
      const on = started && p >= w.from && p < w.to;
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
      if (live > race.time_s + 1.4 || progress("run", y) > 0.84 || progress("run", y) < 0.1) live = null;
    }
    const shot = shotAt(y, race, live === null ? null : Math.min(live, race.time_s));
    if (y < innerHeight * 2) shot.power = intro.power;
    // The visitor holds the lamp. Left alone, it makes a slow pass over the car by itself.
    const alone = now - touched > 2600;
    const wantX = calm ? -0.35 : alone ? Math.sin(now * 0.00042 - 0.9) * 0.95 : (mouseX - 0.5) * 2.2;
    const wantY = calm || alone ? 0 : (0.5 - mouseY) * 1.4;
    lampX += (wantX - lampX) * (1 - Math.exp(-dt * (alone ? 1.4 : 5)));
    lampY += (wantY - lampY) * (1 - Math.exp(-dt * 4));
    const held = 1 - ramp(progress("hero", y), 0.6, 1.1);
    shot.lampX = lampX * held;
    shot.lampY = lampY * held;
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
    small.parentElement?.classList.toggle("gone", y > pageTop - innerHeight * 0.9);
    digits(small, shot.clock.toFixed(3));
    still.classList.toggle("on", shot.floor === 0 && shot.next === 0);
    film.render(shot, dt, now / 1000);

    digits(time, shot.clock.toFixed(3));
    speed.textContent = String(Math.round(lerpAt(shot.clock, race.t, race.v) * 3.6));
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
  if (keep) Object.assign(window, { film, race, shotAt, lerpAt });
}

void start();
