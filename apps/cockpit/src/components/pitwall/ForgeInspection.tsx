"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ProvenanceBadge } from "@/components/ui/primitives";
import {
  listForgeBuilds,
  listForgeInspections,
  recordForgeInspection,
  registerForgeBuild,
  type RuleCheck,
} from "@/lib/api/forge";

const TEXT_FIELDS = [
  { key: "physical_part", label: "Physical part / serial" },
  { key: "operator", label: "Operator" },
  { key: "instrument", label: "Instrument and resolution" },
] as const;

export function ForgeInspection({ design, rules }: { design: string; rules: RuleCheck[] }) {
  const [opened, setOpened] = useState(false);
  const cache = useQueryClient();
  const builds = useQuery({
    queryKey: ["forge-builds", design],
    queryFn: () => listForgeBuilds(design),
    enabled: opened,
  });
  const log = useQuery({
    queryKey: ["forge-inspections", design],
    queryFn: () => listForgeInspections(design),
    enabled: opened,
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
    <details
      className="space-y-3 border-b p-3"
      onToggle={(event) => setOpened(event.currentTarget.open)}
    >
      <summary className="cursor-pointer text-xs font-medium">
        Physical builds and inspection log
      </summary>
      {opened && (
        <>
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              register.mutate();
            }}
          >
            <label htmlFor="forge-build-batch" className="grid gap-1 text-xs">
              Build / batch
              <Input
                id="forge-build-batch"
                value={batch}
                maxLength={100}
                onChange={(e) => setBatch(e.target.value)}
              />
            </label>
            <label htmlFor="forge-build-route" className="grid gap-1 text-xs">
              Manufacturing route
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
              Register build
            </Button>
          </form>
          <form
            className="grid gap-2 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (valid) save.mutate();
            }}
          >
            <label className="grid gap-1 text-xs">
              Physical build
              <select
                value={buildId}
                onChange={(e) => setBuildId(e.target.value)}
                className="h-8 rounded border bg-background px-2"
              >
                <option value="">Select…</option>
                {builds.data?.map((entry) => (
                  <option key={entry.build_id} value={entry.build_id}>
                    {entry.build_batch} · {entry.build_id}
                  </option>
                ))}
              </select>
            </label>
            <label className="grid gap-1 text-xs">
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
              <label key={key} htmlFor={`forge-inspection-${key}`} className="grid gap-1 text-xs">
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
              <label htmlFor="forge-inspection-unit" className="grid gap-1 text-xs">
                Reading unit
                <Input
                  id="forge-inspection-unit"
                  maxLength={30}
                  value={manualUnit}
                  onChange={(e) => setManualUnit(e.target.value)}
                />
              </label>
            )}
            <label htmlFor="forge-inspection-raw" className="grid gap-1 text-xs">
              Raw readings ({unit || "unit"})
              <Input
                id="forge-inspection-raw"
                maxLength={700}
                value={raw}
                onChange={(e) => setRaw(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-xs">
              Operator verdict
              <select
                value={verdict}
                onChange={(event) => {
                  const v = event.target.value;
                  if (v === "pass_measured" || v === "fail_measured" || v === "manual_review")
                    setVerdict(v);
                }}
                className="h-8 rounded border bg-background px-2"
              >
                <option value="manual_review">Review</option>
                <option value="pass_measured">Pass</option>
                <option value="fail_measured">Fail</option>
              </select>
            </label>
            <Button
              type="submit"
              size="sm"
              className="self-end"
              disabled={!valid || save.isPending}
            >
              Save inspection
            </Button>
          </form>
          {error && (
            <p role="alert" className="text-xs text-destructive">
              {error.message}
            </p>
          )}
          {save.data && (
            <p role="status" className="text-xs">
              Saved {save.data.inspection_id}.
            </p>
          )}
          {log.data?.length === 0 && (
            <p className="text-xs text-muted-foreground">
              No physical inspections recorded for this design.
            </p>
          )}
          {!!log.data?.length && (
            <ul className="divide-y rounded border">
              {log.data.map((entry) => (
                <li key={entry.inspection_id} className="space-y-1 p-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <ProvenanceBadge value="measured" />
                    <strong>
                      {entry.rule_clause ?? entry.rule_id ?? "Rule unspecified"} ·{" "}
                      {entry.physical_part ?? "Part unspecified"}
                    </strong>
                    <span>{entry.verdict.replaceAll("_", " ")}</span>
                  </div>
                  <p>{entry.raw_readings.map((r) => `${r.value} ${r.unit}`).join(", ")}</p>
                  <p className="text-muted-foreground">
                    {entry.build_id} · {entry.operator} · {entry.instrument} ·{" "}
                    {new Date(entry.created_at).toLocaleString()}
                  </p>
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-muted-foreground">
            Entries record the operator’s verdict and preserve raw values. The CAD results stay
            separate.
          </p>
        </>
      )}
    </details>
  );
}
