import type { DesignGeometry } from "@/lib/api/design";
import { partName } from "@/lib/names";

type Part = Pick<DesignGeometry["parts"][number], "label" | "volume_m3" | "centroid_m">;

export interface PartKind {
  name: string;
  count: number;
  volumeM3: number;
}

/** Left, right, front and rear copies of a wheel are one kind of part: same material, same density. */
const kindOf = (part: Part, sourceFile?: string) => {
  const name = partName(part.label, sourceFile);
  return / wheel$/i.test(name) ? "Wheel" : name;
};

/** Parts of the same kind added together, biggest first. */
export function groupParts(parts: readonly Part[], sourceFile?: string): PartKind[] {
  const kinds = new Map<string, PartKind>();
  for (const part of parts) {
    const name = kindOf(part, sourceFile);
    const kind = kinds.get(name) ?? { name, count: 0, volumeM3: 0 };
    kind.count += 1;
    kind.volumeM3 += part.volume_m3;
    kinds.set(name, kind);
  }
  return [...kinds.values()].toSorted((a, b) => b.volumeM3 - a.volumeM3);
}

/** Total mass and balance point; null until every kind has a density above zero. */
export function massBalance(
  parts: readonly Part[],
  sourceFile: string | undefined,
  densities: Readonly<Record<string, string>>,
): { massG: number; centreMm: number[] | null } | null {
  const masses = parts.map(
    (part) => part.volume_m3 * Number(densities[kindOf(part, sourceFile)] ?? Number.NaN),
  );
  if (masses.length === 0 || !masses.every((kg) => Number.isFinite(kg) && kg > 0)) return null;
  const total = masses.reduce((sum, kg) => sum + kg, 0);
  const centreMm = parts.every((part) => part.centroid_m != null)
    ? [0, 1, 2].map(
        (axis) =>
          (parts.reduce((sum, part, i) => sum + part.centroid_m![axis] * masses[i], 0) / total) *
          1000,
      )
    : null;
  return { massG: total * 1000, centreMm };
}
