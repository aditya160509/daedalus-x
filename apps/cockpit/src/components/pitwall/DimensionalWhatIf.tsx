"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Metric, ProvenanceBadge } from "@/components/ui/primitives";
import { type RuleCheck } from "@/lib/api/forge";

export function hypotheticalMargin(value: number, low: number | null, high: number | null) {
  if (!Number.isFinite(value) || (low == null && high == null)) return null;
  return Math.min(low == null ? Infinity : value - low, high == null ? Infinity : high - value);
}

export function DimensionalWhatIf({ rules }: { rules: RuleCheck[] }) {
  const [ruleId, setRuleId] = useState("");
  const [input, setInput] = useState("");
  const eligible = rules.filter(
    (r) => r.value != null && (r.min != null || r.max != null) && r.state !== "manual_review",
  );
  const rule = eligible.find((r) => r.rule_id === ruleId);
  const nominal = rule?.value;
  const value = input.trim() ? Number(input) : nominal;
  const margin = rule && value != null ? hypotheticalMargin(value, rule.min, rule.max) : null;
  return (
    <details className="space-y-3 border-b p-3">
      <summary className="cursor-pointer text-xs font-medium">Dimensional what-if</summary>
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="grid gap-1 text-xs">
          Rule dimension
          <select
            value={ruleId}
            onChange={(event) => {
              setRuleId(event.target.value);
              setInput("");
            }}
            className="h-8 rounded border bg-background px-2"
          >
            <option value="">Select a computed dimension…</option>
            {eligible.map((r) => (
              <option key={r.rule_id} value={r.rule_id}>
                {r.rule_id} · {r.name}
              </option>
            ))}
          </select>
        </label>
        {rule && (
          <label htmlFor="forge-what-if-value" className="grid gap-1 text-xs">
            Proposed value ({rule.unit || "1"})
            <Input
              id="forge-what-if-value"
              type="number"
              step="any"
              placeholder={String(nominal)}
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
          </label>
        )}
      </div>
      {rule && margin != null && nominal != null && value != null && (
        <div className="grid gap-2 sm:grid-cols-3">
          <Metric
            label="Change from CAD"
            value={(value - nominal).toFixed(3)}
            unit={rule.unit || "1"}
          />
          <Metric label="Nearest limit margin" value={margin.toFixed(3)} unit={rule.unit || "1"} />
          <Metric
            label="Rule result"
            value={margin < 0 ? "Outside limit" : "Within limit"}
            tone={margin < 0 ? "danger" : "ok"}
          />
        </div>
      )}
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <ProvenanceBadge value="estimated" /> Tests only the selected rule and leaves CAD geometry
        as entered.
      </p>
    </details>
  );
}
