# Daedalus X: every feature, and what to delete

Written 2026-12-19 from `docs/build/PLAN.md`, `BOARD.md`, the other docs and the code.
Deleted features are listed in section 5, so some numbers are missing. To cut more, send the numbers.

Scores are my judgement of how much each feature helps you win:

- **8-10**: show this to judges.
- **6-7**: supports the story.
- **4-5**: next to go if you want the app leaner.
- **0-3**: deleted.

"Built" means the code exists and PLAN.md marks it done. I did not run the app for this list.

---

## 1. The innovation to win with

> **"We optimise expected competition points under rule and manufacturing uncertainty, not just drag."**

Most strong teams can show CFD pictures, a CAD viewer and a race replay. This claim is different because it ties the maths to the competition's own scoring. Whether it wins depends on the judges; what we can control is proving it.

| Piece of the story | State |
|---|---|
| Predict race time with an uncertainty band | Built |
| Chance that each measurable rule still passes after manufacturing spread | Built |
| Turn race times into racing points | Built |
| ORACLE picks the next design | Built, but on **synthetic** data and aimed at drag |
| **ORACLE picks by expected points minus expected penalties** | **NOT BUILT. This is the headline.** |
| **Record: "lowest drag would pick A, we picked B, worth +N points"** | **NOT BUILT** |
| Only accepted CFD is allowed to teach ORACLE | NOT BUILT |
| Seal the prediction before the race, reveal it after | Built, no real prediction saved yet |

## 2. Problems that can lose it (fix before adding features)

1. **No accepted CFD result exists.** Of the 5 car runs in the zip, only `orbit_baseline_20ms` solved (Cd 0.608). It was rejected: 9 highly skewed cells, and Cd still moving 5.6%. The other 4 have no Cd.
2. **The app has no CFD runs to show right now.** `data/runs/` is missing. The runs are only in `runs_2026-12-15.zip` (817 MB). Unzip it before any demo, and do not delete the zip.
3. **All three saved designs trace to Team Orbit's car**, `Sputnik_Assembly.step` in `data/reference/team_orbit_2025`. Two use that exact file; `orbit_baseline_2` is a re-saved STEP with matching dimensions. Team Orbit's README says the files are for reference only and asks people not to copy them in the competition. The competition rules (C2.9.2, per our earlier planning notes) also say design work must be the team's own. Load Veloira's own car before judging.
4. **ORACLE's results are synthetic** until real CFD exists.
5. **No calibration or sealed prediction is saved.** The evidence database holds 4 records: a project, a design and two files.
6. **7 jobs have sat in the queue since early November**: 6 CFD runs and 1 benchmark. OpenFOAM is not on this shell's path, so check it is installed.
7. **FORGE measures 24 of 80 rules.** The other 56 are manual checks. Never say "checks all the rules".
8. **The rulebook is last season's.** FORGE uses India NF 2025-26, and that season's finals were held in August 2026. If you are racing in 2026-27, get the new India rules and load them before trusting any rule check.
9. **Unsaved work:** Nothing since early December is committed: the deletions, plus demo mode, decision log, A/B comparison and inspection log. The 817 MB zip is not git-ignored, so do not use `git add .`.
10. **`docs/innovation.md` is out of date.** It still advertises the PDF report and presenter mode, which were removed.

---

## 3. Everything that is built

### Pit Wall (home)
- [ ] 1. **6/10** Score and status strip: best CdA, race time, next gain.
- [ ] 2. **7/10** Aero response map with the next design marked.
- [ ] 4. **9/10** Sealed prediction and reveal.
- [ ] 6. **4/10** Dockable panel layout.

