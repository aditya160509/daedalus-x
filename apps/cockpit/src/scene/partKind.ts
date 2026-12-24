/** Team paint. Change it here and every 3D view follows. */
export const TEAM_PAINT = "#0a7f8c";

/** What a part is made of, read from its group and CAD name. Every 3D view paints by this. */
export type PartKind = "body" | "wing" | "halo" | "helmet" | "tyre" | "metal" | "dense" | "nylon";

export function partKind(name: string): PartKind {
  if (/helmet/i.test(name)) return "helmet";
  if (/halo/i.test(name)) return "halo";
  if (/ballast|tungsten/i.test(name)) return "dense";
  if (/tether|carrier|guide/i.test(name)) return "nylon";
  if (/axle|bush|bearing/i.test(name) || name.startsWith("cartridge/")) return "metal";
  if (name.startsWith("wheels")) return "tyre";
  if (name.startsWith("front_wing") || name.startsWith("rear_wing")) return "wing";
  return "body";
}
