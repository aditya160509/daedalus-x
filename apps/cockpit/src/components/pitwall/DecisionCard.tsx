"use client";

import { useQuery } from "@tanstack/react-query";
import { Flask } from "@phosphor-icons/react";
import { useState } from "react";
import { BuildNextControls } from "@/components/pitwall/BuildNextControls";
import { Notes } from "@/components/ui/fold";
import { Input } from "@/components/ui/input";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { getPointsPlan, type PointsPick, type PointsPlan } from "@/lib/api/oracle";
import { fmt, fmtCm2, fmtSec } from "@/lib/format";
import { unitLabel, variableName } from "@/lib/names";
import { cn } from "@/lib/utils";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { parseDensity, readableIds } from "./decision";

const UNITS: Record<string, string> = {
  front_wing_aoa: "deg",
  nose_height: "mm",
  rear_wing_chord: "mm",
};

const ALTERNATIVES = [
  { key: "fastest", label: "Fastest", why: "Lowest expected race time" },
  { key: "safest", label: "Safest", why: "Best result on a bad day" },
  { key: "lowest_drag", label: "Lowest drag", why: "What drag alone would pick" },
] as const;

function Alternative({ label, why, pick, same }: Omit<Row, "key">) {
  return (
    <tr className="border-t border-border">
      <th scope="row" className="py-2.5 pr-3 text-left font-normal" title={why}>
        {label}
      </th>
      {same ? (
        <td colSpan={3} className="py-2.5 text-right text-text-3">
          same design
        </td>
      ) : (
        <>
          <td className="py-2.5 pl-3 text-right text-muted-foreground">
            {fmtSec(pick.time_s.p50)} s
          </td>
          <td className="py-2.5 pl-3 text-right text-muted-foreground">
            {fmtCm2(pick.cda_mean_m2, 1)} cm²
          </td>
          <td className="py-2.5 pl-3 text-right">{fmt(pick.expected_points, 1)} pts</td>
        </>
      )}
    </tr>
  );
}
type Row = { key: string; label: string; why: string; pick: PointsPick; same: boolean };

function Decision({ plan }: { plan: PointsPlan }) {
  const pick = plan.recommended;
  return (
    <div className="grid gap-x-10 gap-y-7 @3xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
      <div className="min-w-0 space-y-7">
        <Stat
          size="lg"
          label={`${readableIds(pick.id, true)}, best of ${plan.candidates} compared`}
          value={fmt(pick.expected_points, 1)}
          unit="expected points"
          hint={`8 times in 10 it scores ${fmt(pick.points_p10, 0)} to ${fmt(pick.points_p90, 0)}`}
        />
        <p className="max-w-prose text-[0.9375rem] leading-relaxed text-balance">
          {readableIds(plan.decision.summary)}
        </p>
        <StatRow>
          {Object.entries(pick.params).map(([name, value]) => (
            <Stat
              key={name}
              size="sm"
              label={variableName(name)}
              value={fmt(value, name === "body_taper" ? 2 : 1)}
              unit={unitLabel(UNITS[name] ?? "")}
            />
          ))}
        </StatRow>
      </div>
      <div className="min-w-0 space-y-5">
        <StatRow>
          <Stat
            size="sm"
            label="Race time"
            value={fmtSec(pick.time_s.p50)}
            unit="s"
            hint={`${fmtSec(pick.time_s.p10, 2)} to ${fmtSec(pick.time_s.p90, 2)}`}
          />
          <Stat
            size="sm"
            label="Drag area"
            value={fmtCm2(pick.cda_mean_m2, 1)}
            unit="cm²"
            hint={`± ${fmtCm2(pick.cda_sd_m2)}`}
          />
          <Stat size="sm" label="Mass" value={fmt(pick.mass_kg * 1000, 1)} unit="g" />
        </StatRow>
        <table className="w-full text-xs">
          <caption className="pb-2 text-left text-muted-foreground">Other ways to choose</caption>
          <tbody>
            {ALTERNATIVES.map(({ key, label, why }) => (
              <Alternative
                key={key}
                label={label}
                why={why}
                pick={plan[key]}
                same={plan[key].id === pick.id}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** The headline decision: which design earns the most points, and what that beats. */
export function DecisionCard() {
  const [density, setDensity] = useState("");
  const parsed = useDebouncedValue(parseDensity(density), 300);
  const invalid = parseDensity(density) === undefined;
  const plan = useQuery({
    queryKey: ["points-plan", parsed ?? null],
    queryFn: () => getPointsPlan(parsed ?? null),
    enabled: parsed !== undefined,
    placeholderData: (previous) => previous,
    staleTime: 60_000,
  });
  const data = plan.data;
  return (
    <Panel
      title="What to build next"
      description="Every candidate is raced on paper against the World Finals 2026 field. The pick is the one that scores the most points on average, not the one with the least drag."
      actions={data && <ProvenanceBadge value={data.provenance} />}
      bodyClassName="@container p-4 pt-3"
    >
      {plan.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {plan.error.message}
        </p>
      ) : !data ? (
        <Skeleton className="h-72" />
      ) : (
        <div className="space-y-6" aria-busy={plan.isFetching}>
          {data.observations.synthetic > 0 && (
            <p className="flex items-start gap-2 text-xs text-risk">
              <Flask className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              Practice data. {data.observations.synthetic} of {data.observations.total} drag values
              are made up, so this shows the method. Do not build it yet.
            </p>
          )}
          <Decision plan={data} />
          <div className="flex flex-wrap items-start gap-x-12 gap-y-5">
            <BuildNextControls key={data.recommended.id} unit={data.recommended.unit} />
            <div className="grid gap-1.5 text-xs text-text-2">
              <label htmlFor="body-density">Body density, optional</label>
              <div className="flex flex-wrap items-center gap-3">
                <div className="relative w-36">
                  <Input
                    id="body-density"
                    inputMode="decimal"
                    placeholder="Not set"
                    value={density}
                    aria-invalid={invalid}
                    aria-describedby="body-density-hint"
                    onChange={(event) => setDensity(event.target.value)}
                    className="pr-12"
                  />
                  <span className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground">
                    kg/m³
                  </span>
                </div>
                <span
                  id="body-density-hint"
                  className={cn("max-w-72", invalid ? "text-destructive" : "text-text-3")}
                >
                  {invalid
                    ? "Enter a number up to 2000"
                    : parsed == null
                      ? "Weigh a block to let mass count. Until then every design weighs the same."
                      : "Lighter shapes now count."}
                </span>
              </div>
            </div>
          </div>
          <Notes items={data.assumptions} />
        </div>
      )}
    </Panel>
  );
}
