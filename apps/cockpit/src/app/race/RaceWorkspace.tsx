"use client";

import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { Button } from "@/components/ui/button";
import { SlidersHorizontal, Warning as AlertTriangle } from "@phosphor-icons/react";
import { Board, type BoardItem } from "@/components/board/Board";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { TelemetryChart, type TelemetryTrack } from "@/components/charts/TelemetryChart";
import { ChannelPicker } from "@/components/race/ChannelPicker";
import { CursorTable } from "@/components/race/CursorTable";
import { GhostPanel } from "@/components/race/GhostPanel";
import { ReactionTrainer } from "@/components/race/ReactionTrainer";
import { TimingTower } from "@/components/race/TimingTower";
import { loadPresets, savePresets, type RacePreset } from "@/components/race/presets";
import { deltaTimeCurve, finishGap } from "@/components/race/raceMath";
import type { RaceTrace } from "@/components/race/useRaceCar";
import { useWhatIfSweep } from "@/components/race/whatIf";
import {
  EmptyState,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  ViewerFallback,
} from "@/components/ui/primitives";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { getRaceBreakdown } from "@/lib/api/analysis";
import { listDesigns } from "@/lib/api/design";
import {
  raceMonteCarlo,
  simulateRace,
  type RaceSimulationRequest,
  type UncertaintyInput,
} from "@/lib/api/race";
import { estimateThrust } from "@/lib/thrust";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { SavedCalibrationApplication } from "@/components/race/SavedCalibrationApplication";
import { RaceInputs } from "./RaceInputs";
import { StatusBar, WorkspaceTabs } from "@/components/shell/WorkspaceTabs";

const RACE_TABS = [
  { id: "replay", label: "Replay" },
  { id: "analysis", label: "Analysis" },
  { id: "points", label: "Points" },
  { id: "calibration", label: "Calibration" },
  { id: "break", label: "Try to break it" },
] as const;
const ANALYSIS_VIEWS = [
  { value: "telemetry", label: "Telemetry" },
  { value: "spread", label: "Spread" },
  { value: "breakdown", label: "Breakdown" },
  { value: "mass", label: "Mass" },
] as const;
type RaceTab = (typeof RACE_TABS)[number]["id"];
type AnalysisView = (typeof ANALYSIS_VIEWS)[number]["value"];

