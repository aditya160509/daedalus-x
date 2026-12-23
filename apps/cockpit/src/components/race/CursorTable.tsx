"use client";

import { Stat, StatRow } from "@/components/ui/stat";
import { Table } from "@/components/ui/table";
import type { TelemetryTrack } from "@/components/charts/TelemetryChart";
import { deltaReading, sampleAt } from "./raceMath";
import { EMPTY, fmt } from "@/lib/format";

function fmtReading(value: number | null): string {
  if (value == null) return EMPTY;
  return fmt(value, Math.abs(value) < 1 ? 2 : 1);
}

/** One row per channel: the value at the cursor and at the two markers. */
export function CursorTable({
  time,
  tracks,
  cursor,
  delta,
}: {
  time: number[];
  tracks: TelemetryTrack[];
  cursor: number;
  delta: { a: number; b: number };
}) {
  const dt = delta.b - delta.a;
  return (
    <div className="space-y-5 p-4 pt-3">
      <StatRow>
        <Stat label="At" value={cursor.toFixed(3)} unit="s" />
        <Stat size="sm" label="From A to B" value={(dt * 1000).toFixed(0)} unit="ms" />
      </StatRow>
      <Table aria-label="Values at the cursor">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1.5 text-left font-normal">
              Channel
            </th>
            <th scope="col" className="py-1.5 pl-2 text-right font-normal">
              Now
            </th>
            <th scope="col" className="py-1.5 pl-2 text-right font-normal">
              A
            </th>
            <th scope="col" className="py-1.5 pl-2 text-right font-normal">
              B
            </th>
          </tr>
        </thead>
        <tbody>
          {tracks.map((track) =>
            track.series.map((series) => {
              const now = sampleAt(cursor, time, series.values);
              const pair = deltaReading(delta.a, delta.b, time, series.values);
              return (
                <tr key={`${track.id}-${series.label}`} className="border-t border-border">
                  <th scope="row" className="py-2 text-left font-normal">
                    <span
                      className="mr-1.5 inline-block size-1.5 rounded-full align-middle"
                      style={{ background: series.color ?? track.color }}
                      aria-hidden
                    />
                    <span className="inline-block first-letter:uppercase">{series.label}</span>
                    <span className="ml-1 text-text-3">{track.unit}</span>
                  </th>
                  <td className="py-2 pl-2 text-right">{fmtReading(now)}</td>
                  <td className="py-2 pl-2 text-right text-muted-foreground">
                    {fmtReading(pair.a)}
                  </td>
                  <td className="py-2 pl-2 text-right text-muted-foreground">
                    {fmtReading(pair.b)}
                  </td>
                </tr>
              );
            }),
          )}
        </tbody>
      </Table>
      <p className="text-xs text-text-3">
        Drag A or B on the chart, or focus one and use the arrow keys.
      </p>
    </div>
  );
}