### ORACLE (chooses the next design)
- [ ] 7. **8/10** Gaussian process and expected improvement over 4 variables: front wing angle, body taper, nose height, rear wing chord.
- [ ] 8. **7/10** One-line "why this recommendation".
- [ ] 9. **8/10** Robust pick by P50/P90 race time.
- [ ] 10. **4/10** Pareto front: drag against confidence.
- [ ] 11. **8/10** "Build next": generates the CAD, imports it, runs FORGE.
- [ ] 12. **6/10** Feasibility filter on the study family.
- [ ] 13. **6/10** Benchmark against Optuna TPE, CMA-ES, Sobol, LHS and random.
- [ ] 15. **7/10** Sensitivity: which variable matters most.
- [ ] 16. **6/10** GP diagnostics: length scales, noise, held-out error, interval coverage.
- [ ] 18. **7/10** Campaign history with proceed, edit or veto.
- [ ] 19. **8/10** Forecast scored against accepted CFD.

### FORGE (rules)
- [ ] 21. **8/10** India NF 2025-26 rulebook: 80 entries with page, limit, penalty and class.
- [ ] 22. **9/10** Automatic CAD checks for 24 rules, with margins.
- [ ] 23. **8/10** Pass, at-risk, fail or manual for each rule.
- [ ] 24. **9/10** Manufacturing pass probability per rule. (core of the claim)
- [ ] 25. **8/10** Margin bars ranked by points at risk.
- [ ] 26. **6/10** Nearest-limits list.
- [ ] 27. **7/10** Click a failed rule to jump to the CAD part.
- [ ] 28. **7/10** Dimension what-if slider.
- [ ] 30. **8/10** Physical inspection log: build, instrument, operator, verdict.

### Design Studio
- [ ] 32. **5/10** Full CAD editor in the browser (Chili3D). (unless you really design in it)
- [ ] 33. **8/10** STEP import with named parts, GLB and CFD surfaces.
- [ ] 34. **7/10** Outputs tab: 6 KPI tiles, rules to fix, volume by part.
- [ ] 35. **6/10** Inspect view: dimensions, sections, measuring.
- [ ] 36. **6/10** Rule colours on parts.
- [ ] 37. **6/10** Two-design comparison with deviation in mm.
- [ ] 38. **7/10** Mass and centre-of-gravity estimate.

### Strength
- [ ] 39. **7/10** Beam model with deflection and stress plots.
- [ ] 40. **8/10** Regulation proof-load presets: 100 g wheel, 1 kg halo, 200 g tether guide.
- [ ] 41. **5/10** Launch and stopping load cases.
- [ ] 42. **7/10** Safety-factor table for all 4 parts.
- [ ] 43. **4/10** Comparison of up to 4 saved cases.
- [ ] 44. **7/10** Predicted against measured load chart. (needs a real load test)

### Wind Tunnel
- [ ] 45. **9/10** OpenFOAM pipeline: mesh, solve, accept or reject.
- [ ] 46. **7/10** Moving air particles coloured by speed. (best visual)
- [ ] 47. **8/10** Field viewer: surface pressure, streamlines, slices.
- [ ] 48. **7/10** Vortex cores (Q) and wake planes.
- [ ] 49. **6/10** Surface LIC and separation lines, not checked in a browser.
- [ ] 50. **5/10** Cp probe lines.
- [ ] 51. **8/10** Drag by part, pressure against friction, waterfall.
- [ ] 52. **7/10** Drag build-up along the car.
- [ ] 53. **8/10** Wake deficit, loss map and momentum drag cross-check.
- [ ] 54. **7/10** Run-to-run difference in pressure, wake and forces.
- [ ] 55. **8/10** Convergence charts and acceptance gate with reasons.
- [ ] 56. **9/10** Grid study (GCI) and speed study. (has no results yet)
- [ ] 58. **5/10** Frontal area against Cd chart.
- [ ] 59. **6/10** Mesh diagnostics: y+, bad cells, skewness.
- [ ] 60. **6/10** Rejected-run preview with an amber warning.
- [ ] 61. **7/10** Job queue, logs, cancel, live residuals and ETA.
- [ ] 62. **6/10** New-run dialog.

