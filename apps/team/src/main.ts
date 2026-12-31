import Lenis from "lenis";
import "lenis/dist/lenis.css";
import films from "../content/films.json";
import places from "../content/places.json";
import { CREST, MARK } from "./mark";
import { fillPage } from "./page";
import { plate } from "./plate";
import { rises } from "./type";
import "./style.css";

/*
 * Three films and what lies between them. Each film plays by itself when it is reached and rests on its last picture;
 * the page speaks over that picture; the next film begins with exactly it. Whoever scrolls on during a film is at its
 * end at once. The films are made by `cinema/`, cut for the page by `tools/films.sh`.
 */

const $ = <T extends Element = HTMLElement>(q: string): T => {
  const e = document.querySelector<T>(q);
  if (!e) throw new Error(`missing ${q}`);
  return e;
};
const base = import.meta.env.BASE_URL;
const BEAT = 60 / 87.4; // seconds: the beat of the team's song, of the heart, of the lights
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const saving = Boolean((navigator as { connection?: { saveData?: boolean } }).connection?.saveData);
const body = document.body;

for (const m of document.querySelectorAll(".mark")) m.innerHTML = MARK;
for (const m of document.querySelectorAll(".crest")) m.innerHTML = CREST;
fillPage(base, false);

const lenis = new Lenis({ lerp: 0.11, anchors: { duration: 1.2 } });
const frame = (now: number) => (lenis.raf(now), requestAnimationFrame(frame));
requestAnimationFrame(frame);
rises(calm);

// ---- the parts of the show, one under the other ----
interface Part { kind: string; film: string; el: HTMLElement; top: number; height: number }
const show = $(".show");
const parts: Part[] = [...document.querySelectorAll<HTMLElement>(".part")].map((el) => ({ kind: el.dataset.part ?? "", film: el.dataset.name ?? "", el, top: 0, height: 1 }));
let last = "a"; // what a pause shows is the end of the film before it
for (const p of parts) p.kind === "film" ? (last = p.film) : (p.film = last);

// ---- films ----
const order = ["a", "b1", "b2", "c"];
const videos = new Map(order.map((n) => [n, $<HTMLVideoElement>(`video[data-film="${n}"]`)]));
const video = (name: string) => videos.get(name) as HTMLVideoElement;
const rest = $<HTMLImageElement>("#rest");
const hint = $("#hint");
const playButton = $<HTMLButtonElement>("#play");
const skip = $<HTMLButtonElement>("#skip");
const seen = new Set<string>();
let playing = "";
let loud = false;

const wide = innerWidth * Math.min(2, devicePixelRatio);
const size = [...films.sizes].sort((a, b) => a - b).find((s) => s >= wide * 0.8 && !saving) ?? (saving ? Math.min(...films.sizes) : Math.max(...films.sizes));
/** A film is fetched when the one before it plays. Nobody loads a film they never reach. */
function fetchFilm(name: string | undefined): void {
  if (!name) return;
  const v = video(name);
  if (v.getAttribute("src")) return;
  v.preload = "auto";
  v.src = `${base}films/${name}-${size}.mp4`;
}
for (const n of order) new Image().src = `${base}films/${n}-rest.webp`;

function picture(name: string, moving: boolean): void {
  for (const [n, v] of videos) v.classList.toggle("on", moving && n === name);
  rest.classList.toggle("on", !moving);
  const src = `${base}films/${name}-rest.webp`;
  if (!moving && rest.getAttribute("src") !== src) rest.src = src;
}

function stop(): void {
  if (!playing) return;
  video(playing).pause();
  seen.add(playing);
  playing = "";
  body.classList.remove("playing");
  skip.hidden = true;
}

function play(name: string): void {
  stop();
  const v = video(name);
  fetchFilm(name);
  fetchFilm(order[order.indexOf(name) + 1]);
  playing = name;
  v.muted = !loud;
  v.currentTime = 0;
  playButton.hidden = true;
  const begin = () => playing === name && (picture(name, true), body.classList.add("playing"), (skip.hidden = false));
  // The picture that rests is the first picture of the film: it stays until the film really moves.
  if ("requestVideoFrameCallback" in v) v.requestVideoFrameCallback(begin);
  else (v as HTMLVideoElement).addEventListener("playing", begin, { once: true });
  v.play().catch(() => {
    if (playing !== name) return;
    playing = "";
    v.muted = true; // a browser that plays nothing by itself: it is asked for with a button
    playButton.hidden = false;
  });
}
for (const [name, v] of videos)
  v.addEventListener("ended", () => {
    if (playing !== name) return;
    stop();
    const next = parts[parts.findIndex((p) => p.kind === "film" && p.film === name) + 1];
    if (next) lenis.scrollTo(next.top + 2, { duration: 0.9, force: true });
  });

