import gsap from "gsap";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import type { Film, Race, Shot, Tier } from "./film/film";
import { KEYS, START, type Pose } from "./film/keys";
import { fillPage } from "./page";
import { Sound } from "./sound";
import { cursor } from "./cursor";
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
const CHANNELS = 26;
const toRow = (p: Pose): number[] => {
  const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  return [...p.p, ...p.t, p.fov, p.shift, p.studio, p.lamp, p.shadow, ...rgb(p.sky), ...rgb(p.floor), ...rgb(p.glow), p.lampX, p.lampY, p.beam, p.gloss];
};
const hex = (r: number, g: number, b: number) =>
  `#${[r, g, b].map((v) => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, "0")).join("")}`;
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
  return {
    p: [v[0], v[1], v[2]], t: [v[3], v[4], v[5]], fov: v[6], shift: v[7], studio: v[8], lamp: v[9], shadow: v[10],
    sky: hex(v[11], v[12], v[13]), floor: hex(v[14], v[15], v[16]), glow: hex(v[17], v[18], v[19]),
    lampX: v[20], lampY: v[21], beam: v[22], gloss: v[23],
  };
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
  const x = p("xray"), c = p("carve"), a = p("apart"), s = p("snap"), w = p("wind"), l = p("launch"), z = p("size"), e = p("end");
  const clock = live ?? ramp(l, 0.32, 0.8) * race.time_s;
  const v = lerpAt(clock, race.t, race.v) / race.peak_m_s;
  const running = clock > 0 && clock < race.time_s;
  const done = l > 0.8 && live === null;
  const near = CLOSE.reduce((best, k) => (Math.abs(a - k.at) < Math.abs(a - best.at) ? k : best));
  return {
    pose: poseAt(y),
    blur: soft(ramp(a, 0.28, 0.35)) * (1 - soft(ramp(a, 0.95, 1.0))),
    focus: near.part,
    window: x < 0.8 ? 1 : e > 0.2 ? soft(ramp(e, 0.2, 0.35)) : 0,
    flood: ramp(x, 0.3, 0.48) + ramp(x, 0.82, 1.02),
    word: x < 1 ? 1 - soft(ramp(x, 0.24, 0.38)) : e > 0 ? ramp(e, 0.1, 0.42) : 0,
    carve: x > 0.75 && c < 0.9 ? ramp(c, 0.12, 0.86) : null,
    apart: soft(ramp(a, 0.03, 0.2)) * (1 - ramp(s, 0.14, 0.5) ** 1.7),
    air: ramp(w, 0.02, 0.2) * (1 - ramp(w, 0.8, 0.92)),
    yaw: 0,
    track: ramp(w, 0.88, 1.02) * (done ? 1 - ramp(l, 0.86, 0.95) : 1),
    distance: lerpAt(clock, race.t, race.x) * 10,
    speed: running ? v : 0,
    charge: live === null ? ramp(l, 0.2, 0.31) * (l < 0.32 ? 1 : 0) : 0,
    desk: y < pageTop ? ramp(z, 0.16, 0.5) : 0,
    shake: running && !calm ? v * 0.5 : 0,
    flash: calm ? 0 : 0.75 * Math.max(0, 1 - Math.abs(l - 0.815) / 0.03) + 0.4 * Math.max(0, 1 - Math.abs(s - 0.51) / 0.025),
    lift: 0,
    decal: y > pageTop ? 1 : 0,
    leanX: 0,
    leanY: 0,
    clock,
  };
}

const CLOSE = [
  { at: 0.39, part: "nose" }, { at: 0.53, part: "wheel_front_left" }, { at: 0.665, part: "halo" },
  { at: 0.785, part: "ballast" }, { at: 0.915, part: "rearwing" },
];

const NAMES: [string, string][] = [
  ["nose", "Nose cone and front wing"], ["rearwing", "Rear wing"], ["halo", "Halo"], ["body", "Body"],
  ["ballast", "Tungsten weight"], ["wheel", "Wheel"], ["bearing", "Bearing with ceramic balls"], ["axle", "Steel axle"],
  ["tube", "Axle tube"], ["tether", "Track line guide"],
];

