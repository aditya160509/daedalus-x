"use client";

import { useQuery } from "@tanstack/react-query";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";
import { type Provenance } from "@/lib/api/client";
import { getOracleState } from "@/lib/api/oracle";
import { fmt, fmtCm2, fmtSec } from "@/lib/format";
import { useNominalRace } from "@/lib/nominal";

function Car({
  name,
  source,
  time,
  cda,
  children,
}: {
  name: string;
  source: Provenance;
  time: string;
  cda: string;
  children: string;
}) {
  return (
    <div className="min-w-0 flex-1 basis-44 space-y-3">
      <Stat label={name} value={time} unit="s" />
      <p className="text-sm">
        Drag area {cda} cm²
        <span className="block text-xs text-muted-foreground">{children}</span>
      </p>
      <div className="-ml-1.5">
        <ProvenanceBadge value={source} />
      </div>
    </div>
  );
}

/** Two predicted times appear in the app. They belong to two different cars; say so once, plainly. */
export function PredictedTimes() {
  const oracle = useQuery({ queryKey: ["oracle"], queryFn: getOracleState, staleTime: 60_000 });
  const nominal = useNominalRace();
  const best = oracle.data?.best;
  const race = nominal.data;
  const error = oracle.error ?? nominal.error;
  return (
    <Panel
      title="Two cars, two times"
      description="Mass, thrust, friction and track are the same for both. Only the drag area differs, and neither has been measured."
      bodyClassName="p-4 pt-3"
    >
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error.message}
        </p>
      ) : !best || !race ? (
        <Skeleton className="h-32" />
      ) : (
        <div className="flex flex-wrap gap-x-8 gap-y-6">
          <Car
            name="Optimiser's best design"
            source={oracle.data?.provenance === "synthetic" ? "synthetic" : "simulated"}
            time={fmtSec(best.race_time_s)}
            cda={fmtCm2(best.cda_m2, 1)}
          >
            Used on the Pit Wall
          </Car>
          <Car
            name="Default race car"
            source="estimated"
            time={fmtSec(race.timeS)}
            cda={fmt(race.car.cdaCm2, 1)}
          >
            Where the Race page starts
          </Car>
        </div>
      )}
    </Panel>
  );
}
