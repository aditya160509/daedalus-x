import { site } from "./content";

const $ = <T extends Element = HTMLElement>(q: string): T => document.querySelector<T>(q) as T;
const make = (tag: string, cls: string, text = "") => {
  const e = document.createElement(tag);
  e.className = cls;
  e.textContent = text;
  return e;
};

/** What each person thinks about, drawn in one line weight. */
const lines = (n: number, f: (i: number) => string) => Array.from({ length: n }, (_, i) => f(i)).join("");
const MINDS: Record<string, string> = {
  plan: lines(14, (i) => `<rect x="${40 + ((i * 53) % 150)}" y="${28 + i * 33}" width="${70 + ((i * 71) % 130)}" height="17" rx="8"/>`) + '<path d="M292 10V490"/>',
  cad: lines(9, (i) => `<ellipse cx="200" cy="205" rx="${20 + i * 21}" ry="${28 + i * 24}"/>`) + '<path d="M0 205H400M200 0V500M40 440H360M40 428v24M360 428v24"/>',
  air: lines(24, (i) => { const b = (i - 12) * 21, d = b < 0 ? -1 : 1, k = 105 * Math.exp(-((b / 95) ** 2)); return `<path d="M-10 ${220 + b}C100 ${220 + b} 110 ${220 + b + d * k} 200 ${220 + b + d * k}S310 ${220 + b} 410 ${220 + b}" opacity=".45"/><path class="run" pathLength="1" style="animation-delay:-${(i * 0.37) % 2.6}s" d="M-10 ${220 + b}C100 ${220 + b} 110 ${220 + b + d * k} 200 ${220 + b + d * k}S310 ${220 + b} 410 ${220 + b}" stroke-width="4"/>`; }),
  make: lines(30, (i) => `<path d="M${-60 + i * 18} 500 L${100 + i * 18} 0"/>`) + '<circle cx="200" cy="210" r="96" fill="#ec640f"/><circle cx="200" cy="210" r="96"/><circle cx="200" cy="210" r="38"/>',
  brand: lines(11, (i) => `<text x="${-30 - ((i * 47) % 90)}" y="${46 + i * 48}">GARUDA GARUDA</text>`),
};
const WASH: Record<string, string> = {
  plan: "radial-gradient(90% 70% at 90% 0, #ffd08a, #ffd08a00), linear-gradient(200deg, #f98a35, #c93a02)",
  cad: "radial-gradient(80% 60% at 10% 0, #2fc6c4, #2fc6c400), linear-gradient(160deg, #0b808c, #03323a)",
  air: "radial-gradient(90% 60% at 100% 100%, #1b8f9a, #1b8f9a00), linear-gradient(180deg, #02181d, #06414a)",
  make: "radial-gradient(90% 70% at 0 100%, #ff9d4d, #ff9d4d00), linear-gradient(20deg, #d94a05, #f26a12)",
  brand: "radial-gradient(90% 70% at 100% 0, #35d0c9, #35d0c900), linear-gradient(200deg, #0d8d97, #054650)",
};

export function fillPage(base: string): void {
  const people = $("#people");
  for (const p of site.team) {
    const card = make("article", "person");
    const face = make("div", "face");
    face.tabIndex = 0;
    face.setAttribute("role", "img");
    face.setAttribute("aria-label", p.name ? `${p.name}, ${p.role}` : `Drawing for ${p.role}`);
    face.style.setProperty("--wash", WASH[p.job] ?? WASH.cad);
    face.classList.toggle("photo", !!p.photo);
    if (p.photo) {
      const img = new Image();
      Object.assign(img, { src: base + p.photo, alt: "", loading: "lazy" });
      face.append(img);
    }
    const mind = make("div", "mind");
    mind.innerHTML = `<svg viewBox="0 0 400 500" preserveAspectRatio="xMidYMid slice" fill="none" stroke="#fff" stroke-width="2.6" aria-hidden="true"><style>text{font:900 46px Anybody;fill:#fff;stroke:none;font-stretch:150%}</style>${MINDS[p.job] ?? ""}</svg>`;
    face.append(mind);
    const follow = (e: PointerEvent) => {
      const r = face.getBoundingClientRect();
      face.style.setProperty("--x", `${e.clientX - r.left}px`);
      face.style.setProperty("--y", `${e.clientY - r.top}px`);
      face.classList.add("near");
    };
    face.addEventListener("pointermove", follow);
    face.addEventListener("pointerdown", follow);
    face.addEventListener("pointerleave", () => face.classList.remove("near"));
    card.append(face, make("h3", "", p.name || p.role), make("p", "", p.name ? `${p.role}. ${p.line}` : p.line));
    people.append(card);
  }

  const failed = site.failed.filter((f) => f.title);
  $("#failed").hidden = !failed.length;
  for (const f of failed) {
    const box = make("article", "fail");
    if (f.photo) {
      const img = new Image();
      Object.assign(img, { src: base + f.photo, alt: f.title, loading: "lazy" });
      box.append(img);
    }
    box.append(make("p", "", `${f.title}. ${f.lesson}`));
    $("#shelf").append(box);
  }

  if (site.handVideo) {
    const video = $<HTMLVideoElement>("#hand video");
    $("#hand").hidden = false;
    video.src = base + site.handVideo;
    new IntersectionObserver(([e]) => void (e.isIntersecting ? video.play() : video.pause())).observe(video);
  }
  const contact = $("#contact");
  if (site.contact) {
    const a = document.createElement("a");
    a.href = `mailto:${site.contact}`;
    a.textContent = "Talk to us";
    contact.append(a);
  }

  const facts = ["20 metres", "<b>0.995 seconds</b>", "84 km/h", "<b>23 parts</b>", "204 mm", "<b>8 bearings</b>"];
  $("#belt").innerHTML = Array(4).fill(facts.map((f) => `<span>${f}</span>`).join("")).join("");
  void data(base);
  lost();
  logo();
}

