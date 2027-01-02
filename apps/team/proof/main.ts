import { EXAMPLE, along, race, where } from "./race.ts";
import { Paper } from "./paper.ts";
import gas from "./gas.json";
import { Noise } from "./noise.ts";

const $ = <T extends HTMLElement = HTMLElement>(q: string) => document.querySelector<T>(q)!;
const run = race(gas, EXAMPLE), noise = new Noise(), say = $("#say"), go = $<HTMLButtonElement>("#go"), skip = $<HTMLButtonElement>("#skip"), big = $("#big"), little = $("#little"), mark = $("#mark"), clock = $("#clock"), note = $("#note"), lights = [...document.querySelectorAll("#lights i")], at = [...document.querySelectorAll<HTMLElement>(".at")];
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, FAST = 26, LONG = 7.5; // m/s at the top edge; seconds of the pour
let paper: Paper | null = null; try { paper = new Paper($<HTMLCanvasElement>("#paper")); } catch (e) { console.error(e); $("#paper").style.background = "#0c2442"; }

type Step = "ready" | "lights" | "gone" | "draw" | "pour" | "told";
let step: Step = "ready", since = performance.now(), graph = 0, lamp = 0, pour = -1, wind = 0, hard = 0, left = 0, drawn = new Float32Array(512).fill(-1), last: [number, number] | null = null, turn = 0;
const box = (): [number, number, number, number] => { const w = innerWidth, h = innerHeight, tall = h > w; return [w * 0.07, h * (tall ? 0.40 : 0.38), w * 0.93, h * (tall ? 0.685 : 0.76)]; };
const words = (html: string) => { if (say.innerHTML === html) return; say.classList.add("off"); setTimeout(() => { say.innerHTML = html; say.classList.remove("off"); }, calm ? 0 : 320); };
const to = (s: Step) => { step = s; since = performance.now(); };
const arrive = (u: number) => (along(run.t, u * 20) / run.time) * LONG;
const place = () => { const [x0, , x1, y1] = box(); at.forEach((e, i) => { e.style.left = `${x0 + ((x1 - x0) * i) / 4}px`; e.style.top = `${y1 + 20}px`; }); at[0].style.translate = "0 0"; at[4].style.translate = "-100% 0"; clock.style.top = `${y1 + 46}px`; };
addEventListener("resize", place); place();
paper?.gold((u) => [Math.max(along(run.v, u * 20), 0.01) / FAST, arrive(u)]);

function start() {
  noise.wake(); turn++; to("lights"); go.hidden = true; note.classList.remove("on"); words("Wait for the lights to go out."); $("#lights").style.opacity = "1"; lights.forEach((l) => l.classList.remove("on")); left = 5 * 620 + 700 + Math.random() * 1300;
}
function guess() {
  document.body.classList.add("graph"); big.style.display = "none"; words("Where is it <b>fastest?</b><small>Draw its speed with your finger, from the start to the finish. High is fast.</small>");
  drawn.fill(-1); paper?.pencil(drawn); pour = -1; hard = 0; last = null; mark.style.opacity = "0"; little.style.opacity = "0"; clock.textContent = "0.000 s"; go.hidden = true; skip.hidden = false; note.classList.remove("on"); to("draw");
}
function flow() { if (step !== "draw") return; skip.hidden = true; go.hidden = true; words("Now the truth, <b>in gold.</b>"); little.style.opacity = "1"; noise.wake(); noise.pour(true); to("pour"); if (calm) pour = LONG + 9; }
function told() {
  noise.pour(false); let best = -1, top = 0; drawn.forEach((y, i) => { if (y > top) { top = y; best = i; } });
  const mine = (best / 511) * 20, off = Math.abs(mine - run.topAt);
  const you = best < 0 ? "" : off < 1.2 ? `You said ${mine.toFixed(1)} metres. <b>Very well guessed.</b> ` : `You said ${mine.toFixed(0)} metres. `;
  words(`Fastest after <b>a third.</b> Then it only loses.<small>${you}At ${run.topAt.toFixed(1)} metres the air pulls about as hard as the gas pushes. From ${Math.round(run.top * 3.6)} km/h it drops to ${Math.round(run.end * 3.6)}.</small>`);
  note.innerHTML = `Calculated for the example car of a study (E. Tatsis, PiSim, 2026), not for ours. Ours comes when we have its numbers.`;
  note.classList.add("on"); go.textContent = "Again"; go.hidden = false; to("told");
}
go.onclick = () => { if (step === "ready") start(); else if (step === "gone") guess(); else if (step === "draw") flow(); else if (step === "told") guess(); };
skip.onclick = flow;

