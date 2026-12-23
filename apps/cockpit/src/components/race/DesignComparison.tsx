"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Table } from "@/components/ui/table";
import { compareRaceDesigns } from "@/lib/api/analysis";
import { listCfdRuns } from "@/lib/api/cfd";
import { listDesigns } from "@/lib/api/design";
import { type RaceSimulationRequest } from "@/lib/api/race";

type Result = Awaited<ReturnType<typeof compareRaceDesigns>>;
type Choice = { design: string; run: string; mass: string };
const EMPTY: Choice = { design: "", run: "", mass: "" };

function Results({ value }: { value: Result }) {
  const { a, b } = value;
  const rows = [
    [
      "Length × width × height (mm)",
      [a.length_mm, a.width_mm, a.height_mm].map((v) => v.toFixed(1)).join(" × "),
      [b.length_mm, b.width_mm, b.height_mm].map((v) => v.toFixed(1)).join(" × "),
    ],
    ["Mass (g)", a.mass_g.toFixed(1), b.mass_g.toFixed(1)],
    ["Frontal area (cm²)", a.area_cm2.toFixed(2), b.area_cm2.toFixed(2)],
    ["CdA (cm²)", a.cda_cm2.toFixed(3), b.cda_cm2.toFixed(3)],
    ["CFD acceptance", a.acceptance, b.acceptance],
    [
      "CAD failures / manual",
      `${a.failed_rules} / ${a.manual_rules}`,
      `${b.failed_rules} / ${b.manual_rules}`,
    ],
    ["Predicted p50 (s)", a.p50_s.toFixed(4), b.p50_s.toFixed(4)],
    [
      "Predicted p5–p95 (s)",
      `${a.p5_s.toFixed(4)}–${a.p95_s.toFixed(4)}`,
      `${b.p5_s.toFixed(4)}–${b.p95_s.toFixed(4)}`,
    ],
  ];
  const commonRules = Object.keys(a.margins_mm).filter((id) => Object.hasOwn(b.margins_mm, id));
  const [lo, median, hi] = value.delta_ms;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <ProvenanceBadge value="estimated" />
        <ProvenanceBadge value="simulated" />
        <ProvenanceBadge value="predicted" />
      </div>
      <Table aria-label="Matched design comparison">
        <thead>
          <tr>
            <th scope="col" className="p-2 text-left">
              Metric
            </th>
            <th scope="col" className="p-2 text-left">
              A · {a.design}
            </th>
            <th scope="col" className="p-2 text-left">
              B · {b.design}
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, x, y]) => (
            <tr key={label} className="border-t">
              <th scope="row" className="p-2 text-left font-medium">
                {label}
              </th>
              <td className="p-2">{x}</td>
              <td className="p-2">{y}</td>
            </tr>
          ))}
        </tbody>
      </Table>
      <p className="text-xs">
        B − A: {median.toFixed(2)} ms median · {lo.toFixed(2)} to {hi.toFixed(2)} ms across the
        central 90% of paired samples.
      </p>
      <p className="text-xs text-muted-foreground">
        {value.winner
          ? `${value.winner} is predicted faster because the paired interval is entirely on one side of zero.`
          : "The paired interval crosses zero. This scenario does not separate the designs."}{" "}
        CFD inlet {value.speed_m_s} m/s. Both candidates use the same race setup and uncertainty
        draws.
      </p>
      <details className="space-y-2 text-xs">
        <summary className="cursor-pointer">Shared rule margins (mm)</summary>
        {commonRules.length ? (
          <Table aria-label="Shared dimensional rule margins">
            <thead>
              <tr>
                <th scope="col" className="p-2 text-left">
                  Rule
                </th>
                <th scope="col" className="p-2">
                  A
                </th>
                <th scope="col" className="p-2">
                  B
                </th>
              </tr>
            </thead>
            <tbody>
              {commonRules.map((id) => (
                <tr key={id} className="border-t">
                  <th scope="row" className="p-2 text-left">
                    {id}
                  </th>
                  <td className="p-2">{a.margins_mm[id].toFixed(2)}</td>
                  <td className="p-2">{b.margins_mm[id].toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        ) : (
          <p>No shared computed dimensions.</p>
        )}
      </details>
    </div>
  );
}

export function DesignComparison({ race }: { race: RaceSimulationRequest }) {
  const [open, setOpen] = useState(false);
  const [a, setA] = useState(EMPTY);
  const [b, setB] = useState(EMPTY);
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns, enabled: open });
  const runs = useQuery({ queryKey: ["cfd-runs"], queryFn: listCfdRuns, enabled: open });
  const compare = useMutation({
    mutationFn: (input: { race: RaceSimulationRequest; a: Choice; b: Choice }) =>
      compareRaceDesigns(
        input.race,
        { design: input.a.design, run: input.a.run, mass_kg: Number(input.a.mass) / 1000 },
        { design: input.b.design, run: input.b.run, mass_kg: Number(input.b.mass) / 1000 },
      ),
  });
  const valid = (choice: Choice) =>
    choice.design && choice.run && Number(choice.mass) > 0 && Number(choice.mass) <= 1000;
  const current =
    compare.variables?.race === race && compare.variables.a === a && compare.variables.b === b;
  return (
    <Panel title="Matched A/B design comparison" bodyClassName="p-3">
      <details className="space-y-3" onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary className="cursor-pointer text-xs font-medium">
          Compare two accepted designs
        </summary>
        {open && (
          <>
            <p className="text-xs text-muted-foreground">
              Select accepted CFD runs with the same CFD setup. Race uses the current M2 track,
              thrust, rolling, air density and tether with standard uncertainty inputs.
            </p>
            <form
              className="space-y-2"
              onSubmit={(event) => {
                event.preventDefault();
                compare.mutate({ race, a, b });
              }}
            >
              <div className="grid gap-3 sm:grid-cols-2">
                {(
                  [
                    { label: "A", choice: a, set: setA },
                    { label: "B", choice: b, set: setB },
                  ] as const
                ).map(({ label, choice, set }) => (
                  <fieldset key={label} className="space-y-2 rounded border p-2">
                    <legend className="px-1 text-xs font-medium">Design {label}</legend>
                    <label className="grid gap-1 text-xs">
                      Design
                      <select
                        className="h-8 rounded border bg-background px-2"
                        value={choice.design}
                        onChange={(e) => set({ ...choice, design: e.target.value })}
                      >
                        <option value="">Select…</option>
                        {designs.data?.map((d) => (
                          <option key={d.design_id}>{d.design_id}</option>
                        ))}
                      </select>
                    </label>
                    <label className="grid gap-1 text-xs">
                      Accepted CFD run
                      <select
                        className="h-8 rounded border bg-background px-2"
                        value={choice.run}
                        onChange={(e) => set({ ...choice, run: e.target.value })}
                      >
                        <option value="">Select…</option>
                        {runs.data
                          ?.filter((r) => r.state === "succeeded" && r.acceptance === "accepted")
                          .map((r) => (
                            <option key={r.run_id}>{r.run_id}</option>
                          ))}
                      </select>
                    </label>
                    <label htmlFor={`compare-mass-${label}`} className="grid gap-1 text-xs">
                      Race mass (g)
                      <Input
                        id={`compare-mass-${label}`}
                        type="number"
                        min={0.001}
                        max={1000}
                        step="any"
                        value={choice.mass}
                        onChange={(e) => set({ ...choice, mass: e.target.value })}
                      />
                    </label>
                  </fieldset>
                ))}
              </div>
              <Button
                type="submit"
                size="sm"
                variant="outline"
                disabled={
                  !valid(a) ||
                  !valid(b) ||
                  a.design === b.design ||
                  a.run === b.run ||
                  compare.isPending
                }
              >
                {compare.isPending ? "Checking sources and running TITAN…" : "Compare A/B"}
              </Button>
            </form>
            {(designs.error ?? runs.error ?? (current ? compare.error : null)) && (
              <p role="alert" className="text-xs text-destructive">
                {(designs.error ?? runs.error ?? compare.error)?.message}
              </p>
            )}
            {current && compare.data && <Results value={compare.data} />}
          </>
        )}
      </details>
    </Panel>
  );
}
