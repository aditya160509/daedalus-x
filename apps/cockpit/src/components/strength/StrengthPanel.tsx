"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  NumberField,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { Button } from "@/components/ui/button";
import { Field, selectClass } from "@/components/ui/field";
import { Stat, StatRow } from "@/components/ui/stat";
import { cn } from "@/lib/utils";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { getBeamMaterials, solveBeam, type BeamRequest, type BeamResult } from "@/lib/api/analysis";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { LoadComparison } from "./LoadComparison";
import { BeamPlots } from "./BeamPlots";

type PartId = "tether" | "axle" | "halo" | "rear_wing";

/** Each preset is a cantilever loaded at its tip; the rule tests hang a mass from the part. */
const PARTS: ReadonlyArray<{
  value: PartId;
  label: string;
  shape: "circle" | "rectangle";
  lengthMm: number;
  aMm: number;
  bMm: number;
  loadG: number;
  rule: string;
}> = [
  {
    value: "tether",
    label: "Tether guide",
    shape: "circle",
    lengthMm: 8,
    aMm: 2,
    bMm: 0,
    loadG: 200,
    rule: "T6.3: 200 g on each guide",
  },
  {
    value: "axle",
    label: "Axle",
    shape: "circle",
    lengthMm: 12,
    aMm: 3,
    bMm: 0,
    loadG: 100,
    rule: "T7.13: 100 g on each wheel",
  },
  {
    value: "halo",
    label: "Halo bar",
    shape: "rectangle",
    lengthMm: 25,
    aMm: 6,
    bMm: 3,
    loadG: 1000,
    rule: "T4.4.5: 1 kg on the notch (to be reviewed)",
  },
  {
    value: "rear_wing",
    label: "Rear wing",
    shape: "rectangle",
    lengthMm: 30,
    aMm: 20,
    bMm: 3,
    loadG: 50,
    rule: "No rule test; T9.3 says wings must stay rigid",
  },
];
const G = 9.80665;

function tipLoad(
  lengthMm: number,
  aMm: number,
  bMm: number,
  shape: "circle" | "rectangle",
  material: string,
  forceN: number,
): BeamRequest {
  const length = lengthMm / 1000;
  return {
    length_m: length,
    section:
      shape === "circle"
        ? { kind: "circle", outer_m: aMm / 1000 }
        : { kind: "rectangle", width_m: aMm / 1000, depth_m: bMm / 1000 },
    material,
    supports: { "0": "fixed" },
    point_loads_n: { [String(length)]: forceN },
  };
}

function verdict(sf: number): { tone: "default" | "risk" | "danger"; text: string } {
  if (sf < 1) return { tone: "danger", text: "It breaks under this load" };
  if (sf < 2) return { tone: "risk", text: "It holds, with little to spare" };
  return { tone: "default", text: "It holds with room to spare" };
}

interface CapturedCase {
  id: string;
  part: string;
  materialName: string;
  materialSource: BeamResult["material_source"];
  loadN: number;
  request: BeamRequest;
  result: BeamResult;
}

const loadOf = (request: BeamRequest) =>
  Object.values(request.point_loads_n).reduce((sum, value) => sum + value, 0);

function capturedCsv(cases: CapturedCase[]): string {
  const header = [
    "case",
    "part",
    "material",
    "material_source",
    "length_mm",
    "load_n",
    "safety_factor",
    "peak_stress_mpa",
    "max_deflection_mm",
    "section",
  ];
  const rows = cases.map((item) => [
    item.id,
    item.part,
    item.materialName,
    item.materialSource,
    item.request.length_m * 1000,
    loadOf(item.request).toFixed(3),
    item.result.safety_factor == null ? "" : item.result.safety_factor.toFixed(3),
    item.result.max_stress_mpa.toFixed(3),
    item.result.max_deflection_mm.toFixed(4),
    JSON.stringify(item.request.section),
  ]);
  return [header, ...rows]
    .map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(","))
    .join("\n");
}

