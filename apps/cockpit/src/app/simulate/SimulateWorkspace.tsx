"use client";

import { HOSTED, pollMs } from "@/lib/hosted";
import { useQuery } from "@tanstack/react-query";
import {
  Warning as AlertTriangle,
  CheckCircle as CheckCircle2,
  CircleDashed,
  Wind,
  XCircle,
} from "@phosphor-icons/react";
import dynamic from "next/dynamic";
import { useMemo } from "react";
import { JobsDrawer } from "@/components/jobs/JobsDrawer";
import { NewRunDialog } from "@/components/jobs/NewRunDialog";
import { DragBuildupChart } from "@/components/charts/DragBuildupChart";
import { ForceBars } from "@/components/charts/ForceBars";
import { HistoryChart } from "@/components/charts/HistoryChart";
import { EmptyState, Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { type CfdRunDetail, getCfdRun, listCfdRuns } from "@/lib/api/cfd";
import { getDragBuildup } from "@/lib/api/viz";
import { defaultRunId } from "@/lib/cfdRuns";
import { SERIES, SERIES_CYCLE } from "@/lib/colormap";
import { useSelectedRun } from "@/lib/runSelection";
import { useHydrated } from "@/lib/useHydrated";
import { cn } from "@/lib/utils";
import { AeroAnalysis } from "./AeroAnalysis";
import { MeshDiagnostics } from "./MeshDiagnostics";
import { GridStudyPanel } from "./GridStudyPanel";
import { Board, type BoardItem } from "@/components/board/Board";
import { RunPicker } from "@/components/shell/RunPicker";
import { PageBar, StatusBar, useTab, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";
import { fmtPrecise } from "@/lib/format";

/** The Forces tab has no 3D view, so the chart's linked marker plane has nothing to move. */
const ignoreMarker = () => undefined;

const TUNNEL_TABS = [
  { id: "flow", label: "Tunnel" },
  { id: "layers", label: "Flow lab" },
  { id: "analysis", label: "Analysis" },
  { id: "forces", label: "Forces" },
  { id: "convergence", label: "Convergence" },
  { id: "mesh", label: "Mesh" },
] as const;

// vtk.js is heavy: load it only when the 3D Flow tab opens.
const FlowTunnel3D = dynamic(() => import("./FlowTunnel3D").then((m) => m.FlowTunnel3D), {
  ssr: false,
  loading: () => <p className="p-4 text-xs text-muted-foreground">Loading particles…</p>,
});

const RHO = 1.204; // kg/m³, matches the case template
const CD_WINDOW = 200; // iterations used by the acceptance gate

export function SimulateWorkspace() {
  const runs = useQuery({
    queryKey: ["cfd-runs"],
    queryFn: listCfdRuns,
    refetchInterval: pollMs(15_000),
  });
  const [picked] = useSelectedRun();
  const runId =
    (picked && runs.data?.some((r) => r.run_id === picked) ? picked : null) ??
    defaultRunId(runs.data ?? []);
  const detail = useQuery({
    queryKey: ["cfd-run", runId],
    queryFn: () => (runId ? getCfdRun(runId) : Promise.reject(new Error("no run selected"))),
    enabled: runId != null,
    refetchInterval: (q) => (q.state.data?.state === "running" ? 10_000 : false),
  });

  const hydrated = useHydrated();

  return (
    <>
      {!detail.data && <PageBar title="Wind Tunnel" right={<RunActions />} />}
      {!hydrated ? (
        <div className="flex-1 animate-pulse rounded-lg bg-surface-2" />
      ) : runs.isError ? (
        <EmptyState icon={<AlertTriangle />} title="API unreachable">
          Start the API with <code className="font-mono">uv run daedalus-api</code>.
        </EmptyState>
      ) : runs.data?.length === 0 ? (
        <div className="flex min-h-0 flex-1">
          <EmptyState icon={<Wind />} title="No CFD runs yet">
            Import a design, then use New run to queue an approved case.
          </EmptyState>
        </div>
      ) : runs.data && runId == null ? (
        <div className="flex min-h-0 flex-1">
          <EmptyState icon={<XCircle />} title="No accepted run">
            Every solved run was rejected. Fix the mesh or solver gates before using a flow field as
            evidence.
          </EmptyState>
        </div>
      ) : detail.data ? (
        <RunView
          run={detail.data}
          hasViz={runs.data?.find((r) => r.run_id === runId)?.has_viz ?? false}
          runs={runs.data ?? []}
        />
      ) : (
        <div className="flex-1 animate-pulse rounded-lg bg-surface-2" />
      )}
    </>
  );
}

function RunActions() {
  return (
    <>
      <RunPicker />
      {!HOSTED && (
        <>
          <JobsDrawer />
          <NewRunDialog />
        </>
      )}
    </>
  );
}

function RunView({
  run,
  hasViz,
  runs,
}: {
  run: CfdRunDetail;
  hasViz: boolean;
  runs: { run_id: string; state: string }[];
}) {
  const [tab, setTab] = useTab(TUNNEL_TABS);
  const buildup = useQuery({
    queryKey: ["drag-buildup", run.run_id],
    queryFn: () => getDragBuildup(run.run_id),
    enabled: tab === "forces",
  });
  const { manifest, result, coefficients, residuals } = run;
  const U = manifest.reference.U_m_s;
  const A = manifest.reference.Aref_full_m2;
  const q = 0.5 * RHO * U * U;

  // While running, read the live Cd from the coefficient history (full-car Cd is
  // invariant to the half-model doubling because both force and Aref are halved).
  const cdSeries = useMemo(() => coefficients?.values.Cd ?? [], [coefficients]);
  const clSeries = coefficients?.values.Cl ?? [];
  const cd = result?.cd ?? cdSeries.at(-1) ?? null;
  const cl = result?.cl ?? clSeries.at(-1) ?? null;
  const iteration = result?.iterations ?? coefficients?.iteration.at(-1) ?? null;
  const maxIter = Number(manifest.config.max_iterations ?? NaN);

  const forces = useMemo(
    () =>
      Object.entries(result?.forces_n ?? {}).map(([name, f]) => ({
        name: name.replace("_", " "),
        pressure: f.pressure_drag_x,
        viscous: f.viscous_drag_x,
      })),
    [result],
  );
  const cdHistory = useMemo(
    () => [{ name: "Cd", values: cdSeries, color: SERIES.cyan }],
    [cdSeries],
  );
  const residualHistory = useMemo(
    () =>
      Object.entries(residuals?.values ?? {}).map(([k, v], i) => ({
        name: k.replace("_initial", ""),
        values: v,
        color: SERIES_CYCLE[i % SERIES_CYCLE.length],
      })),
    [residuals],
  );
  // Scale the Cd axis to the settled second half so oscillation is visible, not the transient.
  const cdRange = useMemo((): [number, number] | undefined => {
    const tail = cdSeries.slice(Math.floor(cdSeries.length / 2)).filter(Number.isFinite);
    if (tail.length < 2) return undefined;
    const lo = Math.min(...tail);
    const hi = Math.max(...tail);
    const pad = Math.max((hi - lo) * 0.25, Math.abs(hi) * 0.005);
    return [+(lo - pad).toPrecision(3), +(hi + pad).toPrecision(3)];
  }, [cdSeries]);
  const band = useMemo(() => {
    const last = coefficients?.iteration.at(-1);
    return last && last > CD_WINDOW
      ? { from: last - CD_WINDOW, label: `acceptance window · ${CD_WINDOW} it` }
      : undefined;
  }, [coefficients]);

  // Only an accepted run is evidence. Anything else is a preview: its numbers are greyed and
  // carry the reason, so the tunnel can still show the air without presenting numbers as proof.
  const accepted = result?.acceptance === "accepted";
  const previewReason = accepted
    ? undefined
    : (result?.reasons[0] ??
      (result ? `acceptance ${result.acceptance.replace("_", " ")}` : "not solved yet"));
  const numTone = accepted ? undefined : ("muted" as const);
  const status = [
    { label: "Cd", value: fmtPrecise(cd), tone: numTone, title: previewReason },
    {
      label: "CdA",
      value: cd == null ? "—" : `${(cd * A * 1e4).toFixed(2)} cm²`,
      tone: numTone,
      title: previewReason,
    },
    {
      label: "Drag",
      value: cd == null ? "—" : `${(cd * q * A).toFixed(3)} N`,
      tone: numTone,
      title: previewReason,
    },
    { label: "Cl", value: fmtPrecise(cl), tone: numTone, title: previewReason },
    { label: "Cells", value: result?.cells != null ? result.cells.toLocaleString() : "—" },
    {
      label: "Iter",
      value:
        iteration == null ? "—" : `${iteration}${Number.isFinite(maxIter) ? ` / ${maxIter}` : ""}`,
    },
    {
      label: "Status",
      value: result?.acceptance.replace("_", " ") ?? run.state,
      tone:
        result?.acceptance === "rejected"
          ? ("risk" as const)
          : result
            ? ("ok" as const)
            : undefined,
    },
  ];
  const forceItems: BoardItem[] = [
    {
      id: "component",
      title: "Drag by component",
      span: 7,
      height: 380,
      node: (
        <Panel
          title="Drag by component"
          actions={<ProvenanceBadge value="simulated" />}
          description="Full-car drag split into pressure and skin friction."
        >
          {forces.length ? <ForceBars data={forces} unit="N" /> : <Waiting />}
        </Panel>
      ),
    },
    {
      id: "acceptance",
      title: "Acceptance",
      span: 5,
      node: (
        <Panel title="Acceptance" bodyClassName="p-4">
          <Acceptance run={run} />
        </Panel>
      ),
    },
    {
      id: "buildup",
      title: "Drag build-up",
      span: 12,
      height: 400,
      node: (
        <Panel
          title="Drag build-up along the car"
          actions={<ProvenanceBadge value="simulated" />}
          description="Cumulative drag from nose to tail, per part."
        >
          {buildup.data?.wall_shear === "available" ? (
            <DragBuildupChart data={buildup.data} onMarker={ignoreMarker} />
          ) : buildup.data ? (
            <p className="p-4 text-xs text-muted-foreground">{buildup.data.instruction}</p>
          ) : buildup.error ? (
            <p className="p-4 text-xs text-destructive">{buildup.error.message}</p>
          ) : (
            <Waiting />
          )}
        </Panel>
      ),
    },
  ];
  const convergenceItems: BoardItem[] = [
    {
      id: "cd",
      title: "Drag convergence",
      span: 12,
      height: 380,
      node: (
        <Panel
          title="Drag convergence"
          description="Cd per iteration, axis fitted to the settled half (pinch to zoom). The shaded window identifies the final steady acceptance interval."
          actions={<ProvenanceBadge value="simulated" />}
        >
          {cdSeries.length > 1 && coefficients ? (
            <HistoryChart
              iteration={coefficients.iteration}
              series={cdHistory}
              yLabel="Cd"
              band={band}
              yRange={cdRange}
              ariaLabel="Drag coefficient against iteration"
              cursorGroup={`solver-${run.run_id}`}
            />
          ) : (
            <Waiting />
          )}
        </Panel>
      ),
    },
    {
      id: "residuals",
      title: "Residuals",
      span: 12,
      height: 380,
      node: (
        <Panel
          title="Residuals"
          actions={<ProvenanceBadge value="simulated" />}
          description="Initial residual per field, log scale."
        >
          {residuals && residuals.iteration.length > 1 ? (
            <HistoryChart
              iteration={residuals.iteration}
              series={residualHistory}
              yLabel="initial residual"
              log
              ariaLabel="Solver residuals against iteration"
              cursorGroup={`solver-${run.run_id}`}
            />
          ) : (
            <Waiting />
          )}
        </Panel>
      ),
    },
  ];
  const meshItems: BoardItem[] = [
    { id: "study", title: "Grid study", span: 12, node: <GridStudyPanel /> },
    ...(run.state === "succeeded"
      ? [
          {
            id: "diagnostics",
            title: "Mesh diagnostics",
            span: 12,
            node: <MeshDiagnostics key={run.run_id} runId={run.run_id} />,
          },
        ]
      : []),
    {
      id: "assumptions",
      title: "Case assumptions",
      span: 7,
      node: (
        <Panel
          title="Case assumptions"
          actions={<ProvenanceBadge value="estimated" />}
          bodyClassName="p-4"
        >
          <ul className="space-y-1.5 text-sm text-text-2">
            {manifest.assumptions.map((a) => (
              <li key={a} className="flex gap-2">
                <span className="mt-2 size-1 shrink-0 rounded-full bg-muted-foreground" />
                {a}
              </li>
            ))}
          </ul>
        </Panel>
      ),
    },
    {
      id: "pipeline",
      title: "Pipeline",
      span: 5,
      node: (
        <Panel
          title="Pipeline"
          actions={
            <ProvenanceBadge
              value="measured"
              title="Wall-clock timings recorded by the job runner"
            />
          }
          bodyClassName="p-0"
        >
          <ol className="divide-y text-sm">
            {(result?.steps ?? []).map((s) => (
              <li key={s.name} className="flex items-center gap-3 px-4 py-2">
                {s.returncode === 0 ? (
                  <CheckCircle2 className="size-4 text-ok" />
                ) : (
                  <XCircle className="size-4 text-danger" />
                )}
                <span className="font-mono text-xs">{s.name}</span>
                <span className="tabular ml-auto text-xs text-muted-foreground">
                  {s.seconds.toFixed(1)} s
                </span>
              </li>
            ))}
            {!result && (
              <li className="px-4 py-3 text-sm text-muted-foreground">Solver still running.</li>
            )}
          </ol>
        </Panel>
      ),
    },
  ];
  return (
    <>
      <WorkspaceTabs
        title="Wind Tunnel"
        tabs={TUNNEL_TABS}
        value={tab}
        onChange={setTab}
        right={<RunActions />}
      />
      <div className="flex-1 space-y-3 px-3 pb-3">
        {!accepted && tab !== "flow" && tab !== "layers" && (
          <p role="status" className="px-1 text-xs text-risk">
            Preview only, not evidence
            {previewReason && <span className="text-muted-foreground"> ({previewReason})</span>}
          </p>
        )}
        {tab === "flow" &&
          (hasViz ? (
            <div className="full-bleed -mx-3 -mb-3 min-h-[480px]">
              <FlowTunnel3D
                key={run.run_id}
                runId={run.run_id}
                acceptance={run.result?.acceptance ?? "not evaluated"}
                speed={manifest.reference.U_m_s}
              />
            </div>
          ) : (
            <EmptyState icon={<Wind className="size-5" />} title="No flow field for this run">
              Pick a solved run with flow data.
            </EmptyState>
          ))}
        {tab === "layers" && hasViz && (
          <div className="full-bleed -mx-3 -mb-3 min-h-[480px]">
            <FlowTunnel3D
              key={run.run_id}
              lab
              runId={run.run_id}
              acceptance={run.result?.acceptance ?? "not evaluated"}
              speed={manifest.reference.U_m_s}
              runs={runs
                .filter((r) => r.state === "succeeded" && r.run_id !== run.run_id)
                .map((r) => r.run_id)}
            />
          </div>
        )}
        {tab === "analysis" && <AeroAnalysis run={run} />}
        {tab === "forces" && <Board id="cfd-forces" items={forceItems} />}
        {tab === "convergence" && (
          <>
            {result?.acceptance_mode !== "averaged" && result?.cd_window_spread != null && (
              <div className="rounded-md border px-3 py-2 text-xs">
                <span className="font-medium">Steady Cd gate</span>
                <span
                  className={cn(
                    "ml-2 font-mono",
                    result.cd_window_spread <= 0.01 ? "text-ok" : "text-risk",
                  )}
                >
                  {(100 * result.cd_window_spread).toFixed(2)}% relative spread
                </span>
                <span className="ml-2 border-l border-dashed pl-2 text-muted-foreground">
                  Limit 1.00% over the final window
                </span>
              </div>
            )}

            <Board id="cfd-convergence" items={convergenceItems} />
          </>
        )}
        {tab === "mesh" && <Board id="cfd-mesh" items={meshItems} />}
      </div>
      {tab !== "flow" && tab !== "layers" && <StatusBar items={status} />}
    </>
  );
}

function Acceptance({ run }: { run: CfdRunDetail }) {
  const r = run.result;
  if (!r || run.state === "running")
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <CircleDashed className="size-4 animate-spin" /> Evaluated when the solver finishes.
      </p>
    );
  const rejected = r.acceptance === "rejected";
  const checks: Array<[string, boolean | null, string]> = [
    ["Mesh quality", r.mesh_ok, r.mesh_failures.join("; ") || "checkMesh passed"],
    [
      "Cd stable",
      r.cd_window_spread != null ? r.cd_window_spread <= 0.01 : null,
      r.cd_window_spread != null ? `spread ${(r.cd_window_spread * 100).toFixed(2)}%` : "—",
    ],
    [
      "Force sum",
      r.force_sum_check.relative_difference != null
        ? r.force_sum_check.relative_difference <= 1e-3
        : null,
      r.force_sum_check.relative_difference != null
        ? `Δ ${(r.force_sum_check.relative_difference * 100).toExponential(1)}%`
        : "—",
    ],
    ["Residual convergence", r.converged_by_residuals, r.converged_by_residuals ? "yes" : "no"],
  ];
  return (
    <div className="space-y-3">
      <div
        className={cn(
          "inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium",
          rejected
            ? "border-danger/40 text-danger"
            : r.acceptance === "accepted"
              ? "border-ok/40 text-ok"
              : "border-risk/40 text-risk",
        )}
      >
        {rejected ? <XCircle className="size-3.5" /> : <CheckCircle2 className="size-3.5" />}
        {r.acceptance.replace("_", " ")}
      </div>
      <ul className="space-y-2 text-sm">
        {checks.map(([name, ok, detail]) => (
          <li key={name} className="flex items-center gap-2">
            {ok == null ? (
              <CircleDashed className="size-4 text-muted-foreground" />
            ) : ok ? (
              <CheckCircle2 className="size-4 text-ok" />
            ) : (
              <XCircle className="size-4 text-danger" />
            )}
            <span>{name}</span>
            <span className="ml-auto truncate text-xs text-muted-foreground">{detail}</span>
          </li>
        ))}
      </ul>
      {r.reasons.length > 0 && (
        <ul className="space-y-1 border-t pt-3 text-xs text-text-2">
          {r.reasons.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Waiting() {
  return (
    <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
      No data yet
    </div>
  );
}