async function start(): Promise<void> {
  fillPage(base);
  measure();
  const gate = $("#gate");
  let shown = 0;
  let real = 0;
  const count = $("#count");
  const tick = setInterval(() => {
    shown = Math.min(real, shown + Math.max(1, (real - shown) * 0.2));
    count.textContent = String(Math.round(shown));
    gate.style.setProperty("--done", String(shown / 100));
  }, 30);
  const open = () => {
    clearInterval(tick);
    count.textContent = "100";
    document.body.classList.add("ready");
    document.body.classList.remove("loading");
    dispatchEvent(new Event("film-ready"));
  };
  void fetch(`${base}film/film.json`).then((r) => r.json()).then((d) => $("#outline").setAttribute("d", d.profile));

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
  film.window.wander = !calm;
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
  const pick = () => {
    measure();
    const now = spans.filter((s) => s.top <= scrollY + innerHeight / 2).at(-1)?.name ?? "xray";
    const file = ["apart", "snap"].includes(now) ? "2-take-apart" : now === "wind" ? "3-wind" : "1-xray";
    document.documentElement.style.setProperty("--head", file === "1-xray" ? "var(--ink)" : "#f7f4ec");
    const url = `${base}film/${file}.jpg`;
    if (!still.src.endsWith(url)) still.src = url;
  };
  addEventListener("scroll", pick, { passive: true });
  pick();
}

