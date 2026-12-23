"use client";

import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { PageBar } from "@/components/shell/WorkspaceTabs";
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
  const stored = store.useValue();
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
    <>
      <PageBar
        title="Saved demo"
        right={
          <>
            {" "}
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
          </>
        }
      />
      <div className="space-y-3 px-3 pb-3">
        <p className="px-1 text-sm text-muted-foreground">
          {snapshot
            ? `Saved ${new Date(snapshot.at).toLocaleString()}`
            : "Capture the stored results once, then show them here without a solver or 3D."}
        </p>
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
                      <span>{item.areaCm2.toFixed(2)} cm²</span>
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
                      <span>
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
                      <span>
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
    </>
  );
}
