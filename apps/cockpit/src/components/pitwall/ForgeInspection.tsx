"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Fold } from "@/components/ui/fold";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import {
  listForgeBuilds,
  listForgeInspections,
  recordForgeInspection,
  registerForgeBuild,
  type RuleCheck,
} from "@/lib/api/forge";
import { cn } from "@/lib/utils";

const VERDICTS = [
  { value: "manual_review", label: "Not sure" },
  { value: "pass_measured", label: "Passes" },
  { value: "fail_measured", label: "Fails" },
] as const;

const TEXT_FIELDS = [
  { key: "physical_part", label: "Part" },
  { key: "operator", label: "Measured by" },
  { key: "instrument", label: "Instrument" },
] as const;

export function ForgeInspection({ design, rules }: { design: string; rules: RuleCheck[] }) {
  const cache = useQueryClient();
  const builds = useQuery({
    queryKey: ["forge-builds", design],
    queryFn: () => listForgeBuilds(design),
  });
  const log = useQuery({
    queryKey: ["forge-inspections", design],
    queryFn: () => listForgeInspections(design),
  });
  const [batch, setBatch] = useState("");
  const [route, setRoute] = useState("");
  const [buildId, setBuildId] = useState("");
  const [ruleId, setRuleId] = useState("");
  const [text, setText] = useState({ physical_part: "", operator: "", instrument: "" });
  const [raw, setRaw] = useState("");
  const [manualUnit, setManualUnit] = useState("");
  const [verdict, setVerdict] = useState<"pass_measured" | "fail_measured" | "manual_review">(
    "manual_review",
  );
  const register = useMutation({
    mutationFn: () => registerForgeBuild(design, { batch, route }),
    onSuccess: (entry) => {
      setBuildId(entry.build_id);
      setBatch("");
      setRoute("");
      void cache.invalidateQueries({ queryKey: ["forge-builds", design] });
      void cache.invalidateQueries({ queryKey: ["physical-reading-subjects"] });
    },
  });
  const rule = rules.find((check) => check.rule_id === ruleId);
  const unit = rule?.unit || manualUnit.trim();
  const readings = raw.trim()
    ? raw
        .trim()
        .split(/[\s,]+/)
        .map(Number)
    : [];
  const valid = Boolean(
    buildId &&
    rule &&
    unit &&
    Object.values(text).every((value) => value.trim()) &&
    readings.length > 0 &&
    readings.length <= 30 &&
    readings.every(Number.isFinite),
  );
  const save = useMutation({
    mutationFn: () =>
      recordForgeInspection(design, {
        ...text,
        build_id: buildId,
        rule_id: ruleId,
        unit,
        readings,
        verdict,
      }),
    onSuccess: () => {
      setRaw("");
      void cache.invalidateQueries({ queryKey: ["forge-inspections", design] });
      void cache.invalidateQueries({ queryKey: ["evidence"] });
    },
  });
  const error = builds.error ?? log.error ?? register.error ?? save.error;
  return (
    <Panel
      title="Measured on the real car"
      description="Readings are stored as typed, with the checker's own verdict. They never overwrite the CAD result."
      actions={!!log.data?.length && <ProvenanceBadge value="measured" />}
      bodyClassName="space-y-5 p-4 pt-3"
    >
      {!!log.data?.length && (
        <ul className="text-xs">
          {log.data.map((entry) => (
            <li key={entry.inspection_id} className="border-t border-border py-2.5 first:border-0">
              <div className="flex flex-wrap justify-between gap-x-3">
                <span className="text-sm">
                  {entry.rule_clause ?? entry.rule_id ?? "No rule"},{" "}
                  {entry.physical_part ?? "part not named"}
                </span>
                <span
                  className={cn(
                    entry.verdict === "fail_measured" && "text-destructive",
                    entry.verdict === "pass_measured" && "text-ok",
                  )}
                >
                  {VERDICTS.find((v) => v.value === entry.verdict)?.label ?? entry.verdict}
                </span>
              </div>
              <p>{entry.raw_readings.map((r) => `${r.value} ${r.unit}`).join(", ")}</p>
              <p className="text-text-3">
                {entry.operator}, {entry.instrument},{" "}
                {new Date(entry.created_at).toLocaleString("en-GB")}
              </p>
            </li>
          ))}
        </ul>
      )}
      {log.data?.length === 0 && (
        <p className="text-sm">
          Nothing measured yet.{" "}
          <span className="text-muted-foreground">
            {builds.data?.length ? "Add the first reading below." : "Name the car you built first."}
          </span>
        </p>
      )}
      <Fold title="Name a car you built">
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            register.mutate();
          }}
        >
          <label
            htmlFor="forge-build-batch"
            className="grid content-start gap-1.5 text-xs text-text-2"
          >
            Car or batch name
            <Input
              id="forge-build-batch"
              value={batch}
              maxLength={100}
              onChange={(e) => setBatch(e.target.value)}
            />
          </label>
          <label
            htmlFor="forge-build-route"
            className="grid content-start gap-1.5 text-xs text-text-2"
          >
            How it was made
            <Input
              id="forge-build-route"
              value={route}
              maxLength={100}
              onChange={(e) => setRoute(e.target.value)}
            />
          </label>
          <Button
            type="submit"
            size="sm"
            variant="outline"
            disabled={!batch.trim() || !route.trim() || register.isPending}
          >
            Save
          </Button>
        </form>
      </Fold>
      {!!builds.data?.length && (
        <Fold title="Add a reading">
          <form
            className="grid gap-2 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (valid) save.mutate();
            }}
          >
            <label className="grid content-start gap-1.5 text-xs text-text-2">
              Car
              <select
                value={buildId}
                onChange={(e) => setBuildId(e.target.value)}
                className="h-8 rounded border bg-background px-2"
              >
                <option value="">Select…</option>
                {builds.data?.map((entry) => (
                  <option key={entry.build_id} value={entry.build_id}>
                    {entry.build_batch}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid content-start gap-1.5 text-xs text-text-2">
              Rule
              <select
                value={ruleId}
                onChange={(e) => {
                  setRuleId(e.target.value);
                  setRaw("");
                  setVerdict("manual_review");
                }}
                className="h-8 rounded border bg-background px-2"
              >
                <option value="">Select…</option>
                {rules.map((entry) => (
                  <option key={entry.rule_id} value={entry.rule_id}>
                    {entry.rule_id} · {entry.name}
                  </option>
                ))}
              </select>
            </label>
            {TEXT_FIELDS.map(({ key, label }) => (
              <label
                key={key}
                htmlFor={`forge-inspection-${key}`}
                className="grid content-start gap-1.5 text-xs text-text-2"
              >
                {label}
                <Input
                  id={`forge-inspection-${key}`}
                  value={text[key]}
                  maxLength={100}
                  onChange={(event) => setText({ ...text, [key]: event.target.value })}
                />
              </label>
            ))}
            {rule && !rule.unit && (
              <label
                htmlFor="forge-inspection-unit"
                className="grid content-start gap-1.5 text-xs text-text-2"
              >
                Reading unit
                <Input
                  id="forge-inspection-unit"
                  maxLength={30}
                  value={manualUnit}
                  onChange={(e) => setManualUnit(e.target.value)}
                />
              </label>
            )}
            <label
              htmlFor="forge-inspection-raw"
              className="grid content-start gap-1.5 text-xs text-text-2"
            >
              Readings, {unit || "unit"}
              <Input
                id="forge-inspection-raw"
                maxLength={700}
                value={raw}
                onChange={(e) => setRaw(e.target.value)}
              />
            </label>
            <label className="grid content-start gap-1.5 text-xs text-text-2">
              Verdict
              <select
                value={verdict}
                onChange={(event) => {
                  const v = event.target.value;
                  if (v === "pass_measured" || v === "fail_measured" || v === "manual_review")
                    setVerdict(v);
                }}
                className="h-8 rounded border bg-background px-2"
              >
                {VERDICTS.map((v) => (
                  <option key={v.value} value={v.value}>
                    {v.label}
                  </option>
                ))}
              </select>
            </label>
            <Button
              type="submit"
              size="sm"
              className="self-end"
              disabled={!valid || save.isPending}
            >
              Save reading
            </Button>
          </form>
        </Fold>
      )}
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error.message}
        </p>
      )}
      {save.data && (
        <p role="status" className="text-xs">
          Saved.
        </p>
      )}
    </Panel>
  );
}
