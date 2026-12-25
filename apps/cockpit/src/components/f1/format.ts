export const lapTime = (s: number | null | undefined): string => {
  if (s == null || !Number.isFinite(s)) return "no time";
  const m = Math.floor(s / 60);
  return `${m}:${(s - m * 60).toFixed(3).padStart(6, "0")}`;
};

export const signed = (v: number, digits = 3): string =>
  `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}`;

export const TYRES: Record<string, string> = {
  SOFT: "#ff4d4d",
  MEDIUM: "#ffd23f",
  HARD: "#f0f0f0",
  INTERMEDIATE: "#3ccf6e",
  WET: "#4a8dff",
  UNKNOWN: "#8a8a93",
};

/** A lap on the charts: its colour, and a dash when a team mate already has that colour. */
export interface LapStyle {
  label: string;
  colour: string;
  dashed: boolean;
}

/** Team colours come in very dark shades; lift those so they read on the dark sheet. */
export function readable(hex: string): string {
  const v = Number.parseInt(hex.slice(1), 16);
  if (!Number.isFinite(v)) return "#8a8f98";
  const rgb = [(v >> 16) & 255, (v >> 8) & 255, v & 255];
  const light = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255;
  const lift = Math.max(0, 0.38 - light) * 1.25;
  return `rgb(${rgb.map((c) => Math.round(c + (255 - c) * lift)).join(" ")})`;
}
