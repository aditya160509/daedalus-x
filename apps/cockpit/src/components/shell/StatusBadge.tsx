"use client";

import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
import { request } from "@/lib/api/client";

const Part = z.object({ ok: z.boolean(), detail: z.string() });
const Status = z.object({ legal: Part, cfd: Part, calibrated: Part });

const LABELS = { legal: "Legal", cfd: "CFD accepted", calibrated: "Calibrated" } as const;

/** Item 110: what can honestly be claimed about the car right now. */
export function StatusBadge({ collapsed }: { collapsed: boolean }) {
  const { data } = useQuery({
    queryKey: ["car-status"],
    queryFn: () => request("/v1/status", Status),
    staleTime: 60_000,
  });
  if (!data) return null;
  return (
    <ul aria-label="Car status" className="grid gap-1 px-3 py-2 text-xs text-muted-foreground">
      {(["legal", "cfd", "calibrated"] as const).map((key) => (
        <li key={key} title={`${LABELS[key]}: ${data[key].detail}`} className="flex gap-2">
          <span aria-hidden className={data[key].ok ? "text-ok" : "text-warning"}>
            {data[key].ok ? "●" : "○"}
          </span>
          <span className={collapsed ? "sr-only" : undefined}>
            {LABELS[key]}: {data[key].ok ? "yes" : "not yet"}
          </span>
        </li>
      ))}
    </ul>
  );
}
