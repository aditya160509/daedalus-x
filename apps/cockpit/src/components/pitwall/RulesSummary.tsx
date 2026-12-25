"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { buttonVariants } from "@/components/ui/button";
import { Panel, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { cadFocusHref } from "@/lib/cadFocus";
import { listDesigns } from "@/lib/api/design";
import { getForgeChecks } from "@/lib/api/forge";
import { fmt } from "@/lib/format";
import { useSeason } from "@/lib/season";
import { designName } from "@/lib/names";

/** The rules in one glance: what could cost points now, and where to look at it. */
export function RulesSummary() {
  const [season] = useSeason();
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns });
  const [picked, setPicked] = useState<string | null>(null);
  const design = picked ?? designs.data?.[0]?.design_id;
  const q = useQuery({
    queryKey: ["forge", design, season],
    queryFn: () => getForgeChecks(design!, season),
    enabled: !!design,
  });
  const checks = q.data?.checks ?? [];
  const act = checks
    .filter((c) => c.state === "fail_cad" || c.state === "at_risk")
    .toSorted((a, b) => (a.margin ?? 0) - (b.margin ?? 0));
  const points = q.data?.points_at_risk;
  const error = designs.error ?? q.error;
  return (
    <Panel
      title="Is it legal?"
      description="Checked from CAD against the India rulebook. Most rules can only be checked on the real car."
      actions={
        design && (
          <>
            <select
              aria-label="Design to check"
              value={design}
              onChange={(event) => setPicked(event.target.value)}
              className="h-7 max-w-44 px-2 text-xs"
            >
              {designs.data?.map((d) => (
                <option key={d.design_id} value={d.design_id}>
                  {designName(d.design_id)}
                </option>
              ))}
            </select>
            <a
              className={buttonVariants({ variant: "ghost", size: "sm" })}
              href={`/design?design=${encodeURIComponent(design)}#rules`}
            >
              All rules
            </a>
          </>
        )
      }
      bodyClassName="space-y-5 p-4 pt-3"
    >
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error.message}
        </p>
      ) : designs.isSuccess && !design ? (
        <p className="text-sm text-muted-foreground">Import a car in Design Studio to check it.</p>
      ) : !q.data || !design ? (
        <Skeleton className="h-40" />
      ) : (
        <>
          <StatRow>
            <Stat
              label="Need fixing"
              value={act.length}
              tone={act.some((c) => c.state === "fail_cad") ? "danger" : act.length ? "risk" : "ok"}
            />
            {points && (
              <Stat
                label="Points at stake"
                value={fmt(points.failing_points + points.at_risk_points, 0)}
                unit="pts"
              />
            )}
            <Stat
              label="To check by hand"
              value={checks.filter((c) => c.state === "manual_review").length}
            />
          </StatRow>
          {act.length > 0 && (
            <ul className="text-sm">
              {act.slice(0, 5).map((c) => (
                <li key={c.rule_id} className="border-t border-border">
                  <a
                    href={cadFocusHref(design, c.parts)}
                    title="Show in CAD"
                    className="flex items-baseline justify-between gap-4 py-2.5 hover:text-foreground hover:underline"
                  >
                    <span className="min-w-0 truncate">{c.name}</span>
                    {c.margin != null && (
                      <span className="shrink-0 text-xs text-risk">
                        {Math.abs(c.margin).toFixed(1)} {c.unit}{" "}
                        {c.margin < 0 ? "outside" : "to spare"}
                      </span>
                    )}
                  </a>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Panel>
  );
}
