# Third-party code

> 2026-12-23: the f1-dash timing components and the racing-game gauge and results panel were removed from the app. Their entries below are kept as history.

Daedalus X is AGPL-3.0-or-later. Bundled third-party code keeps its own licence and copyright.

| Component | Source | Licence | Where |
|---|---|---|---|
| Formula Blood | https://github.com/robzilla1738/Formula-Blood | MIT | `apps/cockpit/src/scene/race/rain.ts` and the wet road in `circuit.ts` (techniques ported from its shaders to TSL; no code or assets shipped) |
| Apex Formula (e5292b8) | https://github.com/bridge-mind/apex-formula | MIT, Copyright (c) 2026 BridgeMind | `apps/race` (the race game: our circuits, car, lap recorder, 2026 grip and power saving added); licence in `apps/race/LICENSE` |
| LibreCorsa (6cd057f) | https://github.com/librecorsa/librecorsa | AGPL-3.0-or-later, Copyright (c) Alp Yalay | `apps/race/src/render/gt7*.ts` (tone mapping), `apps/race/public/surface` (Poly Haven CC0 scans it packed), corner points in `racing/circuits.py`; no hosted cars, circuits or sounds |
| OpenF1 | https://openf1.org | CC BY-NC-SA 4.0 | `racing/gps`, `apps/race/src/track/real-circuits.json`, and what the F1 analysis page downloads |
| TUMFTM racetrack database | https://github.com/TUMFTM/racetrack-database | LGPL-3.0 | road shape and widths in `real-circuits.json` |
| Chili3D v0.8.0 (commit e35a8ee) | https://github.com/xiangechen/chili3d | AGPL-3.0 | `apps/cockpit/public/cad` (built; Microsoft Clarity tracking removed) |
| pmndrs/racing-game (7816a5d) | https://github.com/pmndrs/racing-game | MIT | Camera/light setup adapted in `components/race/scene/BroadcastRig.tsx`; licence in `docs/licenses/pmndrs-racing-game-MIT.txt` |
| slowlydev/f1-dash (d21607a) | https://github.com/slowlydev/f1-dash | AGPL-3.0 | Mini-sector status display adapted in `components/race/timing/MiniSectors.tsx`; timing layout informed by LeaderBoard/DriverGap; licence in `docs/licenses/f1-dash-AGPL-3.0.txt` |
| pmndrs/postprocessing | https://github.com/pmndrs/postprocessing | Zlib | npm dependency via `@react-three/postprocessing`: SMAA and restrained bloom in the replay |

Rebuild Chili3D: clone it into `vendor/chili3d` at the commit above, `git apply ../../patches/chili3d.patch` (our changes: no branding, no AI assistant or API key, no tracking, opens straight into a design, dark theme, same-origin named-part focus with selection and camera fit), `npm ci && npm run build && node scripts/build-plugins.mjs`, then copy `dist/` to `apps/cockpit/public/cad`. Preserve the upstream `LICENSE` in that destination (the build does not copy it).


## Scope of reuse (2026-11-02)

- **Full upstream application:** Chili3D is a patched, rebuilt upstream CAD app connected to our designs.
- **Direct component adaptations:** racing-game's gauge/results and four f1-dash driver timing components are imported and connected. Source mappings follow below. Our straight-track geometry and TITAN trajectory interpolation remain domain-specific code; the complete games/dashboards were not imported.
- **Actual library integrations:** uPlot telemetry, React Flow/Dagre evidence lineage, SALib sensitivity and Dockview Pit Wall layouts are connected. ECharts remains in other analytical panels. React Three Fiber, drei, postprocessing, build123d/OpenCascade, PyVista, OpenFOAM and Typst provide rendering, geometry, solver and document machinery.
- **Not adopted:** FoamPilot, F3D, FastF1, SU2 and Ax/BoTorch/Optuna. BoTorch, OpenMDAO and trame are explicitly skipped by current scope. Their presence in earlier research does not mean they are connected. The GP currently uses NumPy/SciPy.



## Additional direct component adaptations — reuse pass 1

Pinned racing-game `7816a5d954b75e6ad853ae4e4f0cbbd628072643` (MIT): `src/ui/Speed/Gauge.tsx` → `components/race/upstream/SpeedGauge.tsx`; `src/ui/LeaderBoard.tsx` Score/Scores and `src/ui/Finished.tsx` result structure → `components/race/upstream/ReplayResults.tsx`.

Pinned f1-dash `d21607afbbab44a97863a605bad174d3c92367f2` (AGPL-3.0): `dashboard/src/components/driver/{DriverTag,DriverGap,DriverLapTime,DriverMiniSectors}.tsx` → corresponding files in `components/race/timing/`. Original rendering logic retained where applicable; source stores/feed types replaced with typed adapters to our model results; layout and units restyled. Full mapping and exclusions: MASTER-PLAN §26 (deleted file; read it with `git show 8cca6e1:docs/build/MASTER-PLAN.md`). Existing retained licence texts apply. Earlier scope notes describe the first pass before these additional imports.


## Additional library integrations — reuse pass 2

