"use client";

import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { Input } from "@/components/ui/input";
import { type RaceBreakdown } from "@/lib/api/analysis";
import { cn } from "@/lib/utils";

const INPUT_LABEL: Record<string, string> = {
  mass: "Mass",
  cda: "Drag area",
  crr: "Rolling resistance",
  thrust: "Thrust",
  rho: "Air density",
};

const ms = (v: number) => `${v > 0 ? "+" : ""}${v.toFixed(1)}`;

/** Horizontal share bar with its number, for a short ranked list. */
function Loss({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div className="grid grid-cols-[8rem_1fr_4.5rem] items-center gap-3 text-sm">
      <dt>{label}</dt>
      <dd className="contents">
        <span className="h-1.5 rounded-full bg-secondary" aria-hidden>
          <span
            className="block h-full rounded-full bg-brand"
            style={{ width: `${(Math.max(0, value) / max) * 100}%` }}
          />
        </span>
        <span className="text-right">
          {value.toFixed(0)} <span className="text-xs text-muted-foreground">ms</span>
        </span>
      </dd>
    </div>
  );
}

/** Where the race time goes, what moves it, and what each unit of change is worth. */
export function BreakdownPanel({
  data,
  error,
  reactionMs,
  reactionInput,
  onReactionInput,
}: {
  data: RaceBreakdown | undefined;
  error: Error | null;
  reactionMs: number | null;
  reactionInput: string;
  onReactionInput: (value: string) => void;
}) {
  if (error) {
    return (
      <Panel title="Where does the time go?">
        <p role="alert" className="p-4 text-sm text-destructive">
          {error.message}
        </p>
      </Panel>
    );
  }
  if (!data) {
    return (
      <Panel title="Where does the time go?">
        <Skeleton className="m-4 h-48" />
      </Panel>
    );
  }
  const b = data.budget_ms;
  const widest = Math.max(
    ...data.tornado.map((r) => Math.max(Math.abs(r.low_ms), Math.abs(r.high_ms))),
    1e-9,
  );
  const x = data.exchange_rates;
  const losses = [
    { label: "Air drag", value: b.drag_ms },
    { label: "Mass over 50 g", value: b.mass_above_minimum_ms },
    { label: "Rolling", value: b.rolling_ms },
  ].toSorted((p, q) => q.value - p.value);
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      <Panel
        title="Where does the time go?"
        description="Each loss is switched off on its own and the race is run again. They overlap, so they do not add up."
        actions={<ProvenanceBadge value="predicted" />}
        bodyClassName="space-y-7 p-4 pt-3"
      >
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
          <Stat
            size="lg"
            label={reactionMs == null ? "Car time" : "Car and driver"}
            value={((b.car_time_ms + (reactionMs ?? 0)) / 1000).toFixed(3)}
            unit="s"
            hint={
              reactionMs == null
                ? "Without the driver's reaction"
                : `${(b.car_time_ms / 1000).toFixed(3)} s car, ${(reactionMs / 1000).toFixed(3)} s reaction`
            }
          />
          <label htmlFor="budget-reaction" className="grid w-40 gap-1.5 text-xs text-text-2">
            Measured reaction, ms
            <Input
              id="budget-reaction"
              type="number"
              min={0}
              step="any"
              placeholder="Optional"
              value={reactionInput}
              onChange={(event) => onReactionInput(event.target.value)}
            />
          </label>
        </div>
        <dl className="space-y-3">
          {losses.map((loss) => (
            <Loss key={loss.label} {...loss} max={Math.max(losses[0].value, 1e-9)} />
          ))}
        </dl>
      </Panel>
      <Panel
        title="What moves the time most?"
        description="Race time when each input is 10% lower or 10% higher."
        actions={<ProvenanceBadge value="predicted" />}
        bodyClassName="p-4 pt-3"
      >
        <table className="w-full text-sm">
          <thead className="text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="w-32 pb-2 text-left font-normal">
                Input
              </th>
              <th scope="col" className="pb-2 font-normal">
                <span className="sr-only">Effect on race time, </span>
                <span className="flex justify-between">
                  <span>faster</span>
                  <span>slower</span>
                </span>
              </th>
              <th scope="col" className="w-20 pb-2 text-right font-normal">
                10% less
              </th>
              <th scope="col" className="w-20 pb-2 text-right font-normal">
                10% more
              </th>
            </tr>
          </thead>
          <tbody>
            {data.tornado.map((r) => (
              <tr key={r.input} className="border-t border-border">
                <th scope="row" className="py-2.5 text-left font-normal">
                  {INPUT_LABEL[r.input] ?? r.input}
                </th>
                <td className="py-2.5" aria-hidden>
                  <span className="relative block h-2 rounded-full bg-secondary">
                    {[r.low_ms, r.high_ms].map((v, side) => (
                      <span
                        key={side === 0 ? "low" : "high"}
                        className={cn(
                          "absolute top-0 h-full",
                          v > 0 ? "rounded-r-full bg-risk" : "rounded-l-full bg-ok",
                        )}
                        style={{
                          left: v < 0 ? `${50 - (Math.abs(v) / widest) * 50}%` : "50%",
                          width: `${(Math.abs(v) / widest) * 50}%`,
                        }}
                      />
                    ))}
                  </span>
                </td>
                <td className="py-2.5 text-right">{ms(r.low_ms)}</td>
                <td className="py-2.5 text-right">
                  {ms(r.high_ms)} <span className="text-xs text-muted-foreground">ms</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
      <Panel
        title="What is each change worth?"
        description="For small changes around this car. Handy for the verbal presentation."
        actions={<ProvenanceBadge value="predicted" />}
        className="xl:col-span-2"
        bodyClassName="p-4 pt-3"
      >
        <StatRow>
          <Stat label="1 g more" value={ms(x.ms_per_gram)} unit="ms" />
          <Stat label="1 cm² more drag area" value={ms(x.ms_per_cm2_cda)} unit="ms" />
          <Stat label="0.001 more rolling" value={ms(x.ms_per_0p001_crr)} unit="ms" />
          <Stat label="1% more thrust" value={ms(x.ms_per_percent_thrust)} unit="ms" />
        </StatRow>
      </Panel>
    </div>
  );
}
