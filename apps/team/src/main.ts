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
 * The site is one take. A watch is wound, film A, a feather writes, its line becomes a machine that shows what STEM Racing
 * is, the drawing becomes film B, the car as a drawing, film C, a hand, the desk, and the lamp goes out.
 * Films and writing run by themselves; whoever scrolls on or presses Skip is at the next part at once. Nothing asks.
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
const order = ["a", "b", "c", "end"];
const rest = $<HTMLImageElement>("#rest");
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
  for (const [n, v] of videos) if (n !== "end") v.classList.toggle("on", moving && n === name);
  const still = !moving && ["a", "b", "c"].includes(name);
  rest.classList.toggle("on", still);
  if (still) rest.src = `${base}films/${name}-rest.webp`;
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
  const begin = () => playing === name && (picture(name, true), body.classList.add("playing"), fetchFilm(order[order.indexOf(name) + 1]));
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
const go = (p: Part | undefined) => p && lenis.scrollTo(p.top + 2, { immediate: true, force: true });

// ---- the feather writes ----
const writer = (() => { try { return new Writer($<HTMLCanvasElement>("#gold")); } catch { return null; } })();
void writer?.load(base).catch(() => undefined);
const quill = $(".quill");
const thread = $(".thread");
const LONG = [2.9, 2.6, 3.0]; // seconds for each line
const PAUSE = 0.75;
const BEGIN = 1.7; // black and silence first
const STARTS = LONG.map((_, i) => BEGIN + LONG.slice(0, i).reduce((a, b) => a + b + PAUSE, 0));
const DONE = STARTS[2] + LONG[2];
const TOTAL = DONE + 1.5;
let wrote = -1; // seconds since the writing began, or -1
let beats = 0;
$("#written").textContent = LINES.join(" ");
function write(now: number, dt: number): void {
  if (wrote < 0) return;
  const t = (wrote += dt);
  // The hand is slow in the turns and quick on the straight.
  const lines = LONG.map((s, i) => {
    const u = (t - STARTS[i]) / s;
    const gone = i < 2 ? soft((t - STARTS[i] - s - 0.45) / 0.5) : 0;
    return { now: u <= 0 ? 0 : clamp(u) - 0.012 * Math.sin(clamp(u) * 40), fade: 1 - gone, seconds: s };
  });
  writer?.draw(lines, vw, vh, now);
  const pen = writer?.pen;
  const far = Math.min(vw, vh) * 0.32;
  let [x, y, turn, seen] = [0, 0, -52, 1];
  if (t < BEGIN) { // it falls as feathers do, and the point comes down last
    const u = t / BEGIN;
    x = vw * 0.22 + Math.sin(u * 7) * 90 * (1 - u);
    y = -far + (vh * 0.5 + far) * soft(u);
    turn = -52 + 60 * Math.sin(u * 7 + 1) * (1 - u);
    seen = clamp(u * 4);
  } else if (pen?.down) [x, y, turn] = [pen.x, pen.y, -54 + 5 * Math.sin(now * 5)];
  else if (writer) {
    const i = STARTS.findIndex((s, k) => t < s && t >= STARTS[k] - PAUSE - 0.01);
    const u = i > 0 ? soft((t - STARTS[i] + PAUSE) / PAUSE) : 0;
    [x, y] = i > 0 ? [writer.pen.x + (vw * 0.2 - writer.pen.x) * u, writer.pen.y - 60 * Math.sin(Math.PI * u)] : [writer.pen.x, writer.pen.y];
  }
  // The tail of the last word does not stop: it is the track.
  const run = clamp((t - DONE) / 0.8);
  if (writer && run > 0) {
    const e = writer.end, to = belt();
    const reach = e.x + (vw - e.x) * run ** 1.6;
    const down = soft((t - DONE - 0.75) / 0.6);
    Object.assign(thread.style, { opacity: "1", transform: `translate(${e.x * (1 - down)}px, ${e.y + (to - e.y) * down}px) scaleX(${(reach - e.x * (1 - down)) / vw})` });
    [x, y] = [reach, e.y - 6 * run];
    $("#gold").style.opacity = String(1 - down);
    seen = 1 - soft((run - 0.8) / 0.2);
  }
  quill.style.opacity = String(seen);
  quill.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${turn.toFixed(1)}deg)`;
  if (nib && context) nib.gain.setTargetAtTime(pen?.down ? 0.012 + 0.02 * Math.abs(Math.sin(now * 9) * Math.sin(now * 23)) : 0, context.currentTime, 0.03);
  if (t > 0.3 + beats * 2 * BEAT) (heart(), beats++);
  if (t >= TOTAL) (quiet(), here && go(after(here)));
}
function quiet(): void {
  wrote = -1;
  if (nib && context) nib.gain.setTargetAtTime(0, context.currentTime, 0.02);
  for (const e of [quill, thread]) e.style.opacity = "0";
  writer?.draw([], vw, vh, 0);
  body.classList.remove("playing");
}
/** Where the golden edge of the belt lies on the screen while the machine is still seen straight on. */
const belt = () => vh * (vw < vh * 1.05 ? 0.563 : 0.6415);

// ---- the drawings ----
const drawing = $<HTMLCanvasElement>("#drawing");
let drawings: Drawings | undefined;
let asking: Promise<void> | undefined;
const fetchDrawings = () => (asking ??= import("./draw").then(async (m) => {
  drawings = await m.Drawings.load(drawing, base);
  drawings.size(vw, vh);
}).catch((e) => console.warn("no drawings", e)));
let gone = -1; // seconds since the drawn car started
let still = 0; // 0 the machine, 1 the first picture of film B as a drawing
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
    if (!calm) hold(scrollY, 2300); // one second of race cannot be scrolled past by accident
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
  still = gone > 1.9 ? Math.min(1, still + dt * 2.2) : 0;
  body.classList.toggle("becoming", still > 0);
  if (still > 0) {
    drawings.clear();
    const r = pic.getBoundingClientRect();
    drawing.style.opacity = String(soft(still));
    drawings.drawStill(r.left, r.top, r.width, r.height);
  } else {
    drawing.style.opacity = gone > 1.5 ? String(1 - soft((gone - 1.5) / 0.35)) : String(soft(p * 60));
    drawings.drawMachine(at, gone, now);
  }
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
function fetchHand(): void {
  if (pictures.length) return;
  for (let i = 0; i < films.hand; i++) {
    const im = new Image();
    im.decoding = "async";
    im.src = `${base}films/hand/${String(i).padStart(3, "0")}.webp`;
    pictures.push(im);
  }
}
let shown = -1;
function bring(p: number): void {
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
const lay = plate($<HTMLCanvasElement>("#plate"), $<HTMLInputElement>("#brand"), $<HTMLInputElement>("#file"));
$("#logo").addEventListener("submit", (e) => e.preventDefault());
let wide = 1;
function frameIt(): void {
  const upright = vw < vh * 1.05, kind = here?.kind;
  const zoom = !upright ? 1 : kind === "hand" ? 1.75 : Math.min(2.1, (vh * 0.56 * 2.353) / vw);
  wide = Math.min(vw * zoom, vh * 2.353 * (upright ? 9 : 1));
  const high = wide / 2.353, middle = !upright ? 0.5 : kind === "hand" ? 0.38 : 0.47, seen = upright && kind === "hand" ? 0.54 : 0.5;
  Object.assign(pic.style, { width: `${wide}px`, height: `${high}px`, left: `${upright ? Math.min(0, Math.max(vw - wide, vw / 2 - seen * wide)) : (vw - wide) / 2}px`, top: `${vh * middle - high / 2}px` });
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

function enter(p: Part, from: Part | null): void {
  const down = !from || parts.indexOf(from) < parts.indexOf(p);
  body.dataset.at = p.kind;
  for (const l of layers) l.classList.toggle("on", l.dataset.in === p.kind);
  again.hidden = true;
  if (wrote >= 0) quiet();
  if (p.kind !== "machine") { gone = -1; still = 0; body.classList.remove("racing", "becoming"); }
  drawing.classList.toggle("on", p.kind === "machine" || p.kind === "apart");
  hand.classList.toggle("on", p.kind === "hand");
  frameIt();
  const next = after(p);
  if (p.kind === "film") {
    if (p.film === "a") void fetchDrawings();
    if (p.film === "c") fetchHand();
    if (down && !calm) {
      if (from) hold(p.top + 2);
      play(p.film, () => go(next));
    } else { // somebody comes back up: the last picture, and the film again if they want it
      stop();
      picture(p.film, false);
      fetchFilm(p.film);
      again.hidden = false;
      again.textContent = "Again";
      again.onclick = () => play(p.film, () => go(next));
    }
  } else {
    stop();
    picture("", false);
    fetchFilm(p.kind === "write" || p.kind === "machine" ? "b" : p.kind === "apart" ? "c" : "end");
    if (p.kind === "write") {
      if (down && !calm && writer) {
        $("#gold").style.opacity = "1";
        [wrote, beats] = [0, 0];
        bang();
        if (from) hold(p.top + 2);
        body.classList.add("playing");
      } else go(down ? next : parts[parts.indexOf(p) - 1]);
    }
    if (p.kind === "machine") void fetchDrawings();
    if (p.kind === "apart") (void fetchDrawings(), (drawing.style.opacity = "1"));
    if (p.kind === "hand") fetchHand();
  }
  skip.hidden = !(p.kind === "film" || p.kind === "write");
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

// ---- the end of the page is the end of the film ----
const finale = $(".finale");
new IntersectionObserver(([e]) => {
  const v = video("end");
  if (e.isIntersecting && e.intersectionRatio > 0.6) {
    fetchFilm("end");
    if (v.paused && !finale.classList.contains("over")) {
      v.muted = !loud;
      finale.classList.add("on");
      v.onended = () => finale.classList.add("over");
      void v.play().catch(() => ((v.muted = true), v.play().catch(() => undefined)));
    }
  } else if (!e.isIntersecting) {
    v.pause();
    v.currentTime = 0;
    finale.classList.remove("on", "over");
  }
}, { threshold: [0, 0.65] }).observe(finale);

// ---- one clock for all that moves by itself ----
let last = performance.now();
function frame(t: number): void {
  lenis.raf(t);
  const dt = Math.min(0.1, (t - last) / 1000), now = t / 1000;
  last = t;
  write(now, dt);
  if (here?.kind === "machine") machine(clamp((scrollY - here.top) / here.height), now, dt);
  if (here?.kind === "apart" && drawings) drawings.drawApart(now, dt);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

skip.addEventListener("click", () => {
  if (entering) return enterShow();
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

// ---- the entry: a watch is wound while the first film loads ----
function enterShow(): void {
  if (!entering) return;
  entering = false;
  stop();
  body.classList.remove("entering");
  measure();
  look();
}
measure();
addEventListener("resize", () => (measure(), look()));
addEventListener("load", () => (measure(), look()));
const sent = location.hash.length > 1 && location.hash !== "#top";
fetchFilm("a");
skip.hidden = false;
if (sent || calm) {
  enterShow();
  if (sent) requestAnimationFrame(() => document.querySelector(location.hash)?.scrollIntoView());
} else if (films.entry) {
  play("entry", enterShow);
  // On a slow line the spring is wound more slowly. It never stops, and it never shows a number.
  const v = video("entry"), a = video("a");
  const pace = window.setInterval(() => {
    if (!entering) return clearInterval(pace);
    v.playbackRate = a.readyState >= 3 || v.currentTime > 3.3 ? 1 : 0.55;
  }, 200);
} else {
  const wait = window.setInterval(() => video("a").readyState >= 3 && (clearInterval(wait), enterShow()), 100);
  window.setTimeout(() => (clearInterval(wait), enterShow()), 6000);
}
