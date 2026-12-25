"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ArrowUpRight } from "@phosphor-icons/react";
import { Board, type BoardItem } from "@/components/board/Board";
import { Input } from "@/components/ui/input";
import { Stat, StatRow } from "@/components/ui/stat";
import { groupParts, massBalance } from "@/lib/partGroups";
import { Metric, Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { type Provenance } from "@/lib/api/client";
import { getDesignGeometry, type DesignGeometry } from "@/lib/api/design";
import { getForgeChecks, type RuleCheck } from "@/lib/api/forge";
import { getOracleState } from "@/lib/api/oracle";
import { listPredictions } from "@/lib/api/predictions";
import { useSeason } from "@/lib/season";
import { cn } from "@/lib/utils";
import { fmt } from "@/lib/format";

const MIN_MASS_G = 50;

type Tile = {
  label: string;
  value: string;
  unit?: string;
  sub?: string;
  tone?: "risk" | "danger";
  source?: Provenance;
};

/** Weight from the density of each kind of part, so thirteen solids need four numbers, not thirteen. */
function MassEstimate({
  parts,
  sourceFile,
}: {
  parts: DesignGeometry["parts"];
  sourceFile: string;
}) {
  const [densities, setDensities] = useState<Record<string, string>>({});
  const kinds = groupParts(parts, sourceFile);
  const balance = massBalance(parts, sourceFile, densities);
  const missing = kinds.filter((kind) => !(Number(densities[kind.name]) > 0));
  return (
    <Panel
      title="How heavy is it, and where?"
      description="Give each kind of part the density of the finished piece. Print infill and hollow spaces the CAD does not show make it lower than the raw material."
      actions={<ProvenanceBadge value="estimated" />}
      bodyClassName="grid gap-x-12 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
    >
      <table className="w-full self-start text-sm">
        <thead className="text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="py-1.5 text-left font-normal">
              Part
            </th>
            <th scope="col" className="py-1.5 pl-4 text-right font-normal">
              Volume
            </th>
            <th scope="col" className="py-1.5 pl-4 text-right font-normal">
              Density, kg/m³
            </th>
            <th scope="col" className="w-20 py-1.5 pl-4 text-right font-normal">
              Mass
            </th>
          </tr>
        </thead>
        <tbody>
          {kinds.map((kind) => {
            const grams = kind.volumeM3 * Number(densities[kind.name] ?? Number.NaN) * 1000;
            return (
              <tr key={kind.name} className="border-t border-border">
                <th scope="row" className="py-2 text-left font-normal">
                  {kind.name}
                  {kind.count > 1 && <span className="ml-1.5 text-text-3">× {kind.count}</span>}
                </th>
                <td className="py-2 pl-4 text-right whitespace-nowrap text-muted-foreground">
                  {fmt(kind.volumeM3 * 1e6, 1)} cm³
                </td>
                <td className="py-1.5 pl-4">
                  <Input
                    type="number"
                    min={0}
                    step="any"
                    size="compact"
                    className="ml-auto flex w-24"
                    aria-label={`Density of ${kind.name.toLowerCase()} in kg/m³`}
                    value={densities[kind.name] ?? ""}
                    onChange={(event) =>
                      setDensities({ ...densities, [kind.name]: event.target.value })
                    }
                  />
                </td>
                <td className="py-2 pl-4 text-right whitespace-nowrap">
                  {grams > 0 ? `${fmt(grams, 1)} g` : <span className="text-text-3">—</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {balance ? (
        <div className="space-y-6">
          <Stat
            size="lg"
            label="Estimated mass"
            value={fmt(balance.massG, 1)}
            unit="g"
            tone={balance.massG < MIN_MASS_G ? "danger" : "default"}
            hint={
              balance.massG < MIN_MASS_G
                ? `Below the ${MIN_MASS_G} g minimum`
                : `${fmt(balance.massG - MIN_MASS_G, 1)} g over the ${MIN_MASS_G} g minimum, which does not count the cartridge`
            }
          />
          {balance.centreMm ? (
            <StatRow>
              <Stat
                size="sm"
                label="Balance point from nose"
                value={fmt(balance.centreMm[0], 1)}
                unit="mm"
              />
              <Stat
                size="sm"
                label="Off the centre line"
                value={fmt(balance.centreMm[1], 1)}
                unit="mm"
              />
              <Stat
                size="sm"
                label="Above the track"
                value={fmt(balance.centreMm[2], 1)}
                unit="mm"
              />
            </StatRow>
          ) : (
            <p className="text-xs text-muted-foreground">
              Import the STEP file again to see the balance point.
            </p>
          )}
        </div>
      ) : (
        <div className="space-y-1.5">
          <p className="text-[0.9375rem]">Not known yet.</p>
          <p className="text-xs text-muted-foreground">
            Still needs a density for {missing.map((kind) => kind.name.toLowerCase()).join(", ")}.
          </p>
        </div>
      )}
    </Panel>
  );
}

/** Everything known about one design on one screen; each card links to its full analysis. */
export function OutputsPanel({
  design,
  onFocus,
}: {
  design?: string;
  onFocus?: (check: RuleCheck) => void;
}) {
  const geom = useQuery({
    queryKey: ["design-geometry", design],
    queryFn: () => getDesignGeometry(design!),
    enabled: !!design,
  });
  const [season] = useSeason();
  const forge = useQuery({
    queryKey: ["forge", design, season],
    queryFn: () => getForgeChecks(design!, season),
    enabled: !!design,
  });
  const oracle = useQuery({ queryKey: ["oracle-state"], queryFn: getOracleState });
  const preds = useQuery({ queryKey: ["predictions"], queryFn: listPredictions });

  if (!design) {
    return (
      <p className="p-10 text-center text-sm text-muted-foreground">
        Pick a design to see its outputs.
      </p>
    );
  }

  const checks = forge.data?.checks ?? [];
  const count = (s: RuleCheck["state"]) => checks.filter((c) => c.state === s).length;
  const fails = count("fail_cad");
  const risks = count("at_risk");
  const par = forge.data?.points_at_risk;
  const latest = preds.data?.at(-1);
  const g = geom.data;
  const massCheck = checks.find((c) => /mass/i.test(c.name));

  const tiles: Tile[] = [
    {
      label: "Frontal area",
      value: g ? fmt(g.frontal_area_m2 * 1e4, 1) : "—",
      unit: "cm²",
      sub: g
        ? `${fmt(g.length_m * 1e3, 1)} × ${fmt(g.width_m * 1e3, 1)} × ${fmt(g.height_m * 1e3, 1)} mm`
        : undefined,
      source: "estimated",
    },
    {
      label: "Optimiser's best drag area",
      value: oracle.data ? fmt(oracle.data.best.cda_m2 * 1e4, 1) : "—",
      unit: "cm²",
      sub: "The optimiser's study car, not this design",
      source: oracle.data?.provenance === "synthetic" ? "synthetic" : "simulated",
    },
    latest
      ? {
          label: "Locked race prediction",
          value: fmt(latest.predicted.value, 3),
          unit: "s",
          sub: `${fmt(latest.interval_low.value, 3)} to ${fmt(latest.interval_high.value, 3)} s`,
          source: "predicted",
        }
      : {
          label: "Optimiser's best time",
          value: oracle.data ? fmt(oracle.data.best.race_time_s, 3) : "—",
          unit: "s",
          sub: "Same study car, not this design",
          source: oracle.data?.provenance === "synthetic" ? "synthetic" : "predicted",
        },
    {
      label: "Mass",
      value: massCheck?.value != null ? fmt(massCheck.value, 1) : "—",
      unit: "g",
      sub: `At least ${MIN_MASS_G} g. Weigh the car`,
      tone: massCheck?.value != null && massCheck.value < MIN_MASS_G ? "danger" : undefined,
      source: massCheck?.value != null ? "estimated" : undefined,
    },
    {
      label: "Rules",
      value: `${fails ? fails : risks}`,
      unit: fails ? "failing" : "at risk",
      sub: `${count("manual_review")} more to check by hand`,
      tone: fails ? "danger" : risks ? "risk" : undefined,
    },
    {
      label: "Points at stake",
      value: par ? fmt(par.failing_points + par.at_risk_points, 0) : "—",
      unit: "pts",
      sub: par ? `${fmt(par.failing_points, 0)} of them already failing` : undefined,
      tone: par && par.failing_points > 0 ? "danger" : undefined,
    },
  ];

  const ranked = checks
    .filter((c) => c.state === "fail_cad" || c.state === "at_risk")
    .toSorted((a, b) => (a.margin ?? 0) - (b.margin ?? 0))
    .slice(0, 8);

  const kinds = groupParts(g?.parts ?? [], g?.source_file);
  const largest = kinds[0]?.volumeM3 ?? 1;

  const loading = geom.isPending || forge.isPending;

  const items: BoardItem[] = [
    {
      id: "rules",
      title: "Rules to fix first",
      span: 7,
      node: (
        <Panel
          title="Rules to fix first"
          description="Worst first. Click one to see the part in CAD."
          actions={
            <a
              href="#rules"
              className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
            >
              All rules <ArrowUpRight className="size-3.5" />
            </a>
          }
        >
          {ranked.length === 0 ? (
            <p className="p-4 text-sm text-muted-foreground">
              Nothing to fix. The rest are checked by hand.
            </p>
          ) : (
            <ul className="p-4 pt-2 text-sm">
              {ranked.map((c) => (
                <li key={c.rule_id} className="border-t border-border first:border-0">
                  <button
                    type="button"
                    disabled={!onFocus}
                    title={onFocus ? "Show in CAD" : undefined}
                    onClick={() => onFocus?.(c)}
                    className="flex w-full items-baseline justify-between gap-6 rounded py-2.5 text-left outline-none enabled:hover:underline focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="min-w-0 truncate">{c.name}</span>
                    <span
                      className={cn(
                        "shrink-0 text-xs",
                        c.state === "fail_cad" ? "text-destructive" : "text-risk",
                      )}
                    >
                      {c.margin == null
                        ? "At risk"
                        : `${fmt(Math.abs(c.margin), 1)} ${c.unit} ${c.margin >= 0 ? "to spare" : c.state === "fail_cad" ? "outside" : "outside, check by hand"}`}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      ),
    },
    {
      id: "volume",
      title: "What takes up the volume?",
      span: 5,
      node: (
        <Panel
          title="What takes up the volume?"
          actions={
            <ProvenanceBadge value="estimated" title="Calculated from nominal CAD geometry" />
          }
          description="CAD volume of each kind of part, biggest first."
        >
          <ul className="flex flex-col gap-3 p-4 pt-3">
            {kinds.map((kind) => (
              <li
                key={kind.name}
                className="grid grid-cols-[minmax(0,9rem)_1fr_4.5rem] items-center gap-3 text-sm"
              >
                <span className="truncate" title={kind.name}>
                  {kind.name}
                  {kind.count > 1 && <span className="ml-1.5 text-text-3">× {kind.count}</span>}
                </span>
                <span className="h-1.5 rounded-full bg-secondary" aria-hidden>
                  <span
                    className="block h-full rounded-full bg-brand"
                    style={{ width: `${(kind.volumeM3 / largest) * 100}%` }}
                  />
                </span>
                <span className="text-right">
                  {fmt(kind.volumeM3 * 1e6, 1)}{" "}
                  <span className="text-xs text-muted-foreground">cm³</span>
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      ),
    },
    ...(g
      ? [
          {
            id: "mass",
            title: "How heavy is it, and where?",
            span: 12,
            node: <MassEstimate key={g.source_sha256} parts={g.parts} sourceFile={g.source_file} />,
          },
        ]
      : []),
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {loading
          ? tiles.map((t) => <Skeleton key={t.label} className="h-[92px] rounded-lg" />)
          : tiles.map((t) => (
              <Metric
                key={t.label}
                label={t.label}
                value={t.value}
                unit={t.unit}
                hint={t.sub}
                tone={t.tone}
                provenance={t.source}
              />
            ))}
      </div>
      <Board id="outputs" items={items} />
    </div>
  );
}
