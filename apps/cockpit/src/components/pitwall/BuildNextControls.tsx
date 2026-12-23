"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { NewRunDialog } from "@/components/jobs/NewRunDialog";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field, selectClass } from "@/components/ui/field";
import { Notes } from "@/components/ui/fold";
import { listDesigns } from "@/lib/api/design";
import { buildOracleStudy } from "@/lib/api/oracle";
import { designName } from "@/lib/names";

/** Turn a recommended shape into a CAD study, then point at the next step. */
export function BuildNextControls({
  unit,
  variant = "default",
}: {
  unit: number[];
  variant?: "default" | "secondary";
}) {
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns });
  const cache = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const baseline = selected ?? designs.data?.[0]?.design_id ?? "";
  const build = useMutation({
    mutationFn: buildOracleStudy,
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: ["designs"] });
      void cache.invalidateQueries({ queryKey: ["oracle-candidate-forecasts"] });
    },
  });
  const nearest = build.data?.checks
    .filter((check) => check.unit === "mm" && check.margin != null)
    .toSorted((a, b) => a.margin! - b.margin!)[0];
  const error = designs.error ?? build.error;
  const open = (tab: string) =>
    `/design?design=${encodeURIComponent(build.data?.design_id ?? "")}#${tab}`;

  if (designs.data?.length === 0) {
    return (
      <p className="text-xs text-muted-foreground">
        Import a car in Design Studio to build this as CAD.
      </p>
    );
  }
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Overall size from" className="w-48">
          <select
            className={selectClass}
            value={baseline}
            disabled={build.isPending || designs.isPending}
            onChange={(event) => {
              setSelected(event.target.value);
              build.reset();
            }}
          >
            {designs.data?.map((d) => (
              <option key={d.design_id} value={d.design_id}>
                {designName(d.design_id)}
              </option>
            ))}
          </select>
        </Field>
        <Button
          variant={variant}
          disabled={build.isPending || !baseline}
          onClick={() => build.mutate({ baseline, unit })}
          title="Makes a simple study car with these dimensions. It is not a copy of your real car."
        >
          {build.isPending ? "Building and checking rules…" : "Build as CAD study"}
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-destructive">
          {error.message}
        </p>
      )}
      {build.data && (
        <div role="status" className="space-y-3">
          <p>
            {designName(build.data.design_id)} is ready.{" "}
            {build.data.failed_rules > 0
              ? `${build.data.failed_rules} rules fail; fix those before running airflow.`
              : `No CAD rule fails; ${build.data.manual_rules} still need checking by hand.`}
            {nearest && ` Tightest: ${nearest.name}, ${nearest.margin?.toFixed(2)} mm to spare.`}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <a className={buttonVariants({ variant: "secondary", size: "sm" })} href={open("cad")}>
              Open in CAD
            </a>
            <a
              className={buttonVariants({ variant: "secondary", size: "sm" })}
              href={open("rules")}
            >
              Review rules
            </a>
            {build.data.failed_rules === 0 && (
              <NewRunDialog key={build.data.design_id} initialDesign={build.data.design_id} />
            )}
          </div>
          <Notes title="Limits of this study" items={build.data.warnings} />
        </div>
      )}
    </div>
  );
}
