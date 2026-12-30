import { site } from "./content";

const $ = <T extends Element = HTMLElement>(q: string): T => document.querySelector<T>(q) as T;
const make = (tag: string, cls: string, text = "") => {
  const e = document.createElement(tag);
  e.className = cls;
  e.textContent = text;
  return e;
};

export function fillPage(base: string): void {
  for (const p of site.team) {
    const row = make("li", "");
    if (p.photo) {
      const img = new Image();
      Object.assign(img, { src: base + p.photo, alt: p.name, loading: "lazy" });
      row.append(img);
    }
    row.append(make("h3", "", p.name || p.role), make("p", "body", p.role));
    $("#people").append(row);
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

  void data(base);
  logo();
}

async function data(base: string): Promise<void> {
  const [film, seal] = await Promise.all(["film.json", "promise.json"].map((f) => fetch(`${base}film/${f}`).then((r) => r.json())));
  const text: string = seal.text;
  $("#note").textContent = text;
  $("#print").textContent = seal.sha256;
  $("#predicted").textContent = film.race.time_s.toFixed(3);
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
    g.font = "800 170px 'Mona Sans Variable'";
    const text = (input.value.trim() || "Your name").toUpperCase();
    const k = Math.min(1, 980 / g.measureText(text).width);
    g.translate(512, 156);
    g.scale(k, k);
    g.fillText(text, 0, 0);
    send();
  };
  addEventListener("film-wants-logo", () => void document.fonts.load("800 170px 'Mona Sans Variable'").then(write));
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
