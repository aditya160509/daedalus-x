"use client";

import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { listCfdRuns } from "@/lib/api/cfd";
import { listCalibrationStudies } from "@/lib/api/data";
import { listDesigns } from "@/lib/api/design";
import { createPersistedStore } from "@/lib/persistedStore";

const EMPTY = "";
const snapshotSchema = z.object({
  at: z.string(),
  designs: z.array(z.object({ id: z.string(), areaCm2: z.number() })),
  runs: z.array(z.object({ id: z.string(), cd: z.number(), speed: z.number() })),
  studies: z.array(z.object({ id: z.string(), observations: z.number(), heldOut: z.number() })),
});
const store = createPersistedStore<string>({
  key: "daedalus.demo.snapshot.v1",
  event: "daedalus:demo-snapshot",
  decode: (raw) => raw,
  encode: (snapshot) => snapshot,
  fallback: EMPTY,
});

export function FrozenDemo() {
  const stored = store.use();
  const capture = useMutation({
    mutationFn: async () => {
      const [designs, runs, studies] = await Promise.all([
        listDesigns(),
        listCfdRuns(),
        listCalibrationStudies(),
      ]);
      const snapshot = {
        at: new Date().toISOString(),
        designs: designs
          .slice(0, 12)
          .map((d) => ({ id: d.design_id, areaCm2: d.frontal_area_m2 * 10000 })),
        runs: runs
          .flatMap((r) =>
            r.state === "succeeded" && r.acceptance === "accepted" && r.cd != null
              ? [{ id: r.run_id, cd: r.cd, speed: r.speed_m_s }]
              : [],
          )
          .slice(0, 12),
        studies: studies
          .slice(0, 12)
          .map((s) => ({ id: s.study_id, observations: s.n_runs, heldOut: s.n_held_out })),
      };
      store.write(JSON.stringify(snapshot));
    },
  });
  const snapshot = (() => {
    try {
      const parsed = snapshotSchema.safeParse(JSON.parse(stored || "null"));
      return parsed.success ? parsed.data : null;
    } catch {
      return null;
    }
  })();
  return (
    <div className="h-full overflow-y-auto p-4">
      <div className="mx-auto max-w-5xl space-y-4">
        <header className="flex flex-wrap items-end justify-between gap-3 border-b pb-3">
          <div>
            <h1 className="text-lg font-semibold">Frozen engineering demo</h1>
            <p className="text-xs text-muted-foreground">
              {snapshot
                ? `Saved snapshot · ${new Date(snapshot.at).toLocaleString()}`
                : "Capture stored results once to use this view without a solver or WebGL."}
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={capture.isPending}
            onClick={() => capture.mutate()}
          >
            {capture.isPending
              ? "Reading stored results…"
              : snapshot
                ? "Refresh snapshot"
                : "Capture stored results"}
          </Button>
        </header>
        {capture.error && (
          <p role="alert" className="text-xs text-destructive">
            {capture.error.message}
          </p>
        )}
        {snapshot && (
          <div className="grid gap-3 lg:grid-cols-3">
            <Panel
              title="Imported designs"
              actions={<ProvenanceBadge value="estimated" />}
              bodyClassName="p-3"
            >
              {snapshot.designs.length ? (
                <ul className="divide-y text-xs">
                  {snapshot.designs.map((item) => (
                    <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2">
                      <span>{item.id}</span>
                      <span className="font-mono">{item.areaCm2.toFixed(2)} cm²</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted-foreground">No designs in the snapshot.</p>
              )}
            </Panel>
            <Panel
              title="Accepted CFD"
              actions={<ProvenanceBadge value="simulated" />}
              bodyClassName="p-3"
            >
              {snapshot.runs.length ? (
                <ul className="divide-y text-xs">
                  {snapshot.runs.map((item) => (
                    <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2">
                      <span>{item.id}</span>
                      <span className="font-mono">
                        Cd {item.cd.toFixed(4)} · {item.speed} m/s
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted-foreground">No accepted runs in the snapshot.</p>
              )}
            </Panel>
            <Panel
              title="Saved calibration studies"
              actions={<ProvenanceBadge value="predicted" />}
              bodyClassName="p-3"
            >
              {snapshot.studies.length ? (
                <ul className="divide-y text-xs">
                  {snapshot.studies.map((item) => (
                    <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2">
                      <span>{item.id}</span>
                      <span className="font-mono">
                        {item.observations} fit · {item.heldOut} held out
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted-foreground">No saved studies in the snapshot.</p>
              )}
            </Panel>
          </div>
        )}
      </div>
    </div>
  );
}
