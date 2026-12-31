import Lenis from "lenis";
import "lenis/dist/lenis.css";
import films from "../content/films.json";
import parts_ from "../content/parts.json";
import race from "../public/film/film.json";
import type { Drawings } from "./draw";
import { CREST, MARK } from "./mark";
import { FEATHER, fillPage } from "./page";
import { plate } from "./plate";
import { rises } from "./type";
import { LINES, Writer } from "./writer";
import "./style.css";

/*
 * First the entrance: a feather falls and writes. Where it touches the ground the film begins, one film of 80 seconds
 * without a stop. After it the site, at the pace of the visitor: a machine that shows what STEM Racing is, the car as a
 * drawing, a hand that puts it on the desk, the team.
 * Films and writing run by themselves, also for who asked for less motion: they are what one came for, and Skip is always there. Whoever scrolls on or presses Skip is at the next part at once. Nothing asks.
 * The order and why: docs/team-site/SITE-FILM.md, section 1.
 */

const $ = <T extends Element = HTMLElement>(q: string): T => {
  const e = document.querySelector<T>(q);
  if (!e) throw new Error(`missing ${q}`);
  return e;
};
const base = import.meta.env.BASE_URL;
const BEAT = 60 / 87.4; // seconds: the beat of the song, of the heart, of the lamps
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const saving = Boolean((navigator as { connection?: { saveData?: boolean } }).connection?.saveData);
const body = document.body;
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const soft = (x: number) => { const u = clamp(x); return u * u * (3 - 2 * u); };

for (const m of document.querySelectorAll(".mark")) m.innerHTML = MARK;
for (const m of document.querySelectorAll(".crest")) m.innerHTML = CREST;
$(".quill").innerHTML = FEATHER;
fillPage(base, false);
rises(calm);
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

const lenis = new Lenis({ lerp: 0.12, anchors: { duration: 1.1 } });

// ---- the parts of the show ----
interface Part { kind: string; film: string; el: HTMLElement; top: number; height: number }
const show = $(".show");
if (films.entry) $("[data-part=write]").remove(); // the feather is part of the film then
const parts: Part[] = [...document.querySelectorAll<HTMLElement>(".part")].map((el) => ({ kind: el.dataset.part ?? "", film: el.dataset.name ?? "", el, top: 0, height: 1 }));
const after = (p: Part) => parts[parts.indexOf(p) + 1];
let here: Part | null = null;
let vh = innerHeight;
let vw = innerWidth;

// ---- sound: everything starts at once, and the first touch anywhere switches it on (no browser allows it earlier) ----
let loud = false;
let context: AudioContext | undefined;
let nib: GainNode | undefined;
const soundButton = $<HTMLButtonElement>("#sound");
const videos = new Map([...document.querySelectorAll<HTMLVideoElement>("video[data-film]")].map((v) => [v.dataset.film ?? "", v]));
const video = (name: string) => videos.get(name) as HTMLVideoElement;
function hear(on: boolean): void {
  loud = on;
  body.classList.toggle("loud", on);
  soundButton.textContent = on ? "Sound on" : "Sound off";
  soundButton.setAttribute("aria-pressed", String(on));
  for (const v of videos.values()) v.muted = !on;
  if (on && !context) {
    context = new AudioContext(); // a pen on paper: noise, narrow, as loud as the hand is fast
    const noise = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
    const d = noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const from = context.createBufferSource();
    Object.assign(from, { buffer: noise, loop: true });
    const band = context.createBiquadFilter();
    Object.assign(band, { type: "bandpass" });
    band.frequency.value = 3400;
    band.Q.value = 0.8;
    nib = context.createGain();
    nib.gain.value = 0;
    from.connect(band).connect(nib).connect(context.destination);
    from.start();
  }
  void context?.resume();
}
const noise = (file: string, volume: number) => {
  const a = new Audio(`${base}sound/${file}.mp3`);
  a.preload = "none";
  return () => {
    if (!loud) return;
    const one = a.cloneNode() as HTMLAudioElement;
    one.volume = volume;
    void one.play().catch(() => undefined);
  };
};
const [heart, bang, ting] = [noise("heart", 0.7), noise("hit", 0.9), noise("ting", 0.5)];
let asked = false;
const first = (e: Event) => {
  if (asked || (e.target as Element | null)?.closest?.("#sound")) return;
  asked = true;
  hear(true);
};
for (const kind of ["pointerup", "keydown"]) addEventListener(kind, first, { passive: true });
soundButton.addEventListener("click", () => ((asked = true), hear(!loud)));

