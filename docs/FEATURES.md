# Daedalus X features

## 1. What to build

In build order. Reasons and sources are in [RESEARCH.md](RESEARCH.md).

**Pinnacle: the three that set us apart** (researched 2026-12-24)

- [ ] 173. Points map: colour Garuda by the race points gained for each 0.1 mm moved, and grey out what the rules or our cutter do not allow. Then make the best change, solve it again and show whether the promised gain came true. Includes the push-pull map (152). *The adjoint solve diverges on Garuda, so there is no map yet.*
- [x] 174. Black box: a small sensor inside the test car. One run gives its thrust, drag and friction separately, each with an error range. *Software ready and tested on made-up runs; needs the sensor and one real run.*
- [x] 175. Overnight design factory: ORACLE reshapes Garuda itself, GitHub solves up to 20 legal versions at once, bad runs are thrown out, and engineers sign off the rest in the morning. *First batch: 5 of 5 legal and solved, all too close to call. ORACLE picks the shapes only after 7 signed-off runs.*

**No car needed**

- [x] 142. PiSim benchmark: test our race model on PiSim's public 7 cars and 55 runs. *On PiSim's cars our model does not yet beat a plain average guess.*
- [x] 105. Points engine: score by season, with automatic or manual launch.
- [x] 107. Wall thickness: check the 3.5 mm body minimum.
- [x] 106. Car A/B advisor: connect the existing car chooser (82) to the app and add reaction advice.
- [x] 149. Is it really faster?: show the chance that a gain is real and how many more runs would prove it.
- [x] 151. Wheel optimiser: find the wheel that gains the most points without breaking. *Estimated; confirm with a load test.*
- [x] 141. Launch and stability: model nose dive, off-centre thrust, sideways motion and tether contact. *Estimated.*

**Needs tests or parts**

- [x] 145. Launch camera: turn phone slow-motion video into a speed curve and nose-dive angle. *Tool ready; needs the team's measurements.*
- [x] 146. Cartridge lab: measure thrust against cartridge weight and temperature. *Tool ready; needs the team's measurements.*
- [x] 138. Wheel spin-down test: get bearing friction from a phone video. *Tool ready; needs the team's measurements.*
- [x] 139. Lucky canister check: separate a real gain from a stronger canister. *Tool ready; needs the team's measurements.*
- [x] 148. As-built twins: give Car A and Car B their own models from real measurements. *Tool ready; needs the team's measurements.*
- [x] 147. Correlation wall: compare CFD, wind tunnel and track drag, with a trust score. *Tool ready; needs the team's measurements.*
- [x] 140. Simulator error: learn how wrong the simulator is and correct for it. *Tool ready; needs the team's measurements.*
- [x] 155. Driver picker: choose the driver by speed, consistency and false starts. *Tool ready; needs the team's measurements.*
- [x] 156. Finish-every-race model: turn the risk of not finishing into points. *Tool ready; needs the team's measurements.*
- [x] 157. Live race wall: update the advice after every run. *Tool ready; needs the team's measurements.*

**Needs accepted CFD**

- [x] 150. Crooked-car CFD: *3 degrees adds 0.7% drag, too close to call.*
- [x] 153. Paint and airflow: *50 micron roughness adds 0.4%, too close to call; the transition model gives no clear change either.*
- [ ] 154. Gas-jet CFD: compare drag with the cartridge firing and coasting. *Solved on two meshes: drag rises about 67% while firing. The jet model is simple and unchecked, so the race time does not use it.*

**For the judges**

- [x] 161. What we got wrong: list failed ideas and what each one changed.
- [x] 162. AI challenger: argues against our decisions using only our stored evidence. *Built as fixed rules over stored evidence, not AI.*

**If there is time**

- [x] 108. Manufacturing panel: find undercuts, cutter limits and places the CNC cannot reach.
- [x] 110. Status badge: one label for legal, accepted CFD and calibrated.
- [x] 112. Better Pareto chart: add mass and rule margin. *Mass uses an assumed foam density.*
- [x] 113. Design snapshots: save each design before testing it.
- [x] 122. CalculiX: full 3D stress analysis. *Fine run on GitHub passed; loads and foam stiffness are assumed.*
- [x] 114. Extra rule checks: chamber, wing chord and halo.
- [x] 111. Live CAD sliders: change the car's shape with controls. *Controls, outline and predicted time; no live 3D view yet.*
- [x] 115. Inspect and Strength screens: redesign both. *Inspect runs on the shared WebGPU engine with draggable panels; Strength starts from the four parts and knows both seasons' load tests.*
- [x] 117. Faster 3D: improve 3D performance. *One 3D engine instead of two; charts load when first shown.*
- [x] 118. Deployment: hosted demo at garuda-f1.vercel.app, start script, read-only mode and password.
- [ ] 116. Faster CFD: reuse meshes and earlier results.

