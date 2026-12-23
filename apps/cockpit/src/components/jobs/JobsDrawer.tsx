"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ListChecks as ListTodo } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Fold } from "@/components/ui/fold";
import { cancelJob, getJobLog, listJobs, startJob, type Job } from "@/lib/api/jobs";
import { LineChart } from "echarts/charts";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { elapsedSeconds, etaSeconds, parseResiduals, progressPercent, stageName } from "./jobMath";

echarts.use([LineChart]);

/** Initial residual per field on a log axis: the convergence monitor. */
function Residuals({ log }: { log: string }) {
  const series = parseResiduals(log);
  const names = Object.keys(series);
  const host = useECharts(() => {
    const t = chartTheme();
    const colors = [t.brand, t.risk, t.ok, "#a78bfa", "#f472b6", "#60a5fa", t.text2];
    return {
      animation: false,
      grid: { left: 44, right: 12, top: 24, bottom: 24 },
      legend: { top: 0, itemWidth: 10, itemHeight: 4, textStyle: { color: t.text2, fontSize: 12 } },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => v.toExponential(2),
      },
      xAxis: { type: "value", ...chartAxis(t), min: "dataMin" },
      yAxis: {
        type: "log",
        ...chartAxis(t),
        axisLabel: { formatter: (v: number) => v.toExponential(0), color: t.muted, fontSize: 12 },
      },
      series: names.map((n, i) => ({
        name: n,
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.2, color: colors[i % colors.length] },
        itemStyle: { color: colors[i % colors.length] },
        data: series[n],
      })),
    };
  }, [log]);
  if (!names.length) return null;
  return <div ref={host} className="h-44 w-full" />;
}

function LogTail({ job }: { job: Job }) {
  const [text, setText] = useState("");
  const [stage, setStage] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    let offset = 0;
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      try {
        const log = await getJobLog(job.id, offset);
        if (!active) return;
        offset = log.offset;
        setText((old) => (old + log.text).slice(-65536));
        setStage(log.stage_log);
        setProgress(progressPercent(log.iteration, log.end_time));
        setError("");
        if (log.has_more || job.state === "running" || job.state === "queued")
          timer = setTimeout(() => void read(), log.has_more ? 0 : 2000);
      } catch (e) {
        if (!active) return;
        setError(e instanceof Error ? e.message : "Cannot read job log");
        timer = setTimeout(() => void read(), 2000);
      }
    }
    void read();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [job.id, job.state]);
  const eta = etaSeconds(elapsedSeconds(job.started_at, job.finished_at), progress);
  const doing = stageName(stage);
  return (
    <div className="space-y-3">
      {job.state === "running" && (
        <div className="space-y-2">
          <p className="flex justify-between text-xs text-text-2">
            <span>{doing ?? "Getting ready"}</span>
            {progress != null && (
              <span className="tabular">
                {progress.toFixed(0)}%{eta != null && ` · about ${Math.ceil(eta / 60)} min left`}
              </span>
            )}
          </p>
          <Progress value={progress ?? 0} aria-label="Solver progress" />
        </div>
      )}
      <Residuals log={stage || text} />
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
      <Fold title="Solver log">
        <textarea
          readOnly
          aria-label="Solver log"
          className="h-48 w-full resize-y overflow-auto rounded-lg bg-background p-3 text-xs whitespace-pre-wrap text-muted-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring"
          value={stage || text || "Nothing written yet."}
        />
      </Fold>
    </div>
  );
}

const STATE: Record<Job["state"], { word: string; tone: string }> = {
  queued: { word: "Waiting", tone: "text-text-2" },
  running: { word: "Running", tone: "text-foreground" },
  succeeded: { word: "Finished", tone: "text-ok" },
  failed: { word: "Failed", tone: "text-destructive" },
  cancelled: { word: "Cancelled", tone: "text-text-3" },
};

function jobTitle(job: Job): string {
  if (typeof job.params.run === "string") return job.params.run;
  return {
    cfd_run: "Wind tunnel run",
    cfd_viz: "Flow pictures",
    geometry_import: "Car import",
    montecarlo_batch: "Race spread",
    oracle_benchmark: "Optimiser benchmark",
  }[job.kind];
}