// ---- the heart beats while time stands still, and leaves out one beat ----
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
const heart = noise("heart", 0.8);
const ting = noise("ting", 0.55);
let beating = 0;
function pulse(on: boolean): void {
  if (on === Boolean(beating)) return;
  clearInterval(beating);
  beating = on ? window.setInterval(heart, 2 * BEAT * 1000) : 0;
}

// ---- where we are ----
let here: Part | null = null;
let vh = innerHeight;
const layers = [...document.querySelectorAll<HTMLElement>("[data-in]")];
const words = [...document.querySelectorAll<HTMLElement>(".stage [data-show]")].map((el) => {
  const [from, to] = (el.dataset.show ?? "0 1").split(" ").map(Number);
  return { el, from, to, on: false, in: el.closest<HTMLElement>("[data-in]")?.dataset.in ?? "" };
});
const spot = $("#spot");
const pic = $(".pic");
let picWide = 1;
/** Upright: which part of each film lies in the middle of the screen, from the left (0) to the right (1). */
const WHERE: Record<string, number> = { a: 0.5, b1: 0.5, b2: 0.5, c: 0.55 };
let picHigh = 1;
const lay = plate($<HTMLCanvasElement>("#plate"), $<HTMLInputElement>("#brand"), $<HTMLInputElement>("#file"));
$("#logo").addEventListener("submit", (e) => e.preventDefault());

function measure(): void {
  vh = $(".stage").offsetHeight;
  const from = show.getBoundingClientRect().top + scrollY;
  for (const p of parts) {
    p.top = p.el.getBoundingClientRect().top + scrollY - from;
    p.height = p.el.offsetHeight;
  }
  frameIt();
}

/** The picture is always whole on a wide screen. Upright it fills more than half of the height, and one sees the part
 *  of it where something happens. */
function frameIt(): void {
  const w = innerWidth;
  const upright = w < vh * 1.05;
  const rests = here?.kind === "parts" || here?.kind === "partners";
  const zoom = !upright ? 1 : here?.kind === "parts" ? 1.25 : here?.kind === "partners" ? 1.75 : Math.min(2.1, (vh * 0.56 * 2.353) / w);
  picWide = Math.min(w * zoom, vh * 2.353 * (upright ? 9 : 1));
  picHigh = picWide / 2.353;
  const middle = !upright ? 0.5 : rests ? 0.38 : here?.kind === "film" ? 0.47 : 0.4;
  const seen = !upright ? 0.5 : here?.kind === "partners" ? 0.54 : here?.kind === "parts" ? 0.53 : (WHERE[here?.film ?? "a"] ?? 0.5);
  Object.assign(pic.style, { width: `${picWide}px`, height: `${picHigh}px`, left: `${Math.min(0, Math.max(w - picWide, w / 2 - seen * picWide))}px`, top: `${vh * middle - picHigh / 2}px` });
  $(".stage").style.setProperty("--under", `${vh * middle + picHigh / 2}px`);
  lay(picWide, picHigh);
}

let held = 0;
/** Swing from a long scroll must not carry anybody over a film: it is caught for a moment at its beginning. */
function hold(at: number): void {
  clearTimeout(held);
  lenis.scrollTo(at, { immediate: true, force: true });
  lenis.stop();
  document.documentElement.classList.add("held");
  held = window.setTimeout(() => (lenis.start(), document.documentElement.classList.remove("held")), 650);
}

function enter(p: Part, from: Part | null): void {
  body.dataset.at = p.kind;
  for (const l of layers) l.classList.toggle("on", l.dataset.in === p.kind);
  pulse(false);
  playButton.hidden = true;
  if (p.kind === "film") {
    const down = !from || parts.indexOf(from) < parts.indexOf(p);
    if (!seen.has(p.film) && down && !calm) {
      if (from) hold(p.top + 2);
      play(p.film);
    } else {
      stop();
      picture(p.film, false);
      playButton.textContent = seen.has(p.film) ? "Watch again" : "Play the film";
      playButton.hidden = false;
      fetchFilm(p.film);
    }
  } else {
    if (playing) stop();
    seen.add(p.film);
    picture(p.film, false);
    fetchFilm(order[order.indexOf(p.film) + 1]);
    if (p.kind !== "lights") lights.rest();
  }
  frameIt();
}

