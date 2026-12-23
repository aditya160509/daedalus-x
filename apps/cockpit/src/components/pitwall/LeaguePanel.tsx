"use client";

import { useQuery } from "@tanstack/react-query";
import { Notes } from "@/components/ui/fold";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { getLeague, type League } from "@/lib/api/predictions";
import { fmt, fmtPct, fmtSec } from "@/lib/format";
import { designName } from "@/lib/names";
import { cn } from "@/lib/utils";

const signed = (value: number) => `${value > 0 ? "+" : ""}${fmt(value, 0)}`;

function Scored({ league }: { league: League }) {
  const hits = league.predictions.filter((row) => row.inside_interval).length;
  return (
    <div className="space-y-5">
      <Stat
        size="lg"
        label="Results inside the predicted range"
        value={`${hits} of ${league.scored}`}
        hint={`${fmtPct(league.inside_share)}% so far; an honest range should catch about ${fmtPct(league.nominal_level)}%`}
      />
      <StatRow>
        <Stat
          size="sm"
          label="Typical miss"
          value={fmt(league.mean_absolute_error_ms, 0)}
          unit="ms"
        />
        <Stat
          size="sm"
          label="Bias"
          value={league.bias_ms == null ? "—" : signed(league.bias_ms)}
          unit="ms"
          hint={league.bias_ms != null && league.bias_ms > 0 ? "car slower than said" : undefined}
        />
      </StatRow>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead className="text-muted-foreground">
            <tr>
              <th scope="col" className="py-1.5 text-left font-normal">
                Design
              </th>
              <th scope="col" className="py-1.5 pl-3 text-right font-normal">
                Predicted
              </th>
              <th scope="col" className="py-1.5 pl-3 text-right font-normal">
                Measured
              </th>
              <th scope="col" className="py-1.5 pl-3 text-right font-normal">
                Miss
              </th>
            </tr>
          </thead>
          <tbody>
            {league.predictions.slice(0, 8).map((row) => (
              <tr key={row.prediction_id} className="border-t border-border">
                <td className="py-2.5">{designName(row.design_id)}</td>
                <td className="py-2.5 pl-3 text-right text-muted-foreground">
                  {fmtSec(row.predicted_s)} s
                </td>
                <td className="py-2.5 pl-3 text-right">{fmtSec(row.measured_s)} s</td>
                <td
                  className={cn(
                    "py-2.5 pl-3 text-right whitespace-nowrap",
                    row.inside_interval ? "text-ok" : "text-destructive",
                  )}
                >
                  {signed(row.error_ms)} ms, {row.inside_interval ? "inside" : "outside"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Track record of locked predictions. With nothing scored it says so, never a zero. */
export function LeaguePanel() {
  const league = useQuery({ queryKey: ["prediction-league"], queryFn: getLeague });
  const data = league.data;
  return (
    <Panel
      title="Were we right?"
      description="Each prediction is locked before the run and compared with the first measured time entered for it."
      actions={data?.status === "scored" && <ProvenanceBadge value="measured" />}
      bodyClassName="p-4 pt-3"
    >
      {league.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {league.error.message}
        </p>
      ) : !data ? (
        <Skeleton className="h-32" />
      ) : data.status === "scored" ? (
        <div className="space-y-4">
          <Scored league={data} />
          <Notes title="How this is counted" items={data.assumptions} />
        </div>
      ) : (
        <div className="space-y-1.5">
          <p className="text-[0.9375rem]">No prediction has been tested yet.</p>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {data.awaiting_result > 0
              ? `${data.awaiting_result} locked and waiting. Race the car, then enter its time under Locked prediction.`
              : "Calibrate the model on the Race page and lock a prediction. After the run, its time is scored here."}
          </p>
        </div>
      )}
      {data != null && data.excluded_broken_seal > 0 && (
        <p className="mt-3 text-xs text-risk">
          {data.excluded_broken_seal} left out because the locked record was changed.
        </p>
      )}
    </Panel>
  );
}