// ---- films ----
const skip = $<HTMLButtonElement>("#skip");
const again = $<HTMLButtonElement>("#play");
const need = innerWidth * Math.min(2, devicePixelRatio);
const sizes = [...films.sizes].sort((a, b) => a - b);
const size = saving ? sizes[0] : (sizes.find((s) => s >= need * 0.8) ?? sizes[sizes.length - 1]);
let playing = "";
function fetchFilm(name: string | undefined): void {
  if (!name || !videos.has(name)) return;
  const v = video(name);
  if (v.getAttribute("src")) return;
  v.preload = "auto";
  v.src = `${base}films/${name}-${size}.mp4`;
}
function picture(name: string, moving: boolean): void {
  for (const [n, v] of videos) v.classList.toggle("on", moving && n === name);
}
function stop(): void {
  if (playing) video(playing).pause();
  playing = "";
  body.classList.remove("playing");
}
function play(name: string, done: () => void): void {
  stop();
  const v = video(name);
  fetchFilm(name);
  playing = name;
  again.hidden = true;
  v.muted = !loud;
  v.currentTime = 0;
  const begin = () => playing === name && (picture(name, true), body.classList.add("playing"));
  if ("requestVideoFrameCallback" in v) v.requestVideoFrameCallback(begin);
  else (v as HTMLVideoElement).addEventListener("playing", begin, { once: true });
  v.onended = () => playing === name && (stop(), done());
  v.play().catch(() => {
    if (playing !== name) return;
    v.muted = true; // sound is not allowed yet: the film is more important
    v.play().catch(() => {
      playing = "";
      again.hidden = false; // a phone that saves its battery plays nothing by itself
      again.onclick = () => play(name, done);
    });
  });
}
/** Not the very edge of a part: a finger that trembles must not fall back into the part before. */
const inside = (p: Part) => p.top + vh * (p.kind === "film" || p.kind === "write" ? 0.25 : 0.1);
const go = (p: Part | undefined) => p && lenis.scrollTo(inside(p), { immediate: true, force: true });

