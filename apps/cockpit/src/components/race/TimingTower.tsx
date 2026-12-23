"use client";

import { Panel } from "@/components/ui/primitives";
import { designName } from "@/lib/names";
import { cn } from "@/lib/utils";
import { clampedSampleAt, miniSectorTimes, type DistanceTrace } from "./raceMath";

const PARTS = 8;

interface Car {
  lane: "A" | "B";
  name: string;
  time: number | null;
  parts: (number | null)[];
  rival: (number | null)[] | null;
  distance: number;
}

/** Eight equal parts of the track. A part stays empty until the car has really finished it. */
function Parts({ car, done }: { car: Car; done: number }) {
  return (
    <ol className="grid grid-cols-8 gap-1">
      {car.parts.map((time, i) => {
        const finished = time !== null && i < done;
        const rival = car.rival?.[i] ?? null;
        const quicker = finished && rival !== null && time < rival;
        return (
          <li key={i} className="min-w-0 space-y-1.5" aria-label={`Part ${i + 1} of ${PARTS}`}>
            <span
              className={cn(
                "block h-1.5 rounded-full",
                !finished ? "bg-secondary" : quicker ? "bg-ok" : "bg-text-3",
              )}
            />
            <span className={cn("block text-xs", quicker ? "text-ok" : "text-muted-foreground")}>
              {finished ? (time * 1000).toFixed(0) : "\u00a0"}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/** Live order of the two cars, with the time each part of the track took in milliseconds. */
export function TimingTower({
  primary,
  ghost,
  lengthM,
  primaryTime,
  ghostTime,
  cursor,
  primaryName = "Our car",
  ghostName = "Other car",
}: {
  primary: DistanceTrace;
  ghost: DistanceTrace | null;
  lengthM: number;
  primaryTime: number | null;
  ghostTime: number | null;
  cursor?: number;
  primaryName?: string;
  ghostName?: string;
}) {
  const a = miniSectorTimes(primary, lengthM, PARTS);
  const b = ghost ? miniSectorTimes(ghost, lengthM, PARTS) : null;
  const distance = (trace: DistanceTrace) =>
    cursor === undefined
      ? (trace.position.at(-1) ?? 0)
      : (clampedSampleAt(cursor, trace.time, trace.position) ?? 0);
  const cars: Car[] = [
    {
      lane: "A" as const,
      name: designName(primaryName),
      time: primaryTime,
      parts: a,
      rival: b,
      distance: distance(primary),
    },
    ...(ghost && b
      ? [
          {
            lane: "B" as const,
            name: ghostName,
            time: ghostTime,
            parts: b,
            rival: a,
            distance: distance(ghost),
          },
        ]
      : []),
  ].toSorted((x, y) => {
    const difference = y.distance - x.distance;
    return cursor !== undefined && Math.abs(difference) > 1e-6
      ? difference
      : (x.time ?? Infinity) - (y.time ?? Infinity);
  });
  const lead = Math.min(...cars.map((car) => car.time ?? Infinity));
  const waiting = cursor !== undefined && cars.every((car) => car.distance < 1e-6);
  return (
    <Panel
      title="Who is ahead?"
      description="The track is split into eight equal parts. Each shows its time in milliseconds once the car has finished it, green where that car was quicker."
      bodyClassName="space-y-7 p-4 pt-3"
    >
      {cars.map((car, index) => {
        const crossed = cursor === undefined || (car.time !== null && cursor >= car.time);
        const done = crossed
          ? PARTS
          : Math.min(PARTS, Math.floor((car.distance / lengthM) * PARTS + 1e-7));
        const behind = crossed
          ? car.time === null || car.time === lead
            ? null
            : `${((car.time - lead) * 1000).toFixed(0)} ms behind`
          : index === 0
            ? null
            : `${(cars[0].distance - car.distance).toFixed(2)} m behind`;
        return (
          <div key={car.lane} className="space-y-3">
            <div className="flex items-baseline justify-between gap-4">
              <span className="min-w-0 truncate text-sm" title={car.name}>
                {!waiting && <span className="mr-2 text-text-3">{index + 1}</span>}
                {car.name}
                {behind && !waiting && (
                  <span className="ml-2 text-xs text-muted-foreground">{behind}</span>
                )}
              </span>
              <span className="figure shrink-0 text-xl font-semibold">
                {crossed
                  ? car.time === null
                    ? "Did not finish"
                    : car.time.toFixed(3)
                  : car.distance.toFixed(1)}
                <span className="ml-1 font-sans text-xs font-normal text-muted-foreground">
                  {crossed ? (car.time === null ? "" : "s") : "m"}
                </span>
              </span>
            </div>
            <Parts car={car} done={done} />
          </div>
        );
      })}
      {waiting && <p className="text-xs text-muted-foreground">Press play to start the race.</p>}
    </Panel>
  );
}