function look(): void {
  const y = scrollY;
  if (body.classList.contains("gated")) return;
  let now = parts[0];
  for (const p of parts) if (y >= p.top - 1) now = p;
  if (y > show.offsetHeight - vh * 0.4) {
    stop();
    pulse(false);
    if (here) body.dataset.at = "page";
    here = null;
    return;
  }
  if (now !== here) {
    const before = here;
    here = now;
    enter(now, before);
  }
  const p = Math.min(1, Math.max(0, (y - now.top) / now.height));
  let where: string[] = [];
  for (const w of words) {
    const on = w.in === now.kind && p >= w.from && p < w.to;
    if (on !== w.on) w.el.classList.toggle("on", (w.on = on));
    if (on && w.el.dataset.at) where = w.el.dataset.at.split(" ");
  }
  if (now.kind === "words") pulse(p < 0.68); // at the last line the heart leaves out a beat; the film gives it back
  hint.classList.toggle("on", !playing && now.kind !== "film" && now.kind !== "lights" && p < 0.9);
  // One part is in the light, the others fall back into the dark.
  spot.classList.toggle("on", where.length > 0);
  if (where.length) {
    const all = places.parts as Record<string, number[]>;
    const holes = where.map((n) => `radial-gradient(circle at ${all[n][0] * 100}% ${all[n][1] * 100}%, #000 0, #000 ${n === "body" ? 15 : 7.5}%, transparent ${n === "body" ? 27 : 14}%)`);
    spot.style.setProperty("--holes", holes.join(","));
  }
}

// ---- five lights, and the press that fires the car ----
const lights = (() => {
  const box = $<HTMLButtonElement>("#lights");
  const said = $("#said");
  const lamps = [...box.querySelectorAll("i")];
  let state: "rest" | "on" | "out" = "rest";
  let out = 0;
  let timers: number[] = [];
  const later = (f: () => void, s: number) => timers.push(window.setTimeout(f, s * 1000));
  const rest = () => {
    timers.forEach(clearTimeout);
    timers = [];
    for (const l of lamps) l.classList.remove("on");
    state = "rest";
  };
  const go = (text: string) => {
    rest();
    said.textContent = text;
    const film = parts.find((p) => p.kind === "film" && p.film === "c");
    if (!film) return;
    seen.delete("c");
    if (calm) return void lenis.scrollTo(film.top + 2, { force: true });
    play("c"); // first the film, then the place on the page: not one picture may be lost
    here = film;
    body.dataset.at = "film";
    lenis.scrollTo(film.top + 2, { immediate: true, force: true });
    window.setTimeout(() => layers.forEach((l) => l.classList.remove("on")), 1600);
    window.setTimeout(() => (said.textContent = "Press to start the lights"), 4000);
  };
  const press = () => {
    if (state === "rest") {
      said.textContent = "Wait until they go out";
      state = "on";
      lamps.forEach((l, i) => later(() => (l.classList.add("on"), ting()), BEAT * (i + 0.3)));
      later(() => {
        for (const l of lamps) l.classList.remove("on");
        requestAnimationFrame((now) => ((out = now), (state = "out")));
        later(() => go(""), 2); // whoever only watches gets the race too
      }, BEAT * 5 + 0.7 + Math.random() * 2);
      return;
    }
    const took = (performance.now() - out) / 1000;
    if (state === "on" || took < 0.09) {
      rest();
      said.textContent = "Too early. Press to try again";
      return;
    }
    go(`${took.toFixed(3)} seconds`);
  };
  box.addEventListener("pointerdown", press);
  box.addEventListener("keydown", (e) => (e.key === " " || e.key === "Enter") && !e.repeat && (e.preventDefault(), press()));
  return { rest };
})();

// ---- buttons ----
const soundButton = $<HTMLButtonElement>("#sound");
function hear(on: boolean): void {
  loud = on;
  soundButton.textContent = on ? "Sound on" : "Sound off";
  soundButton.setAttribute("aria-pressed", String(on));
  for (const v of videos.values()) v.muted = !on;
}
soundButton.addEventListener("click", () => hear(!loud));
skip.addEventListener("click", () => {
  const next = parts[parts.findIndex((p) => p.kind === "film" && p.film === playing) + 1];
  if (next) lenis.scrollTo(next.top + 2, { immediate: true, force: true });
});
playButton.addEventListener("click", () => here?.kind === "film" && play(here.film));
const menu = $<HTMLButtonElement>("#open");
menu.addEventListener("click", () => menu.setAttribute("aria-expanded", String(body.classList.toggle("menu"))));
$("#menu").addEventListener("click", () => (body.classList.remove("menu"), menu.setAttribute("aria-expanded", "false")));
document.addEventListener("visibilitychange", () => {
  if (!playing) return;
  if (document.hidden) video(playing).pause();
  else void video(playing).play().catch(() => undefined);
});

function begin(withSound: boolean): void {
  hear(withSound);
  body.classList.remove("gated");
  look();
}
$("#loud").addEventListener("click", () => begin(true));
$("#quiet").addEventListener("click", () => begin(false));
$(".skip-link").addEventListener("click", () => begin(false));

fetchFilm("a");
picture("a", false);
rest.classList.remove("on"); // behind the gate it is dark: the first film begins out of black
measure();
addEventListener("resize", () => (measure(), look()));
addEventListener("load", () => (measure(), look()));
lenis.on("scroll", look);
if (location.hash.length > 1 && location.hash !== "#top") begin(false); // somebody was sent to a place on the page
