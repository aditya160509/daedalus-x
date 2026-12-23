/** Pure presentation helpers; progress is solver iterations, not estimated wall time. */
export function suggestRunId(design: string, speed: number, fidelity: string, existing: string[]) {
  const prefix = `${design}_${speed}ms_${fidelity}`
    .toLowerCase()
    .replace(/[^a-z0-9_]/g, "_")
    .slice(0, 54);
  const taken = new Set(existing);
  let i = 1;
  while (taken.has(`${prefix}_${i}`)) i++;
  return `${prefix}_${i}`;
}
export function progressPercent(iteration: number | null, end: number | null) {
  return iteration != null && end != null && end > 0
    ? Math.max(0, Math.min(100, (iteration / end) * 100))
    : null;
}
export function elapsedSeconds(start: string | null, finish: string | null, now = Date.now()) {
  if (!start) return null;
  return Math.max(0, ((finish ? Date.parse(finish) : now) - Date.parse(start)) / 1000);
}

/** OpenFOAM log → initial residual per field per iteration (FoamPilot-style monitor). */
export function parseResiduals(log: string) {
  const series: Record<string, [number, number][]> = {};
  let iter = -1;
  for (const line of log.split("\n")) {
    const t = /^Time = ([\d.eE+-]+)/.exec(line);
    if (t) {
      iter = Number(t[1]);
      continue;
    }
    const r = /Solving for (\w+), Initial residual = ([\d.eE+-]+)/.exec(line);
    if (r && iter >= 0) {
      const v = Number(r[2]);
      if (v > 0) (series[r[1]] ??= []).push([iter, v]);
    }
  }
  return series;
}

/** Linear ETA from iteration rate; null until there is enough progress to defend it. */
export function etaSeconds(elapsed: number | null, percent: number | null) {
  if (elapsed == null || percent == null || percent < 2 || percent >= 100) return null;
  return (elapsed * (100 - percent)) / percent;
}

const STAGES: Record<string, string> = {
  surfaceFeatureExtract: "Finding the car's edges",
  blockMesh: "Filling the tunnel with cells",
  decomposePar: "Sharing the work between cores",
  snappyHexMesh: "Wrapping cells around the car",
  checkMesh: "Checking the cells",
  meshDiagnostics: "Checking the cells",
  restore0: "Setting the air speed",
  potentialFoam: "First guess of the flow",
  simpleFoam: "Solving the air",
  reconstruct: "Putting the pieces together",
  wallShearStress: "Measuring friction",
};

/** The solver's own log name, first line of `stage_log`, in words. */
export function stageName(stageLog: string): string | null {
  const name = /^log\.(\w+)/.exec(stageLog)?.[1];
  return name ? (STAGES[name] ?? name) : null;
}

/** Median duration of finished runs like this one; null when none has finished here. */
export function usualSeconds(
  jobs: readonly {
    kind: string;
    state: string;
    params: Record<string, unknown>;
    started_at: string | null;
    finished_at: string | null;
  }[],
  fidelity: string,
): number | null {
  const times = jobs
    .filter(
      (j) => j.kind === "cfd_run" && j.state === "succeeded" && j.params.fidelity === fidelity,
    )
    .flatMap((j) => elapsedSeconds(j.started_at, j.finished_at) ?? [])
    .toSorted((a, b) => a - b);
  return times.length ? times[Math.floor(times.length / 2)] : null;
}
