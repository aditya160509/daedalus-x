# Research and warnings behind FEATURES.md

Moved out of `FEATURES.md` on 2026-12-23. Item numbers match that file.

## What the research says

1. **The fastest car does not win.** The 2026 world champions, LYNX, had only the 46th best race total of 91 teams. Second-placed aiXplosion was 19th ([times](https://offthetrack.net/event/2026-world-finals/leaderboard/), [awards](https://offthetrack.net/event/2026-world-finals/awards/)). Total points win, which is exactly our headline claim.
2. **Real F1 teams decide by points too.** Red Bull compares strategies by championship points scored across billions of simulated races ([Autosport](https://autosport.com/f1/news/8-billion-to-1-how-oracles-cloud-technology-allows-red-bull-to-simulate-success/10671596)). Judges will recognise the idea.
3. **Track times are very noisy.** I took 55 published runs from 5 world finalists. Each team's car times varied by about 35 ms (standard deviation, both cars mixed). At that noise, proving a 10 ms gain by comparing times takes roughly **190 runs per car**, and a 30 ms gain about 22. So most "we tested it and it was faster" claims are weak. Measuring drag, thrust and friction separately is much stronger.
4. **The best published simulator is beatable.** PiSim, by a Greek student (December 2026), predicts 7 real cars within 34 ms on average. Simply guessing the average time gives 38 ms. It ranks 15 of 21 car pairs correctly ([paper](https://theijire.com/archiver/archives/pisim_a_simulator_for_co2_powered_racing_cars_race_time_prediction_and_motion_analysis.pdf)). Its data is public: 7 cars, 55 runs ([Zenodo](https://doi.org/10.5281/zenodo.24063809)).
5. **Temperature matters a lot.** PiSim calculates about 11 ms per 1 °C of cartridge temperature. That is a model result, not a measurement. The US and Poland rules keep race cartridges at 21 °C; check the India rule, then test at the same temperature.
6. **CFD, stress analysis and wind tunnels are normal at the top.** 2025 champions Lunar ran over 100 designs in Ansys ([source](https://stemracing.com/news/how-lunar-used-ansys-amp-autodesk-to-become-our-world-champions)). SBA Unity generated 2,000 wheels automatically and cut a wheel from 1.1 g to 0.44 g ([source](https://ansys.synopsys.com/blog/role-simulation-winning-teams-stem-racing)). Fusion, 2019 runners-up, had 30 light gates and 5,000 fps video.
7. **F1's biggest fear is trusting a wrong simulator.** Teams call the check "correlation": tunnel, CFD and track are compared at the same points ([Raceteq](https://raceteq.com/en/articles/2025/02/formula-1-trackside-aerodynamic-analysis-explained)).
8. **The marking scheme rewards proof.** The US 2026-27 score sheet gives 20 marks each for computer analysis, R&D, testing and design evaluation, plus 20 for innovation in the presentation. Top marks need "proven design improvements" from CFD or FEA ([rules](https://www.stemracing.us/s/STEMRacing_PRO_COMP_REGS-26-27v2.pdf)). India's sheet may differ.

## The big idea

> **"Every other team shows you a fast car. We show you a machine that knows how wrong it is, decides by points, and was proven right in public."**

One loop, shown live: **measure → predict → seal → race → score ourselves → decide the next car.** Everything in the build list feeds that loop.

## Sounds impressive, do not build
- **Neural network that replaces CFD.** NVIDIA publishes one, but it learned from full-size road cars. A November 2026 study found that adapting such models beat training from scratch in fewer than half of its tests ([paper](https://arxiv.org/abs/2611.24843)). We have too few runs.
- **Another digital-twin track.** Ansys and NVIDIA already built the official one.
- **AI that runs CFD by itself.** Several open-source versions exist, so it is no longer new.
- Live GPU wind tunnel, stadium leaderboard, curvature comb, guided wizard, renderer merge, generated API types.

Published portfolios are for inspiration only: Off The Track says not to copy any information from them, and plagiarism carries penalties. Ask Off The Track before bulk-copying its race data.

## Problems that can lose it

1. **No accepted CFD result exists.** Of the 5 car runs in the zip, only `orbit_baseline_20ms` solved (Cd 0.608). It was rejected: 9 highly skewed cells, and Cd still moving 5.6%. The other 4 have no Cd.
2. **The app has no CFD runs to show right now.** `data/runs/` is missing. The runs are only in `runs_2026-12-15.zip` (817 MB). Unzip it before any demo, and do not delete the zip.
3. **All three saved designs trace to Team Orbit's car**, `Sputnik_Assembly.step` in `data/reference/team_orbit_2025`. Two use that exact file; `orbit_baseline_2` is a re-saved STEP with matching dimensions. Team Orbit's README says the files are for reference only and asks people not to copy them in the competition. The competition rules (C2.9.2, per our earlier planning notes) also say design work must be the team's own. Load Veloira's own car before judging. **Update, 2026-12-23:** done, imported as `garuda_nf26_v2`.
4. **ORACLE's results are synthetic** until real CFD exists.
5. **No calibration or sealed prediction is saved.** The evidence database holds 4 records: a project, a design and two files.
6. **7 jobs have sat in the queue since early November**: 6 CFD runs and 1 benchmark. Corrected 2026-12-23: OpenFOAM v2606 is installed and its `openfoam` command works.
7. **FORGE measures 24 of 80 rules.** The other 56 are manual checks. Never say "checks all the rules".
8. **The rulebook is last season's.** FORGE uses India NF 2025-26, and that season's finals were held in August 2026. If you are racing in 2026-27, get the new India rules and load them before trusting any rule check.
9. **Unsaved work:** fixed, committed on 2026-12-23. The 817 MB zip is still not git-ignored, so do not use `git add .`.
10. **`docs/innovation.md` is out of date.** It still advertises the PDF report and presenter mode, which were removed.

## Already removed, do not bring back

Flow hero image, race-time optimiser benchmark, repeat-run noise panel, cross-design frontier, compute page, Monte Carlo convergence chart, race Sobol chart, energy Sankey, speed trap and timing export, measured-trace ghost.
External timestamps, adjoint tooling, the 2026-27 rulebook, yaw and ride-height plots, the artifact verify page and QR code, unused UI components.
Presenter mode, report and scrutineering PDFs, judge ZIP pack, V&V dossier, project planner, drawing generator.
Also ruled out: AR, photogrammetry, photo or video scrutineering, competitor scraping (item 144 uses published results instead), base-bleed study, community calibration, multi-fidelity ORACLE.

