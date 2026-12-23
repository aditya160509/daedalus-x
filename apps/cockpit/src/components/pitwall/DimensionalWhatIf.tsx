"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Field, selectClass } from "@/components/ui/field";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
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
    <Panel
      title="Try a size"
      description="Tests one rule only. Your CAD is not changed."
      actions={<ProvenanceBadge value="estimated" />}
      bodyClassName="space-y-5 p-4 pt-3"
    >
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_8rem]">
        <Field label="Rule">
          <select
            value={ruleId}
            onChange={(event) => {
              setRuleId(event.target.value);
              setInput("");
            }}
            className={selectClass}
          >
            <option value="">Choose a measured size…</option>
            {eligible.map((r) => (
              <option key={r.rule_id} value={r.rule_id}>
                {r.name}
              </option>
            ))}
          </select>
        </Field>
        <label
          htmlFor="forge-what-if-value"
          className="grid content-start gap-1.5 text-xs text-text-2"
        >
          New size{rule?.unit ? `, ${rule.unit}` : ""}
          <Input
            id="forge-what-if-value"
            type="number"
            step="any"
            disabled={!rule}
            placeholder={nominal == null ? "" : String(nominal)}
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
        </label>
      </div>
      {rule && margin != null && nominal != null && value != null && (
        <StatRow>
          <Stat
            size="sm"
            label="Result"
            value={margin < 0 ? "Outside" : "Allowed"}
            tone={margin < 0 ? "danger" : "ok"}
          />
          <Stat
            size="sm"
            label={margin < 0 ? "Over the limit by" : "Room left"}
            value={Math.abs(margin).toFixed(2)}
            unit={rule.unit}
          />
          <Stat
            size="sm"
            label="Change from CAD"
            value={`${value > nominal ? "+" : ""}${(value - nominal).toFixed(2)}`}
            unit={rule.unit}
          />
        </StatRow>
      )}
    </Panel>
  );
}
