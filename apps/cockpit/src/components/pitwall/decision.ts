/** "design-40" → "design 40", in one id or inside a sentence from the server. */
export function readableIds(text: string, capital = false): string {
  const plain = text.replace(/\bdesign-(\d+)/g, "design $1");
  return capital ? plain.charAt(0).toUpperCase() + plain.slice(1) : plain;
}

/** Empty means not known (null); undefined means the text is not a usable density. */
export function parseDensity(text: string): number | null | undefined {
  if (text.trim() === "") return null;
  const value = Number(text);
  return Number.isFinite(value) && value > 0 && value <= 2000 ? value : undefined;
}
