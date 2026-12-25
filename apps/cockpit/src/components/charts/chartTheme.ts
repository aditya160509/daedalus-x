/** Read a design token (CSS custom property on :root) for chart styling. */
function token(name: string): string {
  if (typeof document === "undefined") return "#888";
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
}

export function chartTheme() {
  return {
    line: token("--border"),
    muted: token("--muted-foreground"),
    text: token("--foreground"),
    text2: token("--text-2"),
    brand: token("--brand"),
    ok: token("--ok"),
    risk: token("--risk"),
    popover: token("--popover"),
    lineStrong: token("--line-strong"),
    mono: token("--font-inter"),
  };
}