**Real work only the team can finish**

- [ ] 164. Current rules: get and load the 2026-27 India rulebook. *Spain's 2026-27 edition is loaded beside India 2025-26, with what changed for our car. India has not published its own yet.*
- [ ] 166. Full check: finish the full Python tests. The production build works.
- [x] 130. Baseline CFD: Cd 0.685 at 20 m/s, accepted on the team's instruction. *Two finest meshes agree within 1%. Speed sweep from 10 to 25 m/s changes Cd by 2% at most on the 15.5 mm mesh. No engineer has reviewed it.*
- [ ] 131. Two proven changes: show Cd before and after each one.
- [ ] 132. Real measurements: part weights and caliper sizes.
- [ ] 133. Real track times.
- [ ] 134. Load test: test the parts and get material properties.
- [ ] 135. Rule check: compare our rulebook with the official PDF.
- [ ] 136. App check: test it in a browser, with a keyboard and on a small screen.

## 2. Languages and tools

Checked on 2026-12-23. Times are from our own Mac (M4) unless there is a link.

**Decision: keep Python for engineering and TypeScript for the app. Do not rewrite.** The slow part is CFD, and that is already compiled C++.

| Option | Verdict | Why |
|---|---|---|
| Python + NumPy | **Keep** | 50,000 races in 0.57 s. CAD, CFD and maths libraries are all here. |
| Rust | **Only if a race calculation is still too slow** | 50,000 races took 0.18 s on 8 threads, so about 3 times faster. On one thread, my simple version was slower than NumPy. |
| TypeScript + Next.js | **Keep** | Now on 16.5.2. Our app only shows screens; Python does the work. |
| Go in Next.js 16.5 | **Skip** | [New and experimental](https://nextjs.org/blog/native-languages-in-nextjs). It speeds up server routes, and we have none. |
| Vite or [vinext](https://blog.cloudflare.com/vinext-nextjs-on-vite) | **Later, if Next.js feels slow** | Builds can be faster, but judges will not see a difference. |
| [Blood](https://github.com/anomalyco/blood) | **Skip** | Released this week. Its own page says early pre-alpha and not for production. |
| [Mojo](https://modular.com/blog/mojo-open-source) | **Skip for now** | Version 1.0 is out and open source, but we would rewrite working code for little gain. |

**Fast tools we already use:** tsrs (Rust type checker, 0.35 s on our app), oxlint (1.2 s), oxfmt, Turbopack, Vitest, uv, ruff and pyrefly. Nothing to switch.

**What will really make it faster**

1. **Monte Carlo step (167):** 1,000 races drop from 645 ms to 72 ms. The answer changes by less than 0.001 ms.
2. **One-off races:** the accurate solver takes 28 ms. Use the fast one for sliders and "try to break it".
3. **CFD:** quick runs on our Mac; the mesh and speed study on free GitHub runners (`cfd` workflow). No paid GPUs or paid tools.

**Use these, do not build our own**

| For | Use | Note |
|---|---|---|
| 101 Points-aware ORACLE | Our own model + SciPy | Already fits in 6 ms. Move to [BoTorch](https://botorch.org/docs/tutorials/risk_averse_bo_with_input_perturbations) only if we add many variables. |
| 142 Benchmark | PiSim data + [AeroTune](https://github.com/JP7000/AeroTune) | AeroTune code is MIT. |
| 145, 138 Phone video | [OpenCV](https://opencv.org) or [Tracker](https://opensourcephysics.github.io/tracker-website) | Tracker works today with no code. |
| 146 Cartridge physics | [CoolProp](https://coolprop.org) | Real CO2 properties. |
| 146 Thrust rig | ESP32 + fast ADC such as ADS1256 | Not the common HX711: about 80 readings a second is too slow for a half-second burst. |
| 141 Launch and stability | [MuJoCo](https://mujoco.org) | Runs on Apple Silicon. |
| 122, 151 Wheel strength | [CalculiX](https://www.calculix.de) + [pygccx](https://github.com/calculix/pygccx) + Optuna | Optuna is already installed. |
| 173 Points map | OpenFOAM adjointOptimisationFoam | Already installed with our OpenFOAM. |
| 153 Paint and airflow | OpenFOAM kOmegaSSTLM | Already installed. |
| 103, 130 CFD second opinion | [OpenReynolds verify](https://github.com/InviscidAI/OpenReynolds) | Checks mesh and settling with no AI. MIT. |
| 108 Manufacturing panel | trimesh | Already installed. |
| 112 Better Pareto chart | pymoo | Already installed. |
| 155, 156 Driver and finish risk | SciPy | Already installed. |
| 162 AI challenger | [Pydantic AI](https://ai.pydantic.dev) | Fits our Python code. |

Before adding any of these, check its licence and try it on one real case.

## 3. Already done

The code exists. The app has not been fully checked in a browser, and ORACLE still uses synthetic data.

**Pit Wall (home)**

- [x] 101. Points-aware optimiser: picks the design with the most expected points.
- [x] 102. Decision record: shows what lowest drag would pick, and the points difference.
- [x] 103. Accepted CFD only: ORACLE learns only from signed-off runs, and never mixes them with practice data.
- [x] 163. Our own car: Garuda NF26 v2 is imported.
- [x] 104. Rule classes: the right penalty for each rule class, half-penalty fixes and award eligibility (Jainam K).
- [x] 137. Wheel spin: the energy used to spin the wheels is in the race model (0 until a wheel is measured).
- [x] 143. Prediction league: scores every sealed prediction against its first measured run.
- [x] 144. Real rival times: the points panel can use the World Finals 2026 field.
- [x] 158. "Try to break it": a judge changes the car and sees time, penalties and points live.
- [x] 167. Faster simulations: 1,000 races in about 35 ms, about 9 times faster.
- [x] 168. WebGPU wind tunnel: real CFD air as smoke, streamlines, pressure, vortices and a laser sheet.
- [x] 169. Night Grand Prix race replay: five-light start, seven cameras, motion blur, photo finish.
- [x] 170. New run starts the solver from the app and shows its progress.
- [x] 171. Custom boards: move, resize, expand and hide the panels.
- [x] 176. Race game on 21 real circuits with our car, and lap battles against real F1 laps.
- [x] 177. Every floating panel can be dragged, folded, closed and brought back; the layout is remembered.
- [x] 178. Garuda with 15.3 mm rear wheels, which meets the 2026-27 rear gap rule.
- [x] 172. 3D part viewer: pull apart, cut, measure and compare in one toolbar.
- [x] 1. Score and status strip: best CdA, race time, next gain.
- [x] 2. Aero response map with the next design marked.
- [x] 4. Sealed prediction and reveal.
- [x] 6. Dockable panel layout.

**ORACLE (chooses the next design)**

- [x] 7. Gaussian process and expected improvement over 4 variables: front wing angle, body taper, nose height, rear wing chord.
- [x] 8. One-line "why this recommendation".
- [x] 9. Robust pick by P50/P90 race time.
- [x] 10. Pareto front: drag against confidence.
- [x] 11. "Build next": generates the CAD, imports it, runs FORGE.
- [x] 12. Feasibility filter on the study family.
- [x] 13. Benchmark against Optuna TPE, CMA-ES, Sobol, LHS and random.
- [x] 15. Sensitivity: which variable matters most.
- [x] 16. GP diagnostics: length scales, noise, held-out error, interval coverage.
- [x] 18. Campaign history with proceed, edit or veto.
- [x] 19. Forecast scored against accepted CFD.

**FORGE (rules)**

- [x] 21. India NF 2025-26 rulebook: 80 entries with page, limit, penalty and class.
- [x] 22. Automatic CAD checks for 42 rules, with margins: virtual versions of the judges' wheel blocks, 5 mm ball, chamber and tether gauges and lines of sight.
- [x] 23. Pass, at-risk, fail or manual for each rule.
- [x] 24. Manufacturing pass probability per rule. (core of the claim)
- [x] 25. Margin bars ranked by points at risk.
- [x] 26. Nearest-limits list.
- [x] 27. Click a failed rule to jump to the CAD part.
- [x] 28. Dimension what-if slider.
- [x] 30. Physical inspection log: build, instrument, operator, verdict.

**Design Studio**

- [x] 32. Full CAD editor in the browser (Chili3D). (unless you really design in it)
- [x] 33. STEP import with named parts, GLB and CFD surfaces.
- [x] 34. Outputs tab: 6 KPI tiles, rules to fix, volume by part.
- [x] 35. Inspect view: dimensions, sections, measuring.
- [x] 36. Rule colours on parts.
- [x] 37. Two-design comparison with deviation in mm.
- [x] 38. Mass and centre-of-gravity estimate.

**Strength**

- [x] 39. Beam model with deflection and stress plots.
- [x] 40. Regulation proof-load presets: 100 g wheel, 1 kg halo, 200 g tether guide.
- [x] 41. Launch and stopping load cases.
- [x] 42. Safety-factor table for all 4 parts.
- [x] 43. Comparison of up to 4 saved cases.
- [x] 44. Predicted against measured load chart. (needs a real load test)

**Wind Tunnel**

- [x] 45. OpenFOAM pipeline: mesh, solve, accept or reject.
- [x] 46. Moving air particles coloured by speed. (best visual)
- [x] 47. Field viewer: surface pressure, streamlines, slices.
- [x] 48. Vortex cores (Q) and wake planes.
- [x] 49. Surface LIC and separation lines, not checked in a browser.
- [x] 50. Cp probe lines.
- [x] 51. Drag by part, pressure against friction, waterfall.
- [x] 52. Drag build-up along the car.
- [x] 53. Wake deficit, loss map and momentum drag cross-check.
- [x] 54. Run-to-run difference in pressure, wake and forces.
- [x] 55. Convergence charts and acceptance gate with reasons.
- [x] 56. Grid study (GCI) and speed study. (has no results yet)
- [x] 58. Frontal area against Cd chart.
- [x] 59. Mesh diagnostics: y+, bad cells, skewness.
- [x] 60. Rejected-run preview with an amber warning.
- [x] 61. Job queue, logs, cancel, live residuals and ETA.
- [x] 62. New-run dialog.

**Race**

- [x] 64. 20 m race physics with tether, mass spread and gas loss.
- [x] 65. 3D replay with broadcast cameras.
- [x] 66. Timing tower and mini-sectors.
- [x] 67. Ghost race.
- [x] 68. Linked telemetry: up to four versions of our car over the same 20 m, with splits, energy, part costs and win odds.
- [x] 69. Monte Carlo time spread. (core of the claim)
- [x] 71. Time budget: where the time goes.
- [x] 72. Tornado and exchange rates (ms per gram, ms per cm²).
- [x] 73. Variance budget: which uncertainty matters most.
- [x] 75. Optimal legal mass curve.
- [x] 77. Racing points, head-to-head and knockout odds. (core of the claim)
- [x] 78. Matched A/B design comparison. (becomes the decision record)
- [x] 79. Reaction trainer with statistics and false starts. (useful for drivers)
- [x] 80. What-if presets.
- [x] 81. Race day: enter real times, compare with prediction, fullscreen.
- [x] 82. Car A/B chooser maths. Not connected to the app yet (106).

**Calibration and physical tests**

- [x] 83. Fit drag and rolling resistance from real times.
- [x] 84. Bayesian version with prior, posterior and held-out checks.
- [x] 85. Saved studies, comparison and error scoreboard.
- [x] 86. Apply a saved calibration to Race.
- [x] 87. Test planner: which test teaches us most about points.
- [x] 88. Paired timing: is car B really faster, and how many runs to prove it.
- [x] 89. Repeat-run control chart.
- [x] 90. Entry for masses, caliper, coast-down, tether and load tests.

**Evidence and app**

- [x] 91. Hashed records with integrity checks.
- [x] 92. Lineage graph.
- [x] 93. Missing-evidence list.
- [x] 94. Engineering decision log.
- [x] 95. AI assistance log export. (PLAN.md ties it to rule C2.18.3)
- [x] 97. Source label on numbers: measured, simulated, estimated, synthetic.
- [x] 98. Frozen demo mode with no solver or 3D. (your backup if the laptop struggles)
- [x] 99. Command palette, shortcuts, settings, themes.
- [x] 165. Next.js 16.5.2 and a light mode: one Python process serves the whole app, about 180 MB instead of 2 GB.