const pad = $("#paper");
const pen = (e: PointerEvent) => {
  const [x0, y0, x1, y1] = box(), u = (e.clientX - x0) / (x1 - x0), y = Math.min(1.02, Math.max(0.004, (y1 - e.clientY) / (y1 - y0))); if (u < -0.06 || u > 1.06) return;
  const i = Math.round(Math.min(1, Math.max(0, u)) * 511);
  if (last) { const [a, b] = last, n = Math.max(1, Math.abs(i - a)); for (let k = 0; k <= n; k++) drawn[Math.round(a + ((i - a) * k) / n)] = b + ((y - b) * k) / n; } else drawn[i] = y;
  last = [i, y]; paper?.pencil(drawn); noise.scratch();
};
pad.addEventListener("pointerdown", (e) => { if (step !== "draw") return; pad.setPointerCapture(e.pointerId); last = null; pen(e); });
pad.addEventListener("pointermove", (e) => { if (step === "draw" && e.buttons) for (const c of e.getCoalescedEvents?.().length ? e.getCoalescedEvents() : [e]) pen(c); });
addEventListener("pointerup", () => { if (step !== "draw" || !last) return; last = null; const n = drawn.reduce((s, y) => s + +(y >= 0), 0); if (n > 400) { skip.hidden = true; go.hidden = false; go.textContent = "Pour the gold"; } else words("All the way to the finish.<small>Draw on from where you stopped.</small>"); });

let shown = false; const meter = $("#meter"); meter.onclick = () => { shown = !shown; if (!shown) meter.textContent = "speed"; };
let before = performance.now(), slow = 16.7, count = 0;
function frame(now: number) {
  const dt = Math.min(0.1, (now - before) / 1000), t = now - since; slow += ((now - before) - slow) * 0.05; before = now; count++;
  if (document.hidden) { requestAnimationFrame(frame); return; }
  if (paper && count > 90 && count % 45 === 0) { if (slow > 24 && paper.sharp > 0.5) paper.sharp *= 0.85; }
  if (shown && count % 20 === 0) meter.textContent = `${Math.round(1000 / slow)} pictures a second, sharpness ${(100 * (paper?.sharp ?? 0)).toFixed(0)} %`;
  lamp += (1 - lamp) * (1 - Math.exp(-dt * 1.6)); graph += (+document.body.classList.contains("graph") - graph) * (1 - Math.exp(-dt * 3)); if (wind) wind += dt;
  if (step === "lights") {
    lights.forEach((l, i) => { if (t > 400 + i * 620 && !l.classList.contains("on") && t < left) { l.classList.add("on"); noise.tick(); } });
    if (t > left) { lights.forEach((l) => l.classList.remove("on")); noise.launch(run); wind = 0.001; to("gone"); words(""); navigator.vibrate?.(60); }
  } else if (step === "gone") {
    const s = t / 1000, m = where(run, s), wide = big.offsetWidth; // true size against true speed: the car is 0.204 m long
    big.style.transform = `translate3d(${-(m / 0.204) * wide}px, 0, 0)`; big.style.filter = s > 0.02 && s < 0.4 && !calm ? `blur(${Math.min(9, along(run.v, m) * 0.9)}px)` : "";
    if (s > run.time && !clock.dataset.done) { clock.dataset.done = "1"; $("#lights").style.opacity = "0"; noise.stop(); words(`That was it.<small>${run.time.toFixed(2)} seconds for twenty metres. Too fast to see.</small>`); }
    if (s > run.time + 2.6 && go.hidden) { go.textContent = "Again, slower"; go.hidden = false; }
  } else if (step === "pour") {
    pour += dt; const s = Math.max(0, pour) / LONG * run.time, m = where(run, Math.min(s, run.time)); clock.textContent = `${Math.min(s, run.time).toFixed(3)} s`; noise.pitch(along(run.v, m));
    const [x0, , x1, y1] = box(); little.style.transform = `translate3d(${x0 + ((x1 - x0) * m) / 20}px, ${y1}px, 0)`;
    if (m > run.topAt) { const x = x0 + ((x1 - x0) * run.topAt) / 20, y = y1 - (run.top / FAST) * (y1 - box()[1]); if (mark.style.opacity !== "1") { mark.style.opacity = "1"; noise.tick(); } mark.style.transform = `translate3d(${x}px, ${y + 14}px, 0)`; mark.style.setProperty("--down", `${y1 - y - 16}px`); mark.firstElementChild!.textContent = `fastest: ${run.topAt.toFixed(1)} m`; }
    if (pour > LONG + 1.1) told();
  } else if (step === "told") { pour += dt; hard += (Math.min(1, t / 3800) - hard) * (1 - Math.exp(-dt * 2)); }
  const still = (step === "told" && t > 9000) || (step === "ready" && t > 7000) || (step === "draw" && t > 4000);
  if (paper && (!still || paper.dirty || count % 240 === 0)) {
    const [x0, y0, x1, y1] = box(); let far: [number, number] = [-999, 0]; const s = (pour / LONG) * run.time; if (pour > 0 && pour < LONG + 0.5) { const m = where(run, Math.min(s, run.time)); far = [x0 + ((x1 - x0) * m) / 20, y1 - (along(run.v, m) / FAST) * (y1 - y0)]; }
    paper.draw({ now: now / 1000, graph, pour, wind, lamp, hard, box: [x0, y0, x1, y1], far });
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
Object.assign(window, { proof: { run, guess, flow, set: (f: (u: number) => number) => { for (let i = 0; i < 512; i++) drawn[i] = f(i / 511); paper?.pencil(drawn); }, jump: (s: number) => { pour = s; } } });
