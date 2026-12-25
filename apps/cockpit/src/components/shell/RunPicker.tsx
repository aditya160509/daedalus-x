"use client";

import { useQuery } from "@tanstack/react-query";
import { listCfdRuns } from "@/lib/api/cfd";
import { defaultRunId } from "@/lib/cfdRuns";
import { useSelectedRun } from "@/lib/runSelection";
import { pollMs } from "@/lib/hosted";

/** Header picker for the CFD run every workspace reads. Its values are CFD solver results. */
export function RunPicker() {
  const runs = useQuery({
    queryKey: ["cfd-runs"],
    queryFn: listCfdRuns,
    refetchInterval: pollMs(15_000),
  });
  const [picked, setPicked] = useSelectedRun();
  const list = runs.data ?? [];
  if (runs.isPending) return <span className="h-7 w-40 animate-pulse rounded-md bg-surface-2" />;
  if (list.length === 0) return null;
  const current = list.some((r) => r.run_id === picked) ? picked : defaultRunId(list);
  return (
    <div className="flex min-w-0 items-center gap-1.5">
      <select
        aria-label="CFD run"
        value={current ?? ""}
        onChange={(e) => setPicked(e.target.value)}
        className="h-8 max-w-24 min-w-0 px-2.5 text-sm sm:max-w-40 xl:max-w-56"
      >
        {list.map((r) => (
          <option key={r.run_id} value={r.run_id}>
            {r.run_id}
          </option>
        ))}
      </select>
    </div>
  );
}
