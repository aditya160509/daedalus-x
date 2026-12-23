"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, selectClass } from "@/components/ui/field";
import { Panel, ProvenanceBadge, SegmentedControl } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";
import { listCfdRuns } from "@/lib/api/cfd";
import {
  getCandidateScore,
  listCandidateForecasts,
  listOracleAcquisitions,
  recordOracleAcquisition,
} from "@/lib/api/oracle";
import { designName } from "@/lib/names";

type Entry = Awaited<ReturnType<typeof listOracleAcquisitions>>[number];
const ACTIONS = [
  { value: "proceed", label: "Run it" },
  { value: "edit", label: "Change it" },
  { value: "veto", label: "Skip it" },
] as const;
type Score = Awaited<ReturnType<typeof getCandidateScore>>;

function AcquisitionChart({ rows }: { rows: Entry[] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 65, right: 24, top: 35, bottom: 44 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${v.toPrecision(3)} cm²`,
      },
      xAxis: {
        ...chartAxis(t),
        type: "category",
        data: rows.map((_, i) => i + 1),
        name: "Decision",
        nameLocation: "middle",
        nameGap: 26,
      },
      yAxis: { ...chartAxis(t), type: "value", name: "Expected gain, cm²" },
      series: [
        {
          type: "line",
          data: rows.map((row) => ({
            value: row.ei_m2 * 10000,
            itemStyle: { color: row.action === "veto" ? t.risk : t.brand },
          })),
          lineStyle: { color: t.brand },
        },
      ],
    };
  }, [rows]);
  return (
    <div
      ref={host}
      className="h-52 w-full"
      role="img"
      aria-label="Expected improvement at each recorded acquisition decision"
    />
  );
}

function ScoreChart({ data }: { data: Score }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const mean = data.predicted_cda_m2 * 10000;
    const sd = data.sd_m2 * 10000;
    const actual = data.actual_cda_m2 * 10000;
    return {
      animation: false,
      grid: { left: 63, right: 25, top: 35, bottom: 42 },
      tooltip: { ...chartTooltip(t), trigger: "axis" },
      xAxis: {
        ...chartAxis(t),
        type: "value",
        name: "Drag area, cm²",
        nameLocation: "middle",
        nameGap: 26,
        scale: true,
      },
      yAxis: { ...chartAxis(t), type: "category", data: ["Airflow", "Forecast"] },
      series: [
        {
          name: "Forecast ±1 SD",
          type: "line",
          symbol: "rect",
          symbolSize: [3, 10],
          data: [
            [mean - sd, 1],
            [mean + sd, 1],
          ],
          itemStyle: { color: t.muted },
          lineStyle: { color: t.muted, type: "dashed" },
        },
        {
          name: "CdA",
          type: "line",
          lineStyle: { opacity: 0 },
          symbol: "circle",
          symbolSize: 9,
          data: [
            [actual, 0],
            [mean, 1],
          ],
          itemStyle: { color: t.brand },
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-40 w-full"
      role="img"
      aria-label="Saved drag forecast compared with the accepted airflow run"
    />
  );
}

export function CampaignAnalysis({ unit }: { unit: number[] }) {
  const cache = useQueryClient();
  const history = useQuery({ queryKey: ["oracle-acquisition"], queryFn: listOracleAcquisitions });
  const candidates = useQuery({
    queryKey: ["oracle-candidate-forecasts"],
    queryFn: listCandidateForecasts,
  });
  const runs = useQuery({ queryKey: ["cfd-runs"], queryFn: listCfdRuns });
  const [reason, setReason] = useState("");
  const [action, setAction] = useState<Entry["action"]>("proceed");
  const [edited, setEdited] = useState("");
  const [design, setDesign] = useState("");
  const [run, setRun] = useState("");
  const decision = useMutation({
    mutationFn: recordOracleAcquisition,
    onSuccess: () => {
      setReason("");
      void cache.invalidateQueries({ queryKey: ["oracle-acquisition"] });
    },
  });
  const score = useQuery({
    queryKey: ["oracle-candidate-score", design, run],
    queryFn: () => getCandidateScore(design, run),
    enabled: Boolean(design && run),
    retry: false,
  });
  const edits = edited.split(",").map((v) => (v.trim() ? Number(v) : NaN));
  const editReady =
    edits.length === unit.length && edits.every((v) => Number.isFinite(v) && v >= 0 && v <= 1);
  const error = history.error ?? candidates.error ?? runs.error;
  const currentScore = score.data;
  const accepted = (runs.data ?? []).filter(
    (r) => r.acceptance === "accepted" && r.state === "succeeded",
  );
  return (
    <div className="grid items-start gap-3 xl:grid-cols-2">
      <Panel
        title="Do we agree with the optimiser?"
        description="Write down what you decided about its next test and why. Building CAD and running airflow are separate steps."
        bodyClassName="space-y-5 p-4 pt-3"
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            decision.mutate({
              action,
              unit,
              reason,
              edited_unit: action === "edit" ? edits : undefined,
            });
          }}
        >
          <SegmentedControl
            label="Decision"
            value={action}
            onChange={setAction}
            options={ACTIONS}
          />
          {action === "edit" && (
            <label htmlFor="oracle-edit-unit" className="grid gap-1.5 text-xs text-text-2">
              New position in each range, 0 to 1, separated by commas
              <Input
                id="oracle-edit-unit"
                value={edited}
                onChange={(e) => setEdited(e.target.value)}
                placeholder={unit.map((v) => v.toFixed(2)).join(", ")}
              />
            </label>
          )}
          <label htmlFor="oracle-decision-reason" className="grid gap-1.5 text-xs text-text-2">
            Why
            <Input
              id="oracle-decision-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={400}
            />
          </label>
          <Button
            type="submit"
            variant="secondary"
            disabled={
              unit.length === 0 ||
              reason.trim().length < 3 ||
              (action === "edit" && !editReady) ||
              decision.isPending
            }
          >
            Save decision
          </Button>
          {decision.error && (
            <p role="alert" className="text-xs text-destructive">
              {decision.error.message}
            </p>
          )}
        </form>
        {history.data?.length ? (
          <>
            <AcquisitionChart rows={history.data} />
            <ul className="text-xs">
              {history.data.toReversed().map((row) => (
                <li key={row.id} className="border-t border-border py-2.5">
                  <div className="flex flex-wrap justify-between gap-x-3 text-sm">
                    <span>{ACTIONS.find((a) => a.value === row.action)?.label}</span>
                    <time dateTime={row.created_at} className="text-xs text-text-3">
                      {new Date(row.created_at).toLocaleString("en-GB")}
                    </time>
                  </div>
                  <p className="text-muted-foreground">{row.reason}</p>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="text-xs text-muted-foreground">
            {history.isPending ? "Loading…" : "No decisions saved yet."}
          </p>
        )}
        {error && (
          <p role="alert" className="text-xs text-destructive">
            {error.message}
          </p>
        )}
      </Panel>
      <Panel
        title="Did airflow agree with the forecast?"
        description="Compares a study's drag forecast, saved before the run, with an accepted airflow run of the same shape."
        actions={currentScore && <ProvenanceBadge value={currentScore.provenance} />}
        bodyClassName="space-y-5 p-4 pt-3"
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Study design">
            <select
              className={selectClass}
              value={design}
              disabled={!candidates.data?.length}
              onChange={(e) => setDesign(e.target.value)}
            >
              <option value="">Choose…</option>
              {candidates.data?.map((id) => (
                <option key={id} value={id}>
                  {designName(id)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Accepted airflow run">
            <select
              className={selectClass}
              value={run}
              disabled={!accepted.length}
              onChange={(e) => setRun(e.target.value)}
            >
              <option value="">Choose…</option>
              {accepted.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {designName(r.run_id)}
                </option>
              ))}
            </select>
          </Field>
        </div>
        {!currentScore && !score.error && (
          <p className="text-xs text-muted-foreground">
            {design && run
              ? "Matching the run to the shape…"
              : candidates.data?.length === 0
                ? "Build a design as a CAD study first; its forecast is saved then."
                : accepted.length === 0
                  ? "No accepted airflow run yet. Run one in the Wind Tunnel."
                  : "Choose a study and its run."}
          </p>
        )}
        {score.error && (
          <p role="alert" className="text-xs text-destructive">
            {score.error.message}
          </p>
        )}
        {currentScore && (
          <>
            <Stat
              label={`Airflow minus forecast, at ${currentScore.speed_m_s} m/s`}
              value={((currentScore.actual_cda_m2 - currentScore.predicted_cda_m2) * 10000).toFixed(
                2,
              )}
              unit="cm²"
            />
            <ScoreChart data={currentScore} />
          </>
        )}
      </Panel>
    </div>
  );
}