function run(film: Film, race: Race): void {
  const type = rises(calm);
  let started = false;
  const intro = { flood: calm ? 2 : 1 };
  addEventListener("film-ready", () => {
    gsap.to(intro, { flood: 2, duration: 2.1, delay: 0.35, ease: "power3.inOut" });
    setTimeout(() => (started = true), calm ? 0 : 1300);
  });
  let before: ReturnType<typeof shotAt> | null = null;
  /** The sound follows the same numbers as the picture, so it can never drift from it. */
  const score = (s: ReturnType<typeof shotAt>, y: number) => {
    if (!sound.on) return;
    const inside = Math.min(1, s.flood > 1 ? 2 - s.flood : s.flood);
    const carving = s.carve !== null && s.carve > 0.02 && s.carve < 0.98 ? 1 : 0;
    const hush = s.charge; // everything holds its breath before the launch
    sound.layer("pad", 0.62 * (1 - hush * 0.85), 1, inside > 0.02 ? 700 : 2600 + s.apart * 9000);
    sound.layer("spark", (0.34 * s.apart + 0.16 * s.word + 0.2 * s.desk) * (1 - hush));
    sound.layer("pulse", Math.max(carving * 0.34, s.air * 0.42, s.speed > 0 ? 0.75 : 0) * (1 - hush));
    sound.layer("cutter", carving * 0.2, 0.8 + (s.carve ?? 0) * 0.5, 3800);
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
    if (s.flood > 0 && b.flood === 0) sound.play("rise", 0.28, 1.5, 0, 2);
    if (carving && b.carve !== null && b.carve <= 0.02) sound.play("hit", 0.5);
    if (s.clock > 0 && b.clock === 0) {
      sound.play("burst", 1.4);
      sound.play("hit", 0.9);
      sound.play("pass", 0.75, 1, 0, 1);
    }
    if (s.desk > 0.62 && b.desk <= 0.62) sound.play("set0", 0.6);
    if (s.desk > 0.76 && b.desk <= 0.76) sound.play("metal1", 0.4, 0.7);
    if (s.desk > 0.9 && b.desk <= 0.9) sound.play("coin", 0.8);
    void y;
  };
  const lenis = calm ? null : new Lenis({ lerp: 0.1, anchors: true });
  let mouseX = 0.5, mouseY = 0.5, leanX = 0, leanY = 0;
  const point = (e: PointerEvent) => {
    mouseX = e.clientX / innerWidth;
    mouseY = e.clientY / innerHeight;
    film.window.move(mouseX, mouseY);
  };
  addEventListener("pointermove", point, { passive: true });
  addEventListener("pointerdown", point, { passive: true });
  addEventListener("touchmove", (e) => film.window.move(e.touches[0].clientX / innerWidth, e.touches[0].clientY / innerHeight), { passive: true });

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

  const time = $("#time"), speed = $("#speed"), picked = $("#picked"), canvas = $("#film");
  const beltEl = $("#belt");
  let belt = 0;
  const keep = new URLSearchParams(location.search).has("keep"); // hold full quality, for screenshots
  let last = performance.now();
  let slow = 0, quick = 0, tone = "", pickAt = 0;
  // For checks: ?at=apart:.2 opens the film at one place.
  const jump = new URLSearchParams(location.search).get("at")?.split(":");
  if (jump) requestAnimationFrame(() => {
    const s = spans.find((s) => s.name === jump[0]);
    if (s) scrollTo(0, s.top + Number(jump[1] ?? 0) * s.height);
  });

  const bands = [...document.querySelectorAll<HTMLElement>(".band, .reel, footer")];
  /** The photographs run sideways while the page runs down; each picture lags a little inside its frame. */
  const reel = $(".reel");
  const track = $(".photo-strip");
  const shots = [...track.querySelectorAll<HTMLElement>("img")];
  let slid = 0;
  const strip = (y: number) => {
    const top = pageTop + reel.offsetTop;
    if (calm || y < top - innerHeight || y > top + reel.offsetHeight) return;
    const p = clamp((y - top) / (reel.offsetHeight - innerHeight));
    slid += (p - slid) * 0.14;
    track.style.transform = `translate3d(${-slid * (track.scrollWidth - innerWidth)}px,0,0) skewX(${clamp((lenis?.velocity ?? 0) * -0.05, -3, 3)}deg)`;
    shots.forEach((img, i) => (img.style.transform = `translate3d(${(slid * (shots.length - 1) - i) * -5}%,0,0)`));
  };
  /** The menu's colour follows whatever is under it. */
  const headAt = (sky: string) => {
    const under = bands.find((b) => {
      const r = b.getBoundingClientRect();
      return r.top < 40 && r.bottom > 40;
    });
    const light = under ? under.matches(".orange, footer") || under.id === "failed" : parseInt(sky.slice(1, 3), 16) > 150;
    return light ? "var(--ink)" : "#f7f4ec";
  };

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
    const inPage = y > pageTop - 60 && y < pageEnd - 60;
    const covered = y >= pageTop && y + innerHeight <= pageEnd;
    canvas.style.visibility = covered ? "hidden" : "visible";

    if (live !== null) {
      if (wait > 0) wait -= raw;
      else live += raw;
      if (live > race.time_s + 1.4 || progress("launch", y) > 0.93 || progress("launch", y) < 0.2) live = null;
    }
    const shot = shotAt(y, race, live === null ? null : Math.min(live, race.time_s));
    if (live !== null && wait > 0) shot.charge = 1;
    if (intro.flood < 2 && y < innerHeight) (shot.flood = intro.flood), (shot.window = 0);
    const head = headAt(shot.pose.sky);
    if (head !== tone) document.documentElement.style.setProperty("--head", (tone = head));
    belt = (belt + dt * (0.9 + Math.min(Math.abs(lenis?.velocity ?? 0) * 0.12, 9))) % 25;
    if (inPage && !calm) beltEl.style.transform = `translate3d(${-belt}%,0,0)`;
    if (covered) {
      if (sound.on) for (const l of ["pulse", "cutter", "air", "roll"] as const) sound.layer(l, 0);
      strip(y);
      return;
    }
    strip(y);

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
    film.render(shot, dt, now / 1000);

    time.textContent = shot.clock.toFixed(3);
    speed.textContent = String(Math.round(lerpAt(shot.clock, race.t, race.v) * 3.6));
    score(shot, y);

    const a = progress("apart", y);
    if (a > 0.17 && a < 0.27 && now - pickAt > 120) {
      pickAt = now;
      const hit = film.pick(mouseX * innerWidth, mouseY * innerHeight);
      const text = NAMES.find(([k]) => hit?.startsWith(k))?.[1] ?? "Point at a part";
      if (picked.textContent !== text) picked.textContent = text;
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
  if (!calm && !phone) cursor();
  document.addEventListener("click", (e) => e.target instanceof Element && e.target.closest("a, button") && sound.play("tick", 0.6));
  if (keep) Object.assign(window, { film, race, shotAt, lerpAt });
}

void start();
