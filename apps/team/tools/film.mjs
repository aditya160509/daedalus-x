/**
 * The launch film, shot from the site itself: every picture is the average of several moments, as in
 * a real camera, so whatever moves is blurred by its own movement.
 *
 *   node film.mjs <address> <out folder> <first frame> <last frame> [width] [moments]
 */
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)("playwright");
const [, , address, out, from, to, width = "1920", moments = "5"] = process.argv;
export const FPS = 24;

const browser = await chromium.launch({
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
});
const W = Number(width);
const H = Math.round((W * 9) / 16);
const page = await browser.newPage({ viewport: { width: W, height: H } });
page.on("pageerror", (e) => console.log("page error", e.message.slice(0, 200)));
await page.goto(`${address}?keep&tier=high`);
await page.waitForSelector("body.ready", { timeout: 90000 });
await page.evaluate(() => document.fonts.load("900 100px Anybody"));

await page.evaluate(
  ({ W, H }) => {
    const { film, race, lerpAt } = window;
    window.requestAnimationFrame = () => 0; // the page's own loop stops here
    const PAPER = { sky: "#cfd2cc", floor: "#f3f1ea", glow: "#fffaf0", lampX: 0.42, lampY: 0.3, beam: 0.05, gloss: 0.16 };
    const INK = { sky: "#04161a", floor: "#0c2b30", glow: "#5a2208", lampX: 0.72, lampY: 0.42, beam: 0.16, gloss: 0.3 };
    const TEAL = { sky: "#03262d", floor: "#07505a", glow: "#12a0a4", lampX: 0.56, lampY: 0.4, beam: 0.05, gloss: 0.3 };
    const DEEP = { sky: "#010a0d", floor: "#05222a", glow: "#0b4a5c", lampX: 0.3, lampY: 0.5, beam: 0.1, gloss: 0.42 };
    const BLACK = { sky: "#000203", floor: "#010709", glow: "#02161b", lampX: 0.8, lampY: 0.4, beam: 0.1, gloss: 0.5 };
    const DAWN = { sky: "#c9d3d0", floor: "#f5e6d6", glow: "#ffb27a", lampX: 0.1, lampY: 0.44, beam: 0.05, gloss: 0 };
    const mix = (a, b, t) => (Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * t) : a + (b - a) * t);
    const inout = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
    const out = (t) => 1 - (1 - t) ** 4;
    const clamp = (t) => Math.min(1, Math.max(0, t));
    const ramp = (t, a, b) => clamp((t - a) / (b - a));
    const still = {
      window: 0, flood: 0, word: 0, carve: null, apart: 0, blur: 0, focus: "body", air: 0, yaw: 0, track: 0, distance: 0,
      speed: 0, charge: 0, desk: 0, shake: 0, flash: 0, lift: 0, decal: 0, leanX: 0, leanY: 0,
    };
    const cam = (light, a, b, t, more = {}) => ({
      shift: 0, studio: 1, lamp: 1, shadow: 0.7, ...light, ...more,
      p: mix(a.p, b.p, t), t: mix(a.t, b.t, t), fov: mix(a.fov, b.fov, t),
    });
    // Seconds in the film, then what the picture is at u = 0 to 1 and s seconds into the shot.
    const SHOTS = [
      [0, 4, (u) => { const on = ramp(u, 0.12, 0.8) ** 2; return { pose: cam(BLACK, { p: [3.1, 0.72, 2.0], t: [0.7, 0.32, 0], fov: 23 }, { p: [2.55, 0.55, 2.35], t: [0.62, 0.3, 0], fov: 21 }, u, { studio: on * 0.95, lamp: on * 0.4 }), blur: 0.7, focus: "rearwing" }; }],
      [4, 6, (u, s) => ({ pose: cam(BLACK, { p: [-1.6, 0.26, 1.7], t: [-0.6, 0.17, 0.1], fov: 17 }, { p: [-1.1, 0.22, 1.85], t: [-0.58, 0.17, 0.1], fov: 16 }, u, { studio: 0.95, lamp: 0.7 }), blur: 0.9, focus: "wheel_front_left", distance: s * 1.2, speed: 0.05 })],
      [6, 8, (u) => ({ pose: cam(INK, { p: [-3.0, 0.2, 0.9], t: [-0.9, 0.14, 0], fov: 18 }, { p: [-2.7, 0.3, 1.6], t: [-0.85, 0.16, 0], fov: 19 }, u, { studio: 0.8, lamp: 0.8 }), blur: 1, focus: "nose" })],
      [8, 13, (u) => ({ pose: cam(INK, { p: [-3.3, 0.85, 3.7], t: [-0.5, 0.26, 0], fov: 21 }, { p: [1.2, 1.0, 4.3], t: [0.1, 0.3, 0], fov: 20 }, inout(ramp(u, 0.1, 1)), { studio: 0.8, lamp: 1.6 }), carve: ramp(u, 0.2, 0.9) || 0.0001 })],
      [13, 19, (u) => { const go = out(ramp(u, 0.04, 0.3)); const back = ramp(u, 0.86, 0.985) ** 2.4; return { pose: cam(TEAL, { p: [-3.6, 1.3, 5.6], t: [0, 0.36, 0], fov: 21 }, { p: [3.2, 2.2, 5.4], t: [0.05, 0.4, 0], fov: 21.5 }, inout(ramp(u, 0, 0.96)), { studio: 1.05, lamp: 1.15, shadow: 0.35 }), apart: go * (1 - back), flash: Math.max(0, 1 - Math.abs(u - 0.99) / 0.02) * 0.5 }; }],
      [19, 23, (u) => ({ pose: cam(DEEP, { p: [-3.3, 0.6, 4.2], t: [0.3, 0.32, 0], fov: 25 }, { p: [-1.2, 1.5, 4.6], t: [0.35, 0.3, 0], fov: 23 }, inout(u), { studio: 0.55, lamp: 0.9 }), air: ramp(u, 0, 0.12) })],
      [23, 26, (u) => ({ pose: cam(DAWN, { p: [2.9, 0.5, 1.7], t: [-0.4, 0.24, 0], fov: 28 }, { p: [2.35, 0.36, 1.45], t: [-0.5, 0.22, 0], fov: 25 }, u, { studio: 0.9, lamp: 0.8 }), track: 1, charge: ramp(u, 0.3, 1) })],
      [26, 28, (u, s) => { const t = Math.min(s, race.time_s); const v = lerpAt(t, race.t, race.v) / race.peak_m_s; const on = s < race.time_s; return { pose: cam(DAWN, { p: [2.35, 0.36, 1.9], t: [-0.6, 0.24, 0], fov: 34 }, { p: [2.0, 0.42, 3.0], t: [-0.4, 0.26, 0], fov: 38 }, out(ramp(s, 0, 1.1)), { studio: 0.95, lamp: 0.8 }), track: 1, distance: lerpAt(t, race.t, race.x) * 10, speed: on ? v : 0, shake: on ? v * 0.7 : 0, flash: Math.max(0, 1 - Math.abs(s - race.time_s) / 0.1) * 0.8, clock: t }; }],
      [28, 32, (u) => ({ pose: cam(PAPER, { p: [-1.6, 0.6, 4.6], t: [0, 0.26, 0], fov: 23 }, { p: [-0.9, 5.4, 5.3], t: [0.1, 0.05, 0.4], fov: 26 }, inout(ramp(u, 0.08, 0.75)), { shadow: 0.9 }), desk: ramp(u, 0.3, 0.72) })],
      [32, 37, (u) => ({ pose: cam(PAPER, { p: [-2.5, 0.36, 5.2], t: [0.02, 0.4, 0], fov: 21 }, { p: [-2.05, 0.44, 5.75], t: [0.02, 0.4, 0], fov: 18.5 }, out(u), { shadow: 0.85, lamp: 1.2 }), word: ramp(u, 0.02, 0.4), flood: ramp(u, 0, 0.001) + inout(ramp(u, 0.03, 0.3)) })],
    ];
    const TITLES = [
      [8.5, 11, "It starts as a block.", "paper"], [14.6, 17.9, "23 parts.", "paper"], [19.6, 22.6, "Real air. Solved, not drawn.", "paper"],
      [23.4, 25.8, "20 metres.", "ink"], [29.9, 31.9, "204 millimetres.", "ink"], [34.2, 37, "Garuda", "none"],
    ];
    const sheet = document.createElement("canvas");
    sheet.width = W;
    sheet.height = H;
    sheet.style.cssText = "position:fixed;inset:0;z-index:99;width:100vw;height:100vh";
    document.body.append(sheet);
    const g = sheet.getContext("2d");
    const shot = (at) => {
      const [a, b, f] = SHOTS.find(([, b]) => at < b) ?? SHOTS.at(-1);
      return { ...still, ...f(clamp((at - a) / (b - a)), at - a) };
    };
    const words = (at) => {
      const t = TITLES.find(([a, b]) => at >= a && at < b);
      const u = W / 1920;
      if (t && t[3] !== "none") {
        g.fillStyle = t[3] === "ink" ? "#0c2529" : "#f7f4ec";
        g.font = `900 ${118 * u}px Anybody`;
        g.fontStretch = "expanded";
        g.textBaseline = "alphabetic";
        const fit = Math.min(1, (W - 192 * u) / g.measureText(t[2]).width);
        g.font = `900 ${118 * u * fit}px Anybody`;
        g.save();
        g.beginPath();
        g.rect(0, H - 262 * u, W, 190 * u);
        g.clip();
        let x = 96 * u;
        [...t[2]].forEach((c, i) => {
          const rise = 1 - out(ramp(at, t[0] + i * 0.022, t[0] + i * 0.022 + 0.7));
          const leave = ramp(at, t[1] - 0.3, t[1]) ** 3;
          g.fillText(c, x, H - 128 * u + (rise - leave) * 190 * u);
          x += g.measureText(c).width - 2 * u;
        });
        g.restore();
      }
      const s = shot(at);
      if (s.clock !== undefined) {
        g.fillStyle = "#0c2529";
        g.font = `900 ${300 * u}px Anybody`;
        g.fontStretch = "expanded";
        g.fillText(s.clock.toFixed(3), 90 * u, 330 * u);
      }
      // the last breath fades out
      const end = Math.max(1 - ramp(at, 0, 0.7), ramp(at, 36.3, 37));
      if (end > 0) {
        g.fillStyle = `rgba(0,2,3,${end})`;
        g.fillRect(0, 0, W, H);
      }
    };
    window.__shoot = async (frame, fps, moments) => {
      const base = frame / fps;
      performance.now = () => base * 1000;
      for (let i = 0; i < moments; i++) {
        const at = base + ((i / moments) * 0.5) / fps; // the shutter is open for half the frame
        film.renderer._nodes.nodeFrame.update(); // tells every effect that a new picture begins
        film.render(shot(at), 1 / fps / moments, at + 20);
        g.globalAlpha = 1 / (i + 1);
        g.drawImage(film.renderer.domElement, 0, 0, W, H);
      }
      g.globalAlpha = 1;
      words(base);
      return sheet.toDataURL("image/jpeg", 0.95);
    };
  },
  { W, H },
);

const { writeFileSync } = await import("node:fs");
// "12,40,88" in place of the first frame shoots only those pictures
const list = from.includes(",") ? from.split(",").map(Number) : null;
const frames = list ?? Array.from({ length: to - from }, (_, k) => Number(from) + k);
for (const i of frames) {
  const data = await page.evaluate(([i, fps, m]) => window.__shoot(i, fps, m), [i, FPS, Number(moments)]);
  writeFileSync(`${out}/${String(i).padStart(4, "0")}.jpg`, Buffer.from(data.split(",")[1], "base64"));
}
await browser.close();