### Race
- [ ] 64. **8/10** 20 m race physics with tether, mass spread and gas loss.
- [ ] 65. **7/10** 3D replay with broadcast cameras.
- [ ] 66. **5/10** Timing tower and mini-sectors.
- [ ] 67. **5/10** Ghost race.
- [ ] 68. **7/10** Linked telemetry with event markers.
- [ ] 69. **9/10** Monte Carlo time spread. (core of the claim)
- [ ] 71. **8/10** Time budget: where the time goes.
- [ ] 72. **9/10** Tornado and exchange rates (ms per gram, ms per cm²).
- [ ] 73. **6/10** Variance budget: which uncertainty matters most.
- [ ] 75. **6/10** Optimal legal mass curve.
- [ ] 77. **9/10** Racing points, head-to-head and knockout odds. (core of the claim)
- [ ] 78. **8/10** Matched A/B design comparison. (becomes the decision record)
- [ ] 79. **6/10** Reaction trainer with statistics and false starts. (useful for drivers)
- [ ] 80. **5/10** What-if presets.
- [ ] 81. **9/10** Race day: enter real times, compare with prediction, fullscreen.
- [ ] 82. **8/10** Car A/B chooser. Code exists but nothing calls it. (pairs with item 106)

### Calibration and physical tests
- [ ] 83. **8/10** Fit drag and rolling resistance from real times.
- [ ] 84. **8/10** Bayesian version with prior, posterior and held-out checks.
- [ ] 85. **5/10** Saved studies, comparison and error scoreboard.
- [ ] 86. **8/10** Apply a saved calibration to Race.
- [ ] 87. **9/10** Test planner: which test teaches us most about points.
- [ ] 88. **8/10** Paired timing: is car B really faster, and how many runs to prove it.
- [ ] 89. **5/10** Repeat-run control chart.
- [ ] 90. **8/10** Entry for masses, caliper, coast-down, tether and load tests.

### Evidence and app
- [ ] 91. **7/10** Hashed records with integrity checks.
- [ ] 92. **6/10** Lineage graph.
- [ ] 93. **5/10** Missing-evidence list.
- [ ] 94. **8/10** Engineering decision log.
- [ ] 95. **7/10** AI assistance log export. (PLAN.md ties it to rule C2.18.3)
- [ ] 97. **8/10** Source label on numbers: measured, simulated, estimated, synthetic.
- [ ] 98. **7/10** Frozen demo mode with no solver or 3D. (your backup if the laptop struggles)
- [ ] 99. **6/10** Command palette, shortcuts, settings, themes.

---

## 4. What to add

Researched on 2026-12-19 with TinyFish. Scores are again my judgement.