// ---- the feather writes ----
const writer = (() => { try { return new Writer($<HTMLCanvasElement>("#gold")); } catch { return null; } })();
if (!films.entry) void writer?.load(base).catch(() => undefined);
const quill = $(".quill");
const BEGIN = 2.2; // it falls
const LONG = 4.4; // it writes
const LET = BEGIN + LONG + 0.7; // it is let go
const TOUCH = LET + 0.95; // it touches the ground, and there the film begins
let wrote = -1; // seconds since the writing began, or -1
let beats = 0;
$("#written").textContent = LINES.join(" ");
function write(now: number, dt: number): void {
  if (wrote < 0) return;
  const t = (wrote += dt);
  const u = clamp((t - BEGIN) / LONG);
  writer?.draw([{ now: u - 0.008 * Math.sin(u * 60), fade: 1 - soft((t - TOUCH + 0.15) / 0.2), seconds: LONG }], vw, vh, now);
  const pen = writer?.pen;
  let [x, y, turn, seen] = [0, 0, -52, 1];
  const start = writer?.start ?? { x: vw * 0.2, y: vh * 0.5 };
  if (t < BEGIN) { // it falls as feathers do, and the point comes down last
    const f = t / BEGIN;
    x = start.x + Math.sin(f * 7.5) * vw * 0.13 * (1 - f);
    y = -vh * 0.45 + (start.y + vh * 0.45) * (0.25 * f + 0.75 * f * f * (3 - 2 * f));
    turn = -52 + 62 * Math.sin(f * 7.5 + 1.1) * (1 - f);
  } else if (pen?.down) [x, y, turn] = [pen.x, pen.y, -54 + 5 * Math.sin(now * 5)];
  else if (writer) { // nobody holds it any more
    const f = clamp((t - LET) / (TOUCH - LET));
    x = writer.pen.x + vw * 0.05 * Math.sin(f * 2.4);
    y = writer.pen.y + (vh * 0.97 - writer.pen.y) * f * f;
    turn = -54 + 70 * f * Math.sin(f * 3);
    seen = 1 - soft((t - TOUCH) / 0.06);
  }
  quill.style.opacity = String(seen);
  quill.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${turn.toFixed(1)}deg)`;
  if (nib && context) nib.gain.setTargetAtTime(pen?.down ? 0.012 + 0.02 * Math.abs(Math.sin(now * 9) * Math.sin(now * 23)) : 0, context.currentTime, 0.03);
  if (t > 0.4 + beats * 2 * BEAT) (heart(), beats++);
  if (t >= TOUCH) (bang(), quiet(), here && go(after(here)));
}
function quiet(): void {
  wrote = -1;
  if (nib && context) nib.gain.setTargetAtTime(0, context.currentTime, 0.02);
  quill.style.opacity = "0";
  writer?.draw([], vw, vh, 0);
  body.classList.remove("playing");
}
// ---- the drawings ----
const drawing = $<HTMLCanvasElement>("#drawing");
let drawings: Drawings | undefined;
let asking: Promise<void> | undefined;
const fetchDrawings = () => (asking ??= import("./draw").then(async (m) => {
  drawings = await m.Drawings.load(drawing, base);
  drawings.size(vw, vh);
}).catch((e) => console.warn("no drawings", e)));
let gone = -1; // seconds since the drawn car started
const clock = $("#clock");
const dot = $("#dot");
const curve = $<SVGPathElement>("#curve path");
{
  const { t, v } = race.race;
  const top = Math.max(...v);
  curve.setAttribute("d", t.map((s, i) => `${i ? "L" : "M"}${((s / t[t.length - 1]) * 1000).toFixed(1)} ${(146 - (v[i] / top) * 138).toFixed(1)}`).join(""));
  curve.setAttribute("pathLength", "1");
}
function machine(p: number, now: number, dt: number): void {
  if (!drawings) return;
  const at = Math.min(4.96, (p / 0.925) * 4.96);
  if (p >= 0.925 && gone < 0) {
    gone = 0;
    bang();
    for (let i = 0; i < 1; i++) ting();
    hold(scrollY, 2300); // one second of race cannot be scrolled past by accident
  }
  if (p < 0.9 && gone >= 0) gone = -1;
  if (gone >= 0) gone += dt;
  const long = race.race.time_s, t = clamp(gone / long);
  body.classList.toggle("racing", gone >= 0);
  if (gone >= 0) {
    const i = Math.max(0, race.race.t.findIndex((s) => s >= Math.min(gone, race.race.t[race.race.t.length - 1])));
    dot.style.right = `${(race.race.x[i] / 20) * 100}%`; // it leaves to the left, as the drawn car does
    curve.style.strokeDashoffset = String(1 - t);
    clock.textContent = `${Math.min(gone, long).toFixed(2)} s`;
  }
  drawing.style.opacity = String(soft(p * 60));
  drawings.drawMachine(at, gone, now);
}

// ---- the car as a drawing ----
const pull = $<HTMLInputElement>("#pull");
const airButton = $<HTMLButtonElement>("#air");
const info = parts_ as Record<string, { name: string; text: string }>;
pull.addEventListener("input", () => drawings && (drawings.apart.goal = Number(pull.value)));
airButton.addEventListener("click", () => {
  if (!drawings) return;
  airButton.setAttribute("aria-pressed", String((drawings.apart.windy = !drawings.apart.windy)));
});
{
  let from: { x: number; y: number; far: number } | null = null;
  drawing.addEventListener("pointerdown", (e) => ((from = { x: e.clientX, y: e.clientY, far: 0 }), drawing.setPointerCapture(e.pointerId)));
  drawing.addEventListener("pointermove", (e) => {
    if (!drawings) return;
    if (!from) { if (here?.kind === "apart") drawing.style.cursor = touchAt(e) ? "pointer" : "grab"; return; }
    const [dx, dy] = [e.clientX - from.x, e.clientY - from.y];
    from.far += Math.hypot(dx, dy);
    [from.x, from.y] = [e.clientX, e.clientY];
    if (here?.kind === "hand") {
      if (drawings.desk) drawings.desk.goal = clamp(drawings.desk.goal + dx * 0.007, -1.1, 1.1);
      return;
    }
    const m = here?.kind === "apart" ? drawings.apart : drawings.machine;
    m.yaw -= dx * 0.006;
    if (e.pointerType === "mouse" || here?.kind === "apart") m.pitch += dy * 0.004;
  });
  const touchAt = (e: PointerEvent) => drawings?.apart.touch((e.clientX / vw) * 2 - 1, 1 - (e.clientY / vh) * 2) ?? "";
  addEventListener("pointerup", (e) => {
    if (from && from.far < 6 && here?.kind === "apart" && drawings) {
      const kind = touchAt(e);
      drawings.apart.chosen = kind;
      $("#part").textContent = info[kind]?.name ?? "Take it apart yourself";
      $("#told").textContent = info[kind]?.text ?? "Turn it. Pull it open. Touch a part.";
      if (kind) ting();
    }
    from = null;
  });
}

// ---- the hand ----
const hand = $<HTMLCanvasElement>("#hand");
const pictures: HTMLImageElement[] = [];
let desking: Promise<void> | undefined;
/** The models of the film, live. Only where a browser cannot draw them, the pictures of the film. */
const fetchHand = () => (desking ??= fetchDrawings().then(async () => {
  if (!drawings) throw new Error("no drawings");
  const behind = $<HTMLImageElement>("#desk");
  behind.src = behind.dataset.src ?? "";
  await drawings.loadDesk(base, $<HTMLCanvasElement>("#plate"));
  body.classList.add("live");
}).catch((e) => {
  console.warn("the hand as pictures", e);
  for (let i = 0; i < films.hand; i++) {
    const im = new Image();
    im.decoding = "async";
    im.src = `${base}films/hand/${String(i).padStart(3, "0")}.webp`;
    pictures.push(im);
  }
}));
let shown = -1;
function bring(p: number): void {
  if (!pictures.length) return;
  const i = Math.round(clamp(p / 0.72) * (films.hand - 1));
  let im = pictures[i];
  for (let k = i; k >= 0 && !im?.complete; k--) im = pictures[k];
  if (i === shown || !im?.complete || !im.naturalWidth) return;
  shown = i;
  if (hand.width !== im.naturalWidth) [hand.width, hand.height] = [im.naturalWidth, im.naturalHeight];
  hand.getContext("2d")?.drawImage(im, 0, 0);
}

// ---- where the picture lies ----
const pic = $(".pic");
const lay = plate($<HTMLCanvasElement>("#plate"), $<HTMLInputElement>("#brand"), $<HTMLInputElement>("#file"), () => {
  if (!drawings?.desk) return;
  drawings.desk.name.needsUpdate = true;
  drawings.stale = true;
});
$("#logo").addEventListener("submit", (e) => e.preventDefault());
let wide = 1;
const where = { x: 0, y: 0, w: 1, h: 1 };
/** On an upright phone one sees the middle of the film, large. Where there is something to read, all of it. */
let near = 1;
function reading(dt: number): void {
  if (vw >= vh * 1.05 || here?.kind !== "film") return;
  const t = video("film").currentTime;
  const now = (films.read as number[][]).find(([a, b]) => t >= a - 0.02 && t < b);
  const want = now ? now[2] / 2.1 : 1;
  const soft_ = now ? now[2] === 1 : false; // with the line of the feather the camera goes back, and we with it. All others are cuts
  const next = soft_ ? near + (want - near) * (1 - Math.exp(-dt * 2.6)) : want;
  if (Math.abs(next - near) > 0.001) ((near = next), frameIt());
}
function frameIt(): void {
  const upright = vw < vh * 1.05, kind = here?.kind;
  const zoom = !upright ? 1 : kind === "hand" ? 1.75 : Math.min(2.1, (vh * 0.56 * 2.353) / vw) * (kind === "film" ? Math.max(near, vw / (Math.min(2.1, (vh * 0.56 * 2.353) / vw) * vw)) : 1);
  wide = Math.min(vw * zoom, vh * 2.353 * (upright ? 9 : 1));
  const high = wide / 2.353, middle = !upright ? 0.5 : kind === "hand" ? 0.38 : 0.47, seen = upright && kind === "hand" ? 0.54 : 0.5;
  Object.assign(where, { x: upright ? Math.min(0, Math.max(vw - wide, vw / 2 - seen * wide)) : (vw - wide) / 2, y: vh * middle - high / 2, w: wide, h: high });
  Object.assign(pic.style, { width: `${wide}px`, height: `${high}px`, left: `${where.x}px`, top: `${where.y}px` });
  if (drawings) drawings.stale = true;
  $(".stage").style.setProperty("--under", `${vh * middle + high / 2}px`);
  lay(wide, high);
}
function measure(): void {
  vh = $(".stage").offsetHeight;
  vw = innerWidth;
  const from = show.getBoundingClientRect().top + scrollY;
  for (const p of parts) Object.assign(p, { top: p.el.getBoundingClientRect().top + scrollY - from, height: p.el.offsetHeight });
  drawings?.size(vw, vh);
  shown = -1;
  frameIt();
}

// ---- moving through ----
let held = 0;
/** Swing from a long scroll must not carry anybody over what begins now. */
function hold(at: number, ms = 600): void {
  clearTimeout(held);
  lenis.scrollTo(at, { immediate: true, force: true });
  lenis.stop();
  document.documentElement.classList.add("held");
  held = window.setTimeout(() => (lenis.start(), document.documentElement.classList.remove("held")), ms);
}
const layers = [...document.querySelectorAll<HTMLElement>("[data-in]")];
const words = [...document.querySelectorAll<HTMLElement>(".stage [data-show]")].map((el) => {
  const [from, to] = (el.dataset.show ?? "0 1").split(" ").map(Number);
  return { el, from, to, on: false, in: el.closest<HTMLElement>("[data-in]")?.dataset.in ?? "" };
});
const hint = $("#hint");

let leaving = 0;
let later = 0;
/** The film has been seen: its memory is given back. Who scrolls up gets it again. */
function release(): void {
  for (const v of videos.values()) if (v.getAttribute("src") && playing !== v.dataset.film) (v.removeAttribute("src"), v.load());
}

function enter(p: Part, from: Part | null): void {
  const down = !from || parts.indexOf(from) < parts.indexOf(p);
  body.dataset.at = p.kind;
  for (const l of layers) l.classList.toggle("on", l.dataset.in === p.kind);
  again.hidden = true;
  if (wrote >= 0) quiet();
  if (p.kind !== "machine") { gone = -1; body.classList.remove("racing"); }
  drawing.classList.toggle("on", p.kind !== "film" && p.kind !== "write");
  if (drawings) drawings.stale = true;
  stir = performance.now();
  hand.classList.toggle("on", p.kind === "hand");
  frameIt();
  const next = after(p);
  if (p.kind === "film") {
    clearTimeout(later);
    later = window.setTimeout(() => void fetchDrawings(), 9000); // the film begins alone, the rest comes while it plays
    if (from) hold(inside(p)); // it plays by itself, from whichever side somebody comes
    play(p.film, () => go(next));
  } else {
    stop();
    picture("", false);
    if (p.kind === "write") fetchFilm("film");
    if (p.kind === "write") {
      if (down && writer) {
        $("#gold").style.opacity = "1";
        [wrote, beats] = [0, 0];
        if (from) hold(inside(p));
        body.classList.add("playing");
      } else go(down ? next : parts[parts.indexOf(p) - 1]);
    }
    if (p.kind === "machine") (void fetchDrawings());
    if (p.kind === "apart") (void fetchHand(), (drawing.style.opacity = "1"));
    if (p.kind === "hand") (void fetchHand(), (drawing.style.opacity = "1"));
  }
  skip.hidden = !(p.kind === "film" || p.kind === "write");
  clearTimeout(leaving);
  if (p.kind !== "film" && p.kind !== "write") leaving = window.setTimeout(release, 4000);
}

let entering = true;
function look(): void {
  if (entering) return;
  const y = scrollY;
  let now = parts[0];
  for (const p of parts) if (y >= p.top - 1) now = p;
  if (y > show.offsetHeight - vh * 0.35) {
    if (here) (stop(), wrote >= 0 && quiet(), (body.dataset.at = "desk"));
    here = null;
    skip.hidden = true;
    return;
  }
  if (now !== here) {
    const before = here;
    here = now;
    enter(now, before);
  }
  const p = clamp((y - now.top) / Math.max(1, now.height - (now === parts[parts.length - 1] ? vh : 0)));
  for (const w of words) {
    const on = w.in === now.kind && p >= w.from && p < w.to;
    if (on !== w.on) w.el.classList.toggle("on", (w.on = on));
  }
  if (now.kind === "hand") {
    bring(p);
    body.classList.toggle("standing", p > 0.7);
  }
  hint.classList.toggle("on", (now.kind === "machine" && p < 0.03) || now.kind === "apart" || (now.kind === "hand" && p < 0.05));
}
lenis.on("scroll", look);

// ---- drawing only when there is something new to see ----
let stir = 0; // when somebody last scrolled or touched anything
let own = 0; // the clock of all that turns and flows by itself: it runs down when nobody does anything
const wake = () => (stir = performance.now());
for (const kind of ["pointerdown", "pointermove", "keydown", "input", "wheel", "touchmove"]) addEventListener(kind, wake, { passive: true });
lenis.on("scroll", wake);
function draw(t: number, dt: number): void {
  if (!drawings || !here) return;
  const idle = (t - stir) / 1000, kind = here.kind;
  if (kind === "hand") {
    const p = clamp((scrollY - here.top) / Math.max(1, here.height - vh));
    if (drawings.desk && (drawings.desk.move(p, dt) || drawings.stale)) (drawings.drawDesk(where.x, where.y, where.w, where.h), (drawings.stale = false));
    return;
  }
  if (kind !== "machine" && kind !== "apart") return;
  const long = kind === "apart" && drawings.apart.windy ? 8 : 2.5;
  const pace = 1 - soft((idle - long) / 0.8);
  if (pace <= 0 && !drawings.stale && !(gone >= 0 && gone < 3)) return;
  own += dt * pace;
  if (kind === "machine") machine(clamp((scrollY - here.top) / here.height), own, dt);
  else drawings.drawApart(own, dt);
  drawings.stale = false;
}

// ---- one clock for all that moves by itself ----
let last = performance.now();
function frame(t: number): void {
  lenis.raf(t);
  const dt = Math.min(0.1, (t - last) / 1000), now = t / 1000;
  last = t;
  write(now, dt);
  reading(dt);
  if (!document.hidden) draw(t, dt);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

skip.addEventListener("click", () => {
  if (here) go(after(here));
});
const menu = $<HTMLButtonElement>("#open");
menu.addEventListener("click", () => menu.setAttribute("aria-expanded", String(body.classList.toggle("menu"))));
$("#menu").addEventListener("click", () => (body.classList.remove("menu"), menu.setAttribute("aria-expanded", "false")));
document.addEventListener("visibilitychange", () => {
  if (!playing) return;
  if (document.hidden) video(playing).pause();
  else void video(playing).play().catch(() => undefined);
});

// ---- begin ----
entering = false;
body.classList.remove("entering");
measure();
look();
addEventListener("resize", () => (measure(), look()));
addEventListener("load", () => (measure(), look()));
if (location.hash.length > 1 && location.hash !== "#top") requestAnimationFrame(() => document.querySelector(location.hash)?.scrollIntoView());