/** Counts only while the line is really on screen. */
function lost(): void {
  const read = $("#read");
  const laps = $("#laps");
  let since = 0;
  let timer = 0;
  new IntersectionObserver(([e]) => {
    clearInterval(timer);
    if (!e.isIntersecting) return;
    since = performance.now();
    timer = window.setInterval(() => {
      const s = (performance.now() - since) / 1000;
      read.textContent = s.toFixed(1);
      const n = Math.floor(s / 0.995);
      laps.textContent = n === 1 ? "once" : n === 2 ? "twice" : `${n} times`;
    }, 100);
  }, { threshold: 0.6 }).observe($(".lost"));
}

async function data(base: string): Promise<void> {
  const [film, seal] = await Promise.all(["film.json", "promise.json"].map((f) => fetch(`${base}film/${f}`).then((r) => r.json())));
  const text: string = seal.text;
  $("#note").textContent = text;
  $("#print").textContent = seal.sha256;
  $("#predicted").textContent = `${film.race.time_s.toFixed(3)} s`;
  const real = $("#actualtime");
  const { time_s } = site.raceDay;
  real.textContent = time_s ? `${time_s.toFixed(3)} s` : "We find out on race day.";
  real.classList.toggle("later", !time_s);
  $("#check").addEventListener("click", async () => {
    const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
    const code = [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
    $("#verdict").textContent = code === seal.sha256 ? "It matches. Not one letter has changed." : "It does not match. This text was changed.";
  });

  // Actual size: a bank card is 85.60 by 53.98 mm everywhere in the world.
  const dialog = $<HTMLDialogElement>("#real-size");
  const fit = $<HTMLInputElement>("#fit");
  const tiny = $<SVGSVGElement>("#tiny");
  tiny.querySelector("path")?.setAttribute("d", film.profile);
  fit.value = localStorage.getItem("px-per-mm") ?? "3.78";
  const draw = () => {
    const k = Number(fit.value);
    const bank = $("#bank");
    bank.style.width = `${85.6 * k}px`;
    bank.style.height = `${53.98 * k}px`;
    const upright = 204.3 * k > dialog.clientWidth - 64;
    tiny.setAttribute("viewBox", upright ? "-620 0 640 2043" : "0 0 2043 620");
    tiny.querySelector("path")?.setAttribute("transform", upright ? "rotate(90)" : "");
    tiny.style.width = `${(upright ? 64 : 204.3) * k}px`;
    tiny.style.height = `${(upright ? 204.3 : 62) * k}px`;
    localStorage.setItem("px-per-mm", fit.value);
  };
  fit.addEventListener("input", draw);
  $("#actual").addEventListener("click", () => (dialog.showModal(), draw()));
  dialog.querySelector(".close")?.addEventListener("click", () => dialog.close());
}

/** A visitor's name or logo on the car. Drawn here, on their device, and sent nowhere. */
function logo(): void {
  const input = $<HTMLInputElement>("#brand");
  const file = $<HTMLInputElement>("#file");
  const c = document.createElement("canvas");
  const send = () => dispatchEvent(new CustomEvent("film-logo", { detail: c }));
  const write = () => {
    c.width = 1024;
    c.height = 300;
    const g = c.getContext("2d");
    if (!g) return;
    g.fillStyle = "#fff";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.font = "900 170px Anybody";
    const text = (input.value.trim() || "Your name").toUpperCase();
    const k = Math.min(1, 980 / g.measureText(text).width);
    g.translate(512, 156);
    g.scale(k, k);
    g.fillText(text, 0, 0);
    send();
  };
  addEventListener("film-wants-logo", () => void document.fonts.load("900 170px Anybody").then(write));
  input.addEventListener("input", write);
  $("#logo").addEventListener("submit", (e) => e.preventDefault());
  file.addEventListener("change", () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    const img = new Image();
    const url = URL.createObjectURL(chosen);
    img.onload = () => {
      const w = img.naturalWidth || 600;
      const h = img.naturalHeight || 300;
      const k = Math.min(1024 / w, 380 / h);
      c.width = 1024;
      c.height = 380;
      c.getContext("2d")?.drawImage(img, 512 - (w * k) / 2, 190 - (h * k) / 2, w * k, h * k);
      URL.revokeObjectURL(url);
      send();
    };
    img.src = url;
  });
}