const LOADS = [
  { value: "proof", label: "Rule test" },
  { value: "launch", label: "Launch" },
  { value: "stopping", label: "Stop" },
] as const;

/** Will this part survive the scrutineering load test? */
export function StrengthPanel() {
  const materials = useQuery({ queryKey: ["beam-materials"], queryFn: getBeamMaterials });
  const [part, setPart] = useState<PartId>("tether");
  const preset = PARTS.find((p) => p.value === part) ?? PARTS[0];
  const [material, setMaterial] = useState("abs");
  const [lengthMm, setLengthMm] = useState(preset.lengthMm);
  const [aMm, setAMm] = useState(preset.aMm);
  const [bMm, setBMm] = useState(preset.bMm);
  const [loadG, setLoadG] = useState(preset.loadG);
  const [captured, setCaptured] = useState<CapturedCase[]>([]);

  const choose = (id: PartId) => {
    const p = PARTS.find((x) => x.value === id) ?? PARTS[0];
    setPart(id);
    setLengthMm(p.lengthMm);
    setAMm(p.aMm);
    setBMm(p.bMm);
    setLoadG(p.loadG);
    setLoadMode("proof");
  };

  const [loadMode, setLoadMode] = useState<"proof" | "launch" | "stopping">("proof");
  const [effectiveMassG, setEffectiveMassG] = useState(0);
  const [acceleration, setAcceleration] = useState(0);
  const loadN = loadMode === "proof" ? (loadG * G) / 1000 : (effectiveMassG * acceleration) / 1000;
  const req = tipLoad(lengthMm, aMm, bMm, preset.shape, material, loadN);
  const presetResults = useQuery({
    queryKey: ["beam-proof-presets", material],
    queryFn: () =>
      Promise.all(
        PARTS.map(async (p) => ({
          ...p,
          result: await solveBeam(
            tipLoad(p.lengthMm, p.aMm, p.bMm, p.shape, material, (p.loadG * G) / 1000),
          ),
        })),
      ),
    enabled: !!materials.data,
  });
  const debounced = useDebouncedValue(req, 250);
  const result = useQuery({
    queryKey: ["beam", debounced],
    queryFn: () => solveBeam(debounced),
    enabled: !!materials.data,
  });
  const v = result.data ? verdict(result.data.safety_factor ?? Infinity) : null;
  const inputsDirty = JSON.stringify(req) !== JSON.stringify(debounced);
  const canCapture =
    !!result.data &&
    !result.isFetching &&
    !inputsDirty &&
    !materials.isPending &&
    captured.length < 4;

  const columns: DataColumn<CapturedCase>[] = [
    {
      accessorKey: "part",
      header: "Part",
      cell: (cell) => (
        <span>
          <span className="block">{String(cell.getValue())}</span>
          <span className="block text-xs text-muted-foreground">
            {cell.row.original.request.length_m * 1000} mm long
          </span>
        </span>
      ),
    },
    {
      accessorKey: "materialName",
      header: "Material",
      cell: (cell) => (
        <span>
          <span className="block">{String(cell.getValue())}</span>
          <span className="block text-xs text-muted-foreground">
            strength {cell.row.original.materialSource}
          </span>
        </span>
      ),
    },
    {
      accessorKey: "loadN",
      header: "Load",
      meta: { numeric: true },
      cell: (cell) => `${((Number(cell.getValue()) / G) * 1000).toFixed(0)} g`,
    },
    {
      id: "safety",
      accessorFn: (row) => row.result.safety_factor,
      header: "Strength margin",
      meta: { numeric: true },
      cell: (cell) =>
        cell.row.original.result.safety_factor == null
          ? "no load"
          : cell.row.original.result.safety_factor.toFixed(1),
    },
    {
      id: "stress",
      accessorFn: (row) => row.result.max_stress_mpa,
      header: "Stress, MPa",
      meta: { numeric: true },
      cell: (cell) => cell.row.original.result.max_stress_mpa.toFixed(1),
    },
    {
      id: "deflection",
      accessorFn: (row) => row.result.max_deflection_mm,
      header: "Bend, mm",
      meta: { numeric: true },
      cell: (cell) => cell.row.original.result.max_deflection_mm.toFixed(2),
    },
    {
      id: "remove",
      header: "",
      cell: (cell) => (
        <Button
          size="sm"
          variant="ghost"
          aria-label={`Remove captured ${cell.row.original.part} case`}
          onClick={() =>
            setCaptured((rows) => rows.filter((row) => row.id !== cell.row.original.id))
          }
        >
          Remove
        </Button>
      ),
    },
  ];

  const capture = () => {
    if (!canCapture || !result.data) return;
    const material = materials.data?.materials[debounced.material];
    setCaptured((rows) => [
      ...rows,
      {
        id: crypto.randomUUID(),
        part: preset.label,
        materialName: material?.name ?? debounced.material,
        materialSource: result.data.material_source,
        loadN: loadOf(debounced),
        request: structuredClone(debounced),
        result: structuredClone(result.data),
      },
    ]);
  };

  const exportCsv = () => {
    const url = URL.createObjectURL(
      new Blob([capturedCsv(captured)], { type: "text/csv;charset=utf-8" }),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "beam-safety-cases.csv";
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const force = loadMode === "proof" ? `${loadG} g` : `${loadN.toFixed(2)} N`;
  return (
    <div className="space-y-3">
      <Panel
        title="Will it survive?"
        description="Treats the part as a bar fixed at one end with the load at the tip. It leaves out joints, weak print layers and sudden impacts, so test the real part."
        actions={<ProvenanceBadge value="estimated" />}
        bodyClassName="grid gap-x-12 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(260px,320px)_minmax(0,1fr)]"
      >
        <div className="min-w-0 space-y-5">
          <Field label="Part">
            <select
              className={selectClass}
              value={part}
              onChange={(e) => {
                const next = PARTS.find((p) => p.value === e.target.value);
                if (next) choose(next.value);
              }}
            >
              {PARTS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Material">
            <select
              className={selectClass}
              value={material}
              onChange={(e) => setMaterial(e.target.value)}
            >
              {Object.entries(materials.data?.materials ?? {}).map(([key, m]) => (
                <option key={key} value={key}>
                  {m.name}
                </option>
              ))}
            </select>
          </Field>
          <div className="space-y-3">
            <NumberField
              id="beam-length"
              label="Length"
              unit="mm"
              value={lengthMm}
              onChange={setLengthMm}
              min={1}
              max={200}
              step={0.5}
            />
            <NumberField
              id="beam-a"
              label={preset.shape === "circle" ? "Diameter" : "Width"}
              unit="mm"
              value={aMm}
              onChange={setAMm}
              min={0.2}
              max={80}
              step={0.1}
            />
            {preset.shape === "rectangle" && (
              <NumberField
                id="beam-b"
                label="Thickness"
                unit="mm"
                value={bMm}
                onChange={setBMm}
                min={0.2}
                max={40}
                step={0.1}
              />
            )}
          </div>
          <div className="space-y-3">
            <SegmentedControl
              label="Load"
              options={LOADS}
              value={loadMode}
              onChange={setLoadMode}
            />
            {loadMode === "proof" ? (
              <>
                <NumberField
                  id="beam-load"
                  label="Weight hung on it"
                  unit="g"
                  value={loadG}
                  onChange={setLoadG}
                  min={1}
                  max={5000}
                  step={10}
                />
                <p className="text-xs text-text-3">{preset.rule}</p>
              </>
            ) : (
              <>
                <NumberField
                  id="beam-effective-mass"
                  label="Mass it carries"
                  unit="g"
                  value={effectiveMassG}
                  onChange={setEffectiveMassG}
                  min={0}
                  max={5000}
                  step={1}
                />
                <NumberField
                  id="beam-acceleration"
                  label={loadMode === "launch" ? "Launch" : "Stopping"}
                  unit="m/s²"
                  value={acceleration}
                  onChange={setAcceleration}
                  min={0}
                  max={100000}
                  step={1}
                />
              </>
            )}
          </div>
        </div>
        <div className="min-w-0 space-y-7">
          {(materials.error ?? result.error) ? (
            <p role="alert" className="text-sm text-destructive">
              {(materials.error ?? result.error)?.message}
            </p>
          ) : !result.data || !v ? (
            <Skeleton className="h-80" />
          ) : loadN === 0 ? (
            <p className="text-[0.9375rem]">Enter the mass and acceleration to see the load.</p>
          ) : (
            <>
              <Stat
                size="lg"
                label={`${preset.label} in ${result.data.material}, under ${force}`}
                value={`${result.data.safety_factor?.toFixed(1) ?? "—"}×`}
                unit="the strength it needs"
                tone={v.tone}
                hint={v.text}
              />
              <StatRow>
                <Stat
                  size="sm"
                  label="Bends at the tip"
                  value={result.data.max_deflection_mm.toFixed(2)}
                  unit="mm"
                />
                <Stat
                  size="sm"
                  label="Highest stress"
                  value={result.data.max_stress_mpa.toFixed(0)}
                  unit="MPa"
                  hint={`${result.data.material} gives way near ${result.data.strength_mpa.toFixed(0)}`}
                />
              </StatRow>
              <BeamPlots data={result.data} />
              <p className="text-xs text-text-3">
                Material strength comes from a handbook. Printed parts are weaker than moulded ones.
              </p>
            </>
          )}
        </div>
      </Panel>
      <div className="grid items-start gap-3 xl:grid-cols-2">
        <Panel
          title="Which part is weakest?"
          description="All four parts at their starting sizes, in the material chosen above. The rear wing has no rule test; its load is only an example."
          bodyClassName="p-4 pt-2"
        >
          {presetResults.isError ? (
            <p role="alert" className="text-sm text-destructive">
              {presetResults.error.message}
            </p>
          ) : presetResults.data ? (
            <table className="w-full text-sm">
              <tbody>
                {presetResults.data
                  .toSorted(
                    (a, b) =>
                      (a.result.safety_factor ?? Infinity) - (b.result.safety_factor ?? Infinity),
                  )
                  .map((row) => {
                    const factor = row.result.safety_factor;
                    return (
                      <tr key={row.value} className="border-t border-border first:border-0">
                        <th scope="row" className="py-2.5 text-left font-normal">
                          {row.label}
                          <span className="block text-xs text-text-3">{row.rule}</span>
                        </th>
                        <td className="py-2.5 pl-4 text-right whitespace-nowrap text-muted-foreground">
                          {row.loadG} g
                        </td>
                        <td
                          className={cn(
                            "py-2.5 pl-4 text-right whitespace-nowrap",
                            factor != null && factor < 1 && "text-destructive",
                            factor != null && factor >= 1 && factor < 2 && "text-risk",
                          )}
                        >
                          {factor?.toFixed(1) ?? "—"}×
                        </td>
                      </tr>
                    );
                  })}
              </tbody>
            </table>
          ) : (
            <Skeleton className="h-40" />
          )}
        </Panel>
        {result.data && loadN > 0 && !inputsDirty && (
          <LoadComparison
            key={`${part}-${JSON.stringify(req)}`}
            force={force}
            predicted={result.data.max_deflection_mm}
          />
        )}
      </div>
      <Panel
        title="Compare your own versions"
        description="Keeps up to four versions exactly as they were when you added them. They stay in this browser tab only."
        actions={
          <>
            <Button size="sm" variant="ghost" disabled={captured.length === 0} onClick={exportCsv}>
              Export
            </Button>
            <Button size="sm" variant="secondary" disabled={!canCapture} onClick={capture}>
              Add this version
            </Button>
          </>
        }
        bodyClassName="p-4 pt-2"
      >
        {captured.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Set a part above, then add it here. Change one thing and add it again.
          </p>
        ) : (
          <DataTable data={captured} columns={columns} label="Your versions side by side" />
        )}
      </Panel>
    </div>
  );
}
