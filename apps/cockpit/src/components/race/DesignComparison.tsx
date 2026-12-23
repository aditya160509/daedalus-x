"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Field, selectClass } from "@/components/ui/field";
import { Fold } from "@/components/ui/fold";
import { Stat } from "@/components/ui/stat";
import { designName } from "@/lib/names";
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
      "Size, mm",
      [a.length_mm, a.width_mm, a.height_mm].map((v) => v.toFixed(1)).join(" × "),
      [b.length_mm, b.width_mm, b.height_mm].map((v) => v.toFixed(1)).join(" × "),
    ],
    ["Mass, g", a.mass_g.toFixed(1), b.mass_g.toFixed(1)],
    ["Frontal area, cm²", a.area_cm2.toFixed(1), b.area_cm2.toFixed(1)],
    ["Drag area, cm²", a.cda_cm2.toFixed(1), b.cda_cm2.toFixed(1)],
    [
      "Rules failing, to check by hand",
      `${a.failed_rules}, ${a.manual_rules}`,
      `${b.failed_rules}, ${b.manual_rules}`,
    ],
    ["Typical race, s", a.p50_s.toFixed(3), b.p50_s.toFixed(3)],
    [
      "9 races out of 10, s",
      `${a.p5_s.toFixed(3)}–${a.p95_s.toFixed(3)}`,
      `${b.p5_s.toFixed(3)}–${b.p95_s.toFixed(3)}`,
    ],
  ];
  const commonRules = Object.keys(a.margins_mm).filter((id) => Object.hasOwn(b.margins_mm, id));
  const [lo, median, hi] = value.delta_ms;
  const names = { A: designName(a.design), B: designName(b.design) };
  return (
    <div className="space-y-6">
      <Stat
        size="lg"
        label={value.winner ? `${names[value.winner]} is faster by about` : "Too close to call"}
        value={Math.abs(median).toFixed(1)}
        unit="ms"
        tone={value.winner ? "ok" : "default"}
        hint={`B minus A lands between ${lo.toFixed(1)} and ${hi.toFixed(1)} ms in 9 races out of 10`}
      />
      <Table aria-label="The two designs side by side">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col">
              <span className="sr-only">Input</span>
            </th>
            <th scope="col" className="py-1.5 text-right font-normal">
              A, {names.A}
            </th>
            <th scope="col" className="py-1.5 text-right font-normal">
              B, {names.B}
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, x, y]) => (
            <tr key={label} className="border-t border-border">
              <th scope="row" className="py-2.5 text-left font-normal text-muted-foreground">
                {label}
              </th>
              <td className="py-2.5 pl-4 text-right">{x}</td>
              <td className="py-2.5 pl-4 text-right">{y}</td>
            </tr>
          ))}
        </tbody>
      </Table>
      {commonRules.length > 0 && (
        <Fold title="Room left on each rule, mm">
          <Table aria-label="Room left on each rule both designs share">
            <tbody>
              {commonRules.map((id) => (
                <tr key={id} className="border-t border-border first:border-0">
                  <th scope="row" className="py-2 text-left font-normal text-muted-foreground">
                    {id}
                  </th>
                  <td className="py-2 pl-4 text-right">{a.margins_mm[id].toFixed(1)}</td>
                  <td className="py-2 pl-4 text-right">{b.margins_mm[id].toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Fold>
      )}
      <p className="text-xs text-text-3">
        Drag from accepted airflow runs at {value.speed_m_s} m/s. Both cars race with the same
        random changes, so only the design differs.
      </p>
    </div>
  );
}

export function DesignComparison({ race }: { race: RaceSimulationRequest }) {
  const [a, setA] = useState(EMPTY);
  const [b, setB] = useState(EMPTY);
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns });
  const runs = useQuery({ queryKey: ["cfd-runs"], queryFn: listCfdRuns });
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
  const accepted = (runs.data ?? []).filter(
    (r) => r.state === "succeeded" && r.acceptance === "accepted",
  );
  const error = designs.error ?? runs.error ?? (current ? compare.error : null);
  return (
    <Panel
      title="Which of two designs is faster?"
      description="Uses each design's own accepted airflow run and the current race inputs. Both runs must share the same airflow setup."
      actions={current && compare.data && <ProvenanceBadge value="predicted" />}
      bodyClassName="space-y-6 p-4 pt-3"
    >
      {runs.isSuccess && accepted.length < 2 ? (
        <p className="text-sm">
          {accepted.length === 0
            ? "No accepted airflow run yet."
            : "Only one accepted airflow run."}{" "}
          <span className="text-muted-foreground">
            Two are needed, one for each design. Run them in the Wind Tunnel.
          </span>
        </p>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            compare.mutate({ race, a, b });
          }}
        >
          {(
            [
              { label: "A", choice: a, set: setA },
              { label: "B", choice: b, set: setB },
            ] as const
          ).map(({ label, choice, set }) => (
            <fieldset key={label} className="grid gap-3 sm:grid-cols-[1fr_1fr_8rem]">
              <legend className="sr-only">Design {label}</legend>
              <Field label={`Design ${label}`}>
                <select
                  className={selectClass}
                  value={choice.design}
                  onChange={(e) => set({ ...choice, design: e.target.value })}
                >
                  <option value="">Choose…</option>
                  {designs.data?.map((d) => (
                    <option key={d.design_id} value={d.design_id}>
                      {designName(d.design_id)}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Its airflow run">
                <select
                  className={selectClass}
                  value={choice.run}
                  onChange={(e) => set({ ...choice, run: e.target.value })}
                >
                  <option value="">Choose…</option>
                  {accepted.map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {designName(r.run_id)}
                    </option>
                  ))}
                </select>
              </Field>
              <label
                htmlFor={`compare-mass-${label}`}
                className="grid content-start gap-1.5 text-xs text-text-2"
              >
                Mass, g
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
          <Button
            type="submit"
            variant="secondary"
            disabled={
              !valid(a) ||
              !valid(b) ||
              a.design === b.design ||
              a.run === b.run ||
              compare.isPending
            }
          >
            {compare.isPending ? "Racing them…" : "Compare"}
          </Button>
        </form>
      )}
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error.message}
        </p>
      )}
      {current && compare.data && <Results value={compare.data} />}
    </Panel>
  );
}