function JobCard({ job, busy }: { job: Job; busy: boolean }) {
  const [expanded, setExpanded] = useState(job.state === "running");
  const [confirm, setConfirm] = useState(false);
  const cache = useQueryClient();
  const refresh = () => void cache.invalidateQueries({ queryKey: ["jobs"] });
  const cancel = useMutation({
    mutationFn: cancelJob,
    onSuccess: () => setConfirm(false),
    onSettled: refresh,
  });
  const start = useMutation({
    mutationFn: startJob,
    onSuccess: () => setExpanded(true),
    onSettled: refresh,
  });
  const elapsed = elapsedSeconds(job.started_at, job.finished_at);
  const open = job.state === "running" || job.state === "queued";
  const failure = start.error ?? cancel.error;
  return (
    <article className="space-y-3 rounded-lg bg-secondary p-3">
      <div className="flex items-center gap-3">
        <button
          type="button"
          aria-expanded={expanded}
          disabled={job.state === "queued"}
          onClick={() => setExpanded((v) => !v)}
          className="min-w-0 flex-1 rounded text-left outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="block truncate text-sm">{jobTitle(job)}</span>
          <span className="text-xs text-text-3">
            <span className={STATE[job.state].tone}>{STATE[job.state].word}</span>
            {" · "}
            {elapsed != null
              ? `${Math.floor(elapsed / 60)} min ${Math.round(elapsed % 60)} s`
              : `since ${new Date(job.created_at).toLocaleDateString(undefined, { day: "numeric", month: "short" })}`}
          </span>
        </button>
        {confirm ? (
          <>
            <Button variant="ghost" size="xs" onClick={() => setConfirm(false)}>
              Keep
            </Button>
            <Button
              variant="destructive"
              size="xs"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate(job.id)}
            >
              {cancel.isPending ? "Stopping…" : job.state === "running" ? "Stop it" : "Remove"}
            </Button>
          </>
        ) : (
          <>
            {open && (
              <Button variant="ghost" size="xs" onClick={() => setConfirm(true)}>
                {job.state === "running" ? "Stop" : "Remove"}
              </Button>
            )}
            {job.state === "queued" && (
              <Button
                size="xs"
                disabled={start.isPending || (busy && job.kind === "cfd_run")}
                title={busy ? "Wait for the running solver" : undefined}
                onClick={() => start.mutate(job.id)}
              >
                {start.isPending ? "Starting…" : "Start"}
              </Button>
            )}
          </>
        )}
      </div>
      {(job.error ?? failure) && job.state !== "cancelled" && (
        <p role="alert" className="text-xs text-destructive">
          {failure?.message ?? job.error}
        </p>
      )}
      {expanded && job.state !== "queued" && <LogTail key={`${job.id}:${job.state}`} job={job} />}
    </article>
  );
}

/** Running first, then waiting, then the past. */
const rank = (j: Job) => (j.state === "running" ? 0 : j.state === "queued" ? 1 : 2);

/** Global job tray: a popover from the header, so the workspace stays in view. */
export function JobsDrawer() {
  const [open, setOpen] = useState(false);
  const cache = useQueryClient();
  const jobs = useQuery({
    queryKey: ["jobs"],
    queryFn: listJobs,
    refetchInterval: (query) =>
      open || query.state.data?.some((j) => j.state === "running") ? 3000 : 30_000,
  });
  const seen = useRef(new Set<string>());
  useEffect(() => {
    for (const job of jobs.data ?? []) {
      if (job.kind === "cfd_run" && job.state === "succeeded" && !seen.current.has(job.id)) {
        seen.current.add(job.id);
        void cache.invalidateQueries({ queryKey: ["cfd-runs"] });
      }
    }
  }, [jobs.data, cache]);
  const running = jobs.data?.filter((j) => j.state === "running").length ?? 0;
  const waiting = jobs.data?.filter((j) => j.state === "queued").length ?? 0;
  const solving = jobs.data?.some((j) => j.state === "running" && j.kind === "cfd_run") ?? false;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger render={<Button variant="secondary" size="sm" />}>
        {running > 0 ? (
          <span aria-hidden className="size-2 animate-pulse rounded-full bg-ok" />
        ) : (
          <ListTodo />
        )}
        {running > 0 ? "Running" : "Runs"}
        {running === 0 && waiting > 0 && <span className="tabular text-text-2">{waiting}</span>}
      </PopoverTrigger>
      <PopoverContent className="flex max-h-[min(70dvh,40rem)] w-96 flex-col overflow-hidden p-0">
        <h2 className="px-4 pt-3 text-sm font-medium">Runs</h2>
        <div className="min-h-0 space-y-2 overflow-y-auto overscroll-contain p-3">
          {jobs.isPending && <div className="h-16 animate-pulse rounded-lg bg-secondary" />}
          {jobs.error && (
            <p role="alert" className="text-sm text-destructive">
              {jobs.error.message}
            </p>
          )}
          {jobs.data?.length === 0 && (
            <p className="p-1 text-sm text-muted-foreground">
              Nothing yet. Press New run to start one.
            </p>
          )}
          {jobs.data
            ?.toSorted((a, b) => rank(a) - rank(b))
            .map((job) => (
              <JobCard key={job.id} job={job} busy={solving} />
            ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
