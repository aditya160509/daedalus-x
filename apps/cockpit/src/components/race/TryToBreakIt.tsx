"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowCounterClockwise, Warning } from "@phosphor-icons/react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Notes } from "@/components/ui/fold";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Slider } from "@/components/ui/slider";
import { Stat } from "@/components/ui/stat";
import { getPublishedField } from "@/lib/api/analysis";
import { raceWhatIf } from "@/lib/api/race";
import { fmt, fmtSec } from "@/lib/format";
import { type NominalInputs, useNominalRace } from "@/lib/nominal";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { cn } from "@/lib/utils";
import { change, nominalSetup, SLIDERS, toWhatIf } from "./tryToBreak";

const TITLE = "Try to break it";
const ABOUT =
  "Change the car and watch the prediction. When you leave the range the model was made for, it says so instead of guessing quietly.";

/** Hands-on panel for judges: five big sliders, one live answer, and an honest refusal. */
export function TryToBreakIt() {
  const nominal = useNominalRace();
  if (nominal.data) return <Sliders nominal={nominal.data} />;
  return (
    <Panel title={TITLE} description={ABOUT} bodyClassName="p-4 pt-3">
      {nominal.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {nominal.error.message}
        </p>
      ) : (
        <Skeleton className="h-96" />
      )}
    </Panel>
  );
}

function Sliders({ nominal }: { nominal: NominalInputs }) {
  const start = nominalSetup(nominal.car, nominal.reactionMeanS);
  const [setup, setSetup] = useState(start);
  const input = toWhatIf(useDebouncedValue(setup, 40));
  const answer = useQuery({
    queryKey: ["race-what-if", input],
    queryFn: () => raceWhatIf(input),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    gcTime: 30_000,
  });
  const field = useQuery({
    queryKey: ["published-field"],
    queryFn: getPublishedField,
    staleTime: Infinity,
  });
  const data = answer.data;
  const record = field.data?.best_car_s.find((row) => row.quantile === 0)?.time_s;
  const changed = SLIDERS.some(({ key }) => setup[key] !== start[key]);
  const trusted = data?.trust.ok ?? true;
  return (
    <Panel
      title={TITLE}
      description={ABOUT}
      actions={
        <>
          <Button variant="ghost" size="sm" disabled={!changed} onClick={() => setSetup(start)}>
            <ArrowCounterClockwise /> Reset
          </Button>
          <ProvenanceBadge value="predicted" />
        </>
      }
      bodyClassName="@container space-y-6 p-4 pt-3"
    >
      <div className="grid gap-x-14 gap-y-10 @3xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="space-y-7">
          {SLIDERS.map(({ key, label, unit, min, max, step, digits }) => (
            <div key={key}>
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-sm">{label}</span>
                <span className="figure text-xl font-semibold">
                  {setup[key].toFixed(digits)}
                  {unit && (
                    <span className="ml-1 font-sans text-xs font-normal text-muted-foreground">
                      {unit}
                    </span>
                  )}
                </span>
              </div>
              <Slider
                size="lg"
                aria-label={unit ? `${label}, ${unit}` : label}
                min={min}
                max={max}
                step={step}
                value={[setup[key]]}
                onValueChange={([value]) => {
                  if (value !== undefined) setSetup((now) => ({ ...now, [key]: value }));
                }}
              />
              {/* The mark sits where the nominal value is; the thumb covers 20 px of travel. */}
              <div className="relative h-4 text-xs text-text-3" aria-hidden>
                <span
                  className="absolute -translate-x-1/2 whitespace-nowrap before:mx-auto before:block before:h-1 before:w-px before:bg-text-3"
                  style={{
                    left: `clamp(2.5rem, ${((start[key] - min) / (max - min)) * 100}%, calc(100% - 2.5rem))`,
                  }}
                >
                  normal {start[key].toFixed(digits)}
                </span>
              </div>
            </div>
          ))}
        </div>
        <div className="space-y-8" aria-live="polite">
          {answer.isError ? (
            <p role="alert" className="text-sm text-destructive">
              {answer.error.message}
            </p>
          ) : !data ? (
            <Skeleton className="h-64" />
          ) : (
            <>
              <div className={cn("space-y-8 transition-opacity", !trusted && "opacity-55")}>
                <div>
                  <div className="text-xs text-muted-foreground">Race time over 20 m</div>
                  <div className="mt-2 flex items-baseline gap-2">
                    <span className="figure text-[4.5rem] leading-none font-semibold @xl:text-[6rem]">
                      {data.time_s == null ? "Stops" : fmtSec(data.time_s)}
                    </span>
                    {data.time_s != null && <span className="text-muted-foreground">s</span>}
                  </div>
                  <p className="mt-3 text-sm">
                    {data.delta_ms == null
                      ? "It never reaches the finish"
                      : change(data.delta_ms, 0, "ms", "slower than normal", "faster than normal")}
                  </p>
                </div>
                <Stat
                  size="lg"
                  label="Expected points against the World Finals field"
                  value={fmt(data.expected_points, 0)}
                  unit="pts"
                  hint={
                    <>
                      {change(
                        data.delta_points,
                        0,
                        "points",
                        "more than normal",
                        "fewer than normal",
                      )}
                      {data.rule_penalty_points > 0 &&
                        `, after losing ${fmt(data.rule_penalty_points, 0)} for breaking a rule`}
                    </>
                  }
                />
              </div>
              {!trusted ? (
                <div className="space-y-1.5 text-sm text-risk">
                  <p className="flex items-center gap-2 font-medium">
                    <Warning className="size-4 shrink-0" aria-hidden /> You broke it. Do not trust
                    this answer.
                  </p>
                  <ul className="space-y-1 pl-6">
                    {data.trust.reasons.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="max-w-prose text-xs leading-relaxed text-muted-foreground">
                  Inside the range the model was made for, but not yet checked against a real run.
                  {record != null && data.time_s != null && data.time_s < record && (
                    <span className="text-risk">
                      {" "}
                      It is quicker than the fastest World Finals 2026 car ({fmtSec(record)} s), so
                      it is probably too hopeful.
                    </span>
                  )}
                </p>
              )}
            </>
          )}
        </div>
      </div>
      {data && <Notes items={data.assumptions} />}
    </Panel>
  );
}
