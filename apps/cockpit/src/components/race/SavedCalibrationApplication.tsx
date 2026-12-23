"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Field, selectClass } from "@/components/ui/field";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import {
  applyRaceCalibration,
  listCalibrationStudies,
  type RaceCalibrationApplication,
} from "@/lib/api/data";

export function SavedCalibrationApplication({
  massG,
  trackM,
  onApply,
}: {
  massG: number;
  trackM: number;
  onApply: (application: RaceCalibrationApplication) => void;
}) {
  const [id, setId] = useState("");
  const cache = useQueryClient();
  const studies = useQuery({ queryKey: ["calibration-studies"], queryFn: listCalibrationStudies });
  const apply = useMutation({
    mutationFn: (studyId: string) =>
      applyRaceCalibration(studyId, { mass_kg: massG / 1000, track_m: trackM }),
    onSuccess: (application) => {
      onApply(application);
      void cache.invalidateQueries({ queryKey: ["evidence"] });
    },
  });
  const usable = (studies.data ?? []).filter((study) => study.medians);
  return (
    <Panel
      title="Use a calibrated car"
      description={`Replaces drag, friction, thrust and air density with a saved result. Mass and track stay at ${massG} g and ${trackM} m, and tether drag goes to zero.`}
      actions={<ProvenanceBadge value="predicted" />}
      bodyClassName="space-y-3 p-4 pt-3"
    >
      {usable.length === 0 && studies.isSuccess ? (
        <p className="text-sm text-muted-foreground">
          No calibration saved yet. Make one below from your timed runs.
        </p>
      ) : (
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Saved result" className="w-80">
            <select
              className={selectClass}
              value={id}
              onChange={(event) => {
                setId(event.target.value);
                apply.reset();
              }}
            >
              <option value="">Choose…</option>
              {usable.map((study) => (
                <option key={study.study_id} value={study.study_id}>
                  {new Date(study.created_at).toLocaleString("en-GB")}, {study.n_runs} runs
                </option>
              ))}
            </select>
          </Field>
          <Button
            variant="secondary"
            disabled={!id || apply.isPending}
            onClick={() => apply.mutate(id)}
          >
            {apply.isPending ? "Applying…" : "Use in this race"}
          </Button>
        </div>
      )}
      {(studies.error ?? apply.error) && (
        <p role="alert" className="text-xs text-destructive">
          {(studies.error ?? apply.error)?.message}
        </p>
      )}
      {apply.data && (
        <p role="status" className="text-xs text-ok">
          The race now uses this result.
        </p>
      )}
    </Panel>
  );
}