| Library | Licence | Actual use |
|---|---|---|
| [uPlot 1.6.32](https://github.com/leeoniya/uPlot) | MIT | TelemetryChart: native canvas rendering, synchronized cursors, zoom and percentile bands; replaces the telemetry ECharts renderer |
| [React Flow 12.12.0](https://github.com/xyflow/xyflow) | MIT | Lazy-loaded EvidenceLineage: nodes/edges, pan/zoom/fit and record selection, connected to stored evidence |
| [Dagre 3.1.3](https://github.com/dagrejs/dagre) | MIT | Graph layout through React Flow's documented Dagre integration pattern |

Retained distribution licence texts: `docs/licenses/uplot-LICENSE.txt`, `docs/licenses/xyflow-react-LICENSE.txt`, `docs/licenses/dagrejs-dagre-LICENSE.txt`. React Flow/Dagre example reference: https://reactflow.dev/examples/layout/dagre. Earlier “not adopted” notes are historical and superseded for uPlot/xyflow by this section. Postprocessing is now pinned to 6.39.6 to support the installed Three.js version.


## SALib integration — reuse pass 3

[SALib 1.6.0](https://github.com/SALib/SALib), MIT, provides actual Sobol and Morris samplers/analysers in `src/daedalus/sensitivity.py`. API/UI adapt their results to the current ORACLE GP; estimators were not rewritten. Licence retained in `docs/licenses/SALib-LICENSE.txt`. Official reference researched with TinyFish: https://salib.readthedocs.io/en/latest/user_guide/basics.html.


## Dockview integration — reuse pass 4

[Dockview React 8.8.3](https://github.com/dockview/dockview), MIT, supplies the actual Pit Wall Overview docking engine: tabs, pane splits, drag/drop, resizing and native layout serialization. `PitWallDock.tsx` adapts existing real panel content through React context; `dockLayout.ts` declares the default layout. The library is lazy-loaded with Overview. Compact and wide layouts save separately on this device; reset restores all panels. No standalone upstream application is claimed. Distribution licence retained at `docs/licenses/dockview-LICENSE.txt`; the installed package declares MIT and its full `LICENCE.md` was inspected (the old repository metadata alone returned NOASSERTION).

## ORACLE benchmark and table integration — 2026-11-03

- [Optuna 5.0.0](https://github.com/optuna/optuna), MIT: native TPESampler/CmaEsSampler ask/tell, with [cmaes 0.13.1](https://github.com/CyberAgentAILab/cmaes), MIT. Existing SciPy supplies Sobol/LHS and Student-t intervals. `oracle_benchmark.py` adapts the actual algorithms to an explicitly synthetic equal-budget objective; it does not implement substitute TPE/CMA algorithms. Distribution licences retained in `docs/licenses/optuna-LICENSE.txt` and `docs/licenses/cmaes-LICENSE.txt`.
- [TanStack Table](https://github.com/TanStack/table), MIT: actual row/sort models and cell rendering in `components/ui/data-table.tsx`, connected to benchmark results and acquisition history. Notice retained in `docs/licenses/tanstack-react-table-LICENSE.txt`; installed version pinned in pnpm lockfile. No full upstream dashboard/application was imported.

## Energy and structural charts — 2026-11-03

[Apache ECharts 6.1.0](https://github.com/apache/echarts), Apache-2.0 (repository licence verified), supplies the native Sankey layout/interaction and beam line-chart engine, linked cursors and PNG export. `EnergySankey.tsx` adapts existing TITAN audit flows; the integration residual is separate, never normalised away. `BeamPlots.tsx` plots the existing FEM nodal results. No custom Sankey layout, foreign application or solver was copied. Original licence remains in the installed distribution.

## Paired timing inference — 2026-11-03

[SciPy](https://github.com/scipy/scipy), BSD-3-Clause (repository licence verified), supplies native `ttest_rel`/confidence intervals, Student-t and noncentral-t distributions, Brent root finding and quadrature for prospective paired-test power. Existing ECharts and TanStack Table supply result plotting and source-row sorting. This integrates installed libraries; no external statistics application copied.

## Artifact verification QR — 2026-11-03


## pingdotgg/t3code (MIT)
UI primitives in `apps/cockpit/src/components/ui` (button, badge, input, menu, select, combobox, number-field, switch, checkbox, table, empty, alert, kbd, scroll-area, popover, toggle) and the dark palette are ported from t3code. Copyright (c) 2026 T3 Tools Inc. MIT License.

## Vercel Geist fonts (OFL-1.1)
Geist Sans and Geist Mono via next/font.


## Public data

| Data | Source | Licence | Where |
|---|---|---|---|
| PiSim: 7 cars, 55 runs (Ermis Tatsis, 2026) | https://doi.org/10.5281/zenodo.24063810 | CC BY 4.0 | `benchmarks/pisim` (unchanged copies of three CSV files) |

## OpenFOAM adjoint tutorials (GPL-3.0-or-later)
The adjoint dictionaries written by `src/daedalus/adjoint.py` follow the structure and starting values of OpenFOAM v2606's `sensitivityMaps/motorBike` and `shapeOptimisation/*/kOmegaSST` tutorials. Copyright (C) OpenCFD Ltd and PCOpt/NTUA. The solver itself is installed separately, not copied.