### What rivals already have
- A team at the August 2026 India finals won the Research & Development award with a 5.42 million cell OpenFOAM run, CalculiX stress checks, a Python race simulator, a home-built wind tunnel and a wheel spin-down rig ([source](https://adithyakesan.com/f1/)).
- PixelDrive came 8th of 95 at the same finals with two in-house software tools ([source](https://tribuneindia.com/news/business/pixeldrive-wins-best-newcomer-award-ranks-8th-of-95-at-stem-racing-india-national-finals)).
- Axiom Racing (India) won the Innovative Thinking Award at the 2026 World Finals ([results](https://stemracing.com/s/596ea2be3ca8481889f84e1c5d75f743.pdf)). I found no public description of what they entered.
- Hydron (Australia) measured about 20% error when testing CO2 canisters, found front wheel faces made 54% of total drag, and modelled sideways motion and yaw on the tether line ([portfolio](https://offthetrack.net/img/t41_hydron_australia_engineering_compressed.pdf)).

So CFD, stress analysis and a race simulator are normal at the top. **Your edge has to be the decision engine plus real measurements that prove it.**

### Build these, in this order
- [ ] 101. **10/10** Points-aware ORACLE: picks the design with the best expected points after penalties, and shows fastest, safest and recommended. The headline.
- [ ] 102. **10/10** Decision record: "lowest drag picks A, we picked B, worth +N points".
- [ ] 137. **10/10** NEW. Wheel spin in the race model. It currently ignores the energy used to spin up the wheels, so it undervalues light wheels.
- [ ] 138. **9/10** NEW. Wheel spin-down test: film or sensor data in, bearing friction out, fed into the race model. Cheap, physical and easy to show a judge.
- [ ] 139. **9/10** NEW. Canister-aware testing: model canister-to-canister spread, then say whether a track result is a real gain or just a lucky canister. Extends item 88.
- [ ] 103. **9/10** Only accepted CFD may teach ORACLE, with hash guard and separate training pools.
- [ ] 140. **9/10** NEW. "How wrong is our simulator?" Learn the gap between simulation and real runs, then widen or shift predictions to match. The method is Kennedy-O'Hagan calibration, still an active research area ([2026 paper](https://arxiv.org/abs/2603.16756)).
- [ ] 104. **8/10** Class-aware FORGE: safety and performance consequences, half-penalty fixes, gauge error.
- [ ] 141. **8/10** NEW. Tether and yaw model: sideways motion, off-centre canister hits and tipping under thrust.
- [ ] 106. **8/10** Car A/B nomination and reaction advisor. The maths for choosing a car already exists (item 82).
- [ ] 105. **8/10** Versioned points engine: automatic or manual launch, rule contradictions flagged.
- [ ] 107. **8/10** Wall thickness check (3.5 mm body minimum in the rulebook).

### Useful if there is time
- [ ] 109. **7/10** Turbulence-model spread as a Cd error bar
- [ ] 108. **7/10** Design-for-manufacture panel: undercuts, cutter radius, CNC reach
- [ ] 110. **7/10** One status badge: legal, accepted CFD, calibrated
- [ ] 112. **7/10** Pareto front with mass and rule margin, replacing item 10
- [ ] 113. **7/10** Candidate snapshots saved before evaluation
- [ ] 118. **6/10** Deployment: hosted demo, start script, read-only mode, password
- [ ] 111. **6/10** Live parametric CAD controls
- [ ] 114. **6/10** Chamber, wing-chord and halo checks
- [ ] 115. **6/10** Inspect and Strength screen redo
- [ ] 117. **6/10** 3D performance pass
- [ ] 122. **5/10** CalculiX 3D stress. A rival has it, but it needs real material data
- [ ] 116. **5/10** Warm starts and mesh reuse

### Dropped from the plan to build
Live GPU wind tunnel, neural flow surrogate, single-renderer merge, curvature comb, stadium rotation and leaderboard, extra replay work, guided run wizard, geometry alignment checks, generated API types. All score 3 or less: lots of work, little a judge would notice.

### Only real work can finish these
- [ ] 130. One accepted baseline, a 3-mesh study and a speed sweep
- [ ] 131. Two design changes with before and after Cd
- [ ] 132. Real part masses and caliper dimensions
- [ ] 133. Real track timings
- [ ] 134. A load test and material properties
- [ ] 135. Rules re-checked against the official PDF
- [ ] 136. Browser, keyboard and small-screen check

## 5. Already removed, do not bring back

Flow hero image, race-time optimiser benchmark, repeat-run noise panel, cross-design frontier, compute page, Monte Carlo convergence chart, race Sobol chart, energy Sankey, speed trap and timing export, measured-trace ghost.
External timestamps, adjoint tooling, the 2026-27 rulebook, yaw and ride-height plots, the artifact verify page and QR code, unused UI components.
Presenter mode, report and scrutineering PDFs, judge ZIP pack, V&V dossier, project planner, drawing generator.
Also ruled out: AR, photogrammetry, photo or video scrutineering, competitor scraping, base-bleed study, community calibration, multi-fidelity ORACLE.

## 6. Docs

`docs/build/PLAN.md` is the source of truth. The four older planning docs it replaced were deleted and remain in git history. `BOARD.md` is generated from PLAN.md.
PLAN.md contradicts itself on surface LIC and the repeat-run control chart: marked open in section 3, done in section 4. The code for LIC exists.
