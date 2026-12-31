import places from "../content/places.json";

/** The CSS matrix that lays a w by h rectangle onto four corners (left top, right top, right bottom, left bottom). */
export function onto(w: number, h: number, [a, b, c, d]: number[][]): string {
  const dx1 = b[0] - c[0], dx2 = d[0] - c[0], dx3 = a[0] - b[0] + c[0] - d[0];
  const dy1 = b[1] - c[1], dy2 = d[1] - c[1], dy3 = a[1] - b[1] + c[1] - d[1];
  const det = dx1 * dy2 - dx2 * dy1;
  const g = (dx3 * dy2 - dx2 * dy3) / det;
  const k = (dx1 * dy3 - dx3 * dy1) / det;
  const m = [b[0] - a[0] + g * b[0], d[0] - a[0] + k * d[0], a[0], b[1] - a[1] + g * b[1], d[1] - a[1] + k * d[1], a[1]];
  return `matrix3d(${[m[0] / w, m[3] / w, 0, g / w, m[1] / h, m[4] / h, 0, k / h, 0, 0, 1, 0, m[2], m[5], 0, 1].join(",")})`;
}

/** A visitor's name or logo on the side of the car, in the last picture of the films. Drawn here, sent nowhere. */
export function plate(canvas: HTMLCanvasElement, input: HTMLInputElement, file: HTMLInputElement, changed: () => void = () => undefined): (width: number, height: number) => void {
  const g = canvas.getContext("2d") as CanvasRenderingContext2D;
  const { width: w, height: h } = canvas;
  // Cut into the gold: a dark floor, and a thin light along its lower edge.
  const cut = (draw: () => void) => {
    g.clearRect(0, 0, w, h);
    g.save();
    g.translate(0, 5);
    g.globalAlpha = 0.55;
    g.filter = "brightness(0) invert(1) sepia(1) saturate(4) hue-rotate(-12deg)";
    draw();
    g.restore();
    draw();
    changed();
  };
  const write = () => {
    const text = (input.value.trim() || "Your name").toUpperCase();
    g.font = "800 170px 'Mona Sans Variable', sans-serif";
    const k = Math.min(1, (w - 60) / g.measureText(text).width);
    cut(() => {
      g.fillStyle = "#1c1005";
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.font = `800 ${170 * k}px 'Mona Sans Variable', sans-serif`;
      g.fillText(text, w / 2, h / 2 + 8);
    });
  };
  input.addEventListener("input", write);
  file.addEventListener("change", () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    const img = new Image();
    const url = URL.createObjectURL(chosen);
    img.onload = () => {
      const iw = img.naturalWidth || 600, ih = img.naturalHeight || 300;
      const k = Math.min((w - 40) / iw, (h - 24) / ih);
      cut(() => g.drawImage(img, (w - iw * k) / 2, (h - ih * k) / 2, iw * k, ih * k));
      URL.revokeObjectURL(url);
    };
    img.src = url;
  });
  void document.fonts.load("800 170px 'Mona Sans Variable'").then(write);
  return (width, height) => {
    canvas.style.transform = onto(w, h, places.plate.map(([x, y]) => [x * width, y * height]));
  };
}
