"use client";

import { MapTrifold } from "@phosphor-icons/react";
import { useQuery } from "@tanstack/react-query";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Notes } from "@/components/ui/fold";
import { EmptyState, Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { getPointsMap, type PointsMapMeta } from "@/lib/api/pointsMap";
import { variableName } from "@/lib/names";

type Patch = PointsMapMeta["patches"][number];
type Checked = NonNullable<PointsMapMeta["check"]>["patches"][number];

const at = (centre: readonly number[]) => centre.map((x) => (x * 1000).toFixed(0)).join(", ");
const signed = (value: unknown, digits: number) =>
  typeof value === "number" ? `${value > 0 ? "+" : ""}${value.toFixed(digits)}` : "-";

const patchColumns: DataColumn<Patch>[] = [
  { accessorKey: "group", header: "Part", cell: (c) => variableName(String(c.getValue())) },
  { id: "centre", header: "Centre x, y, z (mm)", cell: (c) => at(c.row.original.centre_m) },
  { id: "move", header: "Move", cell: (c) => (c.row.original.points > 0 ? "Out" : "In") },
  {
    id: "gain",
    accessorFn: (row) => Math.abs(row.points),
    header: "Points for 0.1 mm",
    meta: { numeric: true },
    cell: (c) => signed(c.getValue(), 2),
  },
];

const checkColumns: DataColumn<Checked>[] = [
  { accessorKey: "group", header: "Part", cell: (c) => variableName(String(c.getValue())) },
  {
    accessorKey: "predicted_cd_per_mm",
    header: "Map, Cd per mm",
    meta: { numeric: true },
    cell: (c) => signed(c.getValue(), 4),
  },
  {
    accessorKey: "measured_cd_per_mm",
    header: "Solved again",
    meta: { numeric: true },
    cell: (c) => signed(c.getValue(), 4),
  },
  { accessorKey: "result", header: "Result" },
];

/** What the points map says, and whether solving the moved patches again agreed with it. */
export function PointsMapPanel({ design }: { design: string }) {
  const map = useQuery({
    queryKey: ["points-map", design],
    queryFn: () => getPointsMap(design),
    retry: false,
  });
  const data = map.data;
  return (
    <Panel
      title="Points map"
      description="Race points gained by moving 1 cm² of the surface, on both sides of the car, by 0.1 mm."
      actions={data && <ProvenanceBadge value={data.provenance} />}
      bodyClassName="p-4 pt-3"
    >
      {map.isPending && <div className="h-48 animate-pulse rounded-lg bg-surface-2" />}
      {map.error && (
        <EmptyState icon={<MapTrifold />} title="No points map yet">
          {map.error.message}
        </EmptyState>
      )}
      {data && (
        <div className="space-y-6">
          <StatRow>
            <Stat
              label="Best areas gain up to"
              value={data.scale.range.toFixed(2)}
              unit="points"
              hint={`${Math.abs(data.scale.range * data.scale.ms_per_point).toFixed(2)} ms`}
            />
            <Stat
              label="Free to move"
              value={(data.scale.free_share * 100).toFixed(0)}
              unit="%"
              hint="of the surface points shown"
            />
            <Stat
              label="Solved again"
              value={
                data.check ? (data.check.state === "pass" ? "Agrees" : "Disagrees") : "Not yet"
              }
              tone={data.check ? (data.check.state === "pass" ? "ok" : "danger") : "risk"}
              hint={
                data.check?.state === "fail"
                  ? "Do not use this map to choose changes."
                  : "Strongest patches, moved and re-solved"
              }
            />
          </StatRow>
          {data.check ? (
            <DataTable data={data.check.patches} columns={checkColumns} label="Checked patches" />
          ) : (
            <DataTable data={data.patches} columns={patchColumns} label="Strongest patches" />
          )}
          <Notes items={data.assumptions} />
        </div>
      )}
    </Panel>
  );
}