function useRaceNavigation() {
  const [tab, setTab] = useState<RaceTab>("replay");
  const [analysis, setAnalysis] = useState<AnalysisView>("telemetry");
  const [trainerOpen, setTrainerOpen] = useState(false);
  useEffect(() => {
    const read = () => {
      const hash = window.location.hash.slice(1);
      const view = ANALYSIS_VIEWS.find((item) => item.value === hash);
      if (view) {
        setTab("analysis");
        setAnalysis(view.value);
        setTrainerOpen(false);
      } else if (hash === "start") {
        setTab("replay");
        setTrainerOpen(true);
      } else if (RACE_TABS.some((item) => item.id === hash)) {
        setTab(hash as RaceTab);
        setTrainerOpen(false);
      }
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  const selectTab = (next: RaceTab) => {
    setTab(next);
    setTrainerOpen(false);
    history.replaceState(null, "", `#${next === "analysis" ? analysis : next}`);
  };
  const selectAnalysis = (next: AnalysisView) => {
    setAnalysis(next);
    history.replaceState(null, "", `#${next}`);
  };
  const selectTrainer = (open: boolean) => {
    setTrainerOpen(open);
    history.replaceState(null, "", `#${open ? "start" : "replay"}`);
  };
  return { tab, analysis, trainerOpen, selectTab, selectAnalysis, selectTrainer };
}
import { SpreadPanel } from "./SpreadPanel";
import { TryToBreakIt } from "@/components/race/TryToBreakIt";
import { MassCurve } from "@/components/race/MassCurve";
import { PointsPanel } from "@/components/race/PointsPanel";
import { VarianceBudget } from "@/components/race/VarianceBudget";
import { DesignComparison } from "@/components/race/DesignComparison";
import { BreakdownPanel } from "@/components/race/BreakdownPanel";
import { CalibrationWorkbench } from "@/components/race/CalibrationWorkbench";
import {
  DEFAULT_CAR,
  DEFAULT_ESTIMATE,
  type CarParamsUi,
  type ThrustSource,
} from "./raceInputsState";
import { MetricsRow } from "./MetricsRow";
import { buildTracks, channelOf, markers, toBand } from "./raceTracks";

const RaceReplay = dynamic(() => import("@/components/race/RaceReplay").then((m) => m.RaceReplay), {
  ssr: false,
  loading: ViewerFallback,
});

const TRACK_IDS = ["velocity", "acceleration", "forces", "distance"];
const EMPTY_TIME: number[] = [];
const DEBOUNCE_MS = 120; // spec T08: live race-time and spread update, debounced

interface RaceOverrides {
  massG?: number;
  cdaCm2?: number;
  crr?: number;
  tetherN?: number;
  thrustScale?: number;
  model?: "M1" | "M2";
  trackM?: number;
}

export function RaceWorkspace() {
  const [appliedStudy, setAppliedStudy] = useState<string | null>(null);
  const [model, setModel] = useState<"M1" | "M2">("M2");
  const [car, setCar] = useState<CarParamsUi>(DEFAULT_CAR);
  const [thrustScale, setThrustScale] = useState(1);
  const [source, setSource] = useState<ThrustSource>({
    kind: "estimate",
    params: DEFAULT_ESTIMATE,
  });
  const [unc, setUnc] = useState<UncertaintyInput>({
    thrust: 0.05,
    cda: 0.05,
    mass: 0.005,
    crr: 0.2,
    cartridge_mass_half_range_g: 0.5,
  });
  const [playhead, setPlayhead] = useState({ key: "", time: 0 });
  const [delta, setDelta] = useState({ a: 0, b: 0 });
  const [order, setOrder] = useState<string[]>(TRACK_IDS);
  const [visible, setVisible] = useState<Record<string, boolean>>({});
  const [yZoom, setYZoom] = useState<Record<string, number>>({});
  const [presets, setPresets] = useState<RacePreset[]>([]);
  const [presetNote, setPresetNote] = useState<string | null>(null);
  const [ghostId, setGhostId] = useState<string | null>(null);
  const [ghostCdaCm2, setGhostCdaCm2] = useState(30);
  const [fileError, setFileError] = useState<string | null>(null);

  // localStorage is client-only: hydrate presets after mount so SSR never reads it.
  const presetsReady = useRef(false);
  useEffect(() => {
    if (presetsReady.current) return;
    presetsReady.current = true;
    const loaded = loadPresets();
    setPresets(loaded.presets);
    setPresetNote(loaded.error);
  }, []);

  const trace = useMemo(
    () => (source.kind === "estimate" ? estimateThrust(source.params) : source.trace),
    [source],
  );
  const thrustProvenance: "estimated" | "measured" =
    source.kind === "estimate"
      ? "estimated"
      : source.provenance === "measured"
        ? "measured"
        : "estimated";

  const buildRequest = useCallback(
    (over: RaceOverrides = {}): RaceSimulationRequest => {
      const scale = over.thrustScale ?? thrustScale;
      const massG = over.massG ?? car.massG;
      const cdaCm2 = over.cdaCm2 ?? car.cdaCm2;
      const crr = over.crr ?? car.crr;
      const mdl = over.model ?? model;
      const trackM = over.trackM ?? car.trackM;
      return {
        model: mdl,
        mass_kg: massG / 1000,
        track_length_m: trackM,
        thrust: {
          t_s: trace.t_s,
          force_n: scale === 1 ? trace.force_n : trace.force_n.map((f) => f * scale),
          provenance: thrustProvenance,
          source: source.kind === "estimate" ? "parametric estimate (Race workspace)" : source.name,
        },
        cda_m2: cdaCm2 / 10_000,
        crr,
        tether_force_n: over.tetherN ?? car.tetherN ?? 0,
        rho_kg_m3: car.rho,
        input_provenance: "estimated",
      };
    },
    [car, model, thrustScale, trace, thrustProvenance, source],
  );
  const sweepBuild = useCallback(
    (param: "massG" | "cdaCm2" | "crr" | "thrustScale", value: number) =>
      buildRequest({ [param]: value }),
    [buildRequest],
  );
  const { curves, running, sweep } = useWhatIfSweep(sweepBuild, unc);

  const activePreset = ghostId ? (presets.find((p) => p.id === ghostId) ?? null) : null;
  const ghostRequest: RaceSimulationRequest = activePreset
    ? buildRequest({
        massG: activePreset.massG,
        cdaCm2: activePreset.cdaCm2,
        crr: activePreset.crr,
        tetherN: activePreset.tetherN ?? 0,
        thrustScale: activePreset.thrustScale,
        model: activePreset.model,
      })
    : buildRequest({ cdaCm2: ghostCdaCm2 });

  const valid =
    car.massG > 1 &&
    car.massG <= 1000 &&
    car.trackM >= 1 &&
    car.trackM <= 100 &&
    car.cdaCm2 >= 0 &&
    car.cdaCm2 <= 500 &&
    car.crr >= 0 &&
    car.crr <= 1 &&
    car.rho > 0.5 &&
    car.rho < 1.5 &&
    thrustScale >= 0.05 &&
    thrustScale <= 5;

  const request = useDebouncedValue(buildRequest(), DEBOUNCE_MS);
  const requestKey = JSON.stringify(request);
  const cursor = playhead.key === requestKey ? playhead.time : 0;
  const setCursor = useCallback(
    (time: number) => setPlayhead({ key: requestKey, time }),
    [requestKey],
  );
  const debouncedGhost = useDebouncedValue(ghostRequest, DEBOUNCE_MS);

  const sim = useQuery({
    queryKey: ["race-sim", request],
    queryFn: () => simulateRace(request),
    enabled: valid,
    placeholderData: (previous) => previous,
  });
  const mc = useQuery({
    queryKey: ["race-mc", request, unc],
    queryFn: () => raceMonteCarlo(request, unc, 1000, 0, true),
    enabled: valid,
    placeholderData: (previous) => previous,
  });
  const ghost = useQuery({
    queryKey: ["race-sim-ghost", debouncedGhost],
    queryFn: () => simulateRace(debouncedGhost),
    enabled: valid,
    placeholderData: (previous) => previous,
  });

  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns, staleTime: 60_000 });
  const [pickedDesign, setPickedDesign] = useState("");
  const [ghostGeometry, setGhostGeometry] = useState("");
  const designId = pickedDesign || designs.data?.[0]?.design_id;
  const time = sim.data?.time_axis.values ?? EMPTY_TIME;
  const tEnd = time.length ? time[time.length - 1] : 0;
  const cursorT = tEnd > 0 ? Math.min(cursor, tEnd) : cursor;

  // Seed the delta cursors once (start and mid-run) so A/B are usable straight away.
  const seeded = useRef(false);
  useEffect(() => {
    if (seeded.current || time.length < 2) return;
    seeded.current = true;
    setDelta({ a: time[0], b: (time[0] + time[time.length - 1]) / 2 });
  }, [time]);

  const primaryTrace: RaceTrace | null = useMemo(
    () =>
      sim.data
        ? { time: sim.data.time_axis.values, position: channelOf(sim.data, "position") }
        : null,
    [sim.data],
  );
  const ghostTrace: RaceTrace | null = useMemo(
    () =>
      ghost.data
        ? { time: ghost.data.time_axis.values, position: channelOf(ghost.data, "position") }
        : null,
    [ghost.data],
  );
  const deltaPoints = useMemo(
    () => (primaryTrace && ghostTrace ? deltaTimeCurve(primaryTrace, ghostTrace, 80) : []),
    [primaryTrace, ghostTrace],
  );
  // Keep chart inputs stable while the shared cursor moves; recreating native charts
  // on every animation frame generates avoidable canvas/heap churn.
  const eventMarkers = useMemo(() => (sim.data ? markers(sim.data, time) : []), [sim.data, time]);
  const trajectoryBand = useMemo(
    () => toBand(mc.data?.trajectory_band),
    [mc.data?.trajectory_band],
  );
  const primaryTime = sim.data?.finished === true ? (sim.data.time_s ?? null) : null;
  const ghostTime = ghost.data?.finished === true ? (ghost.data.time_s ?? null) : null;
  const gapRaw = finishGap(primaryTime, ghostTime);
  const gapMs = gapRaw === null ? null : gapRaw * 1000;
  const gapNote = !ghost.data
    ? "waiting for ghost run"
    : primaryTime === null
      ? "primary DNF"
      : ghostTime === null
        ? "ghost DNF"
        : "—";

  const tracks = useMemo<TelemetryTrack[]>(
    () => (sim.data ? buildTracks(sim.data) : []),
    [sim.data],
  );
  const shownTracks = useMemo(
    () =>
      order
        .flatMap((id) => tracks.find((t) => t.id === id) ?? [])
        .filter((t) => visible[t.id] ?? true),
    [order, tracks, visible],
  );

  const persistPresets = (next: RacePreset[]) => {
    setPresets(next);
    setPresetNote(savePresets(next));
  };
  const addPreset = (preset: RacePreset) => {
    if (presets.some((p) => p.name.toLowerCase() === preset.name.toLowerCase())) return;
    persistPresets([...presets, preset]);
  };
  const applyPreset = (preset: RacePreset) => {
    setAppliedStudy(null);
    setCar((c) => ({
      ...c,
      massG: preset.massG,
      cdaCm2: preset.cdaCm2,
      crr: preset.crr,
      tetherN: preset.tetherN ?? 0,
      rho: preset.rho,
      trackM: preset.trackM,
    }));
    setModel(preset.model);
    setThrustScale(preset.thrustScale);
  };
  const deletePreset = (id: string) => {
    persistPresets(presets.filter((p) => p.id !== id));
    if (ghostId === id) setGhostId(null);
  };

  const dragging = sim.isFetching || mc.isFetching;
  const { tab, analysis, trainerOpen, selectTab, selectAnalysis, selectTrainer } =
    useRaceNavigation();
  const [measuredReactionMs, setMeasuredReactionMs] = useState("");
  const reactionMs = measuredReactionMs.trim() === "" ? null : Number(measuredReactionMs);
  const breakdown = useQuery({
    queryKey: ["race-breakdown", request],
    queryFn: () => getRaceBreakdown(request, 0),
    enabled: valid && tab === "analysis" && analysis === "breakdown",
  });
  const [inputsOpen, setInputsOpen] = useState(false);

  const p = mc.data?.percentiles_s;
  const status = [
    ...(appliedStudy ? [{ label: "Calibration", value: appliedStudy }] : []),
    {
      label: "Time",
      value:
        sim.data?.finished && sim.data.time_s != null ? `${sim.data.time_s.toFixed(3)} s` : "DNF",
    },
    {
      label: "9 in 10 runs",
      value: p?.p50 != null ? `${p.p5.toFixed(3)}–${p.p95.toFixed(3)} s` : "—",
    },
    { label: "Peak", value: `${(sim.data?.peak_speed_m_s ?? 0).toFixed(2)} m/s` },
    {
      label: "Gap to comparison",
      value: gapMs != null ? `${gapMs > 0 ? "+" : ""}${gapMs.toFixed(0)} ms` : "—",
    },
    { label: "Evidence", value: "unvalidated", tone: "risk" as const },
  ];

  const replayItems: BoardItem[] = [
    ...(primaryTrace
      ? [
          {
            id: "timing",
            title: "Timing",
            span: 5,
            node: (
              <TimingTower
                primary={primaryTrace}
                ghost={ghostTrace}
                lengthM={car.trackM}
                primaryTime={primaryTime}
                cursor={cursor}
                primaryName={designId}
                ghostName={activePreset?.name ?? "Comparison car"}
                ghostTime={ghost.data?.finished === true ? (ghost.data.time_s ?? null) : null}
              />
            ),
          },
        ]
      : []),
    {
      id: "ghost",
      title: "Ghost race",
      span: 7,
      height: 420,
      node: (
        <GhostPanel
          presets={presets}
          selectedId={ghostId}
          onSelect={setGhostId}
          manualCdaCm2={ghostCdaCm2}
          onManualCda={setGhostCdaCm2}
          gapMs={gapMs}
          gapNote={gapNote}
          curve={deltaPoints}
          busy={ghost.isFetching}
          geometry={
            <select
              value={ghostGeometry}
              onChange={(event) => setGhostGeometry(event.target.value)}
              aria-label="Comparison car"
              className="h-8 min-w-0 px-2.5 text-xs"
            >
              <option value="">Same design</option>
              {designs.data?.map((item) => (
                <option key={item.design_id} value={item.design_id}>
                  {item.design_id}
                </option>
              ))}
            </select>
          }
        />
      ),
    },
  ];
  const telemetryItems: BoardItem[] = [
    {
      id: "telemetry",
      title: "Telemetry",
      span: 9,
      height: 620,
      node: (
        <Panel
          title="Telemetry"
          actions={
            <>
              {dragging && <span className="text-xs text-muted-foreground">updating…</span>}
              <ProvenanceBadge value="predicted" />
            </>
          }
          bodyClassName="flex min-h-0 flex-1 flex-col gap-2 p-2"
        >
          {sim.data ? (
            <>
              <div className="min-h-0 flex-1">
                <TelemetryChart
                  time={time}
                  tracks={shownTracks}
                  markers={eventMarkers}
                  band={trajectoryBand}
                  bandTrackId="velocity"
                  yZoom={yZoom}
                  cursor={cursor}
                  delta={delta}
                  onCursor={(next) => setCursor(Math.min(next, tEnd || next))}
                  onDelta={(which, t) => setDelta((d) => ({ ...d, [which]: t }))}
                />
              </div>
              <ChannelPicker
                tracks={tracks}
                order={order}
                visible={visible}
                yZoom={yZoom}
                onToggle={(id) => setVisible((v) => ({ ...v, [id]: !(v[id] ?? true) }))}
                onReorder={setOrder}
                onZoom={(id, zoom) => setYZoom((z) => ({ ...z, [id]: zoom }))}
              />
            </>
          ) : (
            <div className="min-h-0 flex-1 animate-pulse rounded-lg bg-surface-2" />
          )}
        </Panel>
      ),
    },
    ...(sim.data
      ? [
          {
            id: "cursor",
            title: "Cursor",
            span: 3,
            node: (
              <Panel title="Cursor" bodyClassName="overflow-x-auto p-0">
                <CursorTable time={time} tracks={shownTracks} cursor={cursorT} delta={delta} />
              </Panel>
            ),
          },
        ]
      : []),
  ];

  return (
    <>
      <WorkspaceTabs
        title="Race"
        tabs={RACE_TABS}
        value={tab}
        onChange={selectTab}
        right={
          <>
            {dragging && <span className="text-xs text-muted-foreground">updating…</span>}
            <select
              aria-label="Replay car design"
              value={designId ?? ""}
              onChange={(event) => setPickedDesign(event.target.value)}
              className="h-8 max-w-40 px-2.5 text-sm"
            >
              {designs.data?.map((item) => (
                <option key={item.design_id} value={item.design_id}>
                  {item.design_id}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              variant="secondary"
              aria-pressed={inputsOpen}
              onClick={() => setInputsOpen((value) => !value)}
            >
              <SlidersHorizontal /> Inputs
            </Button>
          </>
        }
      />
      <div className="flex flex-1 items-start gap-3 px-3 pb-3">
        <div className="min-w-0 flex-1 space-y-3">
          {tab === "analysis" && (
            <SegmentedControl
              label="Analysis view"
              value={analysis}
              onChange={selectAnalysis}
              options={ANALYSIS_VIEWS}
            />
          )}
          {(!valid || sim.error || mc.error) && (
            <MetricsRow sim={sim.data} mc={mc.data} error={sim.error ?? mc.error} valid={valid} />
          )}
          {tab === "replay" && (
            <>
              <div className="h-[calc(100dvh-7.5rem)] min-h-[480px]">
                {designId && primaryTrace ? (
                  <RaceReplay
                    trackM={car.trackM}
                    designId={designId}
                    ghostDesignId={ghostTrace ? ghostGeometry || designId : null}
                    primary={primaryTrace}
                    ghost={ghostTrace}
                    cursor={cursor}
                    onCursor={setCursor}
                    primaryName={designId}
                    comparisonName={activePreset?.name ?? "Comparison car"}
                  />
                ) : (
                  <EmptyState
                    icon={<AlertTriangle size={18} />}
                    title={designs.data?.length === 0 ? "No car yet" : "Working out the race"}
                  >
                    {designs.error?.message ??
                      (designs.data?.length === 0
                        ? "Import a car in Design Studio, then race it here."
                        : "The race model is still running.")}
                  </EmptyState>
                )}
              </div>
              <Dialog open={trainerOpen} onOpenChange={selectTrainer}>
                <DialogTrigger asChild>
                  <Button variant="outline">Start-light trainer</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Start-light trainer</DialogTitle>
                    <DialogDescription>
                      Press R or tap the lights to start and react.
                    </DialogDescription>
                  </DialogHeader>
                  {trainerOpen && <ReactionTrainer />}
                </DialogContent>
              </Dialog>
              <Board id="race-replay" items={replayItems} />
            </>
          )}
          {tab === "analysis" && analysis === "telemetry" && (
            <Board id="race-telemetry" items={telemetryItems} />
          )}
          {tab === "analysis" && analysis === "spread" && (
            <SpreadPanel
              data={mc.data}
              error={mc.error}
              fetching={mc.isFetching}
              uncertainty={unc}
              onUncertainty={setUnc}
            />
          )}
          {tab === "analysis" && analysis === "mass" && <MassCurve race={request} />}
          {tab === "analysis" && analysis === "breakdown" && (
            <>
              <BreakdownPanel
                data={breakdown.data}
                error={breakdown.error}
                reactionMs={
                  reactionMs != null && Number.isFinite(reactionMs) && reactionMs >= 0
                    ? reactionMs
                    : null
                }
                reactionInput={measuredReactionMs}
                onReactionInput={setMeasuredReactionMs}
              />
              {valid && <DesignComparison race={request} />}
              {breakdown.data && (
                <VarianceBudget msPerCm2={breakdown.data.exchange_rates.ms_per_cm2_cda} />
              )}
            </>
          )}
          {tab === "points" && (
            <PointsPanel
              baselineTime={sim.data?.time_s ?? null}
              baselineSpread={p ? Math.max((p.p95 - p.p5) / 3.29, 0.001) : null}
            />
          )}
          {tab === "break" && <TryToBreakIt />}
          {tab === "calibration" && (
            <>
              <SavedCalibrationApplication
                massG={car.massG}
                trackM={car.trackM}
                onApply={(application) => {
                  setCar((current) => ({
                    ...current,
                    cdaCm2: application.cda_m2 * 10000,
                    crr: application.crr,
                    rho: application.rho_kg_m3,
                    tetherN: 0,
                  }));
                  setSource({
                    kind: "file",
                    name: `Saved calibration ${application.study_id}`,
                    provenance: "estimated",
                    trace: { t_s: application.thrust_t_s, force_n: application.thrust_force_n },
                  });
                  setModel("M2");
                  setThrustScale(application.thrust_scale);
                  setAppliedStudy(application.study_id);
                }}
              />
              <CalibrationWorkbench />
            </>
          )}
        </div>
        {inputsOpen && (
          <aside
            aria-label="Race inputs"
            className="sticky top-(--bar) max-h-[calc(100dvh-var(--bar)-1rem)] w-80 shrink-0 overflow-y-auto overscroll-contain"
          >
            <RaceInputs
              model={model}
              onModel={(value) => {
                setModel(value);
                setAppliedStudy(null);
              }}
              car={car}
              onCar={(patch) => {
                setCar((c) => ({ ...c, ...patch }));
                setAppliedStudy(null);
              }}
              thrustScale={thrustScale}
              onThrustScale={(value) => {
                setThrustScale(value);
                setAppliedStudy(null);
              }}
              source={source}
              onSource={(value) => {
                setSource(value);
                setAppliedStudy(null);
              }}
              onFileError={setFileError}
              curves={curves}
              running={running}
              sweep={sweep}
              thrustProvenance={thrustProvenance}
              presets={presets}
              presetNote={
                fileError ? `${presetNote ?? ""} ${fileError}`.trim() || null : presetNote
              }
              onAddPreset={addPreset}
              onRenamePreset={(id, name) =>
                persistPresets(presets.map((item) => (item.id === id ? { ...item, name } : item)))
              }
              onDeletePreset={deletePreset}
              onApplyPreset={applyPreset}
            />
          </aside>
        )}
      </div>
      <StatusBar items={status} />
    </>
  );
}
