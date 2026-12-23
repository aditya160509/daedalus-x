/** Pure layout rules for a customisable board: order, width in twelfths, height and hidden panels. */

export interface PanelLayout {
  id: string;
  span: number;
  /** Fixed height in pixels, or null to fit the content. */
  height: number | null;
  hidden: boolean;
}

export interface PanelDefault {
  id: string;
  span: number;
  height?: number;
}

const MIN_SPAN = 3;
export const COLUMNS = 12;
const MIN_HEIGHT = 180;
const MAX_HEIGHT = 1400;

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

export const clampSpan = (span: number) => clamp(Math.round(span), MIN_SPAN, COLUMNS);
export const clampHeight = (height: number) => clamp(Math.round(height), MIN_HEIGHT, MAX_HEIGHT);

/** Merge what was saved with what the page offers now: unknown ids go, new panels are appended. */
export function mergeLayout(defaults: readonly PanelDefault[], raw: string): PanelLayout[] {
  const base = defaults.map((panel) => ({
    id: panel.id,
    span: panel.span,
    height: panel.height ?? null,
    hidden: false,
  }));
  let saved: unknown;
  try {
    saved = JSON.parse(raw || "[]");
  } catch {
    return base;
  }
  if (!Array.isArray(saved)) return base;
  const kept: PanelLayout[] = [];
  for (const entry of saved as Partial<PanelLayout>[]) {
    const known = base.find((panel) => panel.id === entry?.id);
    if (!known || kept.some((panel) => panel.id === known.id)) continue;
    kept.push({
      id: known.id,
      span: Number.isFinite(entry.span) ? clampSpan(entry.span!) : known.span,
      height:
        known.height != null && Number.isFinite(entry.height)
          ? clampHeight(entry.height!)
          : known.height,
      hidden: entry.hidden === true,
    });
  }
  return [...kept, ...base.filter((panel) => !kept.some((other) => other.id === panel.id))];
}
