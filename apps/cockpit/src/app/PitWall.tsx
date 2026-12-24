"use client";

import { lazy, Suspense } from "react";
import { useQuery } from "@tanstack/react-query";
import { SensitivityPanel } from "@/components/pitwall/SensitivityPanel";
import { BuildNextControls } from "@/components/pitwall/BuildNextControls";
import { TestPlannerPanel } from "@/components/pitwall/TestPlannerPanel";
import { DecisionCard } from "@/components/pitwall/DecisionCard";
import { LeaguePanel } from "@/components/pitwall/LeaguePanel";
import { PredictedTimes } from "@/components/pitwall/PredictedTimes";
import { RulesSummary } from "@/components/pitwall/RulesSummary";
import { AeroMap, ParetoFront } from "@/components/pitwall/PitCharts";
import { SealedReveal } from "@/components/pitwall/SealedReveal";
import { Board, type BoardItem } from "@/components/board/Board";
import { StatusBar, useTab, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { getOracleState } from "@/lib/api/oracle";
import { Stat, StatRow } from "@/components/ui/stat";
import { fmtCm2, fmtCount, fmtMs, fmtSec } from "@/lib/format";
import { unitLabel, variableName } from "@/lib/names";

const OptimizerBenchmark = lazy(() =>
  import("@/components/pitwall/OptimizerBenchmark").then((m) => ({
    default: m.OptimizerBenchmark,
  })),
);

const OracleDiagnostics = lazy(() =>
  import("@/components/pitwall/OracleDiagnostics").then((m) => ({ default: m.OracleDiagnostics })),
);
const CampaignAnalysis = lazy(() =>
  import("@/components/pitwall/CampaignAnalysis").then((m) => ({ default: m.CampaignAnalysis })),
);
const TABS = [
  { id: "overview", label: "Overview" },
  { id: "oracle", label: "Optimiser" },
  { id: "sensitivity", label: "Sensitivity" },
  { id: "test-planner", label: "Test planner" },
] as const;

export function PitWall() {
  const [tab, setTab] = useTab(TABS);
  const q = useQuery({ queryKey: ["oracle"], queryFn: getOracleState, staleTime: 60_000 });
  const s = q.data;
  const prov = s?.provenance === "synthetic" ? "synthetic" : "simulated";
  const gain = s ? s.best.race_time_s - s.next.race_time_s : 0;

  const status = s
    ? [
        {
          label: "Optimiser's best design",
          value: `${fmtSec(s.best.race_time_s)} s at ${fmtCm2(s.best.cda_m2, 1)} cm²`,
          title: "Not the car the Race page starts with, which has its own drag area",
        },
        { label: "Drag results", value: fmtCount(s.observations.length) },
        {
          label: "Data",
          value: s.provenance === "synthetic" ? "synthetic, for practice" : "accepted CFD",
          tone: s.provenance === "synthetic" ? ("risk" as const) : undefined,
        },
      ]
    : [];

  const overview: BoardItem[] = [
    { id: "decision", title: "What to build next", span: 12, node: <DecisionCard /> },
    {
      id: "next",
      title: "Next airflow test",
      span: 6,
      node: (
        <Panel
          title="Next airflow test"
          description="The design that should teach the drag model the most. It is a test to run, not the car to build."
          actions={s && <ProvenanceBadge value={prov} />}
          bodyClassName="space-y-6 p-4 pt-3"
        >
          {s ? (
            <>
              <StatRow>
                {s.variables.map((v) => (
                  <Stat
                    key={v.name}
                    size="sm"
                    label={variableName(v.name)}
                    value={s.next.params[v.name].toFixed(v.unit ? 1 : 2)}
                    unit={unitLabel(v.unit)}
                  />
                ))}
                <Stat
                  size="sm"
                  label="Expected drag area"
                  value={fmtCm2(s.next.cda_m2, 1)}
                  unit="cm²"
                  hint={`± ${fmtCm2(s.next.cda_sd_m2)}, about ${fmtMs(gain)} ms ${gain >= 0 ? "faster" : "slower"}`}
                />
              </StatRow>
              <BuildNextControls
                key={s.next.unit.join(",")}
                unit={s.next.unit}
                variant="secondary"
              />
            </>
          ) : (
            <Skeleton className="h-40" />
          )}
        </Panel>
      ),
    },
    { id: "times", title: "Two cars, two times", span: 6, node: <PredictedTimes /> },
    { id: "legal", title: "Is it legal?", span: 6, node: <RulesSummary /> },
    { id: "league", title: "Were we right?", span: 3, node: <LeaguePanel /> },
    {
      id: "sealed",
      title: "Locked prediction",
      span: 3,
      node: (
        <Panel
          title="Locked prediction"
          description="The newest race time the team committed to before running the car."
        >
          <SealedReveal />
        </Panel>
      ),
    },
  ];
  const oracle: BoardItem[] = [
    {
      id: "map",
      title: "Drag map",
      span: 12,
      height: 560,
      node: (
        <Panel
          title="Drag map"
          description="Front wing angle against body taper, with the other two sizes held at the best design. White dots are results so far, the star is the next test."
          actions={s && <ProvenanceBadge value={prov} />}
          bodyClassName="p-3"
        >
          {s ? <AeroMap s={s} /> : <Skeleton className="size-full" />}
        </Panel>
      ),
    },
    {
      id: "pareto",
      title: "Low drag or sure drag?",
      span: 12,
      height: 440,
      node: (
        <Panel
          title="Low drag or sure drag?"
          description="Each dot is a design nothing else beats on both predicted drag and how sure the model is. The green one has the best time in 9 runs out of 10, with assumed run-to-run changes."
          actions={<ProvenanceBadge value="predicted" />}
          bodyClassName="p-3"
        >
          <ParetoFront />
        </Panel>
      ),
    },
    {
      id: "campaign",
      title: "Your decisions",
      span: 12,
      node: (
        <Suspense fallback={<Skeleton className="h-80" />}>
          <CampaignAnalysis key={s?.next.unit.join(",") ?? "loading"} unit={s?.next.unit ?? []} />
        </Suspense>
      ),
    },
    {
      id: "validation",
      title: "Model checks",
      span: 12,
      node: (
        <Suspense fallback={<Skeleton className="h-80" />}>
          <OracleDiagnostics />
        </Suspense>
      ),
    },
    {
      id: "benchmark",
      title: "Optimiser benchmark",
      span: 12,
      node: (
        <Suspense fallback={<Skeleton className="h-80" />}>
          <OptimizerBenchmark />
        </Suspense>
      ),
    },
  ];

  return (
    <>
      <WorkspaceTabs title="Pit Wall" tabs={TABS} value={tab} onChange={setTab} />
      <div className="flex-1 px-3 pb-3">
        {q.error && (
          <p role="alert" className="pb-3 text-xs text-destructive">
            {q.error.message}
          </p>
        )}
        {tab === "overview" && <Board id="pitwall" items={overview} />}
        {tab === "oracle" && <Board id="oracle" items={oracle} />}
        {tab === "sensitivity" && <SensitivityPanel />}
        {tab === "test-planner" && <TestPlannerPanel />}
      </div>
      <StatusBar items={status} />
    </>
  );
}
